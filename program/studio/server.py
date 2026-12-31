"""Everything the screens ask for. One address, one process; what takes long runs through jobs.py."""
from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
import traceback
import urllib.parse
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import artists
import collect
import exams
import panels
import pixiv
import recipes
import review
import homes
import net
import train
import train_setup
from studio import booru, checkpoints, comfy, compare, erase, report, tagwords, trash
from studio.jobs import Failed, Jobs
from studio.works import HERE, STEPS, Folder, Works, korean, read
from studio import words
from studio.words import t
from tag import spaced

PORT = 8770
SCREENS = Path(__file__).resolve().parent / "screens"
QUALITY = homes.MODELS / "quality"
KINDS = {".html": "text/html; charset=utf-8", ".svg": "image/svg+xml", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".png": "image/png"}
LEFT = homes.DATA / "artists" / "unfinished.json"   # the jobs that ran or waited last
TAG_MB, SCORE_MB = 3000, 4000   # graphics memory that must be free
OLD_PAGES = {8765: "review.bat", 8766: "train.bat", 8767: "artists.bat", 8768: "pixiv.bat"}


class Fetcher(pixiv.Fetcher):
    """The pixiv part of step 1; tells the studio when an artist has been fetched."""
    after = staticmethod(lambda artist: None)

    def _fetch(self, artist, job):
        result = super()._fetch(artist, job)
        if job["new"] or job["old"]:  # also when an earlier run broke off after the last picture
            self.after(artist)
        return result


