"""One local page that turns a folder of an artist's pictures into a folder ready for train.py.

    python artists.py          opens http://127.0.0.1:8767 in the browser

The person chooses a folder and presses one button; tags and captions are made on this computer.
The pictures in that folder are only read. Every artist gets
artists/<name>/set.json        where the pictures are, which ones were taken out, what was put into datasets/
artists/<name>/tags/tags.json  the tags with their scores, as tag.py stores them
artists/<name>/thumbs/         small copies for the page
artists/<name>/panels/         the panels of tall webtoon-like pictures, which are divided before the tagging, see panels.py
artists/<name>/first.json, trims.json, trimmed/   the first choice and the margins cut off in the program window
artists/<name>/booru.json, blend.json   tags that came along from a site, see sitetags.py
artists/<name>/tag_edits.json  the person's own changes to the tags, see edits.py
datasets/<name>/               a copy of every picture that stays, with its caption as .txt; train.py lists it
"""
from __future__ import annotations

import argparse
import filecmp
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import cv2
import numpy as np
from PIL import Image, ImageOps

import tag
import homes
import train
import edits
import panels
import pixivdate
import safe
import sitetags
from caption import Captions, barred

HERE = Path(__file__).resolve().parent
SETS = homes.DATA / "artists"
DATASETS = homes.DATA / "datasets"
PORT = 8767
AGE = max(path.stat().st_mtime for path in HERE.glob("*.py"))  # a newer program takes over from an idle older one
THUMB = 420        # long side of the small copies
SAVE_EVERY = 200   # pictures between two saves, so that an interrupted run continues from there
SAME = 0.95        # likeness from which two pictures count as versions of one
SMALL = 768        # a shorter side below this gives a blurry LoRA
LONG = 2.5         # long side / short side
SEEN = 0.5         # score from which a tag puts a picture into one of the groups below
GROUPS = {"comic": ("comic", "4koma", "multiple views"), "grey": ("monochrome", "greyscale", "sketch", "lineart"),
          "chibi": ("chibi", "chibi only"), "empty": ("no humans", "text focus")}
# Shorts never have these; on an artist's pictures they must be named, or the LoRA draws them by itself.
NAMED_HERE = {"signature", "watermark", "artist name", "twitter username", "sketch", "lineart", "border", "white border",
              "black border"}


def pictures_in(folder):
    """{path below the folder: file} of every picture, and how many other files there are."""
    found, other = {}, 0
    for path in sorted(folder.rglob("*"), key=pixivdate.in_order):
        if path.is_file():
            if path.suffix.lower() in train.PICTURES:
                found[path.relative_to(folder).as_posix()] = path
            elif path.suffix.lower() in (".gif", ".zip", ".psd", ".bmp", ".avif", ".jfif", ".tif", ".tiff"):
                other += 1
    return found, other


def pictures_of(about):
    """{picture: file} of an artist: the whole folder, or only the files that the person chose in it."""
    source = Path(about["source"])
    if "only" in about:
        return {key: source / key for key in sorted(about["only"], key=pixivdate.in_order) if (source / key).is_file()}
    return pictures_in(source)[0] if source.is_dir() else {}


def stamp(path):
    state = path.stat()
    return [state.st_size, int(state.st_mtime)]


def upright(path):
    """The picture as people see it, in RGB, and whether the file itself differs from that."""
    with Image.open(path) as image:
        image.load()
        turned = image.getexif().get(0x0112, 1) != 1
        if turned:
            image = ImageOps.exif_transpose(image)
        clear = image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info
        if clear:
            image = image.convert("RGBA")
            clear = image.getchannel("A").getextrema()[0] < 255
        if clear:  # trainers would show whatever colour hides behind the transparent parts
            back = Image.new("RGBA", image.size, "white")
            image = Image.alpha_composite(back, image)
        return image.convert("RGB"), turned or clear


def say(**words):
    """Tells the page how far this process is."""
    print("@" + json.dumps(words), flush=True)


def uncut(folder, files):
    """The tall pictures that were not looked at yet, and whether any were divided or wait for a decision."""
    done = panels.read(folder)
    fresh = [key for key, path in files.items() if done.get(key, {}).get("stamp") != stamp(path) and panels.tall(path) > panels.MAYBE]
    return fresh, any(entry["mode"] != "normal" for key, entry in done.items() if key in files)


