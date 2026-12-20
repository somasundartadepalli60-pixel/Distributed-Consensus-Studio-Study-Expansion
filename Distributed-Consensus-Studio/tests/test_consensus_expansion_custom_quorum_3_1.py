import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_custom_quorum_3_1(self):
        r = simulate({'mode': 'quorum', 'strategy': 'custom', 'nodes': 5, 'read_quorum': 3, 'write_quorum': 1, 'scenario': 'healthy', 'steps': 30})
        s = r['summary']
        self.assertEqual(s['read_quorum'], 3)
        self.assertEqual(s['write_quorum'], 1)
        self.assertEqual(s['quorum_overlap'], False)
        self.assertEqual(s['availability'], 100.0)
        for e in r['events']:
            required = s['write_quorum'] if e['operation'] == 'write' else s['read_quorum']
            self.assertEqual(e['acks'], required)

