import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_workload_3_4_42(self):
        c = config({'nodes': 3, 'keys': 4, 'steps': 50, 'seed': 42})
        rows = workload(c)
        self.assertEqual(rows, workload(c))
        self.assertEqual(len(rows), 50)
        self.assertEqual([r['step'] for r in rows], list(range(1, 51)))
        for row in rows:
            self.assertIn(row['client'], range(3))
            self.assertIn(row['target'], range(3))
            self.assertIn(row['key'], range(4))
            self.assertEqual(sorted(row['order']), list(range(3)))

