"""The table for choosing a saved LoRA: for every test picture first an original by the artist, then each LoRA from left to right."""
from __future__ import annotations

import filecmp
import os
import re
import shutil
from pathlib import Path

import exams
import homes
import train
from studio import trash
from studio.words import t

LISTED = homes.DATA / "loras_approved"     # ComfyUI lists this folder
# A fresh installation keeps them one folder deeper (installer/setup.py makes it), so that ComfyUI shows them as FrameForge\name.
APPROVED = LISTED / "FrameForge" if (LISTED / "FrameForge").is_dir() else LISTED
CHOICES = 12       # originals to change through
checked = {}       # (both files as they were) -> whether they hold the same


def same(one, other):
    """Whether two files hold the same. A name alone does not say so: a LoRA baked again under an old name has files of the same names and sizes."""
    try:
        a, b = one.stat(), other.stat()
    except OSError:
        return False
    if a.st_size != b.st_size:
        return False
    key = str(one), a.st_size, a.st_mtime_ns, str(other), b.st_size, b.st_mtime_ns
    if key not in checked:
        try:
            checked[key] = filecmp.cmp(one, other, shallow=False)
        except OSError:
            return False
    return checked[key]


def saved_files(folder, plan, step):
    """The files in the folder of the LoRA that hold this step, the one asked for first.
    The finished LoRA and the one saved at the last step are the same LoRA and share one approved name."""
    file = {"final": f"{plan['name']}.safetensors", "average": f"{plan['name']}-average.safetensors"}.get(step)
    found = [folder / (file or f"{plan['name']}-step{int(step):08d}.safetensors")]
    if step == "final" or step == plan.get("steps"):
        found += [f for f in (folder / f"{plan['name']}.safetensors", folder / f"{plan['name']}-step{int(plan['steps']):08d}.safetensors") if f not in found]
    return found


def of_artist(dataset):
    """The LoRAs made from this folder of pictures, the newest first."""
    return [lora for lora in train.finished_loras() if re.split(r"[\\/]", lora["plan"]["source"])[-1] == dataset.name]


def originals(folder, prompts, dataset):
    """For every test prompt the pictures of the training that show the same character, then the same things."""
    listed = {}
    for path, about in (train.read_json(folder / "images.json") or {}).items():
        path = Path(path) if Path(path).exists() else dataset / re.split(r"[\\/]", path)[-1]
        listed[path] = exams.split(about["caption"])
    often, found = exams.counted(listed), []
    for prompt in prompts:
        ranked = exams.closest(re.sub(r"\\([()])", r"\1", prompt["prompt"]), listed, often)
        found.append([str(path) for path in ranked[:CHOICES * 3] if path.exists()][:CHOICES])
    return found


def title(plan, step):
    return t("평균") if step == "average" else t("완성본") if step == "final" else t("굽기 전") if step == 0 else t("{0}번", f"{step:,}")


def approved_name(plan, step):
    return f"{plan['name']}_{plan['steps'] if step == 'final' else step}.safetensors"


def table(name, dataset, chosen):
    folder = train.LORAS / Path(name).name
    plan = train.read_json(folder / "plan.json")
    if not plan:
        raise ValueError(t("그런 LoRA가 없습니다."))
    prompts, results = train.read_json(folder / "prompts.json") or [], train.results(folder)
    columns = {}
    for f in results["files"]:
        step = f["step"] if f["step"] is not None else "final" if f["file"] == plan["name"] + ".safetensors" else "average"
        columns[step] = {"step": step, "file": f["file"], "size": f["size"], "pictures": []}
    for s in results["samples"]:
        step = "average" if s["step"] is None else s["step"]
        columns.setdefault(step, {"step": step, "file": None, "pictures": []})["pictures"] = s["pictures"]
    if "final" in columns and not columns["final"]["pictures"]:
        if columns.get(plan["steps"], {}).get("file"):
            del columns["final"]  # the same LoRA as the last one saved on the way
        elif plan["steps"] in columns:
            columns["final"]["pictures"] = columns.pop(plan["steps"])["pictures"]
    place = {"final": float("inf"), "average": float("inf")}
    shown = sorted(columns.values(), key=lambda c: (place.get(c["step"], c["step"]), c["step"] == "average"))
    for column in shown:
        step = column["step"]
        column["title"] = title(plan, step)
        column["passes"] = round(step / plan["pictures"], 1) if isinstance(step, int) and step else None
        column["approved"] = bool(column["file"]) and any(same(f, APPROVED / approved_name(plan, step)) for f in saved_files(folder, plan, step))
    found = originals(folder, prompts, dataset)
    return {"plan": plan, "columns": shown, "rows": [
        {"prompt": prompt["prompt"], "originals": len(paths), "at": min(chosen.get(str(at), 0), max(0, len(paths) - 1))}
        for at, (prompt, paths) in enumerate(zip(prompts, found))]}


