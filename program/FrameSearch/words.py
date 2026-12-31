"""Every word on the screen, in the language of the person.

As in FrameForge: the code holds the Korean text, words/<language>.json maps it to another language, and a text that
is missing there stays Korean. In a text {0}, {1} ... stand for what is put in, so a translation can move them around.

    python words.py      lists for every language what is missing or wrong
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORDS = HERE / "words"
LANGUAGES = {"en": "English", "ko": "한국어", "ja": "日本語", "es": "Español", "zh-Hans": "简体中文", "zh-Hant": "繁體中文"}
PLACE = HERE / "data"           # collect.py sets this to where the records are
now = {"language": None, "words": {}}


def use(code=None):
    """Changes the language for good; without `code` the one chosen before.

    With none chosen yet, an installed one starts in the language of its installer and nothing is written down, so that
    only a choice of the person is kept. Without an installer, one that already has records stays Korean and a new one
    starts in English.
    """
    settings = PLACE / "settings.json"
    try:
        kept = json.loads(settings.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        kept = {}
    if code is not None and code not in LANGUAGES:
        raise KeyError(code)
    chosen = code or kept.get("language")
    if chosen not in LANGUAGES:
        try:    # written by the installer
            installed = (HERE.parent / "installer" / "lang.txt").read_text(encoding="utf-8").strip()
        except (OSError, ValueError):
            installed = ""
        if installed in LANGUAGES:
            chosen, kept = installed, {**kept, "language": installed}   # as if kept: not written below
    if chosen not in LANGUAGES:
        chosen = "ko" if (PLACE / "snapshots").exists() or (PLACE / "names.json").exists() else "en"
    if chosen != kept.get("language"):      # written down at once: the first reading makes records
        try:
            PLACE.mkdir(parents=True, exist_ok=True)
            settings.write_text(json.dumps({**kept, "language": chosen}), encoding="utf-8")
        except OSError:
            if code:
                raise
    file = WORDS / f"{chosen}.json"
    now.update(language=chosen, words=json.loads(file.read_text(encoding="utf-8")) if file.exists() else {})


def t(text, *values):
    if now["language"] is None:
        use()
    text = now["words"].get(text) or text
    return text.format(*values) if values else text


def used():
    """Every text the program passes to t(), read from the code."""
    import ast
    import net
    found = [net.MESSAGE]   # run.py shows it when the certificate check fails
    for file in ("collect.py", "run.py"):
        for node in ast.walk(ast.parse((HERE / file).read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "t" and node.args:
                found += [c.value for c in ast.walk(node.args[0]) if isinstance(c, ast.Constant) and isinstance(c.value, str) and re.search("[가-힣]", c.value)]
        for node in ast.walk(ast.parse((HERE / file).read_text(encoding="utf-8"))):     # kept in Korean, translated when shown
            if isinstance(node, ast.Assign) and any(getattr(x, "attr", getattr(x, "id", "")) in ("failed", "ERROR_WINDOW") for x in node.targets):
                values = node.value.values if isinstance(node.value, ast.Dict) else [node.value]
                found += [c.value for v in values for c in ast.walk(v) if isinstance(c, ast.Constant) and isinstance(c.value, str) and re.search("[가-힣]", c.value)]
    script = re.sub(r"/\*.*?\*/", "", (HERE / "screens" / "app.js").read_text(encoding="utf-8"), flags=re.S)
    for match in re.finditer(r'(?<![\w.$])t(?:\("((?:[^"\\]|\\.)*)"|`((?:[^`\\$]|\\.|\$\{[^}]*\})*)`)', script):
        if match[1] is not None:
            found.append(json.loads(f'"{match[1]}"'))
        else:
            count = iter(range(20))
            found.append(re.sub(r"\$\{[^}]*\}", lambda _: "{%d}" % next(count), match[2]))
    page = (HERE / "screens" / "index.html").read_text(encoding="utf-8")
    found += re.findall(r'data-t>([^<]+)<', page) + re.findall(r'data-t-[a-z-]+="([^"]+)"', page)
    return list(dict.fromkeys(found))


if __name__ == "__main__":
    wanted, bad = used(), 0
    for code in LANGUAGES:
        if code == "ko":
            continue
        have = json.loads((WORDS / f"{code}.json").read_text(encoding="utf-8"))
        missing = [w for w in wanted if not have.get(w)]
        wrong = [w for w in wanted if have.get(w) and sorted(re.findall(r"\{\d+\}", w)) != sorted(re.findall(r"\{\d+\}", have[w]))]
        print(f"{code}: {len(wanted) - len(missing)}/{len(wanted)}", *(f"\n  missing: {w}" for w in missing), *(f"\n  blanks differ: {w}" for w in wrong), *(f"\n  unused: {w}" for w in have if w not in wanted))
        bad += len(missing) + len(wrong)
    sys.exit(1 if bad else 0)
