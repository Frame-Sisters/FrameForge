import asyncio
import io
import json
import os
import re
import struct
import time

import numpy as np
import torch
from aiohttp import web
from PIL import Image, ImageDraw, ImageFont

import comfy.samplers
import folder_paths
import nodes
from comfy_execution.graph_utils import GraphBuilder
from server import PromptServer

from . import tagwords
from .words import now, t, use

CATEGORY = "Frame Brush"
MAX_XY = 64  # pictures in one table
SEED_ROWS = 1, 4, 9  # rows of a table that goes down by seed
LARGE = 3840, 2160
PIECE = 1536, 1216  # of the 4K picture, redrawn one at a time: three across and two down, overlapping
REDRAWN = 0.2  # from 0.3 on it invents things of its own, such as a zip on a skirt
HIRES, HIRES_STEPS = 1.5, 20  # SDXL models: how much larger if nothing else is chosen, and the steps of the second pass, as the page of WAI-illustrious advises
HIRES_MOST, HIRES_PIXELS = 2.0, 4_300_000  # beyond 1.5 the result stays within about 2048 × 2048: drawn whole, more risks the card's memory and doubled limbs
UPSCALERS = "anime_?6b", "animesharp", "ultrasharp"  # the first that is there; without any of them the picture is enlarged with lanczos
MAX_MANY = 9  # pictures drawn at one press
MAX_RESULTS = 200  # pictures in the row of earlier ones
COVER_NET = re.compile(r"union.*promax", re.I)  # the ControlNet that holds the lines while another style is drawn over
COVER_UNION, COVER_CANNY, COVER_CHARACTER = "canny/lineart/anime_lineart/mlsd", (0.2, 0.5), 0.25  # the last: how much of the picture's own LoRAs stays

BASES = ("anima", "illustrious", "pony", "sdxl", "moss")  # SDXL inside: one checkpoint file; Anima and MOSS: model, text encoder and VAE apart
PARTS = ("anima", "moss")
MOSS_LAYER = re.compile(r"layers[._]\d+[._]proj[._](qkv|q|k|v|o|ffn_up_gate|ffn_down)(?![a-z])")
ANIMA_LAYER = re.compile(r"blocks[._]\d+[._](self_attn|cross_attn|mlp)[._](q_proj|k_proj|v_proj|output_proj|layer1|layer2)\b|blocks_\d+_(self_attn|cross_attn|mlp)_(q_proj|k_proj|v_proj|output_proj|layer1|layer2)[._]")

DEFAULTS = {  # what the page leaves out; pictures and blueprints from before there was a choice of base are Anima's
    "base": "anima", "steps": 30, "cfg": 4.5, "width": 1120, "height": 1440, "seed": 0, "many": 1, "xy": False, "grow": "", "hires": 0, "times": HIRES,
    "model": "anima-base-v1.0.safetensors", "text_encoder": "qwen_3_06b_base.safetensors",
    "vae": "qwen_image_vae.safetensors", "sampler": "er_sde", "scheduler": "sgm_uniform",
}


XY_DEFAULTS = {"on": False, "x": "cfg", "y": "steps", "cfg": "3.5, 4.5, 5.5", "steps": "20, 30, 40", "loras": [], "prompts": [], "mix": ["", ""], "shares": "0.7, 0.5, 0.3", "rows": 1}


def names_kept(text):
    """The prompt with the brackets that belong to a tag escaped, since ComfyUI takes every plain bracket as emphasis and drops it.

    "himeko (honkai: star rail)" is one tag; "(flat color:1.5)", "(flat color)" and "long (blue) hair" are emphasis."""
    opened, pairs, stray = [], {}, []
    for i, char in enumerate(text):
        if char in "()" and text[i - 1:i] != "\\":
            if char == "(":
                opened.append(i)
            elif opened:
                pairs[opened.pop()] = i
            else:
                stray.append(i)
    escaped = set(stray + opened)
    for start, end in sorted(pairs.items()):
        before = text[:start].rstrip(" _")
        after = text[end + 1:].lstrip(" _")
        in_tag = before and (before[-1] not in ",()" or before[-1] == ")" and (before[-2:] == "\\)" or len(before) - 1 in escaped))
        ends_tag = not after or after[0] in ",()" or re.match(r":\s*[\d.]+\s*\)", after)
        if in_tag and ends_tag and not re.search(r":\s*[\d.]+\s*$", text[start:end]):
            escaped |= {start, end}
    return "".join("\\" + char if i in escaped else char for i, char in enumerate(text))


def join(sections):
    """The prompt of the sections that are on, from top to bottom, without empty tags."""
    parts = []
    for section in sections:
        if section.get("on", True):
            text = re.sub(r"\s*\n\s*", ", ", section.get("text", "").strip())
            parts += [tag for tag in (t.strip() for t in text.split(",")) if tag]
    return ", ".join(parts)


QUALITY = re.compile(r"""masterpiece|(best|amazing|high|good|great|normal)[ _]quality|score_\d(_up)?|highres|absurdres|(very[ _])?aesthetic|very[ _]awa
    |newest|recent|mid|early|old|year[ _]\d{4}|(ultra|highly|extremely)[ _-]detailed|source_anime|anime[ _](coloring|illustration|screenshot)|official[ _]art|safe|@.+""", re.I | re.X)


def quality_only(prompt):
    """The tags of a prompt that say how well and in what manner to draw, and none that say what. Section titles are the user's to change, so the tags themselves decide."""
    tags, depth, start = [], 0, 0
    for i, char in enumerate(prompt + ","):
        if char in "()" and prompt[i - 1:i] != "\\":
            depth += 1 if char == "(" else -1
        elif char == "," and depth <= 0:
            tags.append(prompt[start:i].strip())
            start, depth = i + 1, 0
    kept = []
    for tag in tags:
        weighted = re.fullmatch(r"\((.*?)(:\s*[\d.]+)?\s*\)", tag, re.S)
        if weighted:  # "(a, b:0.8)": what stays of the group keeps its weight
            inside = quality_only(weighted[1])
            if inside:
                kept.append(f"({inside}{weighted[2] or ''})")
        elif QUALITY.fullmatch(tag):
            kept.append(tag)
    return ", ".join(kept)


