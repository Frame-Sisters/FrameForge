"""Downloads the quality scorer into the folder of this file and keeps only the parts it needs, at half precision.

Run once with a Python that has torch, safetensors and huggingface_hub. No login, no code from the model pages.
  vision.safetensors  picture half of google/siglip2-so400m-patch16-naflex (Apache-2.0)
  style.safetensors   CSD style model, converted by ricecake/anime-aesthetic-nafcsd (MIT)
  head.safetensors    the score itself, ricecake/anime-aesthetic-nafcsd (MIT)
"""
import hashlib
import shutil
import sys
from pathlib import Path

import torch
from huggingface_hub import HfApi, hf_hub_download
from safetensors import safe_open
from safetensors.torch import save_file

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import homes  # noqa: E402

HERE = homes.MODELS / "quality"
PARTS = HERE / "download"  # removed at the end
GOOGLE = "google/siglip2-so400m-patch16-naflex", "cc24074f717b612951c2dead130904ab9b65a81e"
SCORER = "ricecake/anime-aesthetic-nafcsd", "528433d4380be39baa4c23c01fa79ca0173c2221"


def get(source, name):
    """Download one file of a fixed version and compare it with the checksum that Hugging Face lists."""
    repo, version = source
    path = Path(hf_hub_download(repo, name, revision=version, local_dir=PARTS / repo.replace("/", "_"), token=False))
    listed = HfApi().get_paths_info(repo, [name], revision=version, token=False)[0].lfs
    if listed:
        with path.open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != listed.sha256:
                raise SystemExit(f"checksum differs: {repo}/{name}")
    return path


def main():
    names = [f.path for f in HfApi().list_repo_tree(GOOGLE[0], revision=GOOGLE[1], token=False)]
    vision = {}
    for name in names:
        if name.endswith(".safetensors"):
            with safe_open(get(GOOGLE, name), "pt") as weights:
                for key in weights.keys():
                    if key.startswith("vision_model."):
                        vision[key] = weights.get_tensor(key).to(torch.float16).contiguous()
    save_file(vision, HERE / "vision.partial")  # gets its name last: it is what says "installed"
    with safe_open(get(SCORER, "csd/csd_vit_l_style_fp32.safetensors"), "pt") as weights:
        save_file({key: weights.get_tensor(key).to(torch.float16).contiguous() for key in weights.keys()},
                  HERE / "style.safetensors")
    for source, name, target in ((GOOGLE, "config.json", "config.json"),
                                 (GOOGLE, "preprocessor_config.json", "preprocessor_config.json"),
                                 (SCORER, "heads/aesthetic.safetensors", "head.safetensors"),
                                 (SCORER, "LICENSE", "LICENSE"),
                                 (SCORER, "THIRD_PARTY_NOTICES.md", "THIRD_PARTY_NOTICES.md")):
        shutil.copyfile(get(source, name), HERE / target)
    (HERE / "vision.partial").replace(HERE / "vision.safetensors")
    shutil.rmtree(PARTS)
    print("done:", ", ".join(f"{p.name} {p.stat().st_size / 1e6:.0f} MB" for p in sorted(HERE.glob("*.safetensors"))))


if __name__ == "__main__":
    main()
