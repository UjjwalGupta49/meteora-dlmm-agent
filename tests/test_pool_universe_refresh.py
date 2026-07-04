"""Tests for pool universe refresh (DexScreener filter + write guard)."""
import unittest

import scripts.pool_universe_refresh as pur

HYPE = pur.HYPE
USDC = pur.USDC
DXFN = 'DXfnX2oCJAcfBC8A7MB1UamcrT9eeERxWP2RduHkrbN'


def dex_pair(chain, dex, base, quote, liq_usd, vol_h24, addr):
    return {
        'chainId': chain,
        'dexId': dex,
        'pairAddress': addr,
        'baseToken': {'address': base},
        'quoteToken': {'address': quote},
        'liquidity': {'usd': liq_usd},
        'volume': {'h24': vol_h24},
    }


class SelectPoolsTests(unittest.TestCase):
    def test_filters_wrong_chain_dex_and_pair(self):
        pairs = [
            dex_pair('ethereum', 'meteora', HYPE, USDC, 100_000, 5_000, 'eth_pool'),
            dex_pair('solana', 'raydium', HYPE, USDC, 100_000, 5_000, 'ray_pool'),
            dex_pair('solana', 'meteora', HYPE, 'OtherMint1111111111111111111111111111', 100_000, 5_000, 'bad_pair'),
            dex_pair('solana', 'meteora', HYPE, USDC, 100_000, 5_000, 'good_pool'),
        ]
        self.assertEqual(pur.select_pools(pairs, 50_000, 1_000), ['good_pool'])

    def test_drops_below_tvl(self):
        pairs = [
            dex_pair('solana', 'meteora', HYPE, USDC, 49_999, 5_000, 'low_tvl'),
            dex_pair('solana', 'meteora', HYPE, USDC, 50_000, 5_000, 'ok_tvl'),
        ]
        self.assertEqual(pur.select_pools(pairs, 50_000, 1_000), ['ok_tvl'])

    def test_drops_zero_volume_pool(self):
        pairs = [
            dex_pair('solana', 'meteora', HYPE, USDC, 100_000, 0, DXFN),
            dex_pair('solana', 'meteora', HYPE, USDC, 100_000, 5_000, 'active_pool'),
        ]
        self.assertEqual(pur.select_pools(pairs, 50_000, 1_000), ['active_pool'])

    def test_sorts_by_volume_desc(self):
        pairs = [
            dex_pair('solana', 'meteora', HYPE, USDC, 100_000, 1_500, 'low_vol'),
            dex_pair('solana', 'meteora', USDC, HYPE, 100_000, 9_000, 'high_vol'),
        ]
        self.assertEqual(pur.select_pools(pairs, 50_000, 1_000), ['high_vol', 'low_vol'])


class WriteGuardTests(unittest.TestCase):
    def test_can_write_universe_requires_at_least_one_pool(self):
        self.assertFalse(pur.can_write_universe([]))
        self.assertTrue(pur.can_write_universe(['ANCx141SujgVdbKz9NTEH8F38qWsnyyXsVju64aU3qLB']))

    def test_filter_verified_pools_requires_exact_mints(self):
        rows = [
            {'pool': 'good', 'tokenX': {'mint': HYPE}, 'tokenY': {'mint': USDC}},
            {'pool': 'bad_pair', 'tokenX': {'mint': HYPE}, 'tokenY': {'mint': 'wrong'}},
            {'pool': 'bad_error', 'error': 'rpc_fail', 'tokenX': {'mint': HYPE}, 'tokenY': {'mint': USDC}},
        ]
        self.assertEqual(pur.filter_verified_pools(rows), ['good'])

    def test_pool_diff(self):
        dropped, added = pur.pool_diff(['a', 'b'], ['b', 'c'])
        self.assertEqual(dropped, ['a'])
        self.assertEqual(added, ['c'])


if __name__ == '__main__':
    unittest.main()
