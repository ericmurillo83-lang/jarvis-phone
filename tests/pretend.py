"""A made-up household for the checks. Import this first: nothing here touches your own data folder or your phone."""
import os, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pc"))
import config

config.DATA = Path(os.environ.get("JARVIS_TEST_DATA") or tempfile.mkdtemp())
os.environ["JARVIS_TEST_DATA"] = str(config.DATA)       # programs started by a check see the same household
config.put(model="pretend-model")
config.save("contacts.json", {"me": {"cousin": "Cousin Alex", "alex": "Cousin Alex"}})
