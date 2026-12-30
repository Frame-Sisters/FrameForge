"""Cut the blank page, starry or blurred backdrops and black bars off every picture kept in the review.

    python crop.py              new or changed pictures only
    python crop.py --all        everything again

Reads the same files and follows the same keep rule as review.py and changes none of them.
Writes cropped/<video id>/<same file name>, a pure pixel cut-out that is never scaled.
A picture that needs a cut of its own (a caption over its lower part, say) has it in crop_boxes.json:
{"<video id>/<file name>": [left, top, right, bottom]}, which wins over the box found here.
A picture that holds several drawings has their boxes in crop_parts.json, {"<video id>/<file name>": [box, box, ...]},
and becomes <name>_p1.png, <name>_p2.png and so on instead of one cut-out.
Four more numbers in crop_boxes.json, as often as needed, name an area of blank page to paint white (lettering beside the drawing).
Also writes cropped/index.json (read this from other tools) and cropped/cropped.html to look through.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

import homes
import safe
from review import PICTURE, Library

HERE = Path(__file__).resolve().parent
VERSION = 1        # raise after changing how the box is found, so that old crops are redone
WHITE = 243        # darkest channel of a page pixel
BLACK = 24         # brightest channel of a black bar pixel
THIN = 13          # strokes thinner than this (outlines, lettering) do not count as drawing alone
LEAK = 7           # widest gap in a balloon's outline that is still bridged
LINE = 9           # wider than any balloon outline
STAIN = 20         # a mark this close to the page colour is dirt, not drawing (wide pictures only)
PAD = 8            # air left around a drawing that fades into the page
SMALL = 512        # a shorter side than this is worth a look
STRAY = 60         # a line reaching this much further than the drawing is taken for an outline
AIR = 16           # kept beyond the last thick stroke when such an outline is cut off
TALL = 1.2         # taller than this times the width may still hold blank page or several pictures


# ---------------------------------------------------------------- finding the box

def disc(size):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))


def balloons(ground):
    """Speech balloons and caption boxes: a compact plain area with a line around it and lettering in it."""
    height, width = ground.shape
    found = np.zeros_like(ground)
    # Compression breaks the thin outline in places; shrinking first keeps the inside from leaking out.
    tight = cv2.erode(ground, np.ones((LEAK, LEAK), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(tight, connectivity=4)
    for i in range(1, count):
        x, y, w, h, area = stats[i]
        if area < 8000 or w > 0.97 * width or h > 0.6 * height:
            continue
        part = (labels[y:y + h, x:x + w] == i).astype(np.uint8)
        part = cv2.copyMakeBorder(part, 1, 1, 1, 1, cv2.BORDER_CONSTANT)
        outer = max(cv2.findContours(part, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
        filled = cv2.contourArea(outer)
        if filled < 0.88 * cv2.contourArea(cv2.convexHull(outer)):
            continue
        shape = cv2.drawContours(np.zeros_like(part), [outer], -1, 1, -1)
        marks = shape & (1 - cv2.copyMakeBorder(ground[y:y + h, x:x + w], 1, 1, 1, 1, cv2.BORDER_CONSTANT))
        letters = cv2.connectedComponentsWithStats(marks)[2][1:]
        letters = (letters[:, cv2.CC_STAT_AREA] >= 12).sum()
        if letters >= 5 and 0.005 * filled < marks.sum() < 0.4 * filled:
            found[y:y + h, x:x + w] |= shape[1:-1, 1:-1]
    return cv2.dilate(found, disc(19 + LEAK))


def backdrop(image, spoken):
    """What the upper and lower edge of the picture show: page, bars, stars or the drawing itself."""
    kinds = []
    for rows in (slice(8, 60), slice(-60, -8)):
        strip = image[rows][spoken[rows] == 0][:, None]  # a balloon says nothing about what is behind it
        if len(strip) < 2000:
            kinds.append("drawing")
            continue
        hue, saturation, value = cv2.split(cv2.cvtColor(strip, cv2.COLOR_BGR2HSV))
        blue = (hue > 95) & (hue < 122) & (saturation > 60) & (value > 190)
        if (strip.min(2) >= WHITE).mean() > 0.6:
            kinds.append("white")
        elif (strip.max(2) <= BLACK).mean() > 0.6:
            kinds.append("black")
        else:
            kinds.append("stars" if blue.mean() > 0.5 else "drawing")
    return kinds


def starry_box(image, spoken):
    """The backdrop is patterned, so go by how much of each row is its blue."""
    hue, saturation, value = cv2.split(cv2.cvtColor(image, cv2.COLOR_BGR2HSV))
    blue = (hue > 95) & (hue < 122) & (saturation > 60) & (value > 190)
    free = spoken == 0
    share = (blue & free).sum(1) / np.maximum(free.sum(1), 1)
    rows = (share < 0.4).astype(np.uint8)[:, None]
    rows = cv2.morphologyEx(rows, cv2.MORPH_CLOSE, np.ones((15, 1), np.uint8))
    count, _, stats, _ = cv2.connectedComponentsWithStats(rows)
    if count < 2:
        return None
    top, tall = max(((s[1], s[3]) for s in stats[1:]), key=lambda s: s[1])
    return 0, int(top), image.shape[1], int(top + tall)


def soft_bars(image):
    """Heights of the bars above and below a portrait picture that only show a blurred enlargement (0 where there is none).

    Such bars have no fine detail apart from a title, are not one plain colour and end in a straight
    line across the picture. They are nearly always equally high, which is the safest sign.
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    fine = (np.abs(cv2.Laplacian(gray, cv2.CV_16S)) > 10).astype(np.float32)
    fine = cv2.boxFilter(fine, -1, (9, 9)) > 0.12
    step = (np.abs(np.diff(gray.astype(np.int16), axis=0)) > 12).mean(1)
    upper = lines(image, fine, step)
    lower = lines(image[::-1], fine[::-1], step[::-1])
    for a in upper:
        for b in lower:
            titled = 0.35 if min(a["step"], b["step"]) > 0.6 else 0.7  # a wide title reaches the sides
            if (abs(a["at"] - b["at"]) <= 4 and max(a["step"], b["step"]) > 0.6
                    and min(a["sides"], b["sides"]) > titled and max(a["sides"], b["sides"]) > 0.7
                    and min(a["last"], b["last"]) < 0.06 and min(a["plain"], b["plain"]) < 0.75):
                return a["at"] + 3, b["at"] + 3
    alone = [next((c["at"] + 3 for c in found if c["step"] > 0.7 and c["calm"] > 0.9 and c["sides"] > 0.95
                   and c["last"] < 0.06 and c["plain"] < 0.5), 0) for found in (upper, lower)]
    return tuple(alone)


