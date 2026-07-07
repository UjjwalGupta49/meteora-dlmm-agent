---
name: trading-orchestrator
description: Live-gated Meteora trading orchestrator for the configured pair for the user's Hermes cron jobs. Load for trade-decision and reflection jobs; it routes optional market/trading skills on demand rather than preloading all of them.
created_by: agent
---

# Trading Orchestrator

Use this skill only for `/root/meteora-agent` LLM jobs: `meteora-trade-decision` and `meteora-reflection`.

## Start-of-run context
1. Read `/root/meteora-agent/.hermes.md` as the constitution.
2. If a `honcho_search` tool is available in the current toolset, call it at the start for relevant Meteora LP lessons; if it is not available, skip it silently and rely on MEMORY.md, `research/strategy_scorecard.json`, and local logs/history. Never fabricate honcho results.
3. Read `MEMORY.md`, `config/trading_limits.json`, `config/feature_registry.json`, `config/strategy_registry.json`, recent research/lab handoffs (`research/experiments/latest_feature_lab.json`, `research/candidates.jsonl`, optional `research/trade_recommendations.jsonl`), current wake/packet state, open positions, and pending transactions.
4. Load only the extra skill needed for the current question:
   - `meteora-lp`: DLMM/LP concepts and terminology.
   - `meteora-typescript-sdk-actions`: Meteora SDK methods for pool reads, add/remove liquidity, claims, positions, and transaction building.
   - `meteora-strategies`: community memecoin-launch digest — consult only for DLMM shape mechanics (Spot/Curve/Bid-Ask trade-offs, OOR decision trees); its token-safety gates, pool-selection doctrine ('highest TVL'), and play-type tables do NOT apply to the configured single-pair universe.
   - `binance-spot-api`: CEX market context from the market configured in `config/trading_limits.json` `market_data` (currently Binance USD-M futures HYPEUSDT); candles, volume, order/stream read-only guidance.
   - `jupiter-swap`: quote/order/execute/retry semantics for necessary swaps. Jupiter is also the flow oracle — its router's pool choice at realistic sizes indicates where organic volume lands; route-share arrives in the packet (`derived.jupiter.route_share`), no extra calls needed at decision time.
   - `solana-kit`: RPC, transaction, signing, simulation, send/confirm, and confirmation patterns.

Do not preload all six skills on every wake. Let the packet and wake reasons decide.

## Decision loop
Ask compactly:
- What changed: price/volume/RSI/MACD/volatility/liquidity/fees/wallet/position/source quality?
- Is there an existing position risk, a claim/close/rebalance need, a swap need, an entry opportunity, or no_action?
- What would make this decision wrong?
- Does action pass the hard limits and transaction-state checks?

Allowed decisions: `enter`, `hold`, `close`, `rebalance`, `claim_fees`, `swap`, `no_action`.

## Mandatory live safety
- Universe is the pair and pools configured in `config/trading_limits.json` (core pair HYPE/USDC), plus scanner-qualified non-core pools admitted by the token_safety gate and capped by `max_noncore_allocation_pct`.
- Hard limits are in `config/trading_limits.json`; reflection may not weaken them.
- Enforce the `config/trading_limits.json` `max_usd_per_position` cap. Multiple active positions are allowed when each candidate position, source quality, pending-transaction state, and executor safety checks pass. Enforce a portfolio-level exposure cap only if max_total_exposure_usd is separately configured.
- Emergency stop, stale-data checks, source disagreement checks, simulation, confirmation, and pending-transaction reconciliation are mandatory.
- Private key material may be read only by `scripts/execution.py` or a narrow execution subprocess at the last responsible moment.
- Never print or log secrets, signed transaction bytes, private-key material, headers, or full URLs with secret query params.

