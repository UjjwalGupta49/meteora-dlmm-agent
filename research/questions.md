# Open research questions

The research scout picks 1-2 OPEN questions per run (rotate; do not always take the first),
answers them using `research/market_trends.json`, the scorecard/ledger, and public web research,
then records findings inline and flips the status. Answered questions become strategy proposals,
predicate candidates, or strategy-card edits — an answer that changes nothing should say why.
Add new questions whenever trends/scorecard/ledger surface something unexplained.

## Lifecycle rules

- A question that has gone **partial** twice must, on its next pick, either produce a concrete action (predicate, proposal, or card edit) or be closed with "no action because…".
- An ANSWERED item whose Action was proposed but not implemented within ~7 days must be flagged in the scout's output for the reflection's discovery-stewardship check.
- Each run should prefer ONE new question from the latest ledger/scorecard anomaly over re-answering an existing partial.

## OPEN

- Q2: Does Bid-Ask shape out-earn Spot per dollar on ANCx in chop? — needs ≥1 graded bid_ask_volatility_lp position — entry lens already defined in the card.
- Q5: When pool fee velocity spikes but CEX volume_growth stays low, does the spike persist or fade within the hour? — lab must score `cand_pool_fee_hi_cex_vol_low` forward-lift and report.
- Q7: Does `one_sided_hype_ask_lp` beat holding HYPE through an up-regime? (grade first trial positions on `pnl_vs_hold_at_entry_usd`, not fees.)
- Q12: Does two-sided Spot underperformance vs hold-HYPE concentrate in low-HYPE-inventory up-move windows, or in venue/depth/width cohorts (especially F2Bst depth and width=49) independent of beta drag?

## ANSWERED

### Q10 (2026-07-08, meteoraresearch)
**Source:** `research/strategy_scorecard.json`, `history/position_ledger.jsonl`, `history/equity_curve.jsonl`, and latest packet/market trends.

**Finding:** Answered enough for a proposal, not a hard gate. Closed `two_sided_spot_lp` now has n=38 with high active-at-bin time (~93.7%) and fee yield (~1.64%/day) but slightly negative avg `pnl_vs_hold_at_entry_usd` (~-$0.08); broader two-sided side cohort remains fee-productive, yet headline equity still trails hold-HYPE (latest scorecard ~-$25.4) after a rally/downturn cycle. This supports the thesis that neutral two-sided Spot can earn fees while giving up too much HYPE beta in strong up legs. Current `trend_regime_now` is down, so this is NOT an ask-ladder entry context; the unanswered part is Q7's zero-trial `one_sided_hype_ask_lp` evidence.

**Action:** Appended research-only proposal/recommendation: in the next clean up-regime, prefer either explicit hold-HYPE posture or the first reduced-size `one_sided_hype_ask_lp` trial over another neutral two-sided Spot add, while preserving all executor gates and requiring a fresh thesis. No current consider_enter.


### Q11 (2026-07-08, meteoraresearch)
**Source:** `history/market_snapshots.jsonl` joined to `history/position_ledger.jsonl` at each position `first_seen_ms` (nearest snapshot within 30 minutes), plus latest packet.

**Finding:** Answered enough for a proposal, not a hard gate. F2Bst joined rows n=21 show high fees but depth-sensitive outcomes: median entry active-bin depth **~$175**; **18/21** joined F2Bst entries were below $250 active-bin depth. F2Bst depth < $250 had avg econ-OOR **~11.7%**, avg `pnl_vs_hold_at_entry_usd` **~-$0.16**, and avg fee yield **~2.12%/day**; depth >= $250 had lower econ-OOR **~3.4%** and positive hold-relative PnL **~+$0.17**, but only n=3. Correlations are weak at this sample size (depth vs fee yield ~-0.37; depth vs econ-OOR ~-0.16; depth vs hold-relative PnL ~+0.14), so depth is a sizing/venue risk control rather than a standalone predictor. Latest F2Bst open leg entered at depth ~ $132 and is now ~86% econ-OOR with `pnl_vs_hold_at_entry_usd` about -$3.90, while 6F4r joined rows n=9 had median depth ~$2.38k and avg econ-OOR ~2.0%.

**Action:** Appended research-only proposal/recommendation: keep F2Bst as high-fee/high-route-share but require explicit planner/depth sizing before full-cap use; prefer 6F4r for the next tradable non-duplicate two-sided/chop trial when current gates and portfolio shape allow. Monitor current F2Bst OOR as management evidence, not as an automatic add/close instruction.

