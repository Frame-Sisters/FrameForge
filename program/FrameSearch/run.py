"""Frame Search: which characters are being drawn.

    pythonw run.py             the window (FrameSearch.bat starts it)
    python run.py --browser    the same in the browser
    python run.py --server     only the server, for tests
"""
from __future__ import annotations

import argparse
import html
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import collect
import net
import words
from words import t

HERE = Path(__file__).resolve().parent
ICON = str(HERE / "icon.ico")
PORT = 8780
VERSION = "0.2"
TYPES = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png"}


def masked(text):
    home = Path.home()
    for secret, shown in ((str(HERE), "<FrameSearch>"), (str(home), "~")):
        if len(secret) > 2:
            text = text.replace(secret, shown).replace(secret.replace("\\", "/"), shown).replace(secret.replace("\\", "\\\\"), shown)
    # any other folder, as FrameForge masks it: only the drive and the kind of file
    inside = r"[^\"'\n:*?<>|]*?(\.\w{2,5})?(?=[\"'\n:*?<>|]|$)"
    text = re.sub(r"(?<![\w<])~[\\/]+" + inside, r"~\\...\1", text, flags=re.M)
    text = re.sub(r"(?i)(?<![\w<])([a-z]:)[\\/]++" + inside, r"\1\\...\2", text, flags=re.M)
    text = re.sub(r"(?<![\w\\/:.~>])\\{2,}[\w.$-]+[\\/]+" + inside, r"\\\\...\1", text, flags=re.M)   # a folder on another computer
    return text.replace(home.name, "<user>") if len(home.name) > 2 else text


def report(seen=""):
    return masked(f"Frame Search {VERSION}\nSystem: {platform.platform()}, Python {platform.python_version()}\n\n{seen}\n\n{work.problem}".strip())


class Work:
    """At most one reading at a time, in the background."""
    def __init__(self):
        self.lock = threading.Lock()
        self.busy, self.said, self.failed, self.problem, self.done = False, "", "", "", 0
        self.values = ()   # what goes into {0}, {1} of `failed`
        self.period, self.rating = "w1", "all"

    def start(self, period, rating):
        with self.lock:
            if self.busy:
                return
            self.busy, self.failed, self.values, self.problem, self.said = True, "", (), "", t("시작하는 중입니다")
            self.period, self.rating = period, rating
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        try:
            collect.collect(self.period, self.rating, lambda text: setattr(self, "said", text))
        except net.Untrusted as problem:   # the certificate check: trying again later does not help
            self.failed, self.values = net.MESSAGE, (problem.host, problem.reason)
            self.problem = "".join(traceback.format_exception(problem))
        except Exception as problem:
            self.failed = "인터넷에서 읽지 못했습니다. 잠시 뒤에 다시 눌러 주세요. 전에 읽은 기록은 그대로 있습니다." if isinstance(problem, OSError) else "읽다가 문제가 생겼습니다. 전에 읽은 기록은 그대로 있습니다."
            self.problem = "".join(traceback.format_exception(problem))
        finally:
            self.done += 1
            self.busy = False

    def state(self):
        return {"app": "framesearch", "busy": self.busy, "said": self.said, "period": self.period, "rating": self.rating, "failed": t(self.failed, *self.values) if self.failed else "", "problem": masked(self.problem), "done": self.done}


work = Work()
window_front = [None]

FF_PORTS = range(int(os.environ.get("FRAMESEARCH_FF_PORT") or 8770), int(os.environ.get("FRAMESEARCH_FF_PORT") or 8770) + 5)   # as forge.py looks for one
FF_EXE = (HERE.parent.parent if HERE.parent.name == "app" else HERE.parent) / "FrameForge.exe"
handing = threading.Lock()     # two presses must not start FrameForge twice


def find_ff():
    for port in FF_PORTS:
        address = f"http://127.0.0.1:{port}"
        try:
            with urllib.request.urlopen(address + "/api/state", timeout=1.5 if port == FF_PORTS[0] else 0.5) as reply:
                found = json.load(reply)  # any program may hold the port and answer with anything
                if isinstance(found, dict) and found.get("app") == "frameforge":
                    return address
        except (OSError, ValueError):
            pass
    return None


