import unittest

from sim.entry_planner import plan


HOUR = 3_600_000


def tick(i, price, fee=100.0, tvl=1000.0):
    return {
        'ts_ms': i * HOUR,
        'price': price,
        'fee_velocity_usd_per_hour': fee,
        'pool_tvl_usd': tvl,
    }


class EntryPlannerTests(unittest.TestCase):
    def test_sweeps_all_sides_and_sorts_by_net(self):
        ticks = [tick(i, 100.0 * (1.002 ** i)) for i in range(24)]
        out = plan(ticks, 100.0, [12], 20.0)
        self.assertEqual({r['side'] for r in out['rows']}, {'two_sided', 'one_sided_usdc', 'one_sided_hype'})
        nets = [r['net_usd'] for r in out['rows']]
        self.assertEqual(nets, sorted(nets, reverse=True))
        self.assertGreaterEqual(nets[0], nets[-1])

    def test_fees_accrue_only_in_range(self):
        ticks = [tick(i, 100.0 * (1.002 ** i)) for i in range(24)]
        rows = {(r['side'], r['radius']): r for r in plan(ticks, 100.0, [12], 20.0)['rows']}
        self.assertGreater(rows[('two_sided', 12)]['fees_usd'], 0.0)
        self.assertGreater(rows[('one_sided_hype', 12)]['fees_usd'], 0.0)
        self.assertEqual(rows[('one_sided_usdc', 12)]['fees_usd'], 0.0)

    def test_insufficient_ticks(self):
        self.assertEqual(plan([tick(0, 100.0), tick(1, 100.0)], 100.0, [5], 20.0),
                         {'ok': False, 'reason': 'insufficient_ticks'})

    def test_no_pool_tvl_in_window_fails_closed(self):
        ticks = [tick(i, 100.0 * (1.002 ** i), tvl=None) for i in range(24)]
        self.assertEqual(plan(ticks, 100.0, [12], 20.0),
                         {'ok': False, 'reason': 'no_pool_tvl_in_window'})


if __name__ == '__main__':
    unittest.main()