### Q9 (2026-07-07, meteoraresearch)
**Source:** `history/market_snapshots.jsonl` joined to `history/position_ledger.jsonl` at each position `first_seen_ms` (30 route-known two-sided rows after route-share logging began).

**Finding:** Jupiter route share is a weak-but-better predictor of realized fee yield than entry fee-per-dollar APR in the current sample: corr(route_share, `fee_yield_pct_per_day`) ≈ **+0.24** (n=30) versus corr(entry `fee_per_dollar_per_hour`, fee yield) ≈ **+0.05**. Top-route positions averaged **~2.05%/day** fee yield versus **~1.70%/day** when not top route, but top-route PnL vs hold was not better (≈-$0.00 vs +$0.18), so route share is fee-flow context, not deployment authority. Pool means reinforce Q8/Q4: **F2Bst** route share/top-route frequency and fee yield are high (~0.50 share, ~2.12%/day) but depth/OOR/hold-relative risk remains; **6F4r** has lower average route share (~0.31) with stronger depth and still high yield (~1.89%/day); **ANCx** had low route share and lower fee yield in route-known rows.

**Action:** Appended research-only proposal/recommendation: prefer route share as a venue-monitor feature alongside active-bin depth, not as a standalone add signal. New Q11 tracks whether F2Bst depth <~$200 explains the route-share/fee-yield vs PnL gap.

### Q1 (2026-07-03, meteoraresearch)
**Source:** `research/market_trends.json` fee_timing over 2437 snapshots (~201h span).

**Finding:** Peak average pool fee velocity by UTC hour: **14** (~1294 USD/h), **13** (~1188), **15** (~995), **1** (~962). Worst: **5–7** (~469–510). Current run at **12 UTC** (~603) is below peak band. Pattern is stable enough for **advisory** timing: prefer scheduling discretionary rebalances/adds toward 13–15 UTC when hard gates are otherwise equal; do not block entries in off-peak hours (learning probes still valid).

**Action:** Strategy-card note only (no wake/trading gate). Reflection should re-check after 7+ calendar days.

### Q5 (2026-07-03, meteoraresearch, partial)
**Source:** latest packet + `market_trends` (fee_velocity_trend_ratio 1h=0.683 vs 24h).

**Finding:** Present snapshot: `fee_velocity_usd_per_hour`≈602, `fee_velocity_change_pct`≈+7.8%, `volume_growth_ratio`≈0.005 — pool fees **positive** while CEX 5m participation is **collapsed**; not a large spike (+50% rule) but same divergence family as prior monitor proposals. Persistence within the hour is **unresolved** without forward lift test.

**Action:** Appended predicate candidate `cand_pool_fee_hi_cex_vol_low` for feature_lab.

### Q6 (2026-07-03, meteoraresearch)
**Source:** `state/latest_market_packet.json` pool table (DexScreener + on-chain fee estimates).

**Finding:** Among configured pools, **ANCx141S…** leads on **TVL** (~5.69M USD) and **m5/h1 fee velocity** (~551 / ~483 USD/h) with active m5 volume (~25.5k). **6F4r** is secondary (~35–42 USD/h m5, ~337k TVL). **F2Bst** smaller. **DXfn** shows **zero** h1/m5 fee velocity in packet — not a viable fee target. Venue choice must cite fee-per-dollar-of-TVL across configured pools — absolute fee velocity and TVL leadership are NOT venue authority. Per-dollar fee APR (2026-07-04 packet): F2Bst ~1.30, 4vQa ~1.14, 6F4r ~0.60, ANCx ~0.27 — alt pools can lead per deployed dollar while ANCx leads absolute velocity.

**Action:** No pool-switch recommendation; monitor_only handoff for open book.

### Q8 (2026-07-07, meteoraresearch)
**Source:** `history/market_snapshots.jsonl` recent 7d window (2,101 packets; 895 packets with configured pool fee/depth rows), `history/position_ledger.jsonl`, and latest packet.

