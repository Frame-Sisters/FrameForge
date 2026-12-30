"""Prepares LoRA training: its own Python environment, sd-scripts and the Anima model files.

    .venv\\Scripts\\python train_setup.py            install what is missing
    .venv\\Scripts\\python train_setup.py --check    only say what is missing

    ... train_setup.py --base illustrious   the model file of another base (recipes.py) instead of Anima

Everything goes into trainer/, so the packages in .venv stay as they are. Model files that ComfyUI
already has are used from there. Running it again continues where it stopped.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import homes
import safe

HERE = Path(__file__).resolve().parent
TRAINER = homes.TRAINER
SCRIPTS = TRAINER / "sd-scripts"
SETTINGS = TRAINER / "settings.json"
PYTHON = TRAINER / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
COMMIT = "88ff6b5391e89822d0463df8769591273d0d28b1"  # kohya-ss/sd-scripts, 2026-11-23
TORCH = ["torch==2.8.0", "torchvision==0.23.0", "--index-url", "https://download.pytorch.org/whl/cu128"]
SOURCE = "https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/"
MODELS = {  # what the trainer calls it -> folder in ComfyUI/models, file
    "dit": ("diffusion_models", "anima-base-v1.0.safetensors"),
    "qwen3": ("text_encoders", "qwen_3_06b_base.safetensors"),
    "vae": ("vae", "qwen_image_vae.safetensors"),
}
HUGGING = "https://huggingface.co/"
CHECKPOINTS = {  # one file each: address, SHA-256, and the names people have it under in ComfyUI/models/checkpoints
    "illustrious": (HUGGING + "OnomaAIResearch/Illustrious-xl-early-release-v0/resolve/main/Illustrious-XL-v0.1.safetensors",
                    "3e15ba00387db678ab4a099f75771c4f5ac67fda9e7100a01d263eaf30145aa9", ("illustriousXL_v01.safetensors", "Illustrious-XL-v1.0.safetensors")),
    "sdxl": (HUGGING + "stabilityai/stable-diffusion-xl-base-1.0/resolve/main/sd_xl_base_1.0.safetensors",
             "31e35c80fc4829d14f90153f4c74cd59c90b779f6afe05a74cd6120b893f7e5b", ("sdXL_v10.safetensors", "sd_xl_base_1.0_0.9vae.safetensors", "sdXL_v10VAEFix.safetensors")),
    "pony": (HUGGING + "LyliaEngine/Pony_Diffusion_V6_XL/resolve/main/ponyDiffusionV6XL_v6StartWithThisOne.safetensors",
             "67ab2fd8ec439a89b3fedb15cc65f54336af163c7eb5e4f2acc98f090a29b0b3", ("ponyDiffusionV6XL.safetensors",)),
}
CHECKPOINT_GB = 6.9


def read_settings():
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def comfy_folders():
    return [folder for place in (Path.home(), Path.home() / "Documents") for comfy in sorted(place.glob("ComfyUI*"))
            for folder in (comfy / "models", comfy / "ComfyUI" / "models")]


def file_name(address):
    return address.rsplit("/", 1)[-1]


def find_models(base="anima"):
    """Where each model file is, None if it is nowhere. Paths in settings.json come first."""
    chosen = read_settings().get("models", {})
    if base != "anima":
        address, _, others = CHECKPOINTS[base]
        names = (file_name(address), *others)
        places = [Path(chosen[base])] if chosen.get(base) else []
        for folder in (homes.MODELS / base, *(folder / "checkpoints" for folder in comfy_folders())):
            places += [path for name in names for path in (folder / name, *folder.glob(f"*/{name}"))]
        return {"checkpoint": next((p for p in places if p.is_file()), None)}
    folders = [homes.MODELS / "anima", *comfy_folders()]
    found = {}
    for key, (kind, name) in MODELS.items():
        places = [Path(chosen[key])] if chosen.get(key) else []
        for folder in folders:
            places.append(folder / name)
            if (folder / kind).is_dir():
                places += [folder / kind / name, *(folder / kind).glob(f"*/{name}")]
        found[key] = next((p for p in places if p.is_file()), None)
    return found


def choose(base, path):
    """Uses this checkpoint of the person's own for the base; None goes back to the usual one."""
    if path is not None:
        path = Path(path)
        try:
            with open(path, "rb") as file:
                size = int.from_bytes(file.read(8), "little")
                keys = json.loads(file.read(size)) if size < 1 << 26 else {}
        except (OSError, ValueError):
            keys = {}
        if not any(key.startswith("conditioner.embedders.1.model.") for key in keys) or not any(key.startswith("model.diffusion_model.") for key in keys):
            raise ValueError("SDXL 계열의 체크포인트 파일(.safetensors)이 아닙니다.")
        if "v_pred" in keys:
            raise ValueError("v-prediction 방식의 모델은 아직 쓸 수 없습니다.")
    settings = read_settings()
    models = {key: value for key, value in settings.get("models", {}).items() if key != base}
    safe.write(SETTINGS, json.dumps({**settings, "models": {**models, **({base: str(path)} if path else {})}}, ensure_ascii=False, indent=1))


def missing(base="anima"):
    lacks = lacking()
    return lacks + [file_name(CHECKPOINTS[base][0]) if key == "checkpoint" else MODELS[key][1] for key, path in find_models(base).items() if path is None]


