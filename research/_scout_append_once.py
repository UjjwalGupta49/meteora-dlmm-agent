#!/usr/bin/env python3
import json
from pathlib import Path

ROOT = Path("/root/meteora-agent/research")
ts = 1783080120000
exp = ts + 6 * 3600 * 1000

prop = {
    "id": "prop_research_q1_q6_fee_timing_1783080120000",
    "created_at_ms": ts,
    "status": "research_only",
    "source_profile": "meteoraresearch",
    "proposal_type": "strategy_card_note",
    "target_strategy_ids": ["momentum_fee_lp", "low_criteria_probe_lp"],
    "title": "Q1 fee-timing advisory and Q6 pool-ranking evidence recorded",
    "hypothesis": "UTC 13-15 peak fee hours and ANCx default pool choice are durable enough for advisory context; pool-fee vs CEX-volume divergence needs lab scoring via cand_pool_fee_hi_cex_vol_low.",
    "proposed_change": {
        "strategy_cards": "Patched momentum_fee_lp fee-timing note in references/strategy-cards.md",
        "registry_sync": "not_required_advisory_only",
    },
    "evidence": [
        "market_trends fee_timing best_hours_utc 14,13,15,1; worst 7,3,4,5",
        "scorecard: 6 open positions; equity +60 vs USDC hold; one_sided_usdc higher fee yield/day than two_sided",
        "packet: ANCx m5 fee ~551 USD/h TVL ~5.69M; volume_growth_ratio ~0.005; vol regime volatile percentile 87.8",
        "research_scout.py: 0 new curated lines; 3 URL errors on stale doc URLs",
    ],
    "validation_plan": [
        "Reflection re-validate Q1 fee_timing after 7 calendar days",
        "Feature lab score cand_pool_fee_hi_cex_vol_low on snapshots",
    ],
    "safety_notes": [
        "No trading limit or live-submit changes",
        "Fee timing is advisory not a hard gate",
    ],
}

rec = {
    "id": "research_monitor_q6_volatile_cex_collapse_1783080120000",
    "status": "research_only",
    "strategy_id": "momentum_fee_lp",
    "recommended_action": "monitor_only",
    "pair": "HYPE/USDC",
    "pool": "ANCx141SujgVdbKz9NTEH8F38qWsnyyXsVju64aU3qLB",
    "confidence": 0.71,
    "max_usd": 0,
    "range_hint": {"style": "hold_existing_exposure_no_add_ancx_default_pool_cex_vol_collapse"},
    "evidence": [
        "Q6: ANCx remains default fee/TVL pool; DXfn zero fee velocity in packet",
        "position_count=6 per scorecard; pool_fee_velocity ~602 USD/h; position_fee_velocity negative in packet",
        "volume_growth_ratio ~0.005; vol regime volatile suggested radii 25-30",
        "ANCx m5 txns sell-heavy 0 buys / 22 sells in latest pool_market",
        "MACD histogram delta negative; RSI ~66 constructive but CEX participation collapsed",
    ],
    "risk_notes": [
        "Research-only monitor; not consider_enter",
        "Do not pool-switch on thin 6F4r m5 leadership",
        "Trader enforces all executor gates independently",
    ],
    "created_at_ms": ts,
    "expires_at_ms": exp,
    "source_profile": "meteoraresearch",
}

for name, obj in [
    ("strategy_proposals.jsonl", prop),
    ("trade_recommendations.jsonl", rec),
]:
    p = ROOT / name
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj, separators=(",", ":")) + "\n")
    print(f"appended to {name}: {obj['id']}")