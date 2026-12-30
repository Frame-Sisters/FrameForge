"""FrameForge engine: pull distinct 2D illustrations out of a short video.

    python frameforge.py video.webm [more.mp4 ...] -o output --models models

Pass 1 looks at every frame at low resolution (motion, blending, sharpness).
Pass 2 re-decodes only the chosen candidates at native resolution, classifies
them, groups views of the same picture and saves one PNG per picture.
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import os
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

import av
import cv2
import numpy as np
from av.video.reformatter import ColorRange, Colorspace
import homes

SMALL = 320          # long side used for the per-frame pass
MATCH = 800          # long side used for feature matching
CUT_CHANGED = 0.40   # share of changed pixels that means a hard cut
UNSETTLED = 0.10     # share of changed pixels above which a frame counts as mid-transition
WINDOW = 0.5         # seconds per candidate inside a shot
COVERED = 0.70       # share of a view that must be inside another view to be a duplicate
REPEAT = 0.02        # changed share below which neighbouring candidates are the same view
STILL = 0.30         # share of nearby settled frames below which a framed clip is footage
FOOTAGE = 5.0        # seconds of framed footage after which framed stills count as part of it
HELD = 2.5           # seconds a still picture stays up before it is worth a look regardless of class
SPARSE = 0.45        # sharpness below this share of the typical value sends a 2D picture to review
SLIDING = 0.05       # share of the frame's height moved in 0.15 s above which the page is changing
GHOST = 0.03         # changed share above which a soft picture may be two blended ones
SOFT = 0.70          # sharpness below this share of the typical value counts as soft for GHOST
FAINT = 0.25         # sharpness below this share of the video's typical value means a fade or blur


# ---------------------------------------------------------------- decoding

def frames(path):
    with av.open(str(path)) as box:
        stream = box.streams.video[0]
        stream.codec_context.thread_type = "AUTO"
        gap = 1 / float(stream.average_rate or 30)
        when = -gap
        for index, frame in enumerate(box.decode(stream)):
            when = when + gap if frame.time is None else float(frame.time)
            yield index, when, frame


def to_bgr(frame, width=None, height=None):
    """Convert with the stream's own matrix; untagged HD video is BT.709, not BT.601."""
    space = frame.colorspace
    if int(space) == 2:  # unspecified
        space = Colorspace.ITU709 if min(frame.width, frame.height) >= 720 else Colorspace.ITU601
    full = int(frame.color_range) == 2
    out = frame.reformat(
        width=width or frame.width, height=height or frame.height, format="bgr24",
        src_colorspace=space, dst_colorspace=space,
        src_color_range=ColorRange.JPEG if full else ColorRange.MPEG,
        dst_color_range=ColorRange.JPEG,
        interpolation="AREA" if width else "LANCZOS")
    return out.to_ndarray()


def fit(width, height, long_side):
    scale = min(1.0, long_side / max(width, height))
    return max(2, round(width * scale / 2) * 2), max(2, round(height * scale / 2) * 2)


# ---------------------------------------------------------------- pass 1

def changed_share(a, b):
    """(share of pixels that still differ after undoing pan/zoom, how far the page moved).

    The distance is a share of the frame's height.
    """
    plain = float((cv2.absdiff(a, b) > 18).mean())
    if plain < 0.02:
        return plain, 0.0
    points = cv2.goodFeaturesToTrack(a, 200, 0.01, 6)
    if points is None or len(points) < 12:
        return plain, 0.0
    moved, ok, _ = cv2.calcOpticalFlowPyrLK(a, b, points, None, winSize=(21, 21), maxLevel=3)
    ok = ok.ravel() == 1
    if ok.sum() < 12:
        return plain, 0.0
    matrix, _ = cv2.estimateAffinePartial2D(points[ok], moved[ok], ransacReprojThreshold=1.5)
    if matrix is None or not 0.6 < np.hypot(matrix[0, 0], matrix[1, 0]) < 1.7:
        return plain, 0.0
    size = (a.shape[1], a.shape[0])
    warped = cv2.warpAffine(a, matrix, size)
    valid = cv2.warpAffine(np.full_like(a, 255), matrix, size) > 250
    if valid.mean() < 0.3:
        return plain, 0.0
    middle = np.float64([a.shape[1] / 2, a.shape[0] / 2, 1])
    distance = float(np.hypot(*(matrix @ middle - middle[:2]))) / a.shape[0]
    return min(plain, float((cv2.absdiff(warped, b) > 18)[valid].mean())), distance


