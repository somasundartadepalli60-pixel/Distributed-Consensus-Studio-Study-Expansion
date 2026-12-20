import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_workload_5_1_0(self):
        c = config({'nodes': 5, 'keys': 1, 'steps': 50, 'seed': 0})
        rows = workload(c)
        self.assertEqual(rows, workload(c))
        self.assertEqual(len(rows), 50)
        self.assertEqual([r['step'] for r in rows], list(range(1, 51)))
        for row in rows:
            self.assertIn(row['client'], range(5))
            self.assertIn(row['target'], range(5))
            self.assertIn(row['key'], range(1))
            self.assertEqual(sorted(row['order']), list(range(5)))

