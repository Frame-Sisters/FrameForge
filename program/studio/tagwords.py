"""Suggestions for the test prompts of the baking screen, from a list of the site's tags that comes with the program.

studio/tags.tsv.gz: <tag>\t<pictures on the site>\t<0 general, 3 series, 4 character>, the most frequent first (fetched once, 2026-12-26).
"""
from __future__ import annotations

import gzip
import re
from pathlib import Path

from tag import spaced

FILE = Path(__file__).with_name("tags.tsv.gz")
KINDS = {"3": "copyright", "4": "character"}
MOST = 10
_listed = None


def listed():
    """[(tag as captions write it, count, kind)]"""
    global _listed
    if _listed is None:
        lines = gzip.decompress(FILE.read_bytes()).decode("utf-8").splitlines() if FILE.exists() else []
        _listed = [(spaced(name), int(count), KINDS.get(kind, "general")) for name, count, kind in (line.split("\t") for line in lines)]
    return _listed


def search(text, have, korean):
    """[{"tag", "count", "kind", "learnt"}] for the tag being typed. `have` is {tag: training pictures} and those come first;
    `korean` is {tag: Korean name}, so that a name can be typed in Korean."""
    wanted = re.sub(r"[\s_]+", " ", text.replace("\\", "").lower()).strip()
    if not wanted:
        return []
    named = set()
    if not wanted.isascii():
        named = {tag for tag, name in korean.items() if wanted.replace(" ", "") in name.replace(" ", "")}

    def fits(tag):  # 0 the start of the tag, 1 the start of a word in it, 2 anywhere
        if named:
            return 0 if tag in named else None
        at = tag.find(wanted)
        if at < 0:
            return None
        return 0 if at == 0 else 1 if f" {wanted}" in tag or f"({wanted}" in tag else 2

    found, seen = [], set()
    for tag, count, kind in [*((t, c, k) for t, c, k in listed()), *((t, 0, "general") for t in have)]:
        place = fits(tag)
        if place is None or tag in seen:
            continue
        seen.add(tag)
        found.append((tag not in have, tag != wanted, place, -count, tag, {"tag": tag, "count": count, "kind": kind, "learnt": have.get(tag, 0)}))
    return [entry[-1] for entry in sorted(found, key=lambda e: e[:5])[:MOST]]
