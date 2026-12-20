"""Data-driven regression suite; original source identifiers are stored in the manifest."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio_shared.test_loader import register_cases
from engine import simulate, compare, config, Cluster, workload, POLICIES
import unittest


def assert_round_accounting(self, c, events, s):
    self.assertEqual(len(events), c['steps'])
    self.assertEqual(s['reads'] + s['writes'] + s['blocked_reads'] + s['blocked_writes'], c['steps'])
    self.assertEqual(s['availability'], round(100 * (s['writes'] + s['reads']) / c['steps'], 2))
    self.assertLessEqual(s['stale_reads'], s['reads'])
    self.assertEqual(s['divergent'], events[-1]['divergent'])
    self.assertEqual(s['elections'], events[-1]['elections'])
    self.assertEqual(s['messages'], events[-1]['messages'])
    previous_messages = previous_term = previous_commit = 0
    for i, e in enumerate(events, 1):
        self.assertEqual(e['step'], i)
        self.assertEqual(len(e['nodes']), c['nodes'])
        self.assertEqual(e['online'], sum((n['up'] for n in e['nodes'])))
        self.assertEqual(e['divergent'], sum((n['lag'] > 0 for n in e['nodes'])))
        self.assertEqual(e['reads'] + e['writes'] + e['blocked_reads'] + e['blocked_writes'], i)
        self.assertGreaterEqual(e['messages'], previous_messages)
        self.assertGreaterEqual(e['term'], previous_term)
        self.assertGreaterEqual(e['committed'], previous_commit)
        self.assertLessEqual(e['acks'], e['online'])
        self.assertEqual(e['version'] is None, e['acks'] == 0)
        for n in e['nodes']:
            self.assertEqual(len(n['versions']), c['keys'])
            self.assertTrue(all((0 <= v <= i for v in n['versions'])))
            self.assertEqual(n['log_length'], len(n['log_versions']))
            self.assertEqual(n['log_versions'], sorted(set(n['log_versions'])))
        previous_messages, previous_term, previous_commit = (e['messages'], e['term'], e['committed'])


def assert_leader_acknowledgements(self, c, events, s):
    majority = c['nodes'] // 2 + 1
    for e in events:
        leaders = [n for n in e['nodes'] if n['role'] == 'leader']
        self.assertEqual(len(leaders), int(e['leader'] is not None))
        if e['acks']:
            self.assertGreaterEqual(sum((n['up'] and n['group'] == leaders[0]['group'] for n in e['nodes'])), majority)
        if e['acks'] and e['operation'] == 'write':
            needed = 1 if c['strategy'] == 'async' else majority if c['strategy'] == 'majority' else c['nodes']
            self.assertGreaterEqual(e['acks'], needed)
    if c['strategy'] != 'async':
        self.assertEqual(s['lost_writes'], 0)
        self.assertEqual(s['stale_reads'], 0)


def case_0000(self, _case_values):
    c = _case_values[0]
    result = simulate(c)
    events = result['events']
    s = result['summary']
    assert_round_accounting(self, c, events, s)
    assert_leader_acknowledgements(self, c, events, s)
    committed = []
    self.assertEqual(s['committed'], s['writes'])
    for e in events:
        if e['operation'] == 'write' and e['acks']:
            committed.append(e['step'])
        self.assertEqual(e['committed'], len(committed))
        for n in e['nodes']:
            self.assertEqual(n['log_versions'], committed[:n['log_length']])


def case_0001(self, _case_values):
    c = _case_values[0]
    result = simulate(c)
    events = result['events']
    s = result['summary']
    assert_round_accounting(self, c, events, s)
    r, w = (s['read_quorum'], s['write_quorum'])
    self.assertEqual(s['quorum_overlap'], r + w > c['nodes'])
    self.assertEqual(s['elections'], 0)
    self.assertEqual(s['term'], 0)
    for e in events:
        self.assertIsNone(e['leader'])
        self.assertEqual(sum((n['role'] == 'leader' for n in e['nodes'])), 0)
        if e['acks']:
            self.assertEqual(e['acks'], w if e['operation'] == 'write' else r)
    if s['quorum_overlap']:
        self.assertEqual(s['stale_reads'], 0)


def case_0002(self, _case_values):
    c = _case_values[0]
    result = simulate(c)
    events = result['events']
    s = result['summary']
    assert_round_accounting(self, c, events, s)
    assert_leader_acknowledgements(self, c, events, s)


def case_0003(self, _case_values):
    r = simulate(_case_values[0])
    s = r['summary']
    self.assertEqual(len(r['events']), 80)
    previous_messages = 0
    for e in r['events']:
        total = e['writes'] + e['blocked_writes'] + e['reads'] + e['blocked_reads']
        self.assertEqual(total, e['step'])
        self.assertLessEqual(e['stale_reads'], e['reads'])
        self.assertGreaterEqual(e['messages'], previous_messages)
        self.assertEqual(e['online'], sum((n['up'] for n in e['nodes'])))
        self.assertEqual(e['divergent'], sum((n['lag'] > 0 for n in e['nodes'])))
        previous_messages = e['messages']
    expected = round(100 * (s['reads'] + s['writes']) / 80, 2)
    self.assertEqual(s['availability'], expected)


def case_0004(self, _case_values):
    cfg = _case_values[0]
    results = compare(cfg)
    self.assertEqual([x['strategy'] for x in results], _case_values[1])
    for item in results:
        expected = simulate(dict(cfg, strategy=item['strategy']))['summary']
        self.assertEqual(item['summary'], expected)
    self.assertEqual(results, compare(cfg))


def case_0005(self, _case_values):
    r = simulate(_case_values[0])
    previous = 0
    committed_versions = []
    for e in r['events']:
        self.assertGreaterEqual(e['committed'], previous)
        self.assertEqual(e['committed'], e['writes'])
        if e['committed'] > previous:
            committed_versions.append(e['step'])
        for node in e['nodes']:
            log = node['log_versions']
            self.assertEqual(log, committed_versions[:len(log)])
            self.assertEqual(len(log), node['log_length'])
        previous = e['committed']
    self.assertEqual(r['summary']['committed'], previous)


def case_0006(self, _case_values):
    r = simulate(_case_values[0])
    events = r['events']
    self.assertIn('Network partition created', events[11]['notice'])
    self.assertIn('Cluster healed', events[35]['notice'])
    for e in events[11:35]:
        self.assertEqual(len({n['group'] for n in e['nodes']}), 2)
        if e['leader'] is not None:
            leader = e['nodes'][e['leader']]
            members = [n for n in e['nodes'] if n['up'] and n['group'] == leader['group']]
            self.assertGreaterEqual(len(members), _case_values[1])
    for e in events[35:]:
        self.assertTrue(all((n['up'] and n['group'] == 0 for n in e['nodes'])))


def case_0007(self, _case_values):
    r = simulate(_case_values[0])
    events = r['events']
    self.assertIn('Network partition created', events[11]['notice'])
    self.assertIn('Cluster healed', events[35]['notice'])
    for e in events[11:35]:
        self.assertEqual(len({n['group'] for n in e['nodes']}), 2)
        if e['leader'] is not None:
            leader = e['nodes'][e['leader']]
            members = [n for n in e['nodes'] if n['up'] and n['group'] == leader['group']]
            self.assertGreaterEqual(len(members), _case_values[1])
    for e in events[35:]:
        self.assertTrue(all((n['up'] and n['group'] == 0 for n in e['nodes'])))
    self.assertEqual(events[34]['writes'], events[10]['writes'])
    self.assertEqual(events[34]['blocked_writes'] - events[10]['blocked_writes'], 24)


def case_0008(self, _case_values):
    c = config(_case_values[0])
    cluster = Cluster(c)
    self.assertEqual(cluster.quorum_sizes(), _case_values[1])
    s = simulate(c)['summary']
    self.assertEqual(s['read_quorum'], _case_values[2])
    self.assertEqual(s['write_quorum'], _case_values[3])
    self.assertEqual(s['quorum_overlap'], _case_values[4])
    self.assertEqual(s['elections'], 0)
    self.assertEqual(s['term'], 0)


def case_0009(self, _case_values):
    r = simulate(_case_values[0])
    events = r['events']
    self.assertFalse(events[11]['nodes'][0]['up'])
    self.assertNotEqual(events[11]['leader'], 0)
    self.assertEqual(events[11]['online'], _case_values[1])
    self.assertGreaterEqual(events[11]['elections'], 1)
    self.assertGreaterEqual(events[11]['term'], 2)
    self.assertTrue(all((n['up'] for n in events[35]['nodes'])))
    self.assertEqual(events[35]['online'], _case_values[2])
    self.assertEqual(r['summary']['lost_writes'], 0)


def case_0010(self, _case_values):
    cfg = _case_values[0]
    first = simulate(cfg)
    second = simulate(cfg)
    self.assertEqual(first, second)
    self.assertEqual(workload(config(cfg)), workload(config(cfg)))
    self.assertEqual([e['step'] for e in first['events']], list(range(1, 101)))


def case_0011(self, _case_values):
    r = simulate(_case_values[0])
    s = r['summary']
    self.assertEqual(s['writes'], 48)
    self.assertEqual(s['blocked_writes'], 0)
    self.assertEqual(s['availability'], 100.0)
    self.assertEqual(s['lost_writes'], 0)
    self.assertEqual(s['elections'], 0)
    self.assertEqual(s['term'], 1)
    self.assertTrue(all((e['online'] == _case_values[1] for e in r['events'])))
    self.assertTrue(all((e['leader'] == 0 for e in r['events'])))


def case_0012(self, _case_values):
    with self.assertRaises(ValueError):
        config(_case_values[0])


def case_0013(self, _case_values):
    items = workload(config(_case_values[0]))
    self.assertEqual(len(items), 100)
    self.assertEqual([x['step'] for x in items], list(range(1, 101)))
    for item in items:
        self.assertIn(item['client'], range(_case_values[1]))
        self.assertIn(item['target'], range(_case_values[2]))
        self.assertIn(item['key'], range(4))
        self.assertEqual(sorted(item['order']), list(range(_case_values[3])))
        self.assertIn(item['fault'], range(100))
    self.assertFalse(any((x['write'] for x in items)))


def case_0014(self, _case_values):
    items = workload(config(_case_values[0]))
    self.assertEqual(len(items), 100)
    self.assertEqual([x['step'] for x in items], list(range(1, 101)))
    for item in items:
        self.assertIn(item['client'], range(_case_values[1]))
        self.assertIn(item['target'], range(_case_values[2]))
        self.assertIn(item['key'], range(4))
        self.assertEqual(sorted(item['order']), list(range(_case_values[3])))
        self.assertIn(item['fault'], range(100))
    self.assertTrue(all((x['write'] for x in items)))


def case_0015(self, _case_values):
    items = workload(config(_case_values[0]))
    self.assertEqual(len(items), 100)
    self.assertEqual([x['step'] for x in items], list(range(1, 101)))
    for item in items:
        self.assertIn(item['client'], range(_case_values[1]))
        self.assertIn(item['target'], range(_case_values[2]))
        self.assertIn(item['key'], range(4))
        self.assertEqual(sorted(item['order']), list(range(_case_values[3])))
        self.assertIn(item['fault'], range(100))


def case_0016(self, _case_values):
    result = simulate(dict(mode='consensus', nodes=5, scenario='healthy', write_percent=100, steps=24))
    self.assertEqual(result['summary']['committed'], 24)
    self.assertEqual(result['summary']['availability'], 100)
    self.assertEqual(result['summary']['lost_writes'], 0)
    self.assertEqual(result['summary']['divergent'], 0)


def case_0017(self, _case_values):
    result = simulate(dict(mode='consensus', nodes=5, scenario='partition', write_percent=100, steps=24))
    self.assertGreater(result['summary']['blocked_writes'], 0)
    self.assertGreaterEqual(result['summary']['elections'], 1)
    self.assertEqual(result['summary']['lost_writes'], 0)
    self.assertTrue(all((e['acks'] >= 3 for e in result['events'] if e['version'] is not None)))


def case_0018(self, _case_values):
    result = simulate(dict(mode='consensus', strategy='all', nodes=5, scenario='partition', steps=24, write_percent=100))
    mid = [e for e in result['events'] if 6 <= e['step'] < 18]
    self.assertTrue(all((e['acks'] == 0 for e in mid)))


def case_0019(self, _case_values):
    c = dict(mode='quorum', nodes=5, steps=48, scenario='partition', seed=7)
    self.assertGreater(simulate(dict(c, strategy='weak'))['summary']['stale_reads'], 0)
    for strategy in ('balanced', 'strong'):
        r = simulate(dict(c, strategy=strategy))
        self.assertEqual(r['summary']['stale_reads'], 0)
        self.assertTrue(r['summary']['quorum_overlap'])


def case_0020(self, _case_values):
    c = dict(mode='replication', strategy='async', nodes=5, steps=48, scenario='partition', seed=7)
    self.assertGreater(simulate(c)['summary']['lost_writes'], 0)
    self.assertEqual(simulate(dict(c, strategy='majority'))['summary']['lost_writes'], 0)


def case_0021(self, _case_values):
    for mode in POLICIES:
        c = dict(mode=mode, scenario='chaos', seed=99)
        self.assertEqual(simulate(c), simulate(c))


def case_0022(self, _case_values):
    for mode in POLICIES:
        c = config(dict(mode=mode))
        traces = [workload(dict(c, strategy=s)) for s in POLICIES[mode]]
        self.assertTrue(all((t == traces[0] for t in traces)))
        self.assertEqual(len(compare(c)), len(POLICIES[mode]))


def case_0023(self, _case_values):
    for c in [None, {'nodes': True}, {'nodes': 10}, {'mode': 'invalid'}, {'seed': -1}, {'steps': 0}, {'scenario': 'external'}, {'mode': 'quorum', 'read_quorum': 0}, {'mode': 'consensus', 'strategy': 'async'}, {'keys': 20}]:
        with self.subTest(c=c), self.assertRaises((ValueError, TypeError)):
            config(c)


def case_0024(self, _case_values):
    c = Cluster(config(dict(mode='consensus')))
    for n in c.nodes[1:]:
        n.up = False
    self.assertIn('no majority', c.elect())
    self.assertIsNone(c.leader)
    self.assertEqual(c.leader_operation(dict(client=0, key=0, step=1, write=True))[2], 0)


class ConsolidatedRegression(unittest.TestCase):
    """Original test cases, one independently reported result per scenario."""
    pass

register_cases(ConsolidatedRegression, globals(), Path(__file__).with_name("consolidated_cases.json"))
