"""Tick-based, deterministic distributed database educational models.

No real nodes, sockets, database replication or production consensus implementation.
"""
import random
from dataclasses import dataclass, field

POLICIES = {
    'replication': ('async','majority','all'),
    'quorum': ('weak','balanced','strong','custom'),
    'consensus': ('majority','all'),
}
SCENARIOS = ('healthy','crash','partition','chaos')

def integer(data,key,default,low,high):
    val=data.get(key,default)
    if type(val) is not int or not low<=val<=high:
        raise ValueError(f'{key} must be in [{low}, {high}]')
    return val

def option(data,key,default,choices):
    val=data.get(key,default)
    if val not in choices:
        raise ValueError(f'Invalid {key}')
    return val

def config(data):
    if not isinstance(data,dict):
        raise ValueError('Expected JSON object')
    mode=option(data,'mode','replication',POLICIES)
    n=integer(data,'nodes',5,3,9)
    policy=option(data,'strategy',POLICIES[mode][0],POLICIES[mode])
    c=dict(mode=mode,strategy=policy,nodes=n,
           steps=integer(data,'steps',48,8,150),
           seed=integer(data,'seed',7,0,2**32-1),
           scenario=option(data,'scenario','partition',SCENARIOS),
           write_percent=integer(data,'write_percent',55,0,100),
           repair_interval=integer(data,'repair_interval',4,1,30),
           keys=integer(data,'keys',3,1,8))
    if mode=='quorum':
        m=n//2+1
        r=integer(data,'read_quorum',m,1,n)
        w=integer(data,'write_quorum',m,1,n)
        c.update(read_quorum=r,write_quorum=w)
    return c

@dataclass
class Node:
    id: int
    up: bool = True
    group: int = 0
    data: dict = field(default_factory=dict)
    log: list = field(default_factory=list)

def workload(c):
    rng=random.Random(c['seed'])
    result=[]
    for t in range(1,c['steps']+1):
        result.append(dict(step=t,
                           write=rng.randrange(100)<c['write_percent'],
                           key=rng.randrange(c['keys']),
                           client=rng.randrange(c['nodes']),
                           order=rng.sample(range(c['nodes']),c['nodes']),
                           fault=rng.randrange(100),
                           target=rng.randrange(c['nodes'])))
    return result

