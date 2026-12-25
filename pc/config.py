"""Everything that is different on each PC, written by the setup window into data/config.json."""
import json, os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("JARVIS_TEST_DATA") or ROOT / "data")
FIRST = {"model": None,                                 # the Ollama model that does the thinking; None = a paid AI only
         "ollama": "http://127.0.0.1:11434",
         "app": "phone.jarvis.app", "runner": "phone.jarvis.hands",      # the names both apps were signed with
         "port": 8866}


def load(name="config.json"):
    try:
        got = json.loads((DATA / name).read_text("utf-8"))
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def save(name, value):
    DATA.mkdir(exist_ok=True)
    tmp = DATA / (name + ".tmp")
    tmp.write_text(json.dumps(value, indent=1), "utf-8")
    tmp.replace(DATA / name)


def get(key):
    return {**FIRST, **load()}[key]


def put(**new):
    save("config.json", {**load(), **new})
