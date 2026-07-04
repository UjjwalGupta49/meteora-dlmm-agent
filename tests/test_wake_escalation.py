"""Escalation-aware cooldown tests: a materially bigger signal must re-wake
mid-cooldown; a same-size repeat must stay suppressed."""
import json
import tempfile
import unittest
from pathlib import Path

import scripts.market_watch as mw

POLICY = {'schema_version': 1, 'cooldown_seconds': 3600,
          'enabled_conditions': ['material_price_move', 'volume_growth', 'fee_velocity_change'],
          'material_price_move_bps_5m': 20, 'material_price_move_bps_15m': 40,
          'volume_growth_ratio': 2.0, 'volume_min_usd_5m': 10000,
          'fee_velocity_growth_ratio': 3.0}
LIMITS = {'max_data_age_seconds': 180, 'max_source_price_disagreement_bps': 75}


def packet(ret_5m=0.0, vol_ratio=0.0, vol_usd=0.0, fee_pct=0.0):
    return {'ts_ms': 1, 'sources': {'binance': {'ok': True}},
            'derived': {'market': {'price_returns_bps': {'5m': ret_5m, '15m': 0},
                                   'volume_growth_ratio': vol_ratio, 'volume_usd_5m': vol_usd},
                        'price_source_disagreement_bps': 1,
                        'fee_generation': {'fee_velocity_change_pct': fee_pct},
                        'positions': [], 'pools': []}}


