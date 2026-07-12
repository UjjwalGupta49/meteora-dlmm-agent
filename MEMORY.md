# Meteora Agent Operational Memory

## Current stance
- Live scope: Meteora DLMM HYPE/USDC core + gated non-core via scanner/token_safety. SOL gas reserve >=0.25.
- Per-position cap $500 user limit; multiple positions allowed.
- Fail closed: stale/disagreeing data, emergency stop, sync unknown, executor sim failure; pendings scope same position/operation only.
- Portfolio: **1 open** core `two_sided_spot_lp`: ANCx EoWX6h ~$258 in-range/active-at-bin edge ~37%; pending none; claimable ~$0.16 (defer batch claim until active_portfolio_review).
- **Latest grade:** alpha_scoreboard pnl_vs_hold_hype **-$14.06** (24h delta -$0.85); ANCx **best** owned 24h Fee/TVL (0.0743%); 6F4r leads best-available (0.1659%); add blocked sizer=0; Jupiter route-share 75% 6F4r.

## Lessons
- [provisional] One-sided USDC DLMM is a directional short-vol bet, not fee-neutral LP: cohort went econ-dead on HYPE uptrend (~$1k+ deployed, near-zero position fees for multi-day stretches) (n=7, as_of=2026-07-04, src=research/strategy_scorecard.json#one_sided_usdc) | falsify: next 3 one-sided USDC entries avg active-at-bin >=70% and econ-OOR <=20% | review: 2026-07-18
- [provisional] Pool fee_velocity is context only; position-level fee velocity + active-at-bin status prove OUR capital is earning (n=8, as_of=2026-07-04, src=decisions+scorecard#two_sided_spot_lp) | falsify: >=3 wakes where pool fee_velocity spikes but all open positions show inactive-at-active-bin yet we treat pool metric as add authority | review: 2026-07-18
- [provisional] `momentum_fee_lp` graded book shows 0% avg active-at-bin — do not treat pool fee spikes as momentum add authority (n=3, as_of=2026-07-04, src=research/strategy_scorecard.json#momentum_fee_lp) | falsify: 3 new momentum_fee_lp graded positions avg active-at-bin >=50% | review: 2026-07-18
- [provisional] `two_sided_spot_lp` stays active well but is not automatically alpha: high active-at-bin (~93%) and fee yield (~1.55%/day) coexist with near-flat/slightly negative `pnl_vs_hold_at_entry_usd` as IL/beta drag offsets fees (n=46, as_of=2026-07-12, src=research/strategy_scorecard.json#two_sided_spot_lp) | falsify: next 5 two_sided graded positions avg active-at-bin <50% or avg pnl_vs_hold_at_entry_usd >$1 with comparable fee yield | review: 2026-07-26

## Active hypotheses
- [hypothesis] RSI/MACD should not wake alone until replay supports combined triggers (n=0, as_of=2026-07-04, src=wake_replay_pending) | falsify: replay shows RSI-only or MACD-only wakes beat combined baseline on missed-opportunity score | review: 2026-07-18
- [hypothesis] Volume growth + fee velocity beats raw volume alone for wake quality (n=0, as_of=2026-07-04, src=config/wake_conditions.json) | falsify: replay retune shows volume-only wakes match or beat volume+fee_velocity on net utility | review: 2026-07-18
- [hypothesis] Deliberate USDC cash when sizer=0 beats thin-edge idle_wallet/entry_opportunity adds on `pnl_vs_hold_hype` (n=1, as_of=2026-07-07, src=decision entry_opportunity ANCx sizer=0) | falsify: 5 intervals where sizer-blocked adds would have out-earned cash on equity vs hold-HYPE | review: 2026-07-18


## Quarantine
- [hypothesis] Worst-venue holds need explicit live-fee recovery evidence; if held position fees stay below the earnings floor beyond grace, close/migrate beats passive re-hold (n=1, as_of=2026-07-12, src=expired_review_2CmfH9) | falsify: next 2 worst-ranked venue holds recover to >=0.002 USD/h live without close/migrate | review: 2026-07-26
- [retired] ANCx-only venue skew concern was addressed by non-ANCx trials; future venue choice should be fee-per-dollar/depth/route-share evidence, not the old “need F2Bst/6F4r trials” prompt (n=3, as_of=2026-07-12, src=ledger+questions_Q8_Q11) | falsify: future ledger again shows 5 clean entries all default to ANCx while non-ANCx ranked best-per-dollar and passed depth gates | review: 2026-07-26
- [retired] Equal-bin-radius planner ranking was an artifact; equal price-range reviews must include active-bin depth and realized position fee capture before ranking F2Bst/6F4r/ANCx (n=3, as_of=2026-07-12, src=questions_Q8_Q11+ledger) | falsify: 3 future equal-price-range entries show planner rank alone predicts realized fee/$ better than depth-adjusted ranking | review: 2026-07-26
- [hypothesis] `mean_reversion_dip_lp` entry quality can be good (high active %) but management must exit/rebalance when rally leaves USDC stack inactive (n=2, as_of=2026-07-04, src=scorecard#mean_reversion_dip_lp) | falsify: 3 managed mean_reversion positions keep >=80% active-at-bin through 15%+ rally without rebalance | review: 2026-07-18

## Repeated failure patterns
- Signer material only on execution paths; reconcile pending before decisions; no duplicate unknown signatures.
- Bin width is a thesis decision: stable price -> concentrate; big moves -> widen. Record radius + reason from `market_trends.json` vol regime.
- Cron submit: after rebalance remove, run `market_watch` before `rebalance_resume` (post_remove_chain_sync gate).
- F2Bst two_sided width: r60 rebalance_add fails InvalidRealloc on-chain; use r24 (49 bins) unless sim proves wider feasible.
- `honcho_search` unavailable in Hermes toolset — use scorecard/ledger/MEMORY.
- Midcap `consider_enter` wakes cannot live-submit until `execution_helper.cjs` `dlmm()` accepts non-HYPE/USDC pools (current error `pool_not_hype_usdc`).
- Packet-to-packet `position_fee_velocity` delta noise: avoid single-reading closes while active-at-bin and 6h grace remain open.
- Batch claims on `active_portfolio_review` when claim-check verdict claim (not per-wake micro-claims).
- Expired `inventory_posture` requires restore or fresh journal — stale USDC-in-LP thesis does not auto-renew.
- Watcher `entry_opportunity` can fire when `position_sizer` fixed_cost_check still returns 0 — journal no_action with sizer trace.
- If executor returns `stale_or_missing_market_packet` despite a recent gate wake, do not bypass or retry live submission in the LLM job; record hold/no_action and wait for the next watcher packet.
- Rapid rally after downside-OOR recenter can flip to upside-OOR USDC stack within minutes — cooldown-exempt OOR rebalance required (HrSNL pattern 2026-07-07).
- Rebalance remove `not_found` leaves position on-chain — hold/manage other legs; no duplicate remove until pending expires_dropped or manual clear.

## Recent wake-policy changes
- 2026-07-12 reflection: replay 5059 snapshots — current-policy wake_frequency **16.31%** (825 wakes); no candidate applied. 23 hit/miss grades since last reflection and 44 since last applied change meet evidence gate, but no interpretable threshold edit improved missed-management coverage. trading_limits untouched.

## Data/indicator gaps
- Funding/OI now appear in latest packets (`market.perp` + short_history); questions.md Q3 still says proposed/unimplemented, so scout/lab should close or convert it into scored predicates.
- Prediction grader: 23 new structured hit/miss grades since the prior reflection (18 hit / 5 miss); OOR/recenter theses remain mostly hit, but F2Bst repeat recenter and some narrow DXfn/4vQax expectations missed.

## Live trading learning mode
- Two-pool F2Bst/6F4r exploration book; first `bid_ask_volatility_lp` when chop evidence (Q2).

## Self-learning system
- Ground truth: `research/strategy_scorecard.json`, `history/position_ledger.jsonl`, `history/equity_curve.jsonl`.

## Model routing
- Trader: grok-composer-2.5-fast (high effort) with gpt-5.5 fallback. Lab/research/reflection: gpt-5.5 high reasoning with Composer fallback.