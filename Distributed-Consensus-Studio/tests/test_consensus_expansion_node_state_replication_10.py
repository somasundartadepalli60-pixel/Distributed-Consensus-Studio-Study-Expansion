import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_node_state_replication_10(self):
        r = simulate({'mode': 'replication', 'scenario': 'chaos', 'nodes': 7, 'keys': 4, 'steps': 100, 'seed': 10})
        for e in r['events']:
            self.assertEqual([n['id'] for n in e['nodes']], list(range(7)))
            for node in e['nodes']:
                self.assertEqual(len(node['versions']), 4)
                self.assertTrue(all(0 <= v <= e['step'] for v in node['versions']))
                self.assertEqual(node['log_length'], len(node['log_versions']))
                self.assertEqual(node['log_versions'], sorted(set(node['log_versions'])))
                self.assertTrue(0 <= node['lag'] <= 4)

