"""Where everything lies.

In a folder tidied into parts, the code is in app\\ and the person's own things are in data\\ beside it.
Without that (the public copy) everything lies together with the code, as it always did.
"""
from pathlib import Path

APP = Path(__file__).resolve().parent
SPLIT = APP.name == "app" and (APP.parent / "data").is_dir()
ROOT = APP.parent if SPLIT else APP
DATA = ROOT / "data" if SPLIT else APP            # artists, datasets, LoRAs, settings
YOUTUBE = DATA / "youtube" if SPLIT else APP      # the channel collected first: its artist.json says "base": "."
MODELS = ROOT / "models"
TRAINER = ROOT / "trainer"


def base(name):
    """The folder behind "base" in an artist.json."""
    return (YOUTUBE if name == "." else DATA / name).resolve()


def datasets(folder):
    """The datasets folder that goes with a base folder."""
    return DATA / "datasets" if Path(folder).resolve() == YOUTUBE.resolve() else Path(folder) / "datasets"
