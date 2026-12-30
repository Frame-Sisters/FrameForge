"""Give every cropped picture Danbooru tags with an ONNX tagger on the graphics card.

    python tag.py               new or changed pictures only
    python tag.py --all         everything again

Reads cropped/index.json (see crop.py) and changes no picture. Writes tags/tags.json: per picture
every tag that scores at least FLOOR, with its score, so a threshold can be moved later without
running the model again. tags/tags.html shows the counts and the pictures by framing.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

import homes
import safe

HERE = Path(__file__).resolve().parent
SIZE = 448         # the model looks at a square of this many pixels
BATCH = 8
FLOOR = 0.05       # tags below this score are not stored
SAVE_EVERY = 400   # pictures between two saves, so that an interrupted run continues from there
FRAMING = {"close-up": "클로즈업", "portrait": "얼굴·어깨", "upper body": "상반신", "cowboy shot": "카우보이샷",
           "feet out of frame": "발만 잘림", "full body": "전신", "lower body": "하반신", "wide shot": "멀리서"}
FRAMED = 0.2       # below this no framing tag is trusted


# ---------------------------------------------------------------- model

class Haruka:
    """KaraKaraWitch/haruka-tagger, Apache-2.0; knows characters up to about early 2026."""
    repo = "KaraKaraWitch/haruka-tagger"
    files = "haruka-tagger.onnx", "haruka-tagger_metadata.json"
    thresholds = {"general": 0.35, "character": 0.95}  # lower ones are often an older, similar character

    @staticmethod
    def labels(path):
        about = json.loads(Path(path).read_text(encoding="utf-8"))
        kinds = about["tag_to_category"]
        names = [about["idx_to_tag"][str(i)] for i in range(about["total_tags"])]
        # Guessed artists and years say nothing about what a picture shows.
        return [(n, None if kinds.get(n) in ("artist", "year") else kinds.get(n, "general")) for n in names]

    @staticmethod
    def tensor(square):
        data = (square.astype(np.float32) / 255 - np.float32([0.485, 0.456, 0.406])) / np.float32([0.229, 0.224, 0.225])
        return data.transpose(2, 0, 1)

    @staticmethod
    def scores(output):
        return 1 / (1 + np.exp(-output.astype(np.float32)))


MODEL = Haruka


def spaced(name):
    """Danbooru's cowboy_shot becomes cowboy shot; faces such as ^_^ or 0_0 stay as they are."""
    return name.replace("_", " ") if re.search(r"[a-z]{2}", name) else name


