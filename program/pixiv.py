"""One local page that fetches the pictures of pixiv artists with gallery-dl.

    python pixiv.py            opens http://127.0.0.1:8768 in the browser

The person adds artists, and one after the other is fetched into <folder>/<name>/ in original size, without
animations and with pauses. A picture that is already there is skipped. artists.py makes the tags afterwards.
pixiv_tool/            gallery-dl, in a folder of its own so that .venv stays as it is
pixiv_artists.json     the artists and where their pictures are
The person logs in on pixiv's own page. gallery-dl keeps the login in its usual place under %APPDATA%;
this program never reads, shows or logs it.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from collections import deque
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit

import homes
import train

try:
    import winreg
except ImportError:
    winreg = None

HERE = Path(__file__).resolve().parent
TOOL = HERE / "pixiv_tool"
FILE = homes.DATA / "pixiv_artists.json"
FOLDER = Path("C:/pixiv") if os.name == "nt" else Path.home() / "pixiv"
PORT = 8768
RECEIVER = PORT  # where the end of a login is reported to; the program window sets its own
ARTISTS_PORT = 8767   # artists.py
TRY = 5               # pictures of a trial
PAUSES = ["--sleep", "2-4", "--sleep-request", "1-2"]  # seconds before a picture and before a question to pixiv
LOGIN_MINUTES = 15
LOGIN_PAGE = "https://app-api.pixiv.net/web/v1/login?"
SCHEME = r"Software\Classes\pixiv"  # below HKEY_CURRENT_USER
USER = re.compile(r"(?:(?:https?://)?(?:www\.|touch\.)?pixiv\.net/(?:(?:[a-z]{2}/)?u(?:sers)?/|member(?:_illust)?\.php\?id=))?(\d+)(?:[/?#&].*)?")


# ---------------------------------------------------------------- gallery-dl

def installed():
    return (TOOL / "gallery_dl" / "version.py").exists()


def install():
    """Puts the newest gallery-dl into TOOL. The old one stays until the new one is complete."""
    fresh = TOOL.with_name(TOOL.name + "_new")
    shutil.rmtree(fresh, ignore_errors=True)
    done = subprocess.run([sys.executable, "-m", "pip", "install", "--target", str(fresh), "--no-cache-dir",
                           "--disable-pip-version-check", "gallery-dl"],
                          capture_output=True, encoding="utf-8", errors="replace", creationflags=train.HIDDEN)
    if done.returncode:
        shutil.rmtree(fresh, ignore_errors=True)
        raise ValueError("받기 프로그램(gallery-dl)을 설치하지 못했습니다. 인터넷 연결을 확인하고 다시 눌러 주세요.\n"
                         + "\n".join(done.stderr.strip().splitlines()[-3:]))
    shutil.rmtree(TOOL, ignore_errors=True)
    fresh.rename(TOOL)


def gallery_dl(*arguments, **streams):
    """Starts gallery-dl without the person's own settings for it, which could change what this page expects."""
    return subprocess.Popen([sys.executable, "-X", "utf8", "-u", "-m", "gallery_dl", "--config-ignore", *arguments], cwd=HERE,
                            env={**os.environ, "PYTHONPATH": str(TOOL)}, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            encoding="utf-8", errors="replace", creationflags=train.HIDDEN, **streams)


known = False  # the answer before, for the moments in which gallery-dl keeps its file locked


def logged_in():
    """Whether gallery-dl holds a pixiv login. Asks only if there is an entry and does not read it."""
    global known
    if os.name == "nt":
        place = Path(os.environ.get("APPDATA", Path.home()))
    else:
        place = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    file = place / "gallery-dl" / "cache.sqlite3"
    if not file.exists():
        return False
    try:
        with closing(sqlite3.connect(file.as_uri() + "?mode=ro", uri=True, timeout=0.2)) as cache:
            # length: "no login" is stored too, as a few bytes, once a download was tried without one
            known = cache.execute("SELECT 1 FROM data WHERE key = 'gallery_dl.extractor.pixiv._refresh_token_cache-None'"
                                 " AND length(value) > 20").fetchone() is not None
    except sqlite3.Error:
        pass
    return known


# ---------------------------------------------------------------- login