class EscalationTests(unittest.TestCase):
    def run_cooldown(self, reasons_sequence):
        """Apply cooldown over a sequence of raw-reason lists 5 minutes apart."""
        with tempfile.TemporaryDirectory() as td:
            old = mw.ROOT
            mw.ROOT = Path(td)
            (mw.ROOT / 'state').mkdir()
            try:
                results = []
                state = {}
                now = 1_000_000_000_000
                for reasons in reasons_sequence:
                    kept, suppressed, state = mw.apply_cooldown(reasons, POLICY, now, state)
                    mw.persist_cooldown_state(state)
                    results.append((kept, suppressed))
                    now += 300_000
                return results
            finally:
                mw.ROOT = old

    def reasons_for(self, pkt):
        return mw.raw_reasons(pkt, POLICY, LIMITS, now=1, external_state=False)

    def test_same_tier_repeat_is_suppressed(self):
        small = self.reasons_for(packet(ret_5m=25.0))   # medium tier
        results = self.run_cooldown([small, small])
        self.assertEqual(len(results[0][0]), 1)          # first wake goes through
        self.assertEqual(len(results[1][0]), 0)          # identical repeat suppressed
        self.assertEqual(results[1][1][0]['code'], 'material_price_move')

    def test_escalated_move_breaks_through_cooldown(self):
        small = self.reasons_for(packet(ret_5m=25.0))    # medium (>=20bps)
        crash = self.reasons_for(packet(ret_5m=-300.0))  # high (>=3x threshold)
        self.assertEqual(small[0]['magnitude_tier'], 'medium')
        self.assertEqual(crash[0]['magnitude_tier'], 'high')
        results = self.run_cooldown([small, crash])
        self.assertEqual(len(results[1][0]), 1, 'escalated move must wake mid-cooldown')
        self.assertEqual(results[1][0][0]['severity'], 'high')

    def test_volume_and_fee_escalation_tiers(self):
        modest = self.reasons_for(packet(vol_ratio=2.1, vol_usd=20000, fee_pct=220.0))
        extreme = self.reasons_for(packet(vol_ratio=6.0, vol_usd=20000, fee_pct=600.0))
        by_code_m = {r['code']: r for r in modest}
        by_code_x = {r['code']: r for r in extreme}
        self.assertEqual(by_code_m['volume_growth']['magnitude_tier'], 'medium')
        self.assertEqual(by_code_x['volume_growth']['magnitude_tier'], 'high')
        self.assertEqual(by_code_m['fee_velocity_change']['magnitude_tier'], 'medium')
        self.assertEqual(by_code_x['fee_velocity_change']['magnitude_tier'], 'high')
        results = self.run_cooldown([modest, extreme])
        woke_codes = {r['code'] for r in results[1][0]}
        self.assertIn('volume_growth', woke_codes)
        self.assertIn('fee_velocity_change', woke_codes)

    def test_fingerprint_differs_by_tier_only_when_tier_present(self):
        a = mw.fingerprint({'code': 'material_price_move', 'magnitude_tier': 'medium'})
        b = mw.fingerprint({'code': 'material_price_move', 'magnitude_tier': 'high'})
        c = mw.fingerprint({'code': 'material_price_move'})
        self.assertNotEqual(a, b)
        self.assertNotEqual(a, c)

    def test_persistent_code_uses_escalating_cooldowns(self):
        reason = {'code': 'out_of_range', 'pool': 'P', 'position': 'A', 'severity': 'high'}
        policy = dict(POLICY, cooldown_seconds=3600, persistent_cooldown_max_multiplier=8)
        state = {}
        now = 1_000_000_000_000
        kept, suppressed, state = mw.apply_cooldown([reason], policy, now, state)
        self.assertEqual([r['code'] for r in kept], ['out_of_range'])
        for cool_s in (3600, 7200, 14400, 28800, 28800):
            kept, suppressed, state = mw.apply_cooldown([reason], policy, now + cool_s * 1000 - 1, state)
            self.assertEqual(kept, [])
            self.assertEqual(suppressed[0]['code'], 'out_of_range')
            now += cool_s * 1000
            kept, suppressed, state = mw.apply_cooldown([reason], policy, now, state)
            self.assertEqual([r['code'] for r in kept], ['out_of_range'])
            self.assertEqual(suppressed, [])

    def test_flat_entry_review_uses_persistent_interval_backoff(self):
        reason = {'code': 'flat_entry_review', 'severity': 'low', 'position_count': 0, 'interval_seconds': 3600}
        policy = {'schema_version': 1, 'cooldown_seconds': 0, 'enabled_conditions': ['flat_entry_review'],
                  'flat_entry_review_interval_seconds': 3600, 'persistent_cooldown_max_multiplier': 8}
        state = {}
        now = 1_000_000_000_000
        kept, suppressed, state = mw.apply_cooldown([reason], policy, now, state)
        self.assertEqual([r['code'] for r in kept], ['flat_entry_review'])
        for cool_s in (3600, 7200, 14400, 28800):
            kept, suppressed, state = mw.apply_cooldown([reason], policy, now + cool_s * 1000 - 1, state)
            self.assertEqual(kept, [])
            self.assertEqual(suppressed[0]['code'], 'flat_entry_review')
            now += cool_s * 1000
            kept, suppressed, state = mw.apply_cooldown([reason], policy, now, state)
            self.assertEqual([r['code'] for r in kept], ['flat_entry_review'])
            self.assertEqual(suppressed, [])

    def test_persistent_streak_resets_after_condition_clears(self):
        reason = {'code': 'out_of_range', 'pool': 'P', 'position': 'A', 'severity': 'high'}
        fp = mw.fingerprint(reason)
        policy = dict(POLICY, cooldown_seconds=3600, persistent_cooldown_max_multiplier=8)
        kept, suppressed, state = mw.apply_cooldown([reason], policy, 1_000_000_000_000, {})
        self.assertEqual(len(kept), 1)
        self.assertIn(fp, state)
        kept, suppressed, state = mw.apply_cooldown([], policy, 1_000_300_000_000, state)
        self.assertEqual(kept, [])
        self.assertNotIn(fp, state)
        kept, suppressed, state = mw.apply_cooldown([reason], policy, 1_000_600_000_000, state)
        self.assertEqual(len(kept), 1)
        self.assertEqual(suppressed, [])


if __name__ == '__main__':
    unittest.main()