def numbers(text, kind, low, high, name):
    """The values typed for one side of the table, each once, in the order typed."""
    found = []
    for part in re.split(r"[,\s]+", str(text).strip(", \n\t")):
        if not part:
            continue
        try:
            value = kind(float(part))
        except ValueError:
            raise ValueError(t("XY의 {0} 칸에 숫자가 아닌 것이 있습니다: {1}", name, part)) from None
        if not low <= value <= high:
            raise ValueError(t("XY의 {0} 값은 {1}에서 {2} 사이여야 합니다: {3}", name, low, high, part))
        if value not in found:
            found.append(value)
    if not found:
        raise ValueError(t("XY의 {0} 칸이 비어 있습니다.", name))
    return found


def model_file(folder, name, what):
    if not folder_paths.get_full_path(folder, name):
        raise ValueError(t("{0} 파일을 찾을 수 없습니다: {1}", what, name))
    return name


class FrameForgePrompt:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"data": ("STRING", {"default": "", "multiline": False})}}

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("긍정", "부정")
    FUNCTION = "run"
    CATEGORY = CATEGORY

    def run(self, data):
        data = json.loads(data) if data.strip() else {}
        return join(data.get("positive", [])), join(data.get("negative", []))


class FrameForgeLora:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"data": ("STRING", {"default": "", "multiline": False})}}

    RETURN_TYPES = ("FF_LORAS",)
    RETURN_NAMES = ("LoRA",)
    FUNCTION = "run"
    CATEGORY = CATEGORY

    def run(self, data):
        rows = json.loads(data).get("loras", []) if data.strip() else []
        return ([[r["name"], float(r["strength"])] for r in rows if r.get("on", True) and r.get("name") and float(r["strength"])],)


class FrameForgeKorean:
    """Holds the Korean box of its panel. The page translates with a small graph of its own, so this node never runs."""
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"data": ("STRING", {"default": "", "multiline": False})}}

    RETURN_TYPES = ()
    FUNCTION = "run"
    CATEGORY = CATEGORY

    def run(self, data):
        return ()


