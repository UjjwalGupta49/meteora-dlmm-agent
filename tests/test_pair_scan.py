"""Tests for research-only Meteora pair scan."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import scripts.pair_scan as ps

HYPE, USDC = ps.HYPE, ps.USDC


def dex_pair(chain, dex, base, quote, liq, vol, addr, labels=('DLMM',), base_name='BASE', quote_name='QUOTE'):
    return {
        'chainId': chain, 'dexId': dex, 'pairAddress': addr, 'labels': list(labels),
        'baseToken': {'address': base, 'name': base_name, 'symbol': base_name},
        'quoteToken': {'address': quote, 'name': quote_name, 'symbol': quote_name},
        'liquidity': {'usd': liq}, 'volume': {'h24': vol},
    }


def meteora_fee(base_pct=0.2, dynamic_pct=0.0, protocol_pct=5.0):
    return {'pool_config': {'base_fee_pct': base_pct, 'protocol_fee_pct': protocol_pct}, 'dynamic_fee_pct': dynamic_pct}


class PairScanFilterTests(unittest.TestCase):
    def test_eligible_requires_meteora_dlmm_floors_and_listed_mints(self):
        ok = dex_pair('solana', 'meteora', HYPE, USDC, 600_000, 300_000, 'pool_ok')
        self.assertTrue(ps.eligible(ok))
        self.assertFalse(ps.eligible({**ok, 'chainId': 'ethereum'}))
        self.assertFalse(ps.eligible({**ok, 'dexId': 'raydium'}))
        self.assertFalse(ps.eligible({**ok, 'labels': ['DYN2']}))
        self.assertFalse(ps.eligible({**ok, 'liquidity': {'usd': 499_999}}))
        self.assertFalse(ps.eligible({**ok, 'volume': {'h24': 249_999}}))
        bad = dex_pair('solana', 'meteora', HYPE, USDC, 600_000, 300_000, 'bad_mint')
        bad['quoteToken'] = {'address': USDC, 'symbol': 'USDC'}
        self.assertFalse(ps.eligible(bad))

    def test_scan_pairs_filters_sorts_and_limits(self):
        pairs = [
            dex_pair('solana', 'meteora', 'MintA111111111111111111111111111111111', USDC, 600_000, 1_000_000, 'low_fee', base_name='A'),
            dex_pair('solana', 'meteora', 'MintB111111111111111111111111111111111', USDC, 500_000, 2_000_000, 'high_fee', base_name='B'),
            dex_pair('solana', 'meteora', HYPE, USDC, 600_000, 900_000, 'dup_low', base_name='HYPE', quote_name='USDC'),
            dex_pair('solana', 'meteora', HYPE, USDC, 600_000, 1_100_000, 'dup_high', base_name='HYPE', quote_name='USDC'),
        ]
        fee_map = {'low_fee': 0.001, 'high_fee': 0.01, 'dup_high': 0.002}
        with mock.patch.object(ps, 'lp_fee_rate', side_effect=lambda addr: fee_map[addr]):
            top = ps.scan_pairs(pairs)
        self.assertEqual([row['pool_address'] for row in top], ['high_fee', 'dup_high', 'low_fee'])
        self.assertAlmostEqual(top[0]['fee_per_dollar_per_day'], 2_000_000 * 0.01 / 500_000)


class PairScanOutputTests(unittest.TestCase):
    def test_build_document_schema(self):
        search = [dex_pair('solana', 'meteora', 'MintB111111111111111111111111111111111', USDC, 600_000, 1_000_000, 'scan_pool', base_name='B')]
        hype = [dex_pair('solana', 'meteora', HYPE, USDC, 700_000, 800_000, 'hype_pool', base_name='HYPE', quote_name='USDC')]
        with mock.patch.object(ps, 'lp_fee_rate', return_value=0.002):
            doc = ps.build_document(search, hype, now_ms=123)
        self.assertEqual(doc['generated_at_ms'], 123)
        self.assertIn('note', doc)
        self.assertEqual(doc['current_pair_stats']['pair'], 'HYPE/USDC')
        self.assertEqual(doc['top'][0]['pool_address'], 'scan_pool')
        for key in ('pair', 'pool_address', 'tvl_usd', 'volume_h24_usd', 'fee_rate', 'fee_per_dollar_per_day'):
            self.assertIn(key, doc['top'][0])

    def test_fetch_failure_leaves_existing_file_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'pair_scan.json'
            out.write_text(json.dumps({'generated_at_ms': 1, 'top': []}) + '\n')
            with mock.patch.object(ps, 'OUTPUT', out), mock.patch.object(ps, 'http_json', side_effect=RuntimeError('boom')):
                code = ps.main()
                self.assertEqual(code, 0)
                self.assertEqual(json.loads(out.read_text())['generated_at_ms'], 1)


if __name__ == '__main__':
    unittest.main()
