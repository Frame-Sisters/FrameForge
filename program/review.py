"""One local page for every collected picture: look, keep or drop with one key, start a collection.

    python review.py            opens http://127.0.0.1:8765 in the browser

Reads what the engine and the collector write (channels/<channel>/<video>/ and output/<video>/)
and never changes it. Two files are written next to this script:
review.json  {"decisions": {video id: {frame number: "keep" | "drop"}}, "titles": {video id: {...}}}
seen.json    {video id: [frame numbers]}, the pictures the page hides because the person is done with them
A picture without a decision counts as kept if the engine selected it and as open otherwise.
Being seen changes nothing about that; it only keeps earlier downloads out of the way.
The page /names, where characters get their names, is described in naming.py, and /picks, the pictures for
training, in picking.py. /tags, where the person changes tags, is described in edits.py.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import threading
import urllib.error
import urllib.request
import webbrowser
from collections import deque
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import cv2
import numpy as np

import homes
import safe
from naming import Names
from picking import Picks

HERE = Path(__file__).resolve().parent
PORT = 8765
THUMB = 420  # long side of the pictures in the grid
PICTURE = re.compile(r"f\d+_t[\d.]+_g\d+(?:_p\d+)?\.png")  # _p1 is a piece that crop.py cut out of it
STEP = re.compile(r"\[(\d+)/(\d+)\] \S+\s*(.*)")  # collect.py announces every video like this
SAVED = re.compile(r"\s+확정 \d+장")  # and this once its pictures are there


# ---------------------------------------------------------------- what is on disk

def wide(size):
    """Whether a stored size such as 1920x1080 is landscape."""
    width, _, height = (size or "").partition("x")
    return width.isdigit() and height.isdigit() and int(width) > int(height)


class Library:
    def __init__(self, base):
        self.base = base
        self.file = base / "review.json"
        self.lock = threading.Lock()
        self.results = {}  # result.json path -> (modified, pictures)
        self.folders = {}  # video id -> folder
        self.saved = {"decisions": {}, "titles": {}}
        if self.file.exists():
            self.saved.update(json.loads(self.file.read_text(encoding="utf-8")))
        self.seen_file = base / "seen.json"
        self.seen = {}  # video id -> frame numbers
        if self.seen_file.exists():
            stored = json.loads(self.seen_file.read_text(encoding="utf-8"))
            self.seen = {video: set(numbers) for video, numbers in stored.items()}

    @staticmethod
    def _write(file, data, **layout):
        safe.write(file, json.dumps(data, ensure_ascii=False, **layout))

    def _save(self):
        self._write(self.file, self.saved, indent=1)

    def mark_seen(self, pictures, seen=True):
        with self.lock:
            for video, numbers in pictures.items():
                now = self.seen.get(video, set())
                self.seen[video] = now | set(numbers) if seen else now - set(numbers)
            self._write(self.seen_file, {v: sorted(n) for v, n in self.seen.items() if n})

    def finished(self):
        """Everything shown now if nothing is left to decide, else nothing."""
        shown = {}
        for video in self.read():
            for p in video["pictures"]:
                if p["status"] == "review" and not p["decision"]:
                    return {}
                if not p["seen"]:
                    shown.setdefault(video["id"], []).append(p["frame"])
        return shown

    def decide(self, video, frame, decision):
        with self.lock:
            marks = self.saved["decisions"].setdefault(video, {})
            if decision:
                marks[str(frame)] = decision
            else:
                marks.pop(str(frame), None)
            self._save()

    def _pictures(self, folder):
        path = folder / "result.json"
        try:
            modified = path.stat().st_mtime_ns
            if self.results.get(path, (None,))[0] != modified:
                images = json.loads(path.read_text(encoding="utf-8"))["images"]
                self.results[path] = modified, [
                    {k: i[k] for k in ("file", "status", "reason", "frame", "time")}
                    for i in images if i["status"] != "rejected"]
        except (OSError, ValueError, KeyError):  # not there yet, or being written right now
            return None
        return self.results[path][1]

    def read(self):
        """Every video once, in the order they were collected. A collected copy wins over one in output/."""
        videos, folders = [], {}
        for file in sorted(self.base.glob("channels/*/channel.json")):
            try:
                channel = json.loads(file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            for i, entry in channel["videos"].items():
                if entry["status"] == "done" and i not in folders:
                    folders[i] = file.parent / i
                    videos.append({"id": i, "title": entry["title"], "channel": channel.get("name", ""),
                                   "processed": entry.get("processed") or "",
                                   "wide": wide(entry.get("size"))})
        for path in sorted(self.base.glob("output/*/result.json")):
            i = path.parent.name
            if i not in folders:
                folders[i] = path.parent
                known = self.saved["titles"].get(i, {})
                videos.append({"id": i, "title": known.get("title", ""),
                               "channel": known.get("channel", ""), "processed": ""})
        self.folders = folders
        shown = []
        for video in sorted(videos, key=lambda v: v["processed"]):
            pictures = self._pictures(folders[video["id"]])
            if pictures:
                marks = self.saved["decisions"].get(video["id"], {})
                seen = self.seen.get(video["id"], ())
                video["pictures"] = [{**p, "decision": marks.get(str(p["frame"])), "seen": p["frame"] in seen}
                                     for p in pictures]
                shown.append(video)
        return shown

    def picture(self, video, name):
        if video in self.folders and PICTURE.fullmatch(name):
            for status in ("selected", "review"):
                path = self.folders[video] / status / name
                if path.exists():
                    return path
        return None

    def fetch_titles(self):
        """Videos run through the engine by hand have no stored title; YouTube names them."""
        for video in self.read():
            if video["title"] or not re.fullmatch(r"[\w-]{11}", video["id"]):
                continue
            address = ("https://www.youtube.com/oembed?format=json&url="
                       f"https://www.youtube.com/watch?v={video['id']}")
            try:
                with urllib.request.urlopen(address, timeout=10) as reply:
                    found = json.load(reply)
            except (OSError, ValueError):
                continue  # offline or removed; tried again next time
            with self.lock:
                self.saved["titles"][video["id"]] = {"title": found["title"],
                                                     "channel": found.get("author_name", "")}
                self._save()


@lru_cache(maxsize=3000)  # about 40 KB each, kept in memory instead of as files
def thumbnail(path):
    image = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
    scale = THUMB / max(image.shape[:2])
    if scale < 1:
        image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()


# ---------------------------------------------------------------- collecting

class Collector:
    """Runs collect.py as its own process and remembers what it prints."""

    def __init__(self, base, library):
        self.base = base
        self.library = library
        self.lock = threading.Lock()
        self.process = None
        self.stopped = False
        self.log = deque(maxlen=300)
        self.step = None

    def running(self):
        return self.process is not None and self.process.poll() is None

    def start(self, url, count, older):
        options, addresses = [], []
        if url:
            options = ["--recent", "0", "--older", str(count)] if older else ["--recent", str(count)]
            addresses = ["--", *url.split()]  # after all options: what follows -- is read as an address
        with self.lock:
            if self.running():
                return False
            self.log.clear()
            self.step, self.stopped = None, False
            earlier = self.library.finished()
            self.process = subprocess.Popen(
                [sys.executable, "-X", "utf8", "-u", str(HERE / "collect.py"), *options, "-o", str(self.base / "channels"), *addresses],
                cwd=HERE, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
            threading.Thread(target=self._listen, args=(self.process, earlier), daemon=True).start()
        return True

    def _listen(self, process, earlier):
        """`earlier` is what the person was done with at the start; the first new video hides it."""
        for line in process.stdout:
            line = line.rstrip()
            if line:
                self.log.append(line)
            found = STEP.match(line)
            if found:
                self.step = {"number": int(found[1]), "total": int(found[2]), "title": found[3]}
            elif SAVED.match(line) and earlier:
                self.library.mark_seen(earlier)
                earlier = {}

    def stop(self):
        with self.lock:
            if self.running():
                self.stopped = True
                self.process.terminate()  # collect.py picks up at the unfinished video next time

    def state(self):
        running = self.running()
        return {"running": running, "stopped": self.stopped, "step": self.step, "log": list(self.log),
                "failed": bool(self.process and not running and self.process.returncode)}


# ---------------------------------------------------------------- page

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_): pass

    def reply(self, body, kind="application/json", code=200, cache="no-store"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        try:
            self.wfile.write(body)
        except ConnectionError:  # the browser scrolled past the picture
            pass

    def local(self):
        """Other web sites must not reach this server through the person's browser."""
        port = self.server.server_address[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (not origin or origin.split("//")[-1] in hosts)

    def do_GET(self):
        if not self.local():
            return self.reply({"error": "local only"}, code=403)
        address = urlsplit(self.path)
        library, collector = self.server.library, self.server.collector
        if address.path == "/":
            return self.reply((HERE / "review_page.html").read_bytes(), "text/html; charset=utf-8")
        if address.path == "/names":
            return self.reply((HERE / "names_page.html").read_bytes(), "text/html; charset=utf-8")
        if address.path == "/api/names":
            return self.reply(self.server.names.read())
        if address.path == "/picks":
            return self.reply((HERE / "picks_page.html").read_bytes(), "text/html; charset=utf-8")
        if address.path == "/api/picks":
            return self.reply(self.server.picks.read())
        if address.path == "/tags":
            return self.reply((HERE / "tags_page.html").read_bytes(), "text/html; charset=utf-8")
        if address.path == "/api/tags":
            return self.reply(self.server.picks.read_tags())
        if address.path == "/api/library":
            return self.reply({"app": "frameforge-review", "videos": library.read()})
        if address.path == "/api/collect":
            return self.reply(collector.state())
        parts = unquote(address.path).split("/")
        if len(parts) == 4 and parts[1] in ("picture", "cropped") and PICTURE.fullmatch(parts[3]):
            path = (library if parts[1] == "picture" else self.server.names).picture(parts[2], parts[3])
            if path:
                keep = "private, max-age=86400"
                if "small" in parse_qs(address.query):
                    return self.reply(thumbnail(str(path)), "image/jpeg", cache=keep)
                return self.reply(path.read_bytes(), "image/png", cache=keep)
        self.reply({"error": "not found"}, code=404)

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if not self.local() or self.headers.get("Content-Type") != "application/json":
            return self.reply({"error": "local only"}, code=403)
        try:
            data = json.loads(raw)
            if self.path == "/api/decide":
                if data["decision"] not in ("keep", "drop", None) or data["video"] not in self.server.library.folders:
                    raise ValueError
                self.server.library.decide(data["video"], int(data["frame"]), data["decision"])
            elif self.path == "/api/names":
                self.server.names.save(data["items"])
                self.server.picks.renamed(data["items"])
            elif self.path == "/api/picks":
                self.server.picks.save(data["items"])
            elif self.path == "/api/ages":
                self.server.picks.save_ages(data["items"])
            elif self.path == "/api/tags":
                self.server.picks.save_tags(data["items"])
            elif self.path == "/api/seen":
                pictures = {str(video): [int(n) for n in numbers] for video, numbers in data["pictures"].items()
                            if video in self.server.library.folders}
                self.server.library.mark_seen(pictures, bool(data["seen"]))
            elif self.path == "/api/collect":
                count = min(500, max(1, int(data.get("count") or 20)))
                if not self.server.collector.start(str(data.get("url") or "").strip(), count, bool(data.get("older"))):
                    return self.reply({"error": "이미 수집하고 있습니다."}, code=409)
            elif self.path == "/api/stop":
                self.server.collector.stop()
            else:
                return self.reply({"error": "not found"}, code=404)
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.reply({"error": "bad request"}, code=400)
        self.reply({"ok": True})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # on Windows this would let two copies share the port


def already_open(address):
    try:
        with urllib.request.urlopen(address + "/api/library", timeout=5) as reply:
            return json.load(reply).get("app") == "frameforge-review"
    except (OSError, ValueError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", type=Path, default=homes.YOUTUBE, help="folder that holds channels/ and output/")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    address = f"http://127.0.0.1:{args.port}"
    try:
        server = Server(("127.0.0.1", args.port), Handler)
    except OSError:
        if not already_open(address):
            print(f"{address} 를 다른 프로그램이 쓰고 있습니다. --port 로 다른 번호를 지정해 주세요.")
            return 1
        if not args.no_browser:
            webbrowser.open(address)
        return 0
    server.library = Library(args.base.resolve())
    server.names = Names(args.base.resolve())
    server.picks = Picks(args.base.resolve())
    server.collector = Collector(args.base.resolve(), server.library)
    threading.Thread(target=server.library.fetch_titles, daemon=True).start()
    print(f"검수 화면: {address}\n이 창을 닫으면 화면과 진행 중인 수집이 함께 끝납니다.")
    if not args.no_browser:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.collector.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
