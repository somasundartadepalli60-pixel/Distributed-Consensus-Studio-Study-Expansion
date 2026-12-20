import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_validation_nodes_float(self):
        with self.assertRaises(ValueError):
            config({'nodes': 5.0})

