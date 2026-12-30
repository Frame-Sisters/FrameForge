"""Collect a YouTube channel's Shorts, or single videos of any length, and run the engine on each one.

    python collect.py https://www.youtube.com/@handle      first run: the 20 newest Shorts
    python collect.py https://www.youtube.com/@handle      later runs: only what is new
    python collect.py URL --older 20                       also go 20 further back
    python collect.py https://www.youtube.com/watch?v=ID   only this video, long or short
    python collect.py                                      update every channel collected so far

Each channel gets one folder with the engine's output per video and a channel.json that
remembers which videos were handled. Videos are deleted once their pictures are saved.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import yt_dlp

import homes
import safe

RECENT = 20       # Shorts taken the first time a channel is seen
TRIES = 3         # runs in which a failing video is attempted before it is left alone
PAUSE = (3, 7)    # seconds between downloads, so that YouTube is not hammered
BLOCKED = ("not a bot", "봇이 아님", "HTTP Error 429", "rate-limited", "rate limited")
OFFLINE = ("getaddrinfo failed", "Failed to resolve", "Unable to connect", "timed out")


class Stop(Exception):
    """Something that would fail for every further video as well."""


# ---------------------------------------------------------------- YouTube

class Quiet:
    def debug(self, text): pass
    def info(self, text): pass
    def warning(self, text): pass
    def error(self, text): pass


def youtube(**options):
    return yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "noprogress": True,
                             "logger": Quiet(), "retries": 5,
                             # Without this YouTube hands out titles machine-translated to English.
                             "extractor_args": {"youtube": {"lang": ["ko"]}}, **options})


def video_of(url):
    """The video id in the address of a single video, else None."""
    found = re.search(r"(?:youtu\.be/|youtube\.com/(?:shorts/|live/|embed/|watch\?(?:\S*&)?v=))([\w-]{11})(?![\w-])", url)
    return found and found[1]


def shorts_tab(url):
    """The channel's Shorts page for a channel address or a handle."""
    url = url.strip().strip('"')
    if re.fullmatch(r"@[^\s/]+", url):
        url = "https://www.youtube.com/" + url
    if not re.match(r"https?://", url):
        url = "https://" + url
    found = re.match(r"https?://(?:www\.|m\.)?youtube\.com/(@[^/?#]+|(?:channel|c|user)/[^/?#]+)", url)
    if not found:
        raise Stop(f"유튜브 채널이나 영상 주소가 아닙니다: {url}")
    return f"https://www.youtube.com/{found[1]}/shorts"


def channel_of(info):
    return {"channel_id": info["channel_id"], "name": info.get("channel") or info["channel_id"],
            "handle": info.get("uploader_id") or info["channel_id"]}


def list_shorts(url, limit=None):
    """Channel details and its Shorts, newest first. Only the listing is fetched."""
    with youtube(extract_flat="in_playlist", playlistend=limit) as ydl:
        page = ydl.extract_info(shorts_tab(url), download=False)
    videos = [{"id": e["id"], "title": e.get("title") or ""} for e in page.get("entries") or [] if e]
    return channel_of(page), videos


def download(video_id, folder):
    """Best video stream without sound: resolution first, then bitrate."""
    with youtube(format="bv/b", format_sort=["res", "br"],
                 outtmpl=str(folder / "%(id)s.%(ext)s"), overwrites=True) as ydl:
        info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=True)
    return Path(info["requested_downloads"][0]["filepath"]), info


# ---------------------------------------------------------------- memory of a channel

def load(folder):
    return json.loads((folder / "channel.json").read_text(encoding="utf-8"))


def save(folder, state):
    folder.mkdir(parents=True, exist_ok=True)
    safe.write(folder / "channel.json", json.dumps(state, ensure_ascii=False, indent=1))  # an interrupted run never leaves half a file


def folder_of(out, channel):
    """The folder that already belongs to this channel, even if its handle has changed."""
    for file in out.glob("*/channel.json"):
        if load(file.parent)["channel_id"] == channel["channel_id"]:
            return file.parent
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", channel["handle"].lstrip("@")).strip(". ")
    folder = out / (name or channel["channel_id"])
    return out / channel["channel_id"] if folder.exists() else folder


def choose(listing, known, recent, older):
    """New videos: everything unknown above the oldest known one, plus `older` below it.

    A video that was asked for by its own address says nothing about how far back to go.
    """
    places = [i for i, video in enumerate(listing) if not known.get(video["id"], {"single": 1}).get("single")]
    edge = places[-1] + 1 if places else recent
    return [v for v in listing[:edge + older] if v["id"] not in known]


# ---------------------------------------------------------------- run

def collect_video(video_id, args, engine):
    """One video by its address, kept in the folder of its channel."""
    known = next((f.parent for f in args.out.glob("*/channel.json") if video_id in load(f.parent)["videos"]), None)
    if known:
        folder, state = known, load(known)
        entry = state["videos"][video_id]
        if entry["status"] == "done":
            print(f"이미 받은 영상입니다: {entry['title']}")
            return
    else:
        print("\n영상 확인 중", flush=True)
        with youtube(noplaylist=True) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False, process=False)
        channel = channel_of(info)
        folder = folder_of(args.out, channel)
        state = load(folder) if (folder / "channel.json").exists() else {"videos": {}}
        state.update(channel, url=f"https://www.youtube.com/channel/{channel['channel_id']}/shorts")
        state["videos"][video_id] = {"title": info.get("title") or "", "status": "waiting", "tries": 0, "single": True}
    if args.list_only:
        print(f"  {video_id}  {state['videos'][video_id]['title']}")
        return
    save(folder, state)
    process([video_id], folder, state, args, engine)


