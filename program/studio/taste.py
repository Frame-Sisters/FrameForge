"""What the person liked and disliked, kept as material for an AI that learns it later (that AI is not built yet).

artists/<name>/taste.jsonl gets one line for every decision, in the order they were made:
{"time", "picture", "step": 3 or 5, "mark": "up" | "down" | null, "why", "learn", "score"}   null takes the mark back
{"time", "picture", "step": 5, "age": "young" | "middle" | "mature" | "male"}
why     "picked"  chosen by hand in the first choice
        "passed"  looked at in the first choice and left in
        "again"   taken out in the last choice because it is not so good after all
        "ratio"   taken out only for the balance; "same": a twin of another picture. Both have "learn": false
        "back"    put back in during the last choice
        "earlier" taken over from the time before this file; "earlier, reason unknown" has "learn": false
score   the quality score at that moment, if there was one
The numbers that describe each picture (see scoring.py) are in quality.npz beside it, so that learning can start from them.
"""
from __future__ import annotations

import json
import threading
import time

NOT_TAUGHT = {"ratio", "same", "old", "earlier, reason unknown"}


class Taste:
    def __init__(self, folder):
        self.file = folder / "taste.jsonl"
        self.lock = threading.Lock()
        self.counted = None, {}

    def write(self, lines):
        if not lines:
            return
        now = round(time.time())
        with self.lock, open(self.file, "a+b") as raw:
            if raw.seek(0, 2):  # a line cut off when the computer went down gets its end, so that it does not take the next one with it
                raw.seek(-1, 2)
                if raw.read(1) != b"\n":
                    raw.write(b"\n")
        with self.lock, open(self.file, "a", encoding="utf-8", newline="\n") as file:
            file.writelines(json.dumps({"time": now, **line}, ensure_ascii=False) + "\n" for line in lines)

    def mark(self, pictures, step, mark, why, scores):
        self.write([{"picture": key, "step": step, "mark": mark, "why": why, "learn": why not in NOT_TAUGHT,
                     "score": scores.get(key, {}).get("score")} for key in pictures])

    def ages(self, items):
        self.write([{"picture": key, "step": 5, "age": age} for key, age in items.items()])

    def lines(self):
        if not self.file.exists():
            return
        with open(self.file, encoding="utf-8", errors="replace") as file:  # also when cut inside a letter
            for line in file:
                try:
                    yield json.loads(line)
                except ValueError:  # cut off when the computer went down
                    continue

    def learned(self):
        """The last word on every picture: {picture: {"mark", "age"}}, without what must not be learned."""
        found = {}
        for line in self.lines():
            about = found.setdefault(line["picture"], {})
            if "age" in line:
                about["age"] = line["age"]
            else:
                about["mark"] = line["mark"] if line.get("learn", True) else None
        return found

    def count(self):
        changed = self.file.stat().st_mtime_ns if self.file.exists() else None
        if self.counted[0] != changed:
            found = self.learned().values()
            self.counted = changed, {"up": sum(f.get("mark") == "up" for f in found), "down": sum(f.get("mark") == "down" for f in found),
                                     "ages": sum(bool(f.get("age")) for f in found)}
        return self.counted[1] or {"up": 0, "down": 0, "ages": 0}
