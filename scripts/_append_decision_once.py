#!/usr/bin/env python3
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.journal import append

record = json.loads(Path("/tmp/decision.json").read_text())
append("decisions", record)
print(json.dumps({"ok": True}))