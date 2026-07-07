"""Tests for scripts/paper_book.py."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import scripts.paper_book as pb

HOUR_MS = pb.HOUR_MS
DAY_MS = pb.DAY_MS


def qualified_row(pool, **overrides):
    row = {
        "mint": f"mint_{pool}",
        "symbol": "TOK",
        "mcap": 5_000_000,
        "pool": pool,
        "bin_step": 50,
        "base_fee_pct": 0.5,
        "tvl_usd": 1_000_000,
        "fees_24h": 20_000,
        "projected_fee_tvl_pct_day": 2.0,
        "acceleration": True,
        "price_impact_bps": 5,
        "safety_report_hash": "hash",
        "windows_partial": False,
    }
    row.update(overrides)
    return row


def watchlist(qualified, generated_at_ms=1_000_000):
    return {"generated_at_ms": generated_at_ms, "funnel": {}, "qualified": qualified, "held_pool_review": []}


def pool_api(current_proj=1.2, liquidity=1_000_000):
    # real datapi shape: tvl + fees keyed "24h"; 24h window yields projected = fees/tvl*100
    fees_24h = current_proj * liquidity / 100.0
    return {
        "tvl": liquidity,
        "fees": {"24h": fees_24h},
    }


class PaperBookTests(unittest.TestCase):
    def setUp(self):
        self.old_root = pb.ROOT
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        pb.ROOT = self.root
        (self.root / "research").mkdir()
        (self.root / "config").mkdir()
        self.watchlist_path = self.root / "research/midcap_watchlist.json"
        self.book_path = self.root / "research/paper_book.jsonl"
        self.summary_path = self.root / "research/paper_summary.json"
        self.config_path = self.root / "config/midcap_scan.json"
        self.config_path.write_text(json.dumps({"exit_fee_tvl_pct_day": 1.0}))

    def tearDown(self):
        pb.ROOT = self.old_root
        self.temp.cleanup()

    def run_book(self, now_ms, fetcher=None):
        with mock.patch("builtins.print") as printed:
            result = pb.run_once(
                now_ms=now_ms,
                watchlist_path=self.watchlist_path,
                book_path=self.book_path,
                summary_path=self.summary_path,
                config_path=self.config_path,
                pool_fetcher=fetcher,
            )
        stdout = printed.call_args[0][0]
        self.assertEqual(json.loads(stdout), result)
        return result

    def book_rows(self):
        if not self.book_path.exists():
            return []
        return [json.loads(line) for line in self.book_path.read_text().splitlines() if line.strip()]

    def test_open_appends_and_is_idempotent(self):
        self.watchlist_path.write_text(json.dumps(watchlist([qualified_row("pool_a")])))
        first = self.run_book(now_ms=1_000_000)
        rows = self.book_rows()
        self.assertEqual(first["opened"], 1)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["kind"], "open")
        self.assertEqual(rows[0]["pool"], "pool_a")
        self.assertEqual(rows[0]["size_usd"], 150)
        self.assertEqual(rows[0]["entry_projected_fee_tvl_pct_day"], 2.0)
        for field in pb.QUALIFIED_FIELDS:
            self.assertIn(field, rows[0])

        second = self.run_book(now_ms=1_000_000 + HOUR_MS)
        self.assertEqual(second["opened"], 0)
        self.assertEqual(len(self.book_rows()), 1)

    def test_open_skips_beyond_max_twenty(self):
        qualified = [qualified_row(f"pool_{i:02d}") for i in range(21)]
        self.watchlist_path.write_text(json.dumps(watchlist(qualified)))
        result = self.run_book(now_ms=2_000_000)
        self.assertEqual(result["opened"], 20)
        self.assertEqual(result["skipped_max"], 1)
        self.assertEqual(len([row for row in self.book_rows() if row["kind"] == "open"]), 20)

    def test_grade_24h_idempotent_and_math(self):
        opened_ms = 10_000_000
        self.book_path.write_text(
            json.dumps(
                {
                    "kind": "open",
                    "ts_ms": opened_ms,
                    "mint": "mint_pool_a",
                    "symbol": "TOK",
                    "mcap": 5_000_000,
                    "pool": "pool_a",
                    "bin_step": 50,
                    "base_fee_pct": 0.5,
                    "tvl_usd": 1_000_000,
                    "fees_24h": 20_000,
                    "size_usd": 150,
                    "entry_projected_fee_tvl_pct_day": 2.0,
                },
                sort_keys=True,
                separators=(",", ":"),
            )
            + "\n"
        )
        self.watchlist_path.write_text(json.dumps(watchlist([])))
        fetcher = lambda _pool: pool_api(current_proj=1.2)
        now_ms = opened_ms + 25 * HOUR_MS
        first = self.run_book(now_ms=now_ms, fetcher=fetcher)
        self.assertEqual(first["graded_24h"], 1)
        grades = [row for row in self.book_rows() if row["kind"] == "grade"]
        self.assertEqual(len(grades), 1)
        self.assertEqual(grades[0]["horizon_h"], 24)
        self.assertAlmostEqual(grades[0]["current_projected_fee_tvl_pct_day"], 1.2)
        self.assertTrue(grades[0]["still_above_exit_bar"])
        self.assertAlmostEqual(grades[0]["paper_fees_usd_est"], 2.4)

        second = self.run_book(now_ms=now_ms + HOUR_MS, fetcher=fetcher)
        self.assertEqual(second["graded_24h"], 0)
        self.assertEqual(len([row for row in self.book_rows() if row["kind"] == "grade"]), 1)

    def test_grade_72h_horizon(self):
        opened_ms = 20_000_000
        self.book_path.write_text(
            json.dumps(
                {
                    "kind": "open",
                    "ts_ms": opened_ms,
                    "pool": "pool_b",
                    "size_usd": 150,
                    "entry_projected_fee_tvl_pct_day": 2.0,
                },
                sort_keys=True,
                separators=(",", ":"),
            )
            + "\n"
        )
        self.watchlist_path.write_text(json.dumps(watchlist([])))
        now_ms = opened_ms + 73 * HOUR_MS
        result = self.run_book(now_ms=now_ms, fetcher=lambda _pool: pool_api(current_proj=0.8))
        self.assertEqual(result["graded_24h"], 1)
        self.assertEqual(result["graded_72h"], 1)
        horizons = sorted(row["horizon_h"] for row in self.book_rows() if row["kind"] == "grade")
        self.assertEqual(horizons, [24, 72])

    def test_precision_excludes_error_rows(self):
        opened_ms = 30_000_000
        lines = []
        projections = [2.0, 2.0, 2.0, 0.5, 2.0]
        for idx, proj in enumerate(projections):
            pool = f"pool_{idx}"
            lines.append(
                json.dumps(
                    {
                        "kind": "open",
                        "ts_ms": opened_ms,
                        "pool": pool,
                        "size_usd": 150,
                        "entry_projected_fee_tvl_pct_day": 2.0,
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                )
            )
        self.book_path.write_text("\n".join(lines) + "\n")
        self.watchlist_path.write_text(json.dumps(watchlist([])))

        def fetcher(pool):
            if pool == "pool_4":
                raise RuntimeError("network down")
            return pool_api(current_proj=projections[int(pool.split("_")[1])])

        now_ms = opened_ms + 25 * HOUR_MS
        self.run_book(now_ms=now_ms, fetcher=fetcher)
        summary = json.loads(self.summary_path.read_text())
        self.assertEqual(summary["graded_24h"], 5)
        self.assertAlmostEqual(summary["precision_24h"], 0.75)
        error_rows = [row for row in self.book_rows() if row.get("error") == "pool_fetch_failed"]
        self.assertEqual(len(error_rows), 1)
        self.assertIsNone(error_rows[0]["still_above_exit_bar"])

    def test_fetch_failure_records_error_and_continues(self):
        opened_ms = 40_000_000
        self.book_path.write_text(
            json.dumps(
                {
                    "kind": "open",
                    "ts_ms": opened_ms,
                    "pool": "pool_fail",
                    "size_usd": 150,
                    "entry_projected_fee_tvl_pct_day": 2.0,
                },
                sort_keys=True,
                separators=(",", ":"),
            )
            + "\n"
        )
        self.watchlist_path.write_text(json.dumps(watchlist([])))
        result = self.run_book(
            now_ms=opened_ms + 25 * HOUR_MS,
            fetcher=lambda _pool: (_ for _ in ()).throw(RuntimeError("boom")),
        )
        self.assertEqual(result["grade_errors"], 1)
        grade = [row for row in self.book_rows() if row["kind"] == "grade"][0]
        self.assertEqual(grade["error"], "pool_fetch_failed")
        self.assertIsNone(grade["still_above_exit_bar"])
        summary = json.loads(self.summary_path.read_text())
        self.assertIsNone(summary["precision_24h"])

    def test_no_watchlist_exits_cleanly(self):
        with mock.patch("builtins.print") as printed:
            result = pb.run_once(
                now_ms=1,
                watchlist_path=self.watchlist_path,
                book_path=self.book_path,
                summary_path=self.summary_path,
                config_path=self.config_path,
            )
        self.assertEqual(result, {"ok": True, "reason": "no_watchlist"})
        self.assertEqual(json.loads(printed.call_args[0][0]), result)
        self.assertFalse(self.book_path.exists())
        self.assertFalse(self.summary_path.exists())

    def test_summary_atomic_sort_keys_fixture(self):
        opened_ms = 50_000_000
        self.book_path.write_text(
            json.dumps(
                {
                    "kind": "open",
                    "ts_ms": opened_ms,
                    "pool": "pool_sum",
                    "size_usd": 150,
                    "entry_projected_fee_tvl_pct_day": 2.0,
                },
                sort_keys=True,
                separators=(",", ":"),
            )
            + "\n"
        )
        self.watchlist_path.write_text(json.dumps(watchlist([])))
        now_ms = 51_000_000
        self.run_book(now_ms=now_ms, fetcher=lambda _pool: pool_api(current_proj=1.2))
        expected = {
            "avg_paper_fees_usd_24h": None,
            "generated_at_ms": now_ms,
            "graded_24h": 0,
            "graded_72h": 0,
            "open_count": 1,
            "precision_24h": None,
            "precision_72h": None,
        }
        self.assertFalse((self.root / "research/paper_summary.json.tmp").exists())
        self.assertEqual(self.summary_path.read_text(), json.dumps(expected, sort_keys=True, indent=1) + "\n")

        self.run_book(now_ms=opened_ms + 25 * HOUR_MS, fetcher=lambda _pool: pool_api(current_proj=1.2))
        expected_graded = {
            "avg_paper_fees_usd_24h": 2.4,
            "generated_at_ms": opened_ms + 25 * HOUR_MS,
            "graded_24h": 1,
            "graded_72h": 0,
            "open_count": 1,
            "precision_24h": 1.0,
            "precision_72h": None,
        }
        self.assertEqual(self.summary_path.read_text(), json.dumps(expected_graded, sort_keys=True, indent=1) + "\n")

    def test_pool_projection_matches_scanner_windows(self):
        pool = {
            "tvl": 1_000_000,
            "fees": {
                "30m": 400,
                "1h": 900,
                "4h": 3000,
                "12h": 10000,
                "24h": 20000,
            },
        }
        # 4h window is tightest: 3000/1e6 * (24/4) * 100 = 1.8
        self.assertAlmostEqual(pb.pool_projection(pool), 1.8)

    def test_iter_jsonl_streams_without_loading_whole_file(self):
        self.book_path.write_text("".join(json.dumps({"kind": "open", "ts_ms": i, "pool": f"p{i}"}) + "\n" for i in range(50)))
        with mock.patch.object(Path, "read_text", side_effect=AssertionError("whole file load forbidden")):
            rows = list(pb.iter_jsonl(self.book_path))
        self.assertEqual(len(rows), 50)


if __name__ == "__main__":
    unittest.main()
