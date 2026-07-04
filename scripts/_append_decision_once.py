#!/usr/bin/env python3
import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
rec = json.loads((ROOT / "state/_decision_tmp.json").read_text())
proc = subprocess.run(
    [sys.executable, str(ROOT / "scripts/journal.py"), "decisions", "--json", json.dumps(rec)],
    cwd=ROOT,
    capture_output=True,
    text=True,
)
print(proc.stdout)
print(proc.stderr, file=sys.stderr)
sys.exit(proc.returncode)