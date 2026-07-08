# Meteora Agent Operational Memory

## Current stance
- Live scope: Meteora DLMM HYPE/USDC only. SOL gas reserve >=0.25. HYPE indicators from Binance USD-M HYPEUSDT + Jupiter/Meteora/RPC; exclude HYPER pair from scope.
- Per-position cap $500 user limit (`config/trading_limits.json`); multiple positions allowed; portfolio cap only if `max_total_exposure_usd` configured.
- Fail closed: stale/disagreeing data, emergency stop, sync unknown before exposure increase, executor sim/build failure. Unresolved pendings block only the SAME position/operation.
- Portfolio: **3 open** `two_sided_spot_lp`: **ANCx** 4oDBT88 ~$261, **F2Bst** FSeTsxP2 ~$226, **6F4r** D3d2ruhJ ~$257; all formally/economically **downside-OOR** (active below owned liquidity), HYPE-only stacks, ~$0.01/h position fee velocity each. Wallet: SOL ~0.53, USDC ~$428, HYPE share ~63.6%.
- Pending: F2Bst rebalance remove **expired_dropped** (reconciled; sig not_found) — does not globally block; skip duplicate F2Bst remove/resume until manual clear or fresh intent.
- **Primary grade:** pnl_vs_hold_hype ~-$26; 24h delta +$26. **entry_opportunity** DXfn woke trader but `position_sizer` **recommended_usd=0** (fixed_cost_check) — deliberate USDC posture vs thin-edge 4th pool. Multi-leg OOR management deferred to **active_portfolio_review** (cooldown-suppressed); 6F4r rebalance remove sim OK on fresh packet when portfolio review runs.

