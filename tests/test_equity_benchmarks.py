"""Tests for passive LP benchmark in equity_mark."""
import json
import math
import unittest
from pathlib import Path

import scripts.equity_mark as em


def packet(ts_ms, hype_price, fee_velocity=1000.0, pool_tvl=1_000_000.0):
    return {
        'ts_ms': ts_ms,
        'derived': {
            'hype_price_usd': hype_price,
            'wallet': {'usdc_balance': 100.0, 'hype_balance': 1.0, 'sol_balance': 0.5},
            'positions': [],
            'pools': [
                {'pool': 'POOL_A', 'tvl_usd': pool_tvl * 0.5, 'pair_ok': True},
                {'pool': 'POOL_B', 'tvl_usd': pool_tvl, 'pair_ok': True},
            ],
            'fee_generation': {'fee_velocity_usd_per_hour': fee_velocity},
        },
    }


class PassiveLpBenchmarkTests(unittest.TestCase):
    def test_passive_value_at_inception_equals_b_total(self):
        self.assertAlmostEqual(em.passive_lp_value(400.0, 1.0), 400.0)

    def test_fee_accrual_in_range(self):
        baseline = {
            'inception_ts_ms': 0,
            'total_usd': 400.0,
            'hype_price_usd': 50.0,
            'passive_lp_fees_usd': 0.0,
            'passive_lp_last_ts_ms': 0,
        }
        hour = 3_600_000
        pkt = packet(hour, 55.0, fee_velocity=1000.0, pool_tvl=1_000_000.0)
        mark = em.compute_mark(pkt)
        updated = em.accrue_passive_lp_fees(baseline, pkt, mark)
        # share=400/1e6, 1 hour @ $1000/hr -> 0.4
        self.assertAlmostEqual(updated['passive_lp_fees_usd'], 0.4)
        row = em.with_benchmarks(mark, updated)
        self.assertAlmostEqual(row['bench_passive_lp'], em.passive_lp_value(400.0, 1.1) + 0.4, places=4)

    def test_zero_fee_accrual_out_of_range(self):
        baseline = {
            'inception_ts_ms': 0,
            'total_usd': 400.0,
            'hype_price_usd': 50.0,
            'passive_lp_fees_usd': 0.0,
            'passive_lp_last_ts_ms': 0,
        }
        hour = 3_600_000
        pkt = packet(hour, 30.0, fee_velocity=1000.0)  # r=0.6 < 0.75
        mark = em.compute_mark(pkt)
        updated = em.accrue_passive_lp_fees(baseline, pkt, mark)
        self.assertEqual(updated['passive_lp_fees_usd'], 0.0)
        self.assertEqual(updated['passive_lp_last_ts_ms'], hour)

    def test_old_baseline_gets_new_fields_without_resetting_inception(self):
        old = {
            'inception_ts_ms': 12345,
            'total_usd': 400.0,
            'hype_price_usd': 50.0,
            'sol_balance': 0.5,
            'note': 'legacy baseline',
        }
        mark = {'ts_ms': 99999, 'hype_price_usd': 60.0, 'total_usd': 415.0}
        updated = em.ensure_passive_lp_baseline(old, mark)
        self.assertEqual(updated['inception_ts_ms'], 12345)
        self.assertEqual(updated['total_usd'], 400.0)
        self.assertEqual(updated['hype_price_usd'], 50.0)
        self.assertEqual(updated['passive_lp_fees_usd'], 0.0)
        self.assertEqual(updated['passive_lp_last_ts_ms'], 12345)

    def test_passive_value_clamps_beyond_range(self):
        b_total = 400.0
        low = em.PASSIVE_LP_RANGE_LOW
        high = em.PASSIVE_LP_RANGE_HIGH
        at_low = b_total * (2 * math.sqrt(low)) / (1 + low)
        at_high = b_total * (2 * math.sqrt(high)) / (1 + high)
        self.assertAlmostEqual(em.passive_lp_value(b_total, 0.5), at_low * 0.5 / low)
        self.assertAlmostEqual(em.passive_lp_value(b_total, 2.0), at_high)


if __name__ == '__main__':
    unittest.main()
