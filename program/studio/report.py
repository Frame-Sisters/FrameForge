"""What a person can paste into a question about an error: the program, the computer, the step and what went wrong last.

It may end up on a public page, so names, folders, logins and artists are masked before anyone sees it.
"""
from __future__ import annotations

import faulthandler
import os
import platform
import re
import subprocess
import sys
import threading
import time
import traceback
from collections import deque
from pathlib import Path

import homes
import train
from studio import VERSION

CRASH = homes.DATA / "artists" / "crash.txt"   # written while the program goes down, shown at the next start
recent = deque(maxlen=5)                       # mistakes of the program itself since it started
SECRET = re.compile(r"(?i)([\"']?(?:[\w-]*token|password|secret|cookies?|phpsessid|authorization|bearer|api[_-]?key|code|code_verifier|state)[\"']?\s*[=:]\s*[\"']?)[^\s\"'&,}]{6,}")


def keep(text):
    recent.append((time.strftime("%Y-%m-%d %H:%M:%S"), text))


def watch():
    """Catches what nobody else catches, also a hard crash. Returns what the last crash left behind."""
    CRASH.parent.mkdir(exist_ok=True)
    before = CRASH.read_text(encoding="utf-8", errors="replace").strip() if CRASH.exists() else ""
    file = open(CRASH, "w", encoding="utf-8", buffering=1)
    faulthandler.enable(file)

    def caught(kind, problem, trace):
        text = "".join(traceback.format_exception(kind, problem, trace))
        keep(text)
        if threading.current_thread() is threading.main_thread():  # the program ends now
            file.write(text)
    sys.excepthook = caught
    threading.excepthook = lambda given: caught(given.exc_type, given.exc_value, given.exc_traceback)
    return before


def masked(text, artists=()):
    home = Path.home()
    slashes = lambda path: r"[\\/]+".join(re.escape(part) for part in re.split(r"[\\/]+", str(path).rstrip("\\/")))
    text = re.sub(r"(?i)\b(bearer|basic)\s+[^\s\"']+", r"\1 ***", text)
    text = SECRET.sub(r"\1***", text)
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "<mail>", text)
    text = re.sub(r"(https?://[^\s?\"']+)\?[^\s\"']+", r"\1?***", text)
    text = re.sub(r"(pixiv\.net/\S*?users/|users?[\s:=\"]+)\d{3,}", r"\1***", text)
    text = re.sub(r"(?i)(youtube\.com/(?:@|(?:channel|c|user)/))[^\s/?\"'<>]+", r"\1***", text)
    text = re.sub(slashes(homes.ROOT), "<FrameForge>", text, flags=re.I)
    for name in sorted({n for n in artists if len(n) > 1}, key=len, reverse=True):
        text = text.replace(name, "<artist>")
    text = re.sub(r"<artist> ?\(\d+\)", "<artist>", text)   # the pixiv number that the folder of an artist carries
    text = re.sub(slashes(home), "~", text, flags=re.I)
    inside = r"(?:<artist>|[^\"'\n:*?<>|])*?(\.\w{2,5})?(?=(?!<artist>)[\"'\n:*?<>|]|$)"  # the rest of a path, up to the kind of file
    # what lies in the home folder, or in that of another user: only that it does, and the kind of file
    text = re.sub(r"(?<![\w<])~[\\/]+" + inside, r"~\\...\1", text, flags=re.M)
    text = re.sub(r"(?i)([a-z]:[\\/]+users[\\/]+)[^\\/\"':\n]+[\\/]+" + inside, r"\1<user>\\...\2", text, flags=re.M)
    text = re.sub(r"(?i)([a-z]:[\\/]+users[\\/]+)(?!<user>)[^\\/\"':\n]+", r"\1<user>", text)
    text = re.sub(r"(?i)(/home/|/users/)(?!<user>)[^\\/\s\"':]+", r"\1<user>", text)
    # any other folder: only the drive and the kind of file
    text = re.sub(r"(?i)(?<![\w<])([a-z]:)[\\/]++(?!users[\\/])" + inside, r"\1\\...\2", text, flags=re.M)
    text = re.sub(r"(?<![\w\\/:.~>])\\\\[\w.-]+[\\/]" + inside, r"\\\\...\1", text, flags=re.M)   # a folder on another computer
    for name in {home.name, os.environ.get("USERNAME", ""), os.environ.get("COMPUTERNAME", "")}:
        if len(name) > 2:
            text = re.sub(rf"(?i)(?<![\w<]){re.escape(name)}(?![\w>])", "<user>", text)
    return re.sub(r"\b(?=\w*\d)(?=\w*[A-Za-z])[\w-]{32,}\b", "***", text)


def graphics():
    try:
        done = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,memory.free,driver_version", "--format=csv,noheader"],
                              capture_output=True, text=True, timeout=10, creationflags=train.HIDDEN)
        return done.stdout.strip() or "none found"
    except (OSError, subprocess.TimeoutExpired):
        return "none found"


def write(studio, step, name, seen=""):
    """The whole text, masked."""
    lines = [f"FrameForge {VERSION}", f"System: {platform.platform()}, Python {platform.python_version()}", f"Graphics card: {graphics()}", f"Step: {step}"]
    try:
        work = studio.works.get(name)
        counts = work.counts()
        lines.append(f"Artist: {work.kind}, {counts['all']} pictures, {counts['tagged']} tagged, {counts['chosen']} chosen")
    except (ValueError, KeyError, OSError):
        pass
    job = train.read_json(train.JOB)
    plan = job and train.read_json(train.LORAS / job["name"] / "plan.json")
    if plan:
        state = studio.trainer.state()
        lines.append("Last training: " + ", ".join(f"{key} {plan[key]}" for key in ("base", "pictures", "passes", "steps", "strength", "every", "lap", "light") if key in plan)
                     + f"; {state['state']} at step {state['step']}")
        if state["state"] == "failed":
            lines += ["", "Training log:", *state["log"][-40:]]
    failed = [job for job in studio.jobs.past if job.state == "failed"][-2:]
    for job in failed:
        lines += ["", f"Failed: {job.kind}: {job.error}", *list(job.log)[-40:]]
    for when, text in recent:
        lines += ["", f"Error {when}:", text.strip()]
    if studio.crashed:
        lines += ["", "Last crash:", studio.crashed[-4000:]]
    if seen:
        lines += ["", "Window:", seen[:2000]]
    names = [w.name for w in studio.works.all()] + ([plan["name"]] if plan else [])
    return masked("\n".join(lines), names)
