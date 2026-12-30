"""Quality scores for pictures, higher is better. Needs fetch.py to have run and a Python with torch and transformers.

    python score.py [--cpu] <picture or folder> ...     prints one line of JSON per picture

The scale is open (most pictures lie between -1 and 1.5); only the order of the pictures means something.
"""
import io
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image, ImageOps
from safetensors.torch import load_file

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import homes  # noqa: E402

HERE = homes.MODELS / "quality"
KINDS = {".png", ".jpg", ".jpeg", ".webp"}


class Block(nn.Module):
    def __init__(self, width=1024, heads=16):
        super().__init__()
        self.attn = nn.MultiheadAttention(width, heads, batch_first=True)
        self.ln_1, self.ln_2 = nn.LayerNorm(width), nn.LayerNorm(width)
        self.mlp = nn.ModuleDict({"c_fc": nn.Linear(width, 4 * width), "c_proj": nn.Linear(4 * width, width)})

    def forward(self, x):
        y = self.ln_1(x)
        x = x + self.attn(y, y, y, need_weights=False)[0]
        y = self.mlp["c_fc"](self.ln_2(x))
        return x + self.mlp["c_proj"](y * torch.sigmoid(1.702 * y))


class Backbone(nn.Module):
    """The picture half of OpenAI's CLIP ViT-L/14, with its names for the weights."""

    def __init__(self):
        super().__init__()
        self.conv1 = nn.Conv2d(3, 1024, 14, 14, bias=False)
        self.class_embedding = nn.Parameter(torch.zeros(1024))
        self.positional_embedding = nn.Parameter(torch.zeros(257, 1024))
        self.ln_pre, self.ln_post = nn.LayerNorm(1024), nn.LayerNorm(1024)
        self.transformer = nn.ModuleDict({"resblocks": nn.ModuleList(Block() for _ in range(24))})

    def forward(self, x):
        x = self.conv1(x).flatten(2).transpose(1, 2)
        x = torch.cat([self.class_embedding.expand(len(x), 1, -1), x], 1)
        x = self.ln_pre(x + self.positional_embedding)
        for block in self.transformer["resblocks"]:
            x = block(x)
        return self.ln_post(x[:, 0])


class Style(nn.Module):
    def __init__(self):
        super().__init__()
        self.backbone = Backbone()
        self.last_layer_style = nn.Parameter(torch.zeros(1024, 768))

    def forward(self, x):
        return self.backbone(x) @ self.last_layer_style


def prepare(path):
    """As the pictures were when the scorer learned: short side at most 512, on white, WebP."""
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image).convert("RGBA")
    page = Image.new("RGB", image.size, "white")
    page.paste(image, mask=image.getchannel("A"))
    scale = 512 / min(page.size)
    page.thumbnail((max(1, round(page.width * scale)), max(1, round(page.height * scale))), Image.LANCZOS, reducing_gap=3.0)
    packed = io.BytesIO()
    page.save(packed, "WEBP", quality=90, method=4)
    return Image.open(packed).convert("RGB")


def middle(image):
    """The square in the middle at 224 pixels, for the style model."""
    scale = 224 / min(image.size)
    image = image.resize((max(224, int(image.width * scale)), max(224, int(image.height * scale))), Image.BICUBIC)
    left, top = round((image.width - 224) / 2), round((image.height - 224) / 2)
    data = np.asarray(image.crop((left, top, left + 224, top + 224)), np.float32) / 255
    data = (data - np.float32([.48145466, .4578275, .40821073])) / np.float32([.26862954, .26130258, .27577711])
    return torch.from_numpy(data.transpose(2, 0, 1))


class Scorer:
    def __init__(self, cpu=False):
        from transformers import AutoConfig, AutoImageProcessor, Siglip2VisionModel
        self.device = "cpu" if cpu or not torch.cuda.is_available() else "cuda"
        kind = torch.float32 if self.device == "cpu" else torch.float16
        self.processor = AutoImageProcessor.from_pretrained(HERE)
        self.vision, self.style = Siglip2VisionModel(AutoConfig.from_pretrained(HERE).vision_config), Style()
        weights = load_file(HERE / "vision.safetensors")
        if not any(key.startswith("vision_model.") for key in self.vision.state_dict()):  # newer transformers
            weights = {key.removeprefix("vision_model."): value for key, value in weights.items()}
        self.vision.load_state_dict(weights)
        self.style.load_state_dict(load_file(HERE / "style.safetensors"))
        self.vision.to(self.device, kind).eval()
        self.style.to(self.device, kind).eval()
        self.kind = kind
        head = load_file(HERE / "head.safetensors")
        self.weight, self.bias = head["w"].numpy(), float(head["b"][0])

    @torch.inference_mode()
    def features(self, image):
        """1,920 numbers that describe the picture; a scorer for the person's own taste can learn from the same ones."""
        seen = self.processor(images=[image], max_num_patches=1024, return_tensors="pt").to(self.device)
        seen["pixel_values"] = seen["pixel_values"].to(self.kind)
        parts = self.vision(**seen).pooler_output, self.style(middle(image)[None].to(self.device, self.kind))
        return np.concatenate([F.normalize(p.float(), dim=-1)[0].cpu().numpy() for p in parts]) / math.sqrt(2)

    def score(self, path):
        return float(self.features(prepare(path)) @ self.weight + self.bias)


if __name__ == "__main__":
    arguments = sys.argv[1:]
    files = []
    for given in map(Path, [a for a in arguments if a != "--cpu"]):
        files += sorted(p for p in given.iterdir() if p.suffix.lower() in KINDS) if given.is_dir() else [given]
    scorer, start = Scorer("--cpu" in arguments), time.time()
    for file in files:
        print(json.dumps({"file": str(file), "score": round(scorer.score(file), 3)}, ensure_ascii=False), flush=True)
    print(f"{len(files)} pictures, {(time.time() - start) / max(1, len(files)):.2f} s each on {scorer.device}", file=sys.stderr)
