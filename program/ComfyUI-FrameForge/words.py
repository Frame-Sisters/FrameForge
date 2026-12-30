"""Every word Frame Brush shows, in the language of the person.

As in FrameForge and Frame Search: the code holds the Korean text, web/words/<language>.json maps it to another
language. In a text {0}, {1} ... stand for what is put in, so a translation can move them around. Korean is what is
in the code, so it needs no file. The page (web/i18n.js) and the nodes read the same files.

The language is ComfyUI's own setting when it is one of the six, otherwise English. A file language.txt beside this
one (holding a code such as ko) wins over the setting; the public copy has no such file.

    python words.py      lists for every language what is missing or wrong, and Korean text that no one translates
"""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORDS = HERE / "web" / "words"
CHOSEN = HERE / "language.txt"
LANGUAGES = "en", "ko", "ja", "es", "zh-Hans", "zh-Hant"
now = {"language": None, "words": {}}

# Kept in Korean inside saved workflows and pictures, so they are translated where they are shown (web/i18n.js).
STORED = "전체", "새 칸", "퀄리티", "캐릭터", "의상", "포즈와 배경", "기본", "자연어 (한글 번역)", "승인본", "후보"


def match(code):
    """ComfyUI's code as one of the six; English when it is none of them."""
    code = str(code or "")
    low = code.lower()
    if low.startswith("zh"):
        return "zh-Hant" if any(x in low for x in ("tw", "hk", "mo", "hant")) else "zh-Hans"
    short = low.split("-")[0]
    return short if short in LANGUAGES else "en"


def use(code=None):
    """Takes the language of the page, unless language.txt says otherwise."""
    try:
        forced = CHOSEN.read_text(encoding="utf-8-sig").strip()
    except OSError:
        forced = ""
    chosen = forced if forced in LANGUAGES else match(code)
    if chosen != now["language"]:
        file = WORDS / f"{chosen}.json"
        now.update(language=chosen, words=json.loads(file.read_text(encoding="utf-8")) if chosen != "ko" else {})
    return chosen


def t(text, *values):
    if now["language"] is None:
        use()
    text = now["words"].get(text) or text
    for i, value in enumerate(values):
        text = text.replace("{%d}" % i, str(value))
    return text


# ---------- the check ----------

KOREAN = re.compile("[가-힣ㄱ-ㅎㅏ-ㅣ]")


def strings_of_js(code):
    """(text, line, inside t(...)) of every string in the code; comments and regular expressions are skipped."""
    found, i, n, last = [], 0, len(code), ""
    stack = []  # open braces of the template literals that are being read
    def template(i):
        start, text, blanks = i, [], 0
        while i < n:
            if code[i] == "\\":
                text.append(code[i:i + 2])
                i += 2
            elif code[i] == "`":
                return "".join(text), i + 1, False
            elif code.startswith("${", i):
                return "".join(text), i + 2, True
            else:
                text.append(code[i])
                i += 1
        return "".join(text), i, False
    def add(text, at):
        before = code[:at].rstrip()
        found.append((text, code.count("\n", 0, at) + 1, bool(re.search(r"(?<![\w.$])t\($", before))))
    while i < n:
        c = code[i]
        if code.startswith("//", i):
            i = code.find("\n", i) % (n + 1)
        elif code.startswith("/*", i):
            i = code.find("*/", i) + 2
        elif c in "\"'":
            j = i + 1
            while code[j] != c:
                j += 2 if code[j] == "\\" else 1
            add(code[i + 1:j], i)
            i, last = j + 1, '"'
        elif c == "`":
            at = i
            text, i, more = template(i + 1)
            add(text, at)
            if more:
                stack.append(0)
            last = "(" if more else '"'
        elif c == "/" and (last == "" or last in "(,=:[!&|?{};+-*<>~^%" or re.search(r"\b(return|typeof|case|of|in)\s*$", code[max(0, i - 12):i])):
            j, group = i + 1, False
            while code[j] != "/" or group:
                if code[j] == "\\":
                    j += 1
                elif code[j] == "[":
                    group = True
                elif code[j] == "]":
                    group = False
                j += 1
            i, last = j + 1, '"'
        elif c == "}" and stack and stack[-1] == 0:
            stack.pop()
            at = i
            text, i, more = template(i + 1)
            add(text, at)
            if more:
                stack.append(0)
            last = "(" if more else '"'
        else:
            if c == "{" and stack:
                stack[-1] += 1
            elif c == "}" and stack:
                stack[-1] -= 1
            if not c.isspace():
                last = c
            i += 1
    return found


def strings_of_python(code):
    tree = ast.parse(code)
    wrapped, skipped, found = set(), set(), []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "t" and node.args:
            wrapped.add(id(node.args[0]))
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and ast.get_docstring(node):
            skipped.add(id(node.body[0].value))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skipped:
            found.append((node.value, node.lineno, id(node) in wrapped))
    return found


# Korean that is meant to stay: what the translating model is told, and patterns that read the names of prompt boxes.
def meant(file, text):
    if file == "nodes.py":  # the names of the plugs, saved in workflows, and of the folder the saved blueprints are in
        return text in ("긍정", "부정", "XY로", "FrameForge_청사진")
    return file == "web/korean.js" and text.startswith("You translate Korean scene notes")


def used():
    """(every text the program passes to t() plus the stored names, Korean text outside t())."""
    wanted, loose = list(STORED), []
    for path in [HERE / "nodes.py", *sorted((HERE / "web").glob("*.js"))]:
        file = path.relative_to(HERE).as_posix()
        code = path.read_text(encoding="utf-8")
        for text, line, inside in (strings_of_python if path.suffix == ".py" else strings_of_js)(code):
            if path.suffix != ".py" and "\\" in text:
                text = json.loads('"' + text.replace("\\'", "'").replace('\\`', "`").replace('"', '\\"') + '"') if '\\"' not in text else text
            if not KOREAN.search(text):
                continue
            if inside:
                wanted.append(text)
            elif text not in STORED and not meant(file, text) and file != "web/i18n.js":
                loose.append(f"{file}:{line}: {text[:60]!r}")
    return list(dict.fromkeys(wanted)), loose


if __name__ == "__main__":
    wanted, loose = used()
    bad = len(loose)
    for line in loose:
        print("not passed to t():", line)
    for code in LANGUAGES:
        if code == "ko":
            continue
        have = json.loads((WORDS / f"{code}.json").read_text(encoding="utf-8"))
        blanks = lambda s: sorted(re.findall(r"\{\d+\}", s))
        missing = [w for w in wanted if not have.get(w)]
        wrong = [w for w in wanted if have.get(w) and blanks(w) != blanks(have[w])]
        korean = [w for w in wanted if KOREAN.search(have.get(w) or "")]
        print(f"{code}: {len(wanted) - len(missing)}/{len(wanted)}", *(f"\n  missing: {w!r}" for w in missing), *(f"\n  blanks differ: {w!r}" for w in wrong),
              *(f"\n  Korean left in: {w!r}" for w in korean), *(f"\n  unused: {w!r}" for w in have if w not in wanted))
        bad += len(missing) + len(wrong) + len(korean)
    sys.exit(1 if bad else 0)
