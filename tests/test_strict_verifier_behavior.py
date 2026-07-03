import contextlib
import io
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import scripts.execution as ex
import scripts.market_watch as mw
import scripts.trade_decision_gate as gate


class StrictVerifierBehaviorTests(unittest.TestCase):
    def test_plain_shell_public_env_load_without_private(self):
        with tempfile.TemporaryDirectory() as directory:
            env = Path(directory) / ".env"
            env.write_text("SOLANA_PUBLIC_KEY=PUB\nSOLANA_RPC_URL=RPC\nSOLANA_PRIVATE_KEY_BS58=SECRET\nJUPITER_API_KEY=SECRET2\n")
            old = dict(os.environ)
            try:
                for key in ("SOLANA_PUBLIC_KEY", "SOLANA_RPC_URL", "SOLANA_PRIVATE_KEY_BS58", "JUPITER_API_KEY"):
                    os.environ.pop(key, None)
                loaded = mw.load_env_file_allowlist(env)
                self.assertEqual(set(loaded), {"SOLANA_PUBLIC_KEY", "SOLANA_RPC_URL"})
                self.assertNotIn("SOLANA_PRIVATE_KEY_BS58", os.environ)
                self.assertNotIn("JUPITER_API_KEY", os.environ)
            finally:
                os.environ.clear()
                os.environ.update(old)

    def test_close_detected_across_failed_read_once(self):
        with tempfile.TemporaryDirectory() as directory:
            old_root = mw.ROOT
            mw.ROOT = Path(directory)
            try:
                (mw.ROOT / "state").mkdir()
                authoritative = [{"position": "X", "pool": "P", "out_of_range": False}]
                complete_absent = {
                    "meteora": {"ok": True, "data": []},
                    "rpc_wallet_public": {"ok": True, "data": {}},
                    "binance": {"ok": True, "data": {}},
                    "jupiter": {"ok": True, "data": {}},
                }
                incomplete = {**complete_absent, "meteora": {"ok": False, "error": "failed"}}
                self.assertFalse(mw.derive_packet(incomplete, authoritative)["closed_positions"])
                first = mw.derive_packet(complete_absent, authoritative)
                second = mw.derive_packet(complete_absent, authoritative)
                self.assertEqual([row["position"] for row in first["closed_positions"]], ["X"])
                self.assertEqual([row["position"] for row in second["closed_positions"]], ["X"])
                mw.mark_close_events_seen(first["close_event_ids"])
                third = mw.derive_packet(complete_absent, authoritative)
                self.assertEqual(third["closed_positions"], [])
            finally:
                mw.ROOT = old_root

    def test_malformed_pending_transactions_wakes_critical(self):
        with tempfile.TemporaryDirectory() as directory:
            old_root = mw.ROOT
            mw.ROOT = Path(directory)
            try:
                (mw.ROOT / "state").mkdir()
                (mw.ROOT / "state/pending_transactions.json").write_text("not-json")
                packet = {"sources": {}, "derived": {"market": {}, "positions": []}}
                policy = {"schema_version": 1, "enabled_conditions": ["pending_transaction"], "cooldown_seconds": 0, "pending_tx_wakes": True}
                result = mw.evaluate(packet, policy, {"max_data_age_seconds": 180})
                self.assertTrue(result["wakeAgent"])
                self.assertEqual(result["reasons"][0]["code"], "malformed_pending_transactions")
                self.assertEqual(result["reasons"][0]["severity"], "critical")
            finally:
                mw.ROOT = old_root

    def test_pending_safety_state_is_strict_and_policy_independent(self):
        cases = {"missing_file": None, "invalid_json": "not-json", "empty_file": "", "object_not_list": "{}"}
        for name, content in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                old_root = mw.ROOT
                mw.ROOT = Path(directory)
                try:
                    (mw.ROOT / "state").mkdir()
                    if content is not None:
                        (mw.ROOT / "state/pending_transactions.json").write_text(content)
                    packet = {"sources": {}, "derived": {"market": {}, "positions": []}}
                    policy = {"schema_version": 1, "enabled_conditions": [], "cooldown_seconds": 0, "pending_tx_wakes": False}
                    result = mw.evaluate(packet, policy, {"max_data_age_seconds": 180})
                    self.assertTrue(result["wakeAgent"])
                    self.assertEqual(result["reasons"][0]["code"], "malformed_pending_transactions")
                    self.assertEqual(result["reasons"][0]["severity"], "critical")
                finally:
                    mw.ROOT = old_root

    def test_evaluate_does_not_persist_cooldown_before_commit(self):
        with tempfile.TemporaryDirectory() as directory:
            old_root = mw.ROOT
            mw.ROOT = Path(directory)
            try:
                (mw.ROOT / "state").mkdir()
                packet = {"ts_ms": 1, "sources": {}, "derived": {"market": {"price_returns_bps": {"5m": 100}}, "positions": []}}
                policy = {"schema_version": 1, "enabled_conditions": ["material_price_move"], "cooldown_seconds": 1800, "material_price_move_bps_5m": 60}
                result = mw.evaluate(packet, policy, {"max_data_age_seconds": 180})
                self.assertTrue(result["wakeAgent"])
                self.assertFalse((mw.ROOT / "state/wake_cooldowns.json").exists())
            finally:
                mw.ROOT = old_root

    def test_collect_history_failure_does_not_persist_cooldown(self):
        with tempfile.TemporaryDirectory() as directory:
            old_root = mw.ROOT
            mw.ROOT = Path(directory)
            try:
                for name in ("config", "state", "history"):
                    (mw.ROOT / name).mkdir()
                (mw.ROOT / "config/wake_conditions.json").write_text(json.dumps({"schema_version": 1, "cooldown_seconds": 1800, "enabled_conditions": ["material_price_move"], "material_price_move_bps_5m": 60}))
                (mw.ROOT / "state/open_positions.json").write_text("[]")
                (mw.ROOT / "state/latest_market_packet.json").write_text("{}")
                with mock.patch.object(mw, "collect_binance", return_value={"price": 1, "price_returns_bps": {"5m": 100}}), mock.patch.object(mw, "collect_jupiter", return_value={"quote_sol_usdc": 1}), mock.patch.object(mw, "collect_rpc_wallet", return_value={"public_key_present": True}), mock.patch.object(mw, "collect_meteora", return_value=[]), mock.patch.object(mw, "append_jsonl", side_effect=RuntimeError("history failed")):
                    with self.assertRaisesRegex(RuntimeError, "history failed"):
                        mw.collect_once()
                self.assertFalse((mw.ROOT / "state/wake_cooldowns.json").exists())
            finally:
                mw.ROOT = old_root

    def test_invalid_policy_and_invalid_lkg_use_safe_defaults_and_wake(self):
        with tempfile.TemporaryDirectory() as directory:
            old_root = mw.ROOT
            mw.ROOT = Path(directory)
            try:
                (mw.ROOT / "config").mkdir()
                (mw.ROOT / "state").mkdir()
                (mw.ROOT / "config/wake_conditions.json").write_text(json.dumps({"schema_version": 1, "enabled_conditions": ["not_real"], "cooldown_seconds": 0}))
                (mw.ROOT / "state/wake_conditions.last_good.json").write_text(json.dumps({"schema_version": 1, "enabled_conditions": ["also_bad"], "cooldown_seconds": 0}))
                policy, error = mw.load_policy()
                self.assertIn("stale_or_disagreeing_data", policy["enabled_conditions"])
                self.assertIn("invalid_config_and_last_good", error)
                result = mw.evaluate({"policy_error": error, "sources": {}, "derived": {"market": {}, "positions": []}}, policy, {"max_data_age_seconds": 180})
                self.assertTrue(any(r["code"] == "wake_policy_invalid" for r in result["reasons"]))
            finally:
                mw.ROOT = old_root

    def test_failed_collection_preserves_authoritative_positions(self):
        with tempfile.TemporaryDirectory() as directory:
            old_root = mw.ROOT
            mw.ROOT = Path(directory)
            try:
                for name in ("config", "state", "history"):
                    (mw.ROOT / name).mkdir()
                (mw.ROOT / "config/wake_conditions.json").write_text(json.dumps({"schema_version": 1, "cooldown_seconds": 0, "enabled_conditions": ["stale_or_disagreeing_data"]}))
                old_positions = [{"position": "P", "pool": "POOL"}]
                (mw.ROOT / "state/open_positions.json").write_text(json.dumps(old_positions))
                (mw.ROOT / "state/latest_market_packet.json").write_text("{}")
                with mock.patch.object(mw, "collect_binance", return_value={"price": 1}), mock.patch.object(mw, "collect_jupiter", return_value={"quote_sol_usdc": 1}), mock.patch.object(mw, "collect_rpc_wallet", return_value={"public_key_present": True, "sol_balance": 1, "usdc_balance": 0}), mock.patch.object(mw, "collect_meteora", side_effect=RuntimeError("boom")):
                    mw.collect_once()
                self.assertEqual(json.loads((mw.ROOT / "state/open_positions.json").read_text()), old_positions)
                self.assertEqual(json.loads((mw.ROOT / "state/position_sync_status.json").read_text())["status"], "unknown_block_exposure_increase")
            finally:
                mw.ROOT = old_root

    def test_gate_main_stale_output(self):
        with tempfile.TemporaryDirectory() as directory:
            old_root = gate.ROOT
            gate.ROOT = Path(directory)
            try:
                (gate.ROOT / "state").mkdir()
                (gate.ROOT / "config").mkdir()
                (gate.ROOT / "config/trading_limits.json").write_text('{"max_data_age_seconds":1}')
                (gate.ROOT / "state/latest_market_packet.json").write_text('{"ts_ms":1}')
                (gate.ROOT / "state/latest_wake_evaluation.json").write_text('{"wakeAgent":false,"evaluated_at_ms":1,"packet_ts_ms":1}')
                buffer = io.StringIO()
                with contextlib.redirect_stdout(buffer):
                    gate.main()
                result = json.loads(buffer.getvalue())
                self.assertTrue(result["wakeAgent"])
                self.assertEqual(result["reasons"][0]["code"], "gate_stale_state")
            finally:
                gate.ROOT = old_root

    def gate_output(self, directory, packet, evaluation, limits='{"max_data_age_seconds":180}'):
        old_root = gate.ROOT
        gate.ROOT = Path(directory)
        try:
            (gate.ROOT / "state").mkdir(exist_ok=True)
            (gate.ROOT / "config").mkdir(exist_ok=True)
            (gate.ROOT / "config/trading_limits.json").write_text(limits)
            (gate.ROOT / "state/latest_market_packet.json").write_text(json.dumps(packet))
            (gate.ROOT / "state/latest_wake_evaluation.json").write_text(json.dumps(evaluation))
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                gate.main()
            return json.loads(buffer.getvalue())
        finally:
            gate.ROOT = old_root

    def test_gate_malformed_limits_wakes_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            now = int(time.time() * 1000)
            result = self.gate_output(directory, {"ts_ms": now}, {"wakeAgent": False, "evaluated_at_ms": now, "packet_ts_ms": now}, limits="not-json")
            self.assertTrue(result["wakeAgent"])
            self.assertEqual(result["reasons"][0]["code"], "gate_malformed_limits")

    def test_gate_semantically_invalid_limits_wake_without_crashing(self):
        invalid_limits = [
            {"max_data_age_seconds": "abc"},
            {"max_data_age_seconds": None},
            {"max_data_age_seconds": 0},
            {"max_data_age_seconds": -1},
        ]
        for limits in invalid_limits:
            with self.subTest(limits=limits), tempfile.TemporaryDirectory() as directory:
                now = int(time.time() * 1000)
                result = self.gate_output(directory, {"ts_ms": now}, {"wakeAgent": False, "evaluated_at_ms": now, "packet_ts_ms": now}, limits=json.dumps(limits))
                self.assertTrue(result["wakeAgent"])
                self.assertEqual(result["reasons"][0]["code"], "gate_malformed_limits")

    def test_gate_accepts_numeric_string_max_age(self):
        with tempfile.TemporaryDirectory() as directory:
            now = int(time.time() * 1000)
            result = self.gate_output(directory, {"ts_ms": now}, {"wakeAgent": False, "evaluated_at_ms": now, "packet_ts_ms": now}, limits=json.dumps({"max_data_age_seconds": "180"}))
            self.assertEqual(result, {"wakeAgent": False})

    def test_gate_rejects_future_dated_state(self):
        with tempfile.TemporaryDirectory() as directory:
            future = int(time.time() * 1000) + 120_000
            result = self.gate_output(directory, {"ts_ms": future}, {"wakeAgent": False, "evaluated_at_ms": future, "packet_ts_ms": future})
            self.assertTrue(result["wakeAgent"])
            self.assertEqual(result["reasons"][0]["code"], "gate_future_dated_state")

    def test_gate_requires_evaluation_packet_timestamp_match(self):
        with tempfile.TemporaryDirectory() as directory:
            now = int(time.time() * 1000)
            result = self.gate_output(directory, {"ts_ms": now}, {"wakeAgent": False, "evaluated_at_ms": now, "packet_ts_ms": now - 1})
            self.assertTrue(result["wakeAgent"])
            self.assertEqual(result["reasons"][0]["code"], "gate_incoherent_state")

    def test_dynamic_values_share_stable_cooldown_fingerprint(self):
        first = {"code": "material_price_move", "returns_bps": {"5m": 100}, "severity": "medium"}
        second = {"code": "material_price_move", "returns_bps": {"5m": 200}, "severity": "medium"}
        self.assertEqual(mw.fingerprint(first), mw.fingerprint(second))

    def test_persistent_oor_is_cooled_after_transition(self):
        with tempfile.TemporaryDirectory() as directory:
            old_root = mw.ROOT
            mw.ROOT = Path(directory)
            try:
                (mw.ROOT / "state").mkdir()
                (mw.ROOT / "state/pending_transactions.json").write_text("[]")
                policy = {"schema_version": 1, "enabled_conditions": ["position_range_risk"], "cooldown_seconds": 1800}
                packet = {"sources": {}, "derived": {"market": {}, "positions": [{"pool": "P", "position": "X", "out_of_range": True, "newly_out_of_range": True}]}}
                first = mw.evaluate(packet, policy, {"max_data_age_seconds": 180})
                mw.persist_cooldown_state(first.pop("_cooldown_state"))
                packet["derived"]["positions"][0]["newly_out_of_range"] = False
                second = mw.evaluate(packet, policy, {"max_data_age_seconds": 180})
                self.assertTrue(first["wakeAgent"])
                self.assertFalse(second["wakeAgent"])
                self.assertTrue(second["suppressed_by_cooldown"])
            finally:
                mw.ROOT = old_root

    def test_invalid_inputs(self):
        with self.assertRaisesRegex(RuntimeError, "invalid_raw_amount"):
            ex.nonneg_int("-1", "raw_amount", positive=True)
        with self.assertRaisesRegex(RuntimeError, "invalid_bps"):
            ex.valid_bps("5000", full_close=True)

    def test_jupiter_order_binding_is_strict(self):
        good = {"inputMint": "I", "outputMint": "O", "inAmount": "10", "outAmount": "9", "taker": "T", "transaction": "TX", "requestId": "R"}
        ex.validate_jupiter_order(good, "I", "O", 10, "T")
        with self.assertRaisesRegex(RuntimeError, "inputMint_mismatch"):
            ex.validate_jupiter_order({**good, "inputMint": "WRONG"}, "I", "O", 10, "T")
        with self.assertRaisesRegex(RuntimeError, "inAmount_mismatch"):
            ex.validate_jupiter_order({**good, "inAmount": "11"}, "I", "O", 10, "T")

    def test_errors_redact_urls(self):
        self.assertNotIn("secret-path", ex.safe_error("failed https://rpc.example/secret-path?key=x"))
        self.assertNotIn("secret-path", mw.safe_error("failed https://rpc.example/secret-path?key=x"))


