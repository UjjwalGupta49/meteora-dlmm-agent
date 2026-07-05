#!/usr/bin/env python3
"""Validate, smooth, and grade advisory market posture artifacts."""
from __future__ import annotations
import argparse, json, os, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGIMES = {"bull", "bear", "chop"}
STATE_REGIMES = REGIMES | {"neutral"}
OPS = {"<", "<=", ">", ">=", "=="}
DEFAULT_SMOOTHING = {"default_ceiling": 0.5, "max_raise_per_update": 0.15, "min_dwell_hours": 24, "raise_confirmations": 2}
STALE_GRACE_HOURS = 6
STALE_DECAY_HOURS = 24
POSTURE_TTL_MS = 12 * 3_600_000
CLAIM_HORIZON_MS = 7 * 24 * 3_600_000
COMPUTE_HTF_FIELDS = [
    "coverage_days", "return_7d_pct", "return_30d_pct", "price_vs_ma50_pct",
    "price_vs_ma200_pct", "ma50_slope_20d_pct", "drawdown_from_90d_high_pct",
    "realized_vol_30d_pct",
]
def _path(v) -> Path:
    p = Path(v)
    return p if p.is_absolute() else ROOT / p
def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
def _int(v):
    return int(v) if isinstance(v, int) and not isinstance(v, bool) else None
def _clamp01(v):
    return min(max(float(v), 0.0), 1.0)
def _smoothing(config) -> dict:
    s = dict(DEFAULT_SMOOTHING)
    if isinstance(config, dict):
        s.update({k: config[k] for k in s if config.get(k) is not None})
    s["default_ceiling"] = _clamp01(_num(s["default_ceiling"]) if _num(s["default_ceiling"]) is not None else 0.5)
    s["max_raise_per_update"] = max(0.0, _num(s["max_raise_per_update"]) or 0.0)
    s["min_dwell_hours"] = max(0.0, _num(s["min_dwell_hours"]) or 0.0)
    s["raise_confirmations"] = max(1, _int(s["raise_confirmations"]) or 2)
    return s
def default_view(smoothing=None) -> dict:
    return {"regime": "neutral", "ceiling": _smoothing(smoothing)["default_ceiling"], "source": "default_stale"}
def load_raw(path) -> dict | None:
    try:
        if not Path(path).exists():
            return None
        raw = json.loads(Path(path).read_text())
        return raw if isinstance(raw, dict) else None
    except Exception:
        return None
def validate(raw, now_ms: int) -> tuple[bool, list[str]]:
    if not isinstance(raw, dict):
        return False, ["raw_not_object"]
    errors: list[str] = []
    if raw.get("schema_version") != 1:
        errors.append("schema_version")
    w, u = _int(raw.get("written_at_ms")), _int(raw.get("valid_until_ms"))
    if w is None:
        errors.append("written_at_ms")
    if u is None:
        errors.append("valid_until_ms")
    if w is not None and u is not None:
        if u <= w:
            errors.append("valid_until_must_exceed_written_at")
        if u <= now_ms:
            errors.append("expired")
    if raw.get("regime") not in REGIMES:
        errors.append("regime")
    c = _num(raw.get("deployment_ceiling_fraction"))
    if c is None or c < 0.0 or c > 1.0:
        errors.append("deployment_ceiling_fraction")
    claims = raw.get("claims", [])
    if not isinstance(claims, list):
        errors.append("claims")
    else:
        for i, claim in enumerate(claims):
            p = f"claims[{i}]"
            if not isinstance(claim, dict):
                errors.append(p)
                continue
            if not isinstance(claim.get("metric"), str) or not claim.get("metric"):
                errors.append(f"{p}.metric")
            if claim.get("op") not in OPS:
                errors.append(f"{p}.op")
            if _num(claim.get("value")) is None:
                errors.append(f"{p}.value")
            if _int(claim.get("grade_at_ms")) is None:
                errors.append(f"{p}.grade_at_ms")
    return not errors, errors
def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, sort_keys=True, indent=1) + "\n")
    os.replace(tmp, path)