def trimmed(folder, key):
    """The copy without its blank margins, for pictures that have a box in trims.json."""
    return folder / "trimmed" / (hashlib.md5(key.encode()).hexdigest() + ".png")


def materials(folder, files, dropped=False):
    """{key: file} of what gets tagged: pieces of tall pictures and trimmed copies take the place of the originals.
    What was dropped in the first choice (first.json) is left out unless `dropped`."""
    marks = {} if dropped else (train.read_json(folder / "first.json") or {}).get("decisions", {})
    trims = train.read_json(folder / "trims.json") or {}
    found = {key: path for key, path in panels.materials(folder, files).items() if marks.get(key) != "drop"}
    for key in found:
        if trims.get(key, {}).get("box") and trimmed(folder, key).exists():
            found[key] = trimmed(folder, key)
    return found


def small(folder, key):
    return folder / "thumbs" / (hashlib.md5(key.encode()).hexdigest() + ".jpg")


# ---------------------------------------------------------------- dividing tall pictures, in a process of its own

def cut(name):
    """Divides every new or changed tall picture of one artist. Needs no graphics card."""
    folder = SETS / name
    about = train.read_json(folder / "set.json")
    if not Path(about["source"]).is_dir():  # a drive that is not plugged in: not the same as an emptied folder
        say(new=0)
        return
    files = pictures_of(about)
    done = panels.read(folder)
    fresh, _ = uncut(folder, files)
    done = {key: entry for key, entry in done.items() if key in files and entry["stamp"] == stamp(files[key])}
    failed = 0
    say(done=0, total=len(fresh))
    for at, key in enumerate(fresh, 1):
        try:
            done[key] = panels.divide(folder, key, files[key], stamp(files[key]))
        except Exception as problem:  # one bad file must not end the run
            failed += 1
            print(f"나누지 못한 그림: {key} ({type(problem).__name__})", flush=True)
        if at % 20 == 0:
            panels.write(folder, done)
        say(done=at, total=len(fresh), failed=failed)
    panels.write(folder, done)
    panels.tidy(folder, done)
    say(new=sum(done[key]["mode"] != "normal" for key in fresh if key in done))


# ---------------------------------------------------------------- tagging, in a process of its own

def work(name):
    """Tags every new or changed picture of one artist. The graphics card is free again when it ends."""
    folder = SETS / name
    files = materials(folder, pictures_of(train.read_json(folder / "set.json")))
    index = folder / "tags" / "tags.json"
    index.parent.mkdir(exist_ok=True)
    (folder / "thumbs").mkdir(exist_ok=True)
    old = train.read_json(index) or {}
    before = old.get("images", {}) if old.get("model") == tag.MODEL.repo else {}
    images, waiting = {}, []
    for key, path in files.items():
        mark = stamp(path)
        if before.get(key, {}).get("stamp") == mark and small(folder, key).exists():
            images[key] = before[key]
        else:
            waiting.append((key, path, mark))

    def save():
        safe.write(index, json.dumps({
            "model": tag.MODEL.repo, "floor": tag.FLOOR, "thresholds": tag.MODEL.thresholds,
            "images": {key: images[key] for key in files if key in images}}, ensure_ascii=False, separators=(",", ":")))

    say(done=0, total=len(waiting))
    failed = 0
    if waiting:
        tagger = tag.Tagger(homes.MODELS)
        say(done=0, total=len(waiting), gpu=tagger.gpu)

        def load(job):
            key, path, mark = job
            try:
                image, changed = upright(path)
                tensor = tagger.prepare(image)
                about = {"title": "", "size": list(image.size), "stamp": mark, "changed": changed}
                image.thumbnail((THUMB, THUMB))
                image.save(small(folder, key), quality=85)
                return about, tensor
            except Exception as problem:  # one bad file must not end the run
                return problem

        with ThreadPoolExecutor(4) as pool:
            for at in range(0, len(waiting), tagger.batch):
                jobs = waiting[at:at + tagger.batch]
                ready = []
                for job, result in zip(jobs, pool.map(load, jobs)):
                    if isinstance(result, Exception):
                        failed += 1
                        print(f"읽지 못한 그림: {job[0]} ({type(result).__name__})", flush=True)
                    else:
                        ready.append((job[0], *result))
                if ready:
                    tensors = [tensor for *_, tensor in ready]
                    tensors += [tensors[-1]] * (tagger.batch - len(tensors))
                    for (key, about, _), tags in zip(ready, tagger.run(tensors)):
                        images[key] = {**about, "tags": tags}
                done = at + len(jobs)
                if done // SAVE_EVERY > at // SAVE_EVERY:
                    save()
                say(done=done, total=len(waiting), failed=failed)
    save()
    wanted = {small(folder, key).name for key in images}
    for path in (folder / "thumbs").glob("*.jpg"):
        if path.name not in wanted:
            path.unlink()