class Studio:
    def __init__(self):
        for folder in (artists.SETS, artists.DATASETS):
            folder.mkdir(exist_ok=True)
        self.works, self.jobs, self.trainer = Works(), Jobs(), train.Trainer()
        self.jobs.begun = lambda artist: self.finish(artist, False)
        self.fetcher = Fetcher()
        self.fetcher.after = lambda artist: self.collected(self.works.folder(Path(artist["folder"]), artist["name"], artist["id"]))
        self.fetcher.login.scheme.clean()
        self.works.adopt(self.fetcher.artists)
        self.crashed = report.watch()
        self.characters, self.show, self.leave = None, lambda: None, lambda yes: None  # `show` brings the window to the front, `leave` closes it
        self.wanted = None  # a tag handed over by Frame Search until the window takes it
        self.left, self.checked, self.closing = read(LEFT, []), (None, None), threading.Event()
        self.booru_lock = threading.RLock()  # for the wishes that stand in line behind a fetch
        self.keeping, self.queued = threading.Lock(), None  # the list of jobs as last written
        self.saving = 0  # saves the page has not sent yet, see lib.js
        self.old = [bat for port, bat in OLD_PAGES.items() if answers(port)]
        threading.Thread(target=self.remember, daemon=True).start()

    # step 1

    def new_artist(self, address, name, amount, trial, limit):
        """One field for every source: the address says where the pictures are."""
        address = address.strip().strip('"')
        if "pixiv" in address or address.isdigit():
            if not pixiv.installed() or not pixiv.logged_in() or self.fetcher.login.expired:
                raise ValueError(t("픽시브에 먼저 로그인해 주세요."))
            user = self.fetcher.add(address, name)
            found = self.fetcher.get(user)
            work = self.works.folder(Path(found["folder"]), found["name"], user)
            self.fetcher.start(user, trial, limit)
        elif re.search(r"youtu\.?be|^@", address):
            if not collect.video_of(address):
                try:
                    collect.shorts_tab(address)
                except collect.Stop as problem:
                    raise ValueError(str(problem))
            work = self.works.youtube(name or youtube_name(address))
            work.about["address"] = address
            work.save()
            self.collect(work, address, amount, False)
        elif Path(address).is_absolute():
            return self.from_folder(address, name)
        else:
            raise ValueError(t("유튜브 채널이나 영상 주소, 픽시브 작가 주소, 또는 그림이 있는 폴더를 넣어 주세요."))
        return work

    def from_booru(self, tags, name, order, nsfw, amount, without, days=0):
        """Pictures that a site finds for keywords, from many illustrators, or just those of the last `days`."""
        if order not in booru.ORDERS or days not in booru.DAYS:
            raise KeyError
        tags = booru.checked(tags, nsfw, days)
        booru.unwanted(without, tags)
        named = name or ", ".join(re.sub(r" \(.*", "", spaced(tag)) or spaced(tag) for tag in tags) or t("단부루 {0}", time.strftime("%m-%d"))
        work = self.works.booru(Path(self.fetcher.folder).parent / "danbooru", named, {"tags": tags, "order": order, "days": days, "nsfw": nsfw, "amount": 0, **({} if tags else {"day": time.strftime("%Y-%m-%d")})})
        self.more_booru(work, order, nsfw, amount, without, days, tags)
        return work

    def more_booru(self, work, order, nsfw, amount, without, days=0, tags=None):
        """`amount` more pictures than there are now; while others are still coming, the wish stands in line behind them.
        `tags` are the keywords of this wish alone: those of the card stay, by them the first page finds it."""
        if order not in booru.ORDERS or days not in booru.DAYS:
            raise KeyError
        own = work.about["booru"]["tags"]
        tags = booru.checked(own if tags is None else tags, nsfw, days)
        if own and not tags:
            raise ValueError(t("찾을 키워드를 하나 이상 넣어 주세요."))
        without = booru.unwanted(without, tags)
        wish = {"tags": tags, "order": order, "days": days, "nsfw": nsfw, "without": without, "count": amount}
        with self.booru_lock:
            waiting = work.about["booru"].setdefault("next", [])
            if self.jobs.busy(work.name, "booru"):
                waiting.append({**wish, "id": max([w["id"] for w in waiting], default=0) + 1})
                work.save()
            else:
                self.wish(work, wish)
                self.fetch_booru(work)

    @staticmethod
    def wish(work, wish):
        """This is what is fetched now."""
        work.about["booru"].update(seek=wish.get("tags", work.about["booru"]["tags"]), order=wish["order"], days=wish.get("days", 0), nsfw=wish["nsfw"], without=wish["without"], amount=min(booru.MOST, len(work.site()) + wish["count"]))
        work.save()

    def drop_booru(self, work, number):
        with self.booru_lock:
            work.about["booru"]["next"] = [wish for wish in work.about["booru"].get("next", []) if wish["id"] != number]
            work.save()

    def line_booru(self, work):
        """Goes on with those in line after a stop."""
        with self.booru_lock:
            waiting = work.about["booru"].get("next")
            if waiting and not self.jobs.busy(work.name, "booru"):
                self.wish(work, waiting.pop(0))
                self.fetch_booru(work)

    def fetch_booru(self, work):
        name = work.name

        def run(job):
            before = len(work.site())
            try:
                while True:
                    job.python("studio/booru.py", name, read=lambda line: setattr(job, "note", line))
                    with self.booru_lock:
                        now = self.works.get(name)  # the list may have been read anew
                        if not now.about["booru"].get("next"):
                            job.kind = "booru done"  # from here on a new wish begins a job of its own
                            return
                        self.wish(now, now.about["booru"]["next"].pop(0))
            finally:
                now = self.works.get(name)
                if len(now.site()) > before or now.about.get("step", 1) < 2 and now.site():
                    self.collected(now)
        self.jobs.add(name, "booru", t("단부루에서 받기"), "net", run)

    def from_folder(self, folder, name=""):
        folder = Path(folder)
        if not folder.is_dir():
            raise ValueError(t("그런 폴더가 없습니다."))
        folder = folder.resolve()
        if any(folder == own or own in folder.parents or folder in own.parents for own in (artists.SETS, artists.DATASETS)):
            raise ValueError(t("프로그램이 쓰는 폴더입니다. 받아 온 그림이 있는 폴더를 골라 주세요."))
        if not artists.pictures_in(folder)[0]:
            raise ValueError(t("이 폴더에는 그림(png, jpg, webp)이 없습니다."))
        work = self.works.folder(folder, name or folder.name)
        self.collected(work)
        return work

    def from_files(self, files):
        files = [Path(file).resolve() for file in files]
        if any(file.suffix.lower() not in train.PICTURES or not file.is_file() for file in files):
            raise ValueError(t("그림(png, jpg, webp) 파일만 고를 수 있습니다."))
        folder = Path(os.path.commonpath([file.parent for file in files]))
        if any(folder == own or own in folder.parents for own in (artists.SETS, artists.DATASETS)):
            raise ValueError(t("프로그램이 쓰는 폴더입니다. 받아 온 그림이 있는 폴더를 골라 주세요."))
        work = self.works.folder(folder, folder.name, only=sorted(file.relative_to(folder).as_posix() for file in files))
        self.collected(work)
        return work

    def more_files(self, work, files):
        """Adds files to an artist made of single files; they have to lie in the same folder."""
        source = Path(work.artist.about["source"])
        files = [Path(file).resolve() for file in files]
        if any(source not in file.parents or file.suffix.lower() not in train.PICTURES for file in files):
            raise ValueError(t("처음 고른 그림과 같은 폴더에 있는 그림만 더 넣을 수 있습니다: {0}", source))
        work.artist.about["only"] = sorted({*work.artist.about["only"], *(file.relative_to(source).as_posix() for file in files)})
        work.artist.save()
        self.collected(work)

    def more(self, work, address, amount, older, trial, limit):
        if work.kind == "folder":
            if work.about.get("pixiv"):
                self.fetcher.start(work.about["pixiv"], trial, limit)
            else:
                self.collected(work)
        else:
            self.collect(work, address, amount, older)

    def collect(self, work, address, amount, older):
        def run(job):
            def follow(line):
                found = review.STEP.match(line)
                if found:
                    job.done, job.total, job.note = int(found[1]) - 1, int(found[2]), found[3]

            single = bool(address) and collect.video_of(address)
            options = [] if single or not amount else ["--recent", "0", "--older", amount] if older else ["--recent", amount]
            known = bool(list((work.base / "channels").glob("*/channel.json")))
            try:
                job.python("collect.py", *options, "-o", work.base / "channels", *([] if known and not address and not older else [
                    "--", *(address or self.channels(work)).split()]), read=follow)
            finally:
                if work.first():
                    self.collected(work)
        self.jobs.add(work.name, "collect", t("유튜브에서 모으기"), "net", run, address=address, amount=amount, older=older)

    @staticmethod
    def channels(work):
        found = [read(file, {}).get("url", "") for file in (work.base / "channels").glob("*/channel.json")]
        return " ".join(found) or work.about.get("address", "")

    def collected(self, work):
        """New pictures are in: cut, make small copies, then score them. The person need not wait for it."""
        def run(job):
            work.after_collecting(job)
            work.reach(2)
            if self.can_score():
                self.score(work)
        self.jobs.add(work.name, "prepare", t("여백과 긴 그림 살펴보기"), "cpu", run)

    # steps 3 and 4

    @staticmethod
    def can_score():
        return train_setup.PYTHON.exists() and (QUALITY / "vision.safetensors").exists()

    def score(self, work):
        if not self.can_score():
            raise ValueError(t("품질 채점 모델이나 굽기 환경이 아직 설치되지 않았습니다."))

        def run(job):
            listed = work.folder / "score_list.json"
            train.write_json(listed, [[key, str(path)] for key, path in work.files().items()])
            try:
                job.run(train_setup.PYTHON, "-X", "utf8", "-u", HERE / "studio" / "scoring.py", listed, work.folder)
            finally:
                listed.unlink(missing_ok=True)
        self.jobs.add(work.name, "score", t("품질 점수 매기기"), "gpu", run, SCORE_MB)

    def tag(self, work):
        def run(job):
            work.tag(job)
            work.reach(5)
        self.jobs.add(work.name, "tag", t("태그 달기"), "gpu", run, TAG_MB)

    # step 6

    def bake(self, work, name, strength, passes, prompts, kind="style", base="anima", card=16, look=False, file=None, out=()):
        name = train.clean_name(name)
        if not name:
            raise ValueError(t("LoRA 이름을 적어 주세요."))
        if (train.LORAS / name).exists():
            raise ValueError(t("'{0}'은 이미 있습니다. 다른 이름을 적어 주세요.", name))
        if base not in recipes.BASES or strength not in recipes.BASES[base]["strengths"] or kind not in recipes.KINDS or card not in recipes.CARDS:
            raise KeyError
        bake_on(base, file)
        lacks = train_setup.missing(base)
        if lacks:
            raise ValueError(t("굽기 준비가 덜 됐습니다: {0}", ", ".join(t(lack) for lack in lacks)))
        if self.jobs.busy(work.name, "tag"):
            raise ValueError(t("태그를 다 단 뒤에 구워 주세요."))

        def run(job):
            work.sync()
            bake_on(base, file)  # another one may have been put in line on another checkpoint since
            self.trainer.start(work.dataset, name, strength, min(200, max(1, passes)), prompts, kind, base, card, look, out)
            work.reach(7)
        self.jobs.add(work.name, "bake", t("{0} 굽기", name), "gpu", run, recipes.BASES[base]["needs"][recipes.BASES[base]["cards"][card][0]],
                      name=name, strength=strength, passes=passes, prompts=prompts, kind=kind, base=base, card=card, look=look, file=file, out=list(out))

    def bake_again(self, name, light):
        """Goes on with a LoRA whose training broke off."""
        plan = train.read_json(train.LORAS / name / "plan.json")
        if not plan or not train.unfinished(train.LORAS / name):
            raise ValueError(t("이어서 구울 LoRA가 없습니다."))
        needs = recipes.BASES[plan.get("base", "anima")]["needs"]
        self.jobs.add(re.split(r"[\\/]", plan["source"])[-1], "bake", t("{0} 이어서 굽기", name), "gpu", lambda job: self.trainer.again(name, light),
                      needs[min(plan.get("light", 0) + bool(light), len(needs) - 1)], name=name, light=light)

    def fetch_model(self, work, base):
        """The model file of a base, from the page of those who made it."""
        def run(job):
            job.note = t("7GB쯤 됩니다. 끊겨도 받은 데서부터 이어서 받습니다.")
            job.python("train_setup.py", "--base", base)
        self.jobs.add(work.name, "model", t("{0} 모델 받기", t(recipes.BASES[base]["label"])), "net", run, base=base)

    # when the program or the computer went down

    def remember(self):
        """Keeps on disk what is running and waiting, so that it can go on after a crash."""
        count = 0
        while not self.closing.wait(1):
            count += 1
            if self.old and count % 5 == 0:  # the warning goes when they are closed
                self.old = [bat for port, bat in OLD_PAGES.items() if bat in self.old and answers(port)]
            self.keep_queue()

    def keep_queue(self, last=False):
        """Writes what is running and waiting. `last` is the writing when the program closes, after which there is no other."""
        with self.keeping:
            if self.closing.is_set() and not last:
                return
            now = [{"artist": job.artist, "kind": job.kind, "title": job.title, "again": job.again} for job in self.jobs.all()]
            with self.fetcher.lock:  # its worker takes one out of the line before it calls it its job
                fetching = self.fetcher.job
                line = ([(fetching["id"], fetching["trial"])] if fetching else []) + list(self.fetcher.waiting)
            for user, trial in line:
                now.append({"artist": self.fetcher.get(user)["name"], "kind": "fetch", "title": t("픽시브에서 받기"), "again": {"id": user, "trial": trial}})
            if now != self.queued and not self.left:
                self.queued = now
                try:
                    train.write_json(LEFT, now)
                except OSError:  # a full disk; the next change tries again
                    self.queued = None

    def go_on(self, go):
        """The person's answer to what was left: do it now, or let it be."""
        broken = self.broken()
        if broken and go:  # before the others: it was running when they still waited
            self.bake_again(broken["name"], broken["memory"])
        elif broken:
            train.write_json(train.JOB, {**train.read_json(train.JOB), "later": True})
        left, self.left = self.left, []
        for task in left if go else []:
            again, kind = task["again"], task["kind"]
            try:
                if kind == "fetch":
                    self.fetcher.start(again["id"], again["trial"])
                    continue
                if kind == "bake" and "light" in again:
                    self.bake_again(again["name"], again["light"])
                    continue
                work = self.works.get(task["artist"])
                if kind == "collect":
                    # what was listed is remembered in channel.json, so older ones need not be asked for a second time
                    listed = any(v["status"] == "waiting" for f in (work.base / "channels").glob("*/channel.json") for v in read(f, {})["videos"].values())
                    self.collect(work, *(("", 0, False) if listed else (again["address"], again["amount"], again["older"])))
                elif kind == "bake":
                    self.bake(work, again["name"], again["strength"], again["passes"], again["prompts"], again.get("kind", "style"), again.get("base", "anima"), again.get("card", 16), again.get("look", False), again.get("file"), again.get("out", ()))
                elif kind == "model":
                    self.fetch_model(work, again["base"])
                else:
                    {"booru": self.fetch_booru, "prepare": self.collected, "score": self.score, "tag": self.tag}[kind](work)
            except (ValueError, KeyError) as problem:  # one that is not possible any more must not hold up the others
                print(f"{task['title']}: {problem}", flush=True)

    def broken(self):
        """The training that broke off, unless the person already said to leave it."""
        job = train.read_json(train.JOB)
        if not job or job.get("later") or job.get("stopped") or any(j.kind == "bake" for j in self.jobs.all()) or train.alive(job["pid"]):
            return None
        if self.checked[0] != job["pid"]:
            state = self.trainer.state()
            failed = state and state["state"] == "failed" and train.unfinished(train.LORAS / job["name"])
            self.checked = job["pid"], {"name": job["name"], "step": state["resume"], "steps": state["plan"]["steps"], "memory": state["memory"], "log": report.masked("\n".join(state["log"][-30:]))} if failed else None
        return self.checked[1]

    def baking(self):
        """The training that runs now or ran last, with the artist it belongs to."""
        job = self.trainer.state()
        if job:
            job["artist"] = re.split(r"[\\/]", job["plan"]["source"])[-1]
            job["model"] = checkpoints.special(job["plan"])
        return job

    def baked(self):
        """Only what the bar at the top shows."""
        job = train.read_json(train.JOB)
        if not job or not train.alive(job["pid"]):
            return None
        plan = train.read_json(train.LORAS / job["name"] / "plan.json") or {}
        status = train.read_json(train.LORAS / job["name"] / (job["name"] + "_run") / "status.json") or {}
        return {"name": job["name"], "asking": train.waits(train.LORAS / job["name"]), "step": (status.get("progress") or {}).get("global_step", 0), "steps": plan.get("steps"),
                "state": status.get("state", "starting"), "artist": re.split(r"[\\/]", plan.get("source", ""))[-1]}

    # what is shown

    def state(self):
        fetching = self.fetcher.job
        job = None
        if fetching:
            artist = self.fetcher.get(fetching["id"])
            job = {"number": "pixiv" + fetching["id"], "artist": artist["name"], "kind": "fetch", "title": t("픽시브에서 받기"), "line": "net", "state": "working",
                   "done": fetching["new"] + fetching["old"] if fetching["most"] else fetching["works"], "total": fetching["most"] or fetching["all"], "error": "", "asked": fetching["asked"], "held": False, "failed": fetching["failed"],
                   "note": t("픽시브가 쉬라고 해서 {0}까지 기다립니다.", fetching["pause"]) if fetching["pause"] else t("새로 받은 그림 {0}장", f"{fetching['new']:,}")}
        found = self.jobs.state()
        for shown in found["jobs"]:
            if shown["kind"] == "booru":
                shown["next"] = self.works.get(shown["artist"]).about["booru"].get("next", [])
        return {"app": "frameforge", "jobs": [job] * bool(job) + found["jobs"], "past": found["past"], "ended": found["ended"],
                "free": self.jobs.free(), "bake": self.baked(), "old": self.old, "wanted": bool(self.wanted),
                "left": [{"artist": task["artist"], "title": task["title"]} for task in self.left], "broken": self.broken(), "crashed": bool(self.crashed)}

    def cards(self):
        shown = []
        # one damaged record must not take the whole list away; what is wrong stands where the source would
        nothing = lambda problem: {"all": 0, "kept": 0, "open": 0, "fresh": 0, "tagged": 0, "chosen": 0, "cover": [], "loras": 0, "source": problem}
        for work in sorted(self.works.all(), key=lambda w: -w.about.get("time", 0)):
            try:
                counts = {"loras": len(compare.of_artist(work.dataset)), **work.counts()}
            except Exception as problem:
                report.keep(traceback.format_exc())
                counts = nothing(str(problem) if isinstance(problem, ValueError) else type(problem).__name__)
            shown.append({"name": work.name, "kind": work.kind, "step": min(work.about.get("step", 1), 7), "pixiv": work.about.get("pixiv"), "done": bool(work.about.get("done")), **counts})
        shown += [{"name": name, "kind": "folder", "step": 1, "pixiv": None, "done": False, **nothing(problem)} for name, problem in self.works.unreadable().items()]
        return shown

    def removed(self):
        """The artists taken off the list. One whose pictures cannot be read any more is named all the same."""
        shown = []
        for work in sorted(self.works.all(hidden=True), key=lambda w: -w.about.get("time", 0)):
            try:
                about = {"all": work.counts()["all"], "loras": len(compare.of_artist(work.dataset))}
            except Exception:
                report.keep(traceback.format_exc())
                about = {}
            shown.append({"name": work.name, **about})
        return shown

    def finish(self, name, on):
        """A finished artist stands apart on the first page until there is something to do for him or her again."""
        if on and (self.jobs.busy(name) or (self.baked() or {}).get("artist") == name):
            raise ValueError(t("이 작가의 일이 끝난 뒤에 마쳐 주세요."))
        try:
            work = self.works.get(name)
        except ValueError:  # a training can outlive the card of its artist
            return
        with work.lock:
            if bool(work.about.get("done")) != on:
                work.about["done"] = on
                work.save()

    def about(self, work):
        return {"name": work.name, "kind": work.kind, "step": work.about.get("step", 1), "pixiv": work.about.get("pixiv"), "taught": work.taste.count(),
                "scored": len(work.scores()), "can_score": self.can_score(), "source": work.artist.about["source"] if work.kind == "folder" else self.channels(work),
                "dataset": str(work.dataset), "single": work.kind == "folder" and "only" in work.artist.about, "dated": work.dated(),
                "booru": self.searched(work) if work.about.get("booru") else None, **work.counts()}

    @staticmethod
    def searched(work):
        found = read(work.folder / "booru.json", {})
        return {**work.about["booru"], "words": [spaced(tag) for tag in work.about["booru"]["tags"]], "have": len(found.get("posts", {})), "all": found.get("all", False),
                "young": len(found.get("young", [])), "illustrators": len(work.received())}

    def suggest(self, text):
        """Tags of the site for what is typed; names that only this program knows in Korean come first."""
        text = text.strip()
        if not text:
            return []
        found = booru.suggest(text)
        own = {tag.replace(" ", "_") for tag, name in korean().items() if text.replace(" ", "") in name.replace(" ", "")} - {entry["tag"] for entry in found}
        there = booru.known(sorted(own)[:50]) if own else {}
        return ([{"tag": tag, "count": there[tag], "kind": "character"} for tag in sorted(there, key=there.get, reverse=True) if not booru.barred_word(tag)] + found)[:10]

    def search(self, text):
        """Character tags the tagger knows, for a name that has no English one yet."""
        if self.characters is None:
            import tag
            file = homes.MODELS / "tagger" / "haruka" / tag.MODEL.files[1]
            self.characters = [tag.spaced(name) for name, kind in tag.MODEL.labels(file) if kind == "character"] if file.exists() else []
        words = text.lower().replace("_", " ").split()
        found = [name for name in self.characters if all(word in name for word in words)] if words else []
        return sorted(found, key=lambda name: (not name.startswith(words[0]), len(name)))[:30]

    def close(self):
        self.closing.set()  # first, so that what is stopped now is still remembered
        self.keep_queue(last=True)
        self.jobs.close()
        self.fetcher.close()


