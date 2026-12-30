"""Character names the tagger does not know or got wrong, for the page /names of review.py.

Reads tags/tags.json (see tag.py), tags/groups.json (pictures that a look-through found nameless or
wrong, by character, with a guess, and who is in the channel's own series) and characters.json (the tagger's names in Korean). Writes only
names.json: {"<video id>/<file>": [names]}, the complete list for that picture as the person left it.
A picture that is not in there keeps the names of the tagger.
"""
from __future__ import annotations

import json
import re
import threading

import homes
import safe

SURE = 0.95        # tag.py counts a character from this score on
COUNT = 0.35       # and trusts a tag such as 2girls from this one
# The person's own channel, in own_series.json beside captions.json; it is theirs and no part of the public copy:
# {"titles": how the titles of the channel's own series start (its characters are known), "wolf": its character whose animal parts are a wolf's}
try:
    OWN = json.loads((homes.DATA / "own_series.json").read_text(encoding="utf-8"))
except (OSError, ValueError):
    OWN = {}
OWN_SERIES = OWN.get("titles") or "\0"  # without the file: a start that no title has


def read(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def named(tags):
    """Names of the tagger without costume and series: 'belle (summer skies) (zenless ...)' is belle."""
    names = []
    for tag, score in tags.get("character", {}).items():
        name = re.sub(r" \(.*", "", tag)
        if score >= SURE and name not in names:
            names.append(name)
    for more, less in (("stelle", "trailblazer"), ("caelus", "trailblazer"), ("the herta", "herta"),
                       ("female rover", "rover"), ("evernight", "march 7th")):
        if more in names and less in names:
            names.remove(less)
    return names


def whole(names):
    """Put a name back together that was cut at a comma inside its brackets."""
    result = []
    for name in names:
        if result and result[-1].count("(") > result[-1].count(")"):
            result[-1] += ", " + name
        else:
            result.append(name)
    return result


def people(tags):
    general, total = tags.get("general", {}), 0
    for kind in ("girl", "boy"):
        total += next((n for n in range(6, 0, -1) if any(
            general.get(tag, 0) >= COUNT for tag in (f"{n}{kind}", f"{n}{kind}s", f"{n}+{kind}s"))), 0)
    return total


class Names:
    def __init__(self, base):
        self.base = base
        self.file = base / "names.json"
        self.lock = threading.Lock()
        self.saved = {key: whole(names) for key, names in read(self.file, {}).items()}
        self.korean = read(base / "characters.json", {})
        self.tagged = None, {}

    def _tags(self):
        path = self.base / "tags" / "tags.json"
        try:
            stamp = path.stat().st_mtime_ns
        except FileNotFoundError:
            return {}
        if self.tagged[0] != stamp:
            images = read(path, {"images": {}})["images"]
            self.tagged = stamp, {key: {"title": e["title"], "names": named(e["tags"]), "people": people(e["tags"])}
                                  for key, e in images.items()}
        return self.tagged[1]

    def picture(self, video, name):
        key = f"{video}/{name}"
        path = self.base / "cropped" / video / name
        return path if key in self._tags() and path.exists() else None

    def read(self):
        images = self._tags()
        looked = read(self.base / "tags" / "groups.json", {"groups": [], "checked": []})
        groups, placed = [], set(looked["checked"])
        for group in looked["groups"]:
            groups.append({**group, "pictures": [k for k in group["pictures"] if k in images]})
        fresh = {}
        for key, image in images.items():
            if key not in placed and not image["title"].startswith(OWN_SERIES):
                if not image["names"] or image["people"] > len(image["names"]):
                    fresh.setdefault(image["title"], []).append(key)
        groups += [{"guess": "", "title": title, "mixed": True, "pictures": keys, "wrong": {}}
                   for title, keys in fresh.items()]
        shown = []
        for number, group in enumerate(groups):
            pictures = [{"key": k, "title": images[k]["title"], "tagger": [self.korean.get(n, n) for n in images[k]["names"]],
                         "wrong": k in group["wrong"], "names": self.saved.get(k)} for k in group["pictures"]]
            if pictures:
                shown.append({"id": number, "guess": group["guess"], "title": group.get("title", ""),
                              "mixed": group.get("mixed", False), "pictures": pictures})
        return {"groups": shown, "known": sorted({*self.korean.values(), *(n for v in self.saved.values() for n in v)})}

    def save(self, items):
        """`items` maps pictures to their names, or to None to ask again."""
        images = self._tags()
        with self.lock:
            changed = dict(self.saved)
            for key, names in items.items():
                if key not in images:
                    raise ValueError(key)
                if names is None:
                    changed.pop(key, None)
                else:
                    changed[key] = list(dict.fromkeys(str(n).strip() for n in names if str(n).strip()))
            safe.write(self.file, json.dumps(changed, ensure_ascii=False, indent=1))
            self.saved = changed