def effective(path, state_path, now_ms: int, smoothing=None) -> dict:
    smoothing = _smoothing(smoothing)
    raw = load_raw(path)
    ok, errors = validate(raw, now_ms)
    if not ok:
        if errors == ["expired"]:
            state = load_raw(Path(state_path)) or {}
            frozen = _num(state.get("ceiling"))
            fallback = _num(raw.get("deployment_ceiling_fraction"))
            frozen = _clamp01(frozen if frozen is not None else (fallback if fallback is not None else smoothing["default_ceiling"]))
            regime = state["regime"] if state.get("regime") in REGIMES else raw["regime"]
            age_ms = now_ms - int(raw["valid_until_ms"])
            grace_ms = STALE_GRACE_HOURS * 3_600_000
            if age_ms <= grace_ms:
                ceiling, source = frozen, "stale_frozen"
            else:
                decay_ms = STALE_DECAY_HOURS * 3_600_000
                progress = min(max((age_ms - grace_ms) / decay_ms, 0.0), 1.0)
                ceiling = frozen + (smoothing["default_ceiling"] - frozen) * progress
                source = "stale_decay"
            return {"regime": regime, "ceiling": ceiling, "source": source}
        return default_view(smoothing)
    state_path = Path(state_path)
    state = load_raw(state_path) or {}
    current = _num(state.get("ceiling"))
    current = _clamp01(current if current is not None else smoothing["default_ceiling"])
    target, written_at = float(raw["deployment_ceiling_fraction"]), int(raw["written_at_ms"])
    new_write = _int(state.get("last_written_at_ms")) != written_at
    streak = _int(state.get("candidate_streak")) or 0
    if target < current:
        ceiling, streak = target, 0
    elif target > current:
        streak = streak + 1 if new_write else streak
        ceiling, streak = (min(target, current + smoothing["max_raise_per_update"]), 0) if streak >= smoothing["raise_confirmations"] else (current, streak)
    else:
        ceiling, streak = current, 0 if new_write else streak
    raw_regime = raw["regime"]
    has_regime = state.get("regime") in STATE_REGIMES
    regime = state["regime"] if has_regime else raw_regime
    last_flip_ms = _int(state.get("last_flip_ms")) if has_regime else now_ms
    last_flip_ms = now_ms if last_flip_ms is None else last_flip_ms
    if raw_regime != regime and now_ms - last_flip_ms >= int(smoothing["min_dwell_hours"] * 3_600_000):
        regime, last_flip_ms = raw_regime, now_ms
    _write_json(state_path, {
        "schema_version": 1, "ceiling": ceiling, "regime": regime,
        "last_flip_ms": last_flip_ms, "last_written_at_ms": written_at,
        "candidate_streak": streak, "updated_at_ms": now_ms,
    })
    return {"regime": regime, "ceiling": ceiling, "source": "smoothed"}
def _jsonl(path: Path):
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        try:
            yield json.loads(line)
        except Exception:
            continue
def _append_jsonl(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(row, sort_keys=True) + "\n")
def _grade_key(row: dict):
    w, g, m = _int(row.get("written_at_ms")), _int(row.get("grade_at_ms")), row.get("metric")
    return (w, m, g) if w is not None and isinstance(m, str) and g is not None else None
def _metric_value(source, metric: str):
    if callable(source):
        try:
            return source(metric)
        except Exception:
            return None
    pkt = source.get("packet") if isinstance(source, dict) and isinstance(source.get("packet"), dict) else source
    htf = (((pkt or {}).get("derived") or {}).get("market") or {}).get("htf") or {}
    return htf.get(metric) if isinstance(htf, dict) else None
def _compare(op: str, actual: float, threshold: float) -> bool | None:
    return {"<": actual < threshold, "<=": actual <= threshold, ">": actual > threshold, ">=": actual >= threshold, "==": actual == threshold}.get(op)
def grade_due_claims(posture_path, htf_getter_or_packet, grades_path, now_ms: int) -> tuple[list[dict], dict]:
    raw = load_raw(posture_path)
    if not isinstance(raw, dict):
        return [], {"graded_total": 0, "hits": 0, "misses": 0, "ungradable": 0}
    seen = {key for key in (_grade_key(row) for row in _jsonl(Path(grades_path)) or []) if key}
    written_at, rows = _int(raw.get("written_at_ms")), []
    claims = raw.get("claims") if isinstance(raw.get("claims"), list) else []
    for claim in claims:
        grade_at = _int(claim.get("grade_at_ms")) if isinstance(claim, dict) else None
        metric = claim.get("metric") if isinstance(claim, dict) else None
        if written_at is None or not isinstance(metric, str) or grade_at is None or grade_at > now_ms:
            continue
        key = (written_at, metric, grade_at)
        if key in seen:
            continue
        op, threshold = claim.get("op"), _num(claim.get("value"))
        actual = _num(_metric_value(htf_getter_or_packet, metric))
        hit = _compare(str(op), actual, threshold) if actual is not None and threshold is not None else None
        row = {
            "ts_ms": now_ms, "written_at_ms": written_at, "metric": metric,
            "op": op, "value": threshold, "grade_at_ms": grade_at,
            "realized_value": actual,
            "outcome": "ungradable" if hit is None else ("hit" if hit else "miss"),
        }
        _append_jsonl(Path(grades_path), row)
        rows.append(row)
        seen.add(key)
    summary = {
        "graded_total": len(rows),
        "hits": sum(1 for r in rows if r["outcome"] == "hit"),
        "misses": sum(1 for r in rows if r["outcome"] == "miss"),
        "ungradable": sum(1 for r in rows if r["outcome"] == "ungradable"),
    }
    return rows, summary
