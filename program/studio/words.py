"""Every word on the screens, in the language of the person.

The code holds the Korean text; words/<language>.json maps it to another language. A text that is missing there stays Korean.
In a text {0}, {1} ... stand for what is put in, so a translation can move them around.

    python -m studio.words            collects all texts anew into words/ko.json, the list to translate from
    python -m studio.words --check    lists for every language what is missing or wrong

The programs beside studio/ (collect.py, pixiv.py, train_worker.py ...) speak Korean on their own. What of that reaches the window is listed
in OUTSIDE; the window translates it when it comes in (screens/lib.js). A new message there belongs on the list.

words/ko.json also works as a file to change a Korean text without touching the code: "" leaves it as it is.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import homes  # noqa: E402
import net  # noqa: E402
import safe  # noqa: E402

WORDS, SETTINGS = HERE / "words", homes.DATA / "settings.json"
LANGUAGES = {"en": "English", "ko": "한국어", "ja": "日本語", "es": "Español", "zh-Hans": "简体中文", "zh-Hant": "繁體中文"}
KOREAN = re.compile("[가-힣]")
now = {"language": None, "words": {}}

# {0}, {1} ... stand for what the program puts in. Keep them as the program writes them.
OUTSIDE = [
    # pixiv.py
    "받다가 오류로 멈췄습니다. 다시 누르면 이어서 받습니다.", "픽시브 로그인이 풀렸습니다. 다시 로그인한 뒤 받기를 눌러 주세요.",
    "이런 작가가 없습니다. 탈퇴했거나 주소가 틀렸습니다.", "디스크 공간이 모자랍니다.", "인터넷이나 픽시브 연결이 끊겼습니다. 다시 누르면 이어서 받습니다.",
    "이 주소에는 로그인 코드가 없습니다. callback?state= 로 시작하는 줄의 주소를 통째로 복사해 주세요.",
    "받기 프로그램(gallery-dl)을 설치하지 못했습니다. 인터넷 연결을 확인하고 다시 눌러 주세요.", "목록에 없는 작가입니다. 화면을 새로고침해 주세요.",
    "작가 주소를 알아볼 수 없습니다. 작품이 아니라 작가 페이지의 주소(https://www.pixiv.net/users/숫자)를 넣어 주세요.",
    "C:\\pixiv 처럼 드라이브부터 적어 주세요.", "프로그램이 쓰는 폴더입니다. 다른 곳을 적어 주세요.",
    "{0}장은 받지 못했습니다. 한 번 더 누르면 그 그림만 다시 받습니다.", "받을 그림이 없습니다. 움짤이나 소설만 올린 작가일 수 있습니다.",
    "작가 그림 화면을 열지 못했습니다. artists.bat을 직접 열어 주세요.", "로그인 코드가 틀렸거나 30초가 지나 만료됐습니다. 다시 로그인해 주세요.",
    "로그인을 마치지 못했습니다. 인터넷 연결을 확인하고 다시 로그인해 주세요.", "로그인을 기다리다가 시간이 지나 닫았습니다. 다시 로그인해 주세요.",
    "지금은 로그인을 기다리고 있지 않습니다. 로그인 단추부터 눌러 주세요.", "받기나 로그인이 끝난 뒤에 눌러 주세요.",
    "{0} 폴더에 이미 다른 파일이 있습니다. 다른 이름을 적어 주세요.", "받기 프로그램을 먼저 설치해야 합니다.", "픽시브에 먼저 로그인해 주세요.",
    "받기를 멈춘 뒤에 눌러 주세요.", "이미 '{0}'으로 목록에 있습니다.", "'{0}'은 다른 작가가 쓰고 있습니다. 다른 이름을 적어 주세요.",
    "{0} 폴더를 만들지 못했습니다. 저장 위치를 바꿔 주세요.", "받기를 시작하지 못했습니다. ({0})", "잘못된 요청입니다.",
    # train.py, train_worker.py
    "폴더 창을 열지 못했습니다. 폴더 주소를 붙여 넣어 주세요.", "이미 굽고 있습니다.", "LoRA 이름을 적어 주세요.",
    "'{0}'은 이미 있습니다. 다른 이름을 적어 주세요.", "캡션이 있는 그림이 없는 폴더입니다.", "이어서 구울 LoRA가 없습니다.",
    "학습하던 그림들이 폴더에 없습니다.", "굽고 있지 않습니다.", "아직 준비되지 않았습니다: {0}", "준비가 끝나고 굽기 시작하면 쓸 수 있습니다.",
    "그런 폴더가 없습니다.", "첫 시험 그림을 그렸습니다. 계속할지 기다립니다.", "그만두었습니다.",
    "sd-scripts가 알던 것과 달라 이어서 구울 수 없습니다.", "시험 그림을 그릴 GPU 메모리가 모자랍니다. 건너뜁니다.",
    "시험 그림을 그릴 GPU 메모리가 모자랍니다. 작게 다시 그립니다.",
    # net.py (train_setup.py, studio/booru.py)
    net.MESSAGE,
    # train_setup.py
    "받은 파일을 확인하는 중", "학습 환경", "학습 도구 sd-scripts", "{0} 받기가 중간에 끊겼습니다.",
    "디스크에 빈 자리가 모자랍니다. {0}GB가 필요합니다.", "{0}이 원본과 다릅니다. 다시 받아 주세요.", "학습 도구 sd-scripts 받는 중",
    "학습 환경 설치 중 (약 4GB를 받습니다)", "굽기 준비가 끝났습니다.", "SDXL 계열의 체크포인트 파일(.safetensors)이 아닙니다.",
    "v-prediction 방식의 모델은 아직 쓸 수 없습니다.", "{0} 받는 중", "없는 것: {0}",
    # artists.py
    "프로그램이 쓰는 폴더입니다. 받아 온 그림이 있는 폴더를 골라 주세요.", "굽기 화면을 열지 못했습니다. train.bat을 직접 열어 주세요.",
    "나누지 못한 그림: {0} ({1})", "모르는 그림입니다. 화면을 새로고침해 주세요.", "모르는 조각입니다. 화면을 새로고침해 주세요.",
    "그런 작가가 없습니다.", "이미 태그를 달고 있습니다.",
    "지금 LoRA를 굽고 있습니다. GPU 메모리가 모자라 굽기가 멈출 수 있으니, 다 구운 뒤에 태그를 달아 주세요.",
    "이 폴더에는 그림(png, jpg, webp)이 없습니다.", "지금 이 작가의 태그를 달고 있습니다. 끝난 뒤에 고쳐 주세요.", "이름을 적어 주세요.",
    "그림을 datasets 폴더에 옮겨 담지 못했습니다. 디스크 공간을 확인해 주세요.", "읽지 못한 그림: {0} ({1})",
    "긴 그림을 나누다가 오류로 멈췄습니다.", "태그를 달다가 오류로 멈췄습니다.", "일하는 중입니다.",
    # collect.py
    "영상 확인 중", "목록 확인 중: {0}", "{0}: 새 영상 {1}편, 이번에 처리할 영상 {2}편 -> {3}",
    "완료: 영상 {0}편, 확정 {1}장, 검수 {2}장, 실패 {3}편", "유튜브 채널이나 영상 주소가 아닙니다: {0}", "0 이상이어야 합니다",
    "이미 받은 영상입니다: {0}", "확정 {0}장, 검수 {1}장, {2}초", "분류 모델이 없습니다: {0}", "멈췄습니다. 다시 실행하면 남은 영상부터 이어집니다.",
    "실패: {0}", "중단: {0}", "유튜브가 요청을 막았습니다. 몇 시간 뒤 다시 실행하면 남은 영상부터 이어집니다.",
    "인터넷 연결이 끊겼습니다. 다시 실행하면 남은 영상부터 이어집니다.", "봇이 아님",
    # crop.py, caption.py, tag.py, panels.py, edits.py
    "완료: 새로 자름 {0}장, 전체 {1}장, 확인해 볼 그림 {2}장, 더는 남긴 그림이 아니라 지운 사본 {3}장, 실패 {4}장", "지우지 못함: {0}",
    "완료: 캡션 {0}개, 이름 화면에서 제거한 그림 {1}장", "영어 이름을 몰라 뺀 이름 (captions.json의 names에 추가하세요): {0}",
    "완료: 새로 태그 {0}장, 전체 {1}장, 실패 {2}장", "잘라 둔 그림이 없습니다. crop.bat을 먼저 실행해 주세요.", "걸린 시간 {0}초",
    "태거 모델을 내려받습니다 (처음 한 번): {0}", "새로 태그를 달 그림 {0}장, GPU로 실행합니다.",
    "새로 태그를 달 그림 {0}장, GPU를 쓰지 못해 CPU로 실행합니다. 느리지만 결과는 같습니다.", "실패: 자른 그림이 없음: {0}",
    "{0} (위에서 {1}픽셀)", "자를 곳을 읽을 수 없습니다.", "태그를 읽을 수 없습니다.",
]


def settings():
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def installed():
    """The language the installer was run in; nothing for a copy that no installer made."""
    try:
        return (HERE / "installer" / "lang.txt").read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        return ""


def ready():
    """The languages that have a file."""
    return [code for code in LANGUAGES if code == "ko" or (WORDS / f"{code}.json").exists()]


def use(code=None):
    """Changes the language for good; without `code` the one chosen before, at first that of the installer, else English."""
    there = ready()
    if code:
        if code not in there:
            raise KeyError(code)
        safe.write(SETTINGS, json.dumps({**settings(), "language": code}, ensure_ascii=False, indent=1))
    else:
        code = settings().get("language") or installed()
        code = code if code in there else "en" if "en" in there else "ko"
    file = WORDS / f"{code}.json"
    now.update(language=code, words=json.loads(file.read_text(encoding="utf-8")) if file.exists() else {})


def t(text, *values):
    if now["language"] is None:
        use()
    text = now["words"].get(text) or text
    return text.format(*values) if values else text


def in_python(code):
    import ast
    return [node.args[0].value for node in ast.walk(ast.parse(code)) if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "t"
            and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)]


def in_script(code):
    """Texts in t`...` and t("..."), also inside each other."""
    found = []
    for at in (m.start() for m in re.finditer(r'(?<![\w.$])t(?=["`]|\(")', code)):
        if code[at + 1] == "(":
            found.append(json.loads(re.match(r'"(?:[^"\\]|\\.)*"', code[at + 2:])[0]))
            continue
        text, i, count = "", at + 2, 0
        while code[i] != "`":
            if code[i] == "\\":
                text += {"n": "\n"}.get(code[i + 1], code[i + 1])
                i += 2
            elif code.startswith("${", i):
                text += "{%d}" % count
                count, i = count + 1, past(code, i + 2)
            else:
                text += code[i]
                i += 1
        found.append(text)
    return found


def past(code, i):
    """The place after the } that ends what began before `i`."""
    depth = 1
    while depth:
        c = code[i]
        if c in "\"'":
            i = re.compile(r"(?:[^\\%s]|\\.)*%s" % (c, c)).match(code, i + 1).end()
            continue
        if c == "`":
            i += 1
            while code[i] != "`":
                i = past(code, i + 2) if code.startswith("${", i) else i + 1 + (code[i] == "\\")
        depth += (c == "{") - (c == "}")
        i += 1
    return i


def collect():
    texts = []
    for file in [HERE / "forge.py", *sorted((HERE / "studio").glob("*.py"))]:
        texts += in_python(file.read_text(encoding="utf-8"))
    for file in sorted((HERE / "studio" / "screens").glob("*.js")):
        texts += in_script(file.read_text(encoding="utf-8"))
    import recipes
    from studio import alike
    texts += [*(base["label"] for base in recipes.BASES.values()), *alike.COLOURS.values(), *alike.SHAPES.values()]
    texts += in_page((HERE / "tags_page.html").read_text(encoding="utf-8"))
    return [text for text in dict.fromkeys([*texts, *OUTSIDE]) if KOREAN.search(text)]


def in_page(code):
    """Texts in tr("...") of a page that stands on its own."""
    return [json.loads(found) for found in re.findall(r'(?<![\w.$])tr\(("(?:[^"\\]|\\.)*")', code)]


def check():
    """What every language still lacks or has wrong, against the texts in the code now."""
    texts, wrong = collect(), 0
    places = lambda text: sorted(re.findall(r"\{\d+\}", text))
    for code in LANGUAGES:
        if code == "ko":
            continue
        file = WORDS / f"{code}.json"
        words = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
        bad = ([("missing", text) for text in texts if not words.get(text)]
               + [("{0} differs", text) for text in texts if words.get(text) and places(text) != places(words[text])]
               + [("Korean left", text) for text in texts if words.get(text) and KOREAN.search(re.sub(r"\(https://[^)]*\)", "", words[text]))]
               + [("not used any more", text) for text in words if text not in texts])
        print(f"{code}: {len(texts) - sum(kind == 'missing' for kind, _ in bad)}/{len(texts)} translated, {len(bad)} to look at")
        for kind, text in bad:
            print(f"  {kind}: {text!r}")
        wrong += len(bad)
    return wrong


if __name__ == "__main__":
    if "--check" in sys.argv:
        sys.exit(1 if check() else 0)
    WORDS.mkdir(exist_ok=True)
    file = WORDS / "ko.json"
    before = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    file.write_text(json.dumps({text: before.get(text, "") for text in collect()}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(collect())} texts: {file}")
