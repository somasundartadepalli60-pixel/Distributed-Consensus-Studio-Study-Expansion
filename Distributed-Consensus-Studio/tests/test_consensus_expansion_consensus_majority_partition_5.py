import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_consensus_majority_partition_5(self):
        r = simulate({'mode': 'consensus', 'strategy': 'majority', 'scenario': 'partition', 'nodes': 5, 'steps': 60, 'seed': 21})
        committed = []
        for e in r['events']:
            if e['operation'] == 'write' and e['acks']:
                committed.append(e['version'])
            self.assertEqual(e['committed'], len(committed))
            for node in e['nodes']:
                self.assertEqual(node['log_versions'], committed[:node['log_length']])
        self.assertEqual(r['summary']['committed'], len(committed))
        self.assertEqual(r['summary']['lost_writes'], 0)

