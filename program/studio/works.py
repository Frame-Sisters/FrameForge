"""One artist with everything known about him or her: the pictures, what was chosen, names, ages and where the work stands.

artists/<name>/ holds the records. artist.json there says
kind    "youtube": the pictures come from collect.py and are handled by review.py, crop.py, tag.py and picking.py in `base`
        "folder":  they lie in a folder, for example from pixiv, and are handled by artists.py; that folder is only read
step    the last of the seven steps the person has reached
done    the person is through with it; a new job for the artist takes that back
Other files there: taste.jsonl (taste.py), quality.json (scoring.py), looks.npz and small/ (prepare.py),
final.json {"fine": [pictures the person looked at although something was unclear], "offered": [pictures that were put into the choice once]}
"""
from __future__ import annotations

import json
import re
import threading
import time
from collections import Counter
from pathlib import Path

import numpy as np

import artists
import caption
import crop
import panels
import picking
import pixivdate
import review
import homes
import safe
import sitetags
import train
from naming import Names, OWN_SERIES, people
from studio import alike, prepare
from studio.jobs import Failed
from studio.taste import Taste
from studio import words
from studio.words import t

HERE = train.HERE
SETS, DATASETS = artists.SETS, artists.DATASETS
STEPS = 7
AGES = picking.AGES
SAME = artists.SAME
UNSURE = 0.5      # a character's score from here to 0.95 is a guess worth asking about
WEAK = 5          # percent of the chosen pictures with the lowest quality scores that are shown first in the last choice
ODD = ("comic", "grey", "chibi", "empty")
RATINGS = {"g": "safe", "s": "sensitive", "q": "nsfw", "e": "explicit"}


def read(path, default):
    """What a record holds. A broken one is an error: with an empty one in its place the next change would wipe it."""
    found = train.read_json(path)
    if found is None and path.exists() and path.stat().st_size:
        time.sleep(0.05)
        found = train.read_json(path)
        if found is None:
            raise ValueError(t("기록 파일을 읽을 수 없습니다: {0}", path))
    return default if found is None else found


def compact(path, data):
    """For long lists, which nobody reads by eye."""
    safe.write(path, json.dumps(data, ensure_ascii=False, separators=(",", ":")))


def label(key):
    """panels.label in the language of the person."""
    found = panels.PIECE.fullmatch(key)
    return t("{0} (위에서 {1}픽셀)", found[1], f"{int(found[2]):,}") if found else key


def some(job, *arguments):
    """crop.py and tag.py end with an error when they could not read a picture. The other pictures are done, so the job goes on."""
    try:
        job.python(*arguments)
    except Failed as problem:
        found = re.match(r"완료:.*실패 (\d+)장", str(problem))
        if not found:
            raise
        job.failed += int(found[1])