def sharpness(gray):
    gx, gy = cv2.Sobel(gray, cv2.CV_32F, 1, 0), cv2.Sobel(gray, cv2.CV_32F, 0, 1)
    energy = cv2.magnitude(gx, gy)
    # The strongest edges tell focus; the mean would only reward busy pictures.
    return float(np.percentile(energy, 98))


def ink(image):
    """Distance from white. Speech bubbles and white fades lower it; artwork raises it."""
    return 255 - image.min(axis=2)


def scan(path):
    grays, times, sharp, inked = [], [], [], []
    size = None
    for _, when, frame in frames(path):
        size = size or fit(frame.width, frame.height, SMALL)
        small = to_bgr(frame, *size)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        grays.append(cv2.GaussianBlur(gray, (3, 3), 0))
        times.append(when)
        sharp.append(sharpness(gray))
        inked.append(float(ink(small).mean()))
    count = len(grays)
    fps = (count - 1) / max(times[-1] - times[0], 1e-6) if count > 1 else 30.0
    lag = min(max(2, round(fps * 0.15)), count)  # a clip of a few frames has nothing that far apart
    step = np.zeros(count)
    back = np.ones(count)
    moved = np.zeros(count)
    for i in range(1, count):
        step[i] = changed_share(grays[i - 1], grays[i])[0]
        if i >= lag:
            back[i], moved[i] = changed_share(grays[i - lag], grays[i])
    # A clean frame agrees with its past or its future; a half-blended one with neither.
    ahead = np.ones(count)
    ahead[:count - lag] = back[lag:]
    onward = moved.copy()
    onward[:count - lag] = moved[lag:]
    return {"times": np.array(times), "sharp": np.array(sharp), "ink": np.array(inked), "fps": fps,
            "step": step, "unsettled": np.minimum(back, ahead), "slide": np.minimum(moved, onward)}


def stillness(info, index):
    """Share of the surrounding 0.8 s that holds still once pan and zoom are undone."""
    reach = round(info["fps"] * 0.4)
    return float((info["unsettled"][max(0, index - reach):index + reach + 1] < 0.02).mean())


