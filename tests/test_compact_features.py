import unittest

from scripts.compact_features import strip_packet
from scripts import market_watch as mw


class CompactFeaturesTests(unittest.TestCase):
    def test_strip_packet_keeps_pool_subset(self):
        compact = strip_packet({
            'ts_ms': 123,
            'derived': {
                'pools': [{
                    'pool': 'POOL_A',
                    'tvl_usd': 1000.0,
                    'active_bin_depth_usd': 123.0,
                    'fee_velocity_usd_per_hour': 25.0,
                    'fee_per_dollar_per_hour': 0.025,
                    'binStep': 20,
                    'activeBin': 12345,
                    'fee_apr_estimate': 0.1,
                }],
            },
        })

        self.assertEqual(compact['derived']['pools'], [{
            'pool': 'POOL_A',
            'tvl_usd': 1000.0,
            'active_bin_depth_usd': 123.0,
            'fee_velocity_usd_per_hour': 25.0,
            'fee_per_dollar_per_hour': 0.025,
            'binStep': 20,
        }])

    def test_strip_packet_backfills_active_bin_depth_usd(self):
        compact = strip_packet({
            'ts_ms': 123,
            'derived': {
                'hype_price_usd': 10,
                'pools': [{
                    'pool': 'POOL_A',
                    'tvl_usd': 1000.0,
                    'tokenX': {'mint': mw.BASE, 'decimals': 9},
                    'tokenY': {'mint': mw.QUOTE, 'decimals': 6},
                    'activeBin': {'xAmount': '2000000000', 'yAmount': '3000000'},
                }],
            },
        })

        self.assertEqual(compact['derived']['pools'][0]['active_bin_depth_usd'], 23.0)

    def test_strip_packet_missing_active_bin_depth_parts_stays_none(self):
        compact = strip_packet({
            'ts_ms': 123,
            'derived': {
                'hype_price_usd': 10,
                'pools': [{
                    'pool': 'POOL_A',
                    'tvl_usd': 1000.0,
                    'tokenX': {'mint': mw.BASE, 'decimals': 9},
                    'tokenY': {'mint': mw.QUOTE, 'decimals': 6},
                    'activeBin': {'xAmount': '2000000000'},
                }],
            },
        })

        self.assertIsNone(compact['derived']['pools'][0]['active_bin_depth_usd'])


if __name__ == '__main__':
    unittest.main()
