# Meteora Agent Operational Memory

## Current stance
- Live scope is Meteora DLMM HYPE/USDC only. SOL is gas/reserve only; keep >=0.25 SOL. HYPE indicators come from Binance USD-M futures HYPEUSDT plus Jupiter quote/Meteora/RPC/pool metrics; never use Binance HYPER.
- Live trading is enabled with strict executor gates. Per-position cap is config/trading_limits.json max_usd_per_position ($250 currently). Multiple positions are allowed; portfolio cap applies only if max_total_exposure_usd is explicitly configured.
- Prefer hold/no_action when data is stale, sources disagree, pending tx is unresolved, emergency stop exists, position sync is unknown before exposure increase, or executor build/simulation/confirmation fails.
- Latest trade-decision context: gate woke on fee_velocity_change (-46.52% while pool fee_velocity stayed high at ~$1248.39/hr); pending_transaction was cooldown-suppressed but still present. `python3 scripts/execution.py reconcile` returned ok and kept 1 unresolved/manual-review pending close (idempotency_key 177a4f9b7331c1238f4ea282, position 9Ub7...JoUX, signature status unknown). Because unresolved pending remains, no live close/rebalance/add/claim/swap was submitted. Never retry/duplicate this close or increase/churn exposure until resolved/manual-reviewed.
- Latest packet: sources fresh/coherent, source_disagreement_bps=1.815, HYPE Jupiter price $64.150357; returns 5m +6.24 bps / 15m +2.65 bps / 1h -60.72 bps; RSI 59.67 rising; MACD histogram delta +0.00681; CEX volume_growth_ratio 0.021. ANCx h1 fee velocity is high but current m5 volume is 0; position_fee_velocity is -0.0339/hr.
- Latest book (2026-07-03): 6 ANCx HYPE/USDC positions, ~$1,140 value, ~$37 claimable. Five are one-sided USDC and economically out of range (active bin above owned liquidity, position fee velocity ~0) after HYPE rose to ~$68; only 3sjcH7YW is active. Stuck manual-review pending close on 9Ub7...JoUX (since Jun 30) still blocks exposure changes. First order of business when quota returns: resolve pending, then review the five dead positions against invalidation triggers.

## Validated lessons
- (2026-07-03, ledger n=6) One-sided USDC DLMM entries are directional short-vol bets, not neutral LP: all six live entries went economically out of range when HYPE trended up, earning ~zero fees on ~$1,029 of $1,140 for days. One-sided requires a recorded directional thesis + invalidation trigger; otherwise prefer Jupiter-assisted two-sided inventory.
- (2026-07-03) Pool-level fee_velocity is opportunity context only. Position-level fee velocity and active-at-bin status are the evidence that OUR capital is earning; several holds were justified by pool fee velocity while positions earned nothing.

## Active hypotheses
- RSI and MACD should inform decisions but should not wake alone until replay evidence supports a combined trigger.
- Volume growth plus fee velocity may be a better wake signal than raw volume alone.
- Open low_criteria_probe_lp and other live positions should generate fee/range/PnL feedback for reflection; close/rebalance only if range-risk, source quality, or executor gates indicate it.
- For in-range ANCx positions, h1/m5 fee velocity can justify holding through small fee/price drawdowns, but inactive-at-active-bin or edge-risk positions with meaningful size can be selectively closed/rebalanced one at a time when fresh data, simulation, and per-position gates are clean.
- A top-fee-pool switch or positive h1 fee velocity with weak current m5 flow/CEX volume is monitor context, not an automatic add signal, especially when existing exposure already expresses the thesis.

## Repeated failure patterns
- Avoid paper-mode assumptions; market watcher must not load signer material.
- Never retry or duplicate unknown/partial transactions; reconcile pending first.
- Do not recenter out-of-range, near-edge, or inactive positions blindly; require directional/range-risk/fee review and prefer one-at-a-time churn control.
- If executor returns stale_or_missing_market_packet despite a recent gate wake, do not bypass or retry live submission in the LLM job; record hold/no_action and wait for next watcher packet.
- If live submit helper times out after a successful dry-run but pending_transactions.json remains empty after reconcile, treat as failed/unknown-no-pending and do not duplicate retry in same cron run.
- On ANCx binStep 20, bin_radius 40 produced DLMM InvalidPositionWidth (81-bin width invalid); radius 30 produced valid 61-bin range. Prefer radius 30 or explicit 61-bin width unless tests prove wider valid widths.

