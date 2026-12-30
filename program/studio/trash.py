"""Puts files into the recycle bin of Windows, from where they can be brought back."""
from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

from studio.words import t


def throw(paths):
    """Everything in `paths` goes to the recycle bin. What is too big for it is only deleted after Windows has asked."""
    paths = [Path(path).absolute() for path in paths if Path(path).exists()]
    if not paths:
        return
    if os.name == "nt":
        windows(paths)
    else:
        bin_ = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "Trash" / "files"
        bin_.mkdir(parents=True, exist_ok=True)
        for path in paths:
            shutil.move(path, bin_ / f"{path.stem}.{time.time_ns()}{path.suffix}")
    if any(path.exists() for path in paths):
        raise ValueError(t("버리지 못한 파일이 있습니다. 다른 프로그램이 쓰고 있으면 끄고 다시 눌러 주세요."))


def windows(paths):
    import ctypes
    from ctypes import wintypes

    class Operation(ctypes.Structure):
        _fields_ = [("window", wintypes.HWND), ("what", wintypes.UINT), ("source", ctypes.c_void_p), ("target", ctypes.c_void_p),
                    ("flags", wintypes.WORD), ("aborted", wintypes.BOOL), ("names", ctypes.c_void_p), ("title", wintypes.LPCWSTR)]
        if ctypes.sizeof(ctypes.c_void_p) == 4:
            _pack_ = 1
    listed = ctypes.create_unicode_buffer("\0".join(map(str, paths)) + "\0")   # one more null is added: the list ends with two
    # delete; to the bin, no "are you sure", no progress window, no error window, but a warning when something cannot go to the bin
    operation = Operation(None, 3, ctypes.addressof(listed), None, 0x40 | 0x10 | 0x4 | 0x400 | 0x4000, False, None, None)
    shell = ctypes.WinDLL("shell32").SHFileOperationW
    shell.argtypes, shell.restype = [ctypes.POINTER(Operation)], ctypes.c_int
    code = shell(ctypes.byref(operation))
    if code and not operation.aborted:
        raise ValueError(t("휴지통으로 보내지 못했습니다. (윈도우 오류 {0})", code))
