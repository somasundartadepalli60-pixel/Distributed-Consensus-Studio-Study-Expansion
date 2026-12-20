import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_comparison_replication_partition_3(self):
        cfg = {'mode': 'replication', 'scenario': 'partition', 'nodes': 3, 'steps': 32}
        rows = compare(cfg)
        self.assertEqual([x['strategy'] for x in rows], list(POLICIES[cfg['mode']]))
        for row in rows:
            expected = simulate(dict(cfg, strategy=row['strategy']))['summary']
            self.assertEqual(row['summary'], expected)