def discard(name, keep, waiting=()):
    """Of a LoRA only the saved ones in `keep` stay, with their test pictures; everything else goes to the recycle bin.
    With nothing to keep the whole folder goes. The copies that ComfyUI reads (approve) are never touched."""
    folder = train.LORAS / Path(name).name
    plan, job = train.read_json(folder / "plan.json"), train.read_json(train.JOB) or {}
    if not plan or Path(name).name != name:
        raise ValueError(t("그런 LoRA가 없습니다."))
    if name in waiting or job.get("name") == name and train.alive(job["pid"]):
        raise ValueError(t("이 LoRA는 아직 굽는 중입니다. 다 구운 뒤에 버려 주세요."))
    if not keep:
        trash.throw([folder])
        return {"left": 0}
    columns = table(name, folder, {})["columns"]
    kept = [c for c in columns if c["step"] in keep and c["file"]]
    if len(kept) != len(set(map(str, keep))):
        raise ValueError(t("저장된 LoRA 파일이 없습니다."))
    files = {c["file"] for c in kept}
    pictures = {p for c in columns if c in kept or c["step"] == 0 for p in c["pictures"]}
    train.write_json(folder / "plan.json", {**plan, "closed": True})   # first, so that a broken-off one never goes on without its files
    made = lambda ending, p: re.fullmatch(re.escape(plan["name"]) + ending, p.name)   # only what the training itself writes
    trash.throw([p for p in folder.glob("*.safetensors") if p.name not in files and made(r"(-step\d{8}|-average)?\.safetensors", p)]
                + [p for p in (folder / "sample").glob("*") if p.name not in pictures and made(r"_(e?\d{6}_\d\d(_\d+){1,2}|average_\d\d)\.png", p)]
                + [p for p in folder.glob("*-state") if p.is_dir() and made(r"(-step\d{8}|-\d{6})?-state", p)])
    return {"left": len(kept)}


def original(name, dataset, row, at):
    folder = train.LORAS / Path(name).name
    return Path(originals(folder, train.read_json(folder / "prompts.json") or [], dataset)[row][at])


def approve(name, step, on):
    """Copies the LoRA to where ComfyUI looks, or takes that copy away. The one in loras/ always stays. Returns its name in ComfyUI's list."""
    folder = train.LORAS / Path(name).name
    plan = train.read_json(folder / "plan.json")
    if not plan:
        raise ValueError(t("그런 LoRA가 없습니다."))
    source, *twins = saved_files(folder, plan, step)
    target = APPROVED / approved_name(plan, step)
    if not source.exists():
        raise ValueError(t("저장된 LoRA 파일이 없습니다."))
    if on:
        if target.exists() and not any(same(f, target) for f in (source, *twins)):  # the approved copy of another LoRA that had this name
            raise ValueError(t("승인본 폴더에 이름이 같은 다른 LoRA 파일이 있어 덮어쓰지 않았습니다. 그 파일의 이름을 바꾸거나 다른 곳으로 옮긴 뒤 다시 승인해 주세요."))
        APPROVED.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(".part")
        shutil.copyfile(source, temporary)
        os.replace(temporary, target)
    elif target.exists():
        if not any(same(f, target) for f in (source, *twins)):
            raise ValueError(t("승인본 폴더에 있는 파일이 이 LoRA와 달라 지우지 않았습니다."))
        target.unlink()
    return str(target.relative_to(LISTED))   # as ComfyUI lists it
