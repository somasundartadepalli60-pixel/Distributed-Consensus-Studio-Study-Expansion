import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_accounting_replication_partition_42(self):
        r = simulate({'mode': 'replication', 'scenario': 'partition', 'steps': 80, 'nodes': 5, 'seed': 42})
        previous_messages = 0
        for e in r['events']:
            total = e['reads'] + e['writes'] + e['blocked_reads'] + e['blocked_writes']
            self.assertEqual(total, e['step'])
            self.assertGreaterEqual(e['messages'], previous_messages)
            previous_messages = e['messages']
            self.assertEqual(e['online'], sum(n['up'] for n in e['nodes']))
            self.assertEqual(e['divergent'], sum(n['lag'] > 0 for n in e['nodes']))
            self.assertEqual(e['version'] is None, e['acks'] == 0)