# ---------------------------------------------------------------- one artist

class ArtistCaptions(Captions):
    """With tags from a site they are the base: its characters, series and rating hold, and the tagger fills in."""
    def __init__(self, base):
        self.site = (train.read_json(base / "booru.json") or {}).get("posts", {})
        super().__init__(base)
        self.rules["drop"] = [t for t in self.rules["drop"] if t not in NAMED_HERE]
        self.blend = {**sitetags.DEFAULT, **(train.read_json(base / "blend.json") or {})}
        self.filled = []  # (site tags, all tags) of every picture that has some from the site
        if self.site:
            self.rules["threshold"] = self.blend["sure"]
        for key, entry in self.images.items():
            if key in self.site:
                tags = sitetags.blend(self.site[key], entry["tags"], self.blend, self.wanted)
                self.images[key] = {**entry, "tags": tags}
                self.filled.append((sum(map(self.wanted, self.site[key]["general"])), sum(map(self.wanted, tags["general"]))))

    def origin(self, key):
        """What the site says about the picture, or about the tall one that this is a piece of."""
        part = panels.PIECE.fullmatch(key)
        return self.site.get(part[1] if part else key)

    def bars(self, key, tags, age):
        site = self.origin(key)
        if not site:
            return super().bars(key, tags, age)
        both = {**tags.get("general", {}), **dict.fromkeys(site["general"], 1.0)}
        return any(barred({"general": both, "rating": rating}, age) for rating in ({"rating " + site["rating"]: 1.0}, tags.get("rating", {"rating g": 1})))

    def characters(self, key):
        if key in self.site and self.site[key]["character"] and key not in self.own and key not in self.known:
            return list(self.site[key]["character"])
        return super().characters(key)

    def bubble(self, key):
        return key not in self.site and super().bubble(key)

    def all_series(self, key, characters):
        if key in self.site and self.site[key]["copyright"] and key not in self.own:
            return [s for s in self.site[key]["copyright"] if s != "original"]
        found = super().all_series(key, characters)
        return found + [t for t, s in self.images[key]["tags"].get("copyright", {}).items() if s >= 0.9 and t != "original"]


