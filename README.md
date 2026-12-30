# FrameForge

<p align="center">
  <a href="https://github.com/Frame-Sisters/FrameForge/releases/latest/download/FrameForge-Setup.exe"><img src=".github/download-en.png" width="340" alt="Download FrameForge for Windows"></a>
</p>

<p align="center"><b>Free. Click the button above and the installer downloads right away.</b> Version 1.0.0 · Windows 10 (1809 or later) or 11, 64-bit · the installer is about 12 MB and downloads the rest while installing.</p>

<p align="center"><sub><a href="https://github.com/Frame-Sisters/FrameForge/issues/new/choose">Report a problem</a> · In FrameForge, the <b>Copy error info</b> button at the bottom left copies what to paste.</sub></p>

> **A blue "Windows protected your PC" box may appear.** The installer is not code-signed. Click **More info**, then **Run anyway**.

> **If Smart App Control is on, Windows 11 may block the installer** because it is not code-signed, and there is no exception for a single app. To install, you have to turn it off for the whole PC: Windows Security > App & browser control > Smart App Control. This lowers protection for every app, and it is your choice. Recent Windows updates let you turn it back on without reinstalling Windows, though some PCs cannot ([Microsoft's page](https://support.microsoft.com/en-us/topic/what-is-smart-app-control-285ea03d-fa88-4d56-882e-6698afdb7003)).

**English** · [한국어](README.ko.md) · [日本語](README.ja.md) · [Español](README.es.md) · [简体中文](README.zh-Hans.md) · [繁體中文](README.zh-Hant.md)

![The three Frame Sisters](program/manual/img/sisters.png)

A Windows program that takes you from collecting pictures to approving a LoRA in one window. Made for people training their first LoRA.

1. **Collect** from YouTube, pixiv, Danbooru or your own folder
2. **Clean up**: cut borders, split long pictures
3. **First pick**
4. **Tagging**
5. **Final selection**
6. **Training**: Anima, Illustrious, SDXL, Pony
7. **Compare & approve**: approved LoRAs show up in ComfyUI

Also included: **Frame Search**, a ranking of characters (you can leave it out when installing), and **Frame Brush**, drawing nodes for ComfyUI.

![Artist list, the first screen](program/manual/img/en/shot-home.webp)

*Artist list, the first screen*

![Training: progress bar and samples (example data)](program/manual/img/en/shot-s6-run.webp)

*Training: progress bar and samples (example data)*

![Compare & approve (example data)](program/manual/img/en/shot-s7.webp)

*Compare & approve (example data)*

## Frame Search

A program that ranks the characters people are drawing a lot.

![A Frame Search ranking screen (example data)](program/manual/img/en/shot-fs.webp)

- See the Danbooru or pixiv ranking by period
- Press **Get from Danbooru** on a character you like and its tag goes straight into FrameForge

You can leave it out when installing. Open it with **Frame Search** in the Start menu.

## Frame Brush

A set of nodes for writing tags in boxes, stacking LoRAs and drawing pictures inside ComfyUI. If you already use ComfyUI, here it is, try it.

![Frame Brush (4in1) in ComfyUI](program/manual/img/en/shot-brush.webp)

- **Brush Prompt**: positive and negative tags in separate boxes
- **Brush LoRA**: several LoRAs, each with its strength
- **Brush Picture**: draw, with seed and size
- **Brush XY Lab**: compare settings in a grid
- **Brush Korean**: turns a scene written in Korean into English sentences

Tick **FrameForge nodes for ComfyUI** in the installer, restart ComfyUI and open the **Frame Brush (4in1)** template. With the source code, you can also copy the `program\ComfyUI-FrameForge` folder into ComfyUI's `custom_nodes` (this does not download any models).

**Brush Korean** needs its own translation model (about 5.2 GB by default). The first time you press it, it tells you which files to get and where to put them.

## Requirements

- Windows 10 (1809 or later) or 11, 64-bit
- An NVIDIA graphics card for training and quality scores (tested on an RTX 5080 16GB; there are 8 GB and 12 GB settings, but they have not been tested on real cards of those sizes)
- Disk space: about 3.3 GB for the program, about 13 GB more for LoRA training, about 1.4 GB more for quality scores (about 8 GB free needed while installing them), about 7 GB for each other base model

## Installing

1. Run `FrameForge-Setup.exe`. Before installing it shows what will be installed, why, and how big it is. The installer is in English, 한국어, 日本語, Español, 简体中文 and 繁體中文.
2. Choose the parts you need (training, quality scores, ComfyUI nodes). Install ComfyUI first if you want the nodes.
3. If installation is interrupted, choose "FrameForge setup (again)" in the Start menu.

Without the installer: `powershell -ExecutionPolicy Bypass -File program\installer\setup.ps1 -Train`

To uninstall, use "Uninstall FrameForge" in the Start menu. Uninstalling keeps your pictures, training data and LoRAs in the folder.

## Manual

Double-click [`manual/index.html`](program/manual/index.html) in the install folder; it opens without the internet. It goes from installation to your first LoRA. Pick the language at the top (English, 한국어, 日本語, Español, 简体中文, 繁體中文); the screenshots follow the language you pick. For the reasoning behind the recommended values, memory settings and file locations, open the last chapter, "For experts".

## Licence

MIT, Copyright (c) 2026 Bissu ([LICENSE](LICENSE)). Downloaded models and tools keep their own terms ([THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)). The Anima model and LoRAs made with it are for non-commercial use.

Respecting the rights to downloaded pictures, each site's terms and each model's licence is your responsibility.
