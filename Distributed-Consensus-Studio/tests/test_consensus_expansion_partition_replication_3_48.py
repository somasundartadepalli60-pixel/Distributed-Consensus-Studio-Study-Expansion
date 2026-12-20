import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_partition_replication_3_48(self):
        r = simulate({'mode': 'replication', 'nodes': 3, 'steps': 48, 'scenario': 'partition'})
        partition = r['events'][11]
        healed = r['events'][35]
        self.assertIn('Network partition created', partition['notice'])
        self.assertEqual({n['group'] for n in partition['nodes']}, {0, 1})
        self.assertIn('Cluster healed', healed['notice'])
        self.assertTrue(all(n['up'] and n['group'] == 0 for n in healed['nodes']))

