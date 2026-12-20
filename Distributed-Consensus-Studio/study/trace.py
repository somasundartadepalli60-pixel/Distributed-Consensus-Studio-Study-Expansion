"""Trace diagnostics for the original simulator output, without executing extra work."""
from collections import Counter,defaultdict
from statistics import mean,median
from .design import numeric

def trace_rows(output):
    for key in ('timeline','events','steps','processes'):
        rows=output.get(key)
        if isinstance(rows,list) and all(isinstance(row,dict) for row in rows):
            return key,rows
    return None,[]

def row_clock(row,index):
    for key in ('tick','step','start'):
        if numeric(row.get(key)):
            return row[key]
    return index+1

def numeric_fields(rows):
    names=Counter()
    for row in rows:
        names.update(key for key,value in row.items() if numeric(value))
    return sorted(key for key,count in names.items() if count>=max(1,len(rows)//2))

def points_for(rows,field):
    return [{'index':i,'time':row_clock(row,i),'value':row[field]}
            for i,row in enumerate(rows) if numeric(row.get(field))]

def outliers(points):
    values=[point['value'] for point in points]
    if len(values)<5:
        return []
    center=median(values)
    mad=median(abs(v-center) for v in values)
    if mad==0:
        return []
    return [{**point,'robust_z':.67449*(point['value']-center)/mad}
            for point in points if abs(.67449*(point['value']-center)/mad)>3.5]

def describe_series(points):
    values=[p['value'] for p in points]
    if not values:
        return None
    return {'count':len(values),'mean':mean(values),'median':median(values),
            'min':min(values),'max':max(values),'first':values[0],'last':values[-1],
            'net_change':values[-1]-values[0],'outliers':outliers(points)[:100]}

def transitions(rows,field):
    result=Counter()
    previous=None
    for row in rows:
        value=row.get(field)
        if not isinstance(value,(str,bool)):
            continue
        if previous is not None and previous!=value:
            result[(str(previous),str(value))]+=1
        previous=value
    return [{'from':a,'to':b,'count':count} for (a,b),count in result.most_common(50)]

def classify(rows):
    descriptions=Counter()
    for row in rows:
        for key in ('action','status','notice','operation'):
            value=row.get(key)
            if isinstance(value,str) and value:
                descriptions[(key,value[:160])]+=1
    return [{'field':key,'value':value,'count':count}
            for (key,value),count in descriptions.most_common(100)]

def diagnose(output):
    if not isinstance(output,dict):
        return {'trace_type':None,'rows':0,'series':{},'event_counts':[],'transitions':{}}
    key,rows=trace_rows(output)
    series={}
    for field in numeric_fields(rows):
        points=points_for(rows,field)
        stats=describe_series(points)
        if stats is not None:
            series[field]={'statistics':stats,'points':points[:500]}
    return {'trace_type':key,'rows':len(rows),'series':series,'event_counts':classify(rows),
            'transitions':{field:transitions(rows,field) for field in ('status','action','operation')},
            'note':'Trace diagnostics describe simulated values. Outliers use median absolute deviation; a zero MAD is not scored.'}

def paired_metrics(first,second):
    """Match exact factor level and seed keys; avoid claiming unpaired data are paired."""
    from .design import canonical
    def key(row):
        return canonical([row['changes'],row['seed']])
    left={key(row):row for row in first['runs'] if not row.get('error')}
    right={key(row):row for row in second['runs'] if not row.get('error')}
    pairs=sorted(set(left)&set(right))
    changes=defaultdict(list)
    for pair in pairs:
        a,b=left[pair]['metrics'],right[pair]['metrics']
        for metric in set(a)&set(b):
            if numeric(a[metric]) and numeric(b[metric]):
                changes[metric].append(b[metric]-a[metric])
    return {'matched_runs':len(pairs),'first_unmatched':len(left)-len(pairs),'second_unmatched':len(right)-len(pairs),
            'metrics':[{'metric':name,'mean_difference':mean(values),'better_for_larger':sum(v>0 for v in values),
                        'smaller':sum(v<0 for v in values),'unchanged':sum(v==0 for v in values)}
                       for name,values in sorted(changes.items())],
            'note':'Matching factor levels and seed labels does not establish identical underlying workloads.'}
