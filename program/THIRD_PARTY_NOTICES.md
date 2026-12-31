# Third-party notices

FrameForge itself contains only its own files, with the exceptions below. Everything else is downloaded during setup or use
from the people who make it, under their licences.

## Inside FrameForge

- `models/quality/score.py` follows the scorer of ricecake/anime-aesthetic-nafcsd (MIT, Copyright (c) 2026 ricecake), whose
  vision-transformer code comes from openai/CLIP (MIT, Copyright (c) 2021 OpenAI). `fetch.py` puts the full notices beside it.
- `studio/tags.tsv.gz` and its copy `ComfyUI-FrameForge/tags.tsv.gz`: tag names and picture counts read from danbooru.donmai.us (2026-12-26).
- `installer/ChineseSimplified.isl`, `installer/ChineseTraditional.isl`: the setup wizard's own messages in Chinese,
  unmodified from Inno Setup's official repository (github.com/jrsoftware/issrc, tag is-6_7_3, Files/Languages/Unofficial),
  by the translators named at the top of each file.
- `studio/checkpoints.npz`: 8 x 4,096 numbers sampled from each of Stable Diffusion XL base 1.0 (CreativeML Open RAIL++-M),
  Illustrious XL v0.1 (Fair AI Public License 1.0-SD) and Pony Diffusion V6 XL (modified Fair AI Public License 1.0-SD), used
  only to tell which of them a checkpoint comes from.

MIT notice for the parts above:

    Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation
    files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy,
    modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the
    Software is furnished to do so, subject to the following conditions: The above copyright notice and this permission notice
    shall be included in all copies or substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY
    OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR
    PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR
    THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Downloaded during setup or use

| Part | Licence |
|---|---|
| Python 3.12 | PSF License |
| NumPy, PyAV, pywebview, click and others | BSD |
| Pillow | MIT-CMU |
| OpenCV, huggingface_hub, requests | Apache 2.0 |
| ONNX Runtime, Deno, pythonnet, bottle | MIT |
| yt-dlp | Unlicense (its optional dependency mutagen is GPL-2.0-or-later) |
| FFmpeg inside the PyAV and OpenCV packages | LGPL/GPL (PyAV's build includes x264 and x265) |
| NVIDIA CUDA and cuDNN libraries | NVIDIA's software licence agreements |
| gallery-dl (pixiv, separate program) | GPL-2.0 |
| kohya-ss/sd-scripts | Apache 2.0 |
| PyTorch, torchvision | BSD |
| transformers, diffusers, accelerate | Apache 2.0 |
| Anima Base 1.0 | CircleStone Labs Non-Commercial License v1.2 |
| Qwen3 0.6B text encoder, Qwen-Image VAE | Apache 2.0 |
| haruka-tagger | Apache 2.0 |
| deepghs/anime_classification | MIT |
| SigLIP 2 | Apache 2.0 |
| anime-aesthetic-nafcsd, CSD | MIT |
| Stable Diffusion XL base 1.0 | CreativeML Open RAIL++-M |
| Illustrious XL v0.1 | Fair AI Public License 1.0-SD |
| Pony Diffusion V6 XL | modified Fair AI Public License 1.0-SD |

ComfyUI (GPL-3.0) is not included. The FrameForge nodes run inside it.

The CircleStone Model is licensed by CircleStone Labs LLC under the CircleStone Non-Commercial License. Copyright CircleStone Labs LLC.
IN NO EVENT SHALL CIRCLESTONE LABS LLC BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT,
TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH USE OF THIS MODEL.
