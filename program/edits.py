"""Tags the person adds to or takes out of a caption, for the page /tags of review.py and artists.py.

tag_edits.json holds {picture: {"add": [...], "remove": [...]}}. caption.py applies it to every caption it makes,
so these changes survive another run of the tagger or of caption.py.
"""
from __future__ import annotations

import json

import safe
from naming import read

NAME = "tag_edits.json"


def load(base):
    return read(base / NAME, {})


def merged(tags, edit):
    if not edit:
        return tags
    return list(dict.fromkeys([t for t in tags if t not in edit["remove"]] + edit["add"]))


def difference(tags, wanted):
    """The edit that turns `tags` into `wanted`."""
    return {"add": [t for t in dict.fromkeys(wanted) if t not in tags], "remove": [t for t in tags if t not in wanted]}


def store(base, edits, items):
    """Puts `items` ({picture: edit}) into `edits` and the file. An edit without content is forgotten."""
    def fine(tag):
        return isinstance(tag, str) and 0 < len(tag) <= 200 and tag == tag.strip() and tag.isprintable() and "," not in tag

    for edit in items.values():
        if set(edit) != {"add", "remove"} or not all(isinstance(part, list) and all(map(fine, part)) for part in edit.values()):
            raise ValueError("태그를 읽을 수 없습니다.")
    now = {**edits, **items}
    now = {key: now[key] for key in sorted(now) if now[key]["add"] or now[key]["remove"]}
    file = base / NAME
    safe.write(file, json.dumps(now, ensure_ascii=False, indent=1))
    edits.clear()
    edits.update(now)
