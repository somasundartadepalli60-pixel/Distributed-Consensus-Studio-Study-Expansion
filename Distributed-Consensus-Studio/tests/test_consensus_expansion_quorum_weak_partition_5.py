import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_quorum_weak_partition_5(self):
        r = simulate({'mode': 'quorum', 'strategy': 'weak', 'scenario': 'partition', 'nodes': 5, 'steps': 48, 'seed': 19})
        s = r['summary']
        self.assertEqual(s['quorum_overlap'], s['read_quorum'] + s['write_quorum'] > r['config']['nodes'])
        for e in r['events']:
            self.assertIsNone(e['leader'])
            self.assertEqual(e['term'], 0)
            if e['acks']:
                required = s['write_quorum'] if e['operation'] == 'write' else s['read_quorum']
                self.assertEqual(e['acks'], required)

