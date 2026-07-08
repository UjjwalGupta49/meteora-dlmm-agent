"""Hermetic tests for the deterministic token-safety gate."""
import json
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import scripts.execution as ex
import scripts.token_safety as ts

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "token_safety"
MINT = "TestMint1111111111111111111111111111111"
NOW_MS = int(datetime(2026, 1, 15, 12, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)


def load_fixture(name):
    return json.loads((FIXTURES / name).read_text())


def http_from_fixtures(jupiter_name, rugcheck_name):
    jupiter = load_fixture(jupiter_name)
    rugcheck = load_fixture(rugcheck_name)

    def http(url):
        if "jup.ag/tokens/v2/search" in url:
            return jupiter
        if "rugcheck.xyz" in url:
            return rugcheck
        raise RuntimeError(f"unexpected_url:{url}")

    return http


def patch_jupiter(jupiter_payload, rugcheck_name="rugcheck_pass.json"):
    rugcheck = load_fixture(rugcheck_name)

    def http(url):
        if "jup.ag/tokens/v2/search" in url:
            return jupiter_payload
        if "rugcheck.xyz" in url:
            return rugcheck
        raise RuntimeError(f"unexpected_url:{url}")

    return http


def patch_jupiter_and_rugcheck(jupiter_payload, rugcheck_payload):
    def http(url):
        if "jup.ag/tokens/v2/search" in url:
            return jupiter_payload
        if "rugcheck.xyz" in url:
            return rugcheck_payload
        raise RuntimeError(f"unexpected_url:{url}")

    return http


def mint_account(owner="TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", extensions=None, mint_authority=None, freeze_authority=None):
    info = {
        "mintAuthority": mint_authority,
        "freezeAuthority": freeze_authority,
    }
    if extensions is not None:
        info["extensions"] = [{"extension": name} for name in extensions]
    return {
        "owner": owner,
        "data": {
            "parsed": {
                "type": "mint",
                "info": info,
            }
        },
    }


def rpc_with_account(account, expected_url=ts.DEFAULT_RPC_URL):
    calls = []

    def rpc_post(url, payload):
        calls.append((url, payload))
        if url != expected_url:
            raise AssertionError(f"unexpected_rpc_url:{url}")
        if payload.get("method") != "getAccountInfo":
            raise AssertionError(f"unexpected_rpc_method:{payload.get('method')}")
        if payload.get("params", [None])[0] != MINT:
            raise AssertionError(f"unexpected_rpc_mint:{payload.get('params')}")
        return {"jsonrpc": "2.0", "result": {"value": account}, "id": payload.get("id")}

    rpc_post.calls = calls
    return rpc_post


def rpc_failure(url, payload):
    raise OSError("rpc down")


def clean_rpc():
    """Healthy classic-SPL mint with revoked authorities (the common case)."""
    return rpc_with_account(mint_account(mint_authority=None, freeze_authority=None))


class TokenSafetyGateTests(unittest.TestCase):
    def setUp(self):
        self.old_root = ts.ROOT
        self.td = tempfile.TemporaryDirectory()
        ts.ROOT = Path(self.td.name)
        (ts.ROOT / "state").mkdir()
        (ts.ROOT / "config").mkdir()

    def tearDown(self):
        ts.ROOT = self.old_root
        self.td.cleanup()

    def test_all_pass_stable_report_hash(self):
        http = http_from_fixtures("jupiter_pass.json", "rugcheck_pass.json")
        first = ts.evaluate_token(MINT, http=http, rpc_post=clean_rpc(), now_ms=NOW_MS, config={"force": True})
        second = ts.evaluate_token(MINT, http=http, rpc_post=clean_rpc(), now_ms=NOW_MS, config={"force": True})
        self.assertTrue(first["passed"])
        self.assertEqual(first["reasons"], [])
        self.assertTrue(second["passed"])
        self.assertEqual(first["report_hash"], second["report_hash"])

    def test_mint_authority_enabled_fails(self):
        http = http_from_fixtures("jupiter_fail_authority.json", "rugcheck_pass.json")
        verdict = ts.evaluate_token(MINT, http=http, rpc_post=clean_rpc(), now_ms=NOW_MS, config={"force": True})
        self.assertFalse(verdict["passed"])
        self.assertIn("mint_authority_enabled", verdict["reasons"])

    def test_missing_audit_object_fails_closed(self):
        rows = load_fixture("jupiter_pass.json")
        rows[0] = {k: v for k, v in rows[0].items() if k != "audit"}
        http = patch_jupiter(rows, "rugcheck_pass.json")
        verdict = ts.evaluate_token(MINT, http=http, rpc_post=rpc_failure, now_ms=NOW_MS, config={"force": True})
        self.assertFalse(verdict["passed"])
        self.assertIn("mint_authority_unknown", verdict["reasons"])
        self.assertIn("freeze_authority_unknown", verdict["reasons"])
        self.assertIn("top_holders_pct_unknown", verdict["reasons"])

    def test_top_holders_threshold(self):
        rows = load_fixture("jupiter_pass.json")
        rows[0]["audit"]["topHoldersPercentage"] = 91
        http = patch_jupiter(rows, "rugcheck_pass.json")
        verdict = ts.evaluate_token(MINT, http=http, rpc_post=clean_rpc(), now_ms=NOW_MS, config={"force": True})
        self.assertFalse(verdict["passed"])
        self.assertIn("top_holders_pct_exceeded", verdict["reasons"])

        rows[0]["audit"]["topHoldersPercentage"] = 90
        http = patch_jupiter(rows, "rugcheck_pass.json")
        verdict = ts.evaluate_token(MINT, http=http, rpc_post=clean_rpc(), now_ms=NOW_MS, config={"force": True})
        self.assertTrue(verdict["passed"])

    def test_token_age_threshold(self):
        rows = load_fixture("jupiter_pass.json")
        young_ms = NOW_MS - int(23 * 3_600_000)
        rows[0]["firstPool"]["createdAt"] = datetime.fromtimestamp(young_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        http = patch_jupiter(rows, "rugcheck_pass.json")
        verdict = ts.evaluate_token(MINT, http=http, rpc_post=clean_rpc(), now_ms=NOW_MS, config={"force": True})
        self.assertFalse(verdict["passed"])
        self.assertIn("token_too_young", verdict["reasons"])

        old_ms = NOW_MS - int(25 * 3_600_000)
        rows[0]["firstPool"]["createdAt"] = datetime.fromtimestamp(old_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        http = patch_jupiter(rows, "rugcheck_pass.json")
        verdict = ts.evaluate_token(MINT, http=http, rpc_post=clean_rpc(), now_ms=NOW_MS, config={"force": True})
        self.assertTrue(verdict["passed"])

    def test_token_2022_allowlisted_extensions_and_null_authorities_pass(self):
        rows = load_fixture("jupiter_pass.json")
        rows[0]["audit"] = {"topHoldersPercentage": 18.4}
        rugcheck = {
            "score_normalised": 50,
            "tokenProgram": ts.TOKEN_2022_PROGRAM,
            "risks": [],
        }
        rpc_url = "https://rpc.example"
        rpc_post = rpc_with_account(
            mint_account(
                owner=ts.TOKEN_2022_PROGRAM,
                extensions=["metadataPointer", "tokenMetadata"],
                mint_authority=None,
                freeze_authority=None,
            ),
            expected_url=rpc_url,
        )
        verdict = ts.evaluate_token(
            MINT,
            http=patch_jupiter_and_rugcheck(rows, rugcheck),
            rpc_post=rpc_post,
            now_ms=NOW_MS,
            config={"force": True, "rpc_url": rpc_url},
        )
        self.assertTrue(verdict["passed"])
        self.assertEqual(verdict["reasons"], [])
        self.assertEqual(verdict["report"]["token_program"], ts.TOKEN_2022_PROGRAM)
        self.assertEqual(verdict["report"]["extensions"], ["metadataPointer", "tokenMetadata"])
        self.assertEqual(verdict["report"]["authority_source"], "onchain")
        self.assertEqual(len(rpc_post.calls), 1)

    def test_token_2022_permanent_delegate_rejected(self):
        rows = load_fixture("jupiter_pass.json")
        rugcheck = {"score_normalised": 50, "tokenProgram": ts.TOKEN_2022_PROGRAM, "risks": []}
        rpc_post = rpc_with_account(
            mint_account(
                owner=ts.TOKEN_2022_PROGRAM,
                extensions=["metadataPointer", "permanentDelegate"],
                mint_authority=None,
                freeze_authority=None,
            )
        )
        verdict = ts.evaluate_token(
            MINT,
            http=patch_jupiter_and_rugcheck(rows, rugcheck),
            rpc_post=rpc_post,
            now_ms=NOW_MS,
            config={"force": True},
        )
        self.assertFalse(verdict["passed"])
        self.assertIn("token_2022_extension_permanentDelegate", verdict["reasons"])

    def test_token_2022_transfer_fee_config_rejected(self):
        rows = load_fixture("jupiter_pass.json")
        rugcheck = {"score_normalised": 50, "tokenProgram": ts.TOKEN_2022_PROGRAM, "risks": []}
        rpc_post = rpc_with_account(
            mint_account(
                owner=ts.TOKEN_2022_PROGRAM,
                extensions=["transferFeeConfig", "metadataPointer"],
                mint_authority=None,
                freeze_authority=None,
            )
        )
        verdict = ts.evaluate_token(
            MINT,
            http=patch_jupiter_and_rugcheck(rows, rugcheck),
            rpc_post=rpc_post,
            now_ms=NOW_MS,
            config={"force": True},
        )
        self.assertFalse(verdict["passed"])
        self.assertIn("token_2022_extension_transferFeeConfig", verdict["reasons"])

    def test_token_2022_rpc_failure_is_unverifiable(self):
        rows = load_fixture("jupiter_pass.json")
        rugcheck = {"score_normalised": 50, "tokenProgram": ts.TOKEN_2022_PROGRAM, "risks": []}
        verdict = ts.evaluate_token(
            MINT,
            http=patch_jupiter_and_rugcheck(rows, rugcheck),
            rpc_post=rpc_failure,
            now_ms=NOW_MS,
            config={"force": True},
        )
        self.assertFalse(verdict["passed"])
        self.assertIn("mint_state_unverifiable", verdict["reasons"])

    def test_classic_spl_missing_jupiter_authorities_uses_onchain_fallback(self):
        rows = load_fixture("jupiter_pass.json")
        rows[0]["audit"] = {"topHoldersPercentage": 18.4}
        rpc_post = rpc_with_account(mint_account(mint_authority=None, freeze_authority=None))
        verdict = ts.evaluate_token(
            MINT,
            http=patch_jupiter(rows, "rugcheck_pass.json"),
            rpc_post=rpc_post,
            now_ms=NOW_MS,
            config={"force": True},
        )
        self.assertTrue(verdict["passed"])
        self.assertNotIn("mint_authority_unknown", verdict["reasons"])
        self.assertNotIn("freeze_authority_unknown", verdict["reasons"])
        self.assertEqual(verdict["report"]["authority_source"], "onchain")

    def test_classic_spl_present_jupiter_authorities_take_precedence(self):
        rows = load_fixture("jupiter_pass.json")
        rpc_post = rpc_with_account(mint_account(mint_authority="LiveMintAuthority", freeze_authority=None))
        verdict = ts.evaluate_token(
            MINT,
            http=patch_jupiter(rows, "rugcheck_pass.json"),
            rpc_post=rpc_post,
            now_ms=NOW_MS,
            config={"force": True},
        )
        self.assertTrue(verdict["passed"])
        self.assertEqual(verdict["reasons"], [])
        self.assertEqual(verdict["report"]["authority_source"], "jupiter")
        self.assertEqual(len(rpc_post.calls), 1)  # always fetched; jupiter still decides

    def test_token_2022_allowlist_override_honored(self):
        rows = load_fixture("jupiter_pass.json")
        rugcheck = {"score_normalised": 50, "tokenProgram": ts.TOKEN_2022_PROGRAM, "risks": []}
        rpc_post = rpc_with_account(
            mint_account(
                owner=ts.TOKEN_2022_PROGRAM,
                extensions=["metadataPointer", "permanentDelegate"],
                mint_authority=None,
                freeze_authority=None,
            )
        )
        verdict = ts.evaluate_token(
            MINT,
            http=patch_jupiter_and_rugcheck(rows, rugcheck),
            rpc_post=rpc_post,
            now_ms=NOW_MS,
            config={
                "force": True,
                "token_2022_extension_allowlist": ["metadataPointer", "permanentDelegate"],
            },
        )
        self.assertTrue(verdict["passed"])

    def test_organic_score_label_low_no_longer_rejected(self):
        rows = load_fixture("jupiter_pass.json")
        rows[0]["organicScoreLabel"] = "low"
        verdict = ts.evaluate_token(
            MINT,
            http=patch_jupiter(rows, "rugcheck_pass.json"),
            rpc_post=clean_rpc(),
            now_ms=NOW_MS,
            config={"force": True},
        )
        self.assertTrue(verdict["passed"])
        self.assertNotIn("organic_score_label_invalid", verdict["reasons"])

    def test_ownership_risks_only_pass_rugcheck_leg(self):
        rows = load_fixture("jupiter_pass.json")
        rugcheck = {
            "score_normalised": 50,
            "risks": [
                {"name": "Top 10 holders high ownership", "level": "danger"},
                {"name": "Single holder ownership", "level": "high"},
                {"name": "High ownership", "level": "danger"},
            ],
        }

        def http(url):
            if "jup.ag/tokens/v2/search" in url:
                return rows
            if "rugcheck.xyz" in url:
                return rugcheck
            raise RuntimeError(f"unexpected_url:{url}")

        verdict = ts.evaluate_token(MINT, http=http, rpc_post=clean_rpc(), now_ms=NOW_MS, config={"force": True})
        self.assertTrue(verdict["passed"])
        self.assertEqual(verdict["reasons"], [])
        rugcheck_reasons = [r for r in verdict["reasons"] if r.startswith("rugcheck_")]
        self.assertEqual(rugcheck_reasons, [])

    def test_mint_authority_still_enabled_danger_rejects(self):
        rows = load_fixture("jupiter_pass.json")
        rugcheck = {
            "score_normalised": 50,
            "risks": [
                {
                    "name": "Mint Authority still enabled",
                    "level": "danger",
                    "description": "Owner can mint unlimited tokens",
                }
            ],
        }

        def http(url):
            if "jup.ag/tokens/v2/search" in url:
                return rows
            if "rugcheck.xyz" in url:
                return rugcheck
            raise RuntimeError(f"unexpected_url:{url}")

        verdict = ts.evaluate_token(MINT, http=http, rpc_post=clean_rpc(), now_ms=NOW_MS, config={"force": True})
        self.assertFalse(verdict["passed"])
        self.assertIn("rugcheck_mint_authority_still_enabled", verdict["reasons"])

    def test_decisive_risk_names_config_override(self):
        rows = load_fixture("jupiter_pass.json")
        rugcheck = {
            "score_normalised": 50,
            "risks": [{"name": "Custom decisive risk", "level": "high"}],
        }

        def http(url):
            if "jup.ag/tokens/v2/search" in url:
                return rows
            if "rugcheck.xyz" in url:
                return rugcheck
            raise RuntimeError(f"unexpected_url:{url}")

        verdict = ts.evaluate_token(MINT, http=http, rpc_post=clean_rpc(), now_ms=NOW_MS,
            config={"force": True, "decisive_risk_names": ["Custom decisive risk"]},
        )
        self.assertFalse(verdict["passed"])
        self.assertIn("rugcheck_custom_decisive_risk", verdict["reasons"])

    def test_decisive_risk_at_warn_not_rejected(self):
        rows = load_fixture("jupiter_pass.json")
        rugcheck = {
            "score_normalised": 50,
            "risks": [{"name": "Mint Authority still enabled", "level": "warn"}],
        }

        def http(url):
            if "jup.ag/tokens/v2/search" in url:
                return rows
            if "rugcheck.xyz" in url:
                return rugcheck
            raise RuntimeError(f"unexpected_url:{url}")

        verdict = ts.evaluate_token(MINT, http=http, rpc_post=clean_rpc(), now_ms=NOW_MS, config={"force": True})
        self.assertTrue(verdict["passed"])
        self.assertEqual(verdict["reasons"], [])

    def test_rugcheck_decisive_name_in_fixture_still_rejects(self):
        rows = load_fixture("jupiter_pass.json")
        rugcheck = load_fixture("rugcheck_danger.json")
        rugcheck["risks"] = [
            {
                "name": "Mint Authority still enabled",
                "value": "",
                "description": "Owner can mint unlimited tokens",
                "score": 5000,
                "level": "danger",
            },
            {
                "name": "High holder concentration",
                "value": "45.00%",
                "description": "Top holders own a large share of supply",
                "score": 1200,
                "level": "high",
            },
        ]

        def http(url):
            if "jup.ag/tokens/v2/search" in url:
                return rows
            if "rugcheck.xyz" in url:
                return rugcheck
            raise RuntimeError(f"unexpected_url:{url}")

        verdict = ts.evaluate_token(MINT, http=http, rpc_post=clean_rpc(), now_ms=NOW_MS, config={"force": True})
        self.assertFalse(verdict["passed"])
        self.assertIn("rugcheck_mint_authority_still_enabled", verdict["reasons"])
        self.assertNotIn("rugcheck_risk_high", verdict["reasons"])
        self.assertNotIn("rugcheck_risk_danger", verdict["reasons"])

    def test_non_decisive_high_risk_does_not_fail(self):
        rows = load_fixture("jupiter_pass.json")
        rugcheck = load_fixture("rugcheck_danger.json")
        rugcheck["risks"] = [
            {
                "name": "High holder concentration",
                "value": "45.00%",
                "description": "Top holders own a large share of supply",
                "score": 1200,
                "level": "high",
            }
        ]

        def http(url):
            if "jup.ag/tokens/v2/search" in url:
                return rows
            if "rugcheck.xyz" in url:
                return rugcheck
            raise RuntimeError(f"unexpected_url:{url}")

        verdict = ts.evaluate_token(MINT, http=http, rpc_post=clean_rpc(), now_ms=NOW_MS, config={"force": True})
        self.assertTrue(verdict["passed"])
        self.assertEqual(verdict["reasons"], [])

    def test_rugcheck_unreachable_fails_closed(self):
        rows = load_fixture("jupiter_pass.json")

        def http(url):
            if "jup.ag/tokens/v2/search" in url:
                return rows
            raise OSError("rugcheck down")

        verdict = ts.evaluate_token(MINT, http=http, rpc_post=clean_rpc(), now_ms=NOW_MS, config={"force": True})
        self.assertFalse(verdict["passed"])
        self.assertEqual(verdict["reasons"], ["rugcheck_unreachable"])

    def test_jupiter_unreachable_fails_closed(self):
        def http(url):
            if "jup.ag/tokens/v2/search" in url:
                raise OSError("jupiter down")
            return load_fixture("rugcheck_pass.json")

        verdict = ts.evaluate_token(MINT, http=http, rpc_post=clean_rpc(), now_ms=NOW_MS, config={"force": True})
        self.assertFalse(verdict["passed"])
        self.assertEqual(verdict["reasons"], ["token_stats_unreachable"])

    def test_cache_hits_within_ttl_without_http(self):
        http = http_from_fixtures("jupiter_pass.json", "rugcheck_pass.json")
        calls = {"n": 0}

        def counting_http(url):
            calls["n"] += 1
            return http(url)

        first = ts.evaluate_token(MINT, http=counting_http, rpc_post=clean_rpc(), now_ms=NOW_MS, config={"force": True})
        self.assertTrue(first["passed"])
        start_calls = calls["n"]
        second = ts.evaluate_token(MINT, http=counting_http, rpc_post=clean_rpc(), now_ms=NOW_MS + 1_000)
        self.assertTrue(second["passed"])
        self.assertEqual(calls["n"], start_calls)

    def test_failed_verdict_recached_after_one_hour(self):
        http = http_from_fixtures("jupiter_fail_authority.json", "rugcheck_pass.json")
        calls = {"n": 0}

        def counting_http(url):
            calls["n"] += 1
            return http(url)

        first = ts.evaluate_token(MINT, http=counting_http, rpc_post=clean_rpc(), now_ms=NOW_MS, config={"force": True})
        self.assertFalse(first["passed"])
        self.assertEqual(calls["n"], 2)
        second = ts.evaluate_token(MINT, http=counting_http, rpc_post=clean_rpc(), now_ms=NOW_MS + 30 * 60_000)
        self.assertFalse(second["passed"])
        self.assertEqual(calls["n"], 2)
        third = ts.evaluate_token(MINT, http=counting_http, rpc_post=clean_rpc(), now_ms=NOW_MS + 61 * 60_000)
        self.assertFalse(third["passed"])
        self.assertEqual(calls["n"], 4)


class ExecutorTokenSafetyIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.old_root = ex.ROOT
        self.old_pub = ex.os.environ.get("SOLANA_PUBLIC_KEY")
        ex.os.environ["SOLANA_PUBLIC_KEY"] = "PUB"
        self.td = tempfile.TemporaryDirectory()
        ex.ROOT = Path(self.td.name)
        (ex.ROOT / "config").mkdir()
        (ex.ROOT / "state").mkdir()
        (ex.ROOT / "logs").mkdir()
        (ex.ROOT / "history").mkdir()
        limits = {
            "max_usd_per_position": 250,
            "emergency_stop_path": "state/emergency_stop",
            "max_data_age_seconds": 180,
            "max_source_price_disagreement_bps": 75,
            "min_sol_fee_reserve": 0,
            "allow_submit": True,
            "universe": {
                "allowed_mints": {
                    "HYPE": ex.HYPE,
                    "USDC": ex.USDC,
                }
            },
        }
        (ex.ROOT / "config/trading_limits.json").write_text(json.dumps(limits))
        pkt = {
            "ts_ms": int(time.time() * 1000),
            "derived": {
                "price_source_disagreement_bps": 0,
                "pair_errors": [],
                "base_price_usd": 100,
                "wallet": {
                    "sol_balance": 1,
                    "base_balance": 10,
                    "usdc_balance": 1000,
                },
                "pools": [
                    {
                        "pool": "P",
                        "pair_ok": True,
                        "tokenX": {"mint": ex.HYPE, "decimals": 9},
                        "tokenY": {"mint": ex.USDC, "decimals": 6},
                    }
                ],
                "positions": [],
            },
        }
        (ex.ROOT / "state/latest_market_packet.json").write_text(json.dumps(pkt))
        (ex.ROOT / "state/open_positions.json").write_text("[]")
        (ex.ROOT / "state/pending_transactions.json").write_text("[]")
        (ex.ROOT / "state/position_sync_status.json").write_text('{"status":"synced"}')

    def tearDown(self):
        ex.ROOT = self.old_root
        self.td.cleanup()
        if self.old_pub is None:
            ex.os.environ.pop("SOLANA_PUBLIC_KEY", None)
        else:
            ex.os.environ["SOLANA_PUBLIC_KEY"] = self.old_pub

    def test_enter_on_allowed_mints_pool_skips_gate(self):
        argv = [
            "execution.py",
            "enter",
            "--pool",
            "P",
            "--total-x-amount",
            "0",
            "--total-y-amount",
            "1000000",
            "--strategy-id",
            "two_sided_spot_lp",
            "--prediction",
            "position fee velocity >= $0.5/h within 6h else close",
            "--min-bin-id",
            "10",
            "--max-bin-id",
            "19",
        ]
        with mock.patch.object(sys, "argv", argv), mock.patch.object(
            ex, "execute_with_intent", return_value={"ok": True, "submitted": False}
        ), mock.patch(
            "scripts.token_safety.evaluate_token",
            side_effect=AssertionError("token_safety gate should not run for HYPE/USDC"),
        ):
            ex.main()




class NoncoreAllocationGateTests(unittest.TestCase):
    def setUp(self):
        from scripts.execution import check_noncore_allocation
        self.gate = check_noncore_allocation
        self.derived = {
            'wallet': {'usdc_balance': 300.0, 'base_balance': 5.0},
            'base_price_usd': 70.0,
            'positions': [{'value_usd': 350.0}],
        }
        # equity = 300 + 5*70 + 350 = 1000
        self.allowed = {'HYPEMINT'}
        self.policy = {'max_noncore_allocation_pct': 35}

    def test_no_policy_key_is_noop(self):
        self.gate({}, {}, [], self.allowed, 10_000)

    def test_under_cap_passes(self):
        open_positions = [{'tokenXMint': 'OTHER', 'value_usd': 200.0}]
        self.gate(self.policy, self.derived, open_positions, self.allowed, 100.0)  # 300 <= 350

    def test_over_cap_raises(self):
        open_positions = [{'tokenXMint': 'OTHER', 'value_usd': 200.0}]
        with self.assertRaises(RuntimeError) as ctx:
            self.gate(self.policy, self.derived, open_positions, self.allowed, 200.0)  # 400 > 350
        self.assertIn('noncore_allocation_exceeded', str(ctx.exception))

    def test_core_positions_do_not_count(self):
        open_positions = [{'tokenXMint': 'HYPEMINT', 'value_usd': 900.0}]
        self.gate(self.policy, self.derived, open_positions, self.allowed, 300.0)

    def test_missing_equity_fails_closed(self):
        with self.assertRaises(RuntimeError) as ctx:
            self.gate(self.policy, {'wallet': {}}, [], self.allowed, 10.0)
        self.assertIn('equity_unavailable_for_noncore_cap', str(ctx.exception))

class NanAndBoolFailClosedTests(unittest.TestCase):
    def test_nan_mcap_and_top_holders_fail_closed(self):
        import copy, json as _json
        from pathlib import Path as _P
        base = _json.loads(_P('tests/fixtures/token_safety/jupiter_pass.json').read_text())
        rug = _json.loads(_P('tests/fixtures/token_safety/rugcheck_pass.json').read_text())
        token = copy.deepcopy(base[0] if isinstance(base, list) else base)
        token['mcap'] = float('nan')
        token['audit']['topHoldersPercentage'] = True
        import scripts.token_safety as ts
        reasons = ts._evaluate_checks(token, rug, ts.DEFAULT_CONFIG, 0, None)
        self.assertIn('mcap_unknown', reasons)
        self.assertIn('top_holders_pct_unknown', reasons)

    def test_hidden_token_2022_caught_via_onchain_owner(self):
        # Neither rugcheck nor Jupiter reports the token program and Jupiter's
        # audit is complete — the on-chain owner must still drive the
        # extension check (reviewer finding: no reliance on self-reporting).
        rows = load_fixture("jupiter_pass.json")
        rugcheck = {"score_normalised": 50, "risks": []}
        rpc_post = rpc_with_account(mint_account(
            owner=ts.TOKEN_2022_PROGRAM,
            extensions=["metadataPointer", "tokenMetadata", "permanentDelegate"],
        ))
        verdict = ts.evaluate_token(
            MINT,
            http=patch_jupiter_and_rugcheck(rows, rugcheck),
            rpc_post=rpc_post,
            now_ms=NOW_MS,
            config={"force": True},
        )
        self.assertFalse(verdict["passed"])
        self.assertIn("token_2022_extension_permanentDelegate", verdict["reasons"])

    def test_gate_bars_not_stricter_than_scanner_classes(self):
        # The user-owned trading_limits gate floors must never re-reject what
        # the scanner's loosest class admits (reviewer finding 1).
        import json as _json
        repo = Path(__file__).parents[1]
        limits = _json.loads((repo / "config" / "trading_limits.json").read_text())
        scan = _json.loads((repo / "config" / "midcap_scan.json").read_text())
        gate = dict(ts.DEFAULT_CONFIG)
        gate.update(limits.get("token_safety") or {})
        self.assertLessEqual(gate["min_age_hours"], scan["min_age_hours"])
        class_mcaps = [c["min_mcap_usd"] for c in scan["classes"].values()]
        self.assertLessEqual(gate["min_mcap_usd"], min(scan["min_mcap_usd"], *class_mcaps))


if __name__ == "__main__":
    unittest.main()