class Setup:
    """Builds the hidden nodes of one run. What several pictures share (model, a LoRA stack, a prompt, a size) is made once."""
    def __init__(self, s):
        self.s, self.graph, self.made = s, GraphBuilder(), {}
        if s["base"] not in BASES:
            raise ValueError(t("모르는 모델 종류입니다: {0}", s["base"]))
        if s["vae"] or s["base"] in PARTS:
            self.vae = self.once("VAELoader", vae_name=model_file("vae", s["vae"], "VAE")).out(0)
        else:  # the one inside the checkpoint
            self.vae = self.checkpoint().out(2)

    def once(self, kind, **inputs):
        key = kind, json.dumps(inputs)
        if key not in self.made:
            self.made[key] = self.graph.node(kind, **inputs)
        return self.made[key]

    def checkpoint(self):
        name = self.s["model"]
        if not name:
            raise ValueError(t("체크포인트를 골라 주세요."))
        path = folder_paths.get_full_path("checkpoints", model_file("checkpoints", name, t("체크포인트")))
        if path.endswith(".safetensors") and made_for(path) == "other":
            raise ValueError(t("SDXL 계열 체크포인트가 아닙니다: {0}", name))
        return self.once("CheckpointLoaderSimple", ckpt_name=name)

    def stack(self, loras):
        s = self.s
        if s["base"] in PARTS:
            model = self.once("UNETLoader", unet_name=model_file("diffusion_models", s["model"], t("모델")), weight_dtype="default").out(0)
            clip = self.once("CLIPLoader", clip_name=model_file("text_encoders", s["text_encoder"], t("텍스트 인코더")),
                             type="moss_image" if s["base"] == "moss" else "stable_diffusion", device="default").out(0)
        else:
            model, clip = self.checkpoint().out(0), self.checkpoint().out(1)
        for name, strength in loras:
            loaded = self.once("LoraLoader", model=model, clip=clip, lora_name=model_file("loras", name, "LoRA"),
                               strength_model=strength, strength_clip=strength)
            model, clip = loaded.out(0), loaded.out(1)
        return model, clip

    def sample(self, s, latent, **settings):
        model, clip = self.stack(s["loras"])
        kept = str if s["base"] == "moss" else names_kept  # MOSS reads brackets as written: there is no weighting to escape from
        good, bad = (self.once("CLIPTextEncode", text=kept(s[side]), clip=clip).out(0) for side in ("positive", "negative"))
        return self.graph.node("KSampler", **{
            "model": model, "seed": int(s["seed"]), "steps": int(s["steps"]), "cfg": float(s["cfg"]), "sampler_name": s["sampler"],
            "scheduler": s["scheduler"], "positive": good, "negative": bad, "latent_image": latent, "denoise": 1.0, **settings}).out(0)

    def picture(self, **changes):
        s = {**self.s, **changes}
        empty = self.once("EmptyFlux2LatentImage" if s["base"] == "moss" else "EmptyLatentImage", width=int(s["width"]), height=int(s["height"]), batch_size=1).out(0)
        return self.graph.node("VAEDecode", samples=self.sample(s, empty), vae=self.vae).out(0)

    def grown(self, filename):
        """4K in pieces of a size the model knows. Redrawn whole at 4K, lines break into dots and flat areas get a weave.

        Each piece starts from the picture as redrawn so far, so that it continues its neighbours. A piece shows only part of the
        picture, so it is told no more than the quality: told the whole prompt, it draws a navel on a thigh."""
        node = self.graph.node
        told = {**self.s, "positive": quality_only(self.s["positive"])}  # self.s stays whole: it is saved with the picture
        picture = node("ImageScale", image=node("FrameForgeOpen", filename=filename).out(0), upscale_method="lanczos",
                       width=LARGE[0], height=LARGE[1], crop="center").out(0)
        width, height = PIECE
        for y in (0, LARGE[1] - height):
            for x in (0, (LARGE[0] - width) // 2, LARGE[0] - width):
                piece = node("ImageCrop", image=picture, width=width, height=height, x=x, y=y).out(0)
                start = node("VAEEncode", pixels=piece, vae=self.vae).out(0)
                drawn = node("VAEDecode", samples=self.sample(told, start, steps=25, denoise=REDRAWN), vae=self.vae).out(0)
                picture = node("FrameForgePaste", picture=picture, piece=drawn, x=x, y=y).out(0)
        return picture

    def redrawn(self, filename, strength):
        """The picture made larger and drawn over once as a whole, which SDXL models can do at this size."""
        node, once = self.graph.node, self.once
        picture, size = node("FrameForgeOpen", filename=filename).out(0), hires_size(self.s)
        found = upscaler()
        if found:
            picture = node("ImageUpscaleWithModel", upscale_model=once("UpscaleModelLoader", model_name=found).out(0), image=picture).out(0)
        picture = node("ImageScale", image=picture, upscale_method="lanczos", width=size[0], height=size[1], crop="disabled").out(0)
        start = node("VAEEncode", pixels=picture, vae=self.vae).out(0)
        return node("VAEDecode", samples=self.sample(self.s, start, steps=HIRES_STEPS, denoise=strength), vae=self.vae).out(0)

    def covered(self, filename, net, denoise, hold):
        """The picture drawn over at its own size with the LoRAs of this setup, while ControlNet holds its lines."""
        node, once, s = self.graph.node, self.once, self.s
        picture = node("FrameForgeOpen", filename=filename).out(0)
        model, clip = self.stack(s["loras"])
        good, bad = (once("CLIPTextEncode", text=names_kept(s[side]), clip=clip).out(0) for side in ("positive", "negative"))
        control = node("SetUnionControlNetType", control_net=once("ControlNetLoader", control_net_name=net).out(0), type=COVER_UNION).out(0)
        lines = node("Canny", image=picture, low_threshold=COVER_CANNY[0], high_threshold=COVER_CANNY[1]).out(0)
        held = node("ControlNetApplyAdvanced", positive=good, negative=bad, control_net=control, image=lines, strength=hold,
                    start_percent=0.0, end_percent=hold, vae=self.vae)
        start = node("VAEEncode", pixels=picture, vae=self.vae).out(0)
        drawn = node("KSampler", model=model, seed=int(s["seed"]), steps=int(s["steps"]), cfg=float(s["cfg"]), sampler_name=s["sampler"],
                     scheduler=s["scheduler"], positive=held.out(0), negative=held.out(1), latent_image=start, denoise=denoise).out(0)
        return node("VAEDecode", samples=drawn, vae=self.vae).out(0)

    def save(self, images, **about):
        about = {"seed": int(self.s["seed"]), "width": int(self.s["width"]), "height": int(self.s["height"]), **about,
                 "setup": {k: self.s[k] for k in (*DEFAULTS, "positive", "negative", "loras") if k not in ("many", "xy", "grow", "hires")}}
        about["setup"]["seed"] = about["seed"]
        self.graph.node("FrameForgeSave", images=images, about=json.dumps(about))


def hires_times(s):
    """The factor asked for, cut down where the picture is too large for it. 1.5, the usual one, is never cut."""
    asked = min(HIRES_MOST, max(1.0, float(s["times"])))
    return min(asked, max(HIRES, (HIRES_PIXELS / (int(s["width"]) * int(s["height"]))) ** 0.5))


def hires_size(s):
    return [round(int(s[side]) * hires_times(s) / 8) * 8 for side in ("width", "height")]


def cover_net():
    return next((name for name in folder_paths.get_filename_list("controlnet") if COVER_NET.search(name)), None)


def cover(s):
    """Draws a finished picture again with a style LoRA. Always from the picture that has no such layer on it yet."""
    asked, shown = s["cover"], s["grow"]
    about = how_drawn(result_path(shown))
    if about and "cover" in about:
        shown = about["cover"]["from"]
        about = how_drawn(result_path(shown))
    if not about or not can_cover(about):
        raise ValueError(t("그림체 덮기는 이 화면에서 IL, 포니, SDXL로 그린 그림에만 됩니다."))
    net = cover_net()
    if not net:
        raise ValueError(t("덮기용 ControlNet 파일(controlnet-union-sdxl-promax.safetensors)이 없습니다."))
    style, weight = asked["lora"], float(asked["strength"])
    denoise, hold = min(1.0, max(0.05, float(asked["denoise"]))), min(1.0, max(0.05, float(asked["hold"])))
    many = max(1, min(MAX_MANY, int(asked.get("many", 1))))
    before = about["setup"]
    loras = [[style, weight]] + [[name, round(value * COVER_CHARACTER, 4)] for name, value in before["loras"] if name != style]
    grown = {k: about[k] for k in ("width", "height")}  # a picture made larger is covered at the size it has now
    drawn = {"cfg": float(before["cfg"]), "steps": int(before["steps"]), **grown,
             "cover": {"from": shown, "lora": style, "strength": weight, "denoise": denoise, "hold": hold}}
    if many > 1:
        drawn["set"] = {"id": str(int(time.time() * 1000)), "count": many}
        server = PromptServer.instance
        server.send_sync("frameforge.set", {**drawn["set"], **grown}, server.client_id)
    setup = Setup({**DEFAULTS, **before, **grown, "seed": int(asked["seed"]), "loras": loras})  # one graph, so everything is loaded once
    for i in range(many):
        setup.s = {**setup.s, "seed": (int(asked["seed"]) + i) % 2 ** 53}
        setup.save(setup.covered(shown, net, denoise, hold), seed=setup.s["seed"], **drawn)
    return setup.graph


def upscaler():
    names = folder_paths.get_filename_list("upscale_models")
    return next((name for wanted in UPSCALERS for name in names if re.search(wanted, name, re.I)), None)


def axis(kind, xy, stack, base, seed=0):
    """One side of the table: for each value its label and what it changes. LoRAs under test take the place of the first in the stack."""
    if kind == "cfg":
        return [(f"CFG {v:g}", {"cfg": v}) for v in numbers(xy["cfg"], float, 0, 100, "CFG")]
    if kind == "steps":
        return [(f"{v} steps", {"steps": v}) for v in numbers(xy["steps"], int, 1, 200, t("스텝"))]
    if kind == "seed":  # counted up from the picture node's seed, as with several pictures at one press: that seed gives the whole table again
        if int(xy["rows"]) not in SEED_ROWS:
            raise ValueError(t("XY의 랜덤 시드는 1줄, 4줄, 9줄 중에서 골라 주세요."))
        seeds = [(int(seed) + i) % 2 ** 53 for i in range(int(xy["rows"]))]
        return [(t("시드") + f"\n{v}", {"seed": v}) for v in seeds]
    if kind == "prompt":
        if not xy["prompts"]:
            raise ValueError(t("XY에서 비교할 청사진을 골라 주세요."))
        same = lambda p: (p.get("base", "anima") in PARTS) == (base in PARTS)  # Anima's sizes are too large for SDXL
        return [(p["name"], {"positive": join(p["positive"]), "negative": join(p["negative"]),
                             **{k: p[k] for k in ("width", "height") if p.get(k) and same(p)}}) for p in xy["prompts"]]
    strength, rest = stack[0][1] if stack else 1.0, stack[1:]
    def swapped(tested):
        names = [name for name, _ in tested]
        return {"loras": [t for t in tested if t[1]] + [r for r in rest if r[0] not in names]}
    if kind == "lora":
        if not xy["loras"]:
            raise ValueError(t("XY에서 비교할 LoRA를 골라 주세요."))
        return [(short(name), swapped([[name, strength]])) for name in dict.fromkeys(xy["loras"])]
    if kind == "mix":
        a, b = xy["mix"]
        if not a or not b or a == b:
            raise ValueError(t("XY에서 배합할 LoRA 두 개를 골라 주세요."))
        return [(f"{short(a)} {v:g}\n{short(b)} {round(1 - v, 4):g}", swapped([[a, round(v * strength, 4)], [b, round((1 - v) * strength, 4)]]))
                for v in numbers(xy["shares"], float, 0, 1, t("배합"))]
    raise ValueError(t("XY에 모르는 축이 있습니다: {0}", kind))


def short(name):
    return os.path.splitext(re.split(r"[\\/]", name)[-1])[0]


class FrameForgeDraw:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "positive": ("STRING", {"forceInput": True}),
            "negative": ("STRING", {"forceInput": True}),
            "data": ("STRING", {"default": "", "multiline": False}),
        }, "optional": {"loras": ("FF_LORAS",)}}

    RETURN_TYPES = ("FF_SETUP",)
    RETURN_NAMES = ("XY로",)
    FUNCTION = "run"
    OUTPUT_NODE = True
    CATEGORY = CATEGORY

    def run(self, positive, negative, data, loras=()):
        s = {**DEFAULTS, **(json.loads(data) if data.strip() else {}),
             "positive": positive, "negative": negative, "loras": list(loras)}
        if s["grow"] and s.get("cover"):
            return {"result": (s,), "expand": cover(s).finalize()}
        if s["grow"]:  # everything comes from the picture itself, whatever the page says now
            about = how_drawn(result_path(s["grow"]))
            if s["hires"]:
                if not about or not can_hires(about):
                    raise ValueError(t("하이레스는 이 화면에서 IL, 포니, SDXL로 그린 그림에만 됩니다."))
                strength = min(1.0, max(0.05, float(s["hires"])))
                setup = Setup({**DEFAULTS, **about["setup"], "times": s["times"]})  # the factor is the one on the page now
                width, height = hires_size(setup.s)
                setup.save(setup.redrawn(s["grow"], strength), cfg=about["cfg"], steps=about["steps"], width=width, height=height,
                           grown=s["grow"], hires=strength, times=round(hires_times(setup.s), 2), **covering(about))
                return {"result": (s,), "expand": setup.graph.finalize()}
            if not about or not can_grow(about):
                raise ValueError(t("4K로 키우기는 이 화면에서 그린 16:9 그림에만 됩니다."))
            setup = Setup({**DEFAULTS, **about["setup"]})
            setup.save(setup.grown(s["grow"]), cfg=about["cfg"], steps=about["steps"],
                       width=LARGE[0], height=LARGE[1], grown=s["grow"], **covering(about))
            return {"result": (s,), "expand": setup.graph.finalize()}
        if s["xy"]:  # the XY node draws instead
            return {"result": (s,)}
        setup, many, drawn = Setup(s), 1 if s["base"] in PARTS else max(1, min(MAX_MANY, int(s["many"]))), {"cfg": float(s["cfg"]), "steps": int(s["steps"])}
        if many > 1:  # one after another, each with a seed of its own, so that every one can be drawn again alone
            drawn["set"] = {"id": str(int(time.time() * 1000)), "count": many}
            server = PromptServer.instance
            server.send_sync("frameforge.set", {**drawn["set"], "width": int(s["width"]), "height": int(s["height"])}, server.client_id)
        for i in range(many):
            seed = (int(s["seed"]) + i) % 2 ** 53  # more than that a browser cannot count
            setup.save(setup.picture(seed=seed), seed=seed, **drawn)
        return {"result": (s,), "expand": setup.graph.finalize()}


