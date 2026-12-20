import unittest
from engine import simulate, compare, config, Cluster, workload, POLICIES, Node


class ConsensusRegression(unittest.TestCase):
    def test_election_5_partition_1(self):
        r = simulate({'mode': 'consensus', 'strategy': 'majority', 'nodes': 5, 'scenario': 'partition', 'steps': 48, 'seed': 1})
        previous_term = 0
        for e in r['events']:
            self.assertGreaterEqual(e['term'], previous_term)
            previous_term = e['term']
            leaders = [n for n in e['nodes'] if n['role'] == 'leader']
            self.assertEqual(len(leaders), int(e['leader'] is not None))
            if e['leader'] is not None:
                leader = leaders[0]
                self.assertTrue(leader['up'])
                self.assertGreaterEqual(sum(n['up'] and n['group'] == leader['group'] for n in e['nodes']), 3)
        self.assertGreaterEqual(r['summary']['elections'], 1)

