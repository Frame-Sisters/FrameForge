"""Everything that takes long runs as a job in one of three lines; each line does one job after the other.

net   collecting from the internet
cpu   cutting and measuring pictures
gpu   tagging, scoring and baking: never two at once, and none while a LoRA is being baked
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
import time
import traceback
from collections import deque

import train
from studio.words import t

LINES = ("net", "cpu", "gpu")
COUNTED = re.compile(r"(\d+)/(\d+)")
OVER = ("finished", "failed", "stopped")


class Failed(Exception):
    """Something the person should read as it is."""


class Job:
    def __init__(self, number, artist, kind, title, line, work, needs, again):
        self.number, self.artist, self.kind, self.title, self.line, self.work, self.needs = number, artist, kind, title, line, work, needs
        self.state, self.note, self.done, self.total, self.error = "waiting", "", 0, None, ""
        self.log, self.process, self.asked, self.force, self.held = deque(maxlen=300), None, False, False, False
        self.failed, self.ended = 0, None
        self.again = again  # what to ask for when the program ended before the job

    def show(self):
        return {key: getattr(self, key) for key in ("number", "artist", "kind", "title", "line", "state", "note", "done", "total",
                                                    "error", "asked", "held", "failed")} | {"lora": self.again.get("name")}

    def run(self, *command, cwd=train.HERE, read=None):
        """Runs one program and follows what it prints. Raises when it fails."""
        if self.asked:
            raise InterruptedError
        self.process = subprocess.Popen([str(part) for part in command], cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", creationflags=train.HIDDEN)
        if self.asked:  # stopped in the moment it began
            self.process.terminate()
        for line in self.process.stdout:
            line = line.rstrip()
            if line.startswith("@{"):
                told = json.loads(line[1:])
                self.done, self.total = told.get("done", self.done), told.get("total", self.total)
                self.failed = told.get("failed", self.failed)
                continue
            if line:
                self.log.append(line)
            found = COUNTED.fullmatch(line)
            if found:
                self.done, self.total = map(int, found.groups())
            elif read:
                read(line)
        code = self.process.wait()
        self.process = None
        if self.asked:
            raise InterruptedError
        if code:
            raise Failed(next((line for line in reversed(self.log) if line.strip()), ""))

    def python(self, script, *arguments, **more):
        self.run(sys.executable, "-X", "utf8", "-u", train.HERE / script, *arguments, **more)


class Jobs:
    def __init__(self):
        self.lock, self.wake = threading.RLock(), threading.Condition()
        self.waiting, self.now, self.past = {line: [] for line in LINES}, dict.fromkeys(LINES), deque(maxlen=30)
        self.number, self.memory, self.card, self.asked_at, self.ended = 0, None, None, 0, 0
        self.begun = lambda artist: None  # called for every new job
        for line in LINES:
            threading.Thread(target=self._work, args=(line,), daemon=True).start()

    def add(self, artist, kind, title, line, work, needs=0, /, **again):
        """`needs` is the graphics memory in MB below which the job waits. The same job is never in line twice;
        an artist can have several trainings there, which their names tell apart."""
        with self.lock:
            for job in self.all():
                if (job.artist, job.kind, job.again.get("name")) == (artist, kind, again.get("name")):
                    return job
            self.number += 1
            job = Job(self.number, artist, kind, title, line, work, needs, again)
            self.waiting[line].append(job)
        self.begun(artist)
        with self.wake:
            self.wake.notify_all()
        return job

    def all(self):
        """Every job that runs or waits."""
        with self.lock:
            return [job for line in LINES for job in ([self.now[line]] if self.now[line] else []) + self.waiting[line]]

    def busy(self, artist, *kinds):
        return any(job.artist == artist and (not kinds or job.kind in kinds) for job in self.all())

    def find(self, number):
        job = next((job for job in self.all() if job.number == number), None)
        if not job:
            raise ValueError(t("이미 끝난 일입니다."))
        return job

    def stop(self, number):
        with self.lock:
            job = self.find(number)
            job.asked = True
            if job in self.waiting[job.line]:
                self.waiting[job.line].remove(job)
                self._end(job, "stopped")
            elif job.process and job.process.poll() is None:
                job.process.terminate()

    def close(self):
        for job in self.all():
            try:
                self.stop(job.number)
            except (ValueError, OSError):
                pass

    def free(self):
        """Free graphics memory in MB, asked at most every five seconds."""
        if time.time() - self.asked_at > 5:
            self.asked_at = time.time()
            self.memory = train.free_memory()
        return self.memory

    def total(self):
        """Graphics memory of the card in MB. It does not change while the program runs."""
        if self.card is None:
            self.card = train.free_memory("total")
        return self.card

    def state(self):
        with self.lock:
            return {"jobs": [job.show() for job in self.all()], "past": [job.show() for job in list(self.past)[::-1][:12]], "ended": self.ended}

    def log(self, number):
        return list(next((job.log for job in [*self.all(), *self.past] if job.number == number), []))

    def _end(self, job, state, error=""):
        with self.lock:
            job.state, job.error, job.note, job.ended = state, error, "", time.time()
            self.past.append(job)
            self.ended += 1

    def _clear(self, job):
        """Waits until the graphics card is free for this job."""
        while not job.asked:
            free = self.free()
            if train.Trainer().running():
                job.note, job.held = t("굽기가 끝나면 이어서 시작합니다."), False
            elif not job.force and free is not None and free < job.needs:
                job.note = t("그래픽카드 메모리가 {0}GB밖에 비어 있지 않아 기다립니다. {1}GB쯤 필요하니 컴피나 게임을 끄면 바로 시작합니다.",
                             f"{free / 1024:.1f}", f"{job.needs / 1024:.0f}")
                job.held = True
            else:
                job.note, job.held = "", False
                return
            time.sleep(1)
        raise InterruptedError

    def _work(self, line):
        while True:
            with self.wake:
                self.wake.wait_for(lambda: self.waiting[line], timeout=5)
            with self.lock:
                if not self.waiting[line]:
                    continue
                job = self.now[line] = self.waiting[line].pop(0)
                job.state = "working"
            state, error = "finished", ""
            try:
                if line == "gpu":
                    self._clear(job)
                job.work(job)
            except InterruptedError:
                state = "stopped"
            except (Failed, ValueError) as problem:
                state, error = "failed", str(problem)
            except Exception as problem:  # the next job must still get its turn
                state, error = "failed", f"{type(problem).__name__}: {problem}"
                job.log.extend(traceback.format_exc().splitlines())
            with self.lock:
                if job.asked and state == "failed":
                    state, error = "stopped", ""
                self.now[line] = None
                self._end(job, state, error)
