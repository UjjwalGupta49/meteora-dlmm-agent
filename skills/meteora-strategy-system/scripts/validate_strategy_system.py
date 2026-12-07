#!/usr/bin/env python3
from pathlib import Path
import json, subprocess, sys
ROOT=Path(__file__).resolve().parents[3]
required=[ROOT/'skills/meteora-strategy-system/SKILL.md', ROOT/'skills/meteora-strategy-system/references/strategy-cards.md', ROOT/'config/strategy_registry.json']
missing=[str(p) for p in required if not p.exists()]
summary={}
if not missing:
    cp=subprocess.run(['python3','scripts/strategy_registry.py','--print-summary'],cwd=ROOT,text=True,capture_output=True,timeout=30)
    summary={'exit_code':cp.returncode,'stdout':cp.stdout[:4000],'stderr':cp.stderr[:1000]}
print(json.dumps({'ok':not missing and summary.get('exit_code')==0,'missing':missing,'registry_summary':summary},indent=2))
sys.exit(0 if not missing and summary.get('exit_code')==0 else 1)
