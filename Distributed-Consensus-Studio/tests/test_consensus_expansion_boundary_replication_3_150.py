import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_boundary_replication_3_150(self):
        r = simulate({'mode': 'replication', 'nodes': 3, 'steps': 150, 'scenario': 'healthy', 'seed': 4294967295, 'keys': 8})
        self.assertEqual(len(r['events']), 150)
        self.assertEqual(r['events'][-1]['step'], 150)
        self.assertEqual(r['events'][-1]['online'], 3)
        self.assertEqual(r['summary']['availability'], 100.0)

