"""The pictures chosen for training, for the page /picks of review.py, and the folder made from them.

    python picking.py      brings datasets/picked/ in line with picks.json

picks.json holds {"pictures": ["<video id>/<file>", ...]}. datasets/picked/ gets a copy of each of those pictures from
cropped/ with its caption (see caption.py), all in one folder. The pictures in cropped/ and the names are never
changed; captions there only change when the person edits tags on the page /tags (see edits.py) or names on /names.

ages.json only serves the proportions shown on /picks and never reaches a caption. It holds
{"pictures": {"<video id>/<file>": {"age": one of AGES, "unsure": true}}, "set aside": {"ratio": [...], "quality": [...]},
"proposed": [...]}:
how each picture was sorted by looks, whether that was a close call, and the pictures left out only to keep the
proportions or because they are a little weaker, so that the person can look through them. "proposed" is the choice
as it was made: a chosen picture that is not in there was put in by the person and must stay when the rest is filled up.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import threading
from pathlib import Path

import edits
import homes
import safe
from caption import Captions, plain
from naming import read

HERE = Path(__file__).resolve().parent
AGES = ("young", "middle", "mature", "male")
KEY = re.compile(r"[\w-]+/f\d+_t[\d.]+_g\d+(?:_p\d+)?\.png")
OURS = re.compile(r"[\w-]{11}_f\d+_t[\d.]+_g\d+(?:_p\d+)?\.(png|txt)")  # nothing else in the folder is ever deleted


class Picks:
    def __init__(self, base, folder=None):
        self.base = base
        self.file = base / "picks.json"
        self.ages = base / "ages.json"
        self.folder = folder or homes.datasets(base) / "picked"
        self.lock = threading.Lock()

    def chosen(self):
        return set(read(self.file, {"pictures": []})["pictures"])

    def sync(self):
        """Copy what is new or changed, delete what is no longer chosen. Returns the number of pictures there."""
        with self.lock:
            self.folder.mkdir(parents=True, exist_ok=True)
            wanted = set()
            for key in self.chosen():
                picture = self.base / "cropped" / key
                caption = picture.with_suffix(".txt")
                if not picture.exists() or not caption.exists():  # dropped in the review, or "제거" as its name
                    continue
                for source in (picture, caption):
                    target = self.folder / f"{source.parent.name}_{source.name}"
                    wanted.add(target.name)
                    new, old = source.stat(), target.stat() if target.exists() else None
                    if not old or (old.st_size, int(old.st_mtime)) != (new.st_size, int(new.st_mtime)) \
                            or source == caption and source.read_bytes() != target.read_bytes():
                        shutil.copy2(source, target)
            record = self.base / "exported.json"  # what was copied where: the name pattern alone misses videos with other ids
            try:
                noted = read(record, {})
            except ValueError:
                noted = {}
            if isinstance(noted, list):  # written before the folders had a list each
                noted = {"": noted}
            place = str(self.folder)
            before = set(noted.get(place, noted.get("", [])))
            for path in self.folder.iterdir():
                if path.name not in wanted and (path.name in before or OURS.fullmatch(path.name)):
                    path.unlink()
            if wanted != before or place not in noted:
                safe.write(record, json.dumps({**noted, place: sorted(wanted)}, ensure_ascii=False))
            return len(wanted) // 2

    def read(self):
        self.sync()
        captions, chosen = Captions(self.base), self.chosen()
        korean = {tag: name for name, tag in captions.rules["names"].items()}
        known = read(self.base / "characters.json", {})
        sorting = read(self.ages, {})
        looks, aside = sorting.get("pictures", {}), sorting.get("set aside", {})
        aside = {key: kind for kind, keys in aside.items() for key in keys}
        proposed = set(sorting.get("proposed", [])) or None
        pictures = []
        for key, entry in captions.images.items():
            characters = captions.characters(key)
            if characters is not None and (self.base / "cropped" / key).exists():
                pictures.append({"key": key, "title": entry["title"], "on": key in chosen,
                                 "age": looks.get(key, {}).get("age"), "unsure": looks.get(key, {}).get("unsure", False),
                                 "aside": aside.get(key), "extra": proposed is not None and key not in proposed,
                                 "names": [korean.get(c) or known.get(plain(c), plain(c)) for c in characters]})
        return {"pictures": pictures}

    def save_ages(self, items):
        """`items` maps pictures to {"age", "unsure"}."""
        if not all(KEY.fullmatch(key) and look["age"] in AGES and isinstance(look["unsure"], bool) for key, look in items.items()):
            raise ValueError
        with self.lock:
            sorting = read(self.ages, {})
            looks = sorting.setdefault("pictures", {})
            for key, look in items.items():
                looks[key] = {"age": look["age"], **({"unsure": True} if look["unsure"] else {})}
            safe.write(self.ages, json.dumps(sorting, indent=1))

    def save(self, items):
        """`items` maps pictures to whether they are chosen."""
        if not all(KEY.fullmatch(key) and isinstance(on, bool) for key, on in items.items()):
            raise ValueError
        with self.lock:
            chosen = self.chosen()
            for key, on in items.items():
                (chosen.add if on else chosen.discard)(key)
            safe.write(self.file, json.dumps({"pictures": sorted(chosen)}, indent=1))
        self.sync()

    def read_tags(self):
        """Every chosen picture with the tags made for it and the person's changes."""
        captions, pictures = Captions(self.base), []
        for key in sorted(self.chosen()):
            made = captions.made(key) if key in captions.images and (self.base / "cropped" / key).exists() else None
            if made is not None:
                pictures.append({"key": key, "name": captions.images[key]["title"], "small": f"/cropped/{key}?small=1",
                                 "large": f"/cropped/{key}", "made": made, "edit": captions.edits.get(key)})
        captions.keep_bubbles()
        return {"title": "picked", "back": "/picks", "pictures": pictures}

    def save_tags(self, items):
        with self.lock:
            captions = Captions(self.base)
            if not all(key in captions.images and KEY.fullmatch(key) for key in items):
                raise ValueError
            edits.store(self.base, captions.edits, items)
            self._write(captions, items)
        self.sync()

    def renamed(self, keys):
        """Bring the captions in line after the person named characters on the page /names."""
        with self.lock:
            self._write(Captions(self.base), keys)
        self.sync()

    def _write(self, captions, keys):
        for key in keys:
            picture = self.base / "cropped" / key
            if key not in captions.images:  # one that the filter keeps out has no caption, so sync takes it from the folder
                if key in captions.barred:
                    picture.with_suffix(".txt").unlink(missing_ok=True)
                continue
            text = captions.caption(key)
            if text is None:  # "제거" as its name
                picture.with_suffix(".txt").unlink(missing_ok=True)
            elif picture.exists():
                picture.with_suffix(".txt").write_text(text, encoding="utf-8")
        captions.keep_bubbles()


if __name__ == "__main__":
    print(f"완료: datasets\\picked 폴더에 그림 {Picks(homes.YOUTUBE).sync()}장과 캡션이 있습니다.")
    sys.exit(0)
