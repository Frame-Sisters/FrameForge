"""Tag suggestions for the prompt boxes, the same list and order as on the baking screen of Frame Forge.

tags.tsv.gz: <tag>\t<pictures on the site>\t<0 general, 3 series, 4 character>, the most frequent first (from
danbooru.donmai.us, 2026-12-26). tags_ko.json: {tag: Korean name}, so that a character can be typed in Korean.
"""
from __future__ import annotations

import gzip
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
KINDS = {"3": "copyright", "4": "character"}
MOST = 10
_listed = _korean = None


def spaced(name):
    """Danbooru's cowboy_shot becomes cowboy shot; faces such as ^_^ or 0_0 stay as they are."""
    return name.replace("_", " ") if re.search(r"[a-z]{2}", name) else name


def listed():
    """[(tag as it is written in a prompt, count, kind)]; empty when the file is not there."""
    global _listed, _korean
    if _listed is None:
        file, names = HERE / "tags.tsv.gz", HERE / "tags_ko.json"
        lines = gzip.decompress(file.read_bytes()).decode("utf-8").splitlines() if file.exists() else []
        _korean = json.loads(names.read_text(encoding="utf-8")) if names.exists() else {}
        _listed = [(spaced(name), int(count), KINDS.get(kind, "general")) for name, count, kind in (line.split("\t") for line in lines)]
    return _listed


def search(text):
    """[{"tag", "count", "kind"}] for the tag being typed."""
    wanted = re.sub(r"[\s_]+", " ", text.replace("\\", "").lower()).strip()
    if not wanted:
        return []
    tags, named = listed(), set()
    if not wanted.isascii():
        named = {tag for tag, name in _korean.items() if wanted.replace(" ", "") in name.replace(" ", "")}
        if not named:
            return []

    def fits(tag, kind):  # 0 the start of the tag, 1 the start of a word in it, 2 anywhere
        if named:  # a character is often listed with the series behind it: acheron (honkai: star rail)
            return 0 if tag in named or (kind == "character" and tag.split(" (")[0] in named) else None
        at = tag.find(wanted)
        if at < 0:
            return None
        return 0 if at == 0 else 1 if f" {wanted}" in tag or f"({wanted}" in tag else 2

    found = []
    for tag, count, kind in tags:
        place = fits(tag, kind)
        if place is not None:
            found.append((tag != wanted, place, -count, tag, {"tag": tag, "count": count, "kind": kind}))
    return [entry[-1] for entry in sorted(found, key=lambda e: e[:4])[:MOST]]
