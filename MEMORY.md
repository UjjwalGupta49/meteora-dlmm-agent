# Meteora Agent Operational Memory

## Current stance
- Live scope: Meteora DLMM HYPE/USDC only. SOL gas reserve >=0.25. HYPE indicators from Binance USD-M HYPEUSDT + Jupiter/Meteora/RPC; never HYPER.
- Per-position cap $250 (`config/trading_limits.json`); multiple positions allowed; portfolio cap only if `max_total_exposure_usd` configured.
- Fail closed: stale/disagreeing data, emergency stop, sync unknown before exposure increase, executor sim/build failure. Unresolved pendings block only the SAME position/operation (scope rule 2026-07-03); unrelated actions proceed through their own gates.
- Portfolio: two legacy OOR ANCx legs `8Wez…`/`AJ2Uk…` (~$250 each, active_above_owned_liquidity) plus active `mean_reversion_dip_lp` `6Kzno…` (~$248, in-range, bin_radius 30). Closed stub `9Ub7…` (~$30 OOR) this wake; `5Nukt…` close confirmed (ledger closed). `3sjcH7…` mean-reversion duplicate closed earlier; `6Kzno` holds dip thesis. Trust `state/open_positions.json` after reconcile/sync.
- Pending: unknown `claim_fees` on `8Wez…` (manual_review, sig not_found) blocks **all** ANCx `claim_fees` until `expired_dropped` (~6h) or manual clear; skip claim retry on `8Wez`. `AJ2Uk` claim still deferred by pool-level duplicate guard. ~$17 claimable on OOR legs when pending clears.

## Validated lessons
- One-sided USDC DLMM = directional short-vol bet: six entries went econ-dead on HYPE uptrend; ~$1,029 of ~$1,140 earned ~zero fees for days. Record directional thesis + invalidation; prefer Jupiter-assisted two-sided when quote quality allows.
- Pool fee_velocity is context only; position-level fee velocity + active-at-bin status prove OUR capital is earning.
- `mean_reversion_dip_lp` (n=1) shows highest active-at-bin % in scorecard; `momentum_fee_lp` closed book shows 0% active-at-bin — do not treat pool fee spikes as momentum add authority.
- Equity can beat hold-USDC while many positions are inactive — PnL includes fees/closed legs; inactive exposure still ties capital and learning value.

## Active hypotheses
- RSI/MACD should not wake alone until replay supports combined triggers.
- Volume growth + fee velocity > raw volume alone for wakes.
- `two_sided_spot_lp` / `bid_ask_volatility_lp` still need graded live trials (coverage gap).
- Selective one-at-a-time close/rebalance for inactive-at-active-bin or formal OOR when pending clear and sim passes.

## Repeated failure patterns
- Watcher must not load signer material; reconcile pending before decisions; no duplicate unknown signatures.
- ANCx binStep 20: radius 30 (61 bins) valid; radius 40 invalid width.
- Cron submit timeout with empty pending after reconcile = unknown-no-pending, no duplicate retry same run.
- `honcho_search` unavailable in Hermes toolset — use scorecard/ledger/MEMORY; state in risk_checks.

## Recent wake-policy changes
- Current policy replay (2437 snapshots): 762 wakes (31.27%); top reasons: active_portfolio_review 303, position_near_edge 303, fee_velocity_change 169, position_liquidity_inactive 117, out_of_range 74. **No edit this cycle** — prior retune (fee_velocity 1.75, volume 1.5, cooldown 3600s) holding; no candidate improved interpretable coverage.

## Data/indicator gaps
- Promoted feature `seed_calm_high_fee` (fee_velocity>700, src_dis<20) is advisory; three prior promotions demoted for placebo scoring.
- Telegram notify needs TELEGRAM_* in ~/.hermes/.env.

## Live trading learning mode
- When flat + clean hard gates: prefer `low_criteria_probe_lp` up to $250 over no_action; weak indicators shape range/size, not cap.
- With open book: manage inactive/OOR one-at-a-time; do not stack one-sided USDC adds into uptrend without stabilization thesis.

## Self-learning system
- Ground truth: `research/strategy_scorecard.json`, `history/position_ledger.jsonl`, `history/equity_curve.jsonl` (watcher refreshes). Read scorecard first in LLM jobs.
- Watcher suppresses LLM when all Codex accounts exhausted (`trigger_suppressed_quota_exhausted`).

## Model routing
- Trader: grok-composer-2.5-fast (high effort) with gpt-5.5 fallback. Lab/research/reflection: gpt-5.5 at reasoning_effort high with Composer fallback. Rationale: trader is high-frequency and executor-gate-bounded; lab/research/reflection produce the evidence and policy edits that shape all future decisions.