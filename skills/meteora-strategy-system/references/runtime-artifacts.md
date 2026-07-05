# Runtime Artifacts

## `config/strategy_registry.json`

Machine-readable projection of the strategy cards. It exists so scripts, evals, wake policy, and non-LLM tools can parse strategy metadata. It is not the conceptual source of truth.

Required strategy fields:

- `id`
- `enabled`
- `objective`
- `thesis`
- `entry_lens`
- `positive_evidence`
- `negative_evidence`
- `sizing`
- `range_policy`

Validate with:

```bash
python3 scripts/strategy_registry.py --print-summary
```

## `research/trade_recommendations.jsonl`

One JSON object per line. Active recommendations are advisory only.

Required fields:

```json
{
  "id": "unique-string",
  "status": "active",
  "strategy_id": "mean_reversion_dip_lp",
  "recommended_action": "consider_enter",
  "pair": "HYPE/USDC",
  "pool": "pool-address-or-null-if-not-specific",
  "confidence": 0.0,
  "max_usd": 50,
  "range_hint": {"style": "small_size_wider_downside_tolerant_range"},
  "evidence": ["short factual evidence"],
  "risk_notes": ["short factual risks"],
  "created_at_ms": 0,
  "expires_at_ms": 0,
  "source_profile": "meteoralab"
}
```

Allowed `recommended_action`:

- `consider_enter`
- `avoid_entry`
- `monitor_only`

Only active, non-expired `consider_enter` should wake trader through `strategy_recommendation`.

## Bootstrap low-criteria probe mode

`low_criteria_probe_lp` may write active `consider_enter` recommendations with `max_usd` up to `config/trading_limits.json` `max_usd_per_position` when gates are clean. Live trading uses these as advisory context; multiple positions are allowed. These recommendations still never bypass stale/source/pending/emergency/sizing/simulation/executor gates.

## Position range/liquidity status fields

Market packets distinguish formal range from active owned liquidity:

- `formally_in_range` / `formally_out_of_range`: active bin versus position metadata lower/upper bins.
- `active_liquidity_in_range`: whether the active bin has owned position liquidity/amount.
- `inactive_at_active_bin`: formal range contains active bin, but active bin has no owned liquidity.
- `economically_out_of_range`: formal out-of-range or inactive at active bin.
- `nonzeroLiquidityLowerBinId` / `nonzeroLiquidityUpperBinId`: owned-liquidity span used to diagnose one-sided inactive positions.

`position_liquidity_inactive` wakes trader review like out-of-range, but it is not an automatic close/rebalance instruction.

## Single-sided entry rule

Single-sided HYPE/USDC DLMM entries (`totalXAmount=0` or `totalYAmount=0`) are not neutral liquidity placement. Treat them as edge/directional bets: owned liquidity sits on one side of the formal bin range, so the active bin may be at/near the owned-liquidity edge and can quickly become `inactive_at_active_bin` even while the formal lower/upper range still contains price.

Before opening a single-sided position, trader decisions must compare direct Jupiter-assisted two-sided inventory against the one-sided edge entry. One-sided remains allowed, but the decision must record expected price direction, why Jupiter-balanced inventory is not preferable, and why the active-liquidity edge risk is acceptable. Do not add a separate Jupiter simulation step; Jupiter quote/order is the swap gate.
