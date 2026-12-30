"""Runs one training of train.py from start to end and keeps Windows awake until it is over.

    trainer\\venv\\Scripts\\python train_worker.py loras\\<name>

train.py starts this in the background; it goes on when the page and its window are closed.
After a complete training the LoRAs saved on the way are averaged into <name>-average.safetensors,
the last ones counting most, and the same test pictures are drawn with it.
"""
import argparse
import bisect
import glob
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import time
import types
from pathlib import Path

import recipes
import train
import train_setup

SIGMA = 0.1  # how far back the average reaches, as a share of the training: about 90% comes from the last quarter


def run(*command):
    return subprocess.run([sys.executable, "-u", *map(str, command)], cwd=train_setup.SCRIPTS).returncode


def run_trainer(base, at, *options):
    return run(Path(__file__).resolve(), "--trainer", base, json.dumps(at), *options)


class Stops(int):
    """Stands for the fixed distance between two saves. sd-scripts asks `step % distance`, 0 meaning now, and takes the rest away
    from a step to find the save before it. This answers from a list of steps instead."""
    def __new__(cls, distance, at):
        self = super().__new__(cls, distance)
        self.at = [0, *at]
        return self

    def __rmod__(self, step):
        return step - self.at[bisect.bisect_right(self.at, step) - 1] if step > 0 else 0


def stop_at(at):
    """Lets sd-scripts save and draw at these steps, whatever distance it was told."""
    parse = argparse.ArgumentParser.parse_args

    def parse_args(self, *given, **more):
        said = parse(self, *given, **more)
        for name in ("save_every_n_steps", "sample_every_n_steps"):
            if getattr(said, name, None):
                setattr(said, name, Stops(getattr(said, name), at))
        return said
    argparse.ArgumentParser.parse_args = parse_args


def trainer(base, at, arguments):
    """sd-scripts itself, in its own process. A test picture that does not fit into the GPU memory
    is drawn smaller or left out; without this it would end the whole training."""
    if at:
        stop_at(at)
    about = recipes.BASES[base]
    anima = about["family"] == "anima"
    script = train_setup.SCRIPTS / ("anima_train_network.py" if anima else "sdxl_train_network.py")
    sys.argv, sys.path[0] = [str(script), *arguments], str(script.parent)
    if "--resume" in arguments:
        count_on(script.with_name("train_network.py"))
    import torch
    if anima:
        from library import anima_train_utils as drawing
        called, asked = "_sample_image_inference", 8  # where the prompt stands among what the function is given
    else:
        from library import sampling as drawing
        called, asked = "sample_image_inference", 4
    draw_one = getattr(drawing, called)
    look = [Path(os.environ["FRAMEFORGE_LOOK"])] if os.environ.get("FRAMEFORGE_LOOK") else []

    first = len(train.read_json(look[0].parent / "prompts.json") or []) if look else 0
    calls = [0]

    def careful(*given, **more):
        calls[0] += 1
        if calls[0] > first:  # the pictures from before the first step are over, drawn or not: too late to ask
            look.clear()
        given = list(given)
        vae = given[4] if anima else given[2].vae
        place = vae.device
        # With --fp8_base_unet sd-scripts would draw in float16, which its own bf16 mode refuses. The change to bf16 and back loses nothing.
        unet = None if anima else given[2].unet
        packed = unet is not None and unet.dtype == torch.float8_e4m3fn
        for size in (None, about["small"]):
            if size:
                given[asked] = {**given[asked], "width": size[0], "height": size[1]}
            try:
                if packed:
                    unet.to(torch.bfloat16)
                drawn = draw_one(*given, **more)
                while look:
                    ask(look.pop())
                return drawn
            except torch.OutOfMemoryError:
                print("시험 그림을 그릴 GPU 메모리가 모자랍니다.", "건너뜁니다." if size else "작게 다시 그립니다.", flush=True)
            finally:
                if packed:
                    unet.to(torch.float8_e4m3fn)
            vae.to(place)
            torch.cuda.empty_cache()

    setattr(drawing, called, careful)
    runpy.run_path(str(script), run_name="__main__")


def ask(file):
    """Waits until the person has seen the first test picture and wants to go on, see train.Trainer.command."""
    train.write_json(file, {"waiting": True})
    print("첫 시험 그림을 그렸습니다. 계속할지 기다립니다.", flush=True)
    while (train.read_json(file) or {"waiting": file.parent.exists()})["waiting"]:
        time.sleep(0.5)
    if not file.parent.exists():
        sys.exit("그만두었습니다.")


