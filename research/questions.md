# Open research questions

The research scout picks 1-2 OPEN questions per run (rotate; do not always take the first),
answers them using `research/market_trends.json`, the scorecard/ledger, and public web research,
then records findings inline and flips the status. Answered questions become strategy proposals,
predicate candidates, or strategy-card edits — an answer that changes nothing should say why.
Add new questions whenever trends/scorecard/ledger surface something unexplained.

## OPEN

- Q2: Does Bid-Ask shape out-earn Spot per dollar on ANCx in chop? (needs bid_ask_volatility_lp trial positions)
- Q3: What Binance HYPEUSDT funding-rate / open-interest regime coincides with our positions going economically OOR? (funding/OI URLs are in research/sources.json)
- Q4: What bin radius maximized fee yield per dollar-day historically? (join ledger bin_width vs fee_yield_pct_per_day as samples accumulate)
- Q5: When pool fee velocity spikes but CEX volume_growth stays low, does the spike persist or fade within the hour? (predicate-testable in the feature lab) — **partial:** see ANSWERED Q5; lab must score `cand_pool_fee_hi_cex_vol_low`.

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

**Finding:** Among configured pools, **ANCx141S…** leads on **TVL** (~5.69M USD) and **m5/h1 fee velocity** (~551 / ~483 USD/h) with active m5 volume (~25.5k). **6F4r** is secondary (~35–42 USD/h m5, ~337k TVL). **F2Bst** smaller. **DXfn** shows **zero** h1/m5 fee velocity in packet — not a viable fee target. Short-lived **top-fee pool switches** to 6F4r on thin m5 flow already observed in prior proposals; default remain **ANCx** for new exposure unless sustained m5 leadership + TVL/fee APR justify a graded trial.

**Action:** No pool-switch recommendation; monitor_only handoff for open book.

**Addendum (2026-07-04, memory cleanup):** The Q6 “default remain ANCx” line above is historical context only. Operational venue choice is downgraded to a tiered **[hypothesis]** in `MEMORY.md` (ANCx venue skew) pending graded non-ANCx trials. Latest packet per-dollar fee APR estimates (fee yield context): **ANCx ~0.27**, **6F4r ~0.60**, **F2Bst ~1.30**, **4vQa ~1.14** — alt pools can lead on $/day per deployed dollar while ANCx still leads absolute m5 fee velocity and TVL.
