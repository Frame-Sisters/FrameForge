"""Second half of the installation, run by setup.ps1 with the Python of .venv. Safe to run again: what is there is left alone.

    .venv\\Scripts\\python installer\\setup.py [--train] [--score] [--nodes <ComfyUI\\custom_nodes>] [--lang <code>] [--dry-run]

Every model comes from the page of those who made it, at a fixed version. Nothing of it is part of the installer.
"""
from __future__ import annotations

import argparse
import codecs
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

INSTALLER = Path(__file__).resolve().parent
ROOT = INSTALLER.parent
LOG = ROOT / "setup.log"   # setup.ps1 writes into the same file

# repo, version, files, folder under the program, GB
TAGGER = ("KaraKaraWitch/haruka-tagger", "a65f3de8a32da3a40eec6b41bd45b47ad1a1e7be",
          ["haruka-tagger.onnx", "haruka-tagger_metadata.json"], "models/tagger/haruka", 0.85)
CLASSIFIER = ("deepghs/anime_classification", "5ee62e06f5f4cd68a1c2f3bc5dc9805e827d37df",
              ["caformer_s36_v1.3_focal/model.onnx", "caformer_s36_v1.3_focal/meta.json"], "models/anime_classification", 0.15)
# GB on the disk when done, and the free space needed on the way
SPACE = {"program": (3.3, 4.0), "train": (13.3, 15.0), "score": (1.4, 8.0)}
SCORER = ("vision.safetensors", "style.safetensors", "head.safetensors", "config.json", "preprocessor_config.json")   # in models/quality


# ---------------------------------------------------------------- what is shown, in the language of the installer

WORDS = {}   # setup-words.json of one language


def load_words(lang):
    everything = json.loads((INSTALLER / "setup-words.json").read_text(encoding="utf-8"))
    WORDS.clear()
    WORDS.update(everything.get(lang) or everything["en"])


def w(key, *values):
    if not WORDS:
        load_words("en")
    return WORDS[key].format(*values)


# What train_setup.py and fetch.py print is Korean or plain English. Here it is put into the installer's language;
# the program itself reads the lines as they are, so those scripts stay unchanged.
CHILD_LINES = [
    (r"학습 도구 sd-scripts 받는 중", "sd_scripts"),
    (r"학습 환경 설치 중 \(약 4GB를 받습니다\)", "training_env"),
    (r"(.+) 받는 중", "downloading"),
    (r"(.+) 받기가 중간에 끊겼습니다\.", "broken"),
    (r"(.+)의 보안 연결\(인증서\)을 확인하지 못해 받지 않았습니다\..*\((.+)\)", "untrusted"),   # net.py
    (r"굽기 준비가 끝났습니다\.", "ready"),
    (r"checksum differs: (.+)", "checksum"),
    (r"done: (.+)", "scorer_done"),
]


def translated(text):
    for pattern, key in CHILD_LINES:
        if found := re.fullmatch(pattern, text):
            return w(key, *found.groups())
    if text.startswith("없는 것: "):
        parts = {"학습 환경": w("lack_env"), "학습 도구 sd-scripts": w("lack_tool")}
        return w("lacking", ", ".join(parts.get(part, part) for part in text[len("없는 것: "):].split(", ")))
    if text.endswith(": 없음"):
        return f"{text[:-len('없음')]}{w('none')}"
    return text


def shim(script):
    """Runs a script of the program with its printed lines translated."""
    import builtins
    original = builtins.print

    def show(*values, **how):
        text = " ".join(str(value) for value in values)
        if not text.startswith('@{'):   # progress numbers for the program's window, not for a person
            original(translated(text), **how)

    builtins.print = show
    path = ROOT / script
    sys.argv = [str(path)]
    sys.path.insert(0, str(ROOT))
    try:
        runpy.run_path(str(path), run_name="__main__")
    except OSError as problem:
        show(str(problem))
        sys.exit(1)
    except SystemExit as stop:
        if isinstance(stop.code, str):
            show(stop.code)
            sys.exit(1)
        raise


# ---------------------------------------------------------------- ComfyUI reads our folders

START, END = "# >>> FrameForge: added by the FrameForge setup, taken out again by its uninstaller. Leave these two marks as they are.", "# <<< FrameForge"
LINKED = INSTALLER / "comfy-link.txt"   # the extra_model_paths.yaml files that got our entry, one per line


