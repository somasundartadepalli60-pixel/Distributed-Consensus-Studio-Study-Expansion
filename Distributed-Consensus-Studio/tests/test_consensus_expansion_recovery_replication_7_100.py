import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_recovery_replication_7_100(self):
        r = simulate({'mode': 'replication', 'nodes': 7, 'steps': 100, 'scenario': 'crash'})
        crash = r['events'][24]
        healed = r['events'][74]
        self.assertIn('crashed', crash['notice'])
        self.assertEqual(crash['online'], 6)
        self.assertIn('Cluster healed', healed['notice'])
        self.assertEqual(healed['online'], 7)
        self.assertTrue(all(n['up'] for n in healed['nodes']))

