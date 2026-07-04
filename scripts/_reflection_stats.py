#!/usr/bin/env python3
"""One-off reflection stats; safe to delete after cron run."""
import json
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
LAST_REF_TS = 1783115323703

def rows(p):
    out = []
    for line in (ROOT / p).read_text().splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out

def pkt_ts(r):
    p = r.get("packet") or r
    return p.get("ts_ms") or 0

snap = rows("history/market_snapshots.jsonl")
snap.sort(key=pkt_ts)
n = len(snap)
wake_true = 0
wake_reasons = Counter()
for r in snap:
    w = r.get("wake") or {}
    if w.get("wakeAgent"):
        wake_true += 1
    for reason in w.get("reasons") or []:
        wake_reasons[reason.get("code", "?")] += 1

dec = rows("logs/decisions.jsonl")
actions = Counter()
for d in dec:
    a = d.get("action") or (d.get("decision") or {}).get("action")
    if a:
        actions[a] += 1

live_submit = confirmed = 0
for e in rows("logs/executions.jsonl"):
    sub = e.get("submitted") is True or (e.get("result") or {}).get("submitted") is True
    conf = (
        e.get("confirmed") is True
        or (e.get("result") or {}).get("confirmed") is True
        or e.get("status") == "confirmed"
    )
    if sub:
        live_submit += 1
    if conf:
        confirmed += 1

ledger = rows("history/position_ledger.jsonl")
closed_since = [
    r
    for r in ledger
    if r.get("status") == "closed"
    and (r.get("last_seen_ms") or r.get("closed_at_ms") or 0) > LAST_REF_TS
]

grades = 0
for line in (ROOT / "history/prediction_grades.jsonl").read_text().splitlines():
    if line.strip():
        try:
            g = json.loads(line)
            if (g.get("ts_ms") or 0) > LAST_REF_TS:
                grades += 1
        except Exception:
            pass

print(
    json.dumps(
        {
            "snapshots": n,
            "wake_rate": round(wake_true / n, 4) if n else 0,
            "top_wake_reasons": wake_reasons.most_common(12),
            "action_counts": dict(actions),
            "live_submits": live_submit,
            "confirmed": confirmed,
            "closed_since_ref": len(closed_since),
            "closed_positions": [
                {
                    "position": r.get("position", "")[:8],
                    "strategy_id": r.get("strategy_id"),
                    "active_time_pct": r.get("active_time_pct"),
                    "fees": r.get("fees_observed_usd"),
                    "pnl": r.get("realized_pnl_estimate_usd"),
                }
                for r in closed_since
            ],
            "predictions_graded_since_ref": grades,
        }
    )
)