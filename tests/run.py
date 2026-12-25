"""Run every check. No phone, no AI, no internet."""
import subprocess, sys
from pathlib import Path

bad = []
for f in sorted(Path(__file__).parent.glob("test_*.py")):
    r = subprocess.run([sys.executable, "-B", str(f)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(("ok   " if r.returncode == 0 else "BAD  ") + f.stem, flush=True)
    if r.returncode:
        bad.append(f.stem)
        print((r.stdout + r.stderr)[-3000:])
sys.exit(1 if bad else 0)
