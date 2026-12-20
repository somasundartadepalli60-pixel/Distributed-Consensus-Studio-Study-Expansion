import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_validation_seed_high(self):
        with self.assertRaises(ValueError):
            config({'seed': 4294967296})

