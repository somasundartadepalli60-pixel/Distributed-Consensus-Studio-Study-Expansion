import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_initialization_replication_3(self):
        cluster = Cluster(config({'mode': 'replication', 'nodes': 3}))
        self.assertEqual(len(cluster.nodes), 3)
        self.assertEqual(cluster.majority, 2)
        self.assertEqual([n.id for n in cluster.nodes], list(range(3)))
        self.assertTrue(all(n.up for n in cluster.nodes))
        self.assertTrue(all(n.group == 0 for n in cluster.nodes))
        self.assertTrue(all(not n.log and not n.data for n in cluster.nodes))
        self.assertTrue(all(v == 0 for v in cluster.metrics.values()))

