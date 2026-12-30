"""Tags that people gave a picture on a site such as danbooru, with the tagger filling in what is missing.

artists/<name>/booru.json   {"posts": {picture: {"id", "rating", "score", "artist", "character", "copyright", "general"}}}, see studio/booru.py
artists/<name>/blend.json   how much the tagger may add; the person sets it in the program window:
least     a picture with fewer site tags is filled up to this many
full      from this many site tags on a picture counts as well tagged, and only `percent` is allowed
percent   the tagger adds at most this share of the number of site tags
sure      the tagger's score below which nothing is added, not even to reach `least`
"""
from __future__ import annotations

import re

from tag import FRAMING, spaced

DEFAULT = {"least": 20, "full": 20, "percent": 30, "sure": 0.35}
LIMITS = {"least": (0, 100), "full": (0, 200), "percent": (0, 300), "sure": (0.1, 0.95)}
# Of these a picture has one kind, so where people have named it the tagger's other opinion would contradict them.
ONE_OF = [re.compile(pattern) for pattern in (
    r"(\d\+?|multiple )(girl|boy|other)s?|no humans|solo", r"((very |absurdly )?long|(very )?short|medium) hair",
    r"flat chest|(small|medium|large|huge|gigantic) breasts", r"(cat|dog|fox|wolf) (ears|girl|boy|tail)", "|".join(map(re.escape, FRAMING)))]
COLOUR = re.compile(r"(?:black|white|gr[ea]y|blonde|brown|red|orange|yellow|green|aqua|blue|purple|pink|light \w+|dark \w+|multicolored|two-tone|gradient|streaked|platinum blonde) (hair|eyes|background)")


def costume(tag, character):
    """What stands for the costume in a character tag, when `tag` is `character` in a costume; else None."""
    name, *more = re.split(r" (?=\()", tag)
    base, *series = re.split(r" (?=\()", character)
    worn = more[:len(more) - len(series)]
    return " ".join(worn).strip("()") or None if name == base and more[len(worn):] == series else None


def kind(tag):
    """Which of the things a picture has only one of this tag names, or None."""
    coloured = COLOUR.fullmatch(tag)
    if coloured:
        return "colour of " + coloured[1]
    for number, pattern in enumerate(ONE_OF):
        if pattern.fullmatch(tag):
            return number
    return None


def allowed(count, rules):
    """How many tags the tagger may add to a picture with `count` site tags."""
    share = int(count * rules["percent"] / 100)
    return share if count >= rules["full"] else max(rules["least"] - count, share)


def blend(site, tags, rules, shown=lambda tag: True):
    """The tags of the picture in the form of tag.py: the site's with score 1, then what the tagger adds.
    `shown` says whether a tag gets into captions at all; others are neither counted nor added."""
    general = dict.fromkeys(site["general"], 1.0)
    named, room = {kind(tag) for tag in general} - {None}, allowed(sum(map(shown, general)), rules)
    for tag, score in sorted(tags.get("general", {}).items(), key=lambda entry: -entry[1]):
        if room <= 0 or score < rules["sure"]:
            break
        if tag not in general and shown(tag) and kind(tag) not in named:
            general[tag] = score
            room -= 1
    found = {**tags, "general": general, "rating": {"rating " + site["rating"]: 1.0}}
    for group in ("character", "copyright"):
        if site[group]:
            found[group] = dict.fromkeys(site[group], 1.0)
    if "original" in site["copyright"]:  # an own character of the illustrator, whatever the tagger takes it for
        found["character"] = dict.fromkeys(site["character"], 1.0)
    return found
