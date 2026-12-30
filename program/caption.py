"""Write the training caption of every cropped picture as a .txt file next to it, for Anima.

    python caption.py [--base <folder>]

Reads tags/tags.json (tag.py), names.json (the person's own names), tags/groups.json and
captions.json, which holds English names, series and the tags to leave out. The person's own changes
in tag_edits.json (edits.py) come last and always win.
Order: safety, count, characters, series, everything else. Tags about the drawing style
are left out on purpose, so that the style is always on. A "trigger" word in captions.json,
empty by default, would go after the series.
my_names.json holds {name: English tag} for names the person typed in the program window.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

import edits
from bubble import has_bubble
import homes
import safe
from naming import OWN, OWN_SERIES, named, read, whole
from tag import FRAMING, framing

HERE = Path(__file__).resolve().parent
COUNT = re.compile(r"(\d+)\+?(girl|boy|other)s?")
SAFETY = {"g": "safe", "s": "sensitive", "q": "nsfw", "e": "explicit"}
CHILD = {"loli", "shota", "child", "female child", "male child", "toddler", "baby", "aged down", "kindergarten uniform", "elementary school student"}
ANIMAL = re.compile(r"(cat|dog|fox|wolf) (ears|girl|boy|tail)")


def plain(tag):
    return re.sub(r" \(.*", "", tag)


def barred(tags, age=None):
    """Sexual pictures of characters who look like children never reach a training set. There is no switch for this."""
    rating = max(tags.get("rating", {"rating g": 1}).items(), key=lambda r: r[1])[0][-1]
    general = tags.get("general", {})
    young = age == "young" or any(general.get(tag, 0) >= 0.35 for tag in CHILD)
    return rating in "qe" and young or rating != "g" and max(general.get("loli", 0), general.get("shota", 0)) >= 0.35


class Captions:
    def __init__(self, base):
        self.folder = base / "cropped"
        self.images = read(base / "tags" / "tags.json", {"images": {}})["images"]
        looks = read(base / "ages.json", {}).get("pictures", {})
        self.barred = {key for key, entry in self.images.items() if self.bars(key, entry["tags"], looks.get(key, {}).get("age"))}
        self.images = {key: entry for key, entry in self.images.items() if key not in self.barred}
        self.own = {key: whole(names) for key, names in read(base / "names.json", {}).items()}
        self.known = read(base / "tags" / "groups.json", {}).get("known", {})
        self.rules = read(homes.DATA / "captions.json", {})
        korean = {k: tag for tag, k in read(base / "characters.json", {}).items()}
        # The shortest tag of a name is the character without a costume.
        tags = {}
        for entry in self.images.values():
            for tag in entry["tags"].get("character", {}):
                name = plain(tag)
                tags[name] = min(tags.get(name, tag), tag, key=lambda t: (t.count("("), len(t)))
        self.tags = tags
        self.english = {**{k: tags[tag] for k, tag in korean.items() if tag in tags}, **self.rules["names"], **read(homes.DATA / "my_names.json", {})}
        self.series = {name: series for series, names in self.rules["series"].items() for name in names}
        self.unknown = Counter()
        self.edits = edits.load(base)
        self.bubble_file = base / "tags" / "bubbles.json"  # looking for bubbles takes long, so what was seen is kept
        try:
            self.bubbles = read(self.bubble_file, {})
        except ValueError:  # half written; it is only a cache, so it is looked for again
            self.bubbles = {}
        self.looked = False

    def bars(self, key, tags, age):
        return barred(tags, age)

    def characters(self, key):
        """English character tags, or None when the person wants the picture left out."""
        entry = self.images[key]
        if key in self.own or key in self.known:
            found = []
            for typed in self.own.get(key, self.known.get(key)):
                if typed in self.rules["leave out picture"]:
                    return None
                name = re.sub(r"\s*\(.*", "", typed)
                if name in self.rules["no name"]:
                    continue
                if name.isascii():  # typed as the tag itself
                    found.append(self.tags.get(name.lower(), typed.lower()))
                    continue
                if name not in self.english:
                    self.unknown[typed] += 1
                    continue
                found.append(self.english[name])
            return list(dict.fromkeys(found))
        if entry["title"].startswith(OWN_SERIES):
            return []
        return [self.tags[name] for name in named(entry["tags"])]

    def series_of(self, character):
        if character in self.series:
            return self.series[character]
        inside = re.search(r"\(([^()]*)\)$", character)
        return inside[1] if inside else None

    def all_series(self, key, characters):
        return [s for s in map(self.series_of, characters) if s]

    def bubble(self, key):
        """Whether the caption must name a speech bubble that the tagger did not see."""
        looked = self.rules["speech bubble"]
        path = self.folder / key
        if key in looked["seen"] or key in looked["not there"] or not path.exists():
            return key in looked["seen"]
        state = path.stat()
        mark = [state.st_size, int(state.st_mtime)]
        if self.bubbles.get(key, [None])[0] != mark:
            self.bubbles[key] = [mark, bool(has_bubble(cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)))]
            self.looked = True
        return self.bubbles[key][1]

    def keep_bubbles(self):
        if self.looked:
            safe.write(self.bubble_file, json.dumps(self.bubbles, separators=(",", ":")))
            self.looked = False

    def wanted(self, tag):
        """Whether a general tag says something about the picture and not about its style or origin."""
        return tag not in self.rules["drop"] and not tag.endswith("(meme)") and not tag.startswith(tuple(self.rules["drop when it starts with"]))

    def general(self, key, characters):
        entry, limit = self.images[key], self.rules["threshold"]
        tags = entry["tags"].get("general", {})
        shown, counts, animals = [], {}, {}
        for tag, score in tags.items():  # best first
            if score < limit:
                break
            count, animal = COUNT.fullmatch(tag), ANIMAL.fullmatch(tag)
            if count:
                counts.setdefault(count[2], tag)
            elif animal:
                animals.setdefault(animal[2], []).append(tag)
            elif tag != "solo" and tag not in FRAMING and self.wanted(tag):
                shown.append(tag)
        # The tagger cannot tell these animals apart and names several at once.
        if entry["title"].startswith(OWN_SERIES):
            wolf = OWN.get("wolf") in characters
            shown += [f"wolf {part}" for part in animals if wolf and part != "boy"]
        elif "solo" in tags and tags["solo"] >= limit:
            shown += [names[0] for names in animals.values()]
        else:
            shown += [name for names in animals.values() for name in names]
        if "speech bubble" not in shown and self.bubble(key):
            shown.append("speech bubble")
        view = framing(entry["tags"])
        heads = [counts[kind] for kind in ("girl", "boy", "other") if kind in counts]
        return heads + ["solo"] * (tags.get("solo", 0) >= limit), [view] * bool(view) + shown

    def made(self, key):
        """The tags of the caption before the person's changes, or None for a picture to leave out."""
        characters = self.characters(key)
        if characters is None:
            return None
        rating = max(self.images[key]["tags"].get("rating", {"rating g": 1}).items(), key=lambda r: r[1])[0][-1]
        heads, rest = self.general(key, characters)
        series = self.all_series(key, characters)
        trigger = [self.rules["trigger"]] if self.rules["trigger"] else []
        return list(dict.fromkeys([SAFETY[rating], *heads, *characters, *series, *trigger, *rest]))

    def caption(self, key):
        tags = self.made(key)
        return None if tags is None else ", ".join(edits.merged(tags, self.edits.get(key)))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", type=Path, default=homes.YOUTUBE, help="folder that holds cropped/ and tags/")
    base = parser.parse_args().base.resolve()
    captions = Captions(base)
    folder, wanted, used, left = base / "cropped", set(), Counter(), 0
    for key in captions.images:
        text = captions.caption(key)
        if text is None:
            left += 1
            continue
        path = (folder / key).with_suffix(".txt")
        if not (folder / key).exists():
            continue
        wanted.add(path)
        used.update(captions.characters(key))
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")
    captions.keep_bubbles()
    # Captions whose picture is gone or was taken out must not stay in the training set.
    # Only names that the engine gives, and only with the tag index there to say what belongs.
    for path in folder.glob("*/f*_t*_g*.txt") if (base / "tags" / "tags.json").exists() else ():
        if path not in wanted and re.fullmatch(r"f\d+_t[\d.]+_g\d+(?:_p\d+)?\.txt", path.name):
            path.unlink()
    print("[캐릭터]")
    for name, number in used.most_common(25):
        print(f"  {name}: {number}장")
    if captions.unknown:
        print("\n영어 이름을 몰라 뺀 이름 (captions.json의 names에 추가하세요): " + ", ".join(captions.unknown))
    print(f"\n완료: 캡션 {len(wanted)}개, 이름 화면에서 제거한 그림 {left}장")
    return 0


if __name__ == "__main__":
    sys.exit(main())