class Artist:
    def __init__(self, name):
        self.name = name
        self.folder = SETS / name
        self.file = self.folder / "set.json"
        self.output = DATASETS / name
        self.lock, self.reading = threading.RLock(), threading.Lock()
        self.about = train.read_json(self.file)
        self.read_at, self.captions, self.alike = None, None, {}

    def save(self):
        train.write_json(self.file, self.about)

    def path(self, key):
        if panels.PIECE.fullmatch(key):
            return panels.file(self.folder, key)
        if (train.read_json(self.folder / "trims.json") or {}).get(key, {}).get("box") and trimmed(self.folder, key).exists():
            return trimmed(self.folder, key)
        return Path(self.about["source"]) / key

    def load(self):
        """Reads the tags again if they changed."""
        index = self.folder / "tags" / "tags.json"
        with self.reading:
            now = [file.stat().st_mtime_ns if file.exists() else None for file in
                   (index, self.folder / "first.json", self.folder / "names.json", self.folder / "ages.json", homes.DATA / "my_names.json",
                    self.folder / "booru.json", self.folder / "blend.json")]
            if self.captions is None or now != self.read_at:
                captions = ArtistCaptions(self.folder)
                marks = (train.read_json(self.folder / "first.json") or {}).get("decisions", {})
                captions.images = {key: entry for key, entry in captions.images.items() if marks.get(key) != "drop"}
                self.alike = self.versions(captions.images)
                self.captions, self.read_at = captions, now

    def versions(self, images):
        """{picture: first picture that looks almost the same}, only for pictures that have such a twin."""
        keys, looks = [], []
        for key in images:
            data = small(self.folder, key)
            image = cv2.imdecode(np.fromfile(data, np.uint8), cv2.IMREAD_GRAYSCALE) if data.exists() else None
            if image is None:
                continue
            look = cv2.resize(image, (24, 24), interpolation=cv2.INTER_AREA).astype(np.float32).ravel()
            look -= look.mean()
            keys.append(key)
            looks.append(np.append(look / (np.linalg.norm(look) + 1e-6), np.log(image.shape[1] / image.shape[0])))
        if not looks:
            return {}
        looks = np.array(looks)
        shape, looks = looks[:, -1], looks[:, :-1]
        first = {}
        for i, key in enumerate(keys):
            if key in first:
                continue
            like = np.flatnonzero((looks[i + 1:] @ looks[i] >= SAME) & (abs(shape[i + 1:] - shape[i]) < 0.05)) + i + 1
            fresh = [keys[j] for j in like if keys[j] not in first]
            if fresh:
                first.update({k: key for k in (key, *fresh)})
        return first

    def groups(self, key):
        entry = self.captions.images[key]
        general, (width, height) = entry["tags"].get("general", {}), entry["size"]
        found = [name for name, tags in GROUPS.items() if any(general.get(t, 0) >= SEEN for t in tags)]
        if min(width, height) < SMALL:
            found.append("small")
        if max(width, height) > LONG * min(width, height):
            found.append("long")
        return found + ["alike"] * (key in self.alike)

    def read(self):
        with self.lock:
            self.load()
            out = set(self.about["out"])
            shown = []
            for key, entry in self.captions.images.items():
                caption = self.captions.caption(key)
                if caption is None:  # named to be left out
                    continue
                shown.append({"key": key, "name": panels.label(key), "on": key not in out, "rating": self.captions.made(key)[0], "groups": self.groups(key),
                              "first": self.alike.get(key), "size": entry["size"], "caption": caption})
            return {"name": self.name, "source": self.about["source"], "output": str(self.output), "pictures": shown}

    def targets(self):
        """{picture: its file name in datasets/}. Captions share the name, so two pictures never may.
        A name once given stays with its picture, and a picture that the program did not put there is not written over."""
        placed, plain = self.about["placed"], {}
        for key in sorted(self.captions.images):
            part = panels.PIECE.fullmatch(key)
            flat = re.sub(r'[<>:"\\|?*\x00-\x1f]', "_", (part[1] if part else key).replace("/", "__"))
            stem, end = os.path.splitext(flat)
            if part:
                stem, end = f"{stem}_{part[2]}-{part[3]}", ".png"
            digest = hashlib.md5(key.encode()).hexdigest()[:8]
            if len(stem) > 100:
                stem = stem[:80] + "_" + digest
            plain[key] = stem, ".png" if self.captions.images[key]["changed"] else end, digest
        before = {was["key"]: file for file, was in placed.items() if "key" in was}
        for key, (stem, end, digest) in plain.items():  # copies made by an earlier version, which did not note the picture
            for file in (stem + end, f"{stem}_{digest}{end}"):
                if key not in before and "key" not in placed.get(file, {"key": None}) and file not in before.values() \
                        and placed[file]["stamp"] == self.captions.images[key]["stamp"]:
                    before[key] = file
        foreign = {}
        for path in self.output.iterdir() if self.output.is_dir() else ():
            if path.suffix.lower() in train.PICTURES and path.name not in placed:
                foreign.setdefault(path.stem.lower(), []).append(path)
        names, taken = {}, set()
        for key in sorted(plain, key=lambda k: k not in before):  # those that have a name first
            stem, end, digest = plain[key]
            wanted = [os.path.splitext(before[key])[0]] if key in before else []
            wanted += [stem, f"{stem}_{digest}", *(f"{stem}_{digest}_{n}" for n in range(2, 100))]
            for name in wanted:
                if name.lower() not in taken and all(path.name == name + end and self.same(key, path) for path in foreign.get(name.lower(), ())):
                    break
            taken.add(name.lower())
            names[key] = name + end
        return names

    def same(self, key, target):
        """Whether `target` is our own copy of the picture, left there by a run that could not note it."""
        try:
            if not self.captions.images[key]["changed"]:
                return filecmp.cmp(self.path(key), target, shallow=False)
            with Image.open(target) as image:
                made = upright(self.path(key))[0]
                return image.size == made.size and image.convert("RGB").tobytes() == made.tobytes()
        except OSError:
            return False

    def sync(self):
        """Brings datasets/<name>/ in line. A caption changed there by hand becomes an edit."""
        with self.lock:
            self.load()
            self.output.mkdir(parents=True, exist_ok=True)
            out = set(self.about["out"])
            placed, now, missing = self.about["placed"], {}, 0
            earlier = {was["key"]: was for was in placed.values() if "key" in was}
            try:
                for key, file in self.targets().items():
                    if key in out:
                        continue
                    entry, target = self.captions.images[key], self.output / file
                    caption, note = self.captions.caption(key), target.with_suffix(".txt")
                    if caption is None:  # named to be left out
                        continue
                    was = placed.get(file) or earlier.get(key, {})  # the ending changes when a picture gets trimmed
                    if not was:  # so it does for a copy from an earlier version, which did not note the picture
                        like = [r for f, r in placed.items() if "key" not in r and os.path.splitext(f)[0] == os.path.splitext(file)[0]]
                        was = like[0] if len(like) == 1 else {}
                    if was.get("stamp") != entry["stamp"] or not target.exists():
                        try:
                            if entry["changed"]:
                                upright(self.path(key))[0].save(target)
                            else:
                                shutil.copyfile(self.path(key), target)
                        except FileNotFoundError:  # moved away since it was tagged
                            missing += 1
                            continue
                    current = note.read_text(encoding="utf-8") if note.exists() else None
                    if current is None or current == was.get("caption"):
                        if current != caption:
                            note.write_text(caption, encoding="utf-8")
                        now[file] = {"stamp": entry["stamp"], "caption": caption, "key": key}
                    else:
                        wanted = [t for t in (" ".join(part.split()) for part in current.split(",")) if t]
                        edits.store(self.folder, self.captions.edits, {key: edits.difference(self.captions.made(key), wanted)})
                        now[file] = {"stamp": entry["stamp"], "caption": current, "key": key}
                used = {os.path.splitext(file)[0].lower() for file in now}
                for file in placed:
                    if file not in now:
                        (self.output / file).unlink(missing_ok=True)
                        note = (self.output / file).with_suffix(".txt")
                        if os.path.splitext(file)[0].lower() not in used and note.exists() and note.read_text(encoding="utf-8") == placed[file]["caption"]:
                            note.unlink()  # one edited by hand waits here in case the picture comes back
            except BaseException:
                self.about["placed"] = {**placed, **now}  # whatever is there must stay known as ours
                self.save()
                raise
            self.about["placed"] = now
            self.save()
            return missing

    def choose(self, items):
        with self.lock:
            self.load()
            if not all(key in self.captions.images and isinstance(on, bool) for key, on in items.items()):
                raise ValueError("모르는 그림입니다. 화면을 새로고침해 주세요.")
            self.about["out"] = sorted((set(self.about["out"]) | {k for k, on in items.items() if not on})
                                       - {k for k, on in items.items() if on})
            self.save()
            self.sync()

    # the tall pictures

    def read_panels(self):
        with self.lock:
            out, shown = set(self.about["out"]), []
            for key, entry in panels.read(self.folder).items():
                if entry["mode"] == "normal":
                    continue
                parts = [{"key": name, "box": box, "flaw": flaw, "on": name not in out}
                         for (name, box), flaw in zip(panels.pieces(key, entry).items(), entry["flaws"])]
                shown.append({"key": key, "size": entry["size"], "mode": entry["mode"], "cuts": entry["cuts"],
                              "by_hand": entry["by_hand"], "pieces": parts})
            return {"name": self.name, "ready": self.about["ready"], "strips": shown}

    def judge(self, before):
        """Takes out new pieces that are probably of no use, and forgets pieces that are gone."""
        with self.lock:
            done, out = panels.read(self.folder), set(self.about["out"])
            now = {name: flaw for key, entry in done.items()
                   for name, flaw in zip(panels.pieces(key, entry), entry["flaws"])}
            out = {key for key in out if key in now or not panels.PIECE.fullmatch(key)}
            self.about["out"] = sorted(out | {name for name, flaw in now.items() if flaw and name not in before})
            self.save()

    def known_pieces(self):
        return {name for key, entry in panels.read(self.folder).items() for name in panels.pieces(key, entry)}

    def choose_pieces(self, items):
        with self.lock:
            known = self.known_pieces()
            if not all(key in known and isinstance(on, bool) for key, on in items.items()):
                raise ValueError("모르는 조각입니다. 화면을 새로고침해 주세요.")
            self.about["out"] = sorted((set(self.about["out"]) | {k for k, on in items.items() if not on})
                                       - {k for k, on in items.items() if on})
            self.save()
            if self.about["ready"]:
                self.sync()

    def recut(self, key, mode, cuts):
        """The person's own word on one tall picture: other cuts, the whole picture, or back to the start."""
        with self.lock:
            done, before = panels.read(self.folder), self.known_pieces()
            entry, path = done[key], Path(self.about["source"]) / key  # the cuts are rows of the picture itself, not of a trimmed copy
            if mode == "whole":
                done[key] = {**entry, "mode": "whole", "boxes": [], "flaws": []}
            else:
                done[key] = panels.divide(self.folder, key, path, stamp(path), cuts if mode == "cut" else None)
            panels.write(self.folder, done)
            panels.tidy(self.folder, done)
            self.judge(before)

    def read_tags(self):
        """Every picture that stays, with the tags made for it and the person's changes."""
        with self.lock:
            self.sync()
            out, name, shown = set(self.about["out"]), urllib.parse.quote(self.name, safe=""), []
            for key in self.captions.images:
                if key not in out and self.captions.made(key) is not None:  # not one named to be left out
                    asked = f"?name={name}&key={urllib.parse.quote(key, safe='')}"
                    shown.append({"key": key, "name": panels.label(key), "small": "/thumb" + asked, "large": "/picture" + asked,
                                  "made": self.captions.made(key), "edit": self.captions.edits.get(key)})
            return {"title": self.name, "back": "/?name=" + name, "pictures": shown}

    def save_tags(self, items):
        with self.lock:
            self.sync()  # first take over what was changed in the files
            if not all(key in self.captions.images for key in items):
                raise ValueError("모르는 그림입니다. 화면을 새로고침해 주세요.")
            edits.store(self.folder, self.captions.edits, items)
            self.sync()


