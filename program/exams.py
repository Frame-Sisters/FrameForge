"""The recommended test prompts of the baking screen, and which training picture belongs to a prompt.

One picture is drawn again and again from each prompt while a LoRA is baked, so they are chosen to show whether it took:
character   1 the most typical picture of the most common view and pose   2 a full body, standing picture, or else one posed differently
            3 only the name, the series and the clothes worn most
style       1 the most common composition   2 a rarer one, full body or with a background   (two only; the person adds more on the screen)
1 and 2 are the captions of real pictures, so that the comparing screen can put the original beside them: a picture is only
taken when closest() finds that very picture again from what is left of its caption.
1 and 2 of a character are every tag of their picture, however rare, except what the body looks like.
For a character the captions are read without the looks that the name is to stand for (looks), as the training reads them too.
"""
from __future__ import annotations

import re
from collections import Counter

VIEWS = {"close-up", "portrait", "upper body", "cowboy shot", "full body", "lower body", "wide shot"}
COMMON = {"1girl", "1boy", "solo", "safe", "smile", "looking at viewer", "simple background", "original", "sensitive"}
WRITING = re.compile(r"\btext\b|bubble|censor|\b(signature|watermark|username|artist name|artist logo|web address|dated)\b")
PLACES = {"outdoors", "indoors", "scenery", "cityscape", "landscape", "night", "sky", "beach", "ocean", "forest", "street", "city", "bedroom", "classroom", "on bed", "window"}
POSES = {"standing", "sitting", "lying", "kneeling", "squatting", "walking", "running", "jumping", "on back", "on stomach", "on side", "all fours",
         "leaning forward", "crossed legs", "from behind", "from side", "from above", "from below", "looking back"}
BODY = {"standing", "sitting", "lying", "kneeling", "squatting", "walking", "running", "jumping", "on back", "on stomach", "on side", "all fours"}
WORN_IN_HAIR = re.compile(r".*(hair ornament|hairclips?|hairpin|hairband|hair (bow|ribbon|flower|bobbles|beads))")  # part of that picture's dress
REVEALING = {"cameltoe", "covered nipples", "areola slip", "nipple slip", "spread legs", "panties", "pantyshot", "upskirt"}  # not to be a test picture
RATINGS = ("safe", "sensitive", "nsfw", "explicit")
# Of these a picture has one, though a caption may name two.
ONE_OF = (VIEWS, {"flat chest", "small breasts", "medium breasts", "large breasts", "huge breasts", "gigantic breasts"},
          {"short hair", "medium hair", "long hair"}, {"open mouth", "closed mouth", "parted lips"}, set(RATINGS))