**Finding:** Smaller pools sustained a real per-dollar edge versus ANCx, but depth filters which edge is tradable at the $250 cap. Median fee-per-dollar/day: **F2Bst ~0.308%** and **6F4r ~0.254%** vs **ANCx ~0.110%**; median ratio vs ANCx: **F2Bst 2.44×** and **6F4r 2.39×**. They were ≥2× ANCx in ~58.8% and ~56.7% of paired snapshots. Realized ledger is directionally consistent: F2Bst two-sided positions n=14 mean fee yield ~1.99%/day, 6F4r n=10 ~1.72%/day, ANCx n=23 ~0.64%/day. Depth caveat: median active-bin depth makes $250 about **120%** of F2Bst active depth, but only **9.8%** of 6F4r and **0.8%** of ANCx. Latest packet best per-dollar pool is **6F4r** (fee_per_dollar_per_hour ~0.000170); Jupiter route share still favors F2Bst (0.50) but current F2Bst active-bin depth is only ~$192.

**Action:** Appended research-only proposal/recommendation: prefer 6F4r over ANCx for the next non-duplicate two-sided/chop trial when gates and portfolio shape allow; treat F2Bst as high-edge but size/depth constrained (reduce below $250 or require planner depth evidence), not an automatic full-size venue.

### Q2 (2026-07-04, meteoraresearch, partial)
**Source:** `research/market_trends.json` + `state/latest_market_packet.json` + scorecard `two_sided_spot_lp`.

**Finding:** Vol regime **volatile** (90.8th pct vs 72h); horizons disagree in sign (**1h** return −0.36% vs **24h** +5.93%; **5m** +10.5 bps, **1h** −27 bps) — chop proxy satisfied for **bid_ask_volatility_lp** entry lens, but book already has **5** open `two_sided_spot_lp` Spot trials (100% active-at-bin, ~0.77%/day fee yield on ~$1180 deployed). **No BidAsk graded outcomes yet** — Q2 remains empirically open.

**Action:** Trader should not stack Spot adds solely on chop; first **BidAsk** trial up to advisory $125 when gates clean and no conflicting pending. Predicate candidate `cand_horizon_sign_chop` appended for lab.

### Q3 (2026-07-04, meteoraresearch, partial)
**Source:** Binance USD-M `premiumIndex` + `fundingRate` (8 periods) + `openInterest` (research/sources.json URLs).

**Finding:** **lastFundingRate** = +0.00005 (0.005%/8h) stable across recent intervals; **openInterest** ≈ **5.24M** HYPE contracts — mildly long-crowded, not extreme. Ledger positions with **econ_oor_time_pct=100%** (momentum-tagged one-sided USDC, n=3) align with **local price drift** through fixed **bin_width=61** ranges, not with funding spikes (funding flat). **Cannot correlate funding/OI deltas to econ-OOR without funding/OI fields in market snapshots.**

**Action:** Proposal to log `funding_rate` and `open_interest` into watcher packet for predicate/replay; no strategy gate from funding yet. (proposed twice, unimplemented — escalate per lifecycle rules)

### Q4 (2026-07-07, meteoraresearch)
**Source:** `history/position_ledger.jsonl` closed rows with `fee_yield_pct_per_day`, grouped by `bin_width`, plus `research/strategy_scorecard.json` and `research/market_trends.json`.

**Finding:** Q4 is now answerable because the ledger has ≥3 distinct graded widths. Closed width ranking by average fee yield/day: **25 bins** n=5 avg ~2.06%/day, median ~2.22%, avg active ~96.7%, avg `pnl_vs_hold_at_entry_usd` +$0.09; **49 bins** n=16 avg ~1.78%/day, median ~1.87%, avg active ~93.9%, avg `pnl_vs_hold_at_entry_usd` -$0.27; **13 bins** n=1 avg ~1.67%/day but `pnl_vs_hold` -$0.36 and n too small; **61 bins** n=21 avg ~0.89%/day with low avg active time ~59.1%; **37/41 bins** on ANCx averaged ~0.70%/~0.50%/day. Pool interaction matters: 6F4r width=25 n=4 averaged ~2.40%/day with positive avg `pnl_vs_hold`, while F2Bst width=49 n=12 averaged ~2.12%/day but slightly negative avg `pnl_vs_hold`, reinforcing the depth/IL caveat.

**Action:** Appended a research-only strategy proposal: do not treat width=61 as default; prefer volatility-derived and pool-depth-aware widths for future two-sided/chop trials, with 6F4r width~25 as the best observed fee-yield cohort and F2Bst width~49 as high-fee but depth/IL-sensitive.

**Addendum (2026-07-04, memory cleanup):** The prior Q6 conclusion favoring ANCx for new exposure is historical context only. Operational venue choice is downgraded to a tiered **[hypothesis]** in `MEMORY.md` (ANCx venue skew) pending graded non-ANCx trials.
