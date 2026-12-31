"""Fetches the pictures that danbooru finds for some tags, in a process of its own.

    python -m studio.booru <name>

artist.json holds the search: "booru": {"tags": [...], "order": "rank", "score" or "new", "days": 0 for all time, "nsfw": bool, "amount": pictures wanted in all, "without": [tags]}
    "seek": the keywords that are fetched now, if a later wish changed them; "tags" stay the name under which the card is found.
    With "days" there may be no tags: whatever came to the site in that time. Such a search has "day", the date it was made.
The pictures go into the folder of the artist as <number of the post>.<ending>, with the site's tags beside them as .txt.
artists/<name>/booru.json    {"posts": {picture: tags by kind, illustrators, rating}, "young": pictures left out, "all": nothing more was found}
Without "nsfw" it asks safebooru.donmai.us, the same site with only the pictures for every eye.

The site takes two tags at a time from visitors and an order counts as one, so the rarest is asked for and the rest is compared here.
Pictures of characters who are marked as children never come along with adult pictures. There is no switch for this.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import artists
import net
import safe
import train
from studio import VERSION
from studio.words import t
from tag import spaced

ENDINGS = ("jpg", "png", "webp")
ORDERS = ("rank", "score", "new")
DAYS = (0, 1, 3, 7)       # only what came to the site in so many days, 0 for all time
PAGE = 200                # posts per question
PAUSE = 0.5               # seconds between two pictures or questions
WAITS = (5, 20, 60)       # seconds before asking again after a refusal
MOST = 5000
RATED = {False: ["rating:g"], True: []}   # by whether adult pictures come along
YOUNG = re.compile(r"(.*[\W_])?(loli|lolicon|shota|shotacon|toddlercon)([\W_].*)?")   # left out of every search
CHILD = {"child", "female_child", "male_child", "toddler", "baby", "infant", "aged_down", "age_regression", "kindergarten_uniform",
         "elementary_school_student", "randoseru", "child_on_child"}          # left out unless the picture is for every eye
FIELDS = ("id,rating,score,file_ext,file_size,file_url,md5,is_deleted,is_banned,"
          "tag_string_artist,tag_string_character,tag_string_copyright,tag_string_general")


class Refused(ValueError):
    """Something the person should read as it is."""


class Missing(Refused):
    """The site has no such page or picture for us."""


def ask(address, waits=(), told=lambda text: None):
    """The open answer of the site; after a refusal once more after each of `waits`."""
    for wait in (*waits, None):
        try:
            return net.urlopen(urllib.request.Request(address, headers={"User-Agent": f"FrameForge/{VERSION}"}), timeout=30)
        except urllib.error.HTTPError as problem:
            if problem.code != 429 and problem.code < 500:
                raise Missing(t("단부루가 요청을 받아 주지 않았습니다 (오류 {0}).", problem.code))
            busy = problem.code == 429
        except net.Untrusted as problem:   # waiting does not help
            raise Refused(t(net.MESSAGE, problem.host, problem.reason))
        except (OSError, http.client.HTTPException):
            busy = False
        if wait is None:
            raise Refused(t("단부루가 잠시 쉬라고 합니다. 몇 분 뒤에 다시 해 주세요.") if busy else t("단부루에 연결하지 못했습니다. 인터넷 연결을 확인하고 다시 해 주세요."))
        told(t("단부루가 답하지 않아 {0}초 뒤에 다시 묻습니다.", wait))
        time.sleep(wait)


def question(path, nsfw=True, waits=(), told=lambda text: None, **query):
    host = "danbooru" if nsfw else "safebooru"
    with ask(f"https://{host}.donmai.us/{path}.json?" + urllib.parse.urlencode(query), waits, told) as reply:
        return json.load(reply)


# ---------------------------------------------------------------- for the field with the keywords

def suggest(text):
    """[{"tag", "count", "kind"}] for what was typed so far, also in Korean or Japanese where the site knows the name."""
    found = question("autocomplete", **{"search[query]": text.strip().replace(" ", "_"), "search[type]": "tag_query", "limit": 10})
    kinds = {1: "artist", 3: "copyright", 4: "character"}
    found = [{"tag": entry["value"], "count": entry.get("post_count") or 0, "kind": kinds.get(entry.get("category"), "general")}
            for entry in found if entry.get("type", "").startswith("tag") and not barred_word(entry["value"])]
    # a series often has the Korean name of its hero, and mostly the character is meant
    return found if text.isascii() else sorted(found, key=lambda entry: entry["kind"] != "character")


def named(text):
    """Text with commas or lines between the tags: {"tags": those of the site, "unknown": what is left of it, as it was typed}.
    Another spelling the site knows, such as a Korean name, becomes its tag."""
    typed = {re.sub(r"\s+", "_", part.replace("\\", "").strip().lower()): part.strip() for part in re.split(r"[,\n\r;、，]+", text) if part.strip()}
    names, there = list(typed), {}
    for at in range(0, len(names), 100):
        there |= {name: name for name in known(names[at:at + 100])}
    for name in [name for name in names if name not in there][:30]:
        same = [entry for entry in question("autocomplete", **{"search[query]": name, "search[type]": "tag_query", "limit": 10})
                if entry["type"] in ("tag-word", "tag-other-name") and (entry.get("antecedent") or "").lower() == name and entry.get("post_count")]   # not its guesses at typing mistakes
        if same:
            there[name] = min(same, key=lambda entry: entry.get("category") != 4)["value"]   # the character before the series
    return {"tags": list(dict.fromkeys(there[name] for name in names if name in there)), "unknown": [typed[name] for name in names if name not in there]}


def barred_word(tag):
    return bool(YOUNG.fullmatch(tag))


def known(tags):
    """{tag: how many pictures} of the tags that exist."""
    found = []
    for at in range(0, len(tags), 100):   # the site answers about a hundred at a time
        found += question("tags", **{"search[name_comma]": ",".join(tags[at:at + 100]), "only": "name,post_count", "limit": 100})
    return {entry["name"]: entry["post_count"] for entry in found if entry["post_count"]}


def characters(tags, but):
    """Which of these tags are characters other than `but`: two characters in one search find only pictures with both."""
    tags = [tag for tag in tags if tag != but]
    if not tags:
        return []
    try:
        there = question("tags", **{"search[name_comma]": ",".join(tags[:100]), "only": "name,category", "limit": 100})
    except Refused:
        return []
    return [entry["name"] for entry in there if entry["category"] == 4]


def costumes(keywords):
    """The tags for other clothes of the characters among the keywords, found by their names: "name_(costume)_(series)",
    "name_(costume)" and "name_(cosplay)". The most used come first."""
    keywords = [re.sub(r"\s+", "_", word.strip().lower()) for word in keywords if word.strip()]
    if not keywords:
        return []
    there = question("tags", **{"search[name_comma]": ",".join(keywords), "only": "name,category", "limit": 100})
    found = {}
    for name in [entry["name"] for entry in there if entry["category"] == 4]:
        split = re.fullmatch(r"(.+?)(_\([^()]*\))?", name)
        base, series = split[1], split[2] or ""
        for entry in question("tags", **{"search[name_matches]": base + "_(*)", "only": "name,post_count", "limit": 1000}):
            tag = entry["name"]
            cosplay = tag in (base + "_(cosplay)", name + "_(cosplay)")
            if entry["post_count"] and tag not in keywords and (cosplay or tag.endswith(series) and not tag.endswith("_(cosplay)")):
                found[tag] = entry["post_count"]
    return sorted(found, key=found.get, reverse=True)


def checked(tags, nsfw, days=0):
    """The tags as they may be searched for, the rarest first; with `days` there may be none."""
    tags = list(dict.fromkeys(re.sub(r"\s+", "_", str(tag).strip().lower()) for tag in tags if str(tag).strip()))
    if not tags and days:
        return []
    if not tags:
        raise Refused(t("찾을 키워드를 넣거나 기간을 골라 주세요."))
    if any(barred_word(tag) or nsfw and tag in CHILD for tag in tags):
        raise Refused(t("어린 캐릭터를 뜻하는 태그로는 찾을 수 없습니다."))
    counts = known(tags)
    for tag in tags:
        if tag not in counts:
            raise Refused(t("단부루에 \"{0}\" 태그가 없습니다. 목록에 나오는 태그에서 골라 주세요.", tag))
    return sorted(tags, key=counts.get)


def unwanted(without, tags):
    """The tags that the person wants left out."""
    without = [tag for tag in dict.fromkeys(re.sub(r"\s+", "_", str(tag).strip().lower()) for tag in without) if tag]
    if not set(without).isdisjoint(tags):
        raise Refused(t("찾는 키워드를 뺄 태그에도 넣으셨습니다. 둘 중 하나만 남겨 주세요."))
    counts = known(without) if without else {}
    for tag in without:
        if tag not in counts:
            raise Refused(t("단부루에 \"{0}\" 태그가 없습니다. 목록에 나오는 태그에서 골라 주세요.", tag))
    return without


def count(tags, nsfw, days=0):
    """About how many pictures there are; with more than two tags it is an upper limit."""
    tags = checked(tags, nsfw, days)
    found = question("counts/posts", nsfw, tags=" ".join([*tags[:2], *since(days), *RATED[nsfw], "filetype:" + ",".join(ENDINGS)]))
    return {"count": found["counts"]["posts"], "most": len(tags) > 2}


# ---------------------------------------------------------------- fetching

def since(days):
    return [f"age:<{days}d"] if days else []


def searches(tags, order, days=0):
    """What to ask for, one after the other. Few pictures are popular at the moment, so the best of the last year and then
    of all time follow them, or the best of the wanted `days`. Without an order the site shows the newest first."""
    first = [*tags[:1], *since(days)]
    if order == "new":
        return [first]
    if order == "score":
        return [[*first, "order:score"]]
    return [[*first, "order:rank"], *([] if days else [[*first, "age:<1y", "order:score"]]), [*first, "order:score"]]


def fits(post, tags, nsfw, without=()):
    """"yes", "young" for one that is left out because of the character, or None."""
    general = post["tag_string_general"].split()
    every = {*general, *post["tag_string_artist"].split(), *post["tag_string_character"].split(), *post["tag_string_copyright"].split()}
    address = urllib.parse.urlsplit(post.get("file_url") or "")
    if (not every.issuperset(tags) or not every.isdisjoint(without) or post["file_ext"] not in ENDINGS or post["is_deleted"] or post["is_banned"] or not nsfw and post["rating"] != "g"
            or address.scheme != "https" or not (address.hostname or "").endswith(".donmai.us")):
        return None
    return "young" if any(map(barred_word, general)) or post["rating"] != "g" and not CHILD.isdisjoint(general) else "yes"


def about(post):
    words = lambda group: [spaced(tag) for tag in post["tag_string_" + group].split()]
    # without a rating from anyone it counts as the strongest
    return {"id": post["id"], "rating": post["rating"] or "e", "score": post["score"], **{group: words(group) for group in ("artist", "character", "copyright", "general")}}


def same(path, md5):
    return path.exists() and hashlib.md5(path.read_bytes()).hexdigest() == md5


def download(post, path, told):
    """The picture as it was uploaded; a broken transfer is tried once more."""
    if same(path, post["md5"]):
        return True
    part = path.with_name(path.name + ".part")
    for _ in range(2):
        time.sleep(PAUSE)
        try:
            with ask(post["file_url"], WAITS, told) as reply, open(part, "wb") as file:
                while block := reply.read(1 << 20):
                    file.write(block)
        except (http.client.HTTPException, TimeoutError, ConnectionError):
            continue
        except Missing:  # this one picture is not given out; the others are
            break
        if same(part, post["md5"]):
            os.replace(part, path)
            return True
    part.unlink(missing_ok=True)
    return False


def fetch(name):
    folder = artists.SETS / name
    wanted = train.read_json(folder / "artist.json")["booru"]
    target, record = Path(train.read_json(folder / "set.json")["source"]), folder / "booru.json"
    before = train.read_json(record) or {}
    posts, young, failed = before.get("posts", {}), set(before.get("young", [])), 0
    have = {entry["id"] for entry in posts.values()}
    target.mkdir(parents=True, exist_ok=True)
    told = lambda text: print(text, flush=True)

    def save(**more):
        safe.write(record, json.dumps({"posts": posts, "young": sorted(young), **more}, ensure_ascii=False, separators=(",", ":")))

    def step():
        artists.say(done=len(posts), total=max(wanted["amount"], len(posts)), failed=failed)

    def run():
        nonlocal failed
        sought = wanted.get("seek", wanted["tags"])
        for tags in searches(sought, wanted["order"], wanted.get("days", 0)):
            for page in range(1, 1001):
                told(t("목록 {0}쪽을 살펴보는 중입니다.", page))
                time.sleep(PAUSE)
                found = question("posts", wanted["nsfw"], WAITS, told, tags=" ".join([*tags, *RATED[wanted["nsfw"]], "filetype:" + ",".join(ENDINGS)]), limit=PAGE, page=page, only=FIELDS)
                for post in found:
                    if len(posts) >= wanted["amount"]:
                        return False
                    answer = post["id"] not in have and fits(post, sought, wanted["nsfw"], wanted.get("without", []))
                    if answer == "young":
                        young.add(post["id"])
                    if answer != "yes":
                        continue
                    have.add(post["id"])
                    told(t("그림을 받는 중입니다."))
                    key = f"{int(post['id'])}.{post['file_ext']}"
                    if download(post, target / key, told):
                        posts[key] = about(post)
                        words = [tag for group in ("character", "copyright", "general") for tag in posts[key][group]]
                        (target / key).with_suffix(".txt").write_text(", ".join(words), encoding="utf-8")
                    else:
                        failed += 1
                    step()
                    save()  # each time: stopping ends this process at once, and a picture without its record has no illustrator
                if len(found) < PAGE:
                    break
        return True

    step()
    over = False
    try:
        over = len(posts) < wanted["amount"] and run()
    finally:
        save(all=over)


if __name__ == "__main__":
    try:
        fetch(sys.argv[1])
    except Refused as problem:
        print(problem, flush=True)
        sys.exit(1)
