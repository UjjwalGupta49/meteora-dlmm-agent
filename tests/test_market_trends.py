"""Tests for the market trends research tool."""
import unittest

import scripts.market_trends as mt


def rows_from(specs, start_ms=1_000_000_000_000, step_ms=300_000):
    rows = []
    for i, (price, ret, fee) in enumerate(specs):
        rows.append({'ts_ms': start_ms + i * step_ms, 'price': price, 'ret_5m_bps': ret,
                     'fee_velocity': fee, 'position_fee_velocity': 0.0,
                     'volume_growth_ratio': 1.0, 'disagreement_bps': 2.0, 'rsi': 50.0})
    return rows


class TrendsTests(unittest.TestCase):
    def test_window_summary_math(self):
        rows = rows_from([(100.0, 10.0, 100.0), (110.0, -10.0, 200.0), (121.0, 10.0, 300.0)])
        s = mt.window_summary(rows)
        self.assertAlmostEqual(s['price_return_pct'], 21.0)
        self.assertEqual(s['price_high'], 121.0)
        self.assertEqual(s['price_low'], 100.0)
        self.assertAlmostEqual(s['fee_velocity_avg'], 200.0)
        self.assertAlmostEqual(s['avg_abs_ret_5m_bps'], 10.0)

    def test_trend_ratio_detects_rising_fees(self):
        vals = [100.0] * 10 + [200.0] * 10 + [400.0] * 10
        self.assertAlmostEqual(mt.trend_ratio(vals), 4.0)
        self.assertIsNone(mt.trend_ratio([1.0, 2.0]))

    def test_vol_regime_percentile_and_width_candidates(self):
        # 60 calm snapshots then 24 wild ones -> current regime should be volatile.
        specs = [(100.0, 5.0 if i % 2 else -5.0, 100.0) for i in range(60)]
        specs += [(100.0, 80.0 if i % 2 else -80.0, 100.0) for i in range(24)]
        regime = mt.vol_regime(rows_from(specs))
        self.assertEqual(regime['regime'], 'volatile')
        self.assertEqual(regime['suggested_price_range_pct_candidates'], [2.4, 3.6, 4.8])
        # And a calm tail must read calm/normal, never volatile.
        specs2 = [(100.0, 80.0 if i % 2 else -80.0, 100.0) for i in range(24)]
        specs2 += [(100.0, 1.0 if i % 2 else -1.0, 100.0) for i in range(60)]
        regime2 = mt.vol_regime(rows_from(specs2))
        self.assertIn(regime2['regime'], ('calm', 'normal'))

    def test_trend_regime_now_labels_from_horizons(self):
        self.assertEqual(mt.trend_regime_now({'6h': {'price_return_pct': 1.0}, '24h': {'price_return_pct': 2.0}})['regime'], 'up')
        self.assertEqual(mt.trend_regime_now({'6h': {'price_return_pct': -1.0}, '24h': {'price_return_pct': -2.0}})['regime'], 'down')
        self.assertEqual(mt.trend_regime_now({'6h': {'price_return_pct': 0.9}, '24h': {'price_return_pct': 2.5}})['regime'], 'flat')
        self.assertEqual(mt.trend_regime_now({'6h': {'price_return_pct': 1.2}}), {})

    def test_structure_regime_detects_up_grind(self):
        specs = [(100.0 + i * 0.1, 10.0, 100.0) for i in range(24 * 12)]
        rows = rows_from(specs)
        out = mt.build(rows, now_ms=rows[-1]['ts_ms'])
        self.assertAlmostEqual(out['horizons']['6h']['trend_efficiency'], 1.0)
        self.assertAlmostEqual(out['horizons']['24h']['trend_efficiency'], 1.0)
        self.assertFalse(out['structure_regime_now']['suits_two_sided'])

    def test_structure_regime_detects_oscillation(self):
        specs = [(100.0 + (0.1 if i % 2 else 0.0), 10.0 if i % 2 else -10.0, 100.0) for i in range(24 * 12)]
        rows = rows_from(specs)
        out = mt.build(rows, now_ms=rows[-1]['ts_ms'])
        self.assertLess(out['horizons']['6h']['trend_efficiency'], 0.02)
        self.assertAlmostEqual(out['horizons']['24h']['trend_efficiency'], 0.0)
        self.assertTrue(out['structure_regime_now']['suits_two_sided'])

    def test_build_horizons_and_fee_timing(self):
        now = 1_000_000_000_000 + 73 * 3600 * 1000
        rows = rows_from([(100.0 + i * 0.01, 5.0, 100.0 + i) for i in range(73 * 12)])
        out = mt.build(rows, now_ms=now)
        self.assertIn('1h', out['horizons'])
        self.assertIn('72h', out['horizons'])
        self.assertIn('trend_regime_now', out)
        self.assertGreater(out['span_hours'], 70)
        self.assertTrue(out['fee_timing'].get('avg_fee_velocity_by_hour'))
        self.assertEqual(len(out['fee_timing']['best_hours_utc']), 4)

    def test_empty_history_safe(self):
        out = mt.build([])
        self.assertEqual(out['snapshots_total'], 0)
        self.assertEqual(out['horizons'], {})


if __name__ == '__main__':
    unittest.main()