def start_ff():
    """Starts FrameForge the way a double click would, and waits until it answers."""
    if sys.platform != "win32" or not FF_EXE.is_file():
        return None
    subprocess.Popen([str(FF_EXE)], cwd=str(FF_EXE.parent))
    until = time.monotonic() + 40
    while time.monotonic() < until:
        time.sleep(1)
        if address := find_ff():
            return address
    return None


def hand_over(tag):
    """Puts the tag into FrameForge's keyword box. Answers {"sent"} or why not: "off", "old" or FrameForge's own words."""
    if not handing.acquire(blocking=False):
        return {"sent": False, "why": "busy"}
    try:
        address, started = find_ff(), False
        if not address:
            address, started = start_ff(), True
        if not address:
            return {"sent": False, "why": "off"}
        if sys.platform == "win32":   # this program has the front; let FrameForge take it
            import ctypes
            ctypes.windll.user32.AllowSetForegroundWindow(-1)
        request = urllib.request.Request(address + "/api/wanted", json.dumps({"tag": tag}).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=40) as reply:
                took = json.load(reply).get("took")
        except urllib.error.HTTPError as problem:
            said = json.load(problem).get("error", "")
            return {"sent": False, "why": "refused", "said": said}
        # a FrameForge from before this was added answers to anything
        return {"sent": True, "started": started} if took else {"sent": False, "why": "old"}
    except (OSError, ValueError):
        return {"sent": False, "why": "off"}
    finally:
        handing.release()


def period_of(asked):
    period = str(asked.get("period") or "w1")
    return period if period in collect.PERIODS else "w1"