def typed_boxes(boxes):
    """The boxes for test prompts as the baking screen keeps them (exams.boxes)."""
    kept = []
    for box in boxes:
        if isinstance(box, int):
            kept.append(box)
        elif isinstance(box, list) and str(box[1]).strip():
            kept.append([int(box[0]), str(box[1]).strip()])
        elif isinstance(box, str) and box.strip():
            kept.append(box.strip())
    return kept[:train.PROMPTS]


def said(prompts):
    """The test prompts of the baking screen without the empty ones."""
    return [str(p).strip() for p in prompts if str(p).strip()][:train.PROMPTS]


def bake_on(base, file):
    """The checkpoint a work was set to, when another work has chosen a different one for the same base since."""
    now = train_setup.find_models(base).get("checkpoint") if file else None
    if file and (not now or now.resolve() != Path(file).resolve()):
        checkpoints.use(file, base)


def limits(data):
    """How far back a pixiv artist is fetched: {"recent": pictures} or {"since": year}, {} for everything."""
    kind, number = str(data.get("reach") or ""), data.get("number")
    if kind not in ("recent", "since"):
        return {}
    return {kind: min(100000, max(1, int(number))) if kind == "recent" else min(time.localtime().tm_year, max(2007, int(number)))}


def answers(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=0.3) as reply:
            return "프레임 포지".encode() in reply.read(3000)
    except (OSError, ValueError):
        return False


