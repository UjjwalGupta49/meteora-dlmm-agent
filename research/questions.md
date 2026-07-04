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
- Q4: What bin radius maximized fee yield per dollar-day historically? — needs ≥3 distinct graded widths in the ledger — join bin_width × fee_yield then rank.
- Q5: When pool fee velocity spikes but CEX volume_growth stays low, does the spike persist or fade within the hour? — lab must score `cand_pool_fee_hi_cex_vol_low` forward-lift and report.
- Q7: Does `one_sided_hype_ask_lp` beat holding HYPE through an up-regime? (grade first trial positions on `pnl_vs_hold_at_entry_usd`, not fees.)
- Q8: What per-dollar fee edge do the smaller configured pools sustain vs ANCx over a week of snapshots, and does depth (slippage on $250) erase it?
- Q9: Does Jupiter route share predict our realized position fee velocity better than per-dollar fee APR? (join `derived.jupiter.route_share` history against ledger position_fee_velocity per venue once non-ANCx positions grade; predicate-testable.)

## ANSWERED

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

### Q2 (2026-07-04, meteoraresearch, partial)
**Source:** `research/market_trends.json` + `state/latest_market_packet.json` + scorecard `two_sided_spot_lp`.

**Finding:** Vol regime **volatile** (90.8th pct vs 72h); horizons disagree in sign (**1h** return −0.36% vs **24h** +5.93%; **5m** +10.5 bps, **1h** −27 bps) — chop proxy satisfied for **bid_ask_volatility_lp** entry lens, but book already has **5** open `two_sided_spot_lp` Spot trials (100% active-at-bin, ~0.77%/day fee yield on ~$1180 deployed). **No BidAsk graded outcomes yet** — Q2 remains empirically open.

**Action:** Trader should not stack Spot adds solely on chop; first **BidAsk** trial up to advisory $125 when gates clean and no conflicting pending. Predicate candidate `cand_horizon_sign_chop` appended for lab.

### Q3 (2026-07-04, meteoraresearch, partial)
**Source:** Binance USD-M `premiumIndex` + `fundingRate` (8 periods) + `openInterest` (research/sources.json URLs).

**Finding:** **lastFundingRate** = +0.00005 (0.005%/8h) stable across recent intervals; **openInterest** ≈ **5.24M** HYPE contracts — mildly long-crowded, not extreme. Ledger positions with **econ_oor_time_pct=100%** (momentum-tagged one-sided USDC, n=3) align with **local price drift** through fixed **bin_width=61** ranges, not with funding spikes (funding flat). **Cannot correlate funding/OI deltas to econ-OOR without funding/OI fields in market snapshots.**

**Action:** Proposal to log `funding_rate` and `open_interest` into watcher packet for predicate/replay; no strategy gate from funding yet. (proposed twice, unimplemented — escalate per lifecycle rules)

### Q4 (2026-07-04, meteoraresearch, partial)
**Source:** `history/position_ledger.jsonl` (closed rows with `fee_yield_pct_per_day`).

**Finding:** **All graded rows use bin_width=61** (41-bin span on ANCx/6F4r book). Closed fee yields range ~0.01–1.9%/day at same width — **width is not yet a discriminant** in our data; better earners correlate with **active_time_pct** (e.g. 70%+ → ~1.1–1.2%/day) vs **0% active** momentum failures. Volatile regime now suggests radius candidates **22/28/34** per `market_trends` — **untested widths** still have learning value.

**Action:** Require `bin_radius` + `strategy_id` on every decision log; reflection joins width to scorecard when n≥3 distinct widths exist.

**Addendum (2026-07-04, memory cleanup):** The prior Q6 conclusion favoring ANCx for new exposure is historical context only. Operational venue choice is downgraded to a tiered **[hypothesis]** in `MEMORY.md` (ANCx venue skew) pending graded non-ANCx trials.
