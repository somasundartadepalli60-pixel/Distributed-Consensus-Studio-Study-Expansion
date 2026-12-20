import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_recovery_replication_7_48(self):
        r = simulate({'mode': 'replication', 'nodes': 7, 'steps': 48, 'scenario': 'crash'})
        crash = r['events'][11]
        healed = r['events'][35]
        self.assertIn('crashed', crash['notice'])
        self.assertEqual(crash['online'], 6)
        self.assertIn('Cluster healed', healed['notice'])
        self.assertEqual(healed['online'], 7)
        self.assertTrue(all(n['up'] for n in healed['nodes']))