def lines(image, fine, step):
    """Straight lines across the upper part of the picture, from the top, with what lies above each."""
    height, width = image.shape[:2]
    detail = fine.mean(1)
    sides = np.hstack([fine[:, :width // 10], fine[:, -width // 10:]]).mean(1)
    found = []
    for y in range(40, int(height * 0.45)):
        if step[y - 1] < 0.15 or step[y - 1] < step[max(0, y - 3):y + 2].max():
            continue
        if step[y - 1] < 3 * np.median(np.r_[step[max(0, y - 14):y - 4], step[y + 3:y + 13]]) + 0.1:
            continue
        band = image[:y - 6:2, ::2][~fine[:y - 6:2, ::2]]
        if len(band) < 1000:
            continue
        # One colour is a page, a black bar or a title strip; the starry backdrop has its own search.
        plain = (np.abs(band.astype(np.int16) - np.median(band, axis=0)).max(1) <= 4).mean()
        hue, saturation, value = cv2.split(cv2.cvtColor(band[:, None], cv2.COLOR_BGR2HSV))
        stars = ((hue > 95) & (hue < 122) & (saturation > 60) & (value > 190)).mean()
        white = (band.min(1) >= WHITE).mean()
        if stars > 0.4 and stars + white > 0.8:
            continue
        found.append({"at": y, "step": step[y - 1], "last": detail[y - 22:y - 6].mean(),
                      "calm": (detail[:y - 6] < 0.05).mean(), "sides": (sides[:y - 6] < 0.05).mean(),
                      "plain": max(plain, white, (band.max(1) <= BLACK).mean())})
    return found


def find_box(image):
    """(left, top, right, bottom) of the drawing, its backdrop and why a person should look at it."""
    height, width = image.shape[:2]
    if width > height:  # the same bars stand to the left and right
        left, right = soft_bars(cv2.transpose(image))
        if left or right:
            box, kinds, reasons = search(image[:, left:width - right], starry=False)
            return (box[0] + left, box[1], box[2] + left, box[3]), kinds, reasons
        top = bottom = 0
    else:
        top, bottom = soft_bars(image)
    if top or bottom:
        # The sharp part may have blank page of its own.
        box, kinds, reasons = search(image[top:height - bottom], starry=False)  # blue here is sky or water
        box = box[0], box[1] + top, box[2], box[3] + top
        kinds = ["blur" if cut else kind for cut, kind in zip((top, bottom), kinds)]
        return box, kinds, reasons
    box, kinds, reasons = search(image)
    if width > height and kinds == ["drawing", "drawing"]:
        # In a wide video the drawing can fill the full height with the blank page beside it.
        (top, left, bottom, right), kinds, reasons = search(cv2.transpose(image))
        box = left, top, right, bottom
        reasons = [r for r in reasons if r != "tall"]
    return box, kinds, reasons


def search(image, starry=True):
    """Looks for blank page above and below, then trims the sides of what is left."""
    height, width = image.shape[:2]
    dark, light = image.max(2) <= BLACK, image.min(2) >= WHITE
    spoken = balloons(light.astype(np.uint8)) | balloons(dark.astype(np.uint8))
    kinds = backdrop(image, spoken)
    if not starry:
        kinds = ["drawing" if kind == "stars" else kind for kind in kinds]
    if kinds == ["drawing", "drawing"]:
        return (0, 0, width, height), kinds, ["tall"] if height > TALL * width else []
    if "stars" in kinds:
        box = starry_box(image, spoken)
        if box is None:
            return (0, 0, width, height), kinds, ["no drawing found"]
        ink = None
        left, top, right, bottom = box
    else:
        ground = np.zeros((height, width), bool)
        if "white" in kinds:
            ground |= light
        if "black" in kinds:
            ground |= dark
        ink = (~ground & (spoken == 0)).astype(np.uint8)
        body = cv2.morphologyEx(ink, cv2.MORPH_OPEN, disc(THIN))
        count, labels, stats, _ = cv2.connectedComponentsWithStats(body)
        large = np.flatnonzero(stats[1:, cv2.CC_STAT_AREA] >= 2000) + 1
        if not len(large):
            return (0, 0, width, height), kinds, ["no drawing found"]
        body = np.isin(labels, large).astype(np.uint8)
        solid = bounds(body)
        # Hair tips and fine lines belong to the drawing when they are joined to it.
        labels = cv2.connectedComponents(ink)[1]
        joined = np.unique(labels[body > 0])
        box = bounds(np.isin(labels, joined[joined > 0]).astype(np.uint8))
        # An outline that got away (some are cut open, or broken by their own lettering) reaches far
        # beyond the drawing as a bare line. On such a side only strokes thicker than a line count.
        strokes = cv2.connectedComponents(cv2.morphologyEx(ink, cv2.MORPH_OPEN, disc(LINE)))[1]
        joined = np.unique(strokes[body > 0])
        sure = bounds(np.isin(strokes, joined[joined > 0]).astype(np.uint8))
        left, top, right, bottom = box
        if solid[1] - top > STRAY:
            top = max(top, sure[1] - AIR)
        if bottom - solid[3] > STRAY:
            bottom = min(bottom, sure[3] + AIR)
        # A picture that ends in a straight cut ends there.
        share = ink.mean(1)
        if top < solid[1] and share[solid[1]:solid[1] + 8].mean() > 0.3 > 2 * mean(share[max(0, solid[1] - 20):solid[1] - 6]):
            top = solid[1]
        if bottom > solid[3] and share[solid[3] - 8:solid[3]].mean() > 0.3 > 2 * mean(share[solid[3] + 6:solid[3] + 20]):
            bottom = solid[3]
        # Sideways nothing is given up, not even a single hair or a drop of sweat next to the figure.
        _, labels, stats, _ = cv2.connectedComponentsWithStats(ink[top:bottom])
        specks = np.flatnonzero(stats[1:, cv2.CC_STAT_AREA] >= 60) + 1
        if width > height:
            # The wide page beside the figure carries faint compression stains; a real mark is darker.
            stain = (("white" in kinds) & (image.min(2) >= WHITE - STAIN)
                     | ("black" in kinds) & (image.max(2) <= BLACK + STAIN))
            specks = np.intersect1d(specks, labels[~stain[top:bottom]])
        left, _, right, _ = bounds(np.isin(labels, specks).astype(np.uint8))
    reasons = []
    if ink is not None:
        left, right = edge(ink[top:bottom].mean(0), left, right, width)
        top, bottom = edge(ink.mean(1), top, bottom, height)
    else:
        top, bottom = top + 2, bottom - 2
    if kinds[0] == "drawing":
        top = 0
    if kinds[1] == "drawing":
        bottom = height
    if min(right - left, bottom - top) < SMALL:
        reasons.append("small")
    if bottom - top > TALL * width:
        reasons.append("tall")
    return (int(left), int(top), int(right), int(bottom)), kinds, reasons


def mean(values):
    return values.mean() if len(values) else 0.0


def bounds(mask):
    x, y, w, h = cv2.boundingRect(mask)
    return x, y, x + w, y + h


def edge(share, low, high, size):
    """A straight cut loses its blended line; a drawing that fades out keeps a little air."""
    low = (low + 2 if low else 0) if share[low:low + 4].max() > 0.12 else max(0, low - PAD)
    high = (high - 2 if high < size else size) if share[high - 4:high].max() > 0.12 else min(size, high + PAD)
    return low, high


# ---------------------------------------------------------------- files

def kept(library, undecided=False):
    """The rule of review.py: a selected picture counts as kept until it is dropped.
    With `undecided` those that wait for a decision come too, marked as open."""
    for video in library.read():
        for p in video["pictures"]:
            decision = p["decision"] or ("keep" if p["status"] == "selected" else None)
            if decision == "keep" or undecided and decision is None:
                name = p["file"].replace("\\", "/").split("/")[-1]
                path = library.picture(video["id"], name)
                if path:
                    yield f"{video['id']}/{name}", path, {
                        "video": video["id"], "title": video["title"], "frame": p["frame"], **({"open": True} if decision is None else {})}


def divided(pictures, parts, by_hand):
    """Puts the pieces of crop_parts.json in place of the pictures they are cut from; their boxes go to by_hand."""
    for key, path, about in pictures:
        if key not in parts:
            yield key, path, about
        for number, box in enumerate(parts.get(key, []), 1):
            by_hand[piece(key, number)] = box
            yield piece(key, number), path, {**about, "whole": key}


def piece(key, number):
    return f"{key[:-4]}_p{number}.png"


def cut(source, target, by_hand=None):
    image = cv2.imdecode(np.fromfile(source, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("unreadable picture")
    if by_hand:
        box, kinds, reasons = by_hand[:4], ["by hand"] * 2, []
        for x in range(4, len(by_hand), 4):
            left, top, right, bottom = by_hand[x:x + 4]
            image[top:bottom, left:right] = 255
    else:
        box, kinds, reasons = find_box(image)
    left, top, right, bottom = box
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".tmp")
    cv2.imencode(".png", image[top:bottom, left:right])[1].tofile(temporary)
    os.replace(temporary, target)
    return {"box": box, "size": [right - left, bottom - top], "original": [image.shape[1], image.shape[0]],
            "backdrop": kinds, "check": reasons}


WORDS = {"tall": "세로로 길어 여백이나 다른 컷이 섞였을 수 있음", "small": "잘린 크기가 작음", "no drawing found": "그림을 못 찾아 그대로 둠"}
PAGE = """<!doctype html><html lang="ko"><meta charset="utf-8"><title>여백 자르기 결과</title>
<style>body{background:#1b1e20;color:#e6e6e6;font:15px "Malgun Gothic",sans-serif;margin:24px}
h2{font-size:17px;margin:28px 0 10px}section{display:flex;flex-wrap:wrap;gap:10px}
a{position:relative;display:block;width:170px;overflow:hidden;border-radius:4px;color:#bbb;text-decoration:none}
img{width:100%%;display:block}i{position:absolute;outline:2px solid #4fc3b0;box-shadow:0 0 0 2000px #000a}
div{position:relative;overflow:hidden}small{display:block;padding:4px 0}</style>
<p>밝은 부분이 잘라 남긴 그림입니다. 누르면 자른 파일이 열립니다.</p>%s</html>"""


def overview(out, images):
    def card(key, entry):
        (left, top, right, bottom), (w, h) = entry["box"], entry["original"]
        place = (f"left:{left / w:.2%};top:{top / h:.2%};width:{(right - left) / w:.2%};"
                 f"height:{(bottom - top) / h:.2%}")
        source = html.escape("../" + entry["source"], quote=True)
        note = ", ".join(WORDS[r] for r in entry["check"]) or f"{right - left}×{bottom - top}"
        return (f'<a href="{html.escape(key, quote=True)}" target="_blank"><div><img loading="lazy" '
                f'style="aspect-ratio:{w}/{h}" src="{source}"><i style="{place}"></i></div>'
                f'<small>{note}</small></a>')
    groups = {}
    for key, entry in images.items():
        groups.setdefault(entry["title"] or entry["video"], []).append(card(key, entry))
    look = [card(k, e) for k, e in images.items() if e["check"]]
    parts = ([("확인해 볼 그림", look)] if look else []) + list(groups.items())
    safe.write(out / "cropped.html", PAGE % "".join(
        f"<h2>{html.escape(title)} {len(cards)}장</h2><section>{''.join(cards)}</section>"
        for title, cards in parts))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", type=Path, default=homes.YOUTUBE, help="folder that holds channels/, output/ and review.json")
    parser.add_argument("--all", action="store_true", help="cut every picture again")
    parser.add_argument("--open", action="store_true", help="also cut the pictures that wait for a decision")
    args = parser.parse_args()
    base = args.base.resolve()
    out = base / "cropped"
    out.mkdir(exist_ok=True)
    index = out / "index.json"
    old = json.loads(index.read_text(encoding="utf-8"))["images"] if index.exists() else {}
    by_hand = base / "crop_boxes.json"
    by_hand = json.loads(by_hand.read_text(encoding="utf-8")) if by_hand.exists() else {}
    parts = base / "crop_parts.json"
    parts = json.loads(parts.read_text(encoding="utf-8")) if parts.exists() else {}
    images, work = {}, []
    for key, path, about in divided(kept(Library(base), args.open), parts, by_hand):
        about["source"] = path.relative_to(base).as_posix()
        state = path.stat()
        about["stamp"] = [VERSION, state.st_size, int(state.st_mtime), *by_hand.get(key, [])]
        before = {k: v for k, v in old.get(key, {}).items() if k != "open"}
        if not args.all and before.get("stamp") == about["stamp"] and (out / key).exists():
            images[key] = {**before, **about}
        else:
            images[key] = None  # keeps the order of the review screen
            work.append((key, path, about))

    def run(job):
        key, path, about = job
        try:
            return key, {**about, **cut(path, out / key, by_hand.get(key))}
        except (OSError, ValueError, cv2.error) as error:
            return key, error

    failed = 0
    with ThreadPoolExecutor(4) as pool:
        for number, (key, result) in enumerate(pool.map(run, work), 1):
            if isinstance(result, dict):
                images[key] = result
            else:
                failed += 1
                print(f"실패: {key}: {result}")
            if number % 20 == 0:
                print(f"{number}/{len(work)}", flush=True)
    images = {key: entry for key, entry in images.items() if entry}
    safe.write(index, json.dumps({"version": VERSION, "images": images}, ensure_ascii=False, indent=1))
    overview(out, images)
    # A crop whose picture was dropped or replaced since must not reach the training set.
    gone = [p for p in out.glob("*/*.png") if PICTURE.fullmatch(p.name)
            and f"{p.parent.name}/{p.name}" not in images]
    for path in gone:
        try:
            path.unlink()
        except OSError as error:
            print(f"지우지 못함: {path}: {error}")
    look = sum(bool(e["check"]) for e in images.values())
    print(f"완료: 새로 자름 {len(work) - failed}장, 전체 {len(images)}장, 확인해 볼 그림 {look}장, "
          f"더는 남긴 그림이 아니라 지운 사본 {len(gone)}장, 실패 {failed}장")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