def count_on(path):
    """When sd-scripts goes on from a state, it counts the steps from the start of the current pass over the pictures,
    not from the start of the training: names, saves and the end would be wrong. This corrects it in memory."""
    text = path.read_text(encoding="utf-8")
    for old, new in (("            for skip_epoch in range(epoch_to_start):  # skip epochs\n",
                      "            steps_done = initial_step // args.gradient_accumulation_steps\n"
                      "            for skip_epoch in range(epoch_to_start):  # skip epochs\n"),
                     ("            global_step = initial_step\n", "            global_step = steps_done\n"),
                     ("range(args.max_train_steps - initial_step)", "range(args.max_train_steps - global_step)")):
        if text.count(old) != 1:
            sys.exit("sd-scripts가 알던 것과 달라 이어서 구울 수 없습니다.")
        text = text.replace(old, new)
    module = types.ModuleType("train_network")
    module.__file__ = str(path)
    sys.modules["train_network"] = module
    exec(compile(text, str(path), "exec"), module.__dict__)


def tidy(folder, keep):
    """Removes states, about 300 MB each, except the newest `keep`."""
    for path in sorted(folder.glob(f"{glob.escape(folder.name)}*-state"), key=lambda p: p.stat().st_mtime, reverse=True)[keep:]:
        shutil.rmtree(path, ignore_errors=True)


def average(folder, name):
    """The averaged LoRA, or None when there is too little to average or it failed."""
    saved = sorted(folder.glob("*.safetensors"), key=lambda p: p.name)
    plan = train.read_json(folder / "plan.json")
    planned = lambda step: step in plan["at"] if plan.get("at") else step % plan["every"] == 0  # not where it was stopped once
    found = {p: re.fullmatch(r"-step(\d+)", p.stem[len(name):]) for p in saved}
    saved = [p for p in saved if found[p] and planned(int(found[p][1])) and train.complete(p)]
    target = folder / f"{name}-average.safetensors"
    if len(saved) < 4 or run("-m", "networks.lora_post_hoc_ema", *saved, "--no_sort", "--sigma_rel", SIGMA,
                             "--output_file", target):
        return None
    return target


def draw(folder, plan, lora, models):
    """Test pictures of a finished LoRA. The trainer draws them before its first step, so it is
    started with that LoRA for a single step on one picture, and what it saves is thrown away."""
    name, base = plan["name"], plan.get("base", "anima")
    work = folder / "average"
    work.mkdir(exist_ok=True)
    try:
        path, about = next(iter(train.read_json(folder / "images.json").items()))
        train.write_json(work / "images.json", {path: about})
        train.write_dataset(work, base, plan.get("resolution", train.RESOLUTION))
        shutil.copy(folder / "prompts.json", work)
        run_trainer(base, None, *train.options(work, name, 1, 1e-9, 1000, 1000, models, True, plan.get("light", 0) if base != "anima" else 0,
                                         base=base, rank=plan.get("rank", train.RANK)), "--network_weights", lora)
        for number, picture in enumerate(sorted((work / "sample").glob(f"{name}_e000000_*.png"))):
            (folder / "sample").mkdir(exist_ok=True)
            os.replace(picture, folder / "sample" / f"{name}_average_{number:02d}.png")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    folder = Path(sys.argv[1]).resolve()
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)  # no sleep while this thread lives
    plan, prompts = train.read_json(folder / "plan.json"), train.read_json(folder / "prompts.json")
    name, base = plan["name"], plan.get("base", "anima")
    models = train_setup.find_models(base)
    if plan.get("model") and Path(plan["model"]).is_file():
        models = {"checkpoint": plan["model"]}  # the one it was begun with, also when another one was chosen since
    code, status = 1, {}
    for resume in [path for _, path in train.states(folder)] or [None]:  # an older state when the newest cannot be read
        if plan.get("look") and not resume and not (folder / "look.json").exists():
            os.environ["FRAMEFORGE_LOOK"] = str(folder / "look.json")
        code = run_trainer(base, plan.get("at"), *train.options(folder, name, plan["steps"], plan["learning_rate"], plan["every"], plan["sample_every"],
                                          models, bool(prompts), plan.get("light", 0), True, resume, base, plan.get("rank", train.RANK)))
        os.environ.pop("FRAMEFORGE_LOOK", None)
        status = train.read_json(folder / f"{name}_run" / "status.json") or {}
        if not code or (status.get("progress") or {}).get("global_step") or "memory" in str(status.get("error")):
            break
    if code or status.get("state") != "finished":
        tidy(folder, 2 if code else 1)
        return code
    tidy(folder, 0)
    lora = average(folder, name)
    if lora and prompts:
        draw(folder, plan, lora, models)
    return 0


if __name__ == "__main__":
    if sys.argv[1] == "--trainer":
        trainer(sys.argv[2], json.loads(sys.argv[3]), sys.argv[4:])
    else:
        sys.exit(main())