RARE = {"character": 0.05, "style": 0.02}  # tags on a smaller share of the pictures are left out
WORN = 6  # most clothes in the third prompt for a character
SHOWN, USUAL = 0.1, 1 / 3  # share of the pictures from which a tag for the looks is shown, and from which it is left out at first
COLOUR = r"(?:(?:light|dark|pale|platinum) )?(?:black|white|gr[ea]y|silver|blonde|brown|red|orange|yellow|gold|green|aqua|blue|purple|pink|multicolored|two-tone|gradient|streaked|split-color|colored inner)"
LOOKS = re.compile(rf"""(?!fake[ ]|holding[ ]|hand[ ]|hands[ ]|another|own[ ]|covering[ ]|grabbing[ ]|touching[ ]|adjusting[ ]|playing[ ]|ear[ ])(?:
    {COLOUR}[ ](?:hair|eyes|pupils|sclera|skin) | heterochromia | (?:bright|slit)[ ]pupils | tsurime | tareme | (?:thick|long|short|colored)[ ](?:eyebrows|eyelashes)
    | (?:(?:very|absurdly)[ ])?(?:long|short)[ ]hair | (?:medium|big|curly|wavy|straight|spiked)[ ]hair | dark[ ]skin | dark-skinned[ ]female | tan
    | (?:[\w-]+[ ]){{0,2}}(?:ponytail|twintails|braids?|braided[ ]ponytail|braided[ ]bangs|bangs|sidelocks|ahoge|hair[ ]buns?|drill[ ]hair|hime[ ]cut|bob[ ]cut|hair[ ]rings?|side[ ]up|updo|half[ ]up)
    | hair[ ](?:intakes|flaps|down) | hair[ ](?:between|over)[ ](?:one[ ]eye|eyes) | antenna[ ]hair | parted[ ]hair | widow's[ ]peak
    | (?:[\w-]+[ ]){{0,2}}(?:ears|ear[ ]fluff|tails?|wings|horns?|halo|antlers|fins) | elf | (?:angel|demon|dragon|vampire|succubus)
    | (?:cat|dog|fox|wolf|rabbit|bear|cow|tiger|horse|sheep|mouse|bird|demon|angel|dragon|animal)[ ](?:girl|boy)
    | (?:flat[ ]chest|(?:small[ ]|medium[ ]|large[ ]|huge[ ]|gigantic[ ])?breasts) | curvy | (?:wide|narrow)[ ](?:hips?|waist) | thick[ ]thighs | plump | muscular(?:[ ]female)? | petite | mature[ ]female
    | mole(?:[ ].+)? | freckles | (?:facial|forehead)[ ]mark | (?:[\w-]+[ ])?tattoo | scar(?:[ ].+)? | (?:skin[ ])?fangs?
    | (?:[\w-]+[ ])?(?:hair[ ]ornament|hairclips?|hairpin|(?<!ear[ ])hairband|hair[ ](?:bow|ribbon|flower|bobbles|beads))
    )""", re.X)
CLOTHES = re.compile(r"""(?!fake[ ]|holding[ ]|no[ ]|open[ ]|torn[ ]|unworn[ ]|adjusting[ ]|removing[ ]|partially[ ]|clothes[ ]).*\b(?:dress|shirt|t-shirt|blouse|skirt|miniskirt|gloves|thighhighs|kneehighs|socks|pantyhose|leggings|boots|shoes|heels|sandals|loafers|pants|jeans
    |shorts|jacket|coat|sleeves|leotard|swimsuit|bikini|bodysuit|playboy[ ]bunny|necktie|bowtie|neckerchief|epaulettes|choker|hat|cap|beret|cape|capelet|cloak|kimono|hakama|yukata|uniform|serafuku|belt|corset|detached[ ]collar|apron|vest|sweater|hoodie|cardigan
    |blazer|scarf|shawl|armor|gauntlets|robe|suit|overalls|crop[ ]top|tank[ ]top|camisole|glasses|earrings|necklace|bracelet)""", re.X)


def split(text):
    return [part.strip() for part in text.split(",") if part.strip()]


def counted(listed):
    return Counter(tag for tags in listed.values() for tag in set(tags))


def named(tag):
    """A character is named with the series in brackets, or right before the series."""
    return re.search(r"\(.+\)$", tag)


def closest(prompt, listed, often=None):
    """The pictures of {path: tags}, first those that show the same character, then the same things."""
    often = often or counted(listed)
    asked = split(prompt)
    wanted = [t for t in asked if t not in COMMON]
    weigh = lambda tag: 60 if named(tag) else 3 if tag in VIEWS else 1 + 8 / (1 + often.get(tag, 0) ** 0.5)
    return [path for _, path in sorted(
        ((sum(weigh(t) for t in wanted if t in tags) - (4 if "solo" in asked and "solo" not in tags else 0), path)
         for path, tags in listed.items()), key=lambda s: (-s[0], str(s[1])))]


