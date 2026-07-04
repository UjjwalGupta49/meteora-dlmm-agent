import unittest

from scripts.compact_features import strip_packet


class CompactFeaturesTests(unittest.TestCase):
    def test_strip_packet_keeps_pool_subset(self):
        compact = strip_packet({
            'ts_ms': 123,
            'derived': {
                'pools': [{
                    'pool': 'POOL_A',
                    'tvl_usd': 1000.0,
                    'fee_velocity_usd_per_hour': 25.0,
                    'binStep': 20,
                    'activeBin': 12345,
                    'fee_apr_estimate': 0.1,
                }],
            },
        })

        self.assertEqual(compact['derived']['pools'], [{
            'pool': 'POOL_A',
            'tvl_usd': 1000.0,
            'fee_velocity_usd_per_hour': 25.0,
            'binStep': 20,
        }])


if __name__ == '__main__':
    unittest.main()
