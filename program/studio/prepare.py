"""Makes the pictures of one artist quick to look at, in a process of its own.

    python -m studio.prepare <name>

artists/<name>/small/       small copies for the screens
artists/<name>/looks.npz    24 x 24 pixels of every picture, to find pictures that look the same
artists/<name>/trims.json   only for folders: {picture: {"stamp", "size", "found": box or null, "box": the box in use or null}}
                            "found" is a proposal. Nothing is cut before the person agrees.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import artists
import panels
import train
from studio.words import t

SMALL = 420     # long side of the small copies
LOOK = 1000     # long side at which blank margins are looked for
WORTH = 0.06    # a margin narrower than this share of the picture is left alone
ROOM = 0.01     # kept around the drawing


def stamp(path):
    state = path.stat()
    return [state.st_size, int(state.st_mtime)]


def small(folder, key, path):
    """The small copy of a picture, made now if it is not there or the picture changed."""
    size, time = stamp(path)
    target = folder / "small" / f"{hashlib.md5(key.encode()).hexdigest()}_{size}_{time}.jpg"
    if not target.exists():
        write_small(target, artists.upright(path)[0])
    return target


def write_small(target, image):
    target.parent.mkdir(parents=True, exist_ok=True)
    image = image.copy()
    image.thumbnail((SMALL, SMALL))
    temporary = target.with_name(f"{target.stem}.{os.getpid()}{id(image)}.tmp")
    image.save(temporary, "JPEG", quality=86)
    os.replace(temporary, target)


def look(image):
    """The picture in 24 x 24 grey pixels without its brightness, and its shape. Alike pictures have a product near 1."""
    grey = cv2.resize(np.asarray(image.convert("L")), (24, 24), interpolation=cv2.INTER_AREA).astype(np.float32).ravel()
    grey -= grey.mean()
    return np.append(grey / (np.linalg.norm(grey) + 1e-6), np.log(image.width / image.height)).astype(np.float32)


def margins(image):
    """The box without plain margins of one colour, or None if there is none worth cutting."""
    width, height = image.size
    scale = min(1, LOOK / max(image.size))
    data = np.asarray(image.resize((max(1, round(width * scale)), max(1, round(height * scale))), Image.BOX))
    ends = []
    for lines in (data, data.transpose(1, 0, 2)):  # rows, then columns
        plain, colours = panels.plain_rows(lines)
        if plain.all():
            return None
        first, last = int(plain.argmin()), len(plain) - int(plain[::-1].argmin())
        for at, step in ((0, 1), (len(plain) - 1, -1)):  # the margin ends where its colour does
            count = 0
            while plain[at] and np.abs(colours[at] - colours[0 if step == 1 else -1]).max() <= panels.SAME:
                at, count = at + step, count + 1
            if step == 1:
                first = min(first, count)
            else:
                last = max(last, len(plain) - count)
        room, size = ROOM * len(plain), len(plain)
        ends.append((max(0, first - room) / size, min(size, last + room) / size))
    (top, bottom), (left, right) = ends
    if top + 1 - bottom < WORTH and left + 1 - right < WORTH:
        return None
    box = [round(left * width), round(top * height), round(right * width), round(bottom * height)]
    return box if min(box[2] - box[0], box[3] - box[1]) >= 256 else None


def main(name):
    from studio.works import open_work
    work = open_work(name)
    files = work.files(unreadable=True) if work.kind == "folder" else work.files()  # a bad file may have been replaced
    trims = train.read_json(work.folder / "trims.json") or {} if work.kind == "folder" else None
    before = {}
    if (work.folder / "looks.npz").exists():
        with np.load(work.folder / "looks.npz") as stored:
            before = {key: (tuple(mark), values) for key, mark, values in zip(stored["keys"].tolist(), stored["stamps"].tolist(), stored["looks"])}

    def one(item):
        key, path = item
        try:
            mark = stamp(path)
            target = work.folder / "small" / f"{hashlib.md5(key.encode()).hexdigest()}_{mark[0]}_{mark[1]}.jpg"
            source = trims is not None and not panels.PIECE.fullmatch(key)
            whole = work.original(key) if source else None
            stale = source and trims.get(key, {}).get("stamp") != stamp(whole)
            if key in before and before[key][0] == tuple(mark) and target.exists() and not stale:
                return key, mark, before[key][1], None
            image = artists.upright(whole if stale else path)[0]
            write_small(target, image)
            found = {"stamp": stamp(whole), "size": list(image.size), "found": margins(image), "box": None} if stale else None
            return key, mark, look(image), found
        except Exception as problem:  # one bad file must not end the run
            print(t("읽지 못한 그림: {0} ({1})", key, type(problem).__name__), flush=True)
            old = (trims or {}).get(key, {})
            if trims is None or old.get("box") or old.get("left"):  # a cut that was made stays until a new one is ready
                return key, None, None, None
            return key, None, None, {"stamp": None, "size": [0, 0], "found": None, "box": None, "broken": True}

    looks, failed = {}, 0
    print("@" + json.dumps({"done": 0, "total": len(files)}), flush=True)
    fresh = {}
    with ThreadPoolExecutor(4) as pool:
        for number, (key, mark, values, found) in enumerate(pool.map(one, files.items()), 1):
            if values is None:
                failed += 1
            else:
                looks[key] = mark, values
            if found:
                fresh[key] = found
            if number % 10 == 0 or number == len(files):
                print("@" + json.dumps({"done": number, "total": len(files), "failed": failed}), flush=True)
    if looks:
        temporary = work.folder / "looks.tmp.npz"
        np.savez(temporary, keys=list(looks), stamps=[mark for mark, _ in looks.values()], looks=np.stack([v for _, v in looks.values()]))
        os.replace(temporary, work.folder / "looks.npz")
    if trims is not None:
        now = train.read_json(work.folder / "trims.json") or {}  # the person may have changed boxes meanwhile
        for key, entry in fresh.items():
            now[key] = entry
            artists.trimmed(work.folder, key).unlink(missing_ok=True)
        train.write_json(work.folder / "trims.json", now)
    wanted = {hashlib.md5(key.encode()).hexdigest(): f"{hashlib.md5(key.encode()).hexdigest()}_{mark[0]}_{mark[1]}.jpg" for key, (mark, _) in looks.items()}
    for path in (work.folder / "small").glob("*.jpg"):
        if wanted.get(path.name.split("_")[0], path.name) != path.name:  # an older state of the same picture
            path.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