class FrameForgeXY:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"setup": ("FF_SETUP",), "data": ("STRING", {"default": "", "multiline": False})}}

    RETURN_TYPES = ()
    FUNCTION = "run"
    OUTPUT_NODE = True
    CATEGORY = CATEGORY

    def run(self, setup, data):
        xy = {**XY_DEFAULTS, **(json.loads(data) if data.strip() else {})}
        if not (xy["on"] and setup["xy"]):
            return {"result": ()}
        if xy["x"] == xy["y"] or {xy["x"], xy["y"]} == {"lora", "mix"}:
            raise ValueError(t("XY의 가로와 세로에 함께 쓸 수 없는 축입니다."))
        if xy["x"] == "seed":
            raise ValueError(t("랜덤 시드는 XY의 세로에만 둘 수 있습니다."))
        across, down = (axis(xy[side], xy, setup["loras"], setup["base"], setup["seed"]) for side in "xy")
        if len(across) * len(down) > MAX_XY:
            raise ValueError(t("XY가 {0}장입니다. {1}장까지 됩니다.", len(across) * len(down), MAX_XY))
        table, cells = Setup(setup), {}
        for _, row in down:
            for _, column in across:
                cells[f"image_{len(cells)}"] = table.picture(**row, **column)
        sheet = table.graph.node("FrameForgeTable", columns=json.dumps([label for label, _ in across]),
                                 rows=json.dumps([label for label, _ in down]), **cells)
        size = {**setup, **down[0][1], **across[0][1]}
        seeds = {"seeds": [row["seed"] for _, row in down]} if xy["y"] == "seed" else {}
        table.save(sheet.out(0), xy=[len(across), len(down)], width=size["width"], height=size["height"], **seeds)
        return {"result": (), "expand": table.graph.finalize()}