def comfy_entry():
    """Our part of ComfyUI's extra_model_paths.yaml: the approved LoRAs, and the Anima files the workflow asks for."""
    quoted = "'" + ROOT.as_posix().replace("'", "''") + "'"
    return "\n".join([START, "frameforge:", f"    base_path: {quoted}", "    loras: loras_approved", "    diffusion_models: models/anima",
                      "    text_encoders: models/anima", "    vae: models/anima", END, ""])


def without_entry(text):
    """The file without our part, and whether it was there."""
    start, end = text.find(START), text.find(END)
    if start < 0 or end < start:
        return text, False
    end = text.find("\n", end)
    return text[:start] + (text[end + 1:] if end >= 0 else ""), True


def link_comfy(comfy):
    """Adds our entry to the extra_model_paths.yaml of this ComfyUI and returns what to say. What is in the file stays, word for word;
    the file as it was is kept once as extra_model_paths.yaml.before-frameforge. Doing it again changes nothing."""
    file = comfy / "extra_model_paths.yaml"
    if not file.exists() and not (comfy / "main.py").exists() and not (comfy / "extra_model_paths.yaml.example").exists():
        return w("not_comfy", comfy, comfy_entry())
    approved = ROOT / "loras_approved"
    if not any(approved.glob("*.safetensors")):      # none approved yet: they get a folder of their own, shown as FrameForge\name in ComfyUI
        (approved / "FrameForge").mkdir(parents=True, exist_ok=True)
    before = file.read_bytes().decode("utf-8", errors="surrogateescape") if file.exists() else ""
    rest, was_there = without_entry(before)
    if not was_there and any(line.split("#")[0].rstrip() == "frameforge:" for line in before.splitlines()):
        return w("taken", file)
    newline = "\r\n" if "\r\n" in before else "\n"
    after = rest + ("" if not rest or rest.endswith("\n") else newline) + comfy_entry().replace("\n", newline)
    if after != before:
        kept = file.with_name(file.name + ".before-frameforge")
        if file.exists() and not kept.exists():
            shutil.copyfile(file, kept)
        temporary = file.with_name(file.name + ".frameforge-new")
        temporary.write_bytes(after.encode("utf-8", errors="surrogateescape"))
        os.replace(temporary, file)
    known = LINKED.read_text(encoding="utf-8").splitlines() if LINKED.exists() else []
    if str(file) not in known:
        LINKED.write_text("\n".join([*known, str(file)]) + "\n", encoding="utf-8")
    shown = "FrameForge\\name" if (approved / "FrameForge").is_dir() else "name"
    return w("linked", shown, file)


def unlink_comfy():
    """Takes our entry out of every file that got it; everything else in the file stays."""
    for line in LINKED.read_text(encoding="utf-8").splitlines() if LINKED.exists() else []:
        file = Path(line)
        try:
            before = file.read_bytes().decode("utf-8", errors="surrogateescape")
            rest, was_there = without_entry(before)
            if was_there and rest.strip():
                temporary = file.with_name(file.name + ".frameforge-new")
                temporary.write_bytes(rest.encode("utf-8", errors="surrogateescape"))
                os.replace(temporary, file)
            elif was_there:      # the file held nothing but our entry: the setup had made it
                file.unlink()
            print(f"{'Taken out of' if was_there else 'No FrameForge entry in'} {file}")
        except OSError as problem:
            print(f"{file}: {problem}")
    LINKED.unlink(missing_ok=True)


class Tee:
    """What goes to the window goes into the log too; of a progress line that redraws itself only the last state is kept."""

    def __init__(self, stream, log):
        self.stream, self.log, self.line = stream, log, ""

    def write(self, text):
        self.stream.write(text)
        *lines, self.line = (self.line + text).split("\n")
        for line in lines:
            self.log.write(line.rstrip("\r").rsplit("\r", 1)[-1] + "\n")
        if lines:
            self.log.flush()
        self.line = self.line[self.line.rfind("\r", 0, -1) + 1:]
        return len(text)

    def flush(self):
        self.stream.flush()

    def __getattr__(self, name):
        return getattr(self.stream, name)


