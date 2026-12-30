"""Reads the most drawn characters of a period from Danbooru and Pixiv. No login, no keys, one request at a time."""
from __future__ import annotations

import json
import math
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import words
from words import t

HERE = Path(__file__).resolve().parent
TOP = HERE.parent.parent  # the folder of FrameForge.exe, when the code is in app\
SPLIT = HERE.parent.name == "app" and (TOP / "data").is_dir()
DATA = Path(os.environ.get("FRAMESEARCH_DATA") or (TOP / "data" / "framesearch" if SPLIT else HERE / "data"))
words.PLACE = DATA
AGENT = "FrameSearch/0.1"
DANBOORU = "https://danbooru.donmai.us"
SHOWN = 100                     # characters on the list
PIXIV_AGE = 20 * 3600           # the ranking is asked for at most about once a day
RATINGS = {"all": "", "safe": " rating:g"}    # NSFW included, or all-ages only (what Safebooru shows)
COUNTED = 1000                  # pictures in which the characters are counted
FORMAT = 2                      # an older reading is read again
HOUR, DAY = 3600, 86400
# age: danbooru's search; pixiv: the ranking with this span (none for three days or all time);
# stale: after this long a reading is read again; back: the earlier reading to compare with; apart: at least this much older
PERIODS = {
    "d1":  {"name": "1일",   "age": "1d",  "pixiv": "daily",   "stale": 6 * HOUR,  "back": DAY,      "apart": 20 * HOUR},
    "d3":  {"name": "3일",   "age": "3d",  "pixiv": None,      "stale": 12 * HOUR, "back": 3 * DAY,  "apart": 2 * DAY},
    "w1":  {"name": "일주일", "age": "1w",  "pixiv": "weekly",  "stale": 20 * HOUR, "back": 7 * DAY,  "apart": 20 * HOUR},
    "m1":  {"name": "한 달",  "age": "1mo", "pixiv": "monthly", "stale": 3 * DAY,   "back": 30 * DAY, "apart": 7 * DAY},
    "all": {"name": "전체",   "age": None,  "pixiv": None,      "stale": 7 * DAY,   "back": None,     "apart": None},
}
last = {}
paced = threading.Lock()


