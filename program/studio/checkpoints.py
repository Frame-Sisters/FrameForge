"""Finds the SDXL checkpoints on this computer and looks at one before a LoRA is baked on it.

look()    reads only the head of the file and a few of its weights, a moment for each: is it whole, is it an SDXL model,
          is it marked as v-prediction, and which of the originals (recipes.py) it was made from
check()   also takes the SHA-256 of the whole file and asks Civitai what it is. Only the hash is sent.

Which original it comes from: every fine-tune moves the weights of SDXL 1.0 in a direction of its own, and what is made from
the fine-tune keeps most of that direction. checkpoints.npz holds a sample of the weights of the three originals;
the file belongs to the one whose direction it shares most.

    .venv\\Scripts\\python -m studio.checkpoints illustrious=<file> pony=<file> sdxl=<file>    makes checkpoints.npz anew
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import string
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

import homes
import net
import safe
import train_setup
from studio.words import t

SAMPLE = Path(__file__).resolve().parent / "checkpoints.npz"
KNOWN = train_setup.TRAINER / "checkpoints.json"  # what was found out about files, by address, size and time
CIVITAI = "https://civitai.com/api/v1/model-versions/by-hash/"
ORIGINALS = {about[1]: base for base, about in train_setup.CHECKPOINTS.items()}
FAMILIES = (("illustrious", "illustrious"), ("noob", "illustrious"), ("pony", "pony"), ("sdxl", "sdxl"))  # words in Civitai's "baseModel"
SURE = 0.25   # how much of a direction must be shared to belong to it; see README
CLEAR = 0.1   # by how much more than the next one
EACH = 4096   # numbers taken from each of these
UNET, CLIP = "model.diffusion_model.", "conditioner.embedders.1.model.transformer.resblocks."
SPOTS = [UNET + "input_blocks.4.1.transformer_blocks.0.attn2.to_k.weight", UNET + "input_blocks.8.1.transformer_blocks.4.attn2.to_v.weight",
         UNET + "middle_block.1.transformer_blocks.5.attn2.to_k.weight", UNET + "output_blocks.1.1.transformer_blocks.3.attn2.to_v.weight",
         UNET + "output_blocks.4.1.transformer_blocks.1.attn1.to_q.weight", UNET + "output_blocks.2.1.transformer_blocks.7.ff.net.2.weight",
         CLIP + "8.mlp.c_fc.weight", CLIP + "20.mlp.c_proj.weight"]
KINDS = {"F64": "<f8", "F32": "<f4", "F16": "<f2"}
VERSION = 1    # goes up when look() learns to see more, so that files are looked at anew
writing = threading.Lock()


# ---------------------------------------------------------------- where they are

def linked(file):
    """The checkpoint folders that an extra_model_paths.yaml names. Only the few forms ComfyUI knows are read."""
    try:
        lines = file.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, ValueError):
        return []
    found, base, names, block = [], "", [], None

    def close():
        found.extend(Path(os.path.expandvars(os.path.expanduser(base))) / name for name in names)
    for line in lines:
        text = re.sub(r"(^|\s)#.*", "", line).rstrip()
        if not text:
            continue
        indent = len(text) - len(text.lstrip())
        if not indent:
            close()
            base, names, block = "", [], None
        elif block is not None and indent > block:
            names.append(text.strip().removeprefix("- ").strip("\"'"))
        else:
            block = None
            key, _, value = text.strip().partition(":")
            value = value.strip().strip("\"'")
            if key == "base_path":
                base = value
            elif key == "checkpoints" and value in ("", "|", "|-", ">"):
                block = indent
            elif key == "checkpoints":
                names.append(value)
    close()
    return [path if path.is_absolute() else file.parent / path for path in found]


def comfy_folders():
    """Every ComfyUI: in the home folder, in Documents, and at the top of the other drives."""
    places = [folder.parent for folder in train_setup.comfy_folders()]
    if os.name == "nt":
        for letter in string.ascii_uppercase[2:]:
            for comfy in Path(f"{letter}:/").glob("ComfyUI*"):
                places += [comfy, comfy / "ComfyUI"]
    return places


def folders():
    """The folders with checkpoints, each once."""
    places = [homes.MODELS / base for base in train_setup.CHECKPOINTS]
    for comfy in comfy_folders():
        places += [comfy / "models" / "checkpoints", *linked(comfy / "extra_model_paths.yaml")]
    if os.environ.get("APPDATA"):
        places += linked(Path(os.environ["APPDATA"]) / "ComfyUI" / "extra_models_config.yaml")
    return list(dict.fromkeys(place.resolve() for place in places if place.is_dir()))


def find(more=()):
    """`more` are files to look at wherever they are. The SDXL checkpoints, those that cannot be used too, by name. A file that several ComfyUIs share counts once."""
    shown, seen = [], set()
    chosen = [Path(path) for base, path in train_setup.read_settings().get("models", {}).items() if base in train_setup.CHECKPOINTS] + [Path(path) for path in more]
    for files in (chosen, *(sorted(folder.rglob("*.safetensors")) for folder in folders())):
        for path in files:
            try:
                state = path.stat()
                same = (state.st_dev, state.st_ino) if state.st_ino else str(path).lower()
                if same in seen or state.st_size < 1 << 20:
                    continue
                seen.add(same)
                about = look(path)
            except OSError:
                continue
            if about["family"] == "sdxl":
                shown.append(about)
    copies, kept = set(), []
    for about in shown:  # real copies in two ComfyUIs
        mark = (about["name"].lower(), about["size"])
        if mark not in copies:
            copies.add(mark)
            kept.append(about)
    return sorted(kept, key=lambda about: about["name"].lower())


# ---------------------------------------------------------------- one file

def head(path):
    """(what the file says about its weights, where they begin), None when it is no .safetensors file."""
    with open(path, "rb") as file:
        length = int.from_bytes(file.read(8), "little")
        if not 2 <= length < 1 << 27:
            return None
        try:
            listed = json.loads(file.read(length))
        except ValueError:
            return None
    return (listed, 8 + length) if isinstance(listed, dict) else None


def family(listed):
    """What the names of the weights tell about a model: "sdxl" or what it is instead."""
    names = listed.keys()
    has = lambda *begins: any(name.startswith(begins) for name in names)
    if any("lora_" in name for name in names):
        return "lora"
    if any("llm_adapter" in name for name in names):
        return "anima"
    if has("cond_stage_model.transformer.", "cond_stage_model.model."):
        return "sd1"
    if not has("model.diffusion_model.input_blocks.") or not has("conditioner.embedders.1.model."):
        return "part" if has("model.diffusion_model.input_blocks.", "input_blocks.", "conditioner.") else "other"
    first = listed.get("model.diffusion_model.input_blocks.0.0.weight", {}).get("shape", [0, 4])
    return "sdxl" if first[1] == 4 else "inpaint"


def numbers(path, start, listed, name):
    """Numbers spread evenly over one of the weights, None if it is missing or stored in an uncommon way."""
    about = listed.get(name)
    if not about or about["dtype"] not in (*KINDS, "BF16"):
        return None
    begin, end = about["data_offsets"]
    width = 2 if about["dtype"] == "BF16" else int(KINDS[about["dtype"]][2])
    raw = np.memmap(path, "<u2" if about["dtype"] == "BF16" else KINDS[about["dtype"]], "r", start + begin, ((end - begin) // width,))
    if len(raw) < EACH:
        return None
    taken = np.array(raw[np.linspace(0, len(raw) - 1, EACH).astype(np.int64)])
    if about["dtype"] == "BF16":
        taken = (taken.astype(np.uint32) << 16).view(np.float32)
    return taken.astype(np.float32)


def shares(path, listed, start):
    """{base: how much of its direction away from SDXL 1.0 the file shares, 1 for all}, {} when it cannot be told."""
    if not SAMPLE.exists():
        return {}
    with np.load(SAMPLE) as kept:
        first = kept["sdxl"].astype(np.float32)
        ways = {base: kept[base].astype(np.float32) - first for base in ("illustrious", "pony")}
    found = {base: [] for base in ways}
    for at, name in enumerate(SPOTS):
        taken = numbers(path, start, listed, name)
        if taken is None:
            continue
        moved = taken - first[at]
        for base, way in ways.items():  # as parts of both directions, so that what those two have in common counts for neither
            found[base].append((moved, way[at]))
    if len(found["pony"]) < len(SPOTS) // 2:
        return {}
    told = {base: [] for base in ways}
    for (moved, one), (_, two) in zip(found["illustrious"], found["pony"]):
        parts = np.linalg.lstsq(np.stack([one, two], 1), moved, rcond=None)[0]
        for base, part in zip(("illustrious", "pony"), parts):
            told[base].append(float(part))
    return {base: round(float(np.median(values)), 3) for base, values in told.items()}


def guess(shared):
    """The original a file was made from, None when it is not clear."""
    if not shared:
        return None
    (most, first), (_, second) = sorted(((share, base) for base, share in shared.items()), reverse=True)
    if most < SURE:
        return "sdxl" if most < SURE / 2 else None
    return first if most - shared[second] >= CLEAR else None


def known():
    try:
        return json.loads(KNOWN.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def remember(path, about):
    with writing:
        KNOWN.parent.mkdir(exist_ok=True)
        kept = {place: before for place, before in known().items() if Path(place).exists()}
        safe.write(KNOWN, json.dumps({**kept, str(path): about}, ensure_ascii=False, indent=1))


def read(path):
    """What is known about a file; what its head says is read when the file is new or has changed."""
    path = Path(path).resolve()
    state, kept = path.stat(), known().get(str(path), {})
    stamp = [VERSION, state.st_size, state.st_mtime_ns]
    if kept.get("stamp") == stamp:
        return path, kept
    found, about = head(path), {"family": "broken", "whole": False, "vae": False, "vpred": False, "shares": {}}
    if found:
        listed, start = found
        says = listed.pop("__metadata__", None) or {}
        about = {"family": family(listed), "whole": state.st_size == start + max((weight["data_offsets"][1] for weight in listed.values()), default=0),
                 "vae": any(name.startswith("first_stage_model.decoder.") for name in listed),
                 "vpred": "v_pred" in listed or str(says.get("modelspec.prediction_type", "")).lower() in ("v", "v_prediction"), "shares": {}}
        if about["family"] == "sdxl" and about["whole"]:
            about["shares"] = shares(path, listed, start)
    about["stamp"] = stamp
    remember(path, about)
    return path, about


def look(path):
    """What the screen shows of a file.
    base      the original it comes from, None when that is not clear
    how       who says so: "you", "original" (it is one of the three itself), "civitai" or "weights"
    problem   why no LoRA can be baked on it
    doubt     what to look out for"""
    path, kept = read(path)
    civitai = kept.get("civitai") or {}
    if kept.get("hash"):
        original = ORIGINALS.get(kept["hash"])
    else:  # not read whole yet, so the name and size have to do
        original = next((base for base, about in train_setup.CHECKPOINTS.items() if path.name == train_setup.file_name(about[0]) and kept["stamp"][1] > 6.4e9), None)
    told = ((kept.get("base"), "you"), (original, "original"), (civitai.get("base"), "civitai"), (guess(kept["shares"]), "weights"))
    base, how = next((pair for pair in told if pair[0]), (None, None))
    vpred = re.search(r"v[-_ ]?pred", f"{path.stem} {civitai.get('name')} {civitai.get('version')}", re.I)
    return {"path": str(path), "name": path.stem, "folder": str(path.parent), "size": kept["stamp"][1], "base": base, "how": how, "original": bool(original),
            "checked": bool(kept.get("hash")), "civitai": f"{civitai['name']} {civitai['version']}" if civitai.get("name") else None,
            "offline": bool(kept.get("hash")) and kept.get("civitai") is None and not original, "family": kept["family"], "problem": problem(kept),
            "doubt": t("이름에 V-pred라고 적혀 있습니다. V-pred 모델이면 그림이 망가지니 첫 시험 그림의 색을 꼭 봐 주세요.") if vpred and not kept["vpred"] else ""}


def problem(kept):
    kind = kept["family"]
    if kind == "broken":
        return t("열리지 않는 파일입니다. 깨졌거나 .safetensors가 아닙니다.")
    if not kept["whole"]:
        return t("덜 받아졌거나 깨진 파일입니다. 다시 받아 주세요.")
    if kind != "sdxl":
        return {"anima": t("아니마 모델입니다. 아니마는 위에서 Anima를 고르면 됩니다."), "sd1": t("SD1.5나 SD2 모델입니다. SDXL 계열만 구울 수 있습니다."), "lora": t("체크포인트가 아니라 LoRA 파일입니다."),
                "inpaint": t("그림 고치기(인페인트) 전용 모델이라 구울 수 없습니다."), "part": t("SDXL의 일부만 든 파일입니다. 전부 든 체크포인트를 골라 주세요.")}.get(kind, t("SDXL 계열의 체크포인트가 아닙니다."))
    if kept["vpred"]:
        return t("V-pred 모델입니다. 지금 굽기 설정으로는 그림이 망가져서 쓸 수 없습니다.")
    return "" if kept["vae"] else t("VAE가 빠진 파일이라 구울 수 없습니다.")


def check(path):
    """look() after the whole file has been read and Civitai asked. Takes some seconds the first time."""
    path, kept = read(path)
    if not problem(kept):
        if not kept.get("hash"):
            with open(path, "rb") as file:
                kept["hash"] = hashlib.file_digest(file, "sha256").hexdigest()
        if kept.get("civitai") is None:
            kept["civitai"] = ask_civitai(kept["hash"])
        remember(path, kept)
    return look(path)


def ask_civitai(digest):
    """{"name", "version", "base"} of the model with this hash, {} if there is none, None if there was no answer."""
    try:
        with net.urlopen(urllib.request.Request(CIVITAI + digest, headers={"User-Agent": "Mozilla/5.0"}), timeout=10) as reply:
            about = json.load(reply)
        kind = str(about.get("baseModel") or "").lower()
        return {"name": str((about.get("model") or {}).get("name") or ""), "version": str(about.get("name") or ""),
                "base": next((base for word, base in FAMILIES if word in kind), None)}
    except urllib.error.HTTPError as problem:
        return {} if problem.code == 404 else None
    except (OSError, ValueError, AttributeError):
        return None


def special(plan):
    """The name of the checkpoint a LoRA was baked on when it is not one of the originals, else None."""
    name = re.split(r"[\\/]", plan.get("model") or "")[-1]
    return name.removesuffix(".safetensors") if name and name not in map(train_setup.file_name, (about[0] for about in train_setup.CHECKPOINTS.values())) else None


def use(path, base):
    """Bakes on this file from now on when `base` is chosen, which is also what the person says it comes from."""
    about = look(path)
    if about["problem"]:
        raise ValueError(about["problem"])
    if about["base"] != base:
        path, kept = read(path)
        remember(path, {**kept, "base": base})
    train_setup.choose(base, about["path"])


def main():
    """Makes checkpoints.npz from the three originals."""
    kept = {}
    for base, path in (given.split("=", 1) for given in sys.argv[1:]):
        listed, start = head(path)
        kept[base] = np.stack([numbers(path, start, listed, name) for name in SPOTS]).astype(np.float16)
    np.savez_compressed(SAMPLE, **{base: kept[base] for base in train_setup.CHECKPOINTS})


if __name__ == "__main__":
    main()