class Work:
    def __init__(self, name):
        self.name, self.folder = name, SETS / name
        self.about = read(self.folder / "artist.json", {})
        if not isinstance(self.about.get("time", 0), (int, float)) or not isinstance(self.about.get("step", 1), int):  # the list is sorted and drawn by them
            raise ValueError(t("기록 파일을 읽을 수 없습니다: {0}", self.folder / "artist.json"))
        self.kind, self.lock = self.about["kind"], threading.RLock()
        self.taste, self.kept = Taste(self.folder), {}

    def save(self):
        train.write_json(self.folder / "artist.json", self.about)

    def reach(self, step):
        if step > self.about.get("step", 1):
            self.about["step"] = step
            self.save()

    def cached(self, name, files, make):
        """make() again only when one of the files changed."""
        now = [file.stat().st_mtime_ns if file.exists() else None for file in files]
        if self.kept.get(name, (None,))[0] != now:
            self.kept[name] = now, make()
        return self.kept[name][1]

    def scores(self):
        file = self.folder / "quality.json"
        return self.cached("scores", [file], lambda: read(file, {}))

    @property
    def dataset(self):
        return DATASETS / self.name

    def offered(self):
        file = self.folder / "final.json"
        return self.cached("offered", [file], lambda: set(read(file, {}).get("offered", [])))

    def small(self, key, raw=False):
        """A small copy, with `raw` of the picture before anything was cut off."""
        return prepare.small(self.folder, key + "@raw" * raw, self.original(key) if raw else self.file(key))

    # who drew it, for pictures from a site where many illustrators are

    def drawn_by(self, key):
        """The illustrator, or None where the whole card is one artist."""
        return None

    def received(self):
        """{illustrator: pictures that came in}"""
        return {}

    def costumes(self):
        """{picture of the site: (names of the costumes on it, the dress of another costume on one without any)} where a character was searched for, else None"""
        return None

    def post(self, key):
        """The picture that this one is a piece of, or itself."""
        piece = panels.PIECE.fullmatch(key)
        return piece[1] if piece else key

    def title(self, key):
        return label(key)

    def dated(self):
        """Whether the file names tell when the pictures were posted, so that old ones can be told from new ones."""
        return False

    # pictures that look the same

    def twins(self):
        """Groups of kept pictures that look almost the same, the one with the most pixels first."""
        file = self.folder / "looks.npz"
        if not file.exists():
            return []

        def likeness():
            with np.load(file) as stored:
                keys, looks = stored["keys"].tolist(), stored["looks"]
            shape, looks = looks[:, -1], looks[:, :-1]
            pairs = []
            for start in range(0, len(keys), 1000):
                rows, columns = np.nonzero(looks[start:start + 1000] @ looks.T >= SAME)
                rows += start
                near = (rows < columns) & (abs(shape[rows] - shape[columns]) < 0.05)
                pairs += [(keys[a], keys[b]) for a, b in zip(rows[near], columns[near])]
            return pairs

        shown, loose = {p["key"]: p for p in self.first() if p["state"] != "drop"}, set(self.about.get("loose", []))
        first = {}
        for a, b in self.cached("twins", [file], likeness):
            if a in shown and b in shown and not (a in loose and b in loose):
                head = first.get(a, a)
                first.setdefault(a, head)
                old = first.get(b)
                if old is None:
                    first[b] = head
                elif old != head:
                    first.update({key: head for key, value in first.items() if value == old})
        groups = {}
        for key, head in first.items():
            groups.setdefault(head, []).append(key)
        sizes = self.sizes()
        area = lambda key: -np.prod(sizes.get(key, [0, 0]))
        return [[{"key": key, "size": sizes.get(key), "title": shown[key]["title"]} for key in sorted(keys, key=area)] for keys in groups.values()]

    def loosen(self, keys):
        """These look alike but are different pictures to the person."""
        with self.lock:
            self.about["loose"] = sorted(set(self.about.get("loose", [])) | set(keys))
            self.save()

    # the first choice

    def decide(self, items, why="picked"):
        """`items` maps pictures to "keep", "drop" or None."""
        if not all(mark in ("keep", "drop", None) for mark in items.values()):
            raise KeyError
        with self.lock:
            self._decide(items)
            for mark, said in (("keep", "up"), ("drop", "down"), (None, None)):
                self.taste.mark([key for key, m in items.items() if m == mark], 3, said, why, self.scores())

    def pass_all(self):
        """The person has looked at everything: what is still in counts as liked, and nothing is new any more."""
        with self.lock:
            fresh = [p for p in self.first() if not p["seen"]]
            if any(p["state"] == "open" for p in fresh):
                raise ValueError(t("아직 정하지 않은 그림이 있습니다."))
            self.taste.mark([p["key"] for p in fresh if p["state"] == "keep" and not p["by_hand"]], 3, "up", "passed", self.scores())
            self._see([p["key"] for p in fresh])

    # the last choice

    def final(self):
        captions = self.captions()
        looks = read(self.data / "ages.json", {})
        ages, notes = looks.get("pictures", {}), read(self.folder / "final.json", {})
        fine, seen_before = set(notes.get("fine", [])), set(notes.get("offered", []))
        checked = set(read(self.data / "tags" / "groups.json", {}).get("checked", []))
        aside = {key: kind for kind, keys in looks.get("set aside", {}).items() for key in keys}
        chosen, scores, known = self.chosen(captions), self.scores(), korean()
        ranked = sorted(scores[key]["score"] for key in chosen if key in scores)
        weak = ranked[len(ranked) * WEAK // 100] if len(ranked) >= 40 else None
        shown, nameless, costumes = [], {}, self.costumes()
        records = read(self.data / "names.json", {})  # what the person typed, for taking a rename back
        for key, entry in captions.images.items():
            characters = captions.characters(key)
            if characters is None or not self.usable(key):
                continue
            general, own = entry["tags"].get("general", {}), key in captions.own or key in captions.known
            by = self.drawn_by(key)
            typed = [re.sub(r"\s*\(.*", "", n) for n in captions.own.get(key, captions.known.get(key, []))]
            names = typed if own else [known.get(c) or known.get(caption.plain(c)) or caption.plain(c) for c in characters]
            names = list(dict.fromkeys(names))
            series = by is not None or entry["title"].startswith(OWN_SERIES)
            doubts, guess = [], []
            if ages.get(key, {}).get("unsure"):
                doubts.append("age")
            if not own and not series and key not in checked:
                guess = [known.get(caption.plain(t)) or caption.plain(t) for t, s in entry["tags"].get("character", {}).items() if UNSURE <= s < 0.95][:2]
                if not names and guess:
                    doubts.append("guess")
                elif names and people(entry["tags"]) > len(names):
                    doubts.append("names")
            doubts += [group for group in ODD if any(general.get(t, 0) >= artists.SEEN for t in artists.GROUPS[group])]
            score = scores.get(key, {}).get("score")
            if weak is not None and score is not None and score <= weak:
                doubts.append("weak")
            settled = own or series
            if not names and not settled:
                nameless[key] = general
            shown.append({"key": key, "title": entry["title"] or self.title(key), "by": by, "post": self.post(key), **({"costumes": worn[0], "dress": worn[1]} if costumes and (worn := costumes.get(self.post(key), ([], None))) else {}), "on": key in chosen, "names": names, "typed": records.get(key), "settled": settled, "guess": guess,
                          "age": ages.get(key, {}).get("age"), "unsure": bool(ages.get(key, {}).get("unsure")),
                          "doubts": doubts, "fine": key in fine, "aside": aside.get(key), "new": bool(seen_before) and key not in seen_before,
                          "score": score, "size": entry["size"], "view": caption.framing(entry["tags"]),
                          "rating": RATINGS[max(entry["tags"].get("rating", {"rating g": 1}).items(), key=lambda r: r[1])[0][-1]]})
        groups = [{"label": label, "keys": keys} for label, keys in alike.group(nameless)]
        return {"pictures": shown, "nameless": groups, "known": sorted(set(known.values()) | {n for p in shown for n in p["names"]}),
                "barred": len(captions.barred), "received": self.received()}

    def choose(self, items, why):
        """`items` maps pictures to whether they stay. `why` is "again", "ratio" or "back"."""
        if why not in ("again", "ratio", "back") or not all(isinstance(on, bool) for on in items.values()):
            raise KeyError
        with self.lock:
            captions = self.captions()
            if not all(key in captions.images for key in items):
                raise ValueError(t("모르는 그림입니다. 화면을 새로고침해 주세요."))
            self._choose(items)
            for on, mark in ((True, "up"), (False, "down")):
                self.taste.mark([key for key, o in items.items() if o == on], 5, mark, why, self.scores())

    def confirm(self, keys, fine=True):
        with self.lock:
            notes = read(self.folder / "final.json", {})
            now = set(notes.get("fine", []))
            notes["fine"] = sorted(now | set(keys) if fine else now - set(keys))
            compact(self.folder / "final.json", notes)

    def set_ages(self, items):
        """`items` maps pictures to an age, None, or {"age", "unsure"} to put back what was there."""
        records = {key: age if isinstance(age, dict) else {"age": age} for key, age in items.items()}
        if not all(look["age"] in AGES or look["age"] is None for look in records.values()):
            raise KeyError
        with self.lock:
            file = self.data / "ages.json"
            sorting = read(file, {})
            looks = sorting.setdefault("pictures", {})
            for key, look in records.items():
                if look["age"]:
                    looks[key] = {"age": look["age"], **({"unsure": True} if look.get("unsure") else {})}
                else:
                    looks.pop(key, None)
            train.write_json(file, sorting)
            self.taste.ages({key: None if look.get("unsure") else look["age"] for key, look in records.items()})  # a guess is not learned

    def offer(self):
        """Puts freshly tagged pictures into the choice for training, once."""
        with self.lock:
            notes = read(self.folder / "final.json", {})
            before = set(notes.get("offered", []))
            fresh = [key for key in self.captions().images if key not in before]
            self._offer(fresh)
            notes["offered"] = sorted(before | set(fresh))
            compact(self.folder / "final.json", notes)

    def forget_offer(self, keys):
        notes = read(self.folder / "final.json", {})
        if set(keys) & set(notes.get("offered", [])):
            notes["offered"] = sorted(set(notes["offered"]) - set(keys))
            compact(self.folder / "final.json", notes)


# ---------------------------------------------------------------- YouTube

class YouTube(Work):
    def __init__(self, name):
        super().__init__(name)
        self.base = self.data = homes.base(self.about["base"])
        self.library = review.Library(self.base)
        self.names = Names(self.base)
        self.picks = picking.Picks(self.base, self.dataset)
        self.uncut = set()  # what crop.py could not cut at the last run

    def videos(self):
        return self.library.read()

    def index(self):
        file = self.base / "cropped" / "index.json"
        return self.cached("index", [file], lambda: read(file, {"images": {}})["images"])

    def parts(self):
        return read(self.base / "crop_parts.json", {})

    def first(self):
        scores, offered, shown = self.scores(), self.offered(), []
        for video in self.videos():
            for p in video["pictures"]:
                key = f"{video['id']}/" + p["file"].replace("\\", "/").split("/")[-1]
                state = p["decision"] or ("keep" if p["status"] == "selected" else "open")
                shown.append({"key": key, "title": video["title"] or video["id"], "state": state, "by_hand": bool(p["decision"]),
                              "seen": bool(p["seen"] or p["decision"] or key in offered), "score": scores.get(key, {}).get("score")})
        return shown

    def original(self, key):
        if not self.library.folders:
            self.library.read()
        path = self.library.picture(*key.split("/", 1))
        if not path:
            raise ValueError(t("그림을 찾지 못했습니다."))
        return path

    def file(self, key):
        """The cut-out if there is one, else the frame as it was taken from the video."""
        path = self.base / "cropped" / key
        if not re.fullmatch(r"[\w-]+/[\w.]+", key):
            raise ValueError(t("그림을 찾지 못했습니다."))
        return path if path.exists() else self.original(key)

    def files(self):
        return {p["key"]: self.file(p["key"]) for p in self.first() if p["state"] != "drop"}

    def sizes(self):
        return {key: entry["size"] for key, entry in self.index().items()}

    def _see(self, keys):
        frames = {}
        for key in keys:
            video, file = key.split("/")
            frames.setdefault(video, []).append(int(file[1:file.index("_")]))
        self.library.mark_seen(frames)

    def _decide(self, items):
        back = set()  # dropped before and wanted again now
        with self.library.lock:
            for key, mark in items.items():
                video, file = key.split("/")
                if video not in self.library.folders:
                    raise ValueError(t("모르는 그림입니다. 화면을 새로고침해 주세요."))
                marks, frame = self.library.saved["decisions"].setdefault(video, {}), str(int(file[1:file.index("_")]))
                if mark != "drop" and marks.get(frame) == "drop":
                    back.add(key)
                if mark:
                    marks[frame] = mark
                else:
                    marks.pop(frame, None)
            self.library._save()
        gone = {key for key, mark in items.items() if mark == "drop"}
        gone |= {key for key, entry in self.index().items() if entry.get("whole") in gone} if gone else set()
        chosen = gone & self.picks.chosen()
        if chosen:
            self.picks.save(dict.fromkeys(chosen, False))
        self.forget_offer(gone)
        if back:  # a drop took them out of the choice for training, so taking it back offers them again
            back |= {key for key, entry in self.index().items() if entry.get("whole") in back}
            with self.lock:
                notes = read(self.folder / "final.json", {})
                before = set(notes.get("offered", []))
                fresh = [key for key in self.captions().images if key in back and key not in before]
                if fresh:
                    self._offer(fresh)
                    notes["offered"] = sorted(before | set(fresh))
                    compact(self.folder / "final.json", notes)

    # cutting

    def trims(self):
        index, by_hand = self.index(), read(self.base / "crop_boxes.json", {})
        waiting, pictures = 0, []
        parts = self.parts()
        for p in self.first():
            if p["state"] == "drop":
                continue
            pieces = [index.get(crop.piece(p["key"], n)) for n in range(1, len(parts.get(p["key"], [])) + 1)]
            entry = index.get(p["key"]) or (pieces[0] if pieces else None)
            if not entry:
                waiting += 1
                continue
            pictures.append({"key": p["key"], "title": p["title"], "size": entry["original"], "box": None if pieces else entry["box"],
                             "parts": parts.get(p["key"]), "by_hand": p["key"] in by_hand,
                             "check": [] if p["key"] in by_hand or pieces else entry["check"]})
        return {"pictures": pictures, "strips": [], "waiting": waiting}

    def set_box(self, key, box):
        """`box` cuts there, "whole" cuts nothing, None goes back to the box that is found by itself."""
        with self.lock:
            path = self.original(key)
            file, parts = self.base / "crop_boxes.json", self.parts()
            by_hand = read(file, {})
            size = train_size(path)
            if box is None:
                by_hand.pop(key, None)
            else:
                erased = by_hand.get(key, [])[4:]
                by_hand[key] = (clean_box(box, size) if box != "whole" else [0, 0, *size]) + erased
            if parts.pop(key, None):
                train.write_json(self.base / "crop_parts.json", parts)
                self._swap(key, [key])
            train.write_json(file, by_hand)
            self._cut(key)

    def bands(self, key):
        """Where the picture could be divided, for a start."""
        image = panels.load(self.original(key))
        return {"cuts": self.about.get("cuts", {}).get(key) or panels.bands(image)[0], "size": [image.shape[1], image.shape[0]]}

    def split(self, key, cuts):
        """Divides a picture at the bands `cuts` into several; without cuts it is one picture again."""
        with self.lock:
            image, parts = panels.load(self.original(key)), self.parts()
            if cuts:
                cuts = panels.merge(cuts, image.shape[0])
                found = panels.boxes(image, cuts, panels.bands(image)[1])
                found = [box for box in found if min(box[2] - box[0], box[3] - box[1]) >= 32]
                if len(found) < 2:
                    raise ValueError(t("조각이 두 개 이상 나오게 잘라 주세요."))
                parts[key] = found
            else:
                parts.pop(key, None)
            self.about.setdefault("cuts", {})[key] = cuts or None
            self.save()
            train.write_json(self.base / "crop_parts.json", parts)
            self._swap(key, [crop.piece(key, n) for n in range(1, len(parts[key]) + 1)] if cuts else [key])
            self._cut(key)

    def _swap(self, key, fresh):
        """In the choice for training the pieces take the place of the picture, or the other way round."""
        old = {k for k in self.picks.chosen() if k == key or k.startswith(key[:-4] + "_p")}
        if old:
            self.picks.save({**dict.fromkeys(old, False), **dict.fromkeys(fresh, True)})

    def _cut(self, key):
        """Cuts one picture anew and puts it into index.json, as a full run of crop.py would."""
        file = self.base / "cropped" / "index.json"
        stored = read(file, {"version": crop.VERSION, "images": {}})
        by_hand = read(self.base / "crop_boxes.json", {})
        fresh = {}
        one = [p for p in crop.kept(self.library, True) if p[0] == key]
        for name, path, about in crop.divided(one, self.parts(), by_hand):
            state = path.stat()
            about["source"] = path.relative_to(self.base).as_posix()
            about["stamp"] = [crop.VERSION, state.st_size, int(state.st_mtime), *by_hand.get(name, [])]
            fresh[name] = {**about, **crop.cut(path, self.base / "cropped" / name, by_hand.get(name))}
        images = {}
        for k, entry in stored["images"].items():
            if k == key or entry.get("whole") == key:
                images.update(fresh)
                if k not in fresh:
                    for ending in (".png", ".txt"):
                        (self.base / "cropped" / k).with_suffix(ending).unlink(missing_ok=True)
            else:
                images[k] = entry
        images.update(fresh)
        file.parent.mkdir(exist_ok=True)
        train.write_json(file, {**stored, "images": images})

    # tags

    def captions(self):
        files = [self.base / "tags" / "tags.json", self.base / "tags" / "groups.json", self.base / "names.json", self.base / "tag_edits.json",
                 self.base / "ages.json", homes.DATA / "captions.json", homes.DATA / "my_names.json"]
        return self.cached("captions", files, lambda: caption.Captions(self.base))

    def not_cut(self):
        """Kept pictures that are not in the index: dropped before a run of crop.py, which took them out, and kept again since."""
        index = self.index()
        there = set(index) | {entry["whole"] for entry in index.values() if "whole" in entry}
        return [p["key"] for p in self.first() if p["state"] == "keep" and p["key"] not in there]

    def to_tag(self):
        tagged = read(self.base / "tags" / "tags.json", {"images": {}})["images"]
        waiting = [key for key in self.not_cut() if key not in self.uncut]  # the run cuts them first
        kept = None
        for key, entry in self.index().items():
            if entry.get("open") and kept is None:  # cut while still undecided; step 3 may have kept it since
                kept = {p["key"] for p in self.first() if p["state"] == "keep"}
            if entry.get("open") and entry.get("whole", key) not in kept:
                continue
            path = self.base / "cropped" / key
            if not path.exists() or tagged.get(key, {}).get("stamp") != prepare.stamp(path):
                waiting.append(key)
        return waiting

    def tag(self, job):
        some(job, "crop.py", "--base", self.base, "--open")
        self.uncut = set(self.not_cut())  # one that cannot be cut must not ask for another run for ever
        job.done, job.total = 0, None
        some(job, "tag.py", "--base", self.base, "--models", homes.MODELS)
        job.done, job.total, job.note = 0, None, t("캡션을 만들고 있습니다.")
        job.python("caption.py", "--base", self.base)
        self.offer()
        self.picks.sync()

    def _offer(self, keys):
        if keys:
            self.picks.save({key: True for key in keys if picking.KEY.fullmatch(key)})

    def read_tags(self):
        return self.picks.read_tags()

    def save_tags(self, items):
        self.picks.save_tags(items)

    # the last choice

    def usable(self, key):
        return key in self.index()

    def chosen(self, captions):
        return self.picks.chosen()

    def _choose(self, items):
        self.picks.save(items)

    def set_ages(self, items):
        super().set_ages(items)
        self.picks.renamed(list(items))  # a picture may have to leave, see caption.barred

    def rename(self, items):
        self.names.save(items)
        self.picks.renamed(items)

    def sync(self):
        self.picks.sync()

    # where it stands

    def counts(self):
        states = [p for p in self.first()]
        kept, waiting = sum(p["state"] == "keep" for p in states), sum(p["state"] == "open" for p in states)
        tags = self.captions().images
        chosen = self.picks.chosen()
        return {"all": len(states), "kept": kept, "open": waiting, "fresh": sum(not p["seen"] for p in states), "tagged": len(tags),
                "chosen": len(chosen & tags.keys()), "source": t("유튜브"), "cover": sorted(chosen or tags.keys())[:400:100] or [p["key"] for p in states[:4]]}

    def after_collecting(self, job):
        """Cuts the margins, makes the small copies: everything the next steps look at."""
        self.library.read()
        self.library.fetch_titles()
        some(job, "crop.py", "--base", self.base, "--open")
        job.done, job.total = 0, None
        job.python("studio/prepare.py", self.name)


# ---------------------------------------------------------------- a folder of pictures

class Folder(Work):
    def __init__(self, name):
        super().__init__(name)
        self.artist = artists.Artist(name)
        self.data = self.folder
        self.listed = 0, None, {}

    def pictures(self, unreadable=False):
        """{picture: file} of the folder, looked up again after ten seconds. Files that prepare.py could not read are left out."""
        file = self.folder / "trims.json"
        changed = file.stat().st_mtime_ns if file.exists() else None
        if time.time() - self.listed[0] > 10 or self.listed[1] != changed:
            found = artists.pictures_of(self.artist.about)
            self.unread = sorted(key for key, entry in read(file, {}).items() if entry.get("broken") and key in found)
            self.listed = time.time(), changed, found
        return self.listed[2] if unreadable else {key: path for key, path in self.listed[2].items() if key not in self.unread} if self.unread else self.listed[2]

    def site(self):
        """{picture: what the site says about it}"""
        file = self.folder / "booru.json"
        return self.cached("site", [file], lambda: read(file, {})).get("posts", {})

    def drawn_by(self, key):
        if not self.about.get("booru"):
            return None
        found = self.site().get(self.post(key), {}).get("artist", [])
        return ", ".join(found) or t("작가 미상")

    def costumes(self):
        """The site names a costume in brackets behind the name: 'asuna (bunny) (blue archive)' is one of 'asuna (blue archive)'."""
        file = self.folder / "booru.json"

        def look():
            site, wanted = self.site(), {sitetags.spaced(tag) for tag in self.about["booru"]["tags"]}
            sought = wanted & {name for post in site.values() for name in post["character"]}
            if not sought:
                return None
            # who searched for a costume means the character in it, whose plain name the site puts beside it
            plain = {name for post in site.values() for name in post["character"] if any(name == one or sitetags.costume(one, name) for one in sought)}
            plain = {name for name in plain if not any(sitetags.costume(name, other) for other in plain)}
            worn = {key: sorted({c for name in post["character"] for one in plain if (c := sitetags.costume(name, one))}) for key, post in site.items()}
            return {key: (names, None if names else dress(site[key])) for dress in [self.strange_dress(site, worn)] for key, names in worn.items()}
        return self.cached("costumes", [file], look) if self.about.get("booru") else None

    @staticmethod
    def strange_dress(site, worn):
        """A look-up for the dress that belongs to a costume: usual on its pictures and rare on those without a costume, so one there
        probably lacks the name of the costume."""
        dresses = lambda post: [tag for tag in post["general"] if tag.endswith(" dress") and sitetags.COLOUR.fullmatch(tag[:-6] + " hair")]
        groups = {}
        for key, names in worn.items():
            if len(names) < 2:
                groups.setdefault((*names, None)[0], []).append(dresses(site[key]))
        share = lambda dress, group: sum(dress in found for found in group) / max(1, len(group))
        base = groups.pop(None, [])
        strange = {dress for group in groups.values() if len(group) >= 5 for dress in {d for found in group for d in found} if share(dress, group) >= 0.4 and share(dress, base) <= 0.1}
        return lambda post: next((dress for dress in dresses(post) if dress in strange), None)

    def received(self):
        return Counter(map(self.drawn_by, self.site())) if self.about.get("booru") else {}

    def title(self, key):
        by = self.drawn_by(key)
        return f"{by} · {label(key)}" if by else label(key)

    def dated(self):
        keys = self.pictures()
        return not self.about.get("booru") and bool(keys) and sum(pixivdate.work(key) is not None for key in keys) >= len(keys) * 0.8

    def filling(self):
        """How the tagger fills up the site's tags, and what came of it."""
        captions = self.captions()
        found, rules = captions.filled, captions.blend
        return {"rules": rules, "limits": sitetags.LIMITS, "pictures": len(found), "site": sum(a for a, _ in found) / max(1, len(found)),
                "all": sum(b for _, b in found) / max(1, len(found)), "few": sum(b < rules["least"] for _, b in found)}

    def fill(self, rules):
        with self.lock:
            now = {}
            for name, (low, high) in sitetags.LIMITS.items():
                now[name] = min(high, max(low, type(sitetags.DEFAULT[name])(rules[name])))
            train.write_json(self.folder / "blend.json", now)
            self.sync()

    def original(self, key):
        path = self.pictures(unreadable=True).get(key)
        if not path:
            raise ValueError(t("그림을 찾지 못했습니다."))
        return path

    def file(self, key):
        """The piece, the trimmed copy or the picture itself."""
        piece = panels.PIECE.fullmatch(key)
        if (piece[1] if piece else key) not in self.pictures():
            raise ValueError(t("그림을 찾지 못했습니다."))
        return self.artist.path(key)

    def files(self, unreadable=False):
        return artists.materials(self.folder, self.pictures(unreadable))

    def sizes(self):
        found = {}
        for key, entry in read(self.folder / "trims.json", {}).items():
            box = entry["box"]
            found[key] = [box[2] - box[0], box[3] - box[1]] if box else entry["size"]
        for key, entry in panels.read(self.folder).items():
            found.update({name: [b[2] - b[0], b[3] - b[1]] for name, b in panels.pieces(key, entry).items()})
        return found

    def _first(self):
        return read(self.folder / "first.json", {"decisions": {}, "seen": []})

    def first(self):
        marks, scores = self._first(), self.scores()
        seen = {*marks["seen"], *marks["decisions"], *self.offered()}
        pieces = {name: name not in self.artist.about["out"] for key, entry in panels.read(self.folder).items() for name in panels.pieces(key, entry)}
        return [{"key": key, "title": self.title(key), "by": self.drawn_by(key), "post": self.post(key), "year": pixivdate.year(key), "work": pixivdate.work(key) or key, "state": marks["decisions"].get(key, "keep"), "by_hand": key in marks["decisions"],
                 "seen": key in seen, "score": scores.get(key, {}).get("score")}
                for key in artists.materials(self.folder, self.pictures(), dropped=True)
                if pieces.get(key, True) or key in seen]  # pieces without use were taken out in step 2

    def _write_first(self, marks):
        compact(self.folder / "first.json", marks)

    def _see(self, keys):
        marks = self._first()
        marks["seen"] = sorted(set(marks["seen"]) | set(keys))
        self._write_first(marks)

    def _decide(self, items):
        known, marks = {p["key"] for p in self.first()}, self._first()
        if not items.keys() <= known:
            raise ValueError(t("모르는 그림입니다. 화면을 새로고침해 주세요."))
        for key, mark in items.items():
            if mark:
                marks["decisions"][key] = mark
            else:
                marks["decisions"].pop(key, None)
        self._write_first(marks)
        if self.artist.about["ready"]:
            self.artist.sync()

    # cutting

    def trims(self):
        trims, pictures = read(self.folder / "trims.json", {}), []
        strips = [s for s in self.artist.read_panels()["strips"] if s["key"] in self.pictures()]
        tall = {s["key"] for s in strips if s["mode"] != "whole"}
        dropped = {key for key, mark in self._first()["decisions"].items() if mark == "drop"}
        for key in self.pictures():
            entry = trims.get(key)
            if entry and key not in tall and key not in dropped:
                pictures.append({"key": key, "title": self.title(key), "size": entry["size"], "box": entry["box"], "parts": None,
                                 "found": entry["found"], "by_hand": bool(entry["box"]) and entry["box"] != entry["found"],
                                 "check": ["margin"] if entry["found"] and not entry["box"] and not entry.get("left") else []})
        return {"pictures": pictures, "strips": strips, "waiting": sum(key not in trims and key not in tall for key in self.pictures()), "unread": self.unread}

    def set_box(self, key, box):
        """`box` cuts there, "found" takes the proposal, "whole" or None leaves the picture as it is."""
        self.set_boxes({key: box})

    def set_boxes(self, items):
        with self.lock:
            file = self.folder / "trims.json"
            trims = read(file, {})
            for key, box in items.items():
                entry = trims[key]
                image = artists.upright(self.original(key))[0]
                entry["size"] = list(image.size)
                box = entry["found"] if box == "found" else None if box in ("whole", None) else clean_box(box, image.size)
                entry["box"], entry["left"] = box, box is None
                target = artists.trimmed(self.folder, key)
                if box:
                    target.parent.mkdir(exist_ok=True)
                    image.crop(box).save(target, compress_level=3)
                else:
                    target.unlink(missing_ok=True)
            compact(file, trims)

    def bands(self, key):
        entry = panels.read(self.folder).get(key)
        if entry:
            return {"cuts": entry["cuts"], "size": entry["size"]}
        image = panels.load(self.original(key))
        return {"cuts": panels.bands(image)[0], "size": [image.shape[1], image.shape[0]]}

    def split(self, key, cuts):
        """Divides a picture at `cuts`; None keeps it whole and "again" cuts where the program would."""
        with self.lock:
            done = panels.read(self.folder)
            if key not in done:  # not tall, so nobody looked at it before
                path = self.original(key)
                size = train_size(path)
                done[key] = {"stamp": prepare.stamp(path), "size": size, "cuts": [], "mode": "whole", "by_hand": True, "boxes": [], "flaws": []}
                panels.write(self.folder, done)
            mode = "again" if cuts == "again" else "cut" if cuts else "whole"
            self.artist.recut(key, mode, cuts if mode == "cut" else None)
            self.listed = 0, None, {}

    def choose_pieces(self, items):
        self.artist.choose_pieces(items)

    # tags

    def captions(self):
        self.artist.load()
        return self.artist.captions

    def to_tag(self):
        tagged = read(self.folder / "tags" / "tags.json", {"images": {}})["images"]
        return [key for key, path in self.files().items() if tagged.get(key, {}).get("stamp") != prepare.stamp(path)]

    def tag(self, job):
        job.python("artists.py", "--work", self.name)
        job.note = t("캡션을 만들고 그림을 옮겨 담고 있습니다.")
        self.artist.about.update(ready=True, time=time.time())
        self.artist.save()
        self.offer()
        self.artist.sync()

    def _offer(self, keys):
        pass  # everything is in unless it was taken out

    def read_tags(self):
        return self.artist.read_tags()

    def save_tags(self, items):
        self.artist.save_tags(items)

    # the last choice

    def usable(self, key):
        return True

    def chosen(self, captions):
        return set(captions.images) - set(self.artist.about["out"])

    def _choose(self, items):
        self.artist.choose(items)

    def set_ages(self, items):
        super().set_ages(items)
        self.artist.sync()

    def rename(self, items):
        with self.lock:
            file = self.folder / "names.json"
            saved, known = read(file, {}), self.captions().images
            for key, names in items.items():
                if key not in known:
                    raise ValueError(t("모르는 그림입니다. 화면을 새로고침해 주세요."))
                if names is None:
                    saved.pop(key, None)
                else:
                    saved[key] = list(dict.fromkeys(str(n).strip() for n in names if str(n).strip()))
            train.write_json(file, saved)
            self.artist.sync()

    def sync(self):
        if self.artist.about["ready"]:
            self.artist.sync()

    # where it stands

    def counts(self):
        states = self.first()
        images = self.captions().images if self.artist.about["ready"] else {}
        chosen = self.chosen(self.captions()) if images else set()
        return {"all": len(states), "kept": sum(p["state"] == "keep" for p in states), "open": 0, "fresh": sum(not p["seen"] for p in states),
                "tagged": len(images), "chosen": len(chosen), "source": t("픽시브") if self.about.get("pixiv") else t("단부루") if self.about.get("booru") else t("폴더"),
                "cover": []}  # these may not be for every eye, so the first page shows none of them

    def after_collecting(self, job):
        """Divides tall pictures, makes the small copies and looks for blank margins."""
        self.listed = 0, None, {}
        before = self.artist.known_pieces()
        job.python("artists.py", "--cut", self.name)
        self.artist.judge(before)
        job.done, job.total = 0, None
        job.python("studio/prepare.py", self.name)


# ---------------------------------------------------------------- all of them

def train_size(path):
    with artists.Image.open(path) as image:
        turned = image.getexif().get(0x0112, 1) >= 5
        return [image.height, image.width] if turned else [image.width, image.height]


def clean_box(box, size):
    left, top, right, bottom = (round(float(n)) for n in box)
    box = [max(0, left), max(0, top), min(size[0], right), min(size[1], bottom)]
    if min(box[2] - box[0], box[3] - box[1]) < 32:
        raise ValueError(t("남는 부분이 너무 작습니다."))
    return box


_korean = None


def korean():
    """{English tag: the name to show}"""
    global _korean
    if words.now["language"] != "ko":  # the lists that come with the program hold Korean names; only the person's own stay
        return {tag: name for name, tag in read(homes.DATA / "my_names.json", {}).items()}
    files = [homes.DATA / "captions.json", homes.YOUTUBE / "characters.json", homes.DATA / "my_names.json"]
    now = [file.stat().st_mtime_ns if file.exists() else None for file in files]
    if not _korean or _korean[0] != now:
        names = {**read(files[0], {"names": {}})["names"], **read(files[2], {})}
        _korean = now, {**read(files[1], {}), **{tag: name for name, tag in names.items()}}
    return _korean[1]


def open_work(name):
    if name != train.clean_name(name) or not (SETS / name / "artist.json").exists():
        raise ValueError(t("그런 작가가 없습니다."))
    kind = read(SETS / name / "artist.json", {}).get("kind")
    return (YouTube if kind == "youtube" else Folder)(name)


class Works:
    def __init__(self):
        self.lock, self.open = threading.RLock(), {}

    def get(self, name):
        with self.lock:
            if name not in self.open:
                self.open[name] = open_work(name)
            return self.open[name]

    def all(self, hidden=False):
        """The artists on the list, or with `hidden` those taken off it. One whose card cannot be read is left out, see unreadable()."""
        found = []
        for file in sorted(SETS.glob("*/artist.json")):
            try:
                if bool(read(file, {}).get("hidden")) == hidden:
                    found.append(self.get(file.parent.name))
            except (ValueError, KeyError, AttributeError, TypeError):
                continue
        return found

    def unreadable(self):
        """{name: what is wrong} of the artists whose card cannot be read."""
        found = {}
        for file in sorted(SETS.glob("*/artist.json")):
            try:
                read(file, {}).get("hidden")
                self.get(file.parent.name)
            except (ValueError, KeyError, AttributeError, TypeError) as problem:
                found[file.parent.name] = str(problem)
        return found

    def adopt(self, fetched=()):
        """Makes a card for everything collected before this window existed. Nothing is moved or changed."""
        channels = {}
        for file in homes.YOUTUBE.glob("channels/*/channel.json"):
            channel = read(file, {})
            channels[channel.get("name") or file.parent.name] = len(channel.get("videos", {}))
        known = [train.read_json(file) for file in SETS.glob("*/artist.json")]
        # a record that cannot be read may be that card, so then none is made
        if channels and all(about is not None and about.get("base") != "." for about in known):
            name = first = train.clean_name(max(channels, key=channels.get))
            number = 2
            while any((SETS / name / record).exists() for record in ("artist.json", "set.json")):  # another artist has the name
                end = f"-{number}"
                name, number = first[:60 - len(end)].rstrip(" .") + end, number + 1
            (SETS / name).mkdir(parents=True, exist_ok=True)
            train.write_json(SETS / name / "artist.json", {"kind": "youtube", "base": ".", "step": 7, "time": time.time()})
            self.adopt_choices(self.get(name))
        for file in SETS.glob("*/set.json"):
            if not (file.parent / "artist.json").exists():
                try:
                    about = read(file, {})
                except ValueError:  # cut off; the window opens without it
                    continue
                train.write_json(file.parent / "artist.json", {"kind": "folder", "step": 5 if about.get("ready") else 2, "time": about.get("time", 0)})
        for artist in fetched:
            try:
                self.folder(Path(artist["folder"]), artist["name"], artist["id"], hidden_too=False)
            except (ValueError, KeyError, AttributeError, TypeError):  # a record that cannot be read may be that card, so then none is made
                continue

    def adopt_choices(self, work):
        """The decisions made in the pages before become the first material for the taste and the ages."""
        first = work.first()
        states = {p["key"]: p for p in first}
        sorting = read(work.base / "ages.json", {})
        chosen, proposed = work.picks.chosen(), set(sorting.get("proposed", []))
        by_hand = [p for p in first if p["by_hand"]]
        work.taste.mark([p["key"] for p in by_hand if p["state"] == "keep"], 3, "up", "earlier", {})
        work.taste.mark([p["key"] for p in by_hand if p["state"] == "drop"], 3, "down", "earlier", {})
        work.taste.mark(sorted(key for key in chosen if key in states and (not proposed or key not in proposed)), 5, "up", "earlier", {})
        work.taste.mark(sorted(proposed - chosen), 5, "down", "earlier, reason unknown", {})
        work.taste.ages({key: look["age"] for key, look in sorting.get("pictures", {}).items() if not look.get("unsure")})
        compact(work.folder / "final.json", {"fine": [], "offered": sorted(work.captions().images)})

    def free_name(self, wanted):
        wanted = train.clean_name(wanted) or t("작가")
        name, number = wanted, 2
        while (SETS / name).exists() or (DATASETS / name).exists():
            end = f"-{number}"  # the whole name stays within what clean_name lets through
            name, number = wanted[:60 - len(end)].rstrip(" .") + end, number + 1
        return name

    def youtube(self, name):
        with self.lock:
            name = self.free_name(name)
            folder = SETS / name
            folder.mkdir(parents=True)
            if (homes.YOUTUBE / "characters.json").exists():
                (folder / "characters.json").write_bytes((homes.YOUTUBE / "characters.json").read_bytes())
            train.write_json(folder / "artist.json", {"kind": "youtube", "base": f"artists/{name}", "step": 1, "time": time.time()})
            return self.get(name)

    def booru(self, root, name, search):
        """The card for these keywords, made with `search` if there is none. Without keywords each day has a card, and each name of it."""
        with self.lock:
            cards = [w for w in self.all() + self.all(hidden=True) if w.about.get("booru")]
            alike = lambda w: sorted(w.about["booru"]["tags"]) == sorted(search["tags"]) and (bool(search["tags"]) or w.about["booru"].get("day") == search["day"] and w.name == train.clean_name(name))
            work = next(filter(alike, cards), None)
            if not work:
                base, name, number = Path(root), self.free_name(name), 2
                place = base / name
                while place.exists() and any(place.iterdir()):
                    place, number = base / f"{name}-{number}", number + 1
                work = self.folder(place, name)
                work.about["booru"] = search
            work.about["hidden"] = False
            work.save()
            return work

    def folder(self, source, name, pixiv=None, hidden_too=True, only=None):
        """The artist whose pictures lie in `source`, or are the files `only` in it; a card is made if there is none."""
        source = Path(source)
        with self.lock:
            for file in SETS.glob("*/set.json"):
                if read(file, {}).get("source") == str(source) and read(file, {}).get("only") == only and (file.parent / "artist.json").exists():
                    work = self.get(file.parent.name)
                    if work.about.get("hidden") and hidden_too or pixiv and not work.about.get("pixiv"):
                        work.about.update(hidden=False, pixiv=pixiv or work.about.get("pixiv"))
                        work.save()
                    return work
            name = self.free_name(name)
            folder = SETS / name
            folder.mkdir(parents=True)
            train.write_json(folder / "set.json", {"source": str(source), "out": [], "placed": {}, "ready": False, "time": time.time(),
                                                   **({"only": only} if only else {})})
            train.write_json(folder / "artist.json", {"kind": "folder", "pixiv": pixiv, "step": 1, "time": time.time()})
            return self.get(name)
