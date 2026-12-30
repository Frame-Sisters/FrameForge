"""Puts pictures of characters without a name together when they share the tags that make a character:
hair, eyes, ears, horns, wings and the like. Clothes and poses say little and are left out."""
from __future__ import annotations

import re
from collections import Counter

import numpy as np

from studio.words import t

SEEN = 0.35       # score from which a tag counts
NEAR = 0.7       # likeness from which a picture joins a group
COLOURS = {"black": "검은", "white": "흰", "grey": "회색", "blonde": "금발", "brown": "갈색", "red": "빨간", "orange": "주황", "yellow": "노란",
           "green": "초록", "aqua": "청록", "blue": "파란", "light blue": "하늘색", "purple": "보라", "light purple": "연보라", "pink": "분홍",
           "dark blue": "남색", "light brown": "연갈색", "dark green": "진초록", "light green": "연두", "dark red": "진빨강",
           "multicolored": "여러 색", "two-tone": "두 색", "streaked": "브릿지", "gradient": "그라데이션", "platinum blonde": "백금발"}
SHAPES = {"short hair": "짧은 머리", "very short hair": "아주 짧은 머리", "medium hair": "중간 머리", "long hair": "긴 머리", "very long hair": "아주 긴 머리",
          "bob cut": "단발", "twintails": "트윈테일", "ponytail": "포니테일", "high ponytail": "포니테일", "side ponytail": "옆 포니테일", "braid": "땋은 머리",
          "twin braids": "양 갈래 땋은 머리", "hair bun": "똥머리", "double bun": "양쪽 똥머리", "drill hair": "롤 머리", "twin drills": "롤 머리",
          "ahoge": "더듬이 머리", "wavy hair": "곱슬머리", "curly hair": "곱슬머리", "hair over one eye": "한쪽 눈을 가린 머리", "blunt bangs": "일자 앞머리",
          "sidelocks": "", "animal ears": "동물 귀", "cat ears": "고양이 귀", "fox ears": "여우 귀", "wolf ears": "늑대 귀", "rabbit ears": "토끼 귀",
          "dog ears": "강아지 귀", "horse ears": "말 귀", "pointy ears": "뾰족귀", "horns": "뿔", "demon horns": "뿔", "dragon horns": "용 뿔", "antlers": "사슴뿔",
          "halo": "헤일로", "wings": "날개", "tail": "꼬리", "dark skin": "어두운 피부", "dark-skinned female": "어두운 피부", "glasses": "안경",
          "eyepatch": "안대", "heterochromia": "오드아이", "mole under eye": "눈물점", "mole under mouth": "입가 점", "facial mark": "얼굴 무늬",
          "mechanical halo": "헤일로", "beard": "수염", "facial hair": "수염", "scar": "흉터", "freckles": "주근깨", "elf": "엘프", "robot": "로봇", "bald": "민머리"}
COLOURED = re.compile(r"(.+) (hair|eyes)")


def marks(general):
    """{tag: score} of what belongs to the character."""
    found = {}
    for tag, score in general.items():
        coloured = COLOURED.fullmatch(tag)
        if score >= SEEN and (tag in SHAPES or coloured and coloured[1] in COLOURS):
            found[tag] = score * (2 if coloured and coloured[1] in COLOURS else 1)
    return found


def label(tags):
    """What the group looks like, in words: the hair and eye colour and one or two marks."""
    said, hair = [], 0
    for tag in tags:
        coloured = COLOURED.fullmatch(tag)
        if coloured and coloured[1] in COLOURS:
            hair += coloured[2] == "hair"
            if coloured[2] == "hair" and hair > 2:
                continue
            colour = COLOURS[coloured[1]]
            said.append(t(colour) if colour.endswith("금발") and coloured[2] == "hair" else t("{0} 머리", t(colour)) if coloured[2] == "hair" else t("{0} 눈", t(colour)))
        elif SHAPES.get(tag):
            said.append(t(SHAPES[tag]))
    return ", ".join(list(dict.fromkeys(said))[:4])


def group(pictures):
    """`pictures` maps keys to their general tags. Returns [(label, keys)], the largest group first; the last one, with
    an empty label, holds pictures without any such tag."""
    found = {key: marks(general) for key, general in pictures.items()}
    bare = [key for key, tags in found.items() if not tags]
    keys = [key for key, tags in found.items() if tags]
    result = []
    if keys:
        often = Counter(tag for key in keys for tag in found[key])
        place = {tag: at for at, tag in enumerate(often)}
        data = np.zeros((len(keys), len(place)), np.float32)
        for row, key in enumerate(keys):
            for tag, score in found[key].items():
                data[row, place[tag]] = score * np.log(1 + len(keys) / often[tag])  # rare marks say more
        data /= np.linalg.norm(data, axis=1, keepdims=True)
        near = np.concatenate([(data[start:start + 1000] @ data.T >= NEAR).sum(1) for start in range(0, len(keys), 1000)])  # not all pairs at once
        order, sums, members, home = np.argsort(-near), [], [], np.full(len(keys), -1)
        for _ in range(3):  # later rounds let pictures move to a group that fits better
            for row in order:
                if home[row] >= 0:
                    sums[home[row]] = sums[home[row]] - data[row]
                    members[home[row]] -= 1
                if sums:
                    middle = np.stack(sums)
                    like = middle @ data[row] / (np.linalg.norm(middle, axis=1) + 1e-6)
                    best = int(like.argmax())
                if not sums or like[best] < NEAR:
                    sums.append(np.zeros(len(place), np.float32))
                    members.append(0)
                    best = len(sums) - 1
                sums[best] = sums[best] + data[row]
                members[best] += 1
                home[row] = best
        names = list(place)
        for number in range(len(sums)):
            inside = [keys[row] for row in np.flatnonzero(home == number)]
            if inside:
                shared = Counter(tag for key in inside for tag in found[key])
                usual = [tag for tag, n in shared.most_common() if n >= max(1, len(inside) / 2)]
                usual.sort(key=lambda tag: (not tag.endswith(" hair") or tag in SHAPES, not tag.endswith(" eyes"), names.index(tag)))
                result.append((label(usual) or t("특징이 제각각"), inside))
    result.sort(key=lambda g: -len(g[1]))
    return result + ([("", bare)] if bare else [])
