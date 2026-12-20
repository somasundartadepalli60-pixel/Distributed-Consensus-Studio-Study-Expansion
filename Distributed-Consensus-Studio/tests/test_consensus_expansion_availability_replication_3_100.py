import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_availability_replication_3_100(self):
        r = simulate({'mode': 'replication', 'nodes': 3, 'scenario': 'healthy', 'steps': 50, 'write_percent': 100})
        s = r['summary']
        self.assertEqual(s['availability'], 100.0)
        self.assertEqual(s['blocked_reads'], 0)
        self.assertEqual(s['blocked_writes'], 0)
        self.assertEqual(s['reads'] + s['writes'], 50)
        self.assertTrue(all(e['online'] == 3 for e in r['events']))

