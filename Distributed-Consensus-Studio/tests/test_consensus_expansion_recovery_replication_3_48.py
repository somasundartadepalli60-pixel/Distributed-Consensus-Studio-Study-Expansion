import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_recovery_replication_3_48(self):
        r = simulate({'mode': 'replication', 'nodes': 3, 'steps': 48, 'scenario': 'crash'})
        crash = r['events'][11]
        healed = r['events'][35]
        self.assertIn('crashed', crash['notice'])
        self.assertEqual(crash['online'], 2)
        self.assertIn('Cluster healed', healed['notice'])
        self.assertEqual(healed['online'], 3)
        self.assertTrue(all(n['up'] for n in healed['nodes']))

