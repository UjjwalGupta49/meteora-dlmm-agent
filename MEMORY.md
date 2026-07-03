# Meteora Agent Operational Memory

## Current stance
- Live scope: Meteora DLMM HYPE/USDC only. SOL gas reserve >=0.25. HYPE indicators from Binance USD-M HYPEUSDT + Jupiter/Meteora/RPC; never HYPER.
- Per-position cap $250 (`config/trading_limits.json`); multiple positions allowed; portfolio cap only if `max_total_exposure_usd` configured.
- Fail closed: stale/disagreeing data, emergency stop, sync unknown before exposure increase, executor sim/build failure. Unresolved pendings block only the SAME position/operation (scope rule 2026-07-03); unrelated actions proceed through their own gates.
- Portfolio: legacy OOR USDC `8Wez…` (~$250, ~$8.53 claimable) plus active `two_sided_spot_lp` `6N7New…` (~$248, radius 20, **active-at-bin** ~47.5%). `8Wez…` ops blocked by same-position unknown `claim_fees` pending (reconcile each wake, sig still not_found). Latest wake `material_price_move` (+15m ~48bps) → **hold** `6N7New` (still earning ~$0.33/h at active bin); when `8Wez` unblocked prefer close/rebalance over re-claim.
- Pending: unknown `claim_fees` on `8Wez…` (manual_review, sig not_found) — blocks only `8Wez` ops; do not retry claim/close there until `expired_dropped` or manual clear.

## Validated lessons
- One-sided USDC DLMM = directional short-vol bet: six entries went econ-dead on HYPE uptrend; ~$1,029 of ~$1,140 earned ~zero fees for days. Record directional thesis + invalidation; prefer Jupiter-assisted two-sided when quote quality allows.
- Pool fee_velocity is context only; position-level fee velocity + active-at-bin status prove OUR capital is earning.
- `mean_reversion_dip_lp` entry quality can be good (high active %) but **management** must exit/rebalance when rally leaves USDC stack inactive (`active_above_owned_liquidity`).
- `momentum_fee_lp` closed book shows 0% active-at-bin — do not treat pool fee spikes as momentum add authority.

## Active hypotheses
- RSI/MACD should not wake alone until replay supports combined triggers.
- Volume growth + fee velocity > raw volume alone for wakes.
- `two_sided_spot_lp` trial `6N7New…` grades coverage-gap hypothesis (wallet-fundable mixed inventory, radius 20, calm vol).
- Selective close/rebalance for inactive-at-active-bin when pool fees high and rebalance sim passes.

## Repeated failure patterns
- Watcher must not load signer material; reconcile pending before decisions; no duplicate unknown signatures.
- Bin width is a thesis decision: expect stable price -> concentrate (narrow range); expect big moves -> widen. Choose fresh per entry from volatility evidence (`market_trends.json`), record radius + reason. No default width. DLMM rejects too-wide builds safely at simulation (InvalidPositionWidth); a width rejection is evidence only about that width, not narrower ranges.
- Cron submit: after rebalance remove, run `market_watch` before `rebalance_resume` (post_remove_chain_sync gate).
- `honcho_search` unavailable in Hermes toolset — use scorecard/ledger/MEMORY.

## Recent wake-policy changes
- Replay (2437 snapshots): prior retune holding; no edit this cycle.

## Data/indicator gaps
- Promoted feature `seed_calm_high_fee` advisory only; three prior promotions demoted for placebo scoring.

## Live trading learning mode
- When flat + clean hard gates: prefer `low_criteria_probe_lp` up to $250 over no_action.
- With open book: manage inactive/OOR one-at-a-time; rebalance recenter beats passive hold when newly inactive on rally + pool fee opportunity.

## Self-learning system
- Ground truth: `research/strategy_scorecard.json`, `history/position_ledger.jsonl`, `history/equity_curve.jsonl`.

## Model routing
- Trader: grok-composer-2.5-fast (high effort) with gpt-5.5 fallback. Lab/research/reflection: gpt-5.5 high reasoning with Composer fallback.