def rating_of(asked):
    rating = str(asked.get("rating") or "all")
    return rating if rating in collect.RATINGS else "all"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, what, status=200, kind="application/json"):
        body = what if isinstance(what, bytes) else json.dumps(what, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind if kind.startswith("image/") and "svg" not in kind else kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        """Only the program's own page may talk to it, not some web site open in a browser."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        return host in ("127.0.0.1", "localhost")

    def answer(self, work_):
        try:
            if not self.local():
                return self.reply({"error": "no"}, 403)
            found = work_()
            if found is None:
                return self.reply({"error": t("없는 주소입니다.")}, 404)
            self.reply(*found) if isinstance(found, tuple) else self.reply(found)
        except (ConnectionError, BrokenPipeError):
            pass
        except OSError:
            self.reply({"error": t("인터넷에서 읽지 못했습니다. 잠시 뒤에 다시 해 주세요.")}, 502)
        except Exception as problem:
            work.problem = "".join(traceback.format_exception(problem))
            self.reply({"error": t("문제가 생겼습니다."), "unexpected": True, "detail": masked(work.problem)}, 500)

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        query = dict(urllib.parse.parse_qsl(url.query))

        def get():
            if url.path == "/" or url.path.startswith("/screens/"):
                file = HERE / "screens" / ("index.html" if url.path == "/" else Path(url.path).name)
                return (file.read_bytes(), 200, TYPES.get(file.suffix, "application/octet-stream")) if file.is_file() else None
            if url.path == "/thumb":     # Danbooru forbids other pages to show its pictures directly
                body, kind = collect.picture(query["u"])
                return (body, 200, kind)
            if url.path == "/api/words":
                words.use()
                return {"now": words.now["language"], "words": words.now["words"], "languages": words.LANGUAGES}
            if url.path == "/api/state":
                return work.state()
            if url.path == "/api/view":
                return collect.view(period_of(query), rating_of(query))
            if url.path == "/api/more":
                return collect.more(query["tag"], period_of(query), rating_of(query))
        self.answer(get)

    def do_POST(self):
        def post():
            if self.headers.get_content_type() != "application/json":
                return {"error": "no"}, 403
            data = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 100_000)) or b"{}")
            if self.path == "/api/ff":
                tag = str(data.get("tag", ""))
                if not 0 < len(tag) <= 150 or any(c.isspace() or c == "," for c in tag):
                    return {"error": "no"}, 400
                return hand_over(tag)
            if self.path == "/api/language":
                if data.get("code") not in words.LANGUAGES:
                    return {"error": "no"}, 400
                words.use(data["code"])
                return {}
            if self.path == "/api/read":
                work.start(period_of(data), rating_of(data))
                return work.state()
            if self.path == "/api/show":
                if window_front[0]:
                    window_front[0]()
                return {}
            if self.path == "/api/report":
                return {"text": report(str(data.get("seen", ""))[:20000])}
        self.answer(post)


def already_open(address):
    try:
        with urllib.request.urlopen(address + "/api/state", timeout=3) as reply:
            found = json.load(reply)
            if not isinstance(found, dict) or found.get("app") != "framesearch":
                return False
        urllib.request.urlopen(urllib.request.Request(address + "/api/show", b"{}", {"Content-Type": "application/json"}), timeout=3).close()
        return True
    except (OSError, ValueError):
        return False


def serve(port):
    ThreadingHTTPServer.allow_reuse_address = sys.platform != "win32"
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError:
        return None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def dressed(shown):
    """The title bar in the colour of the program (Windows 11; elsewhere it stays as it is)."""
    if sys.platform != "win32":
        return
    import ctypes
    try:
        for what, value in ((20, 1), (35, 0x1d1c13), (36, 0xecefe8)):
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


def window(address):
    import webview
    shown = webview.create_window("Frame Search", address, width=1280, height=900, min_size=(900, 600), background_color="#1d2829", text_select=True, maximized=True)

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

    window_front[0] = front
    shown.events.before_show += lambda: dressed(shown)
    shown.events.before_show += lambda: fit(shown, 1280, 900)
    shown.events.shown += lambda: centred(shown, 1280, 900)
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
    webview.start(icon=ICON)


ERROR_WINDOW = {"what": "프로그램을 켜지 못했습니다", "todo": "PC를 다시 켜고 한 번 더 열어 보세요. 그래도 안 되면 오류 정보를 복사해 문의해 주세요.",
                "more": "기술적인 내용", "copy": "오류 정보 복사", "copied": "복사했습니다"}

PAGE = """<!doctype html><meta charset="utf-8"><title>Frame Search</title><style>
body{{margin:0;height:100vh;display:grid;place-items:center;background:#1d2829;color:#e9f0ee;font:15px/1.55 "Malgun Gothic","Segoe UI",sans-serif}}
main{{width:min(560px,86vw);background:#263435;border:1px solid #8fd0c0;border-radius:12px;padding:24px 26px}}
pre{{background:#172021;border-radius:7px;padding:10px;max-height:260px;overflow:auto;white-space:pre-wrap;word-break:break-word;font-size:12.5px}}
button{{background:#8fd0c0;color:#122;border:0;border-radius:8px;padding:9px 15px;font:inherit;font-weight:700;margin-top:14px;cursor:pointer}}</style>
<main><h1>{what}</h1><p>{todo}</p><details><summary>{more}</summary><pre id="text">{text}</pre></details>
<button onclick="const a=document.createElement('textarea');a.value=document.getElementById('text').textContent;document.body.append(a);a.select();document.execCommand('copy');a.remove();this.textContent=this.dataset.done" data-done="{copied}">{copy}</button></main>"""


def explain(problem):
    """The program could not even start: a window of its own says so, since there is no console."""
    text = masked(f"Frame Search {VERSION}\nSystem: {platform.platform()}, Python {platform.python_version()}\n\n" + "".join(traceback.format_exception(problem)))
    print(text, file=sys.stderr)
    page = PAGE.format(text=html.escape(text), **{key: html.escape(t(said)) for key, said in ERROR_WINDOW.items()})
    try:
        import webview
        webview.create_window("Frame Search", html=page, width=760, height=560)
        webview.start(icon=ICON)
    except Exception:
        file = Path(tempfile.gettempdir()) / "framesearch_error.html"
        file.write_text(page, encoding="utf-8")
        webbrowser.open(file.as_uri())
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--server", action="store_true")
    args = parser.parse_args()
    for port in range(args.port, args.port + (1 if args.server else 5)):
        address = f"http://127.0.0.1:{port}"
        if not args.server and already_open(address):
            return 0
        if serve(port):
            break
    else:
        raise OSError(t("{0} 를 다른 프로그램이 쓰고 있습니다.", address))
    try:
        if not args.browser and not args.server:
            try:
                return window(address)
            except ImportError:
                pass
        print(f"Frame Search: {address}", flush=True)
        if not args.server:
            webbrowser.open(address)
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    if sys.platform == "win32":   # an own place and icon in the taskbar, not those of Python
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("FrameSearch")
    if sys.stdout is None:        # pythonw has no console
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
    try:
        code = main()
    except Exception as problem:
        code = explain(problem)
    sys.exit(code)
