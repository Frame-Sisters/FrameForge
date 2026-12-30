"""Quality scores for the pictures of one artist, in a process of its own with the Python of trainer/ (it has torch).

    trainer/venv/.../python scoring.py <list.json> <artists/<name>>

list.json holds [[picture, file], ...]. Writes into the artist's folder
quality.json  {picture: {"stamp", "score"}}, higher is better; only the order means something
quality.npz   keys, stamps and the 1,920 numbers per picture the score is made from (models/quality/score.py),
              which an AI that learns the person's taste can start from
A scorer that is added later works the same way: it gets a list of pictures and returns a number for each.
"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from studio.words import t

SAVE_EVERY = 200


def main(listed, folder):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "models" / "quality"))
    from score import Scorer, prepare
    known = {}
    if (folder / "quality.npz").exists():
        with np.load(folder / "quality.npz") as stored:
            known = {key: (mark, values) for key, mark, values in zip(stored["keys"].tolist(), stored["stamps"].tolist(), stored["features"])}
    work = []
    for key, path in json.loads(listed.read_text(encoding="utf-8")):
        try:
            state = os.stat(path)
        except OSError:
            continue
        mark = [state.st_size, int(state.st_mtime)]
        if key not in known or known[key][0] != mark:
            work.append((key, path, mark))
    print("@" + json.dumps({"done": 0, "total": len(work)}), flush=True)
    if not work and (folder / "quality.json").exists():
        return 0
    scorer = Scorer()
    if scorer.device == "cpu":
        print("그래픽카드를 쓰지 못해 느리게 매깁니다.", flush=True)

    def save():
        if not known:
            return
        keys = list(known)
        features = np.stack([known[key][1] for key in keys]).astype(np.float16)
        temporary = folder / "quality.tmp.npz"
        np.savez(temporary, keys=keys, stamps=[known[key][0] for key in keys], features=features)
        os.replace(temporary, folder / "quality.npz")
        scores = features.astype(np.float32) @ scorer.weight + scorer.bias
        temporary = folder / "quality.tmp"
        temporary.write_text(json.dumps({key: {"stamp": known[key][0], "score": round(float(score), 3)}
                                         for key, score in zip(keys, scores)}, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, folder / "quality.json")

    def load(job):
        try:
            return prepare(job[1])
        except Exception as problem:  # one bad file must not end the run
            return problem

    failed = 0
    with ThreadPoolExecutor(4) as pool:
        for start in range(0, len(work), 32):
            jobs = work[start:start + 32]
            for number, ((key, _, mark), image) in enumerate(zip(jobs, pool.map(load, jobs)), start + 1):
                if isinstance(image, Exception):
                    failed += 1
                    print(t("읽지 못한 그림: {0} ({1})", key, type(image).__name__), flush=True)
                else:
                    known[key] = mark, scorer.features(image)
                if number % 5 == 0 or number == len(work):
                    print("@" + json.dumps({"done": number, "total": len(work), "failed": failed}), flush=True)
                if number % SAVE_EVERY == 0:
                    save()
    save()
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
