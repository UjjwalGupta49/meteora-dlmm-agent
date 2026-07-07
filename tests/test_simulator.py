import json
import tempfile
import unittest
from pathlib import Path

from sim.simulator import simulate_position, ticks_from_features, shape_weights


HOUR = 3_600_000


def tick(i, price, fee=100.0, tvl=1000.0, active_bin_depth=None):
    out = {
        "ts_ms": i * HOUR,
        "price": price,
        "fee_velocity_usd_per_hour": fee,
        "pool_tvl_usd": tvl,
    }
    if active_bin_depth is not None:
        out["active_bin_depth_usd"] = active_bin_depth
    return out


class SimulatorTests(unittest.TestCase):
    def test_fees_accrue_only_in_range(self):
        ticks = [tick(0, 100.0), tick(1, 105.0), tick(2, 130.0), tick(3, 100.0)]
        sim = simulate_position(ticks, 0, 100.0, "two_sided", 95.0, 110.0, exit_ts_ms=3 * HOUR,
                                cost_per_op_usd=0.0)
        self.assertAlmostEqual(sim["hours_total"], 3.0)
        self.assertAlmostEqual(sim["hours_in_range"], 2.0)
        self.assertAlmostEqual(sim["fees_usd"], 20.0, places=4)

    def test_active_flag_gates_in_range_fee_accrual(self):
        inactive_ticks = [dict(tick(0, 100.0), active=False), dict(tick(1, 100.0), active=True)]
        inactive_sim = simulate_position(inactive_ticks, 0, 100.0, "two_sided", 95.0, 110.0,
                                         exit_ts_ms=HOUR, cost_per_op_usd=0.0)
        self.assertAlmostEqual(inactive_sim["hours_in_range"], 1.0)
        self.assertAlmostEqual(inactive_sim["fees_usd"], 0.0)

        active_ticks = [dict(tick(0, 100.0), active=True), dict(tick(1, 100.0), active=True)]
        active_sim = simulate_position(active_ticks, 0, 100.0, "two_sided", 95.0, 110.0,
                                       exit_ts_ms=HOUR, cost_per_op_usd=0.0)
        self.assertAlmostEqual(active_sim["fees_usd"], 10.0, places=4)

    def test_bin_depth_fee_share_uses_position_per_bin(self):
        ticks = [tick(0, 100.0, fee=120.0, tvl=1_000_000.0, active_bin_depth=300.0),
                 tick(1, 100.0, fee=120.0, tvl=1_000_000.0, active_bin_depth=300.0)]
        sim = simulate_position(ticks, 0, 400.0, "two_sided", 95.0, 105.0, exit_ts_ms=HOUR,
                                cost_per_op_usd=0.0, width_bins=4)
        share = 100.0 / (300.0 + 100.0)
        self.assertAlmostEqual(sim["fees_usd"], 120.0 * share, places=6)
        self.assertEqual(sim["fee_model_bin_ticks"], 1)
        self.assertEqual(sim["fee_model_tvl_ticks"], 0)

    def test_missing_bin_depth_or_width_preserves_tvl_fee_model(self):
        ticks = [tick(0, 100.0, fee=80.0, tvl=2000.0), tick(1, 100.0, fee=80.0, tvl=2000.0)]
        ticks_with_depth = [tick(0, 100.0, fee=80.0, tvl=2000.0, active_bin_depth=10.0),
                            tick(1, 100.0, fee=80.0, tvl=2000.0, active_bin_depth=10.0)]
        no_width = simulate_position(ticks_with_depth, 0, 100.0, "two_sided", 95.0, 105.0,
                                     exit_ts_ms=HOUR, cost_per_op_usd=0.0)
        missing_depth = simulate_position(ticks, 0, 100.0, "two_sided", 95.0, 105.0,
                                          exit_ts_ms=HOUR, cost_per_op_usd=0.0, width_bins=5)
        self.assertEqual(no_width["fees_usd"], 4.0)
        self.assertEqual(missing_depth["fees_usd"], no_width["fees_usd"])
        self.assertEqual(no_width["fee_model_bin_ticks"], 0)
        self.assertEqual(no_width["fee_model_tvl_ticks"], 1)
        self.assertEqual(missing_depth["fee_model_bin_ticks"], 0)
        self.assertEqual(missing_depth["fee_model_tvl_ticks"], 1)

    def test_mixed_fee_models_count_ticks(self):
        ticks = [tick(0, 100.0, fee=100.0, tvl=1000.0, active_bin_depth=50.0),
                 tick(1, 100.0, fee=100.0, tvl=1000.0),
                 tick(2, 100.0, fee=100.0, tvl=1000.0)]
        sim = simulate_position(ticks, 0, 100.0, "two_sided", 95.0, 105.0, exit_ts_ms=2 * HOUR,
                                cost_per_op_usd=0.0, width_bins=2)
        self.assertEqual(sim["fee_model_bin_ticks"], 1)
        self.assertEqual(sim["fee_model_tvl_ticks"], 1)
        self.assertAlmostEqual(sim["fees_usd"], 100.0 * (50.0 / 100.0) + 10.0, places=6)

    def test_two_sided_value_at_r_one_equals_entry(self):
        ticks = [tick(0, 100.0), tick(1, 100.0)]
        sim = simulate_position(ticks, 0, 250.0, "two_sided", 90.0, 110.0, exit_ts_ms=HOUR,
                                cost_per_op_usd=0.0)
        self.assertAlmostEqual(sim["exit_value_usd"], 250.0)

    def test_one_sided_usdc_untouched_above_range(self):
        ticks = [tick(0, 100.0), tick(1, 105.0)]
        sim = simulate_position(ticks, 0, 200.0, "one_sided_usdc", 80.0, 90.0, exit_ts_ms=HOUR,
                                cost_per_op_usd=0.0)
        self.assertAlmostEqual(sim["exit_value_usd"], 200.0)

    def test_one_sided_usdc_below_range_is_linear(self):
        ticks = [tick(0, 100.0), tick(1, 70.0)]
        sim = simulate_position(ticks, 0, 200.0, "one_sided_usdc", 80.0, 90.0, exit_ts_ms=HOUR,
                                cost_per_op_usd=0.0)
        self.assertAlmostEqual(sim["exit_value_usd"], 175.0)

    def test_cost_per_op_is_subtracted(self):
        ticks = [tick(0, 100.0, fee=0.0), tick(1, 100.0, fee=0.0)]
        sim = simulate_position(ticks, 0, 100.0, "two_sided", 90.0, 110.0, exit_ts_ms=HOUR,
                                cost_per_op_usd=0.15)
        self.assertAlmostEqual(sim["pnl_usd"], -0.15)

    def test_determinism_same_input_same_output(self):
        ticks = [tick(0, 100.0), tick(1, 101.0), tick(2, 102.0)]
        a = simulate_position(ticks, 0, 100.0, "two_sided", 90.0, 110.0, exit_ts_ms=2 * HOUR)
        b = simulate_position(list(reversed(ticks)), 0, 100.0, "two_sided", 90.0, 110.0,
                              exit_ts_ms=2 * HOUR)
        self.assertEqual(a, b)

    def test_ticks_from_features_extracts_stream(self):
        rows = [
            {"ts_ms": 0, "derived": {"hype_price_usd": 100.0,
                                      "positions": [{"position": "P1", "activeBinHasPositionLiquidity": False}],
                                      "fee_generation": {"fee_velocity_usd_per_hour": 10.0}}},
            {"ts_ms": HOUR, "derived": {"base_price_usd": 101.0, "pool_tvl_usd": 5000.0,
                                         "pools": [{"pool": "P", "active_bin_depth_usd": 1234.0,
                                                    "fee_velocity_usd_per_hour": 20.0,
                                                    "tvl_usd": 5000.0}],
                                         "positions": [{"position": "P1", "activeBinHasPositionLiquidity": True}],
                                         "fee_generation": {"fee_velocity_usd_per_hour": 20.0}}},
        ]
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "features.jsonl"
            path.write_text("".join(json.dumps(r) + "\n" for r in rows))
            ticks = list(ticks_from_features(path, 0, HOUR, position="P1", pool="P"))
        self.assertEqual(len(ticks), 2)
        self.assertEqual(ticks[0]["price"], 100.0)
        self.assertFalse(ticks[0]["active"])
        self.assertTrue(ticks[1]["active"])
        self.assertEqual(ticks[1]["active_bin_depth_usd"], 1234.0)
        self.assertEqual(ticks[1]["pool_tvl_usd"], 5000.0)


