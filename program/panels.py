"""Divides tall webtoon-like pictures into their panels, for artists.py.

A cut is only made where the whole width shows nothing but plain colour. The pictures themselves are only read.
artists/<name>/panels.json   {picture: what was done with it, see divide()}
artists/<name>/panels/       the pieces, and <...>.jpg, a small copy of every tall picture for the page
A piece is known as "<picture>#<first row>-<last row>", so that it keeps its name when other cuts change.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

import train

Image.MAX_IMAGE_PIXELS = None  # these pictures are meant to be this long
STRIP = 2.5        # taller than this times the width is never one normal picture
MAYBE = 2.0        # taller than this may be one: it is divided only when the panels are beyond doubt
SAME = 16          # difference of colour that compression makes within a plain area
GAP = 0.012        # least height of the band between two panels, as a share of the width
FLAT = 0.04        # the same for a colour that is not the page's: a flat sky or wall inside a panel is lower
TINY = 256         # a piece with a shorter side below this is too small to learn from
SLIVER = 0.25      # height / width below which a piece is only a sliver
STROKE = 0.013     # lines thinner than this share of the width are lettering or outlines
PIECE = re.compile(r"(.+)#(\d+)-(\d+)")
SHOW = (360, 30000)  # most width and height of the small copy


# ---------------------------------------------------------------- names and files

def file(folder, key):
    """Where the piece `key` is. Also answers for one that was there before the cuts changed."""
    return folder / "panels" / (hashlib.md5(key.encode()).hexdigest() + ".png")


def small(folder, key):
    return file(folder, key).with_suffix(".jpg")


def label(key):
    found = PIECE.fullmatch(key)
    return f"{found[1]} (위에서 {int(found[2]):,}픽셀)" if found else key


def read(folder):
    return train.read_json(folder / "panels.json") or {}


def write(folder, done):
    train.write_json(folder / "panels.json", done)


def pieces(key, entry):
    return {f"{key}#{top}-{bottom}": (left, top, right, bottom) for left, top, right, bottom in entry.get("boxes", [])}


def materials(folder, files):
    """The pictures to be tagged: pieces take the place of the tall pictures they came from."""
    done, found = read(folder), {}
    for key, path in files.items():
        entry = done.get(key)
        if not entry or entry["mode"] in ("whole", "normal"):
            found[key] = path
        elif entry["mode"] == "cut":
            found.update({name: file(folder, name) for name in pieces(key, entry)})
    return found


def tall(path):
    """height / width of the picture as people see it, or 0 if it cannot be read"""
    try:
        with Image.open(path) as image:
            width, height = image.size
            if image.getexif().get(0x0112, 1) >= 5:
                width, height = height, width
        return height / width
    except Exception:  # tagging reports files that cannot be read
        return 0


# ---------------------------------------------------------------- finding the panels

def load(path):
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image)
        if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
            image = image.convert("RGBA")
            image = Image.alpha_composite(Image.new("RGBA", image.size, "white"), image)
        return np.asarray(image.convert("RGB"))


def plain_rows(image):
    """For every row whether it shows one colour only, and that colour."""
    height, width = image.shape[:2]
    colours = np.median(image[:, np.linspace(0, width - 1, 33).astype(int)], axis=1).astype(np.int16)
    plain = np.empty(height, bool)
    for at in range(0, height, 2048):
        far = np.abs(image[at:at + 2048].astype(np.int16) - colours[at:at + 2048, None]).max(2) > SAME
        plain[at:at + 2048] = far.sum(1) <= width // 1000
    return plain, colours


def runs(flags):
    edges = np.flatnonzero(np.diff(np.concatenate([[0], flags.astype(np.int8), [0]])))
    return list(zip(edges[::2].tolist(), edges[1::2].tolist()))


def is_page(colours, page):
    """Which of the colours are white, black or the page's own colour."""
    near = np.abs(colours - page).max(-1) <= SAME
    return near | (colours.min(-1) >= 255 - SAME) | (colours.max(-1) <= SAME)