## Lessons
- [provisional] One-sided USDC DLMM is a directional short-vol bet, not fee-neutral LP: cohort went econ-dead on HYPE uptrend (~$1k+ deployed, near-zero position fees for multi-day stretches) (n=7, as_of=2026-07-04, src=research/strategy_scorecard.json#one_sided_usdc) | falsify: next 3 one-sided USDC entries avg active-at-bin >=70% and econ-OOR <=20% | review: 2026-07-18
- [provisional] Pool fee_velocity is context only; position-level fee velocity + active-at-bin status prove OUR capital is earning (n=8, as_of=2026-07-04, src=decisions+scorecard#two_sided_spot_lp) | falsify: >=3 wakes where pool fee_velocity spikes but all open positions show inactive-at-active-bin yet we treat pool metric as add authority | review: 2026-07-18
- [hypothesis] Holding worst equal-range venue without migrate requires staked hold prediction; if live fees stay below invalidation_enforcement floor past grace, close beats re-hold (n=1, as_of=2026-07-04, src=operator_anti_incumbency+2CmfH9) | falsify: next 2 holds on worst-venue replay rank recover to >=0.002/h live without close | review: 2026-07-11
- [provisional] `momentum_fee_lp` graded book shows 0% avg active-at-bin — do not treat pool fee spikes as momentum add authority (n=3, as_of=2026-07-04, src=research/strategy_scorecard.json#momentum_fee_lp) | falsify: 3 new momentum_fee_lp graded positions avg active-at-bin >=50% | review: 2026-07-18
- [provisional] `two_sided_spot_lp` open book: high active-at-bin on recent 6F4r/F2Bst cohort; position-level capture can oscillate packet-to-packet while pool spikes (n=13, as_of=2026-07-05, src=scorecard+ledger) | falsify: next 5 two_sided graded positions avg active-at-bin <50% | review: 2026-07-18

## Active hypotheses
- [hypothesis] RSI/MACD should not wake alone until replay supports combined triggers (n=0, as_of=2026-07-04, src=wake_replay_pending) | falsify: replay shows RSI-only or MACD-only wakes beat combined baseline on missed-opportunity score | review: 2026-07-18
- [hypothesis] Volume growth + fee velocity beats raw volume alone for wake quality (n=0, as_of=2026-07-04, src=config/wake_conditions.json) | falsify: replay retune shows volume-only wakes match or beat volume+fee_velocity on net utility | review: 2026-07-18
- [hypothesis] Deliberate USDC cash when sizer=0 beats thin-edge idle_wallet/entry_opportunity adds on `pnl_vs_hold_hype` (n=1, as_of=2026-07-07, src=decision entry_opportunity ANCx sizer=0) | falsify: 5 intervals where sizer-blocked adds would have out-earned cash on equity vs hold-HYPE | review: 2026-07-18
- [hypothesis] Entry venue skews to ANCx from TVL habit; F2Bst/6F4r trials needed for graded non-ANCx n (n=4, as_of=2026-07-06, src=ledger+open book) | falsify: next 3 clean entries place >=1 on best per-dollar non-ANCx passing gates and beat ANCx fee/$-day | review: 2026-07-11

## Quarantine
- [hypothesis] Prior flat reassessment “entry_planner favors ANCx over alt pools” was equal-bin-radius artifact; at equal price_range_pct 4.8% two_sided $200 replay ranks F2Bst > 6F4r > ANCx (n=1, as_of=2026-07-04, src=sim/entry_planner) | falsify: next 3 venue reviews at equal price_range_pct disagree with ordering on live position fee velocity | review: 2026-07-11
- [hypothesis] `mean_reversion_dip_lp` entry quality can be good (high active %) but management must exit/rebalance when rally leaves USDC stack inactive (n=2, as_of=2026-07-04, src=scorecard#mean_reversion_dip_lp) | falsify: 3 managed mean_reversion positions keep >=80% active-at-bin through 15%+ rally without rebalance | review: 2026-07-18

## Repeated failure patterns
- Signer material only on execution paths; reconcile pending before decisions; no duplicate unknown signatures.
- Bin width is a thesis decision: stable price -> concentrate; big moves -> widen. Record radius + reason from `market_trends.json` vol regime.
- Cron submit: after rebalance remove, run `market_watch` before `rebalance_resume` (post_remove_chain_sync gate).
- F2Bst two_sided width: r60 rebalance_add fails InvalidRealloc on-chain; use r24 (49 bins) unless sim proves wider feasible.
- `honcho_search` unavailable in Hermes toolset — use scorecard/ledger/MEMORY.
- Packet-to-packet `position_fee_velocity` delta noise: avoid single-reading closes while active-at-bin and 6h grace remain open.
- Batch claims on `active_portfolio_review` when claim-check verdict claim (not per-wake micro-claims).
- Expired `inventory_posture` requires restore or fresh journal — stale USDC-in-LP thesis does not auto-renew.
- Watcher `entry_opportunity` can fire when `position_sizer` fixed_cost_check still returns 0 — journal no_action with sizer trace.
- If executor returns `stale_or_missing_market_packet` despite a recent gate wake, do not bypass or retry live submission in the LLM job; record hold/no_action and wait for the next watcher packet.
- Rapid rally after downside-OOR recenter can flip to upside-OOR USDC stack within minutes — cooldown-exempt OOR rebalance required (HrSNL pattern 2026-07-07).
- Rebalance remove `not_found` leaves position on-chain — hold/manage other legs; no duplicate remove until pending expires_dropped or manual clear.

## Recent wake-policy changes
- 2026-07-06 reflection: replay 3312 snapshots — wake_frequency **15.88%** (526 wakes); `fee_velocity_growth_ratio` **3.25** candidate **+85 wakes** (+2.46pp) — reject. Evidence gate met (9 new hit/miss grades) but change worsens noise. trading_limits untouched.

## Data/indicator gaps
- Promoted features `seed_calm_high_fee`, `cand_pool_fee_hi_cex_vol_low` advisory only; **funding/OI not in snapshots (Q3 proposed twice, unimplemented)** — escalate per questions.md lifecycle.
- Prediction grader: 9 new structured grades this cycle; OOR-recenter theses mostly **hit** at 0.05–0.08 USD/h bands.

## Live trading learning mode
- Two-pool F2Bst/6F4r exploration book; first `bid_ask_volatility_lp` when chop evidence (Q2).

## Self-learning system
- Ground truth: `research/strategy_scorecard.json`, `history/position_ledger.jsonl`, `history/equity_curve.jsonl`.

## Model routing
- Trader: grok-composer-2.5-fast (high effort) with gpt-5.5 fallback. Lab/research/reflection: gpt-5.5 high reasoning with Composer fallback.