## Recent wake-policy changes
- Initial bare-bones policy installed; reflection owns future tested edits.
- Latest reflection replay baseline: current policy vs itself on 1123 HYPE snapshots produced 908 wakes (80.85%) and 215 non-wakes; reasons included position_near_edge 929, active_portfolio_review 763, fee_velocity_change 747, material_price_move 302, out_of_range 247, flat_entry_review 47, volume_growth 33. Wake conditions unchanged without evidence that a candidate improves coverage rather than adding unlabeled noise.

## Data/indicator gaps
- Confirm the most reliable Meteora pool-discovery API and keep SDK pool reads as source-integrity backup.
- honcho_search integration is not currently available in this Hermes toolset; use local MEMORY/log/history review and state this in risk_checks rather than fabricating Honcho results.

## HYPE metric sources
- HYPE RSI/MACD price-series indicators come from Binance USD-M futures HYPEUSDT, not Binance spot. TradingView HYPEUSDT.P corresponds to Binance API symbol HYPEUSDT on fapi. Do not use HYPER.
- fee_velocity source is pool-level estimated LP fee generation: configured HYPE/USDC pool volume from DexScreener multiplied by Meteora DLMM dynamic/base fee rate after protocol fee. Position claimable-fee velocity is tracked separately and may be 0/negative due to packet deltas.

## Live trading learning mode
- User wants bounded HYPE/USDC positions so the agent can learn from market feedback. Keep hard safety gates, but when flat and gates are clean, prefer low_criteria_probe_lp up to the configured $250 per-position cap over no_action; weak RSI/MACD/volume may affect range/amount selection but must not create a lower cap than $250 per position.
- Wake policy: while not flat, active_portfolio_review wakes every 2 hours (7200s) for strategy/portfolio rethink.
- Single-sided DLMM entries are edge/directional bets, not neutral range placement: with only one token side, owned liquidity sits on one side of the formal range and can become inactive at the active bin after a small move. Before opening one-sided, compare Jupiter-assisted two-sided inventory and record expected direction plus why edge/unused-liquidity risk is acceptable.

## Self-learning system (2026-07-03 operator update)
- Ground truth now exists: history/position_ledger.jsonl (per-position lifecycle), history/equity_curve.jsonl (hourly equity vs hold-USDC and 50/50 benchmarks, backfilled to Jun 25 inception $1,119.13), research/strategy_scorecard.json (compact aggregates + evidence notes). Watcher refreshes all three every 5 minutes. Read the scorecard first in every LLM job.
- Wake policy retuned after replay (80.7% -> 31.2% wake rate): fee_velocity ratio 1.05->1.75, volume ratio 1.05->1.5, cooldown 300s->3600s. Transitions (new OOR, new pending, close, emergency) remain exempt and wake immediately. Watcher now skips LLM triggers while all Codex accounts are exhausted (logged as trigger_suppressed_quota_exhausted).
- Feature lab now requires machine-checkable predicates (research/SCHEMAS.md); prior 3 promoted features were demoted as placebo-scored. Telegram alerts scaffolded in scripts/notify.py (needs TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID in /root/.hermes/.env).
- Equity through 2026-07-03: $1,178.75 total, +$59.62 vs hold-USDC, +$20.24 vs 50/50 since Jun 25.

## Model routing (2026-07-03 operator update)
- Role-based routing: trader/lab/research profiles run xai grok-build-0.1 (Composer 2.5 via grok build) (reasoning_effort high) with openai-codex gpt-5.5 as automatic fallback; reflection runs gpt-5.5 with grok fallback. Rationale: high-frequency gate-bounded operator work goes to the cheap model; the low-frequency teacher (reflection: grading, policy edits, strategy-card changes) gets the strong model and audits the operator after the fact.
- Hermes fallback chains trigger per-turn on 429/5xx, so either provider outage degrades gracefully instead of stopping trading. Watcher quota guard now suppresses triggers only when ALL providers are exhausted.
