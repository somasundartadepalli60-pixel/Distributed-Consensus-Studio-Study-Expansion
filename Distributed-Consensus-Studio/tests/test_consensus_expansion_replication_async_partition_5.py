import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_replication_async_partition_5(self):
        r = simulate({'mode': 'replication', 'strategy': 'async', 'scenario': 'partition', 'nodes': 5, 'steps': 48, 'seed': 17})
        s = r['summary']
        self.assertEqual(len(r['events']), 48)
        self.assertEqual(s['reads'] + s['writes'] + s['blocked_reads'] + s['blocked_writes'], 48)
        self.assertEqual(s['availability'], round(100 * (s['reads'] + s['writes']) / 48, 2))
        for e in r['events']:
            self.assertLessEqual(e['acks'], e['online'])
            self.assertLessEqual(e['stale_reads'], e['reads'])

