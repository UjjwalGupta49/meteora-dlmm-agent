#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_STRATEGY_KEYS = {"id", "enabled", "objective", "thesis", "entry_lens", "positive_evidence", "negative_evidence", "sizing", "range_policy"}
REQUIRED_RECOMMENDATION_KEYS = {"id", "status", "strategy_id", "recommended_action", "pair", "pool", "confidence", "max_usd", "evidence", "risk_notes", "expires_at_ms"}


def load_json(path, default):
    p = ROOT / path
    try:
        text = p.read_text()
        return json.loads(text) if text.strip() else default
    except Exception:
        return default


def read_jsonl(path):
    p = ROOT / path
    rows = []
    if not p.exists():
        return rows
    for line in p.read_text().splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except Exception:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def validate_registry(registry):
    errors = []
    if not isinstance(registry, dict):
        return ["registry_not_object"]
    if registry.get("schema_version") != 1:
        errors.append("schema_version_must_be_1")
    strategies = registry.get("strategies")
    if not isinstance(strategies, list):
        errors.append("strategies_must_be_list")
        strategies = []
    seen = set()
    for idx, strategy in enumerate(strategies):
        if not isinstance(strategy, dict):
            errors.append(f"strategies[{idx}]_not_object")
            continue
        missing = sorted(REQUIRED_STRATEGY_KEYS - set(strategy))
        if missing:
            errors.append(f"strategy_{strategy.get('id') or idx}_missing:{','.join(missing)}")
        sid = strategy.get("id")
        if not isinstance(sid, str) or not sid:
            errors.append(f"strategy_{idx}_id_invalid")
        elif sid in seen:
            errors.append(f"strategy_{sid}_duplicate")
        else:
            seen.add(sid)
        sizing = strategy.get("sizing") or {}
        max_usd = sizing.get("default_max_usd")
        if max_usd is not None and (not isinstance(max_usd, (int, float)) or max_usd <= 0):
            errors.append(f"strategy_{sid}_default_max_usd_invalid")
    return errors


def compact_market_context(packet):
    derived = packet.get("derived") or {}
    market = derived.get("market") or {}
    returns = market.get("price_returns_bps") or {}
    return {
        "base_price_usd": derived.get("base_price_usd"),
        "hype_price_usd": derived.get("hype_price_usd"),
        "pair": derived.get("pair"),
        "returns_bps": {"5m": returns.get("5m"), "15m": returns.get("15m"), "1h": returns.get("1h")},
        "rsi": (market.get("rsi") or {}).get("current"),
        "macd_histogram_delta": (market.get("macd") or {}).get("histogram_delta"),
        "volume_growth_ratio": market.get("volume_growth_ratio"),
        "volume_usd_5m": market.get("volume_usd_5m"),
        "fee_velocity_usd_per_hour": (derived.get("fee_generation") or {}).get("fee_velocity_usd_per_hour"),
        "source_disagreement_bps": derived.get("price_source_disagreement_bps"),
        "position_count": len(derived.get("positions") or []),
        "pool_count": len(derived.get("pools") or []),
    }


def active_recommendations(path="research/trade_recommendations.jsonl", now_ms=None):
    now_ms = now_ms or int(time.time() * 1000)
    active = []
    for row in read_jsonl(Path(path)):
        if row.get("status") != "active":
            continue
        expires = row.get("expires_at_ms")
        if isinstance(expires, int) and expires < now_ms:
            continue
        missing = REQUIRED_RECOMMENDATION_KEYS - set(row)
        if missing:
            continue
        active.append(row)
    return active[-10:]


def summary():
    registry = load_json(Path("config/strategy_registry.json"), {})
    packet = load_json(Path("state/latest_market_packet.json"), {})
    return {
        "ok": True,
        "registry_errors": validate_registry(registry),
        "enabled_strategies": [s.get("id") for s in registry.get("strategies", []) if isinstance(s, dict) and s.get("enabled")],
        "market_context": compact_market_context(packet) if packet else {},
        "active_recommendations": active_recommendations(),
        "recommendation_path": (registry.get("recommendation_schema") or {}).get("path", "research/trade_recommendations.jsonl"),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--print-summary", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    out = summary()
    print(json.dumps(out, indent=2, sort_keys=True))
    if args.check and out["registry_errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
