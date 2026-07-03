#!/usr/bin/env python3
"""Deterministic fee-vs-IL arithmetic for the trader.

Turns "should I rebalance / claim / hold through drawdown" into numbers the
decision log can cite instead of vibes. No network, no LLM, no secrets.

Subcommands:

  il --entry-price A --current-price B [--concentration-factor F]
      Impermanent loss vs holding, as a fraction of position value.
      Base formula (full-range 50/50 AMM): IL(r) = 2*sqrt(r)/(1+r) - 1, r=B/A.
      Concentrated ranges amplify IL roughly by the concentration factor
      (~ full_range_width / your_range_width); pass --concentration-factor to
      scale, default 1.0 (conservative lower bound, clearly labeled estimate).

  rebalance-check --position-value V --expected-fee-velocity X --expected-active-hours H
                  [--gas-sol G --sol-price P --tx-count 2 --slippage-bps S]
      Expected fees from recentering vs total cost (gas + slippage).
      Verdict: recommend when expected fees > cost with >=2x margin,
      borderline when > cost, skip otherwise.

  claim-check --claimable-usd C [--gas-sol G --sol-price P --multiple N]
      Claim when claimable > N x gas cost (default N=5).

All outputs are compact JSON so the trader can paste numbers into rationale.
"""
from __future__ import annotations
import argparse, json, math

DEFAULT_GAS_SOL = 0.0002   # observed per-tx fee on this box, priority fees included
DEFAULT_TX_COUNT = 2       # rebalance = remove + add
DEFAULT_SLIPPAGE_BPS = 10
DEFAULT_CLAIM_MULTIPLE = 5.0


def il_fraction(price_ratio: float) -> float:
    """Classic 50/50 AMM impermanent loss vs hold; negative = loss."""
    if price_ratio <= 0:
        raise ValueError('price_ratio must be positive')
    return 2 * math.sqrt(price_ratio) / (1 + price_ratio) - 1


def cmd_il(args) -> dict:
    r = args.current_price / args.entry_price
    base = il_fraction(r)
    amplified = base * max(1.0, args.concentration_factor)
    out = {
        'price_ratio': round(r, 6),
        'price_move_pct': round(100 * (r - 1), 3),
        'il_pct_full_range': round(100 * base, 4),
        'concentration_factor': args.concentration_factor,
        'il_pct_estimate': round(100 * amplified, 4),
        'note': 'Estimate: concentrated DLMM IL is >= the full-range value and scales roughly with '
                'concentration; one-sided positions behave as a directional bet, not captured here.',
    }
    if args.position_value is not None:
        out['il_usd_estimate'] = round(args.position_value * amplified, 4)
        if args.fees_earned_usd is not None:
            out['fees_minus_il_usd'] = round(args.fees_earned_usd + args.position_value * amplified, 4)
            out['fees_cover_il'] = bool(args.fees_earned_usd >= -args.position_value * amplified)
    return out


def cmd_rebalance(args) -> dict:
    measured_cost_usd = getattr(args, 'measured_cost_usd', None)
    gas_usd = measured_cost_usd if measured_cost_usd is not None else args.gas_sol * args.sol_price * args.tx_count
    slippage_usd = args.position_value * args.slippage_bps / 10_000
    cost = gas_usd + slippage_usd
    expected_fees = args.expected_fee_velocity * args.expected_active_hours
    ratio = expected_fees / cost if cost > 0 else float('inf')
    verdict = 'recommend' if ratio >= 2 else ('borderline' if ratio > 1 else 'skip')
    return {
        'cost_usd': round(cost, 4),
        'cost_breakdown': {'gas_usd': round(gas_usd, 4), 'slippage_usd': round(slippage_usd, 4)},
        'expected_fees_usd': round(expected_fees, 4),
        'fees_to_cost_ratio': round(ratio, 2),
        'verdict': verdict,
        'note': 'expected_fee_velocity should be POSITION-level (your share), not pool-level. '
                'If unsure, derive: pool_fee_velocity * your_liquidity_share_in_active_bins.',
    }


def cmd_claim(args) -> dict:
    measured_cost_usd = getattr(args, 'measured_cost_usd', None)
    gas_usd = measured_cost_usd if measured_cost_usd is not None else args.gas_sol * args.sol_price
    threshold = args.multiple * gas_usd
    return {
        'claimable_usd': args.claimable_usd,
        'gas_usd': round(gas_usd, 4),
        'threshold_usd': round(threshold, 4),
        'verdict': 'claim' if args.claimable_usd > threshold else 'wait',
        'note': f'claim when claimable > {args.multiple}x gas; batching claims across positions '
                'in one review is cheaper than reacting per position.',
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest='cmd', required=True)

    p = sub.add_parser('il')
    p.add_argument('--entry-price', type=float, required=True)
    p.add_argument('--current-price', type=float, required=True)
    p.add_argument('--concentration-factor', type=float, default=1.0)
    p.add_argument('--position-value', type=float)
    p.add_argument('--fees-earned-usd', type=float)

    p = sub.add_parser('rebalance-check')
    p.add_argument('--position-value', type=float, required=True)
    p.add_argument('--expected-fee-velocity', type=float, required=True,
                   help='POSITION-level expected fee USD/hour after recentering')
    p.add_argument('--expected-active-hours', type=float, required=True)
    p.add_argument('--gas-sol', type=float, default=DEFAULT_GAS_SOL)
    p.add_argument('--sol-price', type=float, default=150.0)
    p.add_argument('--tx-count', type=int, default=DEFAULT_TX_COUNT)
    p.add_argument('--slippage-bps', type=float, default=DEFAULT_SLIPPAGE_BPS)
    p.add_argument('--measured-cost-usd', type=float)

    p = sub.add_parser('claim-check')
    p.add_argument('--claimable-usd', type=float, required=True)
    p.add_argument('--gas-sol', type=float, default=DEFAULT_GAS_SOL)
    p.add_argument('--sol-price', type=float, default=150.0)
    p.add_argument('--multiple', type=float, default=DEFAULT_CLAIM_MULTIPLE)
    p.add_argument('--measured-cost-usd', type=float)

    args = ap.parse_args()
    fn = {'il': cmd_il, 'rebalance-check': cmd_rebalance, 'claim-check': cmd_claim}[args.cmd]
    print(json.dumps(fn(args), sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
