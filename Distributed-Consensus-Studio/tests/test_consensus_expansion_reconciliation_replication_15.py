import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_reconciliation_replication_15(self):
        r = simulate({'mode': 'replication', 'scenario': 'partition', 'repair_interval': 15, 'steps': 60})
        previous = 0
        for e in r['events']:
            self.assertEqual('Periodic reconciliation' in e['notice'], e['step'] % 15 == 0)
            self.assertGreaterEqual(e['repairs'], previous)
            previous = e['repairs']
        self.assertEqual(r['summary']['repairs'], previous)