class Tagger:
    def __init__(self, folder):
        self.model = MODEL
        place = folder / "tagger" / "haruka"
        paths = [place / file for file in self.model.files]
        if not all(path.exists() for path in paths):
            from huggingface_hub import hf_hub_download
            print(f"태거 모델을 내려받습니다 (처음 한 번): {self.model.repo}")
            for file in self.model.files:
                hf_hub_download(self.model.repo, file, local_dir=place, token=False)
        self.labels = [(spaced(tag), kind) for tag, kind in self.model.labels(paths[1])]
        import onnxruntime as ort
        ort.set_default_logger_severity(3)
        if hasattr(ort, "preload_dlls"):
            ort.preload_dlls(directory="")  # the CUDA files that pip put into this environment
        wanted = [p for p in ("CUDAExecutionProvider", "CPUExecutionProvider") if p in ort.get_available_providers()]
        self.session = ort.InferenceSession(str(paths[0]), providers=wanted)
        self.gpu = self.session.get_providers()[0] == "CUDAExecutionProvider"
        entry = self.session.get_inputs()[0]
        self.input = entry.name
        self.batch = entry.shape[0] if isinstance(entry.shape[0], int) else BATCH

    def load(self, path):
        with Image.open(path) as image:
            return self.prepare(image.convert("RGB"))

    def prepare(self, image):
        side = max(image.size)
        square = Image.new("RGB", (side, side), "white")
        square.paste(image, ((side - image.width) // 2, (side - image.height) // 2))
        return self.model.tensor(np.asarray(square.resize((SIZE, SIZE), Image.Resampling.BICUBIC)))

    def run(self, tensors):
        output = self.session.run(None, {self.input: np.stack(tensors)})[0]
        for scores in self.model.scores(output):
            found = {}
            for i in np.argsort(-scores):
                if scores[i] < FLOOR:
                    break
                tag, kind = self.labels[i]
                if kind:
                    found.setdefault(kind, {})[tag] = round(float(scores[i]), 3)
            yield found


# ---------------------------------------------------------------- reading the result

def framing(tags):
    general = tags.get("general", {})
    best = max(FRAMING, key=lambda t: general.get(t, 0))
    return best if general.get(best, 0) >= FRAMED else None


def over(tags, kind, limits):
    return [t for t, s in tags.get(kind, {}).items() if s >= limits[kind]]


def summary(images, limits):
    frames, people, characters = Counter(), Counter(), Counter()
    grey = unnamed = 0
    for entry in images.values():
        tags = entry["tags"]
        general = over(tags, "general", limits)
        frames[FRAMING.get(framing(tags), "판정 안 됨")] += 1
        people["한 명" if "solo" in general else "두 명 이상이거나 불확실"] += 1
        grey += any(t in general for t in ("monochrome", "greyscale"))
        names = over(tags, "character", limits)
        characters.update(names)
        unnamed += not names
    characters["(이름을 못 붙인 그림)"] = unnamed
    return [("구도", frames), ("인원", people), ("흑백", Counter({"흑백": grey, "컬러": len(images) - grey})),
            ("캐릭터", characters)]


PAGE = """<!doctype html><html lang="ko"><meta charset="utf-8"><title>태그 결과</title>
<style>body{background:#1b1e20;color:#e6e6e6;font:15px "Malgun Gothic",sans-serif;margin:24px}
h2{font-size:17px;margin:28px 0 10px}section{display:flex;flex-wrap:wrap;gap:10px}
td{padding:2px 14px 2px 0}td+td{text-align:right}.t{gap:48px;align-items:flex-start}
details div{max-height:60vh;overflow:auto}img{height:190px;border-radius:4px}summary{cursor:pointer;margin:10px 0}</style>
<section class="t">%s</section><h2>구도별 그림</h2><p>그림에 마우스를 올리면 태그가 보입니다.</p>%s</html>"""


def overview(path, images, limits, tables):
    def table(title, counts):
        rows = "".join(f"<tr><td>{html.escape(k)}</td><td>{n}</td></tr>" for k, n in counts.most_common())
        return f"<details open><summary>{title}</summary><div><table>{rows}</table></div></details>"
    groups = {}
    for key, entry in images.items():
        hint = ", ".join(over(entry["tags"], "character", limits) + over(entry["tags"], "general", limits))
        groups.setdefault(FRAMING.get(framing(entry["tags"]), "판정 안 됨"), []).append(
            f'<img loading="lazy" src="../cropped/{html.escape(key, quote=True)}" title="{html.escape(hint, quote=True)}">')
    safe.write(path, PAGE % ("".join(table(*t) for t in tables), "".join(
        f"<details><summary>{name} {len(cards)}장</summary><section>{''.join(cards)}</section></details>"
        for name, cards in sorted(groups.items(), key=lambda g: -len(g[1])))))


# ---------------------------------------------------------------- run

def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", type=Path, default=homes.YOUTUBE, help="folder that holds cropped/ and models/")
    parser.add_argument("--models", type=Path, help="folder that holds tagger/, <base>/models if not given")
    parser.add_argument("--all", action="store_true", help="tag every picture again")
    args = parser.parse_args()
    base = args.base.resolve()
    source = base / "cropped" / "index.json"
    if not source.exists():
        print("잘라 둔 그림이 없습니다. crop.bat을 먼저 실행해 주세요.")
        return 1
    crops = json.loads(source.read_text(encoding="utf-8"))["images"]
    crops = {key: crop for key, crop in crops.items() if not crop.get("open")}  # not decided yet, see crop.py --open
    out = base / "tags"
    out.mkdir(exist_ok=True)
    index = out / "tags.json"
    old = json.loads(index.read_text(encoding="utf-8")) if index.exists() else {}
    before = old.get("images", {}) if old.get("model") == MODEL.repo and not args.all else {}
    limits = MODEL.thresholds
    images, work, failed = {}, [], 0
    for key, crop in crops.items():
        try:
            state = (base / "cropped" / key).stat()
        except OSError:
            failed += 1
            print(f"실패: 자른 그림이 없음: {key}")
            continue
        stamp = [state.st_size, int(state.st_mtime)]
        images[key] = before[key] if before.get(key, {}).get("stamp") == stamp else None
        if not images[key]:
            work.append((key, {"video": crop["video"], "title": crop["title"], "size": crop["size"], "stamp": stamp}))

    def save():
        done = {key: entry for key, entry in images.items() if entry}
        safe.write(index, json.dumps({"model": MODEL.repo, "floor": FLOOR, "thresholds": limits,
                                 "images": done}, ensure_ascii=False, separators=(",", ":")))
        return done

    if work:
        tagger = Tagger(args.models or homes.MODELS)
        print(f"새로 태그를 달 그림 {len(work)}장, " + ("GPU로 실행합니다." if tagger.gpu else
              "GPU를 쓰지 못해 CPU로 실행합니다. 느리지만 결과는 같습니다."))

        def load(job):
            try:
                return tagger.load(base / "cropped" / job[0])
            except (OSError, ValueError) as error:
                return error

        start = time.time()
        with ThreadPoolExecutor(4) as pool:
            for at in range(0, len(work), tagger.batch):
                jobs = work[at:at + tagger.batch]
                ready = []
                for job, tensor in zip(jobs, pool.map(load, jobs)):
                    if isinstance(tensor, Exception):
                        failed += 1
                        print(f"실패: {job[0]}: {tensor}")
                    else:
                        ready.append((job, tensor))
                if ready:
                    tensors = [tensor for _, tensor in ready]
                    tensors += [tensors[-1]] * (tagger.batch - len(tensors))
                    for ((key, about), _), tags in zip(ready, tagger.run(tensors)):
                        images[key] = {**about, "tags": tags}
                done = at + len(jobs)
                if done // SAVE_EVERY > at // SAVE_EVERY:
                    save()
                print(f"{min(done, len(work))}/{len(work)}", flush=True)
        print(f"걸린 시간 {time.time() - start:.0f}초")
    images = save()
    tables = summary(images, limits)
    overview(out / "tags.html", images, limits, tables)
    for title, counts in tables:
        print(f"\n[{title}]")
        for name, number in counts.most_common(25):
            print(f"  {name}: {number}장")
    print(f"\n완료: 새로 태그 {len(work) - failed if work else 0}장, 전체 {len(images)}장, 실패 {failed}장")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
