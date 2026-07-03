---
name: meteora-strategy-system
description: Canonical self-improving strategy skill for the Meteora HYPE/USDC Hermes trading system. Use for research, lab evaluation, reflection, entry/exit strategy updates, strategy recommendation handoffs, and any changes to config/strategy_registry.json or research/trade_recommendations.jsonl.
created_by: agent
---

# Meteora Strategy System

This skill is the **canonical learning surface** for the Meteora HYPE/USDC trading system. Strategy knowledge belongs here first. Machine-readable JSON files are runtime projections used by scripts, evals, wake logic, and cross-profile handoff.

## Core rule

Do not treat `config/strategy_registry.json` as the source of truth for strategy thinking. Treat this skill and its references as the source of truth, then keep JSON artifacts synchronized for deterministic tools.

## Ground truth first

Before any strategy reasoning, read `research/strategy_scorecard.json` (compact own-outcome evidence) and, when grading or proposing changes, `history/position_ledger.jsonl` + `history/equity_curve.jsonl`. Own outcomes outrank external opinion and plausible-sounding theses. The scorecard evidence_notes are the running answer to "what is actually working?".

## Files this skill owns

- `references/strategy-cards.md` — human/agent-readable strategy definitions and self-improvement notes.
- `references/runtime-artifacts.md` — exact JSON handoff contracts and safety invariants.
- `/root/meteora-agent/config/strategy_registry.json` — machine-readable projection used by scripts/evals/watcher.
- `/root/meteora-agent/research/trade_recommendations.jsonl` — advisory recommendation handoff.
- `/root/meteora-agent/research/strategy_proposals.jsonl` — proposed strategy changes from research/lab/reflection.

## Workflow by profile

### Research scout
1. Load this skill before proposing strategy changes.
2. Read `references/strategy-cards.md`, `research/candidates.jsonl`, and current market packet.
3. Append new ideas to `research/strategy_proposals.jsonl` unless evidence is strong enough to patch this skill directly.
4. Prefer `research_only` or `monitor_only` by default, but live trading may use active consider_enter recommendations when present.

### Feature/opportunity lab
1. Load this skill before evaluating strategy proposals or writing recommendations.
2. Evaluate proposals against snapshots, feature registry, and current packet.
3. Patch `references/strategy-cards.md` when a learning changes strategy behavior.
4. Sync `config/strategy_registry.json` after skill/reference changes.
5. Write `active consider_enter` only when evidence supports a concrete opportunity; otherwise write `monitor_only` or no recommendation.

### Trader
1. Load this skill for any `flat_entry_review` or `strategy_recommendation` wake.
2. Read active non-expired recommendations, strategy cards, and runtime registry.
3. Classify entry as `momentum_fee_lp`, `mean_reversion_dip_lp`, or `avoid`.
4. Never bypass executor gates because a recommendation exists. In live trading, flat wallet plus clean hard gates should favor an entry up to $250 per position rather than no_action; with open positions, evaluate adds on distinct opportunities rather than defaulting to hold-only.; executor gates decide live eligibility.

### Reflection
1. Use this skill when turning outcomes/missed opportunities into durable learning.
2. Patch strategy cards for repeated lessons.
3. Add or revise eval cases when changing strategy behavior.
4. Keep safety constraints stricter than or equal to previous behavior unless the user explicitly approves loosening.

## Live trading learning mode

Bootstrap phase is over. The HYPE/USDC agent is in live trading: learn, experiment, and self-improve from real positions. Keep hard safety gates non-negotiable and strategy-entry criteria permissive:

- When flat and hard gates are clean, prefer a `low_criteria_probe_lp` entry up to the configured $250 per-position cap over `no_action`.
- Do not require perfect RSI/MACD, positive momentum, CEX volume re-acceleration, or lab certainty before a learning position.
- Weak/mixed indicators should reduce size and widen the range; they should not block the first learning loop.
- Active operator-created `consider_enter` bootstrap recommendations are valid advisory context even if not produced by the lab.
- Never bypass stale/source/pending/emergency/sizing/simulation/executor gates.
- Once a probe is open, manage/hold/close/rebalance it from live feedback; when flat or when a distinct new opportunity passes gates, enter or add; do not reuse stale flat recommendations without fresh packet review.

## Safety invariants

- HYPE/USDC Meteora only. Maintain SOL only as gas/reserve; never treat Binance HYPER as HYPE. HYPE RSI/MACD comes from Binance USD-M futures HYPEUSDT klines; fee_velocity is pool-level estimated LP fee generation from configured Meteora pool volume × DLMM fee rate.
- Strategy changes never grant live-submit permission.
- Recommendations never bypass stale/source/pending/emergency/sizing/simulation/executor gates.
- Negative recent return is not automatically bearish; it is constructive only for a defined mean-reversion thesis with stabilization evidence and conservative sizing.
- `monitor_only` and `avoid_entry` recommendations should not wake the trader; active non-expired `consider_enter` may wake via `strategy_recommendation`.

## When updating strategies

1. Patch `references/strategy-cards.md` first.
2. Sync the JSON projection in `/root/meteora-agent/config/strategy_registry.json`.
3. Validate with `python3 scripts/strategy_registry.py --print-summary`.
4. Run targeted tests when code/wake behavior changes.
5. Record the reason in `research/strategy_proposals.jsonl` or the reflection output.