class Cluster:
    def __init__(self,c):
        self.c=c
        self.nodes=[Node(i) for i in range(c['nodes'])]
        self.majority=c['nodes']//2+1
        self.leader=0 if c['mode']!='quorum' else None
        self.term=1 if self.leader is not None else 0
        self.latest={}
        self.acknowledged=set()
        self.committed=[]
        self.events=[]
        self.metrics=dict(writes=0,blocked_writes=0,reads=0,blocked_reads=0,
                          stale_reads=0,messages=0,elections=0,repairs=0,
                          lost_writes=0)
    def component(self,node):
        if node is None or not self.nodes[node].up:
            return []
        return [n for n in self.nodes if n.up and n.group==self.nodes[node].group]
    def groups(self):
        return [self.component(n.id) for n in self.nodes if n.up and
                n.id==min(x.id for x in self.component(n.id))]
    def fault(self,item):
        t=item['step']
        n=self.c['nodes']; end=self.c['steps']
        a=end//4; b=3*end//4
        scenario=self.c['scenario']
        if t==a and scenario=='crash':
            target=self.leader if self.leader is not None else 0
            self.nodes[target].up=False
            return f'N{target} crashed'
        if t==a and scenario=='partition':
            for x in self.nodes:
                x.group=int(x.id>=n//2)
            return 'Network partition created'
        if t==b and scenario in ('crash','partition','chaos'):
            for x in self.nodes:
                x.up=True; x.group=0
            return 'Cluster healed'
        if scenario=='chaos' and 2<=t<b:
            x=self.nodes[item['target']]
            if item['fault']<16:
                x.up=False
                return f'N{x.id} crashed'
            if item['fault']<32:
                x.up=True
                return f'N{x.id} recovered'
            if item['fault']<40:
                for node in self.nodes:
                    node.group=int(node.id>=n//2)
                return 'Network partition created'
            if item['fault']<47:
                for node in self.nodes:
                    node.group=0
                return 'Network healed'
        return ''
    def elect(self):
        if self.c['mode']=='quorum':
            return ''
        # Leaders may remain alive but cannot serve from minority components.
        if len(self.component(self.leader))>=self.majority:
            return ''
        majority_groups=[g for g in self.groups() if len(g)>=self.majority]
        if not majority_groups:
            if self.leader is not None:
                self.leader=None
                return 'Leader unavailable (no majority)'
            return ''
        group=majority_groups[0]
        candidate=max(group,key=lambda n:(len(n.log),n.log[-1][0] if n.log else 0,-n.id))
        self.leader=candidate.id
        self.term+=1
        self.metrics['elections']+=1
        self.metrics['messages']+=2*(len(group)-1)
        return f'N{candidate.id} elected in term {self.term}'
    def replicate(self,source,targets):
        for n in targets:
            if n.id==source.id:
                continue
            self.metrics['messages']+=2
            if n.log!=source.log:
                n.log=list(source.log)
                n.data=dict(source.data)
                self.metrics['repairs']+=1
    def quorum_sizes(self):
        strategy=self.c['strategy']
        n=self.c['nodes']
        if strategy=='weak':
            return 1,1
        if strategy=='balanced':
            return self.majority,self.majority
        if strategy=='strong':
            return 1,n
        return self.c['read_quorum'],self.c['write_quorum']
    def repair(self):
        if self.c['mode']=='quorum':
            for group in self.groups():
                for key in range(self.c['keys']):
                    newest=max((n.data.get(key,(0,0)) for n in group),default=(0,0))
                    for n in group:
                        if n.data.get(key,(0,0))<newest:
                            n.data[key]=newest
                            self.metrics['repairs']+=1
                            self.metrics['messages']+=1
        elif self.leader is not None:
            self.replicate(self.nodes[self.leader],self.component(self.leader))
    def leader_operation(self,item):
        client=self.nodes[item['client']]
        group=self.component(self.leader)
        reachable=any(n.id==client.id for n in group)
        key=item['key']; version=item['step']
        if not reachable or len(group)<self.majority:
            metric='blocked_writes' if item['write'] else 'blocked_reads'
            self.metrics[metric]+=1
            return 'Blocked: no reachable majority leader',None,0
        leader=self.nodes[self.leader]
        if not item['write']:
            value=leader.data.get(key,(0,0))
            self.metrics['reads']+=1
            self.metrics['messages']+=2
            if value[0]<self.latest.get(key,(0,0))[0]:
                self.metrics['stale_reads']+=1
            return f'Read K{key} at version {value[0]}',value[0],1
        policy=self.c['strategy']
        required=1 if policy=='async' else self.majority if policy=='majority' else self.c['nodes']
        if len(group)<required:
            self.metrics['blocked_writes']+=1
            return f'Write blocked: need {required} acknowledgements',None,0
        # First entry field is globally unique operation version.
        entry=(version,key,version*10)
        leader.log.append(entry)
        leader.data[key]=(version,version*10)
        self.latest[key]=(version,version*10)
        self.acknowledged.add(version)
        self.metrics['writes']+=1
        self.metrics['messages']+=2
        # Sync policies copy the committed prefix to every reachable follower.
        # Async policy acknowledges the leader first; periodic repair copies logs.
        if policy!='async':
            self.replicate(leader,group)
        if self.c['mode']=='consensus':
            self.committed.append(entry)
        return f'Write K{key} acknowledged (v{version})',version,1 if policy=='async' else len(group)
    def quorum_operation(self,item):
        group=self.component(item['client'])
        available={n.id:n for n in group}
        ordered=[available[i] for i in item['order'] if i in available]
        r,w=self.quorum_sizes()
        key=item['key']; version=item['step']
        required=w if item['write'] else r
        if len(ordered)<required:
            self.metrics['blocked_writes' if item['write'] else 'blocked_reads']+=1
            return f'Blocked: need {required} replicas',None,0
        targets=ordered[:required]
        self.metrics['messages']+=2*required
        if item['write']:
            val=(version,version*10)
            for n in targets:
                n.data[key]=val
            self.latest[key]=val
            self.acknowledged.add(version)
            self.metrics['writes']+=1
            return f'Quorum write K{key} (v{version})',version,required
        val=max(n.data.get(key,(0,0)) for n in targets)
        self.metrics['reads']+=1
        if val[0]<self.latest.get(key,(0,0))[0]:
            self.metrics['stale_reads']+=1
        # Read repair only among contacted replicas.
        for n in targets:
            if n.data.get(key,(0,0))<val:
                n.data[key]=val
                self.metrics['repairs']+=1
                self.metrics['messages']+=1
        return f'Quorum read K{key} (v{val[0]})',val[0],required
    def record(self,item,action,version,acks,notice):
        if self.leader is not None:
            known={e[0] for e in self.nodes[self.leader].log}
            self.metrics['lost_writes']=len(self.acknowledged-known)
        states=[]
        for n in self.nodes:
            differing=sum(n.data.get(k,(0,0))!=self.latest.get(k,(0,0)) for k in range(self.c['keys']))
            states.append(dict(id=n.id,up=n.up,group=n.group,
                               role='leader' if n.id==self.leader else 'replica',
                               versions=[n.data.get(k,(0,0))[0] for k in range(self.c['keys'])],
                               log_length=len(n.log),lag=differing,
                               log_versions=[e[0] for e in n.log]))
        if self.c['mode']=='consensus':
            # Check our atomic-round model's safety invariant at each tick.
            assert all(n.log==self.committed[:len(n.log)] for n in self.nodes)
        self.events.append(dict(step=item['step'],action=action,notice=notice,version=version,
                                acks=acks,client=item['client'],key=item['key'],
                                operation='write' if item['write'] else 'read',
                                leader=self.leader,term=self.term,
                                online=sum(n.up for n in self.nodes),
                                divergent=sum(n['lag']>0 for n in states),
                                committed=len(self.committed),nodes=states,**self.metrics))
    def run(self):
        for item in workload(self.c):
            notice=[self.fault(item),self.elect()]
            if item['step']%self.c['repair_interval']==0:
                self.repair()
                notice.append('Periodic reconciliation')
            method=self.quorum_operation if self.c['mode']=='quorum' else self.leader_operation
            action,version,acks=method(item)
            self.record(item,action,version,acks,' · '.join(x for x in notice if x))
        summary=dict(self.metrics)
        summary['availability']=round(100*(summary['reads']+summary['writes'])/self.c['steps'],2)
        summary['divergent']=self.events[-1]['divergent']
        summary['committed']=len(self.committed)
        summary['term']=self.term
        if self.c['mode']=='quorum':
            r,w=self.quorum_sizes()
            summary.update(read_quorum=r,write_quorum=w,quorum_overlap=r+w>self.c['nodes'])
        return dict(config=self.c,summary=summary,events=self.events)

def simulate(data):
    return Cluster(config(data)).run()

def compare(data):
    c=config(data)
    return [dict(strategy=p,summary=simulate(dict(c,strategy=p))['summary']) for p in POLICIES[c['mode']]]
