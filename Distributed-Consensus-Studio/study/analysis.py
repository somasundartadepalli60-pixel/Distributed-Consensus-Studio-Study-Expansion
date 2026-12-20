"""Analysis of real simulator outputs, repetitions and objective violations."""
from collections import defaultdict, Counter
from statistics import mean, median, stdev
from math import sqrt
from .design import configurations, digest, numeric, validate_design, canonical
from .trace import diagnose, paired_metrics

def summarize(values):
    if not values:
        return {'count':0,'mean':None,'median':None,'min':None,'max':None,
                'sd':None,'approximate_95_interval':None}
    center=mean(values)
    spread=stdev(values) if len(values)>1 else None
    half=1.96*spread/sqrt(len(values)) if spread is not None else None
    return {'count':len(values),'mean':center,'median':median(values),
            'min':min(values),'max':max(values),'sd':spread,
            'approximate_95_interval':[center-half,center+half] if half is not None else None}

def assess(metrics,objectives):
    rows=[]
    for spec in objectives:
        value=metrics.get(spec['metric'])
        threshold=spec['target']
        if not numeric(value):
            passed=False
            gap=None
        else:
            gap=max(0,threshold-value if spec['direction']=='min' else value-threshold)
            passed=gap==0
        rows.append({**spec,'value':value,'passed':passed,'gap':gap})
    return rows

def execute(raw,modes):
    plan=validate_design(raw,modes)
    mode=modes[plan['mode']]
    runs=[]
    total_bytes=0
    for index,item in enumerate(configurations(plan,mode),1):
        try:
            output=mode.run(item['configuration'])
            metrics=mode.metrics(output)
            selected={name:metrics.get(name) for name in mode.metric_names}
            if any(value is not None and not numeric(value) for value in selected.values()):
                raise ValueError('Simulator returned a nonnumeric metric')
            checks=assess(selected,plan['objectives'])
            # Retain complete configuration and summary, not huge duplicated traces.
            result={**item,'index':index,'metrics':selected,'checks':checks,
                    'passed':all(x['passed'] for x in checks),'output_hash':digest(output)}
        except (ValueError,TypeError,KeyError,IndexError,OverflowError,AttributeError) as exc:
            result={**item,'index':index,'metrics':{},'checks':[],'passed':False,
                    'error':str(exc)[:300]}
        total_bytes+=len(canonical(result).encode())
        if total_bytes>2_000_000:
            raise ValueError('Study exceeds result storage limit; use smaller inputs')
        runs.append(result)
    variants=aggregate(runs,mode.metric_names)
    return {'plan':plan,'runs':runs,'variants':variants,'factor_effects':factor_effects(runs,plan),
            'failed_runs':sum('error' in run for run in runs),
            'passed_runs':sum(run['passed'] for run in runs),
            'study_hash':digest(plan),'interval_note':'Normal approximation; small samples and dependent simulation seeds can make intervals unreliable.'}

def aggregate(runs,names):
    groups=defaultdict(list)
    for run in runs:
        groups[run['variant']].append(run)
    results=[]
    for key,group in groups.items():
        stats={name:summarize([run['metrics'][name] for run in group
                              if numeric(run['metrics'].get(name))]) for name in names}
        failed=Counter(check['metric'] for run in group for check in run['checks'] if not check['passed'])
        results.append({'variant':key,'changes':group[0]['changes'],'runs':len(group),
                        'passed':sum(run['passed'] for run in group),'errors':sum('error' in run for run in group),
                        'feasible':all(run['passed'] for run in group),'metrics':stats,
                        'objective_failures':dict(failed)})
    return sorted(results,key=lambda row:(not row['feasible'],-row['passed'],row['variant']))

def factor_effects(runs,plan):
    """Descriptive mean shifts; factorial interactions are not causal estimates."""
    output=[]
    for factor in plan['factors']:
        path=factor['path']
        groups=defaultdict(list)
        for run in runs:
            if 'error' in run:
                continue
            from .design import locate
            value=locate(run['configuration'],path)
            groups[canonical(value)].append(run)
        for level,group in groups.items():
            names=sorted({key for run in group for key in run['metrics']})
            output.append({'path':path,'level':level,'runs':len(group),
                           'metrics':{name:summarize([r['metrics'][name] for r in group
                                                      if numeric(r['metrics'].get(name))]) for name in names}})
    return output

def compare_reports(first,second):
    if first['plan']['mode']!=second['plan']['mode']:
        raise ValueError('Compare studies in the same mode')
    a=report_summary(first)
    b=report_summary(second)
    rows=[]
    for metric in sorted(set(a)&set(b)):
        left=a[metric]['mean']
        right=b[metric]['mean']
        if left is None or right is None:
            continue
        rows.append({'metric':metric,'first_mean':left,'second_mean':right,
                     'difference':right-left,'relative_percent':100*(right-left)/abs(left) if left else None,
                     'first_count':a[metric]['count'],'second_count':b[metric]['count']})
    return {'metrics':rows,'first_hash':first['study_hash'],'second_hash':second['study_hash'],
            'paired':paired_metrics(first,second),
            'note':'Unpaired descriptive comparison across the submitted configurations.'}

def report_summary(report):
    pairs=defaultdict(list)
    for run in report['runs']:
        for key,value in run['metrics'].items():
            if numeric(value):
                pairs[key].append(value)
    return {key:summarize(values) for key,values in pairs.items()}

def replay(report,index,modes):
    if type(index) is not int or not 1<=index<=len(report['runs']):
        raise ValueError('Run index is invalid')
    selected=report['runs'][index-1]
    mode=modes[report['plan']['mode']]
    result=mode.run(selected['configuration'])
    return {'index':index,'matches':digest(result)==selected.get('output_hash'),
            'result':result,'diagnostics':diagnose(result),'output_hash':digest(result)}

def regression(report, rules, modes):
    if not isinstance(rules,list) or not 1<=len(rules)<=12:
        raise ValueError('Provide 1–12 regression rules')
    from .design import parse_objective
    objectives=[parse_objective(row) for row in rules]
    names=set(modes[report['plan']['mode']].metric_names)
    if any(rule['metric'] not in names for rule in objectives):
        raise ValueError('Unknown regression metric')
    checks=[]
    for run in report['runs']:
        outcomes=assess(run['metrics'],objectives)
        checks.append({'index':run['index'],'passed':all(item['passed'] for item in outcomes),'checks':outcomes})
    return {'passed':all(row['passed'] for row in checks),'runs':checks}