class ExecutionStateTests(unittest.TestCase):
    def setUp(self):
        self.old_root = ex.ROOT
        self.old_env = dict(os.environ)
        self.temp = tempfile.TemporaryDirectory()
        ex.ROOT = Path(self.temp.name)
        for name in ("config", "state", "logs"):
            (ex.ROOT / name).mkdir()
        os.environ["SOLANA_PUBLIC_KEY"] = "PUB"
        now = int(time.time() * 1000)
        limits = {
            "max_usd_per_position": 250,
            "emergency_stop_path": "state/emergency_stop",
            "max_data_age_seconds": 180,
            "max_source_price_disagreement_bps": 75,
            "min_sol_fee_reserve": 0.01,
            "public_key_env_name": "SOLANA_PUBLIC_KEY",
        }
        packet = {
            "ts_ms": now,
            "derived": {
                "base_price_usd": 100,
                "price_source_disagreement_bps": 0,
                "pair_errors": [],
                "wallet": {"sol_balance": 1, "usdc_balance": 300, "base_balance": 2, "hype_balance": 2},
                "pools": [{"pool": "P", "pair_ok": True, "tokenX": {"mint": ex.BASE, "decimals": ex.BASE_DECIMALS}, "tokenY": {"mint": ex.USDC, "decimals": 6}}],
            },
        }
        (ex.ROOT / "config/trading_limits.json").write_text(json.dumps(limits))
        (ex.ROOT / "state/latest_market_packet.json").write_text(json.dumps(packet))
        (ex.ROOT / "state/open_positions.json").write_text("[]")
        (ex.ROOT / "state/pending_transactions.json").write_text("[]")
        (ex.ROOT / "state/position_sync_status.json").write_text('{"status":"synced"}')

    def tearDown(self):
        ex.ROOT = self.old_root
        os.environ.clear()
        os.environ.update(self.old_env)
        self.temp.cleanup()

    def test_malformed_pending_fails_closed(self):
        (ex.ROOT / "state/pending_transactions.json").write_text("not-json")
        with self.assertRaisesRegex(RuntimeError, "malformed_required_state"):
            ex.pending()
        with self.assertRaisesRegex(RuntimeError, "malformed_required_state"):
            ex.check_common("swap", 1)

    def test_executor_lock_rejects_overlap(self):
        first = ex.execution_lock()
        try:
            with self.assertRaisesRegex(RuntimeError, "another_execution"):
                ex.execution_lock()
        finally:
            first.close()

    def test_duplicate_swap_is_blocked_without_pool_or_position(self):
        record = {"idempotency_key": "I", "operation_key": "K", "action": "swap", "status": "unknown", "signatures": []}
        (ex.ROOT / "state/pending_transactions.json").write_text(json.dumps([record]))
        with self.assertRaisesRegex(RuntimeError, "duplicate_pending_transaction"):
            ex.check_common("swap", 1)

    def test_failed_simulation_intent_is_archived(self):
        payload = {"action": "swap", "side": "sol_to_usdc", "raw_amount": 1}
        intent_id = ex.make_intent("swap", payload, True)

        def fake_helper(_mode, _payload):
            ex.update_intent(intent_id, status="simulation_failed")
            return {"ok": True, "simulationOk": False, "submitted": False, "confirmed": False, "status": "simulation_failed"}

        with mock.patch.object(ex, "run_helper", side_effect=fake_helper):
            result = ex.execute_with_intent("jupiter", "swap", {**payload, "intentId": intent_id}, intent_id)
        self.assertFalse(result["submitted"])
        self.assertEqual(ex.pending(), [])
        events = [json.loads(line) for line in (ex.ROOT / "logs/executions.jsonl").read_text().splitlines()]
        self.assertTrue(any(event.get("record", {}).get("status") == "simulation_failed" for event in events))

    def test_two_transaction_partial_never_becomes_confirmed(self):
        record = {
            "idempotency_key": "I", "action": "enter", "status": "partial", "transaction_count": 2,
            "signatures": [{"index": 0, "signature": "S1", "status": "submitted"}],
        }
        (ex.ROOT / "state/pending_transactions.json").write_text(json.dumps([record]))
        status = {"err": None, "confirmationStatus": "confirmed"}
        with mock.patch.object(ex, "rpc_signature_status", return_value=status):
            rows = ex.reconcile_pending()
        self.assertEqual(rows[0]["status"], "partial")
        self.assertEqual(rows[0]["next_index"], 1)

    def test_rebalance_remove_confirmation_preserves_same_parent(self):
        record = {
            "idempotency_key": "PARENT", "action": "rebalance", "step": "remove", "status": "submitted",
            "transaction_count": 1, "signatures": [{"index": 0, "signature": "S", "status": "submitted"}],
            "intent": {"rebalance_add": {"pool": "P", "totalXAmount": "100000000", "totalYAmount": "10000000"}},
        }
        (ex.ROOT / "state/pending_transactions.json").write_text(json.dumps([record]))
        status = {"err": None, "confirmationStatus": "confirmed"}
        with mock.patch.object(ex, "rpc_signature_status", return_value=status):
            rows = ex.reconcile_pending()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["idempotency_key"], "PARENT")
        self.assertEqual(rows[0]["status"], "rebalance_add_ready")
        self.assertEqual(rows[0]["step"], "add")
        self.assertEqual(rows[0]["step_history"]["remove"]["signatures"][0]["signature"], "S")

    def test_rebalance_add_build_failure_keeps_parent_ready(self):
        record = {
            "idempotency_key": "PARENT", "action": "rebalance", "step": "add",
            "status": "rebalance_add_intent", "signatures": [],
        }
        (ex.ROOT / "state/pending_transactions.json").write_text(json.dumps([record]))
        with mock.patch.object(ex, "run_helper", side_effect=RuntimeError("build failed")):
            with self.assertRaisesRegex(RuntimeError, "build failed"):
                ex.execute_with_intent("dlmm", "rebalance_resume", {"intentId": "PARENT"}, "PARENT")
        kept = ex.pending()
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0]["status"], "rebalance_add_ready")
        self.assertEqual(kept[0]["step"], "add")

    def test_rebalance_resume_reuses_parent_and_checks_post_remove_sync(self):
        now = int(time.time() * 1000)
        packet = json.loads((ex.ROOT / "state/latest_market_packet.json").read_text())
        packet["ts_ms"] = now
        (ex.ROOT / "state/latest_market_packet.json").write_text(json.dumps(packet))
        record = {
            "idempotency_key": "PARENT", "operation_key": "K", "action": "rebalance", "pool": "P", "position": "OLD",
            "step": "add", "status": "rebalance_add_ready", "remove_confirmed_at_ms": now - 1,
            "signatures": [], "intent": {"rebalance_add": {"pool": "P", "totalXAmount": "100000000", "totalYAmount": "10000000", "minBinId": -2, "maxBinId": 2, "binRadius": 2, "strategyType": "SpotBalanced", "slippageBps": 100}},
        }
        (ex.ROOT / "state/pending_transactions.json").write_text(json.dumps([record]))
        payload = ex.prepare_rebalance_resume("PARENT", False)
        self.assertEqual(payload["intentId"], "PARENT")
        self.assertEqual(payload["action"], "rebalance_add")
        self.assertEqual(ex.pending()[0]["idempotency_key"], "PARENT")

    def test_sol_spend_must_preserve_fee_reserve(self):
        packet = json.loads((ex.ROOT / "state/latest_market_packet.json").read_text())
        packet["derived"]["wallet"]["sol_balance"] = 0.02
        (ex.ROOT / "state/latest_market_packet.json").write_text(json.dumps(packet))
        with self.assertRaisesRegex(RuntimeError, "fee_reserve"):
            ex.wallet_balance_check(15_000_000, ex.SOL)

    def test_future_dated_packet_rejected(self):
        packet = json.loads((ex.ROOT / "state/latest_market_packet.json").read_text())
        packet["ts_ms"] = int(time.time() * 1000) + 120_000
        (ex.ROOT / "state/latest_market_packet.json").write_text(json.dumps(packet))
        with self.assertRaisesRegex(RuntimeError, "future_dated_market_packet"):
            ex.assert_packet_fresh()

    def test_no_implicit_total_portfolio_cap(self):
        (ex.ROOT / "state/open_positions.json").write_text('[{"value_usd":240}]')
        ex.check_common("swap", 20, exposure_increase=True)

    def test_explicit_total_portfolio_cap_is_capped(self):
        limits = json.loads((ex.ROOT / "config/trading_limits.json").read_text())
        limits["max_total_exposure_usd"] = 250
        (ex.ROOT / "config/trading_limits.json").write_text(json.dumps(limits))
        (ex.ROOT / "state/open_positions.json").write_text('[{"value_usd":20}]')
        with self.assertRaisesRegex(RuntimeError, "max_total_exposure"):
            ex.check_common("swap", 240, exposure_increase=True)


if __name__ == "__main__":
    unittest.main()