def _htf_numbers(packet: dict) -> tuple[dict, list[str]]:
    htf = (((packet or {}).get("derived") or {}).get("market") or {}).get("htf") or {}
    if not isinstance(htf, dict):
        htf = {}
    numbers, missing = {}, []
    for field in COMPUTE_HTF_FIELDS:
        value = _num(htf.get(field))
        if value is None:
            missing.append(field)
        else:
            numbers[field] = value
    return numbers, missing
def compute_posture(packet_path, posture_path, now_ms: int) -> tuple[bool, dict]:
    numbers, missing = _htf_numbers(load_raw(packet_path) or {})
    if missing:
        return False, {"ok": False, "error": "missing_htf_fields", "fields": missing}
    if numbers["coverage_days"] < 50:
        return False, {"ok": False, "error": "insufficient_coverage", "coverage_days": numbers["coverage_days"]}

    bull_votes = sum([numbers["price_vs_ma50_pct"] > 0, numbers["ma50_slope_20d_pct"] > 0, numbers["return_30d_pct"] > 0])
    bear_votes = sum([numbers["price_vs_ma50_pct"] < 0, numbers["ma50_slope_20d_pct"] < 0, numbers["return_30d_pct"] < 0])
    if bull_votes >= 2 and numbers["drawdown_from_90d_high_pct"] > -15:
        regime, ceiling, bias, confidence = "bull", 0.7, "hype", 0.65
        claim = {"metric": "price_vs_ma200_pct", "op": ">", "value": 0, "grade_at_ms": now_ms + CLAIM_HORIZON_MS}
    elif bear_votes >= 2:
        regime, ceiling, bias, confidence = "bear", 0.35, "usdc", 0.65
        claim = {"metric": "price_vs_ma50_pct", "op": "<", "value": 0, "grade_at_ms": now_ms + CLAIM_HORIZON_MS}
    else:
        regime, ceiling, bias, confidence = "chop", 0.5, "neutral", 0.55
        claim = {"metric": "return_7d_pct", "op": "<=", "value": 10, "grade_at_ms": now_ms + CLAIM_HORIZON_MS}

    doc = {
        "schema_version": 1,
        "written_at_ms": now_ms,
        "valid_until_ms": now_ms + POSTURE_TTL_MS,
        "regime": regime,
        "deployment_ceiling_fraction": ceiling,
        "inventory_bias": bias,
        "confidence": confidence,
        "rationale": [
            f"bull_votes={bull_votes}/3 and bear_votes={bear_votes}/3 from price_vs_ma50_pct={numbers['price_vs_ma50_pct']:.2f}, ma50_slope_20d_pct={numbers['ma50_slope_20d_pct']:.2f}, return_30d_pct={numbers['return_30d_pct']:.2f}.",
            f"drawdown_from_90d_high_pct={numbers['drawdown_from_90d_high_pct']:.2f}; coverage_days={numbers['coverage_days']:.0f}.",
        ],
        "claims": [claim],
        "evidence": numbers,
        "author": "deterministic",
    }
    _write_json(Path(posture_path), doc)
    return True, {"ok": True, "regime": regime, "deployment_ceiling_fraction": ceiling, "inventory_bias": bias}
def _policy_smoothing(path: Path) -> dict:
    raw = load_raw(path) or {}
    return raw.get("posture_smoothing") if isinstance(raw.get("posture_smoothing"), dict) else {}
def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    show = sub.add_parser("show")
    show.add_argument("--posture", default="research/market_posture.json")
    show.add_argument("--state", default="state/posture_smoother.json")
    show.add_argument("--policy", default="config/risk_policy.json")
    show.add_argument("--now-ms", type=int)
    grade = sub.add_parser("grade")
    grade.add_argument("--posture", default="research/market_posture.json")
    grade.add_argument("--packet", default="state/latest_market_packet.json")
    grade.add_argument("--out", default="research/posture_grades.jsonl")
    grade.add_argument("--now-ms", type=int)
    compute = sub.add_parser("compute")
    compute.add_argument("--packet", default="state/latest_market_packet.json")
    compute.add_argument("--posture", default="research/market_posture.json")
    compute.add_argument("--now-ms", type=int)
    args = ap.parse_args()
    now_ms = args.now_ms if args.now_ms is not None else int(time.time() * 1000)
    if args.cmd == "show":
        view = effective(_path(args.posture), _path(args.state), now_ms, _policy_smoothing(_path(args.policy)))
        print(json.dumps(view, sort_keys=True))
    elif args.cmd == "grade":
        _, summary = grade_due_claims(_path(args.posture), load_raw(_path(args.packet)) or {}, _path(args.out), now_ms)
        print(json.dumps({"ok": True, **summary}, sort_keys=True))
    else:
        _, result = compute_posture(_path(args.packet), _path(args.posture), now_ms)
        print(json.dumps(result, sort_keys=True))
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