def page_colour(plain, colours):
    if not plain.any():
        return np.array([255, 255, 255])
    shades, counts = np.unique(colours[plain] // 8, axis=0, return_counts=True)
    return shades[counts.argmax()] * 8 + 4


def bands(image):
    """[first row, row after the last] of every plain band between panels, and the page's colour."""
    height, width = image.shape[:2]
    plain, colours = plain_rows(image)
    page = page_colour(plain, colours)
    found = []
    for top, bottom in runs(plain):
        quiet = is_page(colours[top:bottom], page).mean() > 0.5
        edge = top == 0 or bottom == height
        if edge and quiet or bottom - top >= max(6, width * (GAP if quiet else FLAT)):
            found.append([top, bottom])
    return found, page


def boxes(image, cuts, page):
    """The pieces between the cuts, without the blank page beside them."""
    height, width = image.shape[:2]
    found, top = [], 0
    for start, end in [*cuts, [height, height]]:
        if start > top:
            left, right = 0, width
            plain, colours = plain_rows(image[top:start].transpose(1, 0, 2))
            blank = plain & is_page(colours, page)
            if not blank.all():
                left, right = int(blank.argmin()), width - int(blank[::-1].argmin())
            found.append([left, top, right, start])
        top = end
    return found


def flaw(image, box, page):
    """Why a piece is probably of no use: "small", "text", "tall" or ""."""
    left, top, right, bottom = box
    width, height = right - left, bottom - top
    if min(width, height) < TINY or height < SLIVER * width:
        return "small"
    piece = image[top:bottom, left:right]
    border = np.concatenate([piece[0], piece[-1], piece[:, 0], piece[:, -1]])
    ground = np.median(border, axis=0)
    if np.abs(ground - page).max() > 2 * SAME:
        ground = page
    marks = (np.abs(piece.astype(np.int16) - ground).max(2) > 40).astype(np.uint8)
    size = max(7, round(image.shape[1] * STROKE)) | 1
    thick = cv2.morphologyEx(marks, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size)))
    if thick.mean() < 0.005:
        return "text"
    return "tall" if height > STRIP * width else ""


# ---------------------------------------------------------------- one picture

def divide(folder, key, path, stamp, cuts=None):
    """Cuts one tall picture and stores the pieces. With `cuts` the person chose the places.

    Returns {"stamp", "size", "cuts", "boxes", "flaws", "mode"}; mode is
    cut      the pieces in `boxes` take its place
    unclear  no plain band was found, so the person has to decide; not used until then
    whole    the person wants it as it is
    normal   not taller than a normal picture may be, and nothing to divide
    """
    image = load(path)
    height, width = image.shape[:2]
    by_hand = cuts is not None
    found, page = bands(image)
    if by_hand:
        cuts = merge(cuts, height)
    else:
        cuts = found
    parts = boxes(image, cuts, page)
    flaws = [flaw(image, box, page) for box in parts]
    mode = "cut"
    if not by_hand:
        good = sum(f == "" for f in flaws)
        if height <= STRIP * width:
            mode = "cut" if good >= 2 else "normal"
        elif not good and "tall" in flaws:
            mode = "unclear"
    entry = {"stamp": stamp, "size": [width, height], "cuts": cuts, "mode": mode, "by_hand": by_hand,
             "boxes": parts if mode == "cut" else [], "flaws": flaws if mode == "cut" else []}
    if mode == "normal":
        return entry
    (folder / "panels").mkdir(exist_ok=True)
    for name, (left, top, right, bottom) in pieces(key, entry).items():
        target = file(folder, name)
        if by_hand and target.exists():
            continue
        Image.fromarray(image[top:bottom, left:right]).save(target, compress_level=3)
    if not by_hand or not small(folder, key).exists():
        scale = min(1, SHOW[0] / width, SHOW[1] / height)
        view = cv2.resize(image, (max(1, round(width * scale)), max(1, round(height * scale))), interpolation=cv2.INTER_AREA)
        Image.fromarray(view).save(small(folder, key), quality=85)
    return entry


def merge(cuts, height):
    """The person's cuts in order, within the picture and without overlaps."""
    clean = []
    for top, bottom in sorted((max(0, int(a)), min(height, int(b))) for a, b in cuts):
        if top > bottom:
            raise ValueError("자를 곳을 읽을 수 없습니다.")
        if clean and top <= clean[-1][1]:
            clean[-1][1] = max(clean[-1][1], bottom)
        else:
            clean.append([top, bottom])
    return clean


def tidy(folder, done):
    """Deletes pieces and small copies that no longer belong to anything."""
    wanted = {small(folder, key).name for key, entry in done.items() if entry["mode"] != "normal"}
    wanted |= {file(folder, name).name for key, entry in done.items() for name in pieces(key, entry)}
    for path in (folder / "panels").glob("*"):
        if path.name not in wanted:
            path.unlink()