class Scheme:
    """While a login is open, Windows hands pixiv://... addresses to this program.

    pixiv ends a login with such an address, meant for its phone app, and it holds the code gallery-dl needs.
    Without this the person would have to copy it out of the browser's developer tools within 30 seconds.
    Whatever was registered before is put back afterwards.
    """
    VALUES = (("", ""), ("", "URL Protocol"), (r"\shell\open", "FriendlyAppName"), (r"\shell\open\command", ""))

    KEPT = homes.DATA / "pixiv_scheme.json"  # what was registered before, for the case that the program is killed

    def __init__(self):
        self.before = None

    @staticmethod
    def ours(command):
        return bool(re.search(r'[\\/]pixiv\.py" --port \d+ --callback "%1"$', command or ""))  # as command() writes it

    def command(self):
        quiet = Path(sys.executable).with_name("pythonw.exe")
        return f'"{quiet if quiet.exists() else sys.executable}" -X utf8 "{HERE / "pixiv.py"}" --port {RECEIVER} --callback "%1"'

    def read(self, below, name):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SCHEME + below) as key:
                return winreg.QueryValueEx(key, name)[0]
        except OSError:
            return None

    def take(self):
        if not winreg or self.before is not None:
            return
        if self.ours(self.read(*self.VALUES[-1])):  # left behind by a program that was closed
            noted = train.read_json(self.KEPT)
            self.before = noted if isinstance(noted, list) and len(noted) == len(self.VALUES) else [None] * len(self.VALUES)
        else:
            self.before = [self.read(*value) for value in self.VALUES]
            try:
                self.KEPT.parent.mkdir(parents=True, exist_ok=True)
                train.write_json(self.KEPT, self.before)
            except OSError:  # without the note a kill would lose what was registered; then the person pastes the address
                self.before = None
                return
        try:
            for (below, name), text in zip(self.VALUES, ("URL:pixiv", "", "FrameForge", self.command())):
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER, SCHEME + below) as key:
                    winreg.SetValueEx(key, name, 0, winreg.REG_SZ, text)
        except OSError:  # then the person pastes the address
            self.give_back()

    def clean(self):
        """Removes what a program that was closed during a login left behind."""
        if winreg and self.ours(self.read(*self.VALUES[-1])):
            self.take()
            self.give_back()

    def give_back(self):
        if not winreg or self.before is None:
            return
        before, self.before = self.before, None
        if before[-1] is None:
            for below in (r"\shell\open\command", r"\shell\open", r"\shell", ""):
                try:
                    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, SCHEME + below)
                except OSError:
                    pass
            self.KEPT.unlink(missing_ok=True)
            return
        failed = False
        for (below, name), text in zip(self.VALUES, before):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SCHEME + below, 0, winreg.KEY_SET_VALUE) as key:
                    if text is None:
                        winreg.DeleteValue(key, name)
                    else:
                        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, text)
            except FileNotFoundError:  # a value that was not there and is not there now
                pass
            except OSError:
                failed = True
        if not failed:  # else the next start tries again, see clean()
            self.KEPT.unlink(missing_ok=True)


def find_code(text):
    """The login code in whatever was handed over: an address, a line from the developer tools, or the code itself."""
    found = re.search(r"(?:^|[?&\s])code=([\w.~%-]+)", text) or re.fullmatch(r"\s*([\w-]{30,60})\s*", text)
    if not found:
        raise ValueError("이 주소에는 로그인 코드가 없습니다. callback?state= 로 시작하는 줄의 주소를 통째로 복사해 주세요.")
    return urllib.parse.unquote(found[1])


