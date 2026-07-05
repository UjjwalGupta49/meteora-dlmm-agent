# Meteora Agent Operational Memory

## Current stance
- Live scope: Meteora DLMM HYPE/USDC only. SOL gas reserve >=0.25. HYPE indicators from Binance USD-M HYPEUSDT + Jupiter/Meteora/RPC; exclude HYPER pair from scope.
- Per-position cap $500 user limit (`config/trading_limits.json`); multiple positions allowed; portfolio cap only if `max_total_exposure_usd` configured.
- Fail closed: stale/disagreeing data, emergency stop, sync unknown before exposure increase, executor sim/build failure. Unresolved pendings block only the SAME position/operation.
- Portfolio: **3 open** `two_sided_spot_lp`: ANCx ~$195 (`KCP2mDre` r12); **6F4r** ~$280 (`8P4smQfZ` r24); **F2Bst** ~$237 (`7LeFF8G` r30). ~0.53 SOL; wallet HYPE-heavy.
- Pending: none. Latest: **fee_velocity_change** — **hold** (pool −55% context; F2Bst ~0.062/h, ANCx/6F4r packet low ~0.001/h with 6h grace); claims ~0.62 deferred. Prior portfolio review batch claims confirmed. No add (flat, USDC ~0). Watch: ANCx/6F4r velocity floor; ANCx edge ~21%.
- **Primary grade:** equity ~$1163 vs hold-HYPE **−$50** (`pnl_vs_hold_hype`); vs hold-USDC **+$44**; vs 50/50 **~−$3** — HYPE beta/IL on deployed LP vs wallet HYPE remainder; vs passive_lp **+$14** context only.

## Lessons
- [provisional] One-sided USDC DLMM is a directional short-vol bet, not fee-neutral LP: cohort went econ-dead on HYPE uptrend (~$1k+ deployed, near-zero position fees for multi-day stretches) (n=7, as_of=2026-07-04, src=research/strategy_scorecard.json#one_sided_usdc) | falsify: next 3 one-sided USDC entries avg active-at-bin >=70% and econ-OOR <=20% | review: 2026-07-18
- [provisional] Pool fee_velocity is context only; position-level fee velocity + active-at-bin status prove OUR capital is earning (n=8, as_of=2026-07-04, src=decisions+scorecard#two_sided_spot_lp) | falsify: >=3 wakes where pool fee_velocity spikes but all open positions show inactive-at-active-bin yet we treat pool metric as add authority | review: 2026-07-18
- [hypothesis] Holding worst equal-range venue without migrate requires staked hold prediction; if live fees stay below invalidation_enforcement floor past grace, close beats re-hold (n=1, as_of=2026-07-04, src=operator_anti_incumbency+2CmfH9) | falsify: next 2 holds on worst-venue replay rank recover to >=0.002/h live without close | review: 2026-07-11
- [provisional] `momentum_fee_lp` graded book shows 0% avg active-at-bin — do not treat pool fee spikes as momentum add authority (n=3, as_of=2026-07-04, src=research/strategy_scorecard.json#momentum_fee_lp) | falsify: 3 new momentum_fee_lp graded positions avg active-at-bin >=50% | review: 2026-07-18
- [provisional] `two_sided_spot_lp` open book: high active-at-bin on recent ANCx/6F4r/F2Bst cohort; position-level capture can oscillate packet-to-packet while pool spikes (n=13, as_of=2026-07-05, src=scorecard+ledger) | falsify: next 5 two_sided graded positions avg active-at-bin <50% | review: 2026-07-18

## Active hypotheses
- [hypothesis] RSI/MACD should not wake alone until replay supports combined triggers (n=0, as_of=2026-07-04, src=wake_replay_pending) | falsify: replay shows RSI-only or MACD-only wakes beat combined baseline on missed-opportunity score | review: 2026-07-18
- [hypothesis] Volume growth + fee velocity beats raw volume alone for wake quality (n=0, as_of=2026-07-04, src=config/wake_conditions.json) | falsify: replay retune shows volume-only wakes match or beat volume+fee_velocity on net utility | review: 2026-07-18
- [hypothesis] Deliberate USDC cash when sizer=0 beats thin-edge idle_wallet/entry_opportunity adds on `pnl_vs_hold_hype` (n=0, as_of=2026-07-04, src=decisions 464-472) | falsify: 5 intervals where sizer-blocked adds would have out-earned cash on equity vs hold-HYPE | review: 2026-07-18
- [hypothesis] Entry venue skews to ANCx from TVL habit; F2Bst/6F4r trials needed for graded non-ANCx n (n=2, as_of=2026-07-05, src=ledger+questions Q6/Q8) | falsify: next 3 clean entries place >=1 on best per-dollar non-ANCx passing gates and beat ANCx fee/$-day | review: 2026-07-11

## Quarantine
- [hypothesis] Prior flat reassessment “entry_planner favors ANCx over alt pools” was equal-bin-radius artifact; at equal price_range_pct 4.8% two_sided $200 replay ranks F2Bst > 6F4r > ANCx (n=1, as_of=2026-07-04, src=sim/entry_planner) | falsify: next 3 venue reviews at equal price_range_pct disagree with ordering on live position fee velocity | review: 2026-07-11
- [hypothesis] `mean_reversion_dip_lp` entry quality can be good (high active %) but management must exit/rebalance when rally leaves USDC stack inactive (n=2, as_of=2026-07-04, src=scorecard#mean_reversion_dip_lp) | falsify: 3 managed mean_reversion positions keep >=80% active-at-bin through 15%+ rally without rebalance | review: 2026-07-18

## Repeated failure patterns
- Signer material only on execution paths; reconcile pending before decisions; no duplicate unknown signatures.
- Bin width is a thesis decision: stable price -> concentrate; big moves -> widen. Record radius + reason from `market_trends.json` vol regime.
- Cron submit: after rebalance remove, run `market_watch` before `rebalance_resume` (post_remove_chain_sync gate).
- `honcho_search` unavailable in Hermes toolset — use scorecard/ledger/MEMORY.
- Packet-to-packet `position_fee_velocity` delta noise: avoid single-reading closes while active-at-bin and 6h grace remain open.
- Batch claims on `active_portfolio_review` when claim-check verdict claim (not per-wake micro-claims).

## Recent wake-policy changes
- 2026-07-05 reflection: replay 2997 snapshots — wake_frequency **15.55%** (466 wakes); `fee_velocity_growth_ratio` **3.25** candidate still **+~72 wakes** vs current (prior replay) — reject. Evidence gate: **1** new hit/miss grade since last row (**<5**). trading_limits untouched.

## Data/indicator gaps
- Promoted features `seed_calm_high_fee`, `cand_pool_fee_hi_cex_vol_low` advisory only; **funding/OI not in snapshots (Q3 proposed twice, unimplemented)** — escalate.
- Prediction grader: enforce schema v2 on all enters; 6h 0.08–0.12 USD/h theses grading 1 hit / 3 miss on tight band.

## Live trading learning mode
- Three-pool two_sided book + deliberate USDC cash when sizer=0; F2Bst/6F4r exploration open; first `bid_ask_volatility_lp` when chop evidence (Q2).

## Self-learning system
- Ground truth: `research/strategy_scorecard.json`, `history/position_ledger.jsonl`, `history/equity_curve.jsonl`.

## Model routing
- Trader: grok-composer-2.5-fast (high effort) with gpt-5.5 fallback. Lab/research/reflection: gpt-5.5 high reasoning with Composer fallback.