# ---------------------------------------------------------------- all artists

class Artists:
    def __init__(self):
        self.lock = threading.Lock()
        self.open = {}
        self.process, self.job = None, None

    def get(self, name):
        if name not in self.open:
            if name != train.clean_name(name) or not (SETS / name / "set.json").exists():
                raise ValueError("그런 작가가 없습니다.")
            self.open[name] = Artist(name)
        return self.open[name]

    def list(self):
        shown = []
        for file in SETS.glob("*/set.json"):
            artist = self.get(file.parent.name)
            shown.append({"name": artist.name, "source": artist.about["source"], "count": len(artist.about["placed"]),
                          "out": len(artist.about["out"]), "strips": (artist.folder / "panels").exists(), "ready": artist.about["ready"], "time": artist.about["time"]})
        return sorted(shown, key=lambda s: -s["time"])

    def look(self, folder):
        """What the page tells about a folder before anything starts."""
        folder = Path(folder.strip().strip('"'))
        if not folder.is_absolute() or not folder.is_dir():
            raise ValueError("그런 폴더가 없습니다.")
        folder = folder.resolve()
        if any(folder == own or own in folder.parents or folder in own.parents for own in (SETS, DATASETS)):
            raise ValueError("프로그램이 쓰는 폴더입니다. 받아 온 그림이 있는 폴더를 골라 주세요.")
        files, other = pictures_in(folder)
        known = next((s["name"] for s in self.list() if s["source"] == str(folder)), None)
        name, number = train.clean_name(folder.name) or "작가", 2
        base = name
        while not known and ((SETS / name).exists() or (DATASETS / name).exists()):
            name, number = f"{base}-{number}", number + 1
        fresh, cut_before = uncut(SETS / (known or name), files)
        return {"folder": str(folder), "count": len(files), "other": other, "name": known or name, "known": bool(known),
                "tall": len(fresh), "cut": cut_before}

    def running(self):
        return self.process is not None and self.process.poll() is None or bool(self.job and self.job["state"] == "working")

    def start(self, folder, name):
        with self.lock:
            if self.running():
                raise ValueError("이미 태그를 달고 있습니다.")
            about = self.look(folder)
            if not about["tall"] and train.Trainer().running():  # dividing tall pictures does not need the GPU
                raise ValueError("지금 LoRA를 굽고 있습니다. GPU 메모리가 모자라 굽기가 멈출 수 있으니, 다 구운 뒤에 태그를 달아 주세요.")
            if not about["count"]:
                raise ValueError("이 폴더에는 그림(png, jpg, webp)이 없습니다.")
            if about["known"]:
                name = about["name"]
            else:
                name = train.clean_name(name)
                if not name:
                    raise ValueError("이름을 적어 주세요.")
                if (SETS / name).exists() or (DATASETS / name).exists():
                    raise ValueError(f"'{name}'은 이미 있습니다. 다른 이름을 적어 주세요.")
                (SETS / name).mkdir(parents=True)
                train.write_json(SETS / name / "set.json", {"source": about["folder"], "out": [], "placed": {}, "ready": False,
                                                            "time": time.time()})
            step = "cut" if about["tall"] else "work"
            self.job = {"name": name, "step": step, "new": 0, "state": "working", "done": 0, "total": None, "gpu": None, "failed": 0,
                        "log": deque(maxlen=200), "error": "", "started": time.time()}
            self.process = subprocess.Popen(
                [sys.executable, "-X", "utf8", "-u", str(HERE / "artists.py"), f"--{step}", name], cwd=HERE,
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
                creationflags=train.HIDDEN)
            before = self.get(name).known_pieces()
            threading.Thread(target=self._listen, args=(self.process, self.job, before), daemon=True).start()
            return name

    def _listen(self, process, job, before):
        for line in process.stdout:
            if line.startswith("@{"):
                job.update(json.loads(line[1:]))
            elif line.strip():
                job["log"].append(line.rstrip())
        code = process.wait()
        try:
            if job.get("asked"):
                job["state"] = "stopped"
            elif code:
                job.update(state="failed", error=("긴 그림을 나누다가" if job["step"] == "cut" else "태그를 달다가") + " 오류로 멈췄습니다.")
            elif job["step"] == "cut":
                self.get(job["name"]).judge(before)
                job["state"] = "divided"
            else:
                artist = self.get(job["name"])
                with artist.lock:
                    artist.about.update(ready=True, time=time.time())
                    artist.sync()
                job["state"] = "finished"
        except Exception as problem:
            job["log"].append(f"{type(problem).__name__}: {problem}")
            job.update(state="failed", error="그림을 datasets 폴더에 옮겨 담지 못했습니다. 디스크 공간을 확인해 주세요.")

    def recut(self, name, *change):
        with self.lock:
            if self.running() and self.job["name"] == name:
                raise ValueError("지금 이 작가의 태그를 달고 있습니다. 끝난 뒤에 고쳐 주세요.")
            self.get(name).recut(*change)

    def stop(self):
        with self.lock:
            if self.process and self.process.poll() is None:
                self.job["asked"] = True
                self.process.terminate()

    def state(self):
        job = self.job and {**self.job, "log": list(self.job["log"])}
        return {"app": "frameforge-artists", "age": AGE, "artists": self.list(), "job": job}


