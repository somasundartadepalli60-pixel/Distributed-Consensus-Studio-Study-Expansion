import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_validation_writes_low(self):
        with self.assertRaises(ValueError):
            config({'write_percent': -1})