def recommend(captions, kind, whole=True):
    """Test prompts for {path: caption}, three for a character and two for a style; fewer when there are too few pictures.
    whole=False gives what was recommended for a character while rare tags were left out."""
    whole = whole and kind == "character"
    listed = {path: list(dict.fromkeys(split(text))) for path, text in captions.items()}
    if not listed:
        return []
    often, count = counted(listed), len(listed)
    rare = max(min(3, count), count * RARE[kind])
    usual = {tag for tag, n in often.items() if n >= count / 2 and not WRITING.search(tag)}

    def cleaned(tags, spare=(), prefer=()):
        """The caption without writing, rare tags and the rarer of two that contradict each other.
        Pictures of a style show many characters, so there a name may be rare."""
        left = [t for t in tags if not WRITING.search(t) and (whole and not ((LOOKS.fullmatch(t) or t == "multiple moles") and not WORN_IN_HAIR.fullmatch(t)) or not whole and (often[t] >= rare or t in spare or kind == "style" and named(t)))]
        for group in ONE_OF:
            here = [t for t in left if t in group]
            for tag in sorted(here, key=lambda t: (t not in prefer, -often[t]))[1:]:
                left.remove(tag)
        return left

    def fit(path, spare=()):
        """How typical a picture is, less for what has to be taken out of its caption."""
        tags, left = listed[path], cleaned(listed[path], spare)
        return 2 * sum(often[t] for t in left if t in usual) / (sum(often[t] for t in usual) + count * len(left) or 1) * len(left) / (len(tags) or 1)

    def best(paths, spare=(), prefer=()):
        """The most typical of them that is found again from its prompt."""
        for path in sorted(paths, key=lambda p: (-fit(p, spare), str(p))):
            text = ", ".join(cleaned(listed[path], spare, prefer))
            if text and closest(text, listed, often)[0] == path:
                return path, text
        return None

    def narrowed(paths, *tests):
        """Only the pictures that pass; a test that none passes is passed over."""
        for test in tests:
            paths = [p for p in paths if test(p)] or paths
        return paths

    has = lambda *some: lambda path: any(t in listed[path] for t in some)
    always = [t for t in often if often[t] >= count * 0.95]
    pool = narrowed(list(listed), lambda p: not has("nsfw", "explicit")(p), has("solo"), lambda p: all(t in listed[p] for t in always))
    if whole:
        pool = narrowed(pool, lambda p: not has(*REVEALING)(p))
        top = lambda group: [t for t, _ in Counter(t for p in pool for t in listed[p] if t in group).most_common(1)]
        view = top(VIEWS)
        seen = narrowed(pool, has(*view))
        pose = [t for t, _ in Counter(t for p in seen for t in listed[p] if t in BODY).most_common(1)]  # the usual pose in that view
        first = best(narrowed(seen, has(*pose)), prefer=view) or best(seen, prefer=view) or best(pool)
        other = [p for p in pool if not first or p != first[0]]
        part = lambda p, group: group & set(listed[p])
        differs = lambda group: lambda p: bool(part(p, group)) and (not first or part(p, group) != part(first[0], group))
        apart = narrowed(other, lambda p: differs(VIEWS)(p) or differs(BODY)(p))
        full = has("full body")
        tests = [full, has("standing"), differs(BODY)] if any(map(full, apart)) else [differs(BODY), differs(VIEWS)]
        second = best(narrowed(apart, *tests), prefer={"full body"}) or best(other)
        return [found[1] for found in (first, second) if found] + [outfit(listed, often)]
    if kind == "style":
        views = Counter(t for p in pool for t in cleaned(listed[p]) if t in VIEWS)
        first = best(narrowed(pool, has(*[t for t, _ in views.most_common(1)])))
        shapes = VIEWS | PLACES
    else:
        first, shapes = best(pool), VIEWS | POSES
    found = [first] if first else []
    shape = lambda tags: {t for t in tags if t in shapes}
    seen = shape(listed[first[0]]) if first else set()
    spare = shapes if kind == "style" else ()  # there the composition is meant to be a rare one
    other = [p for p in pool if not first or p != first[0]]
    new = lambda p: shape(cleaned(listed[p], spare)) - seen
    whole = any(map(has("full body", "wide shot"), other))
    second = best(narrowed(other, new, lambda p: not seen & VIEWS & set(listed[p]),
                           *([lambda p: has("full body", "wide shot")(p) or not whole and has(*PLACES)(p)] if kind == "style" else [lambda p: new(p) & VIEWS])), spare) or best(other, spare)
    found += [second] if second else []
    return [text for _, text in found] + ([outfit(listed, often)] if kind == "character" else [])