def open_trainer(folder):
    """The training page with this folder already chosen; starts train.py when it is not open yet."""
    address = f"http://127.0.0.1:{train.PORT}"
    if not train.already_open(address):
        subprocess.Popen([sys.executable, "-X", "utf8", str(HERE / "train.py"), "--no-browser"], cwd=HERE,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=train.HIDDEN)
        for _ in range(40):
            time.sleep(0.25)
            if train.already_open(address):
                break
        else:
            raise ValueError("굽기 화면을 열지 못했습니다. train.bat을 직접 열어 주세요.")
    return address + "/?" + urllib.parse.urlencode({"folder": str(folder)})


# ---------------------------------------------------------------- page

class Handler(train.Handler):
    def do_GET(self):
        if not self.local():
            return self.reply({"error": "local only"}, code=403)
        address = urlsplit(self.path)
        query = {key: values[0] for key, values in parse_qs(address.query).items()}
        artists = self.server.artists
        try:
            if address.path == "/":
                return self.reply((HERE / "artists_page.html").read_bytes(), "text/html; charset=utf-8")
            if address.path == "/tags":
                return self.reply((HERE / "tags_page.html").read_bytes(), "text/html; charset=utf-8")
            if address.path == "/api/tags":
                return self.reply(artists.get(query["name"]).read_tags())
            if address.path == "/api/state":
                return self.reply(artists.state())
            if address.path == "/api/panels":
                return self.reply(artists.get(query["name"]).read_panels())
            if address.path in ("/piece", "/strip"):
                artist, key = artists.get(query["name"]), query["key"]
                return self.picture((panels.file if address.path == "/piece" else panels.small)(artist.folder, key))
            if address.path == "/api/artist":
                return self.reply(artists.get(query["name"]).read())
            if address.path in ("/thumb", "/picture"):
                artist, key = artists.get(query["name"]), query["key"]
                artist.load()
                if key in artist.captions.images:
                    return self.picture(small(artist.folder, key) if address.path == "/thumb" else artist.path(key))
        except (KeyError, ValueError, OSError) as problem:
            return self.reply({"error": str(problem)}, code=404)
        self.reply({"error": "not found"}, code=404)

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if not self.local() or self.headers.get("Content-Type") != "application/json":
            return self.reply({"error": "local only"}, code=403)
        artists = self.server.artists
        try:
            data, answer = json.loads(raw), {"ok": True}
            if self.path == "/api/pick":
                chosen = train.pick_folder(Path.home())
                answer = artists.look(chosen) if chosen else {"folder": None}
            elif self.path == "/api/folder":
                answer = artists.look(data["folder"])
            elif self.path == "/api/start":
                answer = {"name": artists.start(data["folder"], str(data["name"]))}
            elif self.path == "/api/stop":
                artists.stop()
            elif self.path == "/api/choose":
                artists.get(data["name"]).choose(data["items"])
            elif self.path == "/api/pieces":
                artists.get(data["name"]).choose_pieces(data["items"])
            elif self.path == "/api/cut":
                if data["mode"] not in ("cut", "whole", "again"):
                    raise KeyError
                artists.recut(data["name"], data["key"], data["mode"], data.get("cuts"))
            elif self.path == "/api/quit":
                if artists.running():
                    raise ValueError("일하는 중입니다.")
                threading.Thread(target=self.server.shutdown, daemon=True).start()
            elif self.path == "/api/tags":
                artists.get(data["name"]).save_tags(data["items"])
            elif self.path == "/api/open":
                if os.name == "nt":
                    os.startfile(artists.get(data["name"]).output)
            elif self.path == "/api/train":
                answer = {"address": open_trainer(artists.get(data["name"]).output)}
            else:
                return self.reply({"error": "not found"}, code=404)
        except (KeyError, TypeError, AttributeError, json.JSONDecodeError):
            return self.reply({"error": "잘못된 요청입니다."}, code=400)
        except (ValueError, OSError) as problem:
            return self.reply({"error": str(problem)}, code=400)
        self.reply(answer)


