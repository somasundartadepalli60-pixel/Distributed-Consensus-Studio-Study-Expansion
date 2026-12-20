import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_boundary_quorum_9_150(self):
        r = simulate({'mode': 'quorum', 'nodes': 9, 'steps': 150, 'scenario': 'healthy', 'seed': 4294967295, 'keys': 8})
        self.assertEqual(len(r['events']), 150)
        self.assertEqual(r['events'][-1]['step'], 150)
        self.assertEqual(r['events'][-1]['online'], 9)
        self.assertEqual(r['summary']['availability'], 100.0)

