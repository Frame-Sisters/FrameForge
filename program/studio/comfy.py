"""Opens ComfyUI: the page if it already runs, else the program."""
from __future__ import annotations

import os
import urllib.request
import webbrowser
from pathlib import Path

import homes
import train
from studio.words import t

SETTINGS = homes.DATA / "settings.json"   # {"comfy": path of the program or its .bat}, if it is not found by itself
PORTS = (8188, 8000, 8001)


def running():
    for port in PORTS:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/system_stats", timeout=1) as reply:
                if b"comfyui_version" in reply.read(4000):
                    return f"http://127.0.0.1:{port}"
        except (OSError, ValueError):
            continue
    return None


def program():
    chosen = (train.read_json(SETTINGS) or {}).get("comfy")
    if chosen and Path(chosen).exists():
        return Path(chosen)
    for place in ("APPDATA", "ProgramData"):
        menu = Path(os.environ.get(place, "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
        found = sorted(p for p in menu.rglob("*.lnk") if "comfy" in p.name.lower() and "uninstall" not in p.name.lower()) if menu.is_dir() else []
        if found:
            return found[0]
    return None


def open_it():
    """Returns what to tell the person."""
    address = running()
    if address:
        webbrowser.open(address)
        return t("컴피가 이미 켜져 있어 화면을 열었습니다.")
    found = program()
    if not found or os.name != "nt":
        raise ValueError(t("컴피를 찾지 못했습니다. 직접 켜신 뒤 다시 눌러 주세요."))
    os.startfile(found)
    return t("컴피를 켜고 있습니다. 창이 뜰 때까지 잠시 걸립니다.")