class FrameForgeOpen:
    """Used only inside the draw node: opens an earlier result."""
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"filename": ("STRING", {"default": ""})}}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "run"
    CATEGORY = CATEGORY
    DEPRECATED = True

    def run(self, filename):
        with Image.open(result_path(filename)) as image:
            return (torch.from_numpy(np.asarray(image.convert("RGB")).astype(np.float32) / 255)[None],)


class FrameForgePaste:
    """Used only inside the draw node: puts a redrawn piece back, fading out towards every edge inside the picture.

    A redrawn piece comes back slightly lighter or darker as a whole, so its broad tones are set back to those it started from."""
    FADE = 128

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"picture": ("IMAGE",), "piece": ("IMAGE",), "x": ("INT", {"default": 0}), "y": ("INT", {"default": 0})}}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "run"
    CATEGORY = CATEGORY
    DEPRECATED = True

    def run(self, picture, piece, x, y):
        _, height, width, _ = piece.shape
        there = picture[:, y:y + height, x:x + width]
        piece = piece.to(there)

        def tones(image):
            small = torch.nn.functional.interpolate(image.movedim(-1, 1), (height // 64, width // 64), mode="area")
            return torch.nn.functional.interpolate(small, (height, width), mode="bicubic").movedim(1, -1)

        def fade(size, start, whole):
            share = torch.ones(size)
            ramp = ((torch.arange(size) - 32) / self.FADE).clamp(0, 1)
            if start > 0:
                share = share * ramp
            if start + size < whole:
                share = share * ramp.flip(0)
            return share

        piece = (piece + tones(there) - tones(piece)).clamp(0, 1)
        share = (fade(height, y, picture.shape[1])[:, None] * fade(width, x, picture.shape[2])[None, :])[None, :, :, None]
        picture = picture.clone()
        picture[:, y:y + height, x:x + width] = there + (piece - there) * share.to(there)
        return (picture,)


FONTS = {"ja": ("meiryo.ttc", "YuGothM.ttc", "msgothic.ttc"), "zh-Hans": ("msyh.ttc",), "zh-Hant": ("msjh.ttc",)}  # where Windows has them


def fitting(texts, size, room):
    """A font in which the longest line of these labels fits; Malgun Gothic for Korean file names, where Windows has it."""
    while True:
        for name in (*FONTS.get(now["language"], ()), "malgun.ttf"):
            try:
                font = ImageFont.truetype(name, size)
                break
            except OSError:
                font = ImageFont.load_default(size)
        if size <= 12 or max(font.getlength(line) for text in texts for line in text.split("\n")) <= room:
            return font
        size = int(size * 0.9)


class AnyImages(dict):
    """Takes as many image_0, image_1, ... as the draw node sends."""
    def __contains__(self, key):
        return key.startswith("image_")

    def __getitem__(self, key):
        return ("IMAGE",)


class FrameForgeTable:
    """Used only inside the draw node: puts the pictures of an XY test into one, with the values at the edges."""
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"columns": ("STRING", {"default": "[]"}), "rows": ("STRING", {"default": "[]"})},
                "optional": AnyImages()}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "run"
    CATEGORY = CATEGORY
    DEPRECATED = True  # keeps it out of the node search

    def run(self, columns, rows, **images):
        columns, rows = json.loads(columns), json.loads(rows)
        cells = [images[f"image_{i}"][0] for i in range(len(columns) * len(rows))]
        across = [max(c.shape[1] for c in cells[x::len(columns)]) for x in range(len(columns))]  # prompts may ask for other sizes
        down = [max(c.shape[0] for c in cells[y * len(columns):(y + 1) * len(columns)]) for y in range(len(rows))]
        width, height = min(across), min(down)
        size = max(20, min(width, height) // 18)
        gap, columns_font, rows_font = max(4, size // 5), fitting(columns, size, width * 0.96), fitting(rows, size, width * 0.6)
        pen = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        measure = lambda texts, font: [pen.multiline_textbbox((0, 0), t, font=font, align="center") for t in texts]
        top = int(max(b[3] - b[1] for b in measure(columns, columns_font)) + size)
        left = int(max(b[2] - b[0] for b in measure(rows, rows_font)) + size)
        xs = [left + sum(across[:x]) + gap * x for x in range(len(columns))]
        ys = [top + sum(down[:y]) + gap * y for y in range(len(rows))]
        whole = (xs[-1] + across[-1] + gap) * (ys[-1] + down[-1] + gap)
        if Image.MAX_IMAGE_PIXELS and whole > 2 * Image.MAX_IMAGE_PIXELS:  # Pillow would refuse to open such a sheet again
            less = (1.9 * Image.MAX_IMAGE_PIXELS / whole) ** 0.5
            cells = [torch.nn.functional.interpolate(c[None].movedim(-1, 1), scale_factor=less, mode="area").movedim(1, -1)[0] for c in cells]
            return self.run(json.dumps(columns), json.dumps(rows), **{f"image_{i}": c[None] for i, c in enumerate(cells)})
        sheet = Image.new("RGB", (xs[-1] + across[-1] + gap, ys[-1] + down[-1] + gap), (24, 26, 27))
        pen = ImageDraw.Draw(sheet)
        for x, text in enumerate(columns):
            pen.multiline_text((xs[x] + across[x] / 2, top / 2), text, font=columns_font, fill="white", anchor="mm", align="center")
        for y, text in enumerate(rows):
            pen.multiline_text((left / 2, ys[y] + down[y] / 2), text, font=rows_font, fill="white", anchor="mm", align="center")
        for i, cell in enumerate(cells):
            y, x = divmod(i, len(columns))
            picture = Image.fromarray((cell.cpu().numpy() * 255).clip(0, 255).astype(np.uint8))
            sheet.paste(picture, (xs[x] + (across[x] - picture.width) // 2, ys[y] + (down[y] - picture.height) // 2))
        return (torch.from_numpy(np.asarray(sheet).astype(np.float32) / 255)[None],)


class FrameForgeSave(nodes.SaveImage):
    """Used only inside the draw and XY nodes: saves the picture and tells the page how it was drawn."""
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"images": ("IMAGE",), "about": ("STRING", {"default": "{}"})},
                "hidden": {"prompt": "PROMPT", "extra_pnginfo": "EXTRA_PNGINFO"}}

    RETURN_TYPES = ()
    FUNCTION = "run"
    OUTPUT_NODE = True
    CATEGORY = CATEGORY
    ESSENTIALS_CATEGORY = None
    SEARCH_ALIASES = []
    DEPRECATED = True

    def run(self, images, about, prompt=None, extra_pnginfo=None):
        about = json.loads(about)
        extra_pnginfo = {**(extra_pnginfo or {}), "frameforge": about}
        source = about.get("grown") or about.get("cover", {}).get("from")
        if source and os.path.isfile(os.path.join(folder_paths.get_output_directory(), "FrameForge", source)):
            with Image.open(result_path(source)) as small:  # the page may have changed since that picture was drawn
                prompt, extra_pnginfo["workflow"] = (json.loads(small.info.get(k, "null")) for k in ("prompt", "workflow"))
        saved = self.save_images(images, "FrameForge/XY" if "xy" in about else "FrameForge/FF", prompt, extra_pnginfo)
        return {"ui": {**saved["ui"], "frameforge": [brief(about)]}}


@PromptServer.instance.routes.get("/frameforge/files")
async def files(request):
    """The names the menus offer; LoRAs and checkpoints with the base they are made for."""
    def look():
        found = {kind: [(name, folder_paths.get_full_path(kind, name)) for name in folder_paths.get_filename_list(kind)] for kind in ("loras", "checkpoints")}
        return {"loras": [[name, made_for(path), group(name, path)] for name, path in found["loras"] if path],
                "checkpoints": [[name, made_for(path), ""] for name, path in found["checkpoints"] if path],
                "model": folder_paths.get_filename_list("diffusion_models"),
                "text_encoder": folder_paths.get_filename_list("text_encoders"), "vae": folder_paths.get_filename_list("vae"),
                "cover_net": cover_net(),
                "sampler": comfy.samplers.KSampler.SAMPLERS, "scheduler": comfy.samplers.KSampler.SCHEDULERS}
    return web.json_response(await asyncio.to_thread(look))


RESULT = re.compile(r"(FF|XY)_\d+_\.png")
ABOUT = {}  # path -> (time changed, how it was drawn)


@PromptServer.instance.routes.get("/frameforge/results")
async def results(request):
    """The newest pictures these nodes saved, for the row under the picture."""
    def look(kind):
        folder, found = os.path.join(folder_paths.get_output_directory(), "FrameForge"), []
        if os.path.isdir(folder):
            with os.scandir(folder) as files:
                found = [(f.stat().st_mtime, f.name, f.path) for f in files if RESULT.fullmatch(f.name) and f.name.startswith(kind)]
        return [{"filename": name, "time": int(changed * 1000), "about": brief(how_drawn(path))}
                for changed, name, path in sorted(found, reverse=True)[:MAX_RESULTS]]
    return web.json_response(await asyncio.to_thread(look, request.query.get("kind", "FF")))


SHIPPED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "blueprints")
BLUEPRINT = re.compile(r"\w+")


def kept_folder():
    """Beside the pictures and not among them, so that clearing out old pictures leaves the blueprints."""
    return os.path.join(folder_paths.get_output_directory(), "FrameForge_청사진")


def kept_file(id, ending):
    if not BLUEPRINT.fullmatch(id):
        raise ValueError(t("없는 청사진입니다."))
    return os.path.join(kept_folder(), id + ending)


def write(path, value):
    with open(path + ".new", "w", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=1)
    os.replace(path + ".new", path)


def read(path):
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def blueprints():
    folder, found = kept_folder(), []
    for name in sorted(os.listdir(folder) if os.path.isdir(folder) else [], reverse=True):  # newest first
        if name.endswith(".json"):
            found.append({**read(os.path.join(folder, name)), "id": name[:-5], "group": "", "thumb": True})
    for name in sorted(os.listdir(SHIPPED)):
        if name.endswith(".json"):
            found += [{**b, "group": name[:-5], "thumb": os.path.isfile(os.path.join(SHIPPED, "thumbs", b["id"] + ".jpg"))}
                      for b in read(os.path.join(SHIPPED, name))]
    return found


def keep(filename, name):
    """A blueprint of a finished picture: what it was drawn with, read from the picture itself, and a small copy to recognise it by."""
    path = result_path(filename)
    about = how_drawn(path)
    if not about or "setup" not in about:
        raise ValueError(t("이 화면에서 그린 그림만 청사진으로 저장할 수 있습니다."))
    setup = about["setup"]
    with Image.open(path) as image:
        nodes_then = json.loads(image.info.get("workflow", "{}")).get("nodes", [])
        small = shrunk(image, (384, 480))
    written = next((n["widgets_values"][0] for n in nodes_then if n["type"] == "FrameForgePrompt"), "{}")
    sections = {"positive": [], "negative": [], **(json.loads(written) if str(written).strip() else {})}
    if any(join(sections.get(side, [])) != setup[side] for side in ("positive", "negative")):  # another node wrote the prompt
        sections = {side: [{"name": "전체", "text": setup[side], "on": True}] for side in ("positive", "negative")}
    os.makedirs(kept_folder(), exist_ok=True)
    stamp = int(time.time() * 1000)
    while True:  # two saves in the same millisecond must not share a name
        id = str(stamp)
        try:
            with open(kept_file(id, ".jpg"), "xb") as file:
                file.write(small)
            break
        except FileExistsError:
            stamp += 1
    write(kept_file(id, ".json"), {"name": name, "picture": filename, "positive": sections["positive"], "negative": sections["negative"],
                                   **{k: setup[k] for k in ("base", "loras", "steps", "cfg", "width", "height", "seed", "model", "text_encoder", "vae", "sampler", "scheduler", "times") if k in setup}})
    return id


OLD = {"base": "anima"}  # for pictures from before there was a choice


def alike(blueprint):
    """The pictures drawn with the same tags, LoRAs and settings; only the seed may differ."""
    folder, found = os.path.join(folder_paths.get_output_directory(), "FrameForge"), []
    wanted = {**{side: join(blueprint[side]) for side in ("positive", "negative")},
              **{k: blueprint[k] for k in ("loras", "steps", "cfg", "width", "height", "model", "sampler", "scheduler") if k in blueprint},
              "base": blueprint.get("base", "anima")}
    if os.path.isdir(folder):
        for name in sorted(os.listdir(folder), reverse=True):
            if RESULT.fullmatch(name) and name.startswith("FF"):
                about = how_drawn(os.path.join(folder, name))
                if about and "setup" in about and all({**OLD, **about["setup"]}[k] == v for k, v in wanted.items()):
                    found.append(name)
    return found[:MAX_RESULTS]


@PromptServer.instance.routes.get("/frameforge/language")
async def language(request):
    """The page says what ComfyUI is set to and is told which of the six to show; the nodes' messages follow it."""
    return web.json_response({"language": use(request.query.get("ui"))})


@PromptServer.instance.routes.get("/frameforge/tags")
async def tags(request):
    """Suggestions for the tag being typed in a prompt box (web/complete.js)."""
    return web.json_response(await asyncio.to_thread(tagwords.search, request.query.get("text", "")))


@PromptServer.instance.routes.get("/frameforge/blueprints")
async def list_blueprints(request):
    return web.json_response(await asyncio.to_thread(blueprints))


@PromptServer.instance.routes.post("/frameforge/blueprints")
async def change_blueprints(request):
    asked = await request.json()
    try:
        if "keep" in asked:
            return web.json_response({"id": await asyncio.to_thread(keep, asked["keep"], asked["name"])})
        path = kept_file(asked["id"], ".json")
        if asked.get("delete"):
            for ending in (".json", ".jpg"):
                if os.path.isfile(kept_file(asked["id"], ending)):
                    os.remove(kept_file(asked["id"], ending))
        else:
            write(path, {**read(path), "name": asked["name"]})
        return web.json_response({})
    except ValueError as error:
        return web.json_response({"error": str(error)}, status=400)
    except OSError as error:  # its text holds the folders of this computer: the console gets it, the page does not
        print(f"Frame Brush: {error}")
        return web.json_response({"error": t("청사진 파일을 읽거나 쓰지 못했습니다. 목록을 다시 열어 보세요.")}, status=400)


@PromptServer.instance.routes.get("/frameforge/alike")
async def list_alike(request):
    def look():
        blueprint = next((b for b in blueprints() if b["id"] == request.query.get("id")), None)
        return alike(blueprint) if blueprint else []
    return web.json_response(await asyncio.to_thread(look))


@PromptServer.instance.routes.get("/frameforge/blueprint_thumb")
async def blueprint_thumb(request):
    id = request.query.get("id", "")
    if BLUEPRINT.fullmatch(id):
        for path in (kept_file(id, ".jpg"), os.path.join(SHIPPED, "thumbs", id + ".jpg")):
            if os.path.isfile(path):
                return web.FileResponse(path)
    return web.Response(status=404)


def result_path(name):
    path = os.path.join(folder_paths.get_output_directory(), "FrameForge", name)
    if not RESULT.fullmatch(name) or not os.path.isfile(path):
        raise ValueError(t("그림을 찾을 수 없습니다: {0}", name))
    return path


def shrunk(image, size):
    out, small = io.BytesIO(), image.convert("RGB")
    small.thumbnail(size)
    small.save(out, "JPEG", quality=85)
    return out.getvalue()


def how_drawn(path):
    changed = os.path.getmtime(path)
    if ABOUT.get(path, (None,))[0] != changed:
        try:
            with Image.open(path) as image:
                ABOUT[path] = (changed, json.loads(image.info.get("frameforge", "null")))
        except (OSError, ValueError, Image.DecompressionBombError):  # one such picture must not take the whole row with it
            return None
    return ABOUT[path][1]


def covering(about):
    """A picture made larger from a covered one still knows where to start over."""
    return {"cover": about["cover"]} if "cover" in about else {}


def can_cover(about):
    return "setup" in about and "xy" not in about and about["setup"].get("base", "anima") not in PARTS and about["width"] * about["height"] <= HIRES_PIXELS * 1.1


def can_grow(about):
    return "setup" in about and about["setup"].get("base") != "moss" and not about.get("grown") and "xy" not in about and abs(about["width"] / about["height"] / (16 / 9) - 1) < 0.02


def can_hires(about):
    return "setup" in about and not about.get("grown") and "xy" not in about and about["setup"].get("base", "anima") not in PARTS


def brief(about):
    drawn = {k: {**OLD, **about["setup"]}[k] for k in ("base", "model")} if about and "setup" in about else {}
    return about and {**{k: v for k, v in about.items() if k != "setup"}, **drawn, "can_grow": can_grow(about), "can_hires": can_hires(about), "can_cover": can_cover(about), "can_keep": "setup" in about and "xy" not in about}


@PromptServer.instance.routes.get("/frameforge/thumb")
async def thumb(request):
    try:
        path = result_path(request.query.get("filename", ""))
    except ValueError:
        return web.Response(status=404)
    def small():
        with Image.open(path) as image:
            return shrunk(image, (640, 176))
    return web.Response(body=await asyncio.to_thread(small), content_type="image/jpeg", headers={"Cache-Control": "max-age=31536000, immutable"})


def group(name, path):
    """The heading a LoRA stands under in the menu: approved ones and candidates, or else its folder."""
    root = os.path.normpath(path)[:-len(os.path.normpath(name))].rstrip("\\/")
    ours = {"loras_approved": "승인본", "loras_candidates": "후보"}.get(os.path.basename(root))
    if ours:
        return ours
    return os.path.dirname(name).replace("\\", "/")


KNOWN = {}  # path -> (times changed, the base it is made for)
SDXL_LAYER = re.compile(r"lora_te2_|text_encoder_2|conditioner\.embedders\.1\.|(input|down|output|up|middle|mid)_block\w*[._][\w.]*transformer_blocks[._][1-9]")
NAMED = [  # in what a file says of itself or is called; 889818 is how Civitai's own trainer notes Illustrious v0.1
    ("illustrious", re.compile(r"illustrious|noob|ilxl|hassaku|\b889818\b|\[i\]|(?<![a-z])(wai|il|ill|nai)(?![a-z])", re.I)),
    ("pony", re.compile(r"pony|pdxl|autismmix|(?<![a-z])pdv?6", re.I)),
    ("sdxl", re.compile(r"sd_?xl[ _-]?(base|v?1|1)|(base|v?1\.0)[ _-]?sdxl|animagine", re.I)),
]


def header(path):
    with open(path, "rb") as file:
        size = struct.unpack("<Q", file.read(8))[0]
        return json.loads(file.read(size)) if size < 50_000_000 else {}


def beside(path):
    """What the LoRA managers of others wrote down next to a file: the base model as its page on Civitai names it."""
    for ending in (".civitai.info", ".metadata.json", ".json"):
        try:
            about = read(os.path.splitext(path)[0] + ending)
            told = about.get("baseModel") or about.get("base_model") or about.get("sd version")
            if isinstance(told, str) and told:
                return told
        except (OSError, ValueError, AttributeError):
            pass
    return ""


def made_for(path):
    """One of BASES, "sdxl?" where only the family can be told, or "other"."""
    if not path or not path.endswith(".safetensors"):
        return "other"
    try:
        changed = os.path.getmtime(path)
        if KNOWN.get(path, (None,))[0] != changed:
            KNOWN[path] = (changed, judged(path))
        return KNOWN[path][1]
    except (OSError, struct.error, ValueError):
        return "other"


def judged(path):
    layers = header(path)
    about = layers.pop("__metadata__", None) or {}
    if any(map(MOSS_LAYER.search, layers)):
        return "moss"
    if any(map(ANIMA_LAYER.search, layers)):
        return "anima"
    wide = any("attn2" in name and "to_k" in name and (layer.get("shape") or [0])[-1] == 2048 for name, layer in layers.items())
    if not wide and not any(map(SDXL_LAYER.search, layers)):
        return "other"
    trained_on = " ".join(str(about.get(key, "")) for key in ("ss_sd_model_name", "ss_base_model_version") if about.get(key) != "sdxl_base_v1-0")
    for told in (beside(path), trained_on, os.path.basename(path), str(about.get("modelspec.title", "")), str(about.get("sd_merge_models", ""))):
        for base, name in NAMED:
            if name.search(told):
                return base
    return "sdxl?"


class FrameForgeMascot:
    """브러시쨩, a picture on the canvas (web/mascot.js). No inputs, no outputs: nothing ever runs."""

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {}}

    RETURN_TYPES = ()
    FUNCTION = "nothing"
    CATEGORY = CATEGORY

    def nothing(self):
        return ()


NODE_CLASS_MAPPINGS = {"FrameForgePrompt": FrameForgePrompt, "FrameForgeLora": FrameForgeLora, "FrameForgeDraw": FrameForgeDraw,
                       "FrameForgeXY": FrameForgeXY, "FrameForgeTable": FrameForgeTable, "FrameForgeOpen": FrameForgeOpen, "FrameForgePaste": FrameForgePaste,
                       "FrameForgeSave": FrameForgeSave, "FrameForgeKorean": FrameForgeKorean, "FrameForgeMascot": FrameForgeMascot}
# The page names the nodes again in its own language (web/i18n.js).
NODE_DISPLAY_NAME_MAPPINGS = {"FrameForgePrompt": t("Brush 프롬프트"), "FrameForgeLora": t("Brush LoRA"), "FrameForgeDraw": t("Brush 그림"),
                              "FrameForgeXY": t("Brush XY 실험장"), "FrameForgeTable": "Brush XY table (auto)", "FrameForgeOpen": "Brush open picture (auto)",
                              "FrameForgePaste": "Brush paste piece (auto)", "FrameForgeSave": "Brush save (auto)", "FrameForgeKorean": t("Brush 한글"),
                              "FrameForgeMascot": t("Brush 브러시쨩")}
