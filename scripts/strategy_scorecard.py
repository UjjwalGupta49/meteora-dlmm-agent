#!/usr/bin/env python3
"""Strategy scorecard: the compact self-improvement surface.

Aggregates the position ledger and equity curve into a single small JSON file
(research/strategy_scorecard.json) that every LLM job reads instead of raw
logs. Groups outcomes by inventory side and by strategy_id, and emits plain
"evidence notes" whenever the data supports a comparison (e.g. one-sided vs
two-sided fee yield). The notes are evidence, not rules: the trader and
reflection decide what to do with them.
"""
from __future__ import annotations
import argparse, json, os, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIN_GROUP_N = 3  # minimum positions before a comparison note is emitted


def read_jsonl(path: Path):
    if not path.exists():
        return []
    rows = []
    for line in path.read_text().splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    return rows


def aggregate(rows: list[dict], key: str) -> dict:
    groups: dict[str, list[dict]] = {}
    for r in rows:
        groups.setdefault(str(r.get(key) or 'unknown'), []).append(r)
    out = {}
    for name, members in sorted(groups.items()):
        yields = [m['fee_yield_pct_per_day'] for m in members if isinstance(m.get('fee_yield_pct_per_day'), (int, float))]
        actives = [m['active_time_pct'] for m in members if isinstance(m.get('active_time_pct'), (int, float))]
        oors = [m['econ_oor_time_pct'] for m in members if isinstance(m.get('econ_oor_time_pct'), (int, float))]
        realized = [m['realized_pnl_estimate_usd'] for m in members if isinstance(m.get('realized_pnl_estimate_usd'), (int, float))]
        hold_pnl = [m['pnl_vs_hold_at_entry_usd'] for m in members if isinstance(m.get('pnl_vs_hold_at_entry_usd'), (int, float))]
        out[name] = {
            'n': len(members),
            'open': sum(1 for m in members if m.get('status') == 'open'),
            'closed': sum(1 for m in members if m.get('status') == 'closed'),
            'deployed_usd': round(sum(m.get('entry_value_usd') or 0 for m in members), 2),
            'fees_observed_usd': round(sum(m.get('fees_observed_usd') or 0 for m in members), 2),
            'avg_fee_yield_pct_per_day': round(sum(yields) / len(yields), 4) if yields else None,
            'avg_active_time_pct': round(sum(actives) / len(actives), 2) if actives else None,
            'avg_econ_oor_time_pct': round(sum(oors) / len(oors), 2) if oors else None,
            'realized_pnl_estimate_usd': round(sum(realized), 2) if realized else None,
            'pnl_vs_hold_at_entry_usd': round(sum(hold_pnl), 2) if hold_pnl else None,
        }
    return out


def evidence_notes(by_side: dict, equity_last: dict | None) -> list[str]:
    notes = []
    sided = by_side.get('one_sided_usdc') or by_side.get('one_sided_hype')
    two = by_side.get('two_sided')
    for name, g in by_side.items():
        if g['n'] >= MIN_GROUP_N and g.get('avg_active_time_pct') is not None:
            notes.append(f"{name}: n={g['n']}, avg active-at-bin time {g['avg_active_time_pct']}%, "
                         f"avg econ-OOR time {g['avg_econ_oor_time_pct']}%, "
                         f"avg fee yield {g['avg_fee_yield_pct_per_day']}%/day.")
    if sided and two and sided['n'] >= MIN_GROUP_N and two['n'] >= MIN_GROUP_N:
        if (sided.get('avg_fee_yield_pct_per_day') or 0) < (two.get('avg_fee_yield_pct_per_day') or 0):
            notes.append('Evidence: two-sided entries currently out-earn one-sided entries per dollar-day. '
                         'Prefer two-sided unless a recorded directional thesis justifies one-sided.')
    elif sided and not two:
        notes.append('Coverage gap: no two_sided positions in the ledger yet — the one-sided-vs-two-sided '
                     'question is UNANSWERED. When hard gates are clean, a two-sided entry produces more '
                     'learning value than another one-sided one.')
    if equity_last:
        notes.append(f"Equity: ${equity_last.get('total_usd')} vs hold-USDC ${equity_last.get('bench_hold_usdc')} "
                     f"(pnl {equity_last.get('pnl_vs_usdc')}) and vs 50/50 ${equity_last.get('bench_hold_5050')} "
                     f"(pnl {equity_last.get('pnl_vs_5050')}).")
    return notes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--ledger', default='history/position_ledger.jsonl')
    ap.add_argument('--equity', default='history/equity_curve.jsonl')
    ap.add_argument('--out', default='research/strategy_scorecard.json')
    ap.add_argument('--print-summary', action='store_true')
    args = ap.parse_args()

    ledger = read_jsonl(ROOT / args.ledger)
    equity = read_jsonl(ROOT / args.equity)
    equity_last = equity[-1] if equity else None

    by_side = aggregate(ledger, 'side_at_entry')
    by_strategy = aggregate(ledger, 'strategy_id')
    scorecard = {
        'generated_at_ms': int(time.time() * 1000),
        'positions_total': len(ledger),
        'by_side': by_side,
        'by_strategy': by_strategy,
        'equity_latest': equity_last,
        'equity_points': len(equity),
        'evidence_notes': evidence_notes(by_side, equity_last),
        'how_to_use': 'Read this before entry/rebalance decisions and in every reflection. Notes are evidence, '
                      'not rules. Grade closed positions against their entry thesis; update strategy cards when '
                      'a note repeats across reflections.',
    }
    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(scorecard, sort_keys=True, indent=1) + '\n')
    os.replace(tmp, out_path)
    if args.print_summary:
        print(json.dumps({'ok': True, 'positions': len(ledger), 'notes': scorecard['evidence_notes']}, indent=1))
    else:
        print(json.dumps({'ok': True, 'positions': len(ledger)}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
