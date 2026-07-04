"""Tests for enter-path pool concentration and duplicate-shape gates."""
import unittest

import scripts.execution as ex


POLICY = {"max_pool_share_pct": 60, "duplicate_width_tolerance_pct": 20}


def derived_equity(usdc=800, base=2, price=100, positions=None):
    if positions is None:
        positions = [{"value_usd": 200}]
    return {
        "base_price_usd": price,
        "wallet": {"usdc_balance": usdc, "base_balance": base},
        "positions": positions,
    }


def pos(pool, value_usd, total_x="0", total_y="100", lower=None, upper=None):
    row = {"pool": pool, "value_usd": value_usd, "totalXAmount": total_x, "totalYAmount": total_y}
    if lower is not None:
        row["lowerBinId"] = lower
    if upper is not None:
        row["upperBinId"] = upper
    return row


class PoolConcentrationTests(unittest.TestCase):
    def test_blocks_when_share_after_exceeds_cap(self):
        book = [pos("P", 750)]
        with self.assertRaisesRegex(RuntimeError, "pool_concentration_cap_exceeded"):
            ex.check_pool_concentration(POLICY, book, "P", 250)

    def test_allows_empty_book(self):
        ex.check_pool_concentration(POLICY, [], "P", 250)

    def test_allows_different_pool_under_cap(self):
        book = [pos("P", 750)]
        ex.check_pool_concentration(POLICY, book, "Q", 250)

    def test_disabled_when_cap_at_least_100(self):
        book = [pos("P", 750)]
        ex.check_pool_concentration({"max_pool_share_pct": 100}, book, "P", 250)

    def test_allows_same_pool_when_book_below_minimum(self):
        book = [pos("P", 200)]
        ex.check_pool_concentration({"max_pool_share_pct": 60, "pool_concentration_min_book_usd": 500}, book, "P", 200)

    def test_blocks_same_pool_when_book_meets_minimum(self):
        book = [pos("P", 300), pos("Q", 200)]
        with self.assertRaisesRegex(RuntimeError, "pool_concentration_cap_exceeded"):
            ex.check_pool_concentration({"max_pool_share_pct": 60, "pool_concentration_min_book_usd": 500}, book, "P", 200)


class PositionEquityShareTests(unittest.TestCase):
    def test_blocks_position_over_equity_share_cap(self):
        with self.assertRaisesRegex(RuntimeError, "position_equity_share_exceeded"):
            ex.check_position_equity_share({"max_position_pct_of_equity": 40}, derived_equity(), 481)

    def test_allows_position_under_equity_share_cap(self):
        ex.check_position_equity_share({"max_position_pct_of_equity": 40}, derived_equity(), 479)

    def test_skips_when_cap_absent(self):
        ex.check_position_equity_share({}, {}, 10_000)

    def test_rejects_uncomputable_equity_when_cap_present(self):
        with self.assertRaisesRegex(RuntimeError, "equity_unavailable_for_cap"):
            ex.check_position_equity_share({"max_position_pct_of_equity": 40}, {"wallet": {"usdc_balance": 1}}, 1)


class DuplicateShapeTests(unittest.TestCase):
    def test_blocks_same_pool_side_and_width_within_tolerance(self):
        book = [pos("P", 100, total_x="0", total_y="100", lower=10, upper=19)]
        with self.assertRaisesRegex(RuntimeError, "duplicate_position_shape"):
            ex.check_duplicate_shape(POLICY, book, "P", "one_sided_quote", 10)

    def test_allows_different_pool(self):
        book = [pos("P", 100, total_x="0", total_y="100", lower=10, upper=19)]
        ex.check_duplicate_shape(POLICY, book, "Q", "one_sided_quote", 10)

    def test_allows_different_side(self):
        book = [pos("P", 100, total_x="100", total_y="0", lower=10, upper=19)]
        ex.check_duplicate_shape(POLICY, book, "P", "one_sided_quote", 10)

    def test_allows_width_outside_tolerance(self):
        book = [pos("P", 100, total_x="0", total_y="100", lower=10, upper=29)]
        ex.check_duplicate_shape(POLICY, book, "P", "one_sided_quote", 10)

    def test_skips_rows_with_missing_bin_ids(self):
        book = [pos("P", 100, total_x="0", total_y="100")]
        ex.check_duplicate_shape(POLICY, book, "P", "one_sided_quote", 10)

    def test_disabled_when_tolerance_zero(self):
        book = [pos("P", 100, total_x="0", total_y="100", lower=10, upper=19)]
        ex.check_duplicate_shape({"duplicate_width_tolerance_pct": 0}, book, "P", "one_sided_quote", 10)


if __name__ == "__main__":
    unittest.main()
