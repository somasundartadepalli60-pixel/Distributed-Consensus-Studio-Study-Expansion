import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_operation_type_replication_partition_0(self):
        r = simulate({'mode': 'replication', 'scenario': 'partition', 'steps': 48, 'write_percent': 0})
        s = r['summary']
        self.assertEqual(s['writes'], 0)
        self.assertEqual(s['blocked_writes'], 0)
        self.assertEqual(s['reads'] + s['blocked_reads'], 48)

