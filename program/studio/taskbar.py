"""The taskbar button of the window says when the program is waiting for the person, without a sound or a box.

red flashing    the bake stands until the first test picture is answered, or a bake or another job ended with an error
flashing        a bake has finished
The mark goes when the window comes to the front, and none is set while it is there.
"""
from __future__ import annotations

import sys
import time
import traceback

from studio import report

RED, DONE = "red", "done"


class News:
    """What has happened since the last look that the person should know."""
    def __init__(self, studio):
        self.studio = studio
        self.bake, self.failed = self._bake(), self._failed()

    def _bake(self):
        job = self.studio.trainer.state()
        return job and (job["plan"]["name"], job["plan"]["started"], job["state"])

    def _failed(self):
        return ({("job", job.number) for job in list(self.studio.jobs.past) if job.state == "failed"}
                | {("pixiv", a["id"], a.get("time")) for a in list(self.studio.fetcher.artists) if a.get("state") == "failed"})

    def look(self):
        """RED, DONE or None."""
        bake, failed = self._bake(), self._failed()
        new, changed = failed - self.failed, bake != self.bake
        self.failed |= failed
        self.bake = bake
        state = bake[2] if bake and changed else None
        if new or state in ("asking", "failed"):
            return RED
        return DONE if state == "finished" else None


class Taskbar:
    """One window's button on the Windows taskbar. Only for the thread that made it."""
    def __init__(self, window):
        import ctypes
        from ctypes import wintypes

        class Flash(ctypes.Structure):
            _fields_ = [("size", wintypes.UINT), ("window", wintypes.HWND), ("flags", wintypes.DWORD), ("count", wintypes.UINT), ("timeout", wintypes.DWORD)]

        class Guid(ctypes.Structure):
            _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

        def guid(text):
            import uuid
            return Guid.from_buffer_copy(uuid.UUID(text).bytes_le)

        self.ctypes, self.Flash, self.window = ctypes, Flash, window
        self.user, ole = ctypes.WinDLL("user32"), ctypes.WinDLL("ole32")
        self.user.GetForegroundWindow.restype = wintypes.HWND
        self.user.FlashWindowEx.argtypes = [ctypes.POINTER(Flash)]
        ole.CoInitializeEx(None, 2)
        self.list = ctypes.c_void_p()  # ITaskbarList3, which paints the button red
        clsid, iid = guid("56fdf344-fd6d-11d0-958a-006097c9a090"), guid("ea1afb91-9e28-4b86-90e9-9e9f8a5eefaf")
        if ole.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(self.list)):
            self.list = None
        else:
            self._call(3)

    def _call(self, at, *kinds_and_values):
        """Method number `at` of the taskbar list."""
        c = self.ctypes
        table = c.cast(c.cast(self.list, c.POINTER(c.c_void_p))[0], c.POINTER(c.c_void_p))
        method = c.WINFUNCTYPE(c.c_long, c.c_void_p, *[kind for kind, _ in kinds_and_values])(table[at])
        return method(self.list, *[value for _, value in kinds_and_values])

    def front(self):
        return self.user.GetForegroundWindow() == self.window

    def _flash(self, flags):
        self.user.FlashWindowEx(self.ctypes.byref(self.Flash(self.ctypes.sizeof(self.Flash), self.window, flags, 0, 0)))

    def _colour(self, red):
        from ctypes import wintypes
        if self.list:
            window = (wintypes.HWND, self.window)
            if red:
                self._call(9, window, (self.ctypes.c_ulonglong, 1), (self.ctypes.c_ulonglong, 1))  # a full bar
            self._call(10, window, (self.ctypes.c_int, 4 if red else 0))  # error or none

    def mark(self, kind):
        self._colour(kind == RED)
        self._flash(2 | 12)  # the taskbar button, until the window is in front

    def clear(self):
        self._colour(False)
        self._flash(0)


def follow(news, taskbar, marked):
    """One look: what to do with the button. Returns what it shows now."""
    kind = news.look()
    if taskbar.front():
        if marked:
            taskbar.clear()
        return None
    if kind and not (marked == RED and kind == DONE):
        taskbar.mark(kind)
        return kind
    return marked


def watch(studio, window):
    """Runs beside the window until the program ends. `window` gives its handle."""
    if sys.platform != "win32":
        return
    news = taskbar = marked = None
    while True:
        time.sleep(1.5)
        try:
            if not taskbar:
                news, taskbar = News(studio), Taskbar(window())
            marked = follow(news, taskbar, marked)
        except Exception:  # an alert must never get in the program's way
            report.keep(traceback.format_exc())
            return