def relay(command, everything=False, env=None, **extra):
    """Runs a program and raises if it fails. Its errors pass through us into the log; with `everything`, all of its output does.
    Otherwise stdout stays on the window itself, so pip still draws its progress bars."""
    env = {**(env or os.environ), "PYTHONUTF8": "1", "TQDM_POSITION": "-1"}   # the second keeps download bars although stderr is a pipe
    sys.stdout.flush()
    process = subprocess.Popen(command, env=env, stdout=subprocess.PIPE if everything else None,
                               stderr=subprocess.STDOUT if everything else subprocess.PIPE, **extra)
    decoder = codecs.getincrementaldecoder("oem" if everything and os.name == "nt" else "utf-8")("replace")
    pipe = process.stdout if everything else process.stderr
    with pipe:
        while block := pipe.read1(4096):
            sys.stderr.write(decoder.decode(block))
            sys.stderr.flush()
    if process.wait():
        raise subprocess.CalledProcessError(process.returncode, command)


def say(text):
    print(f"\n=== {text}", flush=True)


def has_nvidia():
    return bool(shutil.which("nvidia-smi"))


def running_from_here():
    """Is another program whose file lies in this folder running: FrameForge, Frame Search, a training? This run itself and
    what started it do not count. Nothing is closed."""
    if os.name != "nt":
        return False
    import ctypes
    from ctypes import wintypes

    class Entry(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("pid", wintypes.DWORD), ("heap", ctypes.c_size_t),
                    ("module", wintypes.DWORD), ("threads", wintypes.DWORD), ("parent", wintypes.DWORD),
                    ("priority", ctypes.c_long), ("flags", wintypes.DWORD), ("name", ctypes.c_wchar * 260)]

    kernel = ctypes.WinDLL("kernel32")
    kernel.CreateToolhelp32Snapshot.restype = kernel.OpenProcess.restype = wintypes.HANDLE
    for function in (kernel.Process32FirstW, kernel.Process32NextW):
        function.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
    kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    parents, entry = {}, Entry(size=ctypes.sizeof(Entry))
    snapshot = kernel.CreateToolhelp32Snapshot(2, 0)
    more = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
    while more:
        parents[entry.pid] = entry.parent
        more = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    kernel.CloseHandle(snapshot)
    mine, pid = set(), os.getpid()
    while pid in parents and pid not in mine:
        mine.add(pid)
        pid = parents[pid]
    prefix = os.path.normcase(str(ROOT)) + os.sep
    path = ctypes.create_unicode_buffer(32768)
    for pid in parents.keys() - mine:
        handle = kernel.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            continue
        length = wintypes.DWORD(len(path))
        found = kernel.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(length))
        kernel.CloseHandle(handle)
        if found and os.path.normcase(path.value).startswith(prefix):
            print(f"running: {path.value}")
            return True
    return False


def installed():
    """The parts an earlier run has finished; a retry needs no room for them."""
    done = set()
    if all((ROOT / folder / file).exists() for _, _, files, folder, _ in (TAGGER, CLASSIFIER) for file in files):
        done.add("program")
    try:
        sys.path.append(str(ROOT))
        import train_setup
        if not train_setup.lacking() and all(train_setup.find_models().values()):
            done.add("train")
    except (ImportError, OSError, ValueError):
        pass
    if all((ROOT / "models" / "quality" / file).exists() for file in SCORER):
        done.add("score")
    return done


def needed_space(train, score, have=()):
    wanted = [part for part in ("program", *(["train"] if train else []), *(["score"] if score else [])) if part not in have]
    done = sum(SPACE[part][0] for part in wanted)
    return max([done, *(done - SPACE[part][0] + SPACE[part][1] for part in wanted)])