class Login:
    """gallery-dl's own login. It prints the page to open, waits for the code and stores the login by itself.
    Its output also holds the login, so none of it is kept."""

    def __init__(self):
        self.lock, self.scheme = threading.RLock(), Scheme()
        self.process, self.address, self.state, self.error = None, None, None, ""
        self.expired = False  # pixiv refused the login that gallery-dl holds

    def start(self):
        with self.lock:
            self.cancel()
            process = gallery_dl("-o", "browser=false", "-o", "input=true", "oauth:pixiv", stdin=subprocess.PIPE)
            self.process, self.address, self.state, self.error = process, None, "opening", ""
            self.scheme.take()
        refused = threading.Event()
        errors = threading.Thread(target=self._errors, args=(process, refused), daemon=True)
        errors.start()
        threading.Thread(target=self._listen, args=(process, errors, refused), daemon=True).start()
        clock = threading.Timer(LOGIN_MINUTES * 60, self._late, (process,))
        clock.daemon = True
        clock.start()

    @staticmethod
    def _errors(process, refused):
        for line in process.stderr:
            if "400 Bad Request" in line:
                refused.set()

    def _listen(self, process, errors, refused):
        for line in process.stdout:
            if line.startswith(LOGIN_PAGE):
                with self.lock:
                    if process is not self.process:
                        break
                    self.address, self.state = line.strip(), "waiting"
                webbrowser.open(line.strip())
            if "expired" in line:
                refused.set()
        process.wait()
        errors.join(5)
        with self.lock:
            if process is not self.process:  # cancelled or started anew
                return
            self.scheme.give_back()
            self.process = self.address = None
            if self.state == "checking" and not refused.is_set() and not process.returncode and logged_in():
                self.state, self.expired = "done", False
            else:
                self.state = "failed"
                self.error = ("로그인 코드가 틀렸거나 30초가 지나 만료됐습니다. 다시 로그인해 주세요." if refused.is_set() else
                              "로그인을 마치지 못했습니다. 인터넷 연결을 확인하고 다시 로그인해 주세요.")

    def _late(self, process):
        with self.lock:
            if process is self.process:
                self.cancel()
                self.state, self.error = "failed", "로그인을 기다리다가 시간이 지나 닫았습니다. 다시 로그인해 주세요."

    def code(self, text):
        with self.lock:
            if self.state != "waiting":
                raise ValueError("지금은 로그인을 기다리고 있지 않습니다. 로그인 단추부터 눌러 주세요.")
            code = find_code(text)
            self.state = "checking"
            self.process.stdin.write(code + "\n")
            self.process.stdin.close()

    def cancel(self):
        with self.lock:
            process, self.process = self.process, None
            self.address, self.state = None, None
            self.scheme.give_back()
            if process and process.poll() is None:
                process.terminate()

    def read(self):
        with self.lock:
            return {"state": self.state, "address": self.address, "error": self.error, "by_itself": self.scheme.before is not None}


# ---------------------------------------------------------------- fetching

def explain(lines):
    """What gallery-dl's messages mean for the person, and whether a new login is needed."""
    text = "\n".join(lines).lower()
    if "refresh-token" in text or "refresh token" in text or "authenticationerror" in text:
        return "픽시브 로그인이 풀렸습니다. 다시 로그인한 뒤 받기를 눌러 주세요.", True
    if "could not be found" in text or "notfounderror" in text:
        return "이런 작가가 없습니다. 탈퇴했거나 주소가 틀렸습니다.", False
    if "no space left" in text or "errno 28" in text:
        return "디스크 공간이 모자랍니다.", False
    if any(word in text for word in ("connectionerror", "failed to resolve", "max retries", "timed out", "connection aborted")):
        return "인터넷이나 픽시브 연결이 끊겼습니다. 다시 누르면 이어서 받습니다.", False
    return "받다가 오류로 멈췄습니다. 다시 누르면 이어서 받습니다.", False


def count(folder):
    try:
        with os.scandir(folder) as entries:
            return sum(os.path.splitext(entry.name)[1].lower() in train.PICTURES for entry in entries)
    except OSError:
        return 0


