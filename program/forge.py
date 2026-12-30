"""FrameForge: one window from collecting pictures to an approved LoRA.

    pythonw forge.py             the window (FrameForge.bat starts it)
    python forge.py --browser    the same in the browser
    python forge.py --server     only the server, for tests

Closing the window ends collecting and tagging, which go on from there the next time. Baking goes on without the window.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import platform
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
import webbrowser
from pathlib import Path

import homes
from studio.words import t

HERE = Path(__file__).resolve().parent
ICON = str(HERE / "studio" / "icon.ico")


def already_open(address):
    try:
        with urllib.request.urlopen(address + "/api/state", timeout=5) as reply:
            if json.load(reply).get("app") != "frameforge":
                return False
        urllib.request.urlopen(urllib.request.Request(address + "/api/show", b"{}", {"Content-Type": "application/json"}), timeout=5).close()
        return True
    except (OSError, ValueError, AttributeError):  # AttributeError: another program answered with a list or null
        return False


def dressed(shown):
    """The title bar in the colour of the program (Windows 11; elsewhere it stays as it is)."""
    if sys.platform != "win32":
        return
    import ctypes
    try:
        for what, value in ((20, 1), (35, 0x212017), (36, 0xecefe8)):  # dark, background and text as 0xBBGGRR
            ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(shown.native.Handle.ToInt64()), what, ctypes.byref(ctypes.c_int(value)), 4)
    except (AttributeError, OSError):
        pass


def room(shown, width, height):
    """(screen, x, y, width, height) for the window when it is not full size: the asked size at the screen's
    scaling, at most nine tenths of the free area, in its middle. In real pixels."""
    import ctypes
    from ctypes import wintypes

    class Screen(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("whole", wintypes.RECT), ("free", wintypes.RECT), ("flags", wintypes.DWORD)]
    user = ctypes.WinDLL("user32")  # our own, so that the types set here touch nobody else
    user.MonitorFromWindow.restype = wintypes.HMONITOR
    user.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    user.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(Screen)]
    user.GetDpiForWindow.argtypes = [wintypes.HWND]
    handle = wintypes.HWND(shown.native.Handle.ToInt64())
    screen = Screen(size=ctypes.sizeof(Screen))
    user.GetMonitorInfoW(user.MonitorFromWindow(handle, 2), ctypes.byref(screen))  # 2: the nearest screen
    scale = (user.GetDpiForWindow(handle) or 96) / 96
    free = screen.free
    wide, high = free.right - free.left, free.bottom - free.top
    w, h = min(round(width * scale), wide * 9 // 10), min(round(height * scale), high * 9 // 10)
    # Windows counts this place from the screen's corner, not from the free area's
    return handle, screen.whole.left + (wide - w) // 2, screen.whole.top + (high - h) // 2, w, h


def fit(shown, width, height):
    """Before the window shows: its smallest size must not be more than the screen holds."""
    if sys.platform != "win32":
        return
    from System.Drawing import Size
    _, _, _, w, h = room(shown, width, height)
    least = shown.native.MinimumSize
    shown.native.MinimumSize = Size(min(least.Width, w), min(least.Height, h))


def centred(shown, width, height):
    """The window opens full size. This sets where it goes when the person takes it out of that."""
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    class Place(ctypes.Structure):
        _fields_ = [("length", wintypes.UINT), ("flags", wintypes.UINT), ("show", wintypes.UINT), ("low", wintypes.POINT), ("high", wintypes.POINT), ("normal", wintypes.RECT)]
    user = ctypes.WinDLL("user32")
    user.GetWindowPlacement.argtypes = user.SetWindowPlacement.argtypes = [wintypes.HWND, ctypes.POINTER(Place)]
    handle, x, y, w, h = room(shown, width, height)
    place = Place(length=ctypes.sizeof(Place))
    if user.GetWindowPlacement(handle, ctypes.byref(place)):
        place.normal = wintypes.RECT(x, y, x + w, y + h)
        user.SetWindowPlacement(handle, ctypes.byref(place))


def window(server, address):
    import webview
    from studio import taskbar
    shown = webview.create_window("FrameForge", address, width=1600, height=960, min_size=(1000, 640), background_color="#1a2425", text_select=True, maximized=True)

    answer = {"asked": False, "yes": False}

    def closing():
        """With jobs under way the page asks in its own window. A second click closes in any case, should the page hang."""
        busy = bool(server.studio.state()["jobs"])
        if answer["yes"] or answer["asked"] or not busy and not server.studio.saving:
            return True
        answer["asked"] = True

        def ask_page():
            try:
                there = shown.evaluate_js("window.leaving ? (window.leaving(), true) : false")
            except Exception:
                there = False
            if not there and not busy:  # no page to finish the saving
                leave(True)
        threading.Thread(target=ask_page, daemon=True).start()
        return False

    def leave(yes):
        answer.update(asked=False, yes=yes)
        if yes:
            threading.Thread(target=shown.destroy, daemon=True).start()

    def front():
        if sys.platform == "win32":  # Windows calls only: asking .NET from this thread can leave the window hung
            import ctypes
            user = ctypes.windll.user32
            handle = ctypes.c_void_p(shown.native.Handle.ToInt64())
            if user.IsIconic(handle):   # out of the taskbar only if it is there, so that a maximised window stays so
                user.ShowWindow(handle, 9)
            for above in (-1, -2):      # on top of the others, then an ordinary window again
                user.SetWindowPos(handle, ctypes.c_void_p(above), 0, 0, 0, 0, 3)
            user.SetForegroundWindow(handle)
            return
        shown.restore()
        shown.on_top = True
        shown.on_top = False

    def alerts():
        shown.events.shown.wait()
        taskbar.watch(server.studio, lambda: shown.native.Handle.ToInt64())

    shown.events.closing += closing
    shown.events.before_show += lambda: dressed(shown)
    shown.events.before_show += lambda: fit(shown, 1600, 960)
    shown.events.shown += lambda: centred(shown, 1600, 960)
    server.studio.show, server.studio.leave = front, leave
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
    threading.Thread(target=alerts, daemon=True).start()
    webview.start(icon=ICON, private_mode=False, storage_path=str(homes.TRAINER / "window") if homes.TRAINER.exists() else None)


PAGE = """<!doctype html><meta charset="utf-8"><title>FrameForge</title><style>{look}
body{{margin:0;height:100vh;display:grid;place-items:center;background:var(--bg);color:var(--ink);font:var(--t)/1.55 "Pretendard","Malgun Gothic","Segoe UI",sans-serif}}
main{{width:min(560px,86vw);background:var(--pan);border:1px solid var(--line);border-radius:12px;padding:var(--s4) 26px}}
h1{{font-size:var(--t-h1);margin:0 0 var(--s2)}}p{{margin:0 0 var(--s3)}}summary{{color:var(--sub);cursor:pointer}}
pre{{background:var(--dk);border-radius:7px;padding:10px;max-height:260px;overflow:auto;white-space:pre-wrap;word-break:break-word;font-size:var(--t-xs)}}
button{{background:var(--go);color:var(--on-go);border:0;border-radius:8px;padding:9px 15px;font:inherit;font-weight:700;margin-top:var(--s3);cursor:pointer}}</style>
<main><h1>{what}</h1><p>{todo}</p><details><summary>{more}</summary><pre id="text">{text}</pre></details>
<button onclick="const a=document.createElement('textarea');a.value=document.getElementById('text').textContent;document.body.append(a);a.select();document.execCommand('copy');a.remove();this.textContent='{copied}'">{copy}</button></main>"""


def explain(problem):
    """The program could not even start: a window of its own says so, since there is no console."""
    text = "".join(traceback.format_exception(problem))
    try:
        from studio import VERSION, report
        text = report.masked(f"FrameForge {VERSION}\nSystem: {platform.platform()}, Python {platform.python_version()}\n\n{text}")
    except Exception:  # what is broken may be exactly this
        text = text.replace(str(Path.home()), "~").replace(Path.home().name, "<user>")
    print(text, file=sys.stderr)
    try:
        look = (Path(__file__).parent / "studio" / "screens" / "tokens.css").read_text(encoding="utf-8")
    except OSError:  # the message must show even when the files are broken
        look = ":root{color-scheme:dark;--bg:#1a2425;--pan:#253435;--line:#466365;--ink:#e8efec;--sub:#b3c5c1;--dk:#131c1d;--go:#eeb98b;--on-go:#301d0d}"
    page = PAGE.format(look=look, text=html.escape(text), what=t("프로그램을 켜지 못했습니다"), more=t("기술적인 내용"), copy=t("오류 정보 복사"), copied=t("복사했습니다"),
                       todo=t("그림과 LoRA는 그대로 있습니다. PC를 다시 켜고 한 번 더 열어 보세요. 그래도 안 되면 오류 정보를 복사해 문의해 주세요."))
    try:
        import webview
        webview.create_window("FrameForge", html=page, width=760, height=560)
        webview.start(icon=ICON)
    except Exception:
        file = Path(tempfile.gettempdir()) / "frameforge_error.html"
        file.write_text(page, encoding="utf-8")
        webbrowser.open(file.as_uri())
    return 1


def main():
    from studio import server as studio
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=studio.PORT)
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--server", action="store_true")
    args = parser.parse_args()
    for port in range(args.port, args.port + (1 if args.server else 5)):  # another program may have taken the first
        address = f"http://127.0.0.1:{port}"
        if already_open(address):
            return 0
        server = studio.serve(port)
        if server:
            break
    else:
        raise OSError(t("{0} 를 다른 프로그램이 쓰고 있습니다.", address))
    try:
        if not args.browser and not args.server:
            try:
                return window(server, address)
            except ImportError:  # without pywebview the browser does as well
                pass
        print(f"FrameForge: {address}", flush=True)
        if not args.server:
            webbrowser.open(address)
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return 0
    finally:
        server.studio.close()


if __name__ == "__main__":
    if sys.platform == "win32":  # an own place and icon in the taskbar, not those of Python
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("FrameForge")
    if sys.stdout is None:  # pythonw has no console
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
    try:
        code = main()
    except Exception as problem:
        code = explain(problem)
    sys.exit(code)