def already_open(address):
    """The state of the program that is open at this address, if it is this one."""
    try:
        with urllib.request.urlopen(address + "/api/state", timeout=5) as reply:
            state = json.load(reply)
        return state if state.get("app") == "frameforge-artists" else None
    except (OSError, ValueError):
        return None


def take_over(address, port):
    """Opens the port again after an older copy of this program, opened without a window, has made room."""
    state = already_open(address)
    if not state or state.get("age", AGE) >= AGE:
        return None
    try:
        urllib.request.urlopen(urllib.request.Request(address + "/api/quit", b"{}", {"Content-Type": "application/json"}), timeout=5).close()
    except OSError:  # busy; it goes on and is shown instead
        return None
    for _ in range(20):
        time.sleep(0.25)
        try:
            return train.Server(("127.0.0.1", port), Handler)
        except OSError:
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--work", metavar="NAME", help=argparse.SUPPRESS)
    parser.add_argument("--cut", metavar="NAME", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.cut:
        cut(args.cut)
        return 0
    if args.work:
        work(args.work)
        return 0
    address = f"http://127.0.0.1:{args.port}"
    try:
        server = train.Server(("127.0.0.1", args.port), Handler)
    except OSError:
        server = take_over(address, args.port)
    if server is None:
        if not already_open(address):
            print(f"{address} 를 다른 프로그램이 쓰고 있습니다. --port 로 다른 번호를 지정해 주세요.")
            return 1
        if not args.no_browser:
            webbrowser.open(address)
        return 0
    server.artists = Artists()
    print(f"작가 그림 화면: {address}\n태그를 다는 동안에는 이 창을 닫지 마세요. 닫아도 다음에 이어서 할 수 있습니다.")
    if not args.no_browser:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        server.artists.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