class Fetcher:
    def __init__(self):
        self.lock, self.wake = threading.RLock(), threading.Condition()
        saved = train.read_json(FILE)
        self.unreadable = False
        if saved is None and FILE.exists() and FILE.stat().st_size:
            time.sleep(0.05)
            saved = train.read_json(FILE)
            if saved is None:  # the next save would write an empty list over it, so it is put aside first
                try:
                    shutil.copyfile(FILE, FILE.with_name(f"{FILE.name}.broken-{int(time.time())}"))
                except OSError:
                    self.unreadable = True
        saved = saved or {}
        self.folder = saved.get("folder") or str(FOLDER)
        self.artists = saved.get("artists", [])
        self.login = Login()
        self.waiting, self.job, self.process = [], None, None  # waiting: [(artist's id, trial)]
        self.setting, self.problem = False, ""
        threading.Thread(target=self._work, daemon=True).start()

    def save(self):
        if self.unreadable:
            raise OSError(f"cannot read {FILE.name}")
        train.write_json(FILE, {"folder": self.folder, "artists": self.artists})

    def get(self, user):
        found = next((a for a in self.artists if a["id"] == user), None)
        if not found:
            raise ValueError("목록에 없는 작가입니다. 화면을 새로고침해 주세요.")
        return found

    # what the page asks for

    def install(self):
        with self.lock:
            if self.setting:
                return
            if self.job or self.waiting or self.login.process:
                raise ValueError("받기나 로그인이 끝난 뒤에 눌러 주세요.")
            self.setting, self.problem = True, ""

        def run():
            try:
                install()
            except (OSError, ValueError) as problem:
                self.problem = str(problem)
            finally:
                self.setting = False
        threading.Thread(target=run, daemon=True).start()

    def add(self, address, name):
        found = USER.fullmatch(address.strip())
        if not found:
            raise ValueError("작가 주소를 알아볼 수 없습니다. 작품이 아니라 작가 페이지의 주소(https://www.pixiv.net/users/숫자)를 넣어 주세요.")
        user = found[1]
        name = train.clean_name(name) or f"픽시브 {user}"
        with self.lock:
            for artist in self.artists:
                if artist["id"] == user:
                    raise ValueError(f"이미 '{artist['name']}'으로 목록에 있습니다.")
                if artist["name"].lower() == name.lower():
                    raise ValueError(f"'{name}'은 다른 작가가 쓰고 있습니다. 다른 이름을 적어 주세요.")
            folder = Path(self.folder) / name
            # erasing the artist later throws this folder away, so nothing of the person's may be in it already
            if folder.exists() and (not folder.is_dir() or any(p.name.lower() not in ("desktop.ini", "thumbs.db", ".ds_store") for p in folder.iterdir())):
                raise ValueError(f"{folder} 폴더에 이미 다른 파일이 있습니다. 다른 이름을 적어 주세요.")
            self.artists.append({"id": user, "name": name, "folder": str(folder), "state": "new", "note": "", "time": time.time()})
            self.save()
        return user

    def start(self, user, trial, limit=None):
        """`limit` is {"recent": pictures}, {"since": year} or {} for everything; None keeps the one from before."""
        with self.lock:
            artist = self.get(user)
            if not installed() or self.setting:
                raise ValueError("받기 프로그램을 먼저 설치해야 합니다.")
            if self.login.expired or not logged_in():
                raise ValueError("픽시브에 먼저 로그인해 주세요.")
            if self.job and self.job["id"] == user or any(user == waiting for waiting, _ in self.waiting):
                return
            try:
                Path(artist["folder"]).mkdir(parents=True, exist_ok=True)
            except OSError:
                raise ValueError(f"{artist['folder']} 폴더를 만들지 못했습니다. 저장 위치를 바꿔 주세요.")
            if limit is not None:
                artist["limit"] = limit
                self.save()
            self.waiting.append((user, trial))
        with self.wake:
            self.wake.notify()

    def stop(self, user):
        with self.lock:
            self.waiting = [w for w in self.waiting if w[0] != user]
            if self.job and self.job["id"] == user:
                self.job["asked"] = True
                if self.process and self.process.poll() is None:
                    self.process.terminate()

    def forget(self, user):
        """Takes an artist off the list. The pictures stay."""
        with self.lock:
            artist = self.get(user)
            if self.job and self.job["id"] == user or any(user == waiting for waiting, _ in self.waiting):
                raise ValueError("받기를 멈춘 뒤에 눌러 주세요.")
            self.artists.remove(artist)
            self.save()

    def move(self, folder):
        folder = Path(folder.strip().strip('"'))
        if not folder.is_absolute() or not Path(folder.anchor).exists():
            raise ValueError("C:\\pixiv 처럼 드라이브부터 적어 주세요.")
        if any(own == folder or own in folder.parents for own in (homes.DATA / "artists", homes.DATA / "datasets")):
            raise ValueError("프로그램이 쓰는 폴더입니다. 다른 곳을 적어 주세요.")
        with self.lock:
            self.folder = str(folder)
            self.save()

    def close(self):
        self.login.cancel()
        with self.lock:
            self.waiting = []
            if self.job:
                self.stop(self.job["id"])

    def state(self):
        with self.lock:
            job = self.job and {**self.job, "log": list(self.job["log"])}
            line = {user: at for at, (user, _) in enumerate(self.waiting, 1)}
            return {"app": "frameforge-pixiv", "installed": installed(), "setting": self.setting, "problem": self.problem,
                    "logged_in": logged_in() and not self.login.expired, "login": self.login.read(), "folder": self.folder, "job": job,
                    "artists": [{**a, "count": count(a["folder"]), "line": line.get(a["id"])} for a in reversed(self.artists)]}

    # one artist after the other

    def _work(self):
        while True:
            with self.wake:
                self.wake.wait_for(lambda: self.waiting, timeout=5)
            with self.lock:
                if not self.waiting:
                    continue
                user, trial = self.waiting.pop(0)
                artist = self.get(user)
                self.job = {"id": user, "trial": trial, "new": 0, "old": 0, "failed": 0, "works": 0, "all": None, "most": TRY if trial else artist.get("limit", {}).get("recent"), "pause": "",
                            "log": deque(maxlen=200), "asked": False}
            try:
                state, note = self._fetch(artist, self.job)
            except Exception as problem:  # the next artist must still get a turn
                state, note = "failed", f"받기를 시작하지 못했습니다. ({type(problem).__name__})"
            with self.lock:
                artist.update(state=state, note=note, time=time.time(), log=list(self.job["log"])[-30:] if state == "failed" else [])
                try:
                    self.save()
                except OSError as problem:  # a full disk must not end the only worker; the next save writes this too
                    print(f"pixiv: {type(problem).__name__}", flush=True)
                self.job = self.process = None

    def _fetch(self, artist, job):
        with self.lock:
            if job["asked"]:
                return "stopped", ""
            self.process = process = gallery_dl(
                *PAUSES, "-D", artist["folder"], "-o", "ugoira=false", "-o", "metadata=true", "-o", "input=false",
                # one line for every work, saying how many works the artist has
                "--Print", "post:@{user[id]} {profile[total_illusts]} {profile[total_manga]}",
                # the newest come first, so what lies too far back also ends the run
                *(["--range", f"1-{job['most']}"] if job["most"] else []),
                *(["--filter", f"date >= datetime({artist['limit']['since']}, 1, 1) or abort()"] if artist.get("limit", {}).get("since") else []),
                f"https://www.pixiv.net/users/{artist['id']}/artworks",
                stdin=subprocess.DEVNULL)
        errors = []

        def listen():
            for line in process.stderr:
                line = line.rstrip()
                if "[error]" in line:
                    errors.append(line)
                    job["failed"] += "Failed to download" in line
                found = re.search(r"Waiting for .+ until (\d+:\d+)", line)
                if found:
                    job["pause"] = found[1]
                if line:
                    job["log"].append(line)
        listener = threading.Thread(target=listen, daemon=True)
        listener.start()
        for line in process.stdout:
            job["pause"] = ""
            if line.startswith("@"):
                job["works"] += 1
                numbers = re.findall(r"\d+", line)
                if numbers[:1] == [artist["id"]]:  # hidden works come without their artist
                    job["all"] = sum(map(int, numbers[1:])) or None
            elif line.startswith("# "):
                job["old"] += 1
            elif line.strip():
                job["new"] += 1
        code = process.wait()
        listener.join(5)
        if job["asked"]:
            return "stopped", ""
        # single pictures and hidden works give errors too, but the rest goes on after them
        serious = [line for line in errors if not re.search(r"Failed to download|\[error\] (?:'|\d+: )", line)]
        if code and (serious or not job["failed"]):
            note, self.login.expired = explain(serious or job["log"])
            return "failed", note
        if job["failed"]:
            return "partly", f"{job['failed']}장은 받지 못했습니다. 한 번 더 누르면 그 그림만 다시 받습니다."
        if not count(artist["folder"]):
            return "failed", "받을 그림이 없습니다. 움짤이나 소설만 올린 작가일 수 있습니다."
        return ("tried" if job["trial"] else "finished"), ""


