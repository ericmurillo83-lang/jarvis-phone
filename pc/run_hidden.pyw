"""Keeps the helper running with no window. Requests and answers are never logged, only starts and crashes."""
import os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "logs" / "helper.log"
LOG.parent.mkdir(exist_ok=True)
while True:
    if LOG.exists() and LOG.stat().st_size > 1_000_000:
        LOG.replace(LOG.with_suffix(".old.log"))
    with open(LOG, "a", encoding="utf-8") as log:
        print(time.strftime("%Y-%m-%d %H:%M:%S"), "starting", file=log, flush=True)
        began = time.time()
        code = subprocess.call([str(Path(sys.executable).with_name("python.exe")), "-B", str(ROOT / "pc/hands_server.py")], cwd=ROOT,
                               stdin=subprocess.DEVNULL, stdout=log, stderr=log, creationflags=subprocess.CREATE_NO_WINDOW)
        print(time.strftime("%Y-%m-%d %H:%M:%S"), "ended with", code, file=log, flush=True)
    time.sleep(5 if time.time() - began > 60 else 30)