def lacking():
    """What of the trainer itself is not there; the same for every base."""
    lacks = []
    if not (TRAINER / "installed.txt").exists() or not PYTHON.exists():
        lacks.append("학습 환경")
    if not (SCRIPTS / "anima_train_network.py").exists():
        lacks.append("학습 도구 sd-scripts")
    return lacks


def download(address, target):
    """Goes on where an earlier download broke off."""
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    have = partial.stat().st_size if partial.exists() else 0
    try:
        reply = urllib.request.urlopen(urllib.request.Request(address, headers={"Range": f"bytes={have}-"} if have else {}))
    except urllib.error.HTTPError as problem:
        if problem.code != 416:   # 416: everything is there already
            raise
        reply, have = urllib.request.urlopen(address), 0
    with reply, open(partial, "ab" if have and reply.status == 206 else "wb") as file:
        done = file.tell()
        total, shown = int(reply.headers.get("Content-Length") or 0) + done, -1
        total *= bool(reply.headers.get("Content-Length"))
        while block := reply.read(1 << 22):
            file.write(block)
            done += len(block)
            if total and done * 20 // total != shown:
                shown = done * 20 // total
                print(f"  {target.name} {done / 1e9:.1f} / {total / 1e9:.1f} GB", flush=True)
                print("@" + json.dumps({"done": done >> 20, "total": total >> 20}), flush=True)
    if total and done != total:
        raise OSError(f"{target.name} 받기가 중간에 끊겼습니다.")
    os.replace(partial, target)


def fetch(base):
    """The checkpoint of one of CHECKPOINTS, checked against its SHA-256."""
    address, wanted, _ = CHECKPOINTS[base]
    target = homes.MODELS / base / file_name(address)
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    needed = CHECKPOINT_GB * 1e9 - (partial.stat().st_size if partial.exists() else 0)
    if shutil.disk_usage(target.parent).free < needed + 2e9:
        raise OSError(f"디스크에 빈 자리가 모자랍니다. {CHECKPOINT_GB:.0f}GB가 필요합니다.")
    download(address, target)
    print("받은 파일을 확인하는 중", flush=True)
    found = hashlib.sha256()
    with open(target, "rb") as file:
        while block := file.read(1 << 24):
            found.update(block)
    if found.hexdigest() != wanted:
        target.unlink()
        raise OSError(f"{target.name}이 원본과 다릅니다. 다시 받아 주세요.")


def install():
    TRAINER.mkdir(exist_ok=True)
    if not (SCRIPTS / "anima_train_network.py").exists():
        print("학습 도구 sd-scripts 받는 중", flush=True)
        with urllib.request.urlopen(f"https://codeload.github.com/kohya-ss/sd-scripts/zip/{COMMIT}") as reply:
            zipfile.ZipFile(io.BytesIO(reply.read())).extractall(TRAINER)
        if SCRIPTS.exists():
            shutil.rmtree(SCRIPTS)
        (TRAINER / f"sd-scripts-{COMMIT}").rename(SCRIPTS)
    done = TRAINER / "installed.txt"
    if not done.exists() or not PYTHON.exists():
        print("학습 환경 설치 중 (약 4GB를 받습니다)", flush=True)
        if not PYTHON.exists():
            subprocess.run([sys.executable, "-m", "venv", str(TRAINER / "venv")], check=True)
        needs = [line for line in (SCRIPTS / "requirements.txt").read_text(encoding="utf-8").splitlines()
                 if line.strip() and not line.lstrip().startswith(("#", "-e"))]
        listed = TRAINER / "requirements.txt"
        listed.write_text("\n".join(needs) + "\n", encoding="utf-8")
        pip = [str(PYTHON), "-m", "pip", "install", "--no-cache-dir", "--disable-pip-version-check"]
        limits = next((f for f in (HERE / "installer" / "constraints-trainer.txt", HERE / "release" / "installer" / "constraints-trainer.txt") if f.exists()), None)
        told = os.environ if "PIP_CONSTRAINT" in os.environ or not limits else {**os.environ, "PIP_CONSTRAINT": limits.as_uri()}  # the versions it was tested with, as the installer does
        subprocess.run([*pip, *TORCH], check=True, env=told)
        subprocess.run([*pip, "-r", str(listed)], check=True, env=told)
        done.write_text(f"sd-scripts {COMMIT}\n", encoding="utf-8")
    for key, path in find_models().items():
        if path is None:
            kind, name = MODELS[key]
            print(f"{name} 받는 중", flush=True)
            download(SOURCE + f"{kind}/{name}", homes.MODELS / "anima" / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--base", choices=list(CHECKPOINTS))
    args = parser.parse_args()
    if args.base:
        try:
            if find_models(args.base)["checkpoint"] is None:
                fetch(args.base)
        except OSError as problem:
            print(getattr(problem, "strerror", None) or problem)
            return True
        print(f"{args.base}: {find_models(args.base)['checkpoint']}")
        return False
    if not args.check:
        install()
    for key, path in find_models().items():
        print(f"{MODELS[key][1]}: {path or '없음'}")
    lacks = missing()
    print("없는 것: " + ", ".join(lacks) if lacks else "굽기 준비가 끝났습니다.")
    return bool(lacks)


if __name__ == "__main__":
    sys.exit(main())
