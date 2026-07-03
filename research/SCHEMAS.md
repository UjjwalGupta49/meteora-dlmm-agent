# Meteora Research/Lab Schemas

## Strategy registry

Path: `config/strategy_registry.json`

This is the machine-editable strategy store. Research, lab, and reflection agents may propose or apply changes. The trader treats strategies as advisory context only. Strategy edits never grant live trading permission.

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

## Trade recommendations

Path: `research/trade_recommendations.jsonl`

One JSON object per line. Active recommendations are advisory only. Required fields:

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

Allowed `recommended_action`: `consider_enter`, `avoid_entry`, `monitor_only`.

The trader may consider only non-expired `active` recommendations and must still independently run all safety checks and executor gates.


## Candidate predicates (required for feature-lab testability)

A candidate in `research/candidates.jsonl` is testable only if it includes a machine-checkable
`predicate` over snapshot features. Without one, the lab records `not_testable` and the candidate
is never promoted.

```json
{"predicate": {"field": "rsi", "op": "<", "value": 60}}
{"predicate": {"all": [
  {"field": "fee_velocity_usd_per_hour", "op": ">", "value": 500},
  {"field": "volume_growth_ratio", "op": ">=", "value": 1.2}]}}
```

Supported fields: `return_5m_bps`, `return_15m_bps`, `return_1h_bps`, `rsi`, `rsi_slope`,
`macd_histogram_delta`, `volume_growth_ratio`, `fee_velocity_usd_per_hour`,
`fee_velocity_change_pct`, `position_fee_velocity_usd_per_hour`, `source_disagreement_bps`,
`position_count`, `any_position_econ_oor`. Ops: `>`, `>=`, `<`, `<=`, `==`, `!=`.

Scoring: snapshots are split into predicate-true vs predicate-false; the score is the normalized
lift in forward (~1h) risk-adjusted fee opportunity. Promotion requires score >= min_score with
at least `min_predicate_group` snapshots on each side. Write hypotheses so they can be expressed
this way: a claim that cannot become a predicate cannot be validated or refuted.
