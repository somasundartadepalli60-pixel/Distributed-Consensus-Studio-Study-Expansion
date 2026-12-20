import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_operation_type_replication_partition_100(self):
        r = simulate({'mode': 'replication', 'scenario': 'partition', 'steps': 48, 'write_percent': 100})
        s = r['summary']
        self.assertEqual(s['reads'], 0)
        self.assertEqual(s['blocked_reads'], 0)
        self.assertEqual(s['writes'] + s['blocked_writes'], 48)

