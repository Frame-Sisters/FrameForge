"""One local page to train a style LoRA for Anima from a folder of captioned pictures.

    python train.py            opens http://127.0.0.1:8766 in the browser

The work is done by kohya's sd-scripts in trainer/ (see train_setup.py), started in the background.
It keeps going when the page or this program is closed; the page finds it again when opened later.
Pictures and captions are only read. Each LoRA gets a folder loras/<name>/:
<name>.safetensors             the finished LoRA, <name>-step0000NNNN.safetensors the ones on the way,
                               <name>-average.safetensors the average of those (train_worker.py)
sample/                        test pictures drawn on the way
<name>-step0000NNNN-state/     what a broken-off training goes on from; the last two while it runs, none after it is finished
look.json                      only when the training was asked to wait after its first picture: {"waiting": true} until the person has answered
plan.json, images.json, dataset.toml, prompts.json, train.log, <name>_run/   what was asked and what happened;
                               "at" in the plan: the steps at which a LoRA is saved and test pictures are drawn; older plans have
                               none and keep their fixed distance "every", also when they go on;
                               "out" in the plan: what was left out of the captions, which images.json holds as they are read, also when it goes on;
                               "closed" in the plan: the person has thrown away what was not chosen, so it does not go on
train_prompts.json keeps the test prompts used last for each folder of pictures, by its name.
"""
from __future__ import annotations

import argparse
import base64
import glob
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import exams
import recipes
import homes
import safe
import train_setup

HERE = Path(__file__).resolve().parent
LORAS = homes.DATA / "loras"
JOB = homes.TRAINER / "job.json"  # the training started last
PROMPTS_FILE = homes.DATA / "train_prompts.json"
PORT = 8766
PICTURES = {".png", ".jpg", ".jpeg", ".webp"}
KINDS = {".png": "image/png", ".webp": "image/webp"}
PROMPTS = 8  # most test pictures drawn each time; the page has the same number
RANK, RESOLUTION = 32, 1024
NEEDS_MB = recipes.BASES["anima"]["needs"][0]  # free GPU memory below this gets a warning
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_json(path, data):
    safe.write(path, json.dumps(data, ensure_ascii=False, indent=1))


# ---------------------------------------------------------------- the pictures

def read_folder(folder):
    """Captioned pictures in the folder and below it, {path: caption}, and how many have no caption."""
    captioned, without = {}, 0
    for path in sorted(folder.rglob("*")):
        if path.suffix.lower() in PICTURES and path.is_file():
            try:
                caption = " ".join(path.with_suffix(".txt").read_text(encoding="utf-8-sig").split())
            except (OSError, ValueError):
                caption = ""
            if caption:
                captioned[str(path)] = caption
            else:
                without += 1
    return captioned, without


def describe(folder, out=None):
    """`out`: the looks that a character LoRA leaves out of its captions, None for the usual ones."""
    captioned, without = read_folder(folder)
    paths, advised = list(captioned), {"style": exams.recommend(captioned, "style"), "character": character_prompts(captioned, out)}
    last = (read_json(PROMPTS_FILE) or {}).get(folder.name)
    return {"folder": str(folder), "name": free_name(folder.name), "count": len(paths), "without": without,
            "examples": random.Random(1).sample(paths, min(12, len(paths))),
            "prompts": last or advised["style"], "last": last, "advised": advised, "looks": exams.looks(captioned.values())}


def character_prompts(captioned, out=None, whole=True):
    out = [tag for tag, _, usual in exams.looks(captioned.values()) if usual] if out is None else out
    return exams.recommend({path: exams.without(text, out) for path, text in captioned.items()}, "character", whole)


