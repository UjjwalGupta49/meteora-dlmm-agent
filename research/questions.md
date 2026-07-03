# Open research questions

The research scout picks 1-2 OPEN questions per run (rotate; do not always take the first),
answers them using `research/market_trends.json`, the scorecard/ledger, and public web research,
then records findings inline and flips the status. Answered questions become strategy proposals,
predicate candidates, or strategy-card edits — an answer that changes nothing should say why.
Add new questions whenever trends/scorecard/ledger surface something unexplained.

## OPEN

- Q1: Which UTC hours produce the most pool fee velocity, and should entries/rebalances prefer them? (start from fee_timing in market_trends.json; verify stability across days)
- Q2: Does Bid-Ask shape out-earn Spot per dollar on ANCx in chop? (needs bid_ask_volatility_lp trial positions)
- Q3: What Binance HYPEUSDT funding-rate / open-interest regime coincides with our positions going economically OOR? (funding/OI URLs are in research/sources.json)
- Q4: What bin radius maximized fee yield per dollar-day historically? (join ledger bin_width vs fee_yield_pct_per_day as samples accumulate)
- Q5: When pool fee velocity spikes but CEX volume_growth stays low, does the spike persist or fade within the hour? (predicate-testable in the feature lab)
- Q6: Is there a better HYPE/USDC pool than ANCx among the 5 configured (fee APR vs TVL stability), and how often does the top-fee pool switch?

## ANSWERED

(none yet)