def open_artists(folder):
    """The page that makes the tags, with this folder already chosen; starts artists.py when it is not open yet."""
    address = f"http://127.0.0.1:{ARTISTS_PORT}"
    newest = max(path.stat().st_mtime for path in HERE.glob("*.py"))
    if (answers(address, "frameforge-artists") or {}).get("age", 0) < newest:  # not open, or from before an update
        process = subprocess.Popen([sys.executable, "-X", "utf8", str(HERE / "artists.py"), "--no-browser"], cwd=HERE,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   creationflags=train.HIDDEN)
        for _ in range(80):
            time.sleep(0.25)
            state = answers(address, "frameforge-artists")
            if state and (state.get("age", 0) >= newest or process.poll() is not None):  # an older one that is busy goes on
                break
        else:
            raise ValueError("작가 그림 화면을 열지 못했습니다. artists.bat을 직접 열어 주세요.")
    return address + "/?" + urllib.parse.urlencode({"folder": folder})


# ---------------------------------------------------------------- page

class Handler(train.Handler):
    def do_GET(self):
        if not self.local():
            return self.reply({"error": "local only"}, code=403)
        path = urlsplit(self.path).path
        if path == "/":
            return self.reply((HERE / "pixiv_page.html").read_bytes(), "text/html; charset=utf-8")
        if path == "/api/state":
            return self.reply(self.server.fetcher.state())
        self.reply({"error": "not found"}, code=404)

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if not self.local() or self.headers.get("Content-Type") != "application/json":
            return self.reply({"error": "local only"}, code=403)
        fetcher = self.server.fetcher
        try:
            data, answer = json.loads(raw), {"ok": True}
            if self.path == "/api/install":
                fetcher.install()
            elif self.path == "/api/login":
                if not installed() or fetcher.setting:
                    raise ValueError("받기 프로그램을 먼저 설치해야 합니다.")
                fetcher.login.start()
            elif self.path == "/api/code":
                fetcher.login.code(data["text"])
            elif self.path == "/api/cancel":
                fetcher.login.cancel()
            elif self.path == "/api/add":
                answer = {"id": fetcher.add(data["address"], data["name"])}
            elif self.path == "/api/start":
                fetcher.start(data["id"], bool(data["trial"]))
            elif self.path == "/api/stop":
                fetcher.stop(data["id"])
            elif self.path == "/api/forget":
                fetcher.forget(data["id"])
            elif self.path == "/api/move":
                fetcher.move(data["folder"])
            elif self.path == "/api/open":
                if os.name == "nt":
                    os.startfile(fetcher.get(data["id"])["folder"])
            elif self.path == "/api/tags":
                answer = {"address": open_artists(fetcher.get(data["id"])["folder"])}
            else:
                return self.reply({"error": "not found"}, code=404)
        except (KeyError, TypeError, AttributeError, json.JSONDecodeError):
            return self.reply({"error": "잘못된 요청입니다."}, code=400)
        except (ValueError, OSError) as problem:
            return self.reply({"error": str(problem)}, code=400)
        self.reply(answer)