def outfit(listed, often):
    """Only who it is and what is worn most: the name alone has to bring out the looks."""
    count, chosen = len(listed), []
    place = {t: sorted(tags.index(t) for tags in listed.values() if t in tags)[often[t] // 2] for t in often}
    who = [t for t, n in often.items() if n >= count * 0.8 and place[t] <= 6 and not (
        t in RATINGS or t in VIEWS or WRITING.search(t) or LOOKS.fullmatch(t) or CLOTHES.fullmatch(t) or t in COMMON - {"1girl", "1boy", "solo", "original"})]
    rating = max(RATINGS, key=lambda t: often.get(t, 0))
    worn = sorted((t for t in often if CLOTHES.fullmatch(t) and not LOOKS.fullmatch(t)), key=lambda t: (-often[t], t))
    for tag in worn:
        if len(chosen) == WORN or often[tag] < count / (2 if len(chosen) >= 3 else 4):
            break
        together = Counter(t for tags in listed.values() if tag in tags for t in tags)
        same = [t for t in chosen if t.endswith(" " + tag) or tag.endswith(" " + t)]  # white dress says more than dress
        if any(len(t) > len(tag) for t in same) or any(together[t] < often[tag] / 2 for t in chosen):
            continue
        chosen = [t for t in chosen if t not in same] + [tag]
    for at, tag in enumerate(chosen):  # in the colour it mostly has
        chosen[at] = next((t for t in worn if t.endswith(" " + tag) and often[t] >= often[tag] * 0.6), tag)
    chosen = list(dict.fromkeys(chosen))
    return ", ".join([rating] * (often.get(rating, 0) > 0 and rating in ("safe", "sensitive")) + sorted(who, key=lambda t: (place[t], -often[t])) + chosen)


def looks(captions):
    """[(tag, pictures, usual)] of the body of a character: hair, eyes, ears, wings, shape and what is worn in the hair, the most
    frequent first. The usual ones are what the name is to stand for: a caption that lists them teaches these words instead."""
    often = Counter(tag for text in captions for tag in set(split(text)))
    return [(tag, n, n >= len(captions) * USUAL) for tag, n in often.most_common() if n >= max(2, len(captions) * SHOWN) and LOOKS.fullmatch(tag)]


def without(text, out):
    return ", ".join(tag for tag in split(text) if tag not in out) if out else text


SLOTS = 3  # boxes that follow the recommendation
PLAIN = "safe, 1girl, solo, upper body, smile, looking at viewer, long hair, school uniform, outdoors"  # filled in until 2026-12-26


def old_fill(captions):
    """What the screen used to fill in by itself: any caption without the words for text, and one fixed prompt."""
    return {PLAIN} | {", ".join(t for t in map(str.strip, c.split(",")) if not re.search(r"\btext\b|bubble|censor", t)) for c in captions}


def boxes(saved, filled):
    """Test prompts that were saved as plain texts, as the boxes of the screen: a number is a box that follows the recommendation of
    that place, [number, text] one of those places that the person has written in, a text a box the person added.
    `filled` holds every text that the program may have written there by itself."""
    return [text if at >= SLOTS else at if text in filled else [at, text] for at, text in enumerate(saved)]


def costumes(captions, without):
    """For the warning under a test prompt: every tag the pictures have, and the clothes that were kept out when they were collected."""
    have = sorted({tag for text in captions for tag in split(text)})
    out = [tag.replace("_", " ") for tag in without]
    return {"have": have, "without": [tag for tag in out if "(" in tag or CLOTHES.fullmatch(tag)]}
