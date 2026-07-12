# Strategy Cards

These cards are the canonical strategy definitions. Keep them concise, evidence-based, and safe. If a card changes, sync `config/strategy_registry.json` so deterministic tools can consume the same strategy.

## Decision arithmetic

`scripts/il_calculator.py` provides claim-check, rebalance-check, and fees-vs-IL subcommands. Rebalance/claim/hold-through-drawdown reasoning should cite its numbers; "pool is busy" is not a rebalance justification — expected POSITION-level fees vs cost is.

## Outcome evidence loop

Every card must be judged against `research/strategy_scorecard.json` and `history/position_ledger.jsonl`, not against how sensible it sounds. Rules for card maintenance:

- Each card should accumulate an **Outcome evidence** section: n positions, fee yield %/day, active-at-bin time %, realized PnL — updated by reflection from the scorecard.
- A behavior that repeatedly produces economically-out-of-range dead positions is refuted evidence, whatever the original thesis said.
- Coverage gaps are actionable: if the ledger has no positions of a given shape (e.g. two_sided, small radius), the comparison question is unanswered, and a clean-gate entry in that shape has extra learning value.
- One-sided entries are directional bets. Allowed, but every one-sided entry must record: directional thesis, why it beats the Jupiter-assisted two-sided alternative, and an explicit invalidation trigger (e.g. "econ-OOR > 2h -> close/rebalance review"). Positions without a recorded invalidation are ungraded bets — reflection should flag them.
- Cards are graded on `pnl_vs_hold_at_entry_usd` (IL-honest) first, fee yield second — fee-rich but IL-losing shapes are refuted, not promoted.
- Size from the sizer, not from habit: `position_sizer.py` output is the default size; its per-dollar edge estimate is what the scorecard grades against realized per-dollar yield.
- Fee timing (research Q1, 2437 snapshots): UTC hours 13–15 show higher avg pool fee velocity than 05–07 (n=0, as_of=2026-07-04, src=research/market_trends.json). Advisory rebalance/add timing only; do not block off-peak entries.
- [provisional] When exposure is open, pool fee spikes are not add authority if positions show inactive-at-active-bin or weakening CEX momentum/RSI/MACD (n=3, as_of=2026-07-04, src=research/strategy_scorecard.json#momentum_fee_lp). Advisory hold/monitor bias.

**Ledger lesson (2026-07-04):** [provisional] One-sided USDC is a short-vol directional bet that can sit econ-OOR silently on trend (n=7, as_of=2026-07-04, src=research/strategy_scorecard.json#one_sided_usdc). Advisory: record directional thesis + invalidation; compare Jupiter-assisted two-sided when quote quality allows — not a venue or side default.

## low_criteria_probe_lp

**Objective:** Start the self-improvement loop by taking HYPE/USDC DLMM learning positions when gates are clean and the doctrine's cost bar is met.

**Thesis:** The system cannot learn while permanently flat. Bounded LP positions provide real fee/range/PnL feedback for reflection.

**Default behavior**
- If flat, no pending transaction, fresh coherent data, source disagreement within limit, SOL reserve >= 0.25, and no emergency stop: evaluate a probe entry against the capital-posture doctrine in `/root/meteora-agent/.hermes.md` — enter when expected position fees clear expected IL + costs; otherwise a journaled cash posture is a valid outcome.
- Do not require perfect RSI/MACD, positive momentum, or lab `consider_enter` alignment. Those signals may shape the range and amount. Size expresses conviction within the configured cap; weak or mixed evidence sizes down.
- Per-position cap is `config/trading_limits.json` `max_usd_per_position`. Multiple concurrent positions allowed. USDC-only, HYPE-only, or mixed adds are all allowed when gates pass; choose intentionally and record why.
- Prefer considering mixed/two-sided inventory before defaulting to a one-sided add, because a single-sided SpotBalanced entry is an edge/directional bet: with only USDC or only HYPE, owned liquidity sits on one side of the formal range and the active bin is effectively at/near the owned-liquidity edge. Jupiter swaps are available for HYPE/USDC inventory shaping using the same Meteora mints; do not force swaps, and do not add a separate Jupiter simulation step. If choosing one-sided, record the expected price direction, why edge exposure is intended, and why unused-liquidity/inactive-at-active-bin risk is acceptable for this packet.
- Range width expresses the thesis, chosen fresh every entry: expecting stable/ranging price -> concentrate into a narrow range; expecting movement -> widen. There is no default or known-safe width - use volatility evidence, record the radius and reason, and note that widths the ledger has never tried have extra learning value.

**Do not probe when**
- Data is stale/disagreeing, pending tx exists, position sync is unknown, emergency stop exists, SOL reserve would be violated, or executor build/simulation fails.

**Range management note**
- A position can be formally in range (`lowerBinId <= activeBinId <= upperBinId`) but economically inactive if the active bin has no owned `positionLiquidity`/amount. Treat `inactive_at_active_bin` as a management review signal like out-of-range, but decide whether to hold, swap, rebalance, close, or do nothing from fees, market direction, inventory, and transaction cost.
- When a position was opened single-sided, expect this inactive-at-active-bin failure mode sooner: the position is behaving like a directional bet whose owned-liquidity span starts on one side of price. Do not describe such a position as neutral/balanced unless both token sides or owned-liquidity-at-active-bin support that claim.

## momentum_fee_lp

**Status:** retired (2026-07-04) — n=3 closed, 0% avg active-at-bin, fee yield ~0.50%/day; pool fee spikes did not convert to position earnings at the active bin.

**Objective:** Enter HYPE/USDC DLMM liquidity when participation and fee opportunity justify range exposure during stable or constructive momentum.

**Thesis:** Fees can compensate LP directional/range risk when volume or fee velocity is improving and price action is not one-way adverse.

**Positive evidence**
- Volume growth or sustained 5m volume recovery.
- Fee velocity is positive or improving.
- Source disagreement is within configured limit.
- RSI is stable/constructive rather than overheated.
- Pool/range data supports staying active long enough to earn fees.

**Negative evidence**
- Rapid one-way movement through likely range.
- Weak latest 5m volume after an earlier burst.
- Fee velocity is zero or deteriorating.
- Stale/disagreeing sources or unresolved pending transaction.

**Sizing/range**
- Size expresses conviction within the configured cap; weak or mixed evidence sizes down.
- Prefer moderate width centered near active bin only after live pool data confirms bins/liquidity/fee tier.

**Outcome evidence (scorecard 2026-07-03):** n=3 closed, avg active-at-bin 0%, avg econ-OOR 4.13%, fee yield ~0.50%/day, realized PnL ~$3.33. Refuted as default momentum shape on this book: positions did not stay active enough to earn. Prefer mean_reversion_dip_lp or two_sided trials when dip/stabilization evidence exists; do not stack more one-sided USDC momentum adds.

## mean_reversion_dip_lp

**Objective:** Consider small/wide HYPE/USDC DLMM entry after a controlled drawdown when selling pressure appears to decelerate.

**Thesis:** A negative recent return can be an entry setup, but only when stabilization and range economics support being paid for liquidity risk.

**Positive evidence**
- 1h or 15m return is negative but not a cascading selloff.
- 5m return improves or turns positive after the drawdown.
- MACD histogram delta improves.
- RSI is low/moderate and stabilizing.
- Source disagreement is clean.
- Pool/range data allows a conservative wider range.

**Negative evidence**
- Accelerating selloff with no stabilization.
- RSI weak and still falling without MACD improvement.
- Dead volume and no fee opportunity.
- Range would likely become inactive quickly.

**Sizing/range**
- Default advisory max: use up to `config/trading_limits.json` `max_usd_per_position` when hard gates are clean; controlled weakness should widen downside tolerance or reduce aggressiveness, not impose a lower strategy cap.
- Use smaller size and wider downside-tolerant range than momentum entries only when live context warrants extra caution.

**Current learned note**
- [hypothesis] Do not reject solely because price is down; classify controlled/stabilizing dip vs still-avoid weakness (n=2, as_of=2026-07-04, src=research/strategy_scorecard.json#mean_reversion_dip_lp). Advisory entry framing only.

**Outcome evidence (scorecard 2026-07-03):** n=1 open (`3sjcH7YW…`), avg active-at-bin 97.87%, econ-OOR 2.13%, fee yield ~0.78%/day on ~$111 deployed — best active-time evidence in book so far; now formally OOR below range after rally. Grade management (close when pending clears) separately from entry thesis quality.


## two_sided_spot_lp

**Status:** candidate strategy (added 2026-07-03 from ledger coverage gap — zero two-sided HYPE positions existed, so the one-sided-vs-two-sided question was unanswerable).

**Objective:** Neutral fee capture around the active bin with balanced HYPE/USDC inventory shaped via Jupiter swap before entry.

**Thesis:** A balanced Spot position stays active-at-bin through moves in either direction, so it keeps earning where a one-sided position goes economically dead. It pays for that with two-sided IL exposure.

**Entry**
- Shape inventory to roughly 50/50 via Jupiter (quote quality, price impact, and SOL reserve permitting) before opening.
- Width from volatility evidence: use `research/market_trends.json` `volatility_regime_now.suggested_price_range_pct_candidates` (± percent of price; convert per pool: `radius = round(pct × 100 / binStep)`); the planner's top feasible `blended_rows` shape is the default, and the decision log records the chosen radius, the price_range_pct, the regime percentile, and the reason for any deviation.
- Prefer when `fee_velocity_trend_ratio` (1h vs 24h horizons) is flat-to-rising and no strong one-way trend (|24h price_return_pct| small relative to realized vol).

**Exit / management**
- Invalidation: economically out of range > 2h, or realized vol regime jumps to `volatile` while position width was sized for `calm`.
- Compare own `position_fee_velocity` against pool fee velocity share; persistent underearning while in range is evidence the width or pool is wrong.

**Outcome evidence (scorecard 2026-07-12):** n=46 (45 closed + 1 open), avg active-at-bin 93.05%, avg econ-OOR 6.95%, fee yield ~1.555%/day; strategy-level `pnl_vs_hold_at_entry_usd` roughly flat (−$0.10) and realized estimate −$19.05, while side-level two-sided cohort (n=62) out-earns one-sided per dollar-day (82.11% active time, 1.3631%/day fee yield). The open ANCx position remains formally/economically in range and can earn during fee bursts; however, do not treat aggregate pool-fee spikes as add authority unless position-level fee capture and cost/IL arithmetic also support it. Portfolio primary grade still tracks `pnl_vs_hold_hype` separately and can lag during HYPE rallies.

## one_sided_hype_ask_lp

**Status:** candidate strategy (added 2026-07-04 from ledger coverage gap — zero one-sided HYPE ask positions existed, so uptrend LP-vs-hold evidence was missing).

**Objective:** Keep HYPE beta in an uptrend while using DLMM bins above active price to ladder sells into strength and earn fees.

**Thesis:** Depositing HYPE only in bins above the active bin keeps full token exposure until price rallies into the range, then gradually sells HYPE into strength while earning fees. This shape exists to beat holding HYPE in an uptrend, not to be market-neutral.

**Entry**
- Only when `research/market_trends.json` `trend_regime_now.regime` is `up`, hard gates are clean, and the decision records why one-sided HYPE above price beats simply holding or a Jupiter-assisted two-sided Spot entry.
- Breakout veto: if `trend_regime_now.regime` is `up` with high `structure_regime_now.trend_efficiency_*`, hold HYPE instead of laddering into strong momentum.
- Use one-sided X (HYPE) only; bins must be strictly above the active bin. Record `side=one_sided_hype`, strategy_id, chosen radius/explicit min/max bins, and invalidation trigger.
- Size at most ~40% of wallet HYPE inventory into ask ladders; first cohort remains reduced-size inside the exploration budget because the card has 0 graded trials.
- Width expresses expected rally magnitude: use `research/market_trends.json` `volatility_regime_now` evidence and recent horizon returns; there is no default width.
- After a fill, re-arm higher only with a fresh journaled thesis; do not auto-roll the ladder.
- Keep StrategyType `SpotBalanced`; the executor supports Spot/BidAsk/Curve strategy types, while one-sided behavior comes from token amounts and bin placement.

**Exit / management**
- Invalidation: if price falls below the owned-liquidity range, the position becomes 100% un-earning HYPE below price. Economically OOR > 2h triggers close/rebalance review with the same discipline as other cards.
- If trend regime flips flat/down before entry or while managing an unearning position, do not add more HYPE ask exposure without fresh stabilization and fee evidence.

**Outcome evidence:** none yet — 0 lifetime positions with `side=one_sided_hype`. Grade every position tagged `one_sided_hype_ask_lp` against holding HYPE, not against market-neutral LP.

## bid_ask_volatility_lp

**Status:** candidate strategy (added 2026-07-03; untested — research card, sized conservatively).

**Objective:** Capture chop/volatility fees with a Bid-Ask (edges-weighted) shape instead of Spot, per Meteora's documented strategy set.

**Thesis:** In ranging/choppy regimes, price repeatedly crosses the range edges where Bid-Ask concentrates liquidity, out-earning Spot per dollar; in trending regimes it underperforms and exits range faster.

**Entry**
- Only when `volatility_regime_now.regime` is `normal`/`volatile` AND multi-horizon price returns disagree in sign (chop evidence), never in a clean trend.
- StrategyType BidAsk (executor supports strategy parameter); balanced inventory preferred; half the usual size until the card has outcome evidence (advisory cap $125).

**Exit / management**
- Invalidation: two consecutive same-direction `material_price_move` wakes (trend emerging), or economically out of range > 1h.

**Outcome evidence:** none yet. First goal is 3 graded positions to compare against `two_sided_spot_lp` and one-sided entries in the scorecard.

**Research note (2026-07-04, Q2):** [hypothesis] When `volatility_regime_now.regime` is volatile and 5m/1h return signs disagree, chop context favors a **BidAsk** trial over another Spot stack if exposure is already Spot-heavy (n=0 BidAsk, n=5 two_sided_spot open, as_of=2026-07-04, src=research/questions.md#Q2). Advisory only.

## midcap_quote_ladder_lp

**Status:** candidate strategy (added 2026-07-08 from the mid-cap expansion; 0 graded trials — exploration budget applies).

**Objective:** Earn fee income from the discovery-to-dilution window of scanner-qualified non-core pools: volume arrives before TVL, so fee/TVL is temporarily high; small capital fits without diluting it.

**Thesis:** A single-sided USDC ladder below price in an oscillating, organically-traded mid-cap pool collects fees on every dip-and-bounce without holding the token up front. The bet is churn-without-collapse, not direction. The pool is rented, not married: when fee/TVL decays to the exit bar (crowding or volume death), the position closes and capital rotates.

**Token classes (research-backed, 2026-07-08).** Every watchlist row carries `token_class`. The class changes sizing and stops, never the shape:
- `runner` (age ≥7d: aged mid-caps, including orderly bleeders): the standard play. Wide USDC bid-ask below price profits from oscillation and even from a slow grind down. Size up to the row's `recommended_max_position_usd`; stop from the row's `net_pnl_stop_pct` (default −10%).
- `narrative` (age 24h–7d: hot narrative tokens): the highest-fee, fattest-tail class — the modal narrative token is down 80–95% within 1–3 months, and fee decay LEADS price decay. Farm the flow, never the token: smaller size, tighter stop (row default −8%), range wide enough to survive a −40% leg, and treat a fresh >+50%/24h pump or collapsing short-window fees as reasons to pass even when the row qualifies. At most one narrative position open at a time.

**Entry**
- Only pools present in `research/midcap_watchlist.json` `qualified` (scanner funnel: class-aware flow screen, token-safety gate, multi-window-minimum fee/TVL projection at or above the class entry bar, wash/routability checks). The executor re-runs the token-safety gate at execution time — scanner approval alone is not authority.
- Side: one-sided USDC (Y) strictly below the active bin, StrategyType `BidAskBalanced`. Width wide enough that ordinary drift never forces a touch (narrative class: plan for −40% legs); the sim ranks candidate widths/shapes with `--shapes`.
- Size: exploration budget (reduced size, ~25% cap across all sub-3-trial strategies); per-position cap from the row's `recommended_max_position_usd`; total non-core exposure respects `max_noncore_allocation_pct`.
- Register deterministic legs at entry: `--net-pnl-stop-pct` (from the row's `net_pnl_stop_pct`, falling back to config/midcap_scan.json `default_net_pnl_stop_pct`) and `--close-on-full-fill-below`; prediction from the sim row as usual.
- Insider/holder concentration (`topHoldersPercentage` in the gate report) is a sizing input, not a veto: high concentration ⇒ smaller size and tighter stop, per LP Army practice.

**Exit / management**
- Fee decay: held pool `below_exit_bar` true on two consecutive scans mandates a close/rotate decision citing the scan.
- Price legs enforce without LLM involvement: net PnL at or below the stop, or fully-converted-below-range (dwell-confirmed), closes the position.
- Claims are batched and swept to USDC by the income sweep — never micro-claimed by the trader.
- No averaging down, no re-centering into a falling market; re-entry only as a fresh decision through the full screen.

**Outcome evidence:** none yet — grade each position on net USD PnL (fees + inventory delta − costs) per day of life, versus the income bar, NOT versus hold-HYPE (this is the fee desk, denominated in USDC).

## Shape selection (StrategyType) by regime evidence

The executor supports `SpotBalanced`, `BidAskBalanced`, `CurveBalanced`; the sim ranks shapes via `--shapes spot,bid_ask,curve`. The StrategyType passed to the executor must match the shape the decision cites.

| Regime evidence | Shape | Why |
|---|---|---|
| `structure_regime_now.suits_two_sided` (chop) | `SpotBalanced`, wide | even coverage of oscillation, fewest touches |
| tight confirmed range, high confidence | `CurveBalanced` | max fee density at center; highest OOR risk — rare use |
| uncertain / expecting weakness / mid-cap entry | `BidAskBalanced`, one-sided USDC below | paid resting bids, zero token exposure until filled |
| uptrend with inventory to distribute | `BidAskBalanced`, one-sided HYPE above | the ask ladder (see one_sided_hype_ask_lp) |
| post-spike volatility decay | `BidAskBalanced`, two-sided wide | edge-weighted liquidity captures whipsaw |

Shape claims are graded like width claims: sim-derived prediction at entry, realized fee velocity at review. A shape the ledger has never tried carries exploration value only inside the budget.

## How to discover a new strategy (the discovery loop)

1. **Observe:** read `research/market_trends.json` (price/fee/vol/volume trends, fee timing, regime), `research/strategy_scorecard.json` (what our capital actually earned), and the ledger. Anomalies and coverage gaps are strategy seeds.
2. **Hypothesize:** write the idea down as either (a) a predicate candidate in `research/candidates.jsonl` (machine-testable market claim) or (b) a strategy proposal in `research/strategy_proposals.jsonl` (behavioral claim). Use web research to steal shapes that work elsewhere (Meteora docs list Spot/Curve/Bid-Ask and single-sided DCA variants).
3. **Test:** feature lab scores predicates against history; replay tests wake-policy implications; eval cases cover decision behavior.
4. **Trial:** add a conservative strategy card + registry entry; tag live entries with the strategy_id so the ledger can grade them. Small size until evidence exists.
5. **Grade:** scorecard aggregates by strategy_id automatically. Reflection compares cards head-to-head.
6. **Promote or retire:** repeated positive evidence -> raise the card's advisory size and mention it in MEMORY validated lessons; repeated negative evidence -> mark the card retired with the refuting numbers. Never delete the card; failed experiments are knowledge.