def answers(address, app):
    """The state of the program that is open at this address, if it is this one."""
    try:
        with urllib.request.urlopen(address + "/api/state", timeout=5) as reply:
            state = json.load(reply)
        return state if state.get("app") == app else None
    except (OSError, ValueError):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--callback", help=argparse.SUPPRESS)
    args = parser.parse_args()
    address = f"http://127.0.0.1:{args.port}"
    if args.callback:  # started by the browser at the end of a login
        request = urllib.request.Request(address + "/api/code", json.dumps({"text": args.callback}).encode(),
                                         {"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(request, timeout=10).close()
        except OSError:
            return 1
        return 0
    try:
        server = train.Server(("127.0.0.1", args.port), Handler)
    except OSError:
        if not answers(address, "frameforge-pixiv"):
            print(f"{address} 를 다른 프로그램이 쓰고 있습니다. --port 로 다른 번호를 지정해 주세요.")
            return 1
        if not args.no_browser:
            webbrowser.open(address)
        return 0
    server.fetcher = Fetcher()
    server.fetcher.login.scheme.clean()
    if not installed():
        server.fetcher.install()
    print(f"픽시브 받기 화면: {address}\n받는 동안에는 이 창을 닫지 마세요. 닫아도 다음에 이어서 받을 수 있습니다.")
    if not args.no_browser:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.fetcher.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
