"""The base models a LoRA can be made for: what the trainer is told, the recommended values, captions and test pictures.

A LoRA learns by the number of steps, not by how often it sees each picture. So the values name the steps, and from
the number of pictures follows how often each one is shown; up to a limit, since a few pictures shown too often are
copied instead of learned from. The person can change everything on the screen.

Where the values come from (read 2026-12-26 unless said otherwise). Those for SDXL models were only tried
for 1,002 steps on the pictures of a test style (2026-12-26): all three bake, Illustrious takes the style best.
Anima, style      the third LoRA of a test style (1,002 pictures, 8,016 steps at 1e-4, 2026-12-25). The limit of 20 is a guess.
Anima, character  five write-ups by others (civitai 31972, note.com iolite377, seal309midorin, studiomasakaki, yatmita.com):
                  mostly 20 to 50 pictures, 1,000 to 2,000 steps, 6e-5 to 1e-4
All SDXL models   only the U-Net is trained: "highly recommended" in sd-scripts docs/train_SDXL-en.md, also github.com/visiuun/kiln.
                  Rank 32 with alpha 16, min-SNR 5: kiln, civitai articles 21257 and 1716, note.com nifty_laelia5468 and reocoffee
Illustrious       style: kiln shows 6,000 to 20,000 pictures at 1e-4; civitai article 25645 about 3,000 with 50 pictures.
                  character: civitai models 850658 (1,500 steps), digitalcreativeai.net (1,600 at 1e-4),
                  note.com nifty_laelia5468 (30 to 50 pictures, 1e-4, about 3,000)
Pony              civitai article 1716 lists sixteen LoRAs with 2,400 to 3,900 steps, those without Prodigy at 5e-4;
                  digitalcreativeai.net 2,000 steps at 4e-4 without score tags in the captions
SDXL              sd-scripts docs 1e-4; note.com reocoffee 1e-4, 15 to 20 times each picture. The thinnest evidence of the four
Test pictures     the model pages of Illustrious XL v0.1 (Euler a, 20 to 28 steps, CFG 5 to 7.5) and Pony V6 (Euler a, 25 steps)
"""
from __future__ import annotations

import re

KINDS = ("style", "character")
CARDS = (8, 12, 16)  # GB of graphics memory; 16 stands for everything above it
FEW_PICTURES, FEW_PASSES = 150, 16  # a character LoRA of so many pictures or fewer: the person's choice (12-28), for every base

SDXL = {
    "family": "sdxl", "alpha": 16, "size": (832, 1216), "small": (640, 960), "steps": 28, "scale": 6.0, "sampler": "euler_a",
    # what is told to sd-scripts from level to level, each needing less graphics memory
    "needs": (10500, 7200), "seconds": 0.78, "picture": 8, "mb": 170,  # measured on an RTX 5080
    "cards": {16: (0, "size"), 12: (0, "size"), 8: (1, "small")},
    "strengths": {"soft": 5e-5, "normal": 1e-4, "strong": 3e-4},
}
BASES = {
    "anima": {
        "family": "anima", "label": "Anima", "suffix": "", "alpha": 32,
        "size": (1152, 1728), "small": (832, 1216), "steps": 28, "scale": 4.5, "sampler": None,
        "needs": (11000, 8500, 6500), "seconds": 1.19, "picture": 47, "mb": 92,  # measured on an RTX 5080
        "cards": {16: (0, "size"), 12: (1, "small"), 8: (2, "small")},
        "strengths": {"soft": 2e-5, "normal": 5e-5, "strong": 1e-4},
        "prefix": "", "negative": "worst quality, low quality, score_1, score_2, score_3, artist name, text, speech bubble",
        "style": {"steps": 8000, "most": 20, "strength": "strong", "few": 100, "many": None},
        "character": {"steps": 1500, "most": 60, "strength": "strong", "few": 20, "many": 50},
    },
    "illustrious": {
        **SDXL, "label": "일러스트리어스", "suffix": " IL",
        "prefix": "masterpiece, best quality", "negative": "worst quality, bad quality, low quality, lowres, bad anatomy, bad hands, text, speech bubble, signature, watermark",
        "ratings": {"safe": "general", "nsfw": "questionable"},
        "style": {"steps": 8000, "most": 60, "strength": "normal", "few": 50, "many": None},
        "character": {"steps": 2000, "most": 60, "strength": "normal", "few": 20, "many": 50},
    },
    "sdxl": {
        **SDXL, "label": "SDXL", "suffix": " SDXL",
        "prefix": "", "negative": "worst quality, low quality, lowres, bad anatomy, bad hands, text, signature, watermark",
        "ratings": {"safe": "general", "nsfw": "questionable"},
        "style": {"steps": 8000, "most": 60, "strength": "normal", "few": 50, "many": None},
        "character": {"steps": 2000, "most": 60, "strength": "normal", "few": 20, "many": 50},
    },
    "pony": {
        **SDXL, "label": "포니", "suffix": " Pony", "strengths": {"soft": 1e-4, "normal": 2e-4, "strong": 4e-4},
        "prefix": "score_9, score_8_up, score_7_up, source_anime", "negative": "score_4, score_5, score_6, worst quality, low quality, bad anatomy, text, speech bubble, signature, watermark",
        "ratings": {"safe": "rating_safe", "sensitive": "rating_questionable", "nsfw": "rating_questionable", "explicit": "rating_explicit"},
        "style": {"steps": 3500, "most": 60, "strength": "strong", "few": 50, "many": None},
        "character": {"steps": 2000, "most": 60, "strength": "strong", "few": 20, "many": 50},
    },
}


def recommend(base, kind, pictures):
    """{"passes", "strength", "few", "many"}: how often each picture is shown, how strongly it teaches, and the number of pictures
    that does well."""
    values = BASES[base][kind]
    passes = min(values["most"], max(1, round(values["steps"] / max(1, pictures))))
    if kind == "character" and pictures <= FEW_PICTURES:
        passes = FEW_PASSES
    return {"passes": passes, **{key: values[key] for key in ("strength", "few", "many")}}


def lap(passes):
    """After how many rounds through all pictures a LoRA is saved and test pictures are drawn; never more than 20 times.
    studio/screens/bake.js and train_page.html count the same way."""
    return 0.5 if passes <= 10 else 1 if passes <= 20 else -(-passes // 20)


def stops(pictures, passes, steps):
    """The steps at which that happens. Half a round of an odd number of pictures ends a step early, the next full one is exact again."""
    each = lap(passes)
    return sorted({int(pictures * each * number) for number in range(1, int(passes / each) + 1)} - {0} | {steps})


def card(memory):
    """Which of CARDS a graphics card with this many MB belongs to. Cards show a little less than their name says."""
    return 16 if memory is None else max((size for size in CARDS if memory >= size * 1024 * 0.92), default=CARDS[0])


def caption(base, text):
    """The caption in the words this base knows. The pictures' own captions are written for Anima: the rating comes first there."""
    ratings = BASES[base].get("ratings")
    if not ratings:
        return text
    tags = [tag.strip() for tag in text.split(",") if tag.strip()]
    return ", ".join(ratings.get(tag, tag) if tag in ("safe", "sensitive", "nsfw", "explicit") else tag for tag in tags)


def prompt(base, text):
    """What the test picture is asked with. For SDXL models brackets are weights, so those that belong to a name are marked."""
    about = BASES[base]
    if about["family"] == "anima":
        return text
    text = re.sub(r"(?<=\w) \((?![^()]*:\s*[\d.]+\))([^()]*)\)", r" \\(\1\\)", caption(base, text))
    return ", ".join(part for part in (about["prefix"], text) if part)