class ShapeWeightsTests(unittest.TestCase):
    def test_sums_to_one(self):
        for n in (1, 2, 5, 49):
            for shape in ('spot', 'curve', 'bid_ask'):
                weights = shape_weights(shape, n)
                self.assertEqual(len(weights), n)
                self.assertAlmostEqual(sum(weights), 1.0, places=12)

    def test_n1_all_shapes(self):
        for shape in ('spot', 'curve', 'bid_ask'):
            self.assertEqual(shape_weights(shape, 1), [1.0])

    def test_spot_uniform(self):
        for n in (2, 5, 49):
            w = shape_weights('spot', n)
            self.assertTrue(all(abs(x - 1.0 / n) < 1e-12 for x in w))

    def test_curve_peak_center_symmetric_monotone(self):
        for n in (5, 49):
            w = shape_weights('curve', n)
            c = (n - 1) // 2
            self.assertEqual(w[c], max(w))
            for i in range(n // 2):
                self.assertAlmostEqual(w[i], w[n - 1 - i], places=12)
            for i in range(c):
                self.assertLessEqual(w[i], w[i + 1])
            for i in range(c, n - 1):
                self.assertGreaterEqual(w[i], w[i + 1])

    def test_bid_ask_edges_symmetric_monotone(self):
        for n in (5, 49):
            w = shape_weights('bid_ask', n)
            c = (n - 1) // 2
            self.assertGreater(w[0], w[c])
            self.assertGreater(w[-1], w[c])
            for i in range(n // 2):
                self.assertAlmostEqual(w[i], w[n - 1 - i], places=12)
            for i in range(c):
                self.assertGreaterEqual(w[i], w[i + 1])
            for i in range(c, n - 1):
                self.assertLessEqual(w[i], w[i + 1])


class ShapeSimulationTests(unittest.TestCase):
    def test_spot_shape_regression_byte_equal(self):
        ticks = [tick(0, 100.0, fee=120.0, tvl=1_000_000.0, active_bin_depth=300.0),
                 tick(1, 101.0, fee=120.0, tvl=1_000_000.0, active_bin_depth=300.0),
                 tick(2, 99.0, fee=120.0, tvl=1_000_000.0, active_bin_depth=300.0)]
        kwargs = dict(
            ticks=ticks, entry_ts_ms=0, entry_value_usd=400.0, side='two_sided',
            lower_price=95.0, upper_price=105.0, exit_ts_ms=2 * HOUR,
            cost_per_op_usd=0.0, width_bins=5,
        )
        default = simulate_position(**kwargs)
        explicit = simulate_position(**kwargs, shape='spot')
        self.assertEqual(json.dumps(default, sort_keys=True), json.dumps(explicit, sort_keys=True))

    def test_center_path_curve_beats_spot_beats_bid_ask(self):
        ticks = [tick(0, 100.0, fee=100.0, active_bin_depth=200.0),
                 tick(1, 100.0, fee=100.0, active_bin_depth=200.0)]
        common = dict(
            ticks=ticks, entry_ts_ms=0, entry_value_usd=500.0, side='two_sided',
            lower_price=90.0, upper_price=110.0, exit_ts_ms=HOUR,
            cost_per_op_usd=0.0, width_bins=5,
        )
        curve = simulate_position(**common, shape='curve')['fees_usd']
        spot = simulate_position(**common, shape='spot')['fees_usd']
        bid_ask = simulate_position(**common, shape='bid_ask')['fees_usd']
        self.assertGreater(curve, spot)
        self.assertGreater(spot, bid_ask)

    def test_edge_path_bid_ask_beats_spot_beats_curve(self):
        ticks = [tick(0, 90.0, fee=100.0, active_bin_depth=200.0),
                 tick(1, 90.0, fee=100.0, active_bin_depth=200.0)]
        common = dict(
            ticks=ticks, entry_ts_ms=0, entry_value_usd=500.0, side='two_sided',
            lower_price=90.0, upper_price=110.0, exit_ts_ms=HOUR,
            cost_per_op_usd=0.0, width_bins=5,
        )
        curve = simulate_position(**common, shape='curve')['fees_usd']
        spot = simulate_position(**common, shape='spot')['fees_usd']
        bid_ask = simulate_position(**common, shape='bid_ask')['fees_usd']
        self.assertGreater(bid_ask, spot)
        self.assertGreater(spot, curve)


if __name__ == "__main__":
    unittest.main()
