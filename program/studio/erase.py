"""Clearing away for good what the person has taken off the list: the records of an artist, the copies made for training and,
for pictures that the program itself downloaded, the pictures. Everything goes to the recycle bin.

A folder that the person has chosen is never touched. LoRAs stay unless they are ticked.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import artists
import homes
import train
from studio import compare, trash
from studio.works import SETS, DATASETS, read
from studio.words import t


def loras_of(name):
    """[folder] of every LoRA baked from the pictures of this artist, finished or not."""
    return sorted(f.parent for f in train.LORAS.glob("*/plan.json") if re.split(r"[\\/]", read(f, {}).get("source", ""))[-1] == name)


def size(paths):
    return sum(f.stat().st_size for path in paths for f in ([path] if path.is_file() else path.rglob("*")) if f.is_file())


def approved(folder):
    """The copies in the folder ComfyUI reads that were made from this LoRA: the same name and the same content."""
    saved = list(folder.glob("*.safetensors"))
    pattern = re.compile(re.escape(folder.name) + r"_(\d+|average)\.safetensors")
    return [f for f in sorted(compare.APPROVED.glob("*.safetensors")) if pattern.fullmatch(f.name) and any(compare.same(s, f) for s in saved)]


def downloaded(name, fetcher):
    """The folder with the pictures of this artist if the program filled it and nobody else uses it, else None."""
    about, own = read(SETS / name / "artist.json", {}), read(SETS / name / "set.json", {})
    if not own.get("source") or "only" in own:
        return None
    source = Path(own["source"])
    ours = (about.get("booru") and source.parent.name == "danbooru"
            or about.get("pixiv") and any(a["id"] == about["pixiv"] and Path(a["folder"]) == source for a in fetcher.artists))
    if not ours or not source.is_dir():
        return None
    other = [Path(read(f, {}).get("source") or os.devnull) for f in SETS.glob("*/set.json") if f.parent.name != name]
    shared = any(path == source or source in path.parents or path in source.parents for path in other)
    home = homes.ROOT.resolve()
    return None if shared or source.resolve() == home or source.resolve() in home.parents else source


def busy(studio, name):
    """Why this artist cannot go now, or None."""
    about = read(SETS / name / "artist.json", {})
    fetcher = studio.fetcher
    fetching = {user for user, _ in fetcher.waiting} | ({fetcher.job["id"]} if fetcher.job else set())
    broken = studio.broken() or {}
    if (studio.jobs.busy(name) or (studio.baked() or {}).get("artist") == name or about.get("pixiv") in fetching
            or any(task["artist"] == name for task in studio.left)):
        return t("하는 일이나 기다리는 일이 있습니다.")
    if about.get("kind") != "folder" or not about.get("hidden"):
        return t("목록에서 뺀 작가만 지울 수 있습니다.")
    return None


def pictures(folder):
    return len(artists.pictures_in(folder)[0]) if folder and folder.is_dir() else 0


def parts(studio, name):
    """Everything that goes with the artist, LoRAs aside."""
    own = downloaded(name, studio.fetcher)
    return own, [p for p in (SETS / name, DATASETS / name, own) if p and p.exists()]


def look(studio, names):
    """What the dialog shows before anything goes."""
    found = []
    for name in names:
        if name != train.clean_name(name) or not (SETS / name / "artist.json").exists():
            raise ValueError(t("그런 작가가 없습니다."))
        own, gone = parts(studio, name)
        source = read(SETS / name / "set.json", {}).get("source")
        found.append({"name": name, "busy": busy(studio, name), "bytes": size(gone), "pictures": pictures(own or DATASETS / name),
                      "source": None if own or not source else source,
                      "loras": [{"name": f.name, "bytes": size([f, *approved(f)]), "approved": bool(approved(f))} for f in loras_of(name)]})
    return {"artists": found}


def erase(studio, names, loras, agreed):
    """`loras`: the ticked ones. `agreed`: the person was asked once more about approved ones among them."""
    listed = look(studio, names)["artists"]
    for artist in listed:
        if artist["busy"]:
            raise ValueError(f"{artist['name']}: {artist['busy']}")
    theirs = {f.name: f for name in names for f in loras_of(name)}
    if set(loras) - theirs.keys():
        raise ValueError(t("그런 LoRA가 없습니다."))
    if not agreed and any(approved(theirs[lora]) for lora in loras):
        raise ValueError(t("승인본이 있는 LoRA는 한 번 더 확인해야 합니다."))
    planned = {name: parts(studio, name) for name in names}   # as previewed: removing one card must not widen what goes with another
    fetched = {name: (read(SETS / name / "artist.json", {}).get("pixiv"), read(SETS / name / "set.json", {}).get("source")) for name in names}
    for lora in loras:
        trash.throw([*approved(theirs[lora]), theirs[lora]])
    for name in names:
        own, gone = planned[name]
        gone = [p for p in gone if p.exists()]
        trash.throw(sorted(gone, key=lambda p: p == SETS / name))  # the record last, so that a broken-off removal can be asked for again
        with studio.works.lock:
            studio.works.open.pop(name, None)
    # The fetcher forgets an artist whose folder no card uses any more, also when the pictures stay: or the next start would bring the card back.
    left = {str((train.read_json(file) or {}).get("source")) for file in SETS.glob("*/set.json")}
    for name in names:
        user, source = fetched[name]
        with studio.fetcher.lock:
            if user and source and source not in left and any(a["id"] == user and Path(a["folder"]) == Path(source) for a in studio.fetcher.artists):
                studio.fetcher.forget(user)
    return {"erased": len(names), "loras": len(loras)}
