#!/usr/bin/env python3
"""Feature lab: predicate-based hypothesis evaluation.

A candidate is testable only if it carries a machine-checkable `predicate`
over snapshot features, e.g.:

  {"id": "...", "status": "candidate", "feature_family": "fee_velocity",
   "hypothesis": "High fee velocity with flat RSI marks fee-rich chop",
   "predicate": {"all": [
       {"field": "fee_velocity_usd_per_hour", "op": ">", "value": 500},
       {"field": "rsi", "op": "<", "value": 60}]}}

Each snapshot is labeled predicate-true or predicate-false, then compared on a
forward-window outcome: risk-adjusted fee velocity
(mean forward position fee velocity when the book is deployed, otherwise pool
fee velocity, divided by (1 + mean forward |5m return| in percent)).
The score is the normalized lift of true-snapshots over false-snapshots.
A hypothesis that doesn't separate outcomes scores ~0 and is not promoted —
unlike the previous implementation, where the score was computed from global
dataset averages and every fee_velocity candidate scored 1.0.

Supported predicate fields (flattened from packet.derived):
  return_5m_bps, return_15m_bps, return_1h_bps, rsi, rsi_slope,
  macd_histogram_delta, volume_growth_ratio, fee_velocity_usd_per_hour,
  fee_velocity_change_pct, position_fee_velocity_usd_per_hour,
  source_disagreement_bps, position_count, any_position_econ_oor
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUPPORTED_FEATURE_FAMILIES = {"fee_velocity", "volatility_regime", "indicator_context", "range_risk", "market_context"}
PREDICATE_OPS = {">", ">=", "<", "<=", "==", "!="}
FORWARD_WINDOW = 12  # snapshots (~1 hour at 5-minute cadence)
MIN_GROUP = 25       # minimum snapshots on EACH side of the predicate split


def now_ms():
    return int(time.time() * 1000)


def load_json(path, default):
    p = ROOT / path
    try:
        text = p.read_text()
        return json.loads(text) if text.strip() else default
    except Exception:
        return default


def write_json(path, data):
    p = ROOT / path
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    tmp.replace(p)


def read_jsonl(path):
    p = ROOT / path
    rows = []
    if not p.exists():
        return rows
    with p.open() as f:  # stream: this file can be tens of MB
        for line in f:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            if isinstance(row, dict):
                rows.append(row)
    return rows


def packet_from_row(row):
    return row.get("packet") if isinstance(row.get("packet"), dict) else row


def valid_snapshots(history_rows):
    packets = []
    for row in history_rows:
        packet = packet_from_row(row)
        if isinstance(packet, dict) and isinstance(packet.get("ts_ms"), int):
            packets.append((packet, row.get("wake") if isinstance(row.get("wake"), dict) else {}))
    packets.sort(key=lambda pw: pw[0]["ts_ms"])
    return packets


def extract_features(packet):
    derived = packet.get("derived") or {}
    market = derived.get("market") or {}
    fee = derived.get("fee_generation") or {}
    positions = derived.get("positions") or []
    returns = market.get("price_returns_bps") or {}
    rsi = market.get("rsi") or {}
    macd = market.get("macd") or {}
    return {
        "return_5m_bps": returns.get("5m"),
        "return_15m_bps": returns.get("15m"),
        "return_1h_bps": returns.get("1h"),
        "rsi": rsi.get("current"),
        "rsi_slope": rsi.get("slope"),
        "macd_histogram_delta": macd.get("histogram_delta"),
        "volume_growth_ratio": market.get("volume_growth_ratio"),
        "fee_velocity_usd_per_hour": fee.get("fee_velocity_usd_per_hour"),
        "fee_velocity_change_pct": fee.get("fee_velocity_change_pct"),
        "position_fee_velocity_usd_per_hour": fee.get("position_fee_velocity_usd_per_hour"),
        "source_disagreement_bps": derived.get("price_source_disagreement_bps"),
        "position_count": len(positions),
        "any_position_econ_oor": any(bool(p.get("economically_out_of_range")) for p in positions),
    }


def _leaf_predicate_ok(pred):
    return (
        isinstance(pred, dict)
        and isinstance(pred.get("field"), str)
        and pred.get("op") in PREDICATE_OPS
        and "value" in pred
    )


def predicate_valid(pred):
    if not isinstance(pred, dict):
        return False
    if "all" in pred:
        clauses = pred["all"]
        return isinstance(clauses, list) and bool(clauses) and all(_leaf_predicate_ok(c) for c in clauses)
    return _leaf_predicate_ok(pred)


def eval_leaf(pred, features):
    left = features.get(pred["field"])
    right = pred["value"]
    if left is None:
        return None
    try:
        if pred["op"] == ">":
            return left > right
        if pred["op"] == ">=":
            return left >= right
        if pred["op"] == "<":
            return left < right
        if pred["op"] == "<=":
            return left <= right
        if pred["op"] == "==":
            return left == right
        if pred["op"] == "!=":
            return left != right
    except TypeError:
        return None
    return None


def eval_predicate(pred, features):
    if "all" in pred:
        results = [eval_leaf(c, features) for c in pred["all"]]
        if any(r is None for r in results):
            return None
        return all(results)
    return eval_leaf(pred, features)


def is_testable_candidate(candidate):
    family = candidate.get("feature_family")
    hypothesis = str(candidate.get("hypothesis") or "").strip()
    if family not in SUPPORTED_FEATURE_FAMILIES:
        return False
    if not hypothesis or len(hypothesis) < 24:
        return False
    return predicate_valid(candidate.get("predicate"))


def forward_outcomes(packets, window=FORWARD_WINDOW):
    """Per snapshot index: risk-adjusted fee outcome over the next `window` snapshots."""
    feats = [extract_features(p) for p, _ in packets]
    outcomes = []
    for i in range(len(packets)):
        fwd = feats[i + 1: i + 1 + window]
        if len(fwd) < window:
            outcomes.append(None)
            continue
        pool_fees = [f["fee_velocity_usd_per_hour"] for f in fwd if isinstance(f.get("fee_velocity_usd_per_hour"), (int, float))]
        position_fees = [f["position_fee_velocity_usd_per_hour"] for f in fwd if isinstance(f.get("position_fee_velocity_usd_per_hour"), (int, float))]
        use_position = len(position_fees) >= (window / 2) and any(fee > 0 for fee in position_fees)
        fees = position_fees if use_position else pool_fees
        rets = [abs(f["return_5m_bps"]) for f in fwd if isinstance(f.get("return_5m_bps"), (int, float))]
        if not fees or not rets:
            outcomes.append(None)
            continue
        feats[i]["_outcome_basis"] = "position_fee_velocity" if use_position else "pool_fee_opportunity"
        fee_avg = sum(fees) / len(fees)
        ret_avg_pct = (sum(rets) / len(rets)) / 100.0
        outcomes.append(fee_avg / (1.0 + ret_avg_pct))
    return feats, outcomes


def score_candidate_predicate(candidate, feats, outcomes):
    """Return (score, detail). Score is the clipped normalized lift of the predicate split."""
    pred = candidate.get("predicate")
    true_vals, false_vals, bases, unknown = [], [], set(), 0
    for f, out in zip(feats, outcomes):
        if out is None:
            continue
        match = eval_predicate(pred, f)
        if match is None:
            unknown += 1
        elif match:
            true_vals.append(out)
            bases.add(f.get("_outcome_basis") or "pool_fee_opportunity")
        else:
            false_vals.append(out)
            bases.add(f.get("_outcome_basis") or "pool_fee_opportunity")
    outcome_basis = "mixed" if len(bases) > 1 else next(iter(bases), "pool_fee_opportunity")
    detail = {"n_true": len(true_vals), "n_false": len(false_vals), "n_unknown_fields": unknown,
              "outcome_basis": outcome_basis}
    if len(true_vals) < MIN_GROUP or len(false_vals) < MIN_GROUP:
        detail["insufficient_split"] = True
        return 0.0, detail
    mean_true = sum(true_vals) / len(true_vals)
    mean_false = sum(false_vals) / len(false_vals)
    lift = (mean_true - mean_false) / (abs(mean_false) + 1e-9)
    detail.update({"outcome_mean_true": round(mean_true, 4), "outcome_mean_false": round(mean_false, 4),
                   "lift": round(lift, 4)})
    return max(0.0, min(1.0, lift)), detail


def update_registry(promoted, registry_path):
    registry = load_json(Path(registry_path), {"schema_version": 1, "promoted_features": []})
    if not isinstance(registry, dict):
        registry = {"schema_version": 1, "promoted_features": []}
    original_rows = list(registry.get("promoted_features", [])) if isinstance(registry.get("promoted_features"), list) else []
    valid_original_rows = [row for row in original_rows if isinstance(row, dict) and is_testable_candidate(row)]
    pruned_count = len([row for row in original_rows if isinstance(row, dict)]) - len(valid_original_rows)
    existing = {row.get("candidate_id") for row in valid_original_rows}
    rows = valid_original_rows
    for item in promoted:
        if item["candidate_id"] in existing:
            continue
        rows.append(item)
        existing.add(item["candidate_id"])
    registry["promoted_features"] = rows
    registry.setdefault("schema_version", 1)
    registry["updated_at_ms"] = now_ms()
    write_json(Path(registry_path), registry)
    return registry, pruned_count


def run_once(candidates_path="research/candidates.jsonl", history_path="history/market_snapshots.jsonl", out_path="research/experiments/latest_feature_lab.json", registry_path="config/feature_registry.json", min_snapshots=None):
    registry = load_json(Path(registry_path), {"promotion_policy": {}})
    policy = registry.get("promotion_policy") if isinstance(registry, dict) else {}
    if min_snapshots is None:
        min_snapshots = int((policy or {}).get("min_snapshots") or (2 * MIN_GROUP + FORWARD_WINDOW))
    min_score = float((policy or {}).get("min_score") or 0.1)
    candidates = [row for row in read_jsonl(Path(candidates_path)) if row.get("status") == "candidate"]
    packets = valid_snapshots(read_jsonl(Path(history_path)))
    if len(packets) < min_snapshots:
        result = {
            "ok": True,
            "status": "insufficient_data",
            "reason": f"need at least {min_snapshots} valid snapshots, found {len(packets)}",
            "candidate_count": len(candidates),
            "snapshot_count": len(packets),
            "experiments": [],
            "ts_ms": now_ms(),
        }
        write_json(Path(out_path), result)
        return result

    feats, outcomes = forward_outcomes(packets)
    experiments = []
    promoted = []
    for candidate in candidates:
        testable = is_testable_candidate(candidate)
        if testable:
            score, detail = score_candidate_predicate(candidate, feats, outcomes)
            if detail.get("insufficient_split"):
                decision = "insufficient_data_for_predicate"
            else:
                decision = "promoted" if score >= min_score else "not_promoted"
        else:
            score, detail = 0.0, {"reason": "missing_or_invalid_predicate" if not predicate_valid(candidate.get("predicate")) else "unsupported_family_or_hypothesis"}
            decision = "not_testable"
        experiment = {
            "candidate_id": candidate.get("id"),
            "feature_family": candidate.get("feature_family"),
            "hypothesis": candidate.get("hypothesis"),
            "predicate": candidate.get("predicate"),
            "evaluation": detail,
            "score": round(score, 4),
            "promotion_decision": decision,
            "testable_candidate": testable,
            "requires_human_approval": False,
        }
        experiments.append(experiment)
        if decision == "promoted":
            promoted.append({
                "candidate_id": candidate.get("id"),
                "feature_family": candidate.get("feature_family"),
                "hypothesis": candidate.get("hypothesis"),
                "predicate": candidate.get("predicate"),
                "evaluation": detail,
                "promoted_at_ms": now_ms(),
                "score": round(score, 4),
                "live_submit_permission": "unchanged",
            })
    _registry, pruned_count = update_registry(promoted, registry_path)
    result = {
        "ok": True,
        "status": "evaluated",
        "candidate_count": len(candidates),
        "snapshot_count": len(packets),
        "promoted_count": len(promoted),
        "pruned_promoted_count": pruned_count,
        "experiments": experiments,
        "ts_ms": now_ms(),
    }
    write_json(Path(out_path), result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidates", default="research/candidates.jsonl")
    parser.add_argument("--history", default="history/market_snapshots.jsonl")
    parser.add_argument("--out", default="research/experiments/latest_feature_lab.json")
    parser.add_argument("--registry", default="config/feature_registry.json")
    parser.add_argument("--min-snapshots", type=int)
    parser.add_argument("--print-summary", action="store_true")
    args = parser.parse_args()
    history = args.history
    if history == "history/market_snapshots.jsonl" and (ROOT / "history/features.jsonl").exists():
        history = "history/features.jsonl"  # compact working dataset
    result = run_once(args.candidates, history, args.out, args.registry, args.min_snapshots)
    summary = result if args.print_summary else {"ok": result["ok"], "status": result["status"], "promoted_count": result.get("promoted_count", 0)}
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
