"""Tests for passive LP benchmark in equity_mark."""
import json
import math
import tempfile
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

    def test_hold_hype_benchmark_tracks_all_in_token(self):
        baseline = {
            'inception_ts_ms': 0,
            'total_usd': 400.0,
            'hype_price_usd': 50.0,
            'passive_lp_fees_usd': 0.0,
            'passive_lp_last_ts_ms': 0,
        }
        mark = em.compute_mark(packet(0, 60.0))
        row = em.with_benchmarks(mark, baseline)
        expected = 400.0 * 1.2
        self.assertAlmostEqual(row['bench_hold_hype'], expected)
        self.assertAlmostEqual(row['pnl_vs_hold_hype'], row['total_usd'] - expected)

    def test_fee_accrual_clamps_long_gap(self):
        baseline = {
            'inception_ts_ms': 0,
            'total_usd': 400.0,
            'hype_price_usd': 50.0,
            'passive_lp_fees_usd': 0.0,
            'passive_lp_last_ts_ms': 0,
        }
        hour = 3_600_000
        pkt = packet(200 * hour, 55.0, fee_velocity=1000.0, pool_tvl=1_000_000.0)
        mark = em.compute_mark(pkt)
        updated = em.accrue_passive_lp_fees(baseline, pkt, mark)
        # share=400/1e6, capped at 2 hours @ $1000/hr -> 0.8
        self.assertAlmostEqual(updated['passive_lp_fees_usd'], 0.8)
        self.assertEqual(updated['passive_lp_last_ts_ms'], 200 * hour)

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

    def test_backfill_rebuilds_passive_fees_from_per_snapshot_rates(self):
        hour = 3_600_000
        packets = [
            packet(0, 50.0, fee_velocity=100.0, pool_tvl=1_000_000.0),
            packet(hour, 50.0, fee_velocity=1000.0, pool_tvl=1_000_000.0),
            packet(2 * hour, 50.0, fee_velocity=3000.0, pool_tvl=1_000_000.0),
            packet(3 * hour, 50.0, fee_velocity=500.0, pool_tvl=1_000_000.0),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            history_path = tmp_path / 'market_snapshots.jsonl'
            baseline_path = tmp_path / 'equity_baseline.json'
            out_path = tmp_path / 'equity_curve.jsonl'
            history_path.write_text(''.join(json.dumps({'packet': pkt}) + '\n' for pkt in packets))

            result = em.backfill(history_path, baseline_path, out_path, min_interval_ms=0)

            self.assertTrue(result['ok'])
            rebuilt = json.loads(baseline_path.read_text())
            share = 150.0 / 1_000_000.0
            expected = share * (1000.0 + 3000.0 + 500.0)
            self.assertAlmostEqual(rebuilt['passive_lp_fees_usd'], expected)
            self.assertNotAlmostEqual(rebuilt['passive_lp_fees_usd'], share * 500.0 * 3.0)
            rows = [json.loads(line) for line in out_path.read_text().splitlines()]
            self.assertAlmostEqual(rows[-1]['bench_passive_lp'], round(150.0 + expected, 4))
            self.assertIn('bench_hold_hype', rows[-1])
            self.assertIn('pnl_vs_hold_hype', rows[-1])

    def test_hype_inventory_and_equity_fields(self):
        pkt = {
            'ts_ms': 1_700_000_000_000,
            'derived': {
                'hype_price_usd': 50.0,
                'wallet': {'usdc_balance': 100.0, 'hype_balance': 1.0, 'sol_balance': 0.5},
                'positions': [
                    {
                        'tokenX_ui': 2.0,
                        'tokenY_ui': 50.0,
                        'value_usd': 150.0,
                        'claimable_fee_usd': 5.0,
                    }
                ],
            },
        }
        mark = em.compute_mark(pkt)
        self.assertAlmostEqual(mark['hype_exposure_usd'], 150.0)
        self.assertAlmostEqual(mark['hype_share_pct'], round(100 * 150.0 / 305.0, 2))
        self.assertAlmostEqual(mark['inventory_gap_pct'], round(100 - mark['hype_share_pct'], 2))
        self.assertAlmostEqual(mark['equity_hype'], round(305.0 / 50.0, 6))
        row = em.with_benchmarks(mark, {
            'inception_ts_ms': 0,
            'total_usd': 305.0,
            'hype_price_usd': 50.0,
            'passive_lp_fees_usd': 0.0,
            'passive_lp_last_ts_ms': 0,
        })
        self.assertIn('hype_share_pct', row)
        self.assertIn('equity_hype', row)


if __name__ == '__main__':
    unittest.main()