def pick_folder(start, title="LoRA로 구울 그림 폴더", files=None, ends=PICTURES):
    """The Windows folder dialog, in its own process because it needs the main thread. With `files`, the name of that kind, a list of files."""
    code = ("import json, sys, tkinter, tkinter.filedialog as f; r = tkinter.Tk(); r.withdraw();"
            "r.attributes('-topmost', True);"
            "a = dict(parent=r, initialdir=sys.argv[1], title=sys.argv[2]);"
            "print(json.dumps(f.askopenfilenames(filetypes=[(sys.argv[3], sys.argv[4])], **a) if sys.argv[3] else f.askdirectory(**a)))")
    done = subprocess.run([sys.executable, "-X", "utf8", "-c", code, str(start), title, files or "", " ".join(f"*{end}" for end in sorted(ends))],
                          capture_output=True, encoding="utf-8", creationflags=HIDDEN)
    if done.returncode and os.name == "nt":  # a Python without tkinter, as the installer brings: the dialog of Windows itself
        done = subprocess.run(["powershell.exe", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-EncodedCommand", base64.b64encode(WINDOWS_DIALOG.encode("utf-16-le")).decode()],
                              capture_output=True, encoding="utf-8", creationflags=HIDDEN, stdin=subprocess.DEVNULL,
                              env={**os.environ, "FF_START": str(start), "FF_TITLE": title, "FF_KIND": files or "", "FF_ENDS": ";".join(f"*{end}" for end in sorted(ends))})
    if done.returncode:
        raise ValueError("폴더 창을 열지 못했습니다. 폴더 주소를 붙여 넣어 주세요.")
    return json.loads(done.stdout) or ([] if files else "")


# The same two dialogs without tkinter. What it needs comes in FF_START, FF_TITLE, FF_KIND and FF_ENDS; the answer is JSON like tkinter's.
WINDOWS_DIALOG = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
Add-Type -AssemblyName System.Windows.Forms
$top = New-Object System.Windows.Forms.Form
$top.TopMost = $true
$found = @()
if ($env:FF_KIND) {
    $dialog = New-Object System.Windows.Forms.OpenFileDialog
    $dialog.Multiselect = $true
    $dialog.Title = $env:FF_TITLE
    $dialog.Filter = $env:FF_KIND + '|' + $env:FF_ENDS
    if (Test-Path -LiteralPath $env:FF_START -PathType Container) { $dialog.InitialDirectory = $env:FF_START }
    if ($dialog.ShowDialog($top) -eq [System.Windows.Forms.DialogResult]::OK) { $found = @($dialog.FileNames) }
} else {
    $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
    $dialog.Description = $env:FF_TITLE
    $dialog.ShowNewFolderButton = $false
    if (Test-Path -LiteralPath $env:FF_START -PathType Container) { $dialog.SelectedPath = $env:FF_START }
    if ($dialog.ShowDialog($top) -eq [System.Windows.Forms.DialogResult]::OK) { $found = @($dialog.SelectedPath) }
}
$quoted = @($found | ForEach-Object { '"' + ($_ -replace '\\', '/' -replace '"', '') + '"' })
if ($env:FF_KIND) { [Console]::Out.Write('[' + ($quoted -join ', ') + ']') }
elseif ($quoted.Count) { [Console]::Out.Write($quoted[0]) }
else { [Console]::Out.Write('""') }
"""


# ---------------------------------------------------------------- the training

# What sd-scripts writes into its log when it turns to something, in the order it does so
MARKS = {"model": ("Loading Qwen3 text encoder", "Loading Anima VAE", "loading model for process", "load StableDiffusion checkpoint"),
         "pictures": ("caching latents",), "captions": ("caching Text Encoder outputs",), "main": ("Loading Anima DiT",)}


def preparing(folder):
    """(what, done, of) for a training that sd-scripts has not reported on yet: what it is busy with, from its log."""
    try:
        text = (folder / "train.log").read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    at, what = max((text.rfind(mark), what) for what, marks in MARKS.items() for mark in marks)
    if at < 0:
        return "open", None, None
    count = re.findall(r"(\d+)/(\d+) \[", text[at:]) if what in ("pictures", "captions") else []
    return (what, int(count[-1][0]), int(count[-1][1])) if count else (what, None, None)

def clean_name(text):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", text).strip(" .")[:60]


def free_name(wanted):
    wanted = clean_name(wanted) or "lora"
    name, number = wanted, 2
    while (LORAS / name).exists():
        name, number = f"{wanted}-{number}", number + 1
    return name


def alive(pid):
    """Whether the process is still our trainer; Windows gives old numbers to new programs."""
    if os.name != "nt":
        try:
            os.waitpid(pid, os.WNOHANG)
        except OSError:
            pass
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                  ctypes.POINTER(wintypes.DWORD)]
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return False
    try:
        code, size, name = wintypes.DWORD(), wintypes.DWORD(1024), ctypes.create_unicode_buffer(1024)
        kernel.GetExitCodeProcess(handle, ctypes.byref(code))
        kernel.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size))
        return code.value == 259 and os.path.normcase(name.value) == os.path.normcase(str(train_setup.PYTHON))
    finally:
        kernel.CloseHandle(handle)


def last_lines(path, count=60):
    try:
        with open(path, "rb") as file:
            file.seek(max(0, os.path.getsize(path) - 60000))
            text = file.read().decode("utf-8", "replace")
    except OSError:
        return []
    lines = [line.split("\r")[-1].rstrip() for line in text.replace("\r\n", "\n").rstrip("\r\n").split("\n")]
    return [line for line in lines if line][-count:]


def free_memory(what="free"):
    """Graphics memory in MB that is free, or that the card has with what="total"."""
    try:
        done = subprocess.run(["nvidia-smi", f"--query-gpu=memory.{what}", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True, timeout=10, creationflags=HIDDEN)
        return int(done.stdout.split()[0])
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None


def write_dataset(folder, base="anima", resolution=RESOLUTION):
    """What sd-scripts reads about the pictures listed in images.json."""
    dropped = 0.05 if base == "anima" else 0  # the SDXL trainer cannot leave captions out now and then when it reads them beforehand
    listed = json.dumps((folder / "images.json").as_posix(), ensure_ascii=False)
    (folder / "dataset.toml").write_text(
        f"[[datasets]]\nresolution = {resolution}\nbatch_size = 1\nenable_bucket = true\n"
        "min_bucket_reso = 256\nmax_bucket_reso = 2048\nbucket_reso_steps = 64\nbucket_no_upscale = true\n\n"
        f"[[datasets.subsets]]\nmetadata_file = {listed}\nnum_repeats = 1\ncaption_dropout_rate = {dropped}\n",
        encoding="utf-8")


def options(folder, name, steps, rate, every, sample_every, models, samples, light=0, state=None, resume=None, base="anima", rank=RANK):
    """Everything sd-scripts is told. Reasons for the values are in the README.
    light   1 and 2 need less graphics memory and take longer; the result is the same
    state   whether to save what a broken-off training can go on from
    resume  such a state"""
    about = recipes.BASES[base]
    if about["family"] == "anima":
        kind = [
            "--pretrained_model_name_or_path", models["dit"], "--qwen3", models["qwen3"], "--vae", models["vae"], "--network_module", "networks.lora_anima",
            "--optimizer_args", "weight_decay=0.01", "betas=(0.9,0.99)",
            "--lr_scheduler", "warmup_stable_decay", "--lr_warmup_steps", min(100, steps // 10),
            "--lr_decay_steps", steps * 2 // 5, "--lr_scheduler_min_lr_ratio", 0.1,
            "--timestep_sampling", "sigmoid", "--gradient_checkpointing_skip_blocks", 0 if light else 7,
            *(["--blocks_to_swap", 14] if light > 1 else []), "--qwen_image_vae_2d"]
    else:
        kind = [
            "--pretrained_model_name_or_path", models["checkpoint"], "--network_module", "networks.lora", "--sdpa", "--max_token_length", 225,
            "--optimizer_args", "weight_decay=0.01", "--lr_scheduler", "cosine", "--lr_warmup_steps", steps // 20,
            "--min_snr_gamma", 5, "--sample_sampler", about["sampler"], *(["--fp8_base_unet"] if light else [])]
    return [
        *kind, "--dataset_config", folder / "dataset.toml", "--output_dir", folder, "--output_name", name,
        "--save_model_as", "safetensors", "--save_precision", "bf16", "--save_every_n_steps", every,
        "--network_dim", rank, "--network_alpha", about["alpha"] * rank // RANK,
        "--network_train_unet_only", "--learning_rate", rate, "--max_train_steps", steps,
        "--optimizer_type", "AdamW8bit", "--mixed_precision", "bf16", "--seed", 42, "--gradient_checkpointing",
        *(["--save_state", "--save_last_n_steps_state", every] if state else []),
        *(["--resume", resume, "--skip_until_initial_step"] if resume else []),
        "--cache_latents", "--cache_text_encoder_outputs",
        "--max_data_loader_n_workers", 0, "--run_control",
        *(["--sample_prompts", folder / "prompts.json", "--sample_every_n_steps", sample_every, *([] if resume else ["--sample_at_first"])]
          if samples else []),
    ]


class Trainer:
    def __init__(self):
        self.lock = threading.Lock()

    def running(self):
        job = read_json(JOB)
        return bool(job) and alive(job["pid"])

    def start(self, source, name, strength, passes, prompts, kind="style", base="anima", card=16, look=False, out=()):
        """`look`: the first test picture is shown and nothing is baked before the person has said so.
        `out`: tags for the looks of a character that this LoRA does not get to read; the captions in the folder stay as they are."""
        about = recipes.BASES[base]
        with self.lock:
            if self.running():
                raise ValueError("이미 굽고 있습니다.")
            lacks = train_setup.missing(base)
            if lacks:
                raise ValueError("아직 준비되지 않았습니다: " + ", ".join(lacks))
            name = clean_name(name)
            if not name:
                raise ValueError("LoRA 이름을 적어 주세요.")
            folder = LORAS / name
            if folder.exists():
                raise ValueError(f"'{name}'은 이미 있습니다. 다른 이름을 적어 주세요.")
            captioned, _ = read_folder(source)
            if not captioned:
                raise ValueError("캡션이 있는 그림이 없는 폴더입니다.")
            out = [tag for tag, *_ in exams.looks(captioned.values()) if tag in set(out)] if kind == "character" else []
            folder.mkdir(parents=True)
            steps = max(10, len(captioned) * passes)
            at = recipes.stops(len(captioned), passes, steps)
            every = max(b - a for a, b in zip([0, *at], at))
            rate, (light, size) = about["strengths"][strength], about["cards"][card]
            write_json(folder / "images.json", {path: {"caption": recipes.caption(base, exams.without(text, out))} for path, text in captioned.items()})
            write_dataset(folder, base)
            write_json(folder / "prompts.json", [
                {"prompt": recipes.prompt(base, p), "negative_prompt": about["negative"], "width": about[size][0], "height": about[size][1],
                 "sample_steps": about["steps"], "scale": about["scale"], "seed": 42} for p in prompts])
            if prompts:
                write_json(PROMPTS_FILE, {**(read_json(PROMPTS_FILE) or {}), source.name: prompts})
            write_json(folder / "plan.json", {
                "name": name, "base": base, "model": str(train_setup.find_models(base).get("checkpoint") or ""), "card": card, "light": light, "kind": kind, "source": str(source), "pictures": len(captioned), "passes": passes, "steps": steps,
                "strength": strength, "learning_rate": rate, "every": every, "sample_every": every, "lap": recipes.lap(passes), "at": at, "look": bool(look and prompts), "out": list(out),
                "started": time.time()})
            self._launch(folder)

    @staticmethod
    def _launch(folder, **more):
        command = [train_setup.PYTHON, "-u", HERE / "train_worker.py", folder]
        environment = {**os.environ, "COLUMNS": "200", "PYTHONUTF8": "1"}
        with open(folder / "train.log", "wb") as log:
            process = subprocess.Popen([str(part) for part in command], cwd=train_setup.SCRIPTS, env=environment,
                                       stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                       creationflags=HIDDEN)
        write_json(JOB, {"name": folder.name, "pid": process.pid, **more})

    def again(self, name, light=False):
        """Goes on with a training that broke off or was stopped, from the last state it saved, else from the start.
        `light` makes it need less graphics memory than before."""
        with self.lock:
            if self.running():
                raise ValueError("이미 굽고 있습니다.")
            folder = LORAS / clean_name(name)
            plan = read_json(folder / "plan.json")
            if not plan or not unfinished(folder):
                raise ValueError("이어서 구울 LoRA가 없습니다.")
            lacks = train_setup.missing(plan.get("base", "anima"))
            if lacks:
                raise ValueError("아직 준비되지 않았습니다: " + ", ".join(lacks))
            images = read_json(folder / "images.json") or {}
            there = {path: about for path, about in images.items() if Path(path).exists()}  # some may have been taken out since
            if not there:
                raise ValueError("학습하던 그림들이 폴더에 없습니다.")
            if len(there) < len(images):
                write_json(folder / "images.json", there)
            found = states(folder)
            if light:
                self._lighter(folder, plan, bool(found))
            (folder / (folder.name + "_run") / "status.json").unlink(missing_ok=True)
            if waits(folder):
                (folder / "look.json").unlink()
            self._launch(folder, begun=found[0][0] if found else 0)

    @staticmethod
    def _lighter(folder, plan, begun):
        """The next setting that needs less graphics memory. First what only takes longer; a smaller LoRA and smaller pictures
        come last, and only when nothing is saved yet: a training cannot go on with another size."""
        level = plan.get("light", 0) + 1
        if level < len(recipes.BASES[plan.get("base", "anima")]["needs"]):
            plan["light"] = level
        elif not begun and plan.get("rank", RANK) == RANK:
            plan["rank"] = RANK // 2
        elif not begun and plan.get("resolution", RESOLUTION) == RESOLUTION:
            plan["resolution"] = RESOLUTION * 3 // 4
            write_dataset(folder, plan.get("base", "anima"), plan["resolution"])
        write_json(folder / "plan.json", plan)

    def command(self, name):
        """pause, resume or stop, and go after the first test picture. Before the first step there is nothing to save, so stop just ends it."""
        with self.lock:
            job = read_json(JOB)
            if not job or not alive(job["pid"]):
                raise ValueError("굽고 있지 않습니다.")
            folder = LORAS / job["name"]
            run, asking = folder / (job["name"] + "_run"), waits(folder)
            if name == "go":
                return write_json(folder / "look.json", {"waiting": False}) if asking else None
            if asking or (read_json(run / "status.json") or {}).get("state") not in ("running", "paused"):
                if name != "stop":
                    raise ValueError("준비가 끝나고 굽기 시작하면 쓸 수 있습니다.")
                write_json(JOB, {**job, "stopped": True})
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(job["pid"]), "/T", "/F"], capture_output=True,
                                   creationflags=HIDDEN)
                else:
                    os.kill(job["pid"], 15)
                if asking and not any(folder.glob("*.safetensors")):  # nothing is baked yet, so the name can be used again
                    clear(folder)
                return
            asked = {"command": name, **({"save": True, "save_state": True} if name == "stop" else {})}  # it can go on later
            (run / "commands").mkdir(exist_ok=True)
            write_json(run / "commands" / f"{time.time_ns()}_{name}.json", asked)
            write_json(JOB, {**job, "asked": name, "asked_at": time.time()})

    def state(self):
        job = read_json(JOB)
        if not job:
            return None
        folder = LORAS / job["name"]
        plan = read_json(folder / "plan.json")
        if not plan:
            return None
        status = read_json(folder / (job["name"] + "_run") / "status.json") or {}
        state = status.get("state", "starting")
        if state in ("starting", "running") and waits(folder):
            state = "asking"
        final = state in ("finished", "stopped", "failed", "interrupted", "aborted")
        if not alive(job["pid"]):
            if job.get("stopped"):
                state = "stopped"
            elif state not in ("finished", "stopped"):
                state = "failed"
        elif final:
            state = "averaging" if state == "finished" else "ending"
        made, doing = results(folder), None
        if state == "starting":  # sd-scripts stays "starting" while it draws the pictures from before the first step
            wanted = 0 if job.get("begun") else len(read_json(folder / "prompts.json") or [])
            drawn = sum(len(s["pictures"]) for s in made["samples"] if s["step"] == 0)
            doing = preparing(folder) if not status else ("first", drawn, wanted) if drawn < wanted else ("ready", None, None)
        done = (status.get("last_command") or {})
        waiting = job.get("asked") if state in ("running", "paused") and done.get("time", 0) < job.get("asked_at", 0) else None
        log = last_lines(folder / "train.log")
        saved = states(folder) if state in ("stopped", "failed") else []
        resume = (saved[0][0] if saved else 0) if state in ("stopped", "failed") and not plan.get("closed") else None
        return {"plan": plan, "state": state, "asked": waiting, "step": max((status.get("progress") or {}).get("global_step", 0), job.get("begun", 0)),
                "resume": resume, "loss": (status.get("loss") or {}).get("average"), "left": time_left(folder / (job["name"] + "_run"), status, plan["steps"], job.get("begun", 0)),
                "log": log, "memory": any("out of memory" in line.lower() for line in log) if state == "failed" else False,
                "doing": doing, **made}


def waits(folder):
    """Whether this training has drawn its first picture and waits for the person."""
    return bool((read_json(folder / "look.json") or {}).get("waiting"))


def clear(folder):
    """Removes a training that never began. Windows holds the files for a moment after the program has ended."""
    for _ in range(20):
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            break
        time.sleep(0.25)


def time_left(run, status, steps, begun=0):
    """Seconds to go, from the average since the first step without pauses. sd-scripts often leaves its own empty."""
    step, start, paused = (status.get("progress") or {}).get("global_step", 0), status.get("started_at"), 0
    if step - begun < 10 or not start:
        return None
    try:
        lines = (run / "events.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:  # being written right now
            continue
        if event["event"] == "run_start" or event["event"] == "samples_generated" and event["step"] == 0:
            start, paused = event["ts"], 0  # this file goes on when a training goes on
        paused += event.get("paused_sec") or 0
    return max(0, steps - step) * max(0, status["updated_at"] - start - paused) / (step - begun)


def whole(path):
    """Whether a PNG is finished: the training program is still writing it until its end mark is there."""
    with open(path, "rb") as file:
        file.seek(max(0, path.stat().st_size - 12))
        return file.read()[4:8] == b"IEND"


def complete(path):
    """Whether a .safetensors file has everything its head announces; a crash can cut it off."""
    try:
        with open(path, "rb") as file:
            length = int.from_bytes(file.read(8), "little")
            head = json.loads(file.read(length))
        return path.stat().st_size == 8 + length + max((about["data_offsets"][1] for key, about in head.items() if key != "__metadata__"), default=0)
    except (OSError, ValueError, KeyError, TypeError, OverflowError, MemoryError):
        return False


def states(folder):
    """[(step, folder)] a training can go on from, the newest first. The random numbers are written last."""
    found = []
    for path in folder.glob(f"{glob.escape(folder.name)}-step*-state"):
        step = re.search(r"-step(\d+)-state$", path.name)
        files = list(path.glob("*")) if step else []
        if any(f.name.startswith("random_states") for f in files) and all(f.stat().st_size for f in files) and complete(path / "model.safetensors"):
            found.append((int(step[1]), path))
    return sorted(found, reverse=True)


def unfinished(folder):
    """Whether this training ended before its last step."""
    plan, name = read_json(folder / "plan.json"), folder.name
    job, status = read_json(JOB) or {}, read_json(folder / f"{name}_run" / "status.json") or {}
    return bool(plan) and not plan.get("closed") and status.get("state") != "finished" and not complete(folder / f"{name}.safetensors") and not (
        job.get("name") == name and alive(job["pid"]))


def results(folder):
    """The LoRA files and test pictures of one training, by step."""
    name = folder.name
    files, samples = [], {}
    for path in folder.glob("*.safetensors"):
        found = path.stem.startswith(name) and re.fullmatch(r"-step(\d{8})", path.stem[len(name):])
        if not (found or path.stem in (name, f"{name}-average")) or not complete(path):  # a file of the person's in this folder
            continue
        files.append({"file": path.name, "step": int(found[1]) if found else None, "size": path.stat().st_size})
    pictures = sorted(p for p in (folder / "sample").glob("*.png") if whole(p))
    averaged = sorted(p.name for p in pictures
                      if re.fullmatch(r"_average_\d\d", p.stem[len(name):]))
    for path in pictures:
        found = re.fullmatch(r"_(\d{6})_(\d\d)_\d+_\d+", path.stem[len(name):])
        e = re.fullmatch(r"_e0+_(\d\d)_\d+_\d+", path.stem[len(name):])
        if found or e:
            step, number = (int(found[1]), int(found[2])) if found else (0, int(e[1]))
            samples.setdefault(step, {})[number] = path.name
    return {"files": sorted(files, key=lambda f: (f["step"] is None, f["step"] or 0)),
            "samples": [{"step": s, "pictures": [p for _, p in sorted(n.items())]} for s, n in sorted(samples.items())]
                       + [{"step": None, "pictures": averaged}] * bool(averaged)}


def finished_loras():
    shown = []
    for file in LORAS.glob("*/plan.json"):
        plan = read_json(file)
        if plan:
            shown.append({"plan": plan, **results(file.parent)})
    return sorted((s for s in shown if s["files"]), key=lambda s: -s["plan"]["started"])


# ---------------------------------------------------------------- page

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_): pass

    def reply(self, body, kind="application/json", code=200, cache="no-store"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        try:
            self.wfile.write(body)
        except ConnectionError:
            pass

    def local(self):
        """Other web sites must not reach this server through the person's browser."""
        port = self.server.server_address[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (not origin or origin.split("//")[-1] in hosts)

    def picture(self, path):
        kind = KINDS.get(path.suffix.lower(), "image/jpeg")
        self.reply(path.read_bytes(), kind, cache="private, max-age=86400")

    def do_GET(self):
        if not self.local():
            return self.reply({"error": "local only"}, code=403)
        address = urlsplit(self.path)
        query = {key: values[0] for key, values in parse_qs(address.query).items()}
        if address.path == "/":
            return self.reply((HERE / "train_page.html").read_bytes(), "text/html; charset=utf-8")
        if address.path == "/api/state":
            job = self.server.trainer.state()
            if job:
                from studio import report
                names = [p.name for folder in (homes.DATA / "datasets", LORAS) for p in folder.glob("*") if p.is_dir()]
                job["copy"] = report.masked("\n".join(job["log"]), names)  # what goes to the clipboard may be pasted anywhere
            return self.reply({"app": "frameforge-train", "job": job})
        if address.path == "/api/start":  # what the form needs
            folders = sorted(str(p) for p in (homes.DATA / "datasets").glob("*") if p.is_dir())
            return self.reply({"folders": folders, "missing": train_setup.missing(), "free": free_memory(),
                               "needs": NEEDS_MB, "loras": finished_loras()})
        if address.path == "/example" and query.get("path") in self.server.examples:
            return self.picture(Path(query["path"]))
        if address.path == "/sample":
            path = LORAS / Path(query.get("name", "")).name / "sample" / Path(query.get("file", "")).name
            if path.suffix == ".png" and path.is_file():
                return self.picture(path)
        self.reply({"error": "not found"}, code=404)

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if not self.local() or self.headers.get("Content-Type") != "application/json":
            return self.reply({"error": "local only"}, code=403)
        try:
            data = json.loads(raw)
            answer = {"ok": True}
            if self.path in ("/api/pick", "/api/folder"):
                chosen = data["folder"].strip().strip('"') if self.path == "/api/folder" else pick_folder(homes.DATA / "datasets")
                if not chosen:
                    return self.reply({"folder": None})
                if not Path(chosen).is_absolute() or not Path(chosen).is_dir():
                    raise ValueError("그런 폴더가 없습니다.")
                answer = describe(Path(chosen).resolve())
                self.server.examples.update(answer["examples"])
            elif self.path == "/api/train":
                prompts = [str(p).strip() for p in data["prompts"] if str(p).strip()][:PROMPTS]
                self.server.trainer.start(Path(data["folder"]), str(data["name"]), str(data["strength"]),
                                          min(200, max(1, int(data["passes"]))), prompts)
            elif self.path == "/api/command" and data["command"] in ("pause", "resume", "stop"):
                self.server.trainer.command(data["command"])
            elif self.path == "/api/open":
                folder = LORAS / Path(data["name"]).name
                if folder.is_dir() and os.name == "nt":
                    os.startfile(folder)
            else:
                return self.reply({"error": "not found"}, code=404)
        except (KeyError, TypeError, AttributeError, json.JSONDecodeError):
            return self.reply({"error": "잘못된 요청입니다."}, code=400)
        except (ValueError, OSError) as problem:
            return self.reply({"error": str(problem)}, code=400)
        self.reply(answer)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # on Windows this would let two copies share the port


def already_open(address):
    try:
        with urllib.request.urlopen(address + "/api/state", timeout=5) as reply:
            return json.load(reply).get("app") == "frameforge-train"
    except (OSError, ValueError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    address = f"http://127.0.0.1:{args.port}"
    try:
        server = Server(("127.0.0.1", args.port), Handler)
    except OSError:
        if not already_open(address):
            print(f"{address} 를 다른 프로그램이 쓰고 있습니다. --port 로 다른 번호를 지정해 주세요.")
            return 1
        if not args.no_browser:
            webbrowser.open(address)
        return 0
    server.trainer, server.examples = Trainer(), set()
    print(f"굽기 화면: {address}\n이 창을 닫아도 굽던 LoRA는 계속 구워집니다. 다시 열면 이어서 보입니다.")
    if not args.no_browser:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
