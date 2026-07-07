import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import scripts.income_sweep as sweep


NOW = 1_000_000_000


def completed(stdout='{"ok":true,"intentId":"intent"}', returncode=0, stderr=""):
    return subprocess.CompletedProcess([], returncode, stdout=stdout, stderr=stderr)


class Runner:
    def __init__(self, responses=None):
        self.calls = []
        self.responses = list(responses or [])

    def __call__(self, args, **kwargs):
        self.calls.append((args, kwargs))
        if self.responses:
            response = self.responses.pop(0)
            if isinstance(response, Exception):
                raise response
            return response
        return completed()


class IncomeSweepTests(unittest.TestCase):
    def run_with(self, positions, limits=None, state=None, pending=None, runner=None, ledger_rows=None, dry_run=False):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        root = Path(td.name)
        (root / "state").mkdir()
        (root / "config").mkdir()
        (root / "history").mkdir()
        (root / "state/open_positions.json").write_text(json.dumps(positions))
        (root / "config/trading_limits.json").write_text(json.dumps(limits if limits is not None else {"allow_submit": True}))
        if state is not None:
            (root / "state/income_sweep_state.json").write_text(json.dumps(state))
        if pending is not None:
            (root / "state/pending_transactions.json").write_text(json.dumps(pending))
        if ledger_rows:
            (root / "history/income_ledger.jsonl").write_text(
                "".join(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n" for row in ledger_rows)
            )
        runner = runner or Runner()
        result = sweep.sweep(root=root, runner=runner, dry_run=dry_run, now_ms=NOW)
        return root, runner, result

    def pos(self, position, claimable, value=100.0, fee_x=0.0, fee_y=0.0):
        return {
            "pool": "POOL",
            "position": position,
            "claimable_fee_usd": claimable,
            "feeX_ui": fee_x,
            "feeY_ui": fee_y,
            "value_usd": value,
            "tokenXDecimals": 9,
        }

    def ledger_rows(self, root):
        path = root / "history/income_ledger.jsonl"
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]

    def test_eligibility_thresholds_and_batch_dust(self):
        root, runner, result = self.run_with([self.pos("LOW", 2.0, value=100.0)])
        self.assertEqual(runner.calls, [])
        self.assertEqual(result["claimed"], 0)

        _, runner, result = self.run_with([self.pos("PCT", 2.0, value=20.0)])
        self.assertEqual(len(runner.calls), 1)
        self.assertEqual(result["claimed"], 1)

        _, runner, result = self.run_with([
            self.pos("BIG", 3.0),
            self.pos("DUST", 0.25),
            self.pos("TOO_SMALL", 0.24),
        ])
        claimed_positions = [call[0][6] for call in runner.calls if call[0][2] == "claim_fees"]
        self.assertEqual(claimed_positions, ["BIG", "DUST"])
        self.assertEqual(result["claimed"], 2)

    def test_idempotency_skips_recent_but_allows_after_window(self):
        recent = {"last_claimed_ms": {"POS": NOW - 10 * 60 * 1000}}
        _, runner, result = self.run_with([self.pos("POS", 4.0)], state=recent)
        self.assertEqual(runner.calls, [])
        self.assertEqual(result["skipped"], [{"position": "POS", "reason": "recent_claim_attempt"}])

        old = {"last_claimed_ms": {"POS": NOW - 25 * 60 * 1000}}
        _, runner, result = self.run_with([self.pos("POS", 4.0)], state=old)
        self.assertEqual(len(runner.calls), 1)
        self.assertEqual(result["claimed"], 1)

    def test_pending_transaction_for_same_position_skips(self):
        pending = [{"action": "claim_fees", "position": "POS", "status": "submitted"}]
        _, runner, result = self.run_with([self.pos("POS", 4.0)], pending=pending)
        self.assertEqual(runner.calls, [])
        self.assertEqual(result["skipped"], [{"position": "POS", "reason": "pending_claim"}])

    def test_failed_claim_does_not_block_other_claim_and_notifies(self):
        runner = Runner([completed('{"ok":false}', returncode=1, stderr="bad"), completed('{"ok":true,"intentId":"ok2"}'), completed()])
        root, runner, result = self.run_with([self.pos("BAD", 4.0), self.pos("GOOD", 4.0)], runner=runner)
        claim_calls = [call for call in runner.calls if call[0][2] == "claim_fees"]
        notify_calls = [call for call in runner.calls if call[0][1] == "scripts/notify.py"]
        self.assertEqual(len(claim_calls), 2)
        self.assertEqual(len(notify_calls), 1)
        self.assertEqual(result["claimed"], 1)
        self.assertEqual(result["failures"][0]["position"], "BAD")
        row = self.ledger_rows(root)[-1]
        self.assertEqual(row["positions"], [{"claimable_usd": 4.0, "position": "GOOD"}])

    def test_ledger_running_total_and_swap_below_one_dollar(self):
        root, runner, result = self.run_with(
            [self.pos("POS", 3.0, fee_x=0.01, fee_y=2.5)],
            ledger_rows=[{"running_total_usd": 10.0}],
        )
        self.assertEqual(len(runner.calls), 1)
        row = self.ledger_rows(root)[-1]
        self.assertEqual(row["claimed_usd"], 3.0)
        self.assertEqual(row["running_total_usd"], 13.0)
        self.assertEqual(row["swapped_usd"], 0)
        self.assertEqual(row["swap_skipped_reason"], "hype_fee_usd_below_1")
        self.assertEqual(result["ledger_row"]["running_total_usd"], 13.0)

    def test_swap_uses_token_x_decimals_for_raw_amount(self):
        runner = Runner([completed('{"ok":true,"intentId":"claim"}'), completed('{"ok":true,"intentId":"swap"}')])
        _, runner, result = self.run_with([{
            "pool": "POOL",
            "position": "POS",
            "claimable_fee_usd": 3.0,
            "feeX_ui": 1.234567,
            "feeY_ui": 0.0,
            "value_usd": 100.0,
            "tokenXDecimals": 6,
        }], runner=runner)
        swap_call = [call for call in runner.calls if call[0][2] == "swap"][0][0]
        self.assertEqual(swap_call[6], "1234567")
        self.assertEqual(result["swapped_usd"], 3.0)

    def test_allow_submit_false_and_dry_run_do_not_call_runner_or_write_ledger(self):
        root, runner, result = self.run_with([self.pos("POS", 4.0)], limits={"allow_submit": False})
        self.assertEqual(runner.calls, [])
        self.assertFalse((root / "history/income_ledger.jsonl").exists())
        self.assertTrue(result["dry_run"])

        root, runner, result = self.run_with([self.pos("POS", 4.0)], dry_run=True)
        self.assertEqual(runner.calls, [])
        self.assertFalse((root / "history/income_ledger.jsonl").exists())
        self.assertTrue(result["dry_run"])

    def test_unreadable_open_positions_returns_ok_false_without_ledger(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        root = Path(td.name)
        (root / "state").mkdir()
        (root / "config").mkdir()
        (root / "history").mkdir()
        (root / "state/open_positions.json").write_text("not-json")
        (root / "config/trading_limits.json").write_text('{"allow_submit":true}')
        result = sweep.sweep(root=root, runner=Runner(), now_ms=NOW)
        self.assertFalse(result["ok"])
        self.assertIn("unreadable_open_positions.json", result["reason"])
        self.assertFalse((root / "history/income_ledger.jsonl").exists())


    def test_no_eligible_positions_appends_no_ledger_row(self):
        runner = Runner()
        root, runner, result = self.run_with([self.pos("A", 0.05)], runner=runner)
        self.assertTrue(result["ok"])
        self.assertEqual(result["claimed"], 0)
        self.assertEqual(self.ledger_rows(root), [])
        self.assertEqual([call for call in runner.calls if "claim_fees" in call[0]], [])


    def test_idempotency_state_persisted_before_each_claim_subprocess(self):
        observed = []

        class StateInspectingRunner(Runner):
            def __call__(inner, args, **kwargs):
                if "claim_fees" in args:
                    position = args[args.index("--position") + 1]
                    state_file = inner.root / "state/income_sweep_state.json"
                    stamped = {}
                    if state_file.exists():
                        stamped = json.loads(state_file.read_text()).get("last_claimed_ms", {})
                    observed.append((position, position in stamped))
                return super().__call__(args, **kwargs)

        runner = StateInspectingRunner()
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        root = Path(td.name)
        (root / "state").mkdir()
        (root / "config").mkdir()
        (root / "history").mkdir()
        (root / "state/open_positions.json").write_text(json.dumps([self.pos("A", 5.0), self.pos("B", 5.0)]))
        (root / "config/trading_limits.json").write_text(json.dumps({"allow_submit": True}))
        runner.root = root
        sweep.sweep(root=root, runner=runner, now_ms=NOW)
        self.assertEqual(observed, [("A", True), ("B", True)])


if __name__ == "__main__":
    unittest.main()