## Execution sequence
1. When pending records exist, run `python3 scripts/execution.py reconcile` before deciding. Never retry unknown/partial signatures.
2. Validate action, pool, mints, amounts, exposure, source freshness, source disagreement, signer/public-key match, SOL fee reserve, emergency stop, and local-vs-chain position sync.
3. Derive exposure from raw token amounts and fresh live price; never trust caller-supplied USD exposure alone.
4. Supply explicit raw executor parameters: pool, position, raw token amounts, bin IDs/radius, bps, strategy, and `--submit` only when live submission is intended. Build transaction or Jupiter order from those parameters.
5. Simulate. If simulation fails, do not submit and do not create a live pending transaction.
6. Submit exactly once only when config allows live submission and the command explicitly includes `--submit`.
7. Confirm through RPC; if ambiguous, mark pending/unknown and wake later rather than duplicate.
8. Rebalance is a persisted full-close -> chain-resync -> initialize-new-position flow. Resume an add-ready parent with `scripts/execution.py rebalance_resume --intent-id ID [--submit]`; reuse the same parent ID and never repeat its remove step. Automatic rebalance swapping is not implemented: use wallet-fundable add amounts or leave the parent for explicit review.
9. Append compact execution and decision records without signed bytes, secret values, private headers, or full sensitive URLs.

Live submission deliberately rejects SDK actions that build more than one transaction; this avoids an unrecoverable mid-sequence crash without storing signed bytes. Treat that result as manual review, not permission to bypass the executor.

Implementation pitfalls from verifier work are summarized in `references/live-execution-verifier-pitfalls.md`.

## Post-close review
No post-trade cron exists. Whenever a close is observed, perform a compact review in the same trade-decision run: entry thesis, market regime, fees earned, USD-denominated PnL (equity-curve convention), exit quality, what to repeat/avoid.

## Memory behavior
Every completed trade-decision and reflection run compactly rewrites `MEMORY.md`. It must not become an append-only transcript. Use `honcho_conclude` only for repeated, high-confidence durable conclusions, not every run.

## Watcher and wake-policy rules
- Market watch must never load signer material; only execution paths may load private-key env vars at the last responsible moment.
- Chain state wins over local state. On every successful on-chain Meteora read, atomically sync `state/open_positions.json` from SDK position data. If Meteora read or configured-pair verification fails, mark sync unknown and block exposure-increasing actions.
- Verify every configured pool by reading tokenX/tokenY mints and decimals against `config/trading_limits.json` `universe.allowed_mints`; reject pools whose mints do not match.
- Range logic: active bin below lower or above upper is `out_of_range` and must wake; near-edge applies only while active is inside the position range.
- Every enabled wake condition must have evaluator code and tests. If a threshold exists in config, replay must be able to re-evaluate it from stored packets.
- Use stable condition/entity fingerprints and a 30-minute initial cooldown for persistent non-emergency noise. The first/new pending state, transition into out-of-range, and post-close event wake immediately; persistent repeats are cooled. Emergency stop is never suppressed.
- `trade_decision_gate.py` should validate packet/evaluation timestamps and fail closed on stale or malformed state.
- When flat, `flat_entry_review` should wake the trader roughly hourly if sources are fresh, no pending transaction exists, source disagreement is acceptable, and there are no open positions. This is a review trigger only; it does not imply entry.
- Research/lab handoffs are advisory context. A recommendation can be considered in the rationale and candidate pool/range choice, but it never bypasses trading limits, source checks, simulation, confirmation, or explicit `--submit`.

## Reflection behavior
Reflection must include two sections: `trade_assessment` and `missed_opportunity_review`. It reviews all five-minute snapshots, including non-wakes and no_action decisions. It may autonomously edit `config/wake_conditions.json` only after replay testing and must record policy changes.

## Output
Return compact JSON with action, rationale, data_used, risk_checks, execution_status, memory_update, and next_watch. For reflection, include separate `trade_assessment` and `missed_opportunity_review` fields.


## Structured strategy registry and recommendations

Use `/root/meteora-agent/config/strategy_registry.json` as the machine-editable strategy registry and `/root/meteora-agent/research/trade_recommendations.jsonl` as the advisory recommendation handoff. Strategies/recommendations never grant live-submit permission. The trader must still pass all source, pending, emergency, sizing, simulation, and executor gates. Entry analysis should classify momentum vs mean-reversion dip vs avoid; negative recent return can be constructive only with stabilization evidence and conservative range/sizing.
