# Strategy Cards

These cards are the canonical strategy definitions. Keep them concise, evidence-based, and safe. If a card changes, sync `config/strategy_registry.json` so deterministic tools can consume the same strategy.

## Outcome evidence loop

Every card must be judged against `research/strategy_scorecard.json` and `history/position_ledger.jsonl`, not against how sensible it sounds. Rules for card maintenance:

- Each card should accumulate an **Outcome evidence** section: n positions, fee yield %/day, active-at-bin time %, realized PnL — updated by reflection from the scorecard.
- A behavior that repeatedly produces economically-out-of-range dead positions is refuted evidence, whatever the original thesis said.
- Coverage gaps are actionable: if the ledger has no positions of a given shape (e.g. two_sided, small radius), the comparison question is unanswered, and a clean-gate entry in that shape has extra learning value.
- One-sided entries are directional bets. Allowed, but every one-sided entry must record: directional thesis, why it beats the Jupiter-assisted two-sided alternative, and an explicit invalidation trigger (e.g. "econ-OOR > 2h -> close/rebalance review"). Positions without a recorded invalidation are ungraded bets — reflection should flag them.

**Ledger lesson (2026-07-03, n=6):** six one-sided USDC entries drifted economically out of range when HYPE rose; about $1,029 of $1,140 earned zero fees for 2+ days while the decision layer was quota-starved. One-sided is not the "safe default" — it is a short-vol directional position that dies silently on trend.

## low_criteria_probe_lp

**Objective:** Start the self-improvement loop by taking HYPE/USDC DLMM learning positions whenever hard safety gates are clean.

**Thesis:** The system cannot learn while permanently flat. Bounded LP positions provide real fee/range/PnL feedback for reflection.

**Default behavior**
- If flat, no pending transaction, fresh coherent data, source disagreement within limit, SOL reserve >= 0.25, and no emergency stop: prefer a small probe entry over `no_action`.
- Do not require perfect RSI/MACD, positive momentum, or lab `consider_enter` alignment. Those signals may shape the range and amount, but must not impose a cap below the configured $250 per-position limit.
- Per-position cap $250. Multiple concurrent positions allowed. USDC-only, HYPE-only, or mixed adds are all allowed when gates pass; choose intentionally and record why.
- Prefer considering mixed/two-sided inventory before defaulting to a one-sided add, because a single-sided SpotBalanced entry is an edge/directional bet: with only USDC or only HYPE, owned liquidity sits on one side of the formal range and the active bin is effectively at/near the owned-liquidity edge. Jupiter swaps are available for HYPE/USDC inventory shaping using the same Meteora mints; do not force swaps, and do not add a separate Jupiter simulation step. If choosing one-sided, record the expected price direction, why edge exposure is intended, and why unused-liquidity/inactive-at-active-bin risk is acceptable for this packet.
- Range width is agent-selected within guardrails, not hardcoded. Use radius 30 only as a known-safe fallback; for learning probes, consider smaller candidate radii such as 10/15/20/25 to concentrate liquidity when volatility and executor gates allow.

**Do not probe when**
- Data is stale/disagreeing, pending tx exists, position sync is unknown, emergency stop exists, SOL reserve would be violated, or executor build/simulation fails.

**Range management note**
- A position can be formally in range (`lowerBinId <= activeBinId <= upperBinId`) but economically inactive if the active bin has no owned `positionLiquidity`/amount. Treat `inactive_at_active_bin` as a management review signal like out-of-range, but decide whether to hold, swap, rebalance, close, or do nothing from fees, market direction, inventory, and transaction cost.
- When a position was opened single-sided, expect this inactive-at-active-bin failure mode sooner: the position is behaving like a directional bet whose owned-liquidity span starts on one side of price. Do not describe such a position as neutral/balanced unless both token sides or owned-liquidity-at-active-bin support that claim.

## momentum_fee_lp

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
- Default advisory max: use up to the configured per-position cap ($250 currently) when hard gates are clean; weak/mixed momentum should widen range or reduce aggressiveness, not impose a lower strategy cap.
- Prefer moderate width centered near active bin only after live pool data confirms bins/liquidity/fee tier.

**Current learned note**
- Bootstrap mode: do not wait for perfect volume/indicator alignment. If hard gates are clean and pool fee opportunity is nonzero, a learning position is acceptable learning data; weak indicators reduce size/range aggressiveness rather than automatically blocking entry.
- When exposure is already open, distinguish pool fee spikes from add signals. If all/current positions are in range but CEX momentum is falling, RSI is weak or rolling over, MACD histogram is deteriorating, or a position is close to range edge, prefer hold/monitor over stacking more exposure until 5m/15m stabilization or persistent position-level fee capture confirms the edge.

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
- Default advisory max: use up to the configured per-position cap ($250 currently) when hard gates are clean; controlled weakness should widen downside tolerance or reduce aggressiveness, not impose a lower strategy cap.
- Use smaller size and wider downside-tolerant range than momentum entries only when live context warrants extra caution.

**Current learned note**
- Do not reject solely because price is down. Explicitly classify whether the weakness is controlled/stabilizing or still avoid.