def blurred_bars(image):
    """Rows (top, bottom) of the middle 16:9 part when the bars around it are its blurred enlargement."""
    height, width = image.shape[:2]
    bar = round((height - width * 9 / 16) / 2)
    if bar < height * 0.2:
        return None
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32)
    bars = np.vstack([gray[:bar - 8], gray[8 - bar:]])
    block = max(8, width // 45)
    rows, cols = bars.shape[0] // block, bars.shape[1] // block
    blocks = bars[:rows * block, :cols * block].reshape(rows, block, cols, block).swapaxes(1, 2)
    drawn_on = blocks.std((2, 3)) > 1
    soft = np.abs(np.diff(blocks, 2, axis=2)).max((2, 3)) < 8
    if drawn_on.mean() < 0.02 or soft[drawn_on].mean() < 0.6:
        return None
    return bar, height - bar


def flat_bars(image):
    """Rows (top, bottom) of a landscape panel that spans a plain white or black page.

    Square or portrait art on such a page is the usual illustration layout and gives None.
    """
    height, width = image.shape[:2]
    small = cv2.resize(image, fit(width, height, SMALL), interpolation=cv2.INTER_AREA).astype(np.int16)
    rows, cols = small.shape[:2]
    corners = np.concatenate([small[:4, :8], small[:4, -8:], small[-4:, :8], small[-4:, -8:]], axis=1)
    page = np.median(corners, axis=(0, 1))
    if np.abs(corners - page).max() > 24 or 24 < page.mean() < 231:
        return None
    filled = (np.abs(small - page).max(axis=2) > 12).mean(axis=1)
    # Dark footage blends into a black page; on white, titles and bubbles must not count.
    inside = np.concatenate([[False], filled > (0.3 if page.mean() < 128 else 0.9), [False]])
    edges = np.flatnonzero(np.diff(inside.astype(np.int8)))
    if not len(edges):
        return None
    top, bottom = max(zip(edges[::2], edges[1::2]), key=lambda run: run[1] - run[0])
    margin = rows * 0.08
    if bottom - top < rows * 0.15 or cols / (bottom - top) < 1.3 or top < margin or rows - bottom < margin:
        return None
    return round(top * height / rows), round(bottom * height / rows)


def same_panel(a, b):
    """Whether two (top, bottom) row ranges are practically the same."""
    return min(a[1], b[1]) - max(a[0], b[0]) > 0.85 * (max(a[1], b[1]) - min(a[0], b[0]))


def pick_candidates(info):
    """The best settled frame of every window, plus one where a bubble hides less art."""
    count = len(info["times"])
    cuts = [0] + [i for i in range(1, count) if info["step"][i] > CUT_CHANGED] + [count]
    width = max(1, round(info["fps"] * WINDOW))
    chosen = []
    for start, end in zip(cuts, cuts[1:]):
        if end - start < 2 and count > 2:
            continue
        parts = max(1, round((end - start) / width))
        for part in np.array_split(np.arange(start, end), parts):
            unsettled = info["unsettled"][part]
            score = info["sharp"][part] / (1 + 10 * np.maximum(0, unsettled - 0.02))
            score[info["slide"][part] > SLIDING] *= 0.5
            best = int(part[score.argmax()])
            chosen.append(best)
            crisp = part[(unsettled < 0.02) & (info["sharp"][part] > 0.8 * info["sharp"][best])]
            if len(crisp):
                open_view = int(crisp[info["ink"][crisp].argmax()])
                if info["ink"][open_view] > info["ink"][best] + 1.5:
                    chosen.append(open_view)
    return sorted(set(chosen)), len(cuts) - 1


# ---------------------------------------------------------------- models

class Models:
    """Optional ONNX classifier. Without it every picture goes to review."""

    def __init__(self, folder):
        self.classifier = None
        folder = Path(folder) if folder else None
        if not folder or not folder.exists():
            return
        import onnxruntime as ort
        # Only a few dozen images per video are classified, so the CPU is enough.
        providers = ["CPUExecutionProvider"]
        for meta in sorted(folder.rglob("meta.json")):  # caformer sorts before mobilenet
            if (meta.parent / "model.onnx").exists():
                self.classifier = ort.InferenceSession(str(meta.parent / "model.onnx"), providers=providers)
                self.labels = json.loads(meta.read_text())["labels"]
                break

    @staticmethod
    def _tensor(image, size, mean, std):
        rgb = cv2.cvtColor(cv2.resize(image, (size, size), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
        data = (rgb.astype(np.float32) / 255 - np.float32(mean)) / np.float32(std)
        return data.transpose(2, 0, 1)[None]

    def classify(self, image, panel=None):
        """Scores of the frame or of its most drawn-on square, whichever looks more 2D.

        Captions in the margins otherwise make a picture look like a screenshot. The rows of
        a footage panel, where known, are scored alone.
        """
        if not self.classifier:
            return {}
        if panel:
            return self._score(image[panel[0]:panel[1]])
        height, width = image.shape[:2]
        side = min(height, width)
        lines = ink(image).mean(axis=1 if height >= width else 0)
        total = np.concatenate([[0], np.cumsum(lines)])
        start = int((total[side:] - total[:-side]).argmax())
        square = image[start:start + side] if height >= width else image[:, start:start + side]
        return max((self._score(view) for view in (image, square)), key=drawn)

    def _score(self, image):
        data = self._tensor(image, 384, (0.5,) * 3, (0.5,) * 3)
        scores = self.classifier.run(None, {self.classifier.get_inputs()[0].name: data})[0][0]
        return {k: round(float(v), 4) for k, v in zip(self.labels, scores)}


def drawn(classes):
    return sum(classes.get(k, 0) for k in ("illustration", "bangumi", "comic"))


# ---------------------------------------------------------------- matching

@dataclass
class View:
    index: int
    time: float
    image: np.ndarray
    unsettled: float
    sharp: float = 0.0
    classes: dict = field(default_factory=dict)
    ink: np.ndarray | None = None
    small: np.ndarray | None = None
    keys: np.ndarray | None = None
    desc: np.ndarray | None = None
    sliding: bool = False
    panel: tuple | None = None
    blurred: bool = False
    footage: bool = False
    repeats: list = field(default_factory=list)
    status: str = ""
    reason: str = ""


def shrink(view):
    height, width = view.image.shape[:2]
    small = cv2.resize(view.image, fit(width, height, MATCH), interpolation=cv2.INTER_AREA)
    view.small = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    view.ink = ink(small)
    view.sharp = sharpness(cv2.cvtColor(view.image, cv2.COLOR_BGR2GRAY))


def describe(view, sift):
    keys, desc = sift.detectAndCompute(view.small, None)
    view.keys = np.float32([k.pt for k in keys])
    if desc is not None:  # RootSIFT
        view.desc = np.sqrt(desc / np.maximum(desc.sum(1, keepdims=True), 1e-6)).astype(np.float32)


def coverage(a, b, matcher):
    """(share of a visible in b, share of b visible in a, art hidden in a, art hidden in b).

    None means different pictures.

    Keypoints propose the pan/zoom; block-wise correlation then has to confirm it, so a
    shared caption or logo cannot join two pictures and a speech bubble cannot split one.
    """
    if a.desc is None or b.desc is None or min(len(a.desc), len(b.desc)) < 12:
        return None
    pairs = [m for m, n in (p for p in matcher.knnMatch(a.desc, b.desc, k=2) if len(p) == 2)
             if m.distance < 0.8 * n.distance]
    if len(pairs) < 12:
        return None
    src = a.keys[[m.queryIdx for m in pairs]]
    dst = b.keys[[m.trainIdx for m in pairs]]
    matrix, inliers = cv2.estimateAffinePartial2D(src, dst, ransacReprojThreshold=4)
    if matrix is None or inliers.sum() < 12:
        return None
    scale = float(np.hypot(matrix[0, 0], matrix[1, 0]))
    if not 0.2 < scale < 5:
        return None
    if scale > 1:  # always shrink the more detailed view
        flipped = coverage_with(b, a, cv2.invertAffineTransform(matrix))
        return flipped and (flipped[1], flipped[0], flipped[3], flipped[2])
    return coverage_with(a, b, matrix)


def coverage_with(first, second, matrix):
    a, b = first.small, second.small
    size = (b.shape[1], b.shape[0])
    a = cv2.GaussianBlur(a, (0, 0), 2)
    b = cv2.GaussianBlur(b, (0, 0), 2)
    warped = cv2.warpAffine(a, matrix, size, flags=cv2.INTER_AREA)
    valid = cv2.warpAffine(np.full_like(a, 255), matrix, size) > 250
    block, textured, agree = 32, 0, 0
    for y in range(0, size[1] - block + 1, block):
        for x in range(0, size[0] - block + 1, block):
            if not valid[y:y + block, x:x + block].all():
                continue
            p = warped[y:y + block, x:x + block].astype(np.float32)
            q = b[y:y + block, x:x + block].astype(np.float32)
            p, q = p - p.mean(), q - q.mean()
            energy = max(p.std(), q.std())
            if energy < 5:
                continue
            textured += 1
            agree += float((p * q).mean() / (p.std() * q.std() + 1e-6)) > 0.7
    if textured < 6 or agree / textured < 0.6:
        return None
    scale = float(np.hypot(matrix[0, 0], matrix[1, 0]))
    overlap = float(valid.sum())
    # Where one view is much whiter than the other, a bubble or caption covers its art.
    grid = (max(1, size[0] // 16), max(1, size[1] // 16))
    lost = cv2.warpAffine(first.ink, matrix, size).astype(np.float32) - second.ink
    lost[~valid] = 0
    lost = cv2.resize(lost, grid, interpolation=cv2.INTER_AREA)
    in_a, in_b = float((lost < -30).mean()), float((lost > 30).mean())
    if max(in_a, in_b) > 0.5 * valid.mean():  # the whole picture dims or fades: not a bubble
        in_a = in_b = 0.0
    return min(1.0, overlap / (a.size * scale ** 2)), overlap / b.size, in_a, in_b


def drop_still_repeats(views):
    """Collapse neighbouring candidates that show the same pixels; keep the sharpest."""
    runs = []
    for view in views:
        if runs and (cv2.absdiff(runs[-1][0].small, view.small) > 18).mean() < REPEAT:
            runs[-1].append(view)
        else:
            runs.append([view])
    kept = []
    for run in runs:
        best = max(run, key=lambda v: v.sharp - 1000 * v.unsettled)
        best.repeats = [v.index for v in run]
        kept.append(best)
    return kept


def group(views):
    """Connected views form a group; each group keeps the few views that cover it."""
    matcher = cv2.BFMatcher(cv2.NORM_L2)
    parent = list(range(len(views)))

    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i

    cover, hidden = {}, {}
    for i in range(len(views)):
        for j in range(i + 1, len(views)):
            shares = coverage(views[i], views[j], matcher)
            if shares:
                cover[i, j], cover[j, i], hidden[i, j], hidden[j, i] = shares
                parent[root(j)] = root(i)
    groups = {}
    for i in range(len(views)):
        groups.setdefault(root(i), []).append(i)
    result = []
    for members in groups.values():
        best = max(views[i].sharp for i in members)

        def quality(i):
            seen = [cover[j, i] for j in members if (j, i) in cover]
            breadth = float(np.mean(seen)) if seen else 0.0  # how much of the others it shows
            covered = max((hidden[i, j] for j in members if (i, j) in hidden), default=0.0)
            return (views[i].sharp / best + breadth - 6 * covered
                    - 10 * max(0.0, views[i].unsettled - 0.01))

        # Fades have low sharpness and must not beat a clean frame on bubble cover.
        # Each is compared with views of the same art only: a scrolling page chains pictures.
        solid = [i for i in members if views[i].sharp > 0.8 * max(
            [views[i].sharp] + [views[j].sharp for j in members if cover.get((i, j), 0) >= COVERED])]
        solid = [i for i in solid if views[i].unsettled < UNSETTLED] or solid
        # A page sliding in or out shows cut-off pictures that also appear at rest.
        solid = [i for i in solid if not views[i].sliding] or solid
        kept = []

        def inside(i, k):
            """Share of view i that view k shows, directly or through one shared view."""
            return max([cover.get((i, k), 0.0)]
                       + [cover.get((i, j), 0.0) * cover.get((j, k), 0.0) for j in members])

        for i in sorted(solid, key=quality, reverse=True):
            if all(inside(i, k) < COVERED for k in kept):
                # A view linked only through a chain is new unless it is a blended frame.
                if not kept or views[i].unsettled < UNSETTLED:
                    kept.append(i)
        result.append((kept, members))
    return sorted(result, key=lambda item: min(item[1]))


# ---------------------------------------------------------------- decision and output

def judge(view, typical, held, in_footage=False):
    if view.sharp < FAINT * typical:
        return "rejected", "흐림 또는 페이드"
    if view.unsettled > UNSETTLED:
        if view.classes and drawn(view.classes) < 0.6:  # full-screen gameplay and other footage
            return "rejected", "움직이는 장면"
        return "review", "움직임 또는 전환 중"
    if not view.classes:
        return "review", "분류 모델 없음"
    ghost = view.unsettled > GHOST and view.sharp < SOFT * typical
    if view.classes.get("3d", 0) > 0.5:
        return "rejected", f"3D {view.classes['3d']:.2f}"
    score = drawn(view.classes)
    if in_footage:  # a paused game or cutscene; only a clear drawing is worth a look
        if score >= 0.9:
            return "review", f"동영상 속 정지 화면, 2D {score:.2f}"
        return "rejected", "동영상 속 정지 화면"
    if score >= 0.6:
        if view.sharp < SPARSE * typical:  # light flashes and sparkles on an empty screen
            return "review", "내용이 적은 화면"
        if view.sliding or ghost:
            return "review", "움직임 또는 전환 중"
        return "selected", f"2D {score:.2f}"
    if score >= 0.15:
        return "review", f"2D 불확실 {score:.2f}"
    if held >= HELD:  # splash art under a game or stream overlay looks like a screenshot
        return "review", "오래 머문 정지 화면"
    return "rejected", f"2D 아님 {score:.2f}"


def save_png(path, image):
    ok, data = cv2.imencode(".png", image, [cv2.IMWRITE_PNG_COMPRESSION, 4])
    if not ok:
        raise OSError(f"cannot encode {path}")
    Path(path).write_bytes(data.tobytes())  # cv2.imwrite fails on non-ASCII Windows paths


def thumb(image, long_side=360):
    small = cv2.resize(image, fit(image.shape[1], image.shape[0], long_side), interpolation=cv2.INTER_AREA)
    data = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 82])[1]
    return "data:image/jpeg;base64," + base64.b64encode(data.tobytes()).decode()


def write_sheet(path, title, rows):
    names = {"selected": "확정", "review": "검수 필요", "rejected": "제외 (저장 안 함)"}
    parts = [f"<!doctype html><meta charset=utf-8><title>{html.escape(title)}</title><style>"
             "body{font:14px system-ui;margin:24px;background:#17181b;color:#e8e8ea}"
             "div{display:flex;flex-wrap:wrap;gap:12px}figure{margin:0;width:200px}"
             "img{width:100%;border-radius:4px}figcaption{color:#a9abb2;margin-top:4px}</style>"
             f"<h1>{html.escape(title)}</h1>"]
    for status, name in names.items():
        items = [r for r in rows if r[0] == status]
        parts.append(f"<h2>{name} {len(items)}장</h2><div>")
        parts += [f"<figure><img src='{src}'><figcaption>{html.escape(text)}</figcaption></figure>"
                  for _, src, text in items]
        parts.append("</div>")
    Path(path).write_text("".join(parts), encoding="utf-8")


def process(path, out, models):
    began = time.time()
    info = scan(path)
    chosen, shots = pick_candidates(info)
    wanted, views = set(chosen), []
    for index, when, frame in frames(path):
        if index in wanted:
            view = View(index, when, to_bgr(frame), float(info["unsettled"][index]),
                        sliding=bool(info["slide"][index] > SLIDING))
            view.panel = blurred_bars(view.image)
            view.blurred = view.panel is not None
            view.panel = view.panel or flat_bars(view.image)
            view.footage = bool(view.panel) and stillness(info, view.index) < STILL
            shrink(view)
            view.image = None  # a long video has thousands of candidates; the few that stay are read again below
            views.append(view)
    if len(views) < len(wanted):  # the file ended earlier than at the first reading
        raise OSError(f"cannot read {path} to its end")
    sift = cv2.SIFT_create(1500)
    much_footage = sum(v.footage for v in views) * WINDOW >= FOOTAGE
    for view in views:  # a landscape drawing on a plain page may move for a moment
        view.footage &= view.blurred or much_footage
    footage_panels = {v.panel for v in views if v.footage} if much_footage else set()
    examined = len(views)
    # Moving footage is never saved, so it skips matching; one entry per stretch is reported.
    stretches = []
    for before, view in zip([None] + views, views):
        if view.footage:
            if before is None or not before.footage:
                stretches.append([])
            stretches[-1].append(view)
    views = [v for v in views if not v.footage]
    views = drop_still_repeats(views)
    for view in views:
        describe(view, sift)
    groups = group(views)
    # One value per picture, so a picture that stays up for a minute does not set the norm.
    # The upper quartile ignores the fades and flashes this value has to catch.
    typical = float(np.percentile([max(views[m].sharp for m in g) for _, g in groups], 75)) if groups else 0.0
    holding = {i: sum(len(views[m].repeats) for m in members) * WINDOW for kept, members in groups for i in kept}
    entries = [(views[i], [f for m in members for f in views[m].repeats])
               for kept, members in groups for i in kept]
    number = {id(views[i]): n for n, (kept, _) in enumerate(groups, 1) for i in kept}
    held = {id(views[i]): seconds for i, seconds in holding.items()}
    for stretch in stretches:
        middle = stretch[len(stretch) // 2]
        middle.status, middle.reason = "rejected", "동영상 장면"
        entries.append((middle, [v.index for v in stretch]))

    # The full pictures, one at a time. They are written beside the earlier result, which gives way only when all are there.
    target = Path(out) / Path(path).stem
    fresh = target / "new.part"
    shutil.rmtree(fresh, ignore_errors=True)
    for name in ("selected", "review"):
        (target / name).mkdir(parents=True, exist_ok=True)
        (fresh / name).mkdir(parents=True)
    waiting = {view.index: (view, same) for view, same in entries}
    rows, records, written = [], [], []
    try:
        for index, _, frame in frames(path):
            if index not in waiting:
                continue
            view, same = waiting.pop(index)
            view.image = to_bgr(frame)
            if id(view) in held:
                paused = view.panel is not None and any(same_panel(view.panel, p) for p in footage_panels)
                if view.sharp >= FAINT * typical:
                    view.classes = models.classify(view.image, view.panel if view.blurred or paused else None)
                view.status, view.reason = judge(view, typical, held[id(view)], paused)
            label = f"g{number[id(view)]:03d}" if id(view) in number else "clip"
            name = f"f{view.index:05d}_t{view.time:06.2f}_{label}.png"
            if view.status != "rejected":
                save_png(fresh / view.status / name, view.image)
                written.append(Path(view.status) / name)
            rows.append((view.status, thumb(view.image), f"{label}  {view.time:.2f}s  {view.reason}"))
            records.append({"file": name, "status": view.status, "reason": view.reason,
                            "group": number.get(id(view)), "frame": view.index, "time": round(view.time, 3),
                            "sharpness": round(view.sharp, 1), "unsettled": round(view.unsettled, 3),
                            "classes": view.classes, "same_picture_frames": sorted(same)})
            view.image = None
        if waiting:  # the file ended earlier than at the first reading; what is there from before stays
            raise OSError(f"cannot read {path} to its end")
        count = {s: sum(r["status"] == s for r in records) for s in ("selected", "review", "rejected")}
        summary = {"video": Path(path).name, "frames_scanned": len(info["times"]), "shots": shots,
                   "frames_examined_full_size": examined, "pictures": len(groups), **count,
                   "seconds": round(time.time() - began, 1)}
        # the list goes the same way as the pictures, so that the earlier ones leave only when all of the new result is in place
        (fresh / "result.json").write_text(
            json.dumps({"summary": summary, "images": records}, ensure_ascii=False, indent=1), encoding="utf-8")
        write_sheet(fresh / "review.html", Path(path).stem, rows)
        for file in (*written, "result.json", "review.html"):
            os.replace(fresh / file, target / file)
        for name in ("selected", "review"):
            for old in (target / name).glob("f[0-9]*_t*.png"):  # only this engine's own files
                if Path(name) / old.name not in written:
                    old.unlink()
    finally:
        shutil.rmtree(fresh, ignore_errors=True)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("videos", nargs="+", type=Path)
    parser.add_argument("-o", "--out", type=Path, default=Path("output"))
    parser.add_argument("--models", type=Path, default=homes.MODELS)
    args = parser.parse_args()
    models = Models(args.models)
    for video in args.videos:
        print(json.dumps(process(video, args.out, models), ensure_ascii=False))


if __name__ == "__main__":
    main()
