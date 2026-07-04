#!/usr/bin/env python3
"""Rubric scoreboard: fixed North-Star metrics for the improvement loop.

Aggregates position ledger, equity curve, prediction grades, strategy registry,
watcher triggers, and decision logs into research/rubric_report.json. Each metric
carries value, production bar, and pass (null when unmeasurable). Stream-parses
JSONL inputs; missing files never crash a fresh clone.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DAY_MS = 24 * 3600 * 1000
TRIGGER_WINDOW = 288  # ~24h at 5-minute watcher cadence

BAR_FEE_YIELD_BPS_PER_DAY = 120
BAR_ACTIVE_CAPITAL_PCT = 85
BAR_ECON_OOR_PCT = 5
BAR_DEPLOYMENT_RATIO_PCT = 90
BAR_ALPHA_VS_5050_BPS_PER_DAY = 0
BAR_ALPHA_VS_HOLD_HYPE_BPS_PER_DAY = 0
BAR_ALPHA_VS_PASSIVE_LP_BPS_PER_DAY = 20
BAR_PREDICTION_HIT_RATE = 0.6
BAR_PREDICTION_MIN_GRADED = 5
BAR_DEAD_CAPITAL_DOLLAR_HOURS_7D = 500
BAR_EXPLORATION_MIN_N = 5
BAR_POOL_CONCENTRATION_PCT = 60
BAR_WAKE_RATE_PCT_24H = 25
BAR_DECISION_SCHEMA_COMPLETENESS_PCT = 100
BAR_MEMORY_HYGIENE_VIOLATIONS = 0


def iter_jsonl(path: Path):
    if not path.exists():
        return
    with path.open() as f:
        for line in f:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            if isinstance(row, dict):
                yield row


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text()) if path.exists() else default
    except Exception:
        return default


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, sort_keys=True, indent=1) + '\n')
    os.replace(tmp, path)


def metric(value, bar, pass_fn=None):
    if pass_fn is None:
        passed = None
    elif value is None:
        passed = None
    else:
        passed = pass_fn(value)
    return {'value': value, 'bar': bar, 'pass': passed}


def tier1_from_ledger(path: Path) -> dict:
    nulls = {
        'fee_yield_bps_per_day': metric(None, BAR_FEE_YIELD_BPS_PER_DAY, lambda v: v >= BAR_FEE_YIELD_BPS_PER_DAY),
        'active_capital_pct': metric(None, BAR_ACTIVE_CAPITAL_PCT, lambda v: v >= BAR_ACTIVE_CAPITAL_PCT),
        'econ_oor_pct': metric(None, BAR_ECON_OOR_PCT, lambda v: v <= BAR_ECON_OOR_PCT),
    }
    if not path.exists():
        return nulls
    fy_num = fy_denom = active_num = active_denom = oor_num = oor_denom = 0.0
    for row in iter_jsonl(path):
        deployed = row.get('entry_value_usd')
        hours = row.get('lifetime_hours')
        if not isinstance(deployed, (int, float)) or deployed <= 0:
            continue
        if not isinstance(hours, (int, float)) or hours <= 0:
            continue
        weight = deployed * (hours / 24.0)
        fy = row.get('fee_yield_pct_per_day')
        if isinstance(fy, (int, float)):
            fy_num += fy * 100.0 * weight
            fy_denom += weight
        act = row.get('active_time_pct')
        if isinstance(act, (int, float)):
            active_num += act * weight
            active_denom += weight
        oor = row.get('econ_oor_time_pct')
        if isinstance(oor, (int, float)):
            oor_num += oor * weight
            oor_denom += weight

    fee_yield = round(fy_num / fy_denom, 2) if fy_denom else None
    active_pct = round(active_num / active_denom, 2) if active_denom else None
    econ_oor_pct = round(oor_num / oor_denom, 2) if oor_denom else None

    return {
        'fee_yield_bps_per_day': metric(fee_yield, BAR_FEE_YIELD_BPS_PER_DAY, lambda v: v >= BAR_FEE_YIELD_BPS_PER_DAY),
        'active_capital_pct': metric(active_pct, BAR_ACTIVE_CAPITAL_PCT, lambda v: v >= BAR_ACTIVE_CAPITAL_PCT),
        'econ_oor_pct': metric(econ_oor_pct, BAR_ECON_OOR_PCT, lambda v: v <= BAR_ECON_OOR_PCT),
    }


def tier1_from_equity(path: Path, now_ms: int) -> dict:
    nulls = {
        'deployment_ratio_pct': metric(None, BAR_DEPLOYMENT_RATIO_PCT, lambda v: v >= BAR_DEPLOYMENT_RATIO_PCT),
        'alpha_vs_5050_bps_per_day': metric(None, BAR_ALPHA_VS_5050_BPS_PER_DAY, lambda v: v > BAR_ALPHA_VS_5050_BPS_PER_DAY),
        'alpha_vs_hold_hype_bps_per_day': metric(
            None, BAR_ALPHA_VS_HOLD_HYPE_BPS_PER_DAY, lambda v: v > BAR_ALPHA_VS_HOLD_HYPE_BPS_PER_DAY,
        ),
        'alpha_vs_passive_lp_bps_per_day': metric(
            None, BAR_ALPHA_VS_PASSIVE_LP_BPS_PER_DAY, lambda v: v >= BAR_ALPHA_VS_PASSIVE_LP_BPS_PER_DAY,
        ),
    }
    if not path.exists():
        return nulls
    newest_ts = None
    first_alpha = last_alpha = None
    first_passive = last_passive = None
    first_pnl = last_pnl = None
    first_hype_pnl = last_hype_pnl = None

    for row in iter_jsonl(path):
        ts = row.get('ts_ms')
        if not isinstance(ts, int):
            continue
        if newest_ts is None or ts > newest_ts:
            newest_ts = ts
        if isinstance(row.get('alpha_vs_5050_bps_per_day'), (int, float)):
            if first_alpha is None:
                first_alpha = row
            last_alpha = row
        if isinstance(row.get('alpha_vs_passive_lp_bps_per_day'), (int, float)):
            if first_passive is None:
                first_passive = row
            last_passive = row
        if isinstance(row.get('pnl_vs_5050'), (int, float)):
            if first_pnl is None:
                first_pnl = row
            last_pnl = row
        if isinstance(row.get('pnl_vs_hold_hype'), (int, float)):
            if first_hype_pnl is None:
                first_hype_pnl = row
            last_hype_pnl = row

    cutoff = (newest_ts if newest_ts is not None else now_ms) - DAY_MS
    deploy_vals = []
    for row in iter_jsonl(path):
        ts = row.get('ts_ms')
        if not isinstance(ts, int) or ts < cutoff:
            continue
        total = row.get('total_usd')
        pos = row.get('positions_value_usd')
        if not isinstance(total, (int, float)) or total <= 0:
            continue
        if not isinstance(pos, (int, float)):
            continue
        deploy_vals.append(100.0 * float(pos) / float(total))
    deployment = round(sum(deploy_vals) / len(deploy_vals), 2) if deploy_vals else None

    def alpha_from_endpoints(first, last):
        if not first or not last:
            return None
        days = (last['ts_ms'] - first['ts_ms']) / DAY_MS
        if days <= 0:
            return None
        return round((last['alpha_vs_5050_bps_per_day'] - first['alpha_vs_5050_bps_per_day']) / days, 4)

    alpha_5050 = alpha_from_endpoints(first_alpha, last_alpha)
    if alpha_5050 is None and first_pnl and last_pnl:
        days = (last_pnl['ts_ms'] - first_pnl['ts_ms']) / DAY_MS
        bench = first_pnl.get('bench_hold_5050') or first_pnl.get('total_usd')
        if days > 0 and isinstance(bench, (int, float)) and bench > 0:
            delta_bps = (last_pnl['pnl_vs_5050'] - first_pnl['pnl_vs_5050']) / bench * 10000.0
            alpha_5050 = round(delta_bps / days, 4)

    alpha_hold_hype = None
    if first_hype_pnl and last_hype_pnl:
        days = (last_hype_pnl['ts_ms'] - first_hype_pnl['ts_ms']) / DAY_MS
        bench = first_hype_pnl.get('bench_hold_hype')
        if days > 0 and isinstance(bench, (int, float)) and bench > 0:
            delta_bps = (last_hype_pnl['pnl_vs_hold_hype'] - first_hype_pnl['pnl_vs_hold_hype']) / bench * 10000.0
            alpha_hold_hype = round(delta_bps / days, 4)

    alpha_passive = None
    if first_passive and last_passive:
        days = (last_passive['ts_ms'] - first_passive['ts_ms']) / DAY_MS
        if days > 0:
            alpha_passive = round(
                (last_passive['alpha_vs_passive_lp_bps_per_day'] - first_passive['alpha_vs_passive_lp_bps_per_day']) / days,
                4,
            )

    out = {
        'deployment_ratio_pct': metric(
            deployment, BAR_DEPLOYMENT_RATIO_PCT, lambda v: v >= BAR_DEPLOYMENT_RATIO_PCT,
        ),
        'alpha_vs_5050_bps_per_day': metric(
            alpha_5050, BAR_ALPHA_VS_5050_BPS_PER_DAY, lambda v: v > BAR_ALPHA_VS_5050_BPS_PER_DAY,
        ),
        'alpha_vs_hold_hype_bps_per_day': metric(
            alpha_hold_hype, BAR_ALPHA_VS_HOLD_HYPE_BPS_PER_DAY,
            lambda v: v > BAR_ALPHA_VS_HOLD_HYPE_BPS_PER_DAY,
        ),
        'alpha_vs_passive_lp_bps_per_day': metric(
            alpha_passive, BAR_ALPHA_VS_PASSIVE_LP_BPS_PER_DAY,
            lambda v: v >= BAR_ALPHA_VS_PASSIVE_LP_BPS_PER_DAY,
        ),
    }
    return out


def tier2_prediction(path: Path) -> dict:
    bar = {'hit_rate': BAR_PREDICTION_HIT_RATE, 'min_graded': BAR_PREDICTION_MIN_GRADED}
    if not path.exists():
        return {'prediction_grading': metric(None, bar, None)}
    hits = misses = graded_total = 0
    for row in iter_jsonl(path):
        graded_total += 1
        verdict = row.get('verdict')
        if verdict == 'hit':
            hits += 1
        elif verdict == 'miss':
            misses += 1
    graded = hits + misses
    hit_rate = round(hits / graded, 4) if graded else None
    value = {'graded_total': graded_total, 'hit_rate': hit_rate}

    def pass_fn(v):
        if v['hit_rate'] is None or graded < BAR_PREDICTION_MIN_GRADED:
            return None
        return v['hit_rate'] >= BAR_PREDICTION_HIT_RATE

    return {'prediction_grading': metric(value, bar, pass_fn)}


def tier2_dead_capital(path: Path, now_ms: int) -> dict:
    if not path.exists():
        return {
            'dead_capital_dollar_hours_7d': metric(None, BAR_DEAD_CAPITAL_DOLLAR_HOURS_7D, lambda v: v <= BAR_DEAD_CAPITAL_DOLLAR_HOURS_7D),
        }
    window_start = now_ms - 7 * DAY_MS
    total = 0.0
    # Approximation: apply each position's lifetime econ_oor_time_pct uniformly
    # across the portion of its lifetime overlapping the 7d window.
    for row in iter_jsonl(path):
        value = row.get('entry_value_usd')
        oor_pct = row.get('econ_oor_time_pct')
        start = row.get('first_seen_ms')
        end = row.get('last_seen_ms', start)
        if not all(isinstance(x, (int, float)) for x in (value, oor_pct, start, end)):
            continue
        if value <= 0:
            continue
        overlap_ms = min(int(end), now_ms) - max(int(start), window_start)
        if overlap_ms <= 0:
            continue
        overlap_hours = overlap_ms / 3_600_000.0
        total += value * overlap_hours * (oor_pct / 100.0)
    dead = round(total, 2) if total else 0.0
    return {
        'dead_capital_dollar_hours_7d': metric(
            dead, BAR_DEAD_CAPITAL_DOLLAR_HOURS_7D, lambda v: v <= BAR_DEAD_CAPITAL_DOLLAR_HOURS_7D,
        ),
    }


def tier2_exploration(ledger_path: Path, registry_path: Path) -> dict:
    if not ledger_path.exists() or not registry_path.exists():
        return {'exploration_coverage': metric(None, BAR_EXPLORATION_MIN_N, None)}
    registry = load_json(registry_path, {})
    enabled = [s['id'] for s in registry.get('strategies') or [] if s.get('enabled') and s.get('id')]
    counts = {sid: 0 for sid in enabled}
    for row in iter_jsonl(ledger_path):
        sid = row.get('strategy_id')
        if sid in counts:
            counts[sid] += 1
    return {
        'exploration_coverage': metric(
            counts or None,
            BAR_EXPLORATION_MIN_N,
            lambda v: min(v.values()) >= BAR_EXPLORATION_MIN_N if v else None,
        ),
    }


def tier2_pool_concentration(open_positions_path: Path, limits_path: Path) -> dict:
    limits = load_json(limits_path, {})
    bar = limits.get('max_pool_share_pct', BAR_POOL_CONCENTRATION_PCT)
    cap = float(bar)
    positions = load_json(open_positions_path, None)
    if not isinstance(positions, list) or not positions:
        return {'pool_concentration_pct': metric(None, bar)}

    book = sum(float(row.get('value_usd') or 0) for row in positions if isinstance(row, dict))
    if book <= 0:
        return {'pool_concentration_pct': metric(None, bar)}

    pool_values = {}
    for row in positions:
        if not isinstance(row, dict):
            continue
        pool = row.get('pool')
        if pool is None:
            continue
        pool_values[pool] = pool_values.get(pool, 0.0) + float(row.get('value_usd') or 0)
    if not pool_values:
        return {'pool_concentration_pct': metric(None, bar)}

    value = round(100.0 * max(pool_values.values()) / book, 2)
    return {'pool_concentration_pct': metric(value, bar, lambda v: v <= cap)}


def tier3_triggers(path: Path, now_ms: int) -> dict:
    if not path.exists():
        return {
            'wake_rate_pct_24h': metric(None, BAR_WAKE_RATE_PCT_24H, lambda v: v <= BAR_WAKE_RATE_PCT_24H),
            'quota_suppressed_wakes_recent': metric(None, 'reported', None),
        }
    recent: deque[dict] = deque(maxlen=TRIGGER_WINDOW)
    for row in iter_jsonl(path):
        recent.append(row)
    ticks = len(recent)
    scheduled = sum(1 for r in recent if r.get('event') == 'trade_decision_trigger_scheduled')
    quota_count = sum(
        1 for r in recent if 'suppressed_quota_exhausted' in (r.get('event') or '')
    )
    wake_rate = round(100.0 * scheduled / ticks, 2) if ticks else None
    return {
        'wake_rate_pct_24h': metric(
            wake_rate, BAR_WAKE_RATE_PCT_24H, lambda v: v <= BAR_WAKE_RATE_PCT_24H,
        ),
        'quota_suppressed_wakes_recent': metric(quota_count, 'reported', None),
    }


def tier3_decisions(path: Path) -> dict:
    if not path.exists():
        return {
            'decision_schema_completeness_pct': metric(
                None, BAR_DECISION_SCHEMA_COMPLETENESS_PCT, lambda v: v >= BAR_DECISION_SCHEMA_COMPLETENESS_PCT,
            ),
        }
    newest_ts = None
    for row in iter_jsonl(path):
        ts = row.get('ts_ms')
        if isinstance(ts, int) and (newest_ts is None or ts > newest_ts):
            newest_ts = ts
    if newest_ts is None:
        return {
            'decision_schema_completeness_pct': metric(None, BAR_DECISION_SCHEMA_COMPLETENESS_PCT, lambda v: v >= BAR_DECISION_SCHEMA_COMPLETENESS_PCT),
        }
    cutoff = newest_ts - 7 * DAY_MS
    total = schema_v2 = 0
    for row in iter_jsonl(path):
        ts = row.get('ts_ms')
        if not isinstance(ts, int) or ts <= cutoff:
            continue
        total += 1
        if row.get('schema_version') == 2:
            schema_v2 += 1
    pct = round(100.0 * schema_v2 / total, 2) if total else None
    return {
        'decision_schema_completeness_pct': metric(
            pct, BAR_DECISION_SCHEMA_COMPLETENESS_PCT, lambda v: v >= BAR_DECISION_SCHEMA_COMPLETENESS_PCT,
        ),
    }


def tier3_memory_hygiene(path: Path) -> dict:
    if not path.exists():
        return {
            'memory_hygiene_violations': metric(None, BAR_MEMORY_HYGIENE_VIOLATIONS, lambda v: v == 0),
        }
    data = load_json(path, {})
    violations = data.get('violations')
    count = data.get('violation_count')
    if isinstance(count, int):
        value = count
    elif isinstance(violations, list):
        value = len(violations)
    else:
        value = None
    return {
        'memory_hygiene_violations': metric(value, BAR_MEMORY_HYGIENE_VIOLATIONS, lambda v: v == 0),
    }


def count_bars(tiers: dict) -> tuple[int, int]:
    met = total = 0
    for tier in tiers.values():
        for m in tier.values():
            if m.get('pass') is None:
                continue
            total += 1
            if m['pass']:
                met += 1
    return met, total


def build_report(
    ledger_path: Path,
    equity_path: Path,
    grades_path: Path,
    registry_path: Path,
    triggers_path: Path,
    decisions_path: Path,
    lesson_lint_path: Path | None = None,
    open_positions_path: Path | None = None,
    limits_path: Path | None = None,
    now_ms: int | None = None,
) -> dict:
    now_ms = now_ms if now_ms is not None else int(time.time() * 1000)
    tier1 = {}
    tier1.update(tier1_from_ledger(ledger_path))
    tier1.update(tier1_from_equity(equity_path, now_ms))
    tier2 = {}
    tier2.update(tier2_prediction(grades_path))
    tier2.update(tier2_dead_capital(ledger_path, now_ms))
    tier2.update(tier2_exploration(ledger_path, registry_path))
    tier2.update(tier2_pool_concentration(
        open_positions_path or ROOT / 'state/open_positions.json',
        limits_path or ROOT / 'config/trading_limits.json',
    ))
    tier3 = {}
    tier3.update(tier3_triggers(triggers_path, now_ms))
    tier3.update(tier3_decisions(decisions_path))
    tier3.update(tier3_memory_hygiene(lesson_lint_path or ROOT / 'state/lesson_lint.json'))
    tiers = {'tier1': tier1, 'tier2': tier2, 'tier3': tier3}
    bars_met, bars_total = count_bars(tiers)
    return {
        'generated_at_ms': now_ms,
        **tiers,
        'bars_met': bars_met,
        'bars_total': bars_total,
        'how_to_use': 'Read tier pass/fail before reflection or strategy edits; null means insufficient data, not a pass.',
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--ledger', default='history/position_ledger.jsonl')
    ap.add_argument('--equity', default='history/equity_curve.jsonl')
    ap.add_argument('--grades', default='history/prediction_grades.jsonl')
    ap.add_argument('--registry', default='config/strategy_registry.json')
    ap.add_argument('--triggers', default='logs/watcher_triggers.jsonl')
    ap.add_argument('--decisions', default='logs/decisions.jsonl')
    ap.add_argument('--lesson-lint', default='state/lesson_lint.json')
    ap.add_argument('--open-positions', default='state/open_positions.json')
    ap.add_argument('--limits', default='config/trading_limits.json')
    ap.add_argument('--out', default='research/rubric_report.json')
    ap.add_argument('--print-summary', action='store_true')
    args = ap.parse_args()

    report = build_report(
        ROOT / args.ledger,
        ROOT / args.equity,
        ROOT / args.grades,
        ROOT / args.registry,
        ROOT / args.triggers,
        ROOT / args.decisions,
        ROOT / args.lesson_lint,
        ROOT / args.open_positions,
        ROOT / args.limits,
    )
    write_json(ROOT / args.out, report)

    if args.print_summary:
        summary = {
            'ok': True,
            'bars_met': report['bars_met'],
            'bars_total': report['bars_total'],
            'tier1': {k: v['value'] for k, v in report['tier1'].items()},
            'tier2': {k: v['value'] for k, v in report['tier2'].items()},
            'tier3': {k: v['value'] for k, v in report['tier3'].items()},
        }
        print(json.dumps(summary, sort_keys=True, indent=1))
    else:
        print(json.dumps({'ok': True, 'bars_met': report['bars_met'], 'bars_total': report['bars_total']}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
