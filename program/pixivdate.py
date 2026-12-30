"""When a pixiv picture was posted, from its file name alone, and pictures in the order of their numbers.

pixiv counts its works up, so the number of a work says in which year it was posted. The numbers below are those of
the last works of a year, read off the addresses of 2,374 pictures posted around the turns of the years (danbooru, 2026-12-26).
"""
from __future__ import annotations

import re
from bisect import bisect_left

LAST = {2007: 290592, 2008: 2565473, 2009: 7923069, 2010: 15498513, 2011: 24028567, 2012: 32515440, 2013: 40640447, 2014: 47846750, 2015: 54363264,
        2016: 60664107, 2017: 66516979, 2018: 72411394, 2019: 78610533, 2020: 86682892, 2021: 95157855, 2022: 104083094, 2023: 114743586,
        2024: 125751108, 2025: 139236828}
NAME = re.compile(r"(?:.*/)?(\d{4,10})_p(\d+)(?:_[^/]*)?\.\w+(?:#\d+-\d+)?")   # 12345678_p0.png, also a piece of it


def work(key):
    """The number of the work, or None when the file is not named as pixiv names them."""
    found = NAME.fullmatch(key)
    return int(found[1]) if found else None


def year(key):
    number = work(key)
    return None if number is None else min(LAST) + bisect_left(list(LAST.values()), number)


def in_order(name):
    """For sorting file names the way people count: _p2 before _p10, and 98765432 before 102345678."""
    return [(0, int(part), "") if part.isdigit() else (1, 0, part.lower()) for part in re.findall(r"\d+|\D+", str(name))]
