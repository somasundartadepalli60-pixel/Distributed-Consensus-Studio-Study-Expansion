import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_determinism_replication_11(self):
        cfg = {'mode': 'replication', 'scenario': 'chaos', 'nodes': 7, 'steps': 100, 'seed': 11}
        first = simulate(cfg)
        second = simulate(cfg)
        self.assertEqual(first, second)
        self.assertEqual(len(first['events']), 100)