def collect(url, args, engine):
    known_folder = next((f.parent for f in args.out.glob("*/channel.json")
                         if load(f.parent)["url"] == url), None)
    first = known_folder is None
    print(f"\n목록 확인 중: {url}")
    channel, listing = list_shorts(url, args.recent + args.older if first else None)
    folder = folder_of(args.out, channel)
    if first and (folder / "channel.json").exists():  # same channel, address written differently
        channel, listing = list_shorts(url)
    state = load(folder) if (folder / "channel.json").exists() else {"videos": {}}
    state.update(channel, url=f"https://www.youtube.com/channel/{channel['channel_id']}/shorts")
    videos = state["videos"]
    for video in listing:  # titles can change, or an earlier run stored a translated one
        if video["id"] in videos and video["title"]:
            videos[video["id"]]["title"] = video["title"]
    fresh = choose(listing, videos, args.recent, args.older)
    for video in fresh:
        videos[video["id"]] = {"title": video["title"], "status": "waiting", "tries": 0}
    todo = [i for i, v in videos.items()
            if v["status"] == "waiting" or v["status"] == "failed" and v["tries"] < TRIES]
    print(f"{channel['name']}: 새 영상 {len(fresh)}편, 이번에 처리할 영상 {len(todo)}편 -> {folder}")
    if args.list_only:
        for i in todo:
            print(f"  {i}  {videos[i]['title']}")
        return
    save(folder, state)
    process(todo, folder, state, args, engine)


def process(todo, folder, state, args, engine):
    videos = state["videos"]
    total = {"done": 0, "failed": 0, "selected": 0, "review": 0}
    for number, video_id in enumerate(todo, 1):
        if number > 1:
            time.sleep(random.uniform(*PAUSE))
        entry = videos[video_id]
        print(f"[{number}/{len(todo)}] {video_id}  {entry['title'][:50]}", flush=True)
        try:
            path, info = download(video_id, args.videos)
            summary = engine(path, folder)
        except Exception as error:  # one broken video must not end the run
            text = re.sub(r"\x1b\[[\d;]*m", "", str(error)) or type(error).__name__
            if any(sign in text for sign in BLOCKED):
                raise Stop("유튜브가 요청을 막았습니다. 몇 시간 뒤 다시 실행하면 남은 영상부터 이어집니다.\n" + text)
            if any(sign in text for sign in OFFLINE):
                raise Stop("인터넷 연결이 끊겼습니다. 다시 실행하면 남은 영상부터 이어집니다.\n" + text)
            entry.update(status="failed", tries=entry["tries"] + 1, error=text[:300])
            total["failed"] += 1
            print(f"    실패: {text[:200]}")
        else:
            entry.update(status="done", title=info.get("title") or entry["title"],
                         uploaded=info.get("upload_date"), size=f"{info.get('width')}x{info.get('height')}",
                         selected=summary["selected"], review=summary["review"],
                         processed=datetime.now().isoformat(timespec="seconds"))
            entry.pop("error", None)
            total["done"] += 1
            total["selected"] += summary["selected"]
            total["review"] += summary["review"]
            print(f"    확정 {summary['selected']}장, 검수 {summary['review']}장, {summary['seconds']}초")
            if not args.keep_videos:
                path.unlink(missing_ok=True)
        save(folder, state)
    print(f"완료: 영상 {total['done']}편, 확정 {total['selected']}장, 검수 {total['review']}장, 실패 {total['failed']}편")


def count(text):
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError("0 이상이어야 합니다")
    return value


def main():
    sys.stdout.reconfigure(errors="replace")  # titles may hold emoji the console cannot show
    here = Path(__file__).resolve().parent
    # yt-dlp needs the deno that sits next to this Python to read YouTube pages.
    os.environ["PATH"] = str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("channels", nargs="*", help="channel address, @handle, or the address of one video")
    parser.add_argument("-o", "--out", type=Path, default=homes.YOUTUBE / "channels")
    parser.add_argument("--recent", type=count, default=RECENT, help="how many Shorts to take on the first run")
    parser.add_argument("--older", type=count, default=0, help="go this many Shorts further back")
    parser.add_argument("--keep-videos", action="store_true", help="do not delete the videos afterwards")
    parser.add_argument("--list-only", action="store_true", help="show what would be processed and stop")
    parser.add_argument("--models", type=Path, default=homes.MODELS)
    parser.add_argument("--videos", type=Path, default=homes.YOUTUBE / "downloads",
                        help="where videos are downloaded to; never point it at videos you want to keep")
    args = parser.parse_args()

    # A channel known only through single videos was never collected, so an update leaves it alone.
    states = [load(f.parent) for f in sorted(args.out.glob("*/channel.json"))]
    urls = " ".join(args.channels).split() or [s["url"] for s in states if not all(v.get("single") for v in s["videos"].values())]
    if not urls:
        parser.error("채널 주소를 넣어 주세요. 예: python collect.py https://www.youtube.com/@handle")
    args.videos.mkdir(parents=True, exist_ok=True)
    engine = None
    if not args.list_only:
        import frameforge
        models = frameforge.Models(args.models)
        if models.classifier is None:
            parser.error(f"분류 모델이 없습니다: {args.models}")
        engine = lambda path, out: frameforge.process(path, out, models)
    failed = False
    for url in urls:
        try:
            video_id = video_of(url)
            if video_id:
                collect_video(video_id, args, engine)
            else:
                collect(url, args, engine)
        except (Stop, yt_dlp.utils.DownloadError) as error:
            failed = True
            print(f"중단: {error}")
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n멈췄습니다. 다시 실행하면 남은 영상부터 이어집니다.")
        sys.exit(130)