def youtube_name(address):
    """How the card is called when the person gave no name."""
    handle = re.search(r"@([^/?#\s]+)", address)
    if handle:
        return unquote(handle[1])
    video = collect.video_of(address)
    if video:
        try:
            with net.urlopen(f"https://www.youtube.com/oembed?format=json&url=https://www.youtube.com/watch?v={video}", timeout=10) as reply:
                return json.load(reply)["author_name"]
        except (OSError, ValueError, KeyError):
            pass
    return t("유튜브 작가")


# the tag page takes the shared colours of the window (tokens.css) over its own
THEME = """<style>{}:root{{--card:var(--pan);--keyink:var(--on);--bad:var(--hot)}}
.main{{background:var(--go);color:var(--on-go);border-color:var(--go)}}.sub{{font-size:var(--t-s)}}#back{{display:none}}.pic{{background:var(--dk)!important}}</style></head>"""


class Handler(train.Handler):
    def picture(self, path):
        """Asked again every time, but only sent again when the file has changed."""
        state = path.stat()
        mark = f'"{state.st_size}-{state.st_mtime_ns}"'
        fresh = self.headers.get("If-None-Match") != mark
        body = path.read_bytes() if fresh else b""
        self.send_response(200 if fresh else 304)
        self.send_header("Content-Type", train.KINDS.get(path.suffix.lower(), "image/jpeg"))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "private, no-cache")
        self.send_header("ETag", mark)
        self.end_headers()
        try:
            self.wfile.write(body)
        except ConnectionError:  # scrolled past
            pass

    def do_GET(self):
        if not self.local():
            return self.reply({"error": "local only"}, code=403)
        address = urlsplit(self.path)
        query = {key: values[0] for key, values in parse_qs(address.query).items()}
        try:
            return self.get(address.path, query)
        except (KeyError, IndexError):
            self.reply({"error": t("잘못된 요청입니다.")}, code=400)
        except (ValueError, OSError) as problem:
            self.reply({"error": str(problem)}, code=404)
        except Exception as problem:  # a mistake of the program: the person sees it instead of an empty screen
            report.keep(traceback.format_exc())
            self.reply({"error": f"{type(problem).__name__}: {problem}", "unexpected": True}, code=500)

    def shown(self, path, query):
        """The file behind a picture that can be looked at in full size."""
        if path == "/sample":
            return train.LORAS / Path(query["lora"]).name / "sample" / Path(query["file"]).name
        work = self.server.studio.works.get(query["name"])
        if path == "/original":
            return compare.original(query["lora"], work.dataset, int(query["row"]), int(query["at"]))
        if path == "/large":
            return work.original(query["key"]) if "raw" in query else work.file(query["key"])
        raise KeyError(path)

    def get(self, path, query):
        studio = self.server.studio
        work = studio.works.get(query["name"]) if query.get("name") else None
        if path == "/" or path.startswith("/screens/"):
            file = SCREENS / ("index.html" if path == "/" else Path(path).name)
            if file.suffix not in KINDS or not file.is_file():
                return self.reply({"error": "not found"}, code=404)
            return self.reply(file.read_bytes(), KINDS[file.suffix])
        if path == "/tags":
            spoken = json.dumps({"language": words.now["language"], "words": words.now["words"]}, ensure_ascii=False).replace("<", "\\u003c")
            page = (HERE / "tags_page.html").read_text(encoding="utf-8").replace("</head>", f"<script>window.WORDS={spoken}</script>{THEME.format((SCREENS / 'tokens.css').read_text(encoding='utf-8'))}", 1)
            return self.reply(page.encode(), KINDS[".html"])
        if path == "/small":
            return self.picture(work.small(query["key"], "raw" in query))
        if path in ("/large", "/sample", "/original"):
            return self.picture(self.shown(path, query))
        if path == "/strip":
            return self.picture(panels.small(work.folder, query["key"]))
        if path == "/example" and query.get("path") in self.server.examples:
            return super().picture(Path(query["path"]))
        answer = {"/api/state": studio.state, "/api/words": lambda: {**words.now, "now": words.now["language"], "languages": words.LANGUAGES, "ready": words.ready(), "outside": words.OUTSIDE},
                   "/api/artists": studio.cards, "/api/hidden": studio.removed, "/api/pixiv": studio.fetcher.state, "/api/bake": studio.baking,
                  "/api/suggest": lambda: studio.suggest(query["text"]),
                  "/api/tagwords": lambda: tagwords.search(query["text"], self.server.learnt.get(query["name"], {}), korean()), "/api/named": lambda: booru.named(query["text"]), "/api/filling": lambda: work.filling(),
                  "/api/costumes": lambda: booru.costumes(query.get("tags", "").split()),
                  "/api/found": lambda: booru.count(query.get("tags", "").split(), query["nsfw"] == "true", int(query.get("days", 0))),
                  "/api/about": lambda: studio.about(work), "/api/first": lambda: work.first(), "/api/trims": lambda: work.trims(),
                  "/api/twins": lambda: work.twins(), "/api/bands": lambda: work.bands(query["key"]), "/api/totag": lambda: len(work.to_tag()),
                  "/api/tags": lambda: self.tags(work), "/api/final": lambda: work.final(), "/api/characters": lambda: studio.search(query["text"]),
                  "/api/log": lambda: studio.jobs.log(int(query["number"])), "/api/form": lambda: self.form(work),
                  "/api/advice": lambda: train.character_prompts(train.read_folder(work.dataset)[0], exams.split(query.get("out", ""))), "/api/checkpoints": lambda: checkpoints.find(read(work.folder / "bake.json", {}).get("files", {}).values() if work else ()),
                  "/api/loras": lambda: [{"name": l["plan"]["name"], "pictures": l["plan"]["pictures"], "steps": l["plan"]["steps"], "started": l["plan"]["started"], "base": recipes.BASES[l["plan"].get("base", "anima")]["label"], "model": checkpoints.special(l["plan"]),
                                          "files": len(l["files"])} for l in compare.of_artist(work.dataset)],
                  "/api/compare": lambda: compare.table(query["lora"], work.dataset, read(work.folder / "compare.json", {}).get(query["lora"], {}))}.get(path)
        if not answer:
            return self.reply({"error": "not found"}, code=404)
        self.reply(answer())

    def tags(self, work):
        """The page for tags (tags_page.html) with the pictures at the addresses of this window."""
        found = work.read_tags()
        name = urllib.parse.quote(work.name, safe="")
        for picture in found["pictures"]:
            asked = f"?name={name}&key={urllib.parse.quote(picture['key'], safe='')}"
            picture.update(small="/small" + asked, large="/large" + asked)
        return {**found, "title": work.name}

    def form(self, work):
        work.sync()
        typed = read(work.folder / "bake.json", {})
        about, made = train.describe(work.dataset, typed.get("out")), compare.of_artist(work.dataset)
        captions = list(train.read_folder(work.dataset)[0].values())
        self.server.learnt[work.name] = exams.counted({n: exams.split(text) for n, text in enumerate(captions)})
        about.update(exams.costumes(captions, work.about.get("booru", {}).get("without", []) if work.kind == "folder" else []))
        saved = typed.get("prompts") if "prompts" in typed else None if "boxes" in typed else about["last"]
        if "boxes" not in typed and saved is not None:  # plain texts from before the boxes were kept one by one
            filled = exams.old_fill(captions + [about_["caption"] for l in made for about_ in (train.read_json(train.LORAS / l["plan"]["name"] / "images.json") or {}).values()])
            filled |= {text for out in (typed.get("out"), None) for whole in (True, False) for text in train.character_prompts(train.read_folder(work.dataset)[0], out, whole)} | set(about["advised"]["style"])
            typed["boxes"] = exams.boxes(saved, filled)
        self.server.examples.update(about["examples"])
        memory, bases = self.server.studio.jobs.total(), {}
        if typed.get("lora"):
            typed["lora"] = train.free_name(typed["lora"])
        for base, says in recipes.BASES.items():
            models, own = train_setup.find_models(base), typed.get("files", {}).get(base)
            if own and Path(own).is_file():
                models["checkpoint"] = Path(own)
            bases[base] = {**{key: says[key] for key in ("label", "seconds", "picture", "mb", "needs")}, "cards": {size: says["cards"][size][0] for size in recipes.CARDS},
                           "recipes": {kind: recipes.recommend(base, kind, about["count"]) for kind in recipes.KINDS},
                           "name": train.free_name(work.name + says["suffix"]), "missing": [train_setup.MODELS[key][1] for key, path in models.items() if path is None and key in train_setup.MODELS],
                           "file": str(models["checkpoint"].resolve()) if models.get("checkpoint") else None}
        return {**about, "typed": typed, "sets": read(homes.DATA / "prompt_sets.json", {}), "missing": train_setup.lacking(), "free": self.server.studio.jobs.free(), "memory": memory, "card": recipes.card(memory), "bases": bases,
                "base": made[0]["plan"].get("base", "anima") if made else "anima",
                "kind": made[0]["plan"].get("kind", "style") if made else "character" if work.kind == "folder" and work.about.get("booru", {}).get("tags") else "style",
                "loras": [l["plan"]["name"] for l in made],
                "unfinished": [self.broken_off(f.parent) for f in train.LORAS.glob("*/plan.json") if train.unfinished(f.parent)
                               and re.split(r"[\\/]", read(f, {}).get("source", ""))[-1] == work.name]}

    @staticmethod
    def broken_off(folder):
        found = train.states(folder)
        return {"name": folder.name, "step": found[0][0] if found else 0, "steps": read(folder / "plan.json", {})["steps"]}

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if not self.local() or self.headers.get("Content-Type") != "application/json":
            return self.reply({"error": "local only"}, code=403)
        try:
            self.reply(self.post(self.path, json.loads(raw)) or {"ok": True})
        except (KeyError, TypeError, AttributeError, IndexError, json.JSONDecodeError):
            self.reply({"error": t("잘못된 요청입니다.")}, code=400)
        except (ValueError, OSError, Failed) as problem:
            self.reply({"error": str(problem)}, code=400)
        except Exception as problem:
            report.keep(traceback.format_exc())
            self.reply({"error": f"{type(problem).__name__}: {problem}", "unexpected": True}, code=500)

    def post(self, path, data):
        studio = self.server.studio
        jobs, fetcher = studio.jobs, studio.fetcher
        if path == "/api/code":  # the end of a pixiv login, see pixiv.Scheme
            return fetcher.login.code(data["text"])
        if path == "/api/reveal":  # the folder of a picture, with the picture marked
            address = urlsplit(str(data["src"]))
            file = self.shown(address.path, {key: values[0] for key, values in parse_qs(address.query).items()}).resolve()
            if not file.is_file():
                raise ValueError(t("그림을 찾지 못했습니다."))
            if os.name == "nt":
                subprocess.Popen(f'explorer /select,"{file}"')
            return None
        if path == "/api/language":
            return words.use(str(data["code"]))
        if path == "/api/reread":
            return studio.works.adopt(fetcher.artists)
        if path == "/api/saving":
            studio.saving = int(data["waiting"])
            return None
        if path == "/api/leave":
            return studio.leave(bool(data["yes"]))
        if path == "/api/show":
            return studio.show()
        if path == "/api/wanted":  # a tag from Frame Search for the keyword box; nothing is fetched by this
            tag = str(data["tag"])
            if not re.fullmatch(r"[^\s,]{1,150}", tag) or tag not in booru.known([tag]) or booru.barred_word(tag):
                raise ValueError(t("단부루에 없는 태그입니다: {0}", tag[:150]))
            studio.wanted = tag
            studio.show()
            return {"took": True}
        if path == "/api/taken":  # the window takes it, and learns which tags in its box are characters
            tag, studio.wanted = studio.wanted, None
            return {"tag": tag, "others": booru.characters([str(one) for one in data["box"]], tag) if tag else []}
        if path == "/api/pixiv":
            what = data["what"]
            if what in ("login", "install", "cancel"):
                if what == "login" and (not pixiv.installed() or fetcher.setting):
                    raise ValueError(t("받기 프로그램을 먼저 설치해야 합니다."))
                return {"login": fetcher.login.start, "install": fetcher.install, "cancel": fetcher.login.cancel}[what]()
            if what == "move":
                return fetcher.move(data["folder"])
            raise KeyError
        if path == "/api/job":
            if str(data["number"]).startswith("pixiv"):
                return fetcher.stop(data["number"][5:])
            if data["what"] == "stop":
                return jobs.stop(data["number"])
            jobs.find(data["number"]).force = True
            return None
        if path == "/api/new":
            return {"name": studio.new_artist(str(data["address"]), str(data["name"]).strip(), min(500, max(1, int(data["amount"]))), bool(data["trial"]), limits(data)).name}
        if path == "/api/booru":
            order, nsfw, amount = str(data["order"]), bool(data["nsfw"]), min(booru.MOST, max(1, int(data["amount"])))
            without, days = list(data.get("without") or []), int(data.get("days") or 0)
            if data.get("name") and data.get("more"):
                return studio.more_booru(studio.works.get(data["name"]), order, nsfw, amount, without, days, data.get("tags"))
            return {"name": studio.from_booru(data["tags"], str(data["name"]).strip(), order, nsfw, amount, without, days).name}
        if path == "/api/booruline":  # drop one wish of the line, or go on with it
            work = studio.works.get(data["name"])
            return studio.drop_booru(work, int(data["drop"])) if "drop" in data else studio.line_booru(work)
        if path == "/api/pick":
            work = studio.works.get(data["name"]) if data.get("name") else None  # more files for this artist
            if work and "only" not in work.artist.about:
                raise KeyError
            chosen = train.pick_folder(work.artist.about["source"] if work else Path.home(), *(
                (t("쓸 그림 고르기 (Ctrl이나 Shift를 누르면 여러 장)"), t("그림")) if work or data.get("files") else (t("그림이 있는 폴더 고르기"),)))
            if not chosen:
                return {"name": None}
            if work:
                studio.more_files(work, chosen)
            else:
                work = studio.from_files(chosen) if data.get("files") else studio.from_folder(chosen)
            return {"name": work.name}
        if path == "/api/english":
            name, tag = str(data["korean"]).strip(), str(data["tag"]).strip().lower()
            if not name or not tag or "," in name + tag:
                raise ValueError(t("이름을 읽을 수 없습니다."))
            train.write_json(homes.DATA / "my_names.json", {**read(homes.DATA / "my_names.json", {}), name: tag})
            return None
        if path == "/api/promptset":  # test prompts under a name, for every work
            title, sets = str(data["title"]).strip()[:60], read(homes.DATA / "prompt_sets.json", {})
            sets.pop(title, None)
            if not data.get("drop"):
                if not title or not said(data["prompts"]):
                    raise ValueError(t("이름과 태그를 먼저 적어 주세요."))
                sets = {title: said(data["prompts"]), **sets}
            train.write_json(homes.DATA / "prompt_sets.json", sets)
            return {"sets": sets}
        if path == "/api/report":
            return {"text": report.write(studio, str(data["step"]), str(data["name"]), str(data["seen"]))}
        if path == "/api/goon":
            return studio.go_on(bool(data["go"]))
        if path == "/api/again":
            return studio.bake_again(str(data["lora"]), bool(data["light"]))
        if path == "/api/command":
            if data["command"] not in ("pause", "resume", "stop", "go"):
                raise KeyError
            return studio.trainer.command(data["command"])
        if path == "/api/checkpoint":  # look closely at one: from the list, or picked from the disk
            if data.get("path"):
                return checkpoints.check(str(data["path"]))
            folder = next((f / "checkpoints" for f in train_setup.comfy_folders() if (f / "checkpoints").is_dir()), Path.home())
            chosen = train.pick_folder(folder, t("SDXL 계열 체크포인트 고르기"), t("모델"), [".safetensors"])
            return checkpoints.check(chosen[0]) if chosen else {"path": None}
        if path == "/api/comfy":
            return {"said": comfy.open_it()}
        if path == "/api/erasing":  # what would go, before anything does
            return erase.look(studio, [str(name) for name in data["names"]])
        if path == "/api/erase":
            return erase.erase(studio, [str(name) for name in data["names"]], [str(lora) for lora in data["loras"]], bool(data.get("agreed")))
        work = studio.works.get(data["name"])
        if path == "/api/more":
            return studio.more(work, str(data.get("address") or "").strip(), min(500, max(1, int(data.get("amount") or 20))), bool(data.get("older")), bool(data.get("trial")), limits(data))
        if path == "/api/hide":  # off the list, or with "on": false back onto it
            on = bool(data.get("on", True))
            if on and jobs.busy(work.name):
                raise ValueError(t("이 작가의 일이 끝난 뒤에 빼 주세요."))
            work.about["hidden"] = on
            return work.save()
        if path == "/api/done":
            return studio.finish(work.name, bool(data["on"]))
        if path == "/api/reach":
            return work.reach(min(STEPS, int(data["step"])))
        if path == "/api/decide":
            return work.decide(data["items"], "same" if data.get("same") else "old" if data.get("old") else "picked")
        if path == "/api/passed":
            return work.pass_all()
        if path == "/api/loosen":
            return work.loosen(data["keys"])
        if path in ("/api/box", "/api/split", "/api/found", "/api/pieces"):
            if jobs.busy(work.name, "prepare", "tag", "score"):
                raise ValueError(t("이 작가의 그림을 살펴보거나 태그를 다는 중입니다. 끝난 뒤에 고쳐 주세요."))
            if path == "/api/box":
                return work.set_box(data["key"], data["box"])
            if path == "/api/split":
                return work.split(data["key"], data["cuts"])
            if not isinstance(work, Folder):
                raise KeyError
            return work.set_boxes(dict.fromkeys(data["keys"], "found" if data["on"] else None)) if path == "/api/found" else work.choose_pieces(data["items"])
        if path == "/api/score":
            return studio.score(work)
        if path == "/api/tag":
            return studio.tag(work)
        if path == "/api/tags":
            return work.save_tags(data["items"])
        if path == "/api/filling":
            return work.fill(data["rules"])
        if path == "/api/choose":
            return work.choose(data["items"], data["why"])
        if path == "/api/confirm":
            return work.confirm(data["keys"], bool(data["fine"]))
        if path == "/api/ages":
            return work.set_ages(data["items"])
        if path == "/api/names":
            return work.rename(data["items"])
        if path == "/api/typed":  # what is typed on the baking screen, None where the recommended value stands
            pick = lambda key, make: None if data.get(key) is None else make(data[key])
            return train.write_json(work.folder / "bake.json", {
                **{key: pick(key, make) for key, make in (("base", str), ("kind", str), ("lora", str), ("strength", str), ("passes", int), ("card", int), ("look", bool), ("boxes", typed_boxes), ("out", lambda tags: [str(tag) for tag in tags]))},
                "files": {str(base): str(file) for base, file in data["files"].items()}})
        if path == "/api/bake":
            prompts = said(data["prompts"])
            return studio.bake(work, str(data["lora"]), str(data["strength"]), int(data["passes"]), prompts, str(data["kind"]), str(data["base"]), int(data["card"]), bool(data.get("look")), data.get("file"), [str(tag) for tag in data.get("out", [])])
        if path == "/api/model":
            base = str(data["base"])
            if base not in train_setup.CHECKPOINTS:
                raise KeyError
            return studio.fetch_model(work, base) if data["what"] == "fetch" else checkpoints.use(str(data["path"]), base)
        if path == "/api/approve":
            return {"file": compare.approve(str(data["lora"]), data["step"], bool(data["on"]))}
        if path == "/api/discard":
            lora = str(data["lora"])
            waiting = [job.again.get("name") for job in studio.jobs.all() if job.kind == "bake"]
            if data.get("approved") and not data["keep"] and Path(lora).name == lora and (train.LORAS / lora / "plan.json").exists():
                copies = erase.approved(train.LORAS / lora)
                answer = compare.discard(lora, [], waiting)
                trash.throw(copies)
                return answer
            return compare.discard(lora, data["keep"], waiting)
        if path == "/api/original":
            file = work.folder / "compare.json"
            chosen = read(file, {})
            chosen.setdefault(str(data["lora"]), {})[str(int(data["row"]))] = int(data["at"])
            return train.write_json(file, chosen)
        if path == "/api/open":
            folder = {"dataset": work.dataset, "approved": compare.APPROVED,
                      "source": Path(work.artist.about["source"]) if work.kind == "folder" else work.base / "channels",
                      "lora": train.LORAS / Path(str(data.get("lora", ""))).name}[data["what"]]
            if os.name == "nt" and folder.is_dir():
                os.startfile(folder)
            return None
        raise KeyError


def serve(port=PORT):
    """The running server, or None when the port is taken."""
    try:
        server = train.Server(("127.0.0.1", port), Handler)
    except OSError:
        return None
    pixiv.RECEIVER = port
    words.use()
    server.examples = set()
    server.learnt = {}  # {work: {tag: training pictures}}, for the suggestions
    server.studio = Studio()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
