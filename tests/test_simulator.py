import json
import tempfile
import unittest
from pathlib import Path

from sim.simulator import simulate_position, ticks_from_features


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


if __name__ == "__main__":
    unittest.main()