def steps(args, nvidia):
    """[(what is said, function)] in the order they run."""
    python = sys.executable
    pip = [python, "-m", "pip", "install", "--no-cache-dir", "--disable-pip-version-check"]
    listed = INSTALLER / ("requirements-gpu.txt" if nvidia else "requirements-cpu.txt")

    def run(*command, **extra):
        relay([str(part) for part in command], cwd=ROOT, **extra)

    def model(repo, version, files, folder, _):
        from huggingface_hub import hf_hub_download
        for file in files:
            if not (ROOT / folder / file).exists():
                hf_hub_download(repo, file, revision=version, local_dir=ROOT / folder, token=False)

    def trainer():
        limits = (INSTALLER / "constraints-trainer.txt").as_uri()  # as an address: pip splits this value at spaces
        run(python, "-X", "utf8", "-u", __file__, "--lang", args.lang, "--shim", "train_setup.py", env={**os.environ, "PIP_CONSTRAINT": limits})

    def scorer():
        if not all((ROOT / "models" / "quality" / file).exists() for file in SCORER):
            run(ROOT / "trainer" / "venv" / "Scripts" / "python.exe", "-X", "utf8", "-u", __file__, "--lang", args.lang, "--shim", "models/quality/fetch.py")

    def nodes():
        target = Path(args.nodes) / "ComfyUI-FrameForge"
        shutil.copytree(ROOT / "ComfyUI-FrameForge", target, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))

    def link():
        print(link_comfy(Path(args.nodes).parent))

    def launcher():
        if running_from_here():   # opened while this was downloading: the two .exe files cannot be written then
            raise OSError(w("running"))
        run("cmd", "/c", ROOT / "launcher" / "build.bat", everything=True)   # the compiler says its errors on stdout
        if search.exists():   # not there when Frame Search was left out of the installation
            run("cmd", "/c", search, everything=True)

    search = ROOT / "FrameSearch" / "launcher" / "build.bat"
    found = [(w("packages"), lambda: run(*pip, "-r", listed)),
             (w("tagger"), lambda: model(*TAGGER)),
             (w("classifier"), lambda: model(*CLASSIFIER))]
    if args.train:
        found.append((w("trainer"), trainer))
    if args.score:
        found.append((w("scorer"), scorer))
    if args.nodes:
        found.append((w("nodes"), nodes))
        found.append((w("link"), link))
    found.append((w("launcher") if search.exists() else "FrameForge.exe", launcher))
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--train", action="store_true")
    parser.add_argument("--score", action="store_true", help="needs --train: it runs in the baking environment")
    parser.add_argument("--nodes", help="the custom_nodes folder of ComfyUI")
    parser.add_argument("--dry-run", action="store_true", help="only say what would be done")
    parser.add_argument("--lang", default="en", help="the installer's language, a key of setup-words.json")
    parser.add_argument("--shim", help=argparse.SUPPRESS)
    parser.add_argument("--unlink", action="store_true", help="only take the FrameForge entry out of ComfyUI's extra_model_paths.yaml (the uninstaller does this)")
    args = parser.parse_args()
    load_words(args.lang)
    if args.shim:
        shim(args.shim)
        return 0
    if args.unlink:
        unlink_comfy()
        return 0
    nvidia = has_nvidia()
    if (args.train or args.score) and not nvidia:
        print(w("no_nvidia"))
        args.train = args.score = False
    if args.score and not args.train and not (ROOT / "trainer" / "venv").exists():
        print(w("no_baking"))
        args.score = False
    if args.nodes and not Path(args.nodes).is_dir():
        print(w("no_folder", args.nodes))
        args.nodes = None
    if not args.nodes:
        print(w("no_comfy"))
    if not args.dry_run and running_from_here():
        print(w("running"))
        return 10
    todo = steps(args, nvidia)
    needed, free = needed_space(args.train, args.score, installed()), shutil.disk_usage(ROOT).free / 1e9
    print(w("space", f"{needed:.0f}", f"{free:.0f}"))
    if args.dry_run:
        print("\n".join(f"  {number}. {what}" for number, (what, _) in enumerate(todo, 1)))
        return 0
    if free < needed:
        print(w("no_space"))
        return 2
    for number, (what, step) in enumerate(todo, 1):
        say(f"{number}/{len(todo)}  {what}")
        step()
    say(w("done"))
    return 0


if __name__ == "__main__":
    load_words(next((after for one, after in zip(sys.argv, sys.argv[1:]) if one == "--lang"), "en"))
    try:
        log = open(LOG, "a", encoding="utf-8", errors="replace")
        sys.stdout = Tee(sys.stdout, log)
        if "--shim" not in sys.argv:   # the errors of a shimmed script reach the log through the run that started it
            sys.stderr = Tee(sys.stderr, log)
    except OSError as problem:
        print(w("no_log", problem))
    try:
        sys.exit(main())
    except Exception as problem:
        if not isinstance(problem, (OSError, subprocess.CalledProcessError, ImportError)):
            traceback.print_exc()
        print("\n" + w("stopped", problem))
        sys.exit(1)
