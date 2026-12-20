import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_initialization_replication_9(self):
        cluster = Cluster(config({'mode': 'replication', 'nodes': 9}))
        self.assertEqual(len(cluster.nodes), 9)
        self.assertEqual(cluster.majority, 5)
        self.assertEqual([n.id for n in cluster.nodes], list(range(9)))
        self.assertTrue(all(n.up for n in cluster.nodes))
        self.assertTrue(all(n.group == 0 for n in cluster.nodes))
        self.assertTrue(all(not n.log and not n.data for n in cluster.nodes))
        self.assertTrue(all(v == 0 for v in cluster.metrics.values()))

