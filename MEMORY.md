# Meteora Agent Operational Memory

## Current stance
- Live scope: Meteora DLMM HYPE/USDC only. SOL gas reserve >=0.25. HYPE indicators from Binance USD-M HYPEUSDT + Jupiter/Meteora/RPC; exclude HYPER pair from scope.
- Per-position cap $250 (`config/trading_limits.json`); multiple positions allowed; portfolio cap only if `max_total_exposure_usd` configured.
- Fail closed: stale/disagreeing data, emergency stop, sync unknown before exposure increase, executor sim/build failure. Unresolved pendings block only the SAME position/operation (scope rule 2026-07-03).
- Portfolio: five active `two_sided_spot_lp` on ANCx (~$183–251 each, ~$1180 deployed); all active-at-bin; edges ~36–47%. Latest wake `material_price_move` (5m −74bps, 15m −85bps, RSI~38) + volume_growth: hold earning book; claimable ~$0.14 aggregate il_calculator wait; wallet USDC ~$0.59—no add.
- Pending: none.

## Lessons
- [provisional] One-sided USDC DLMM is a directional short-vol bet, not fee-neutral LP: cohort went econ-dead on HYPE uptrend (~$1k+ deployed, near-zero position fees for multi-day stretches) (n=7, as_of=2026-07-04, src=research/strategy_scorecard.json#one_sided_usdc) | falsify: next 3 one-sided USDC entries avg active-at-bin >=70% and econ-OOR <=20% | review: 2026-07-18
- [provisional] Pool fee_velocity is context only; position-level fee velocity + active-at-bin status prove OUR capital is earning (n=8, as_of=2026-07-04, src=decisions+scorecard#two_sided_spot_lp) | falsify: >=3 wakes where pool fee_velocity spikes but all open positions show inactive-at-active-bin yet we treat pool metric as add authority | review: 2026-07-18
- [provisional] `momentum_fee_lp` graded book shows 0% avg active-at-bin — do not treat pool fee spikes as momentum add authority (n=3, as_of=2026-07-04, src=research/strategy_scorecard.json#momentum_fee_lp) | falsify: 3 new momentum_fee_lp graded positions avg active-at-bin >=50% | review: 2026-07-18
- [provisional] `two_sided_spot_lp` open book: 100% active-at-bin on five ANCx positions (~0.75–0.92%/day fee yield on ledger) — prefer extending this shape over one-sided stacks when gates clean (n=5, as_of=2026-07-04, src=research/strategy_scorecard.json#two_sided_spot_lp) | falsify: next 5 two_sided graded positions avg active-at-bin <50% | review: 2026-07-18

## Active hypotheses
- [hypothesis] RSI/MACD should not wake alone until replay supports combined triggers (n=0, as_of=2026-07-04, src=wake_replay_pending) | falsify: replay shows RSI-only or MACD-only wakes beat combined baseline on missed-opportunity score | review: 2026-07-18
- [hypothesis] Volume growth + fee velocity beats raw volume alone for wake quality (n=0, as_of=2026-07-04, src=config/wake_conditions.json) | falsify: replay retune shows volume-only wakes match or beat volume+fee_velocity on net utility | review: 2026-07-18
- [hypothesis] Selective close/rebalance when inactive-at-active-bin while pool fees high and rebalance sim passes (n=0, as_of=2026-07-04, src=history/decision_log.jsonl) | falsify: 3 management actions from this signal fail fees-vs-IL gate vs hold in il_calculator | review: 2026-07-18
- [hypothesis] When flat and hard gates clean, favor `low_criteria_probe_lp` up to $250 over `no_action` (n=0, as_of=2026-07-04, src=constitution_live_learning) | falsify: 5 flat no_action intervals out-earn probe entries on equity vs 50/50 hold | review: 2026-07-18
- [hypothesis] Entry venue skews to ANCx from TVL/m5-fee habit (ledger n_ANCx=24, n_alt_pool graded=0 of 27 lifetime positions) (n=0, as_of=2026-07-04, src=history/position_ledger.jsonl,research/questions.md#Q6) | falsify: of the next 3 clean distinct `idle_wallet_capital` entries, place >=1 on the best per-dollar non-ANCx pool passing TVL/verification gates and compare fee yield per dollar-day vs contemporaneous ANCx adds | review: 2026-07-11

## Quarantine
- [hypothesis] `mean_reversion_dip_lp` entry quality can be good (high active %) but management must exit/rebalance when rally leaves USDC stack inactive (`active_above_owned_liquidity`) (n=2, as_of=2026-07-04, src=research/strategy_scorecard.json#mean_reversion_dip_lp) | falsify: 3 managed mean_reversion positions keep >=80% active-at-bin through 15%+ rally without rebalance | review: 2026-07-18

## Repeated failure patterns
- Watcher must not load signer material; reconcile pending before decisions; no duplicate unknown signatures.
- Bin width is a thesis decision: stable price -> concentrate; big moves -> widen. Record radius + reason from `market_trends.json` vol regime (open book uses radius 18 in volatile ~91st pct).
- Cron submit: after rebalance remove, run `market_watch` before `rebalance_resume` (post_remove_chain_sync gate).
- `honcho_search` unavailable in Hermes toolset — use scorecard/ledger/MEMORY.
- Long-lived unknown `claim_fees` pending on OOR leg (8Wez) blocked same-position ops for ~days until `expired_dropped` then close — avoid retry claim; close/rebalance path worked.

## Recent wake-policy changes
- 2026-07-04 reflection: replay 2676 snapshots; fee_velocity_growth_ratio 3.25 candidate −18 wakes (−1.8%); **no edit** — insufficient interpretable gain vs missed management risk.

## Data/indicator gaps
- Promoted features `seed_calm_high_fee`, `cand_pool_fee_hi_cex_vol_low` advisory only; funding/OI not in snapshots (Q3).
- Prediction grader: 1 structured grade since fleet deploy (E1Xu 6h fee-velocity miss 0.078 vs 0.08); enforce schema v2 predictions on all enters.

## Live trading learning mode
- Book fully deployed on proven `two_sided_spot_lp`; idle redeploy needs USDC (swap or close). Consider first `bid_ask_volatility_lp` trial when chop + not Spot-heavy per Q2 — currently Spot-heavy.

## Self-learning system
- Ground truth: `research/strategy_scorecard.json`, `history/position_ledger.jsonl`, `history/equity_curve.jsonl`. Equity ~$1184 vs hold-USDC +$65 vs 50/50 −$6.4 (price drift on HYPE rally).

## Model routing
- Trader: grok-composer-2.5-fast (high effort) with gpt-5.5 fallback. Lab/research/reflection: gpt-5.5 high reasoning with Composer fallback.