def read(path, other=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return other


def write(path, what):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_text(json.dumps(what, ensure_ascii=False), encoding="utf-8")
    os.replace(part, path)


def fetch(address, gap=1.0, data=None):
    """One answer as JSON, politely: a pause between requests to the same site and a few tries."""
    host = urllib.parse.urlsplit(address).hostname
    for attempt in range(4):
        with paced:
            time.sleep(max(0, last.get(host, 0) + gap - time.monotonic()))
            last[host] = time.monotonic()
        headers = {"User-Agent": AGENT}
        if data is not None:
            headers.update({"Content-Type": "application/json", "X-HTTP-Method-Override": "GET"})
        try:
            body = None if data is None else json.dumps(data).encode()
            with urllib.request.urlopen(urllib.request.Request(address, body, headers, method="POST" if body else "GET"), timeout=30) as reply:
                return json.load(reply)
        except urllib.error.HTTPError as problem:
            if problem.code not in (429, 500, 502, 503) or attempt == 3:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == 3:
                raise
        time.sleep(5 * (attempt + 1))


def danbooru(path, **query):
    return fetch(f"{DANBOORU}/{path}.json?{urllib.parse.urlencode(query)}")


def chunks(items, size):
    for at in range(0, len(items), size):
        yield items[at:at + size]


def tag_info(names):
    """{name: {category, count}} for tags that exist."""
    found = {}
    for part in chunks([n for n in names if "," not in n], 80):
        for tag in danbooru("tags", **{"search[name_comma]": ",".join(part), "limit": 200, "only": "name,category,post_count"}):
            found[tag["name"]] = {"category": tag["category"], "count": tag["post_count"]}
    return found


def bases(names):
    """A costume tag implies the character: {costume: character}."""
    parent = {}
    for part in chunks([n for n in names if "," not in n], 80):
        for link in danbooru("tag_implications", **{"search[antecedent_name_comma]": ",".join(part), "search[status]": "active", "limit": 500, "only": "antecedent_name,consequent_name"}):
            parent[link["antecedent_name"]] = link["consequent_name"]
    return parent


def root(name, parent):
    seen = set()
    while name in parent and name not in seen:
        seen.add(name)
        name = parent[name]
    return name


def small_picture(post):
    for variant in (post.get("media_asset") or {}).get("variants") or []:
        if variant.get("type") == "720x720":
            return variant["url"]
    return post.get("preview_file_url")


# The order of Danbooru's pictures, all in one place (tested in knowledge/단부루_인기합산식.md).
#   1일: Danbooru's own order:rank, which only reaches about two days back.
#   3일, 일주일, 한 달: value = score x 0.5 ^ (days since upload / days of the period).
#   전체: how many pictures of the character Danbooru holds.
HALF_LIFE = {"d3": 3, "w1": 7, "m1": 30}    # days after which a score counts half
PER_ARTIST = 3                              # of one artist's pictures of a character, this many are counted
MOST_PAGES = 30


def value(post, period, now):
    """log2 of the value: the same order, and simple to compare."""
    days = (now - datetime.fromisoformat(post["created_at"]).timestamp()) / DAY
    return math.log2(post["score"]) - days / HALF_LIFE[period]


def kind(period):
    return "rank" if period == "d1" else "hot" if period in HALF_LIFE else "total"


def basis(period):
    """In a few words, and in full."""
    cap = " " + t("한 작가가 같은 캐릭터를 여러 장 올려도 {0}장까지만 셉니다.", PER_ARTIST)
    if kind(period) == "rank":
        return {"short": t("단부루 인기순(업로드 시각 + 점수)"),
                "long": t("단부루가 직접 매기는 인기순(order:rank)으로 최근 하루의 그림을 늘어놓고 위에서 {0}장을 셉니다. 업로드 시각과 점수를 함께 보는 순서이고, 최근 이틀까지만 있어서 1일에만 씁니다.", f"{COUNTED:,}") + cap}
    if kind(period) == "total":
        return {"short": t("캐릭터별 총 장수"), "long": t("단부루에 올라와 있는 그 캐릭터의 그림이 모두 몇 장인지로 셉니다. 점수는 보지 않습니다.")}
    return {"short": t("업로드 시각 + 점수 합산"),
            "long": t("그림마다 '점수 × 0.5의 (올린 지 지난 일수 ÷ {0})제곱'을 셈해 큰 순서로 {1}장을 셉니다. {0}일 전에 올라온 그림은 점수가 절반으로 셈해집니다. 점수가 0 이하이거나 지워진 그림은 뺍니다.", HALF_LIFE[period], f"{COUNTED:,}") + cap}


def small_picture_list(post):
    return {"thumb": small_picture(post), "post": post["id"]}


def thumbnails(name):
    """General-rated pictures of the character alone, from any time; with others only when there is none."""
    found = []
    for tags in (f"{name} solo rating:g", f"{name} rating:g"):
        for post in danbooru("posts", tags=tags, limit=10, only="id,preview_file_url,media_asset,tag_string_copyright"):
            if small_picture(post):
                found.append({**small_picture_list(post), "alone": " solo " in tags,
                              "works": [w for w in post.get("tag_string_copyright", "").split() if not w.startswith("comiket")][:2]})
        if found:
            break
    return found


def dress(rows, candidates, kept, told):
    """One picture per row, in rank order: the character alone, and no picture twice while there is another.

    1. a picture of this period with nobody else  2. one of any time with nobody else  3. a shared one  4. a repeat
    """
    used = set()
    for n, row in enumerate(rows, 1):
        here = candidates.get(row["tag"], [])
        pick = next((c for c in here if c["alone"] and c["post"] not in used), None)
        if not pick:
            if time.time() - kept.get(row["tag"], {}).get("at", 0) > 14 * DAY or "list" not in kept[row["tag"]]:
                told(t("전체이용가 썸네일을 찾는 중입니다 ({0}/{1})", n, len(rows)))
                kept[row["tag"]] = {"at": time.time(), "list": thumbnails(row["tag"])}
            older = kept[row["tag"]]["list"]
            free = lambda items, alone: next((c for c in items if c["alone"] == alone and c["post"] not in used), None)
            pick = free(older, True) or free(here, False) or free(older, False) or next(iter(here + older), None)
        if pick:
            used.add(pick["post"])
            row.update(thumb=pick["thumb"], post=pick["post"])


def picture(address):
    """A thumbnail from Danbooru's or Pixiv's picture server, kept on disk. Answers (bytes, type)."""
    danbooru_one = re.fullmatch(r"https://cdn\.donmai\.us/(180x180|360x360|720x720)/[0-9a-f]{2}/[0-9a-f]{2}/([0-9a-f]{32}\.(jpg|webp|png))", address)
    pixiv_one = re.fullmatch(r"https://i\.pximg\.net/(?:c/[0-9a-z_]+/)?(?:img-master|custom-thumb)/img/(?:\d+/){6}(\d+(?:-[0-9a-f]{32})?(?:_p\d+)?_(?:master|custom|square)1200\.(jpg|png))", address)
    if danbooru_one:
        name, suffix, headers = f"{danbooru_one[1]}_{danbooru_one[2]}", danbooru_one[3], {"User-Agent": AGENT}
    elif pixiv_one:       # Pixiv's picture server answers only to a request that names Pixiv as where it comes from
        name, suffix, headers = f"pixiv_{pixiv_one[1]}", pixiv_one[2], {"User-Agent": AGENT, "Referer": "https://www.pixiv.net/"}
    else:
        raise ValueError("not a thumbnail")
    file = DATA / "thumbs" / name
    if not file.is_file():
        with urllib.request.urlopen(urllib.request.Request(address, headers=headers), timeout=30) as reply:
            body = reply.read(3_000_000)
        file.parent.mkdir(parents=True, exist_ok=True)
        part = file.with_name(f"{file.name}.{threading.get_ident()}.part")
        part.write_bytes(body)
        os.replace(part, file)
    return file.read_bytes(), "image/jpeg" if suffix == "jpg" else f"image/{suffix}"


def best_of_period(period, rating, told):
    """The pictures with the highest value. Read by score, until no further page could hold one."""
    posts, seen, now, label = [], set(), time.time(), t(PERIODS[period]["name"])
    ranked = kind(period) == "rank"
    order = "order:rank" if ranked else "order:score"
    for page in range(1, COUNTED // 200 + 1 if ranked else MOST_PAGES + 1):
        told(t("단부루에서 {0} 그림을 읽는 중입니다 ({1}쪽)", label, page))
        batch = danbooru("posts", tags=f"age:<{PERIODS[period]['age']} {order}{RATINGS[rating]}", limit=200, page=page,
                         only="id,rating,score,created_at,is_deleted,is_banned,tag_string_artist,tag_string_character,tag_string_copyright,tag_string_general,preview_file_url,media_asset")
        fresh = [p for p in batch if p["id"] not in seen]
        seen.update(p["id"] for p in batch)
        posts += [p for p in fresh if not p.get("is_deleted") and not p.get("is_banned") and p["score"] > 0]
        if len(batch) < 200:
            break
        if not ranked and len(posts) >= COUNTED:
            posts.sort(key=lambda p: value(p, period, now), reverse=True)
            last = min(p["score"] for p in batch)     # nothing further on scores higher than this
            if last <= 0 or math.log2(last) < value(posts[COUNTED - 1], period, now):
                break
    if not ranked:
        posts.sort(key=lambda p: value(p, period, now), reverse=True)
    return posts[:COUNTED]


def top_of_danbooru(period, rating, told):
    """The top pictures of the period, counted by character."""
    posts = best_of_period(period, rating, told)
    told(t("옷 태그를 캐릭터로 묶는 중입니다"))
    every = sorted({c for p in posts for c in p["tag_string_character"].split()})
    parent = bases(every)
    count, score, pictures, works, drawn = Counter(), Counter(), {}, {}, Counter()
    for post in posts:
        here = {root(c, parent) for c in post["tag_string_character"].split()}
        for name in here:
            artist = post.get("tag_string_artist") or f"#{post['id']}"     # unknown artists are not lumped together
            drawn[name, artist] += 1
            if drawn[name, artist] <= PER_ARTIST:
                count[name] += 1
                score[name] += post["score"]
            works.setdefault(name, Counter()).update(w for w in post["tag_string_copyright"].split() if not w.startswith("comiket"))
            general = set(post.get("tag_string_general", "").split())
            if post["rating"] == "g" and small_picture(post) and "no_humans" not in general:
                # one person, alone, not a comic page or an animal
                rank = (len(here) == 1, "solo" in general, not general & {"comic", "4koma", "multiple_views", "chibi"}, post["score"])
                pictures.setdefault(name, []).append((rank, {**small_picture_list(post), "alone": len(here) == 1}))
    candidates = {n: [c for _, c in sorted(v, key=lambda x: x[0], reverse=True)] for n, v in pictures.items()}
    order = sorted(count, key=lambda n: (-count[n], -score[n], n))
    rows = [{"tag": n, "count": count[n], "score": score[n], "works": [w for w, _ in works[n].most_common(2)]} for n in order]
    return len(posts), rows, candidates


def all_time(rating, told):
    """All time is ranked by how many pictures of the character Danbooru holds, not by a score sample."""
    told(t("단부루의 캐릭터별 총 장수를 읽는 중입니다"))
    tags = danbooru("tags", **{"search[category]": 4, "search[order]": "count", "limit": 200, "only": "name,post_count"})
    parent = bases([t["name"] for t in tags])      # a costume's pictures are counted in the character's too
    rows = [{"tag": t["name"], "count": t["post_count"], "works": []} for t in tags if t["name"] not in parent]
    if rating == "safe":      # the site keeps no list by all-ages count: count the first 150 one by one
        cache = DATA / "counts.json"
        kept = read(cache, {})
        rows = rows[:150]
        for n, row in enumerate(rows, 1):
            if time.time() - kept.get(row["tag"], {}).get("at", 0) > 7 * DAY:
                told(t("전체이용가 장수를 세는 중입니다 ({0}/{1})", n, len(rows)))
                kept[row["tag"]] = {"at": time.time(), "safe": danbooru("counts/posts", tags=f"{row['tag']} rating:g")["counts"]["posts"]}
                if not n % 20:
                    write(cache, kept)
            row["count"] = kept[row["tag"]]["safe"]
        write(cache, kept)
        rows.sort(key=lambda r: -r["count"])
    return rows


def pixiv_ranking(mode, told):
    cache = DATA / ("pixiv.json" if mode == "weekly" else f"pixiv_{mode}.json")
    kept = read(cache)
    if kept and time.time() - kept["at"] < PIXIV_AGE and "url" in kept["works"][0]:
        return kept
    works = []
    for page in range(1, 11):
        told(t("픽시브 랭킹을 읽는 중입니다 ({0}/{1})", page, 10))
        try:
            reply = fetch(f"https://www.pixiv.net/ranking.php?mode={mode}&content=illust&format=json&p={page}", gap=1.5)
        except urllib.error.HTTPError as problem:
            if problem.code == 404 and works:
                break
            raise
        works += [{"id": w["illust_id"], "rank": w["rank"], "tags": w["tags"], "user": w["user_id"], "url": w["url"]} for w in reply.get("contents", [])]
        if not reply.get("next"):
            break
    if not works:
        raise ValueError(t("픽시브 랭킹이 비어 있습니다"))
    kept = {"at": time.time(), "works": works}
    write(cache, kept)
    return kept


def usable(tag):
    return not re.search(r"\d+users入り$|^R-?18", tag)


def bare(tag):
    """A first name alone ("Anna", "ナズナ") often belongs to several characters."""
    return bool(re.fullmatch(r"[A-Za-z]+|[\u30a0-\u30ff]{1,4}", tag))


def match(works, told, seen_in):
    """Pixiv tags to Danbooru characters through the other names on Danbooru's wiki.

    A tag counts only when exactly one existing Danbooru tag lists it and that tag is a character.
    A bare first name counts only when the same work also names that character's series.
    """
    cache = DATA / "names.json"
    known = read(cache, {})       # pixiv tag -> {"at", "titles": [...]}
    fresh = time.time() - 14 * 86400
    wanted = sorted({t for w in works for t in w["tags"] if usable(t) and known.get(t, {}).get("at", 0) < fresh})
    groups = list(chunks(wanted, 100))
    for n, part in enumerate(groups, 1):
        told(t("픽시브 일본어 태그를 단부루 이름과 맞추는 중입니다 ({0}/{1})", n, len(groups)))
        asked = {t.lower().replace(" ", "_"): t for t in part}
        hits = {t: [] for t in part}
        for page in range(1, 6):
            pages = fetch(f"{DANBOORU}/wiki_pages.json", data={"search": {"other_names_include_any_lower_array": list(asked), "is_deleted": "false"}, "limit": 200, "page": page, "only": "title,other_names"})
            for wiki in pages:
                for other in wiki["other_names"]:
                    if (tag := asked.get(other.lower())) is not None:
                        hits[tag].append(wiki["title"])
            if len(pages) < 200:
                break
        known.update({t: {"at": time.time(), "titles": sorted(set(v))} for t, v in hits.items()})
    write(cache, known)
    told(t("이름이 캐릭터인지 확인하는 중입니다"))
    titles = sorted({x for v in known.values() for x in v["titles"]})
    info = tag_info(titles)
    parent = bases([n for n, i in info.items() if i["category"] == 4])
    meaning = {}
    for tag, entry in known.items():
        alive = [x for x in entry["titles"] if info.get(x, {}).get("count")]
        roots = {root(x, parent) for x in alive}
        if len(roots) == 1:
            name = roots.pop()
            category = info.get(name, info.get(alive[0]))["category"]
            meaning[tag] = (name, category)
    copyrights = {n for n, c in meaning.values() if c == 3}
    found, loose, matched, shows = {}, Counter(), 0, {}
    for work in works:
        series = {n for t in work["tags"] for n, c in [meaning.get(t, ("", 0))] if c == 3}
        here = {}
        for word in work["tags"]:
            name, category = meaning.get(word, ("", None))
            if category == 4:
                suffix = re.search(r"_\(([^()]+)\)$", name)
                suffix = suffix[1] if suffix else None
                homes = set(seen_in.get(name, ())) | ({suffix} if suffix else set())
                agrees = any(s.startswith(h) or h.startswith(s) for s in series for h in homes)
                if bare(word) and not agrees:
                    continue
                if suffix in copyrights and series and not agrees:     # another series than the one the work names
                    continue
                here.setdefault(name, word)
            elif category is None and usable(word):
                loose[word] += 1
        matched += bool(here)
        for name in here:
            shows.setdefault(name, []).append((len(here) > 1, work["rank"], work["id"], work["url"]))
        for name, tag in here.items():
            entry = found.setdefault(name, {"tag": name, "works": 0, "best": work["rank"], "seen": Counter(), "artists": set()})
            entry["works"] += 1
            entry["artists"].add(work["user"])
            entry["best"] = min(entry["best"], work["rank"])
            entry["seen"][tag] += 1
    # by how many artists drew the character: one artist posting thirty pictures is one
    rows = sorted(found.values(), key=lambda e: (-len(e["artists"]), e["best"]))
    used = set()
    for row in rows:
        row["artists"] = len(row["artists"])
        works_of = sorted(shows[row["tag"]])
        free = next((w for w in works_of if w[2] not in used), None)
        if free:      # when every work of theirs stands on another card, the Danbooru picture is used instead
            _, _, row["art"], row["art_thumb"] = free
            used.add(row["art"])
        row["seen"] = [t for t, _ in row["seen"].most_common(3)]
    return rows, [[t, n] for t, n in loose.most_common(40) if n > 1], matched


def folder(period, rating):
    place = DATA / "snapshots" if period == "w1" else DATA / "snapshots" / period     # the week's were there first
    return place if rating == "all" else place / rating


def snapshots(period, rating):
    return sorted(folder(period, rating).glob("*.json"))


def collect(period, rating, told):
    """One reading of a period, kept as a snapshot. A Pixiv failure does not lose the Danbooru half."""
    span = PERIODS[period]
    if span["age"]:
        posts, rows, candidates = top_of_danbooru(period, rating, told)
    else:
        posts, rows, candidates = None, all_time(rating, told), {}
    pixiv = {"rows": [], "unmatched": [], "works": 0, "matched": 0, "error": "", "at": None}
    if span["pixiv"] and rating == "all":
        try:
            ranking = pixiv_ranking(span["pixiv"], told)
            pixiv["rows"], pixiv["unmatched"], pixiv["matched"] = match(ranking["works"], told, {r["tag"]: r["works"] for r in rows})
            pixiv.update(works=len(ranking["works"]), at=ranking["at"])
        except Exception as problem:
            pixiv["error"] = f"{type(problem).__name__}: {problem}"
    top, side = rows[:SHOWN], pixiv["rows"][:SHOWN]
    told(t("총 장수를 읽는 중입니다"))
    info = tag_info([r["tag"] for r in top + side])
    for row in top + side:
        row["total"] = info.get(row["tag"], {}).get("count")
    kept = read(DATA / "thumbs.json", {})
    dress(top, candidates, kept, told)
    dress(side, candidates, kept, told)     # stands in if Pixiv's own picture does not load
    write(DATA / "thumbs.json", kept)
    if not span["age"]:
        for row in top:
            row["works"] = next((c["works"] for c in kept.get(row["tag"], {}).get("list", [])), [])
    now = datetime.now(timezone.utc)
    shot = {"format": FORMAT, "kind": kind(period), "period": period, "rating": rating, "at": now.timestamp(), "posts": posts, "rows": top,
            "all": {r["tag"]: r["count"] for r in rows}, "pixiv": pixiv}
    write(folder(period, rating) / f"{now:%Y%m%d_%H%M%S}.json", shot)
    return shot


def view(period, rating):
    """The newest reading of the period, each character compared to an earlier one made the same way."""
    span = PERIODS[period]
    files = snapshots(period, rating)
    newest = read(files[-1]) if files else None
    if not newest:
        return {"shot": None, "stale": True, "basis": basis(period)}
    stale = newest.get("format") != FORMAT or time.time() - newest["at"] > span["stale"]
    for row in newest["rows"]:
        row.setdefault("count", row.get("week"))     # a reading made before there were periods
    before = None
    if span["back"]:
        older = [s for s in (read(f) for f in files[:-1]) if s and s.get("kind") == newest.get("kind") and newest["at"] - s["at"] >= span["apart"]]
        before = min(older, key=lambda s: abs(newest["at"] - s["at"] - span["back"]), default=None)
    if before:
        ranks = {t: n for n, t in enumerate(sorted(before["all"], key=lambda t: -before["all"][t]), 1)}
        for row in newest["rows"]:
            row["before"] = before["all"].get(row["tag"], 0)
            row["before_rank"] = ranks.get(row["tag"])
    pixiv = {r["tag"]: r["works"] for r in newest["pixiv"]["rows"]}
    for row in newest["rows"]:
        row["pixiv"] = pixiv.get(row["tag"], 0)
    newest.pop("all")
    return {"shot": newest, "before": before and before["at"], "stale": stale, "basis": basis(period)}


def more(name, period, rating):
    """Asked only when the person opens a character: the period's uploads and how many came from x.com."""
    if not re.fullmatch(r"[^\s,]{1,150}", name) or ":" == name[0]:
        raise ValueError("bad tag")
    age = PERIODS[period]["age"]
    if not age:                   # counting all time for a big character is too heavy for the site
        return {}
    cache = DATA / "more.json"
    kept = read(cache, {})
    key = f"{period} {name}" + ("" if rating == "all" else f" {rating}")
    if time.time() - kept.get(key, {}).get("at", 0) > min(PIXIV_AGE, PERIODS[period]["stale"]):
        count = lambda tags: danbooru("counts/posts", tags=tags + RATINGS[rating])["counts"]["posts"]
        kept[key] = {"at": time.time(), "up": count(f"{name} age:<{age}"), "x": count(f"{name} source:*x.com* age:<{age}")}
        write(cache, kept)
    return kept[key]
