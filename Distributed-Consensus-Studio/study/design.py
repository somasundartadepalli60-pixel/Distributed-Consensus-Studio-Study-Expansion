"""Bounded factor designs and reproducible configuration changes."""
from copy import deepcopy
from itertools import product
import json
import math
from hashlib import sha256

MAX_RUNS = 48
MAX_FACTORS = 6
MAX_VALUES = 12
MAX_REPEATS = 10

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)

def digest(value):
    return sha256(canonical(value).encode('utf-8')).hexdigest()

def validate_json(value, depth=0):
    if depth > 12:
        raise ValueError('Configuration nesting exceeds 12 levels')
    if isinstance(value, dict):
        if len(value)>100 or any(not isinstance(k,str) or len(k)>120 for k in value):
            raise ValueError('Invalid configuration object')
        for child in value.values():
            validate_json(child,depth+1)
    elif isinstance(value,list):
        if len(value)>600:
            raise ValueError('Array exceeds size limit')
        for child in value:
            validate_json(child,depth+1)
    elif isinstance(value,str):
        if len(value)>4000:
            raise ValueError('Text value exceeds limit')
    elif type(value) is float:
        if not math.isfinite(value):
            raise ValueError('Non-finite number')
    elif type(value) is int:
        if abs(value)>2**53-1:
            raise ValueError('Integer exceeds safe JSON range')
    elif value is not None and type(value) is not bool:
        raise ValueError('Unsupported data type')

def locate(root,path):
    """Use JSON Pointer syntax; array positions must already exist."""
    if not isinstance(path,str) or not path.startswith('/') or len(path)>250:
        raise ValueError('Use a JSON pointer such as /workers or /stages/0/duration')
    parts=path[1:].split('/')
    if len(parts)>12:
        raise ValueError('Factor path too deep')
    current=root
    for token in parts:
        token=token.replace('~1','/').replace('~0','~')
        if isinstance(current,list):
            if not token.isdecimal() or not 0<=int(token)<len(current):
                raise ValueError('Unknown array index: '+token)
            current=current[int(token)]
        elif isinstance(current,dict) and token in current:
            current=current[token]
        else:
            raise ValueError('Unknown configuration path: '+path)
    return current

def replace(root,path,value):
    locate(root,path)
    parts=path[1:].split('/')
    parent=root if len(parts)==1 else locate(root,'/'+('/'.join(parts[:-1])))
    key=parts[-1].replace('~1','/').replace('~0','~')
    if isinstance(parent,list):
        parent[int(key)]=deepcopy(value)
    else:
        parent[key]=deepcopy(value)

def numeric(value):
    return type(value) in (int,float) and math.isfinite(value)

def valid_name(value, max_length=100):
    if not isinstance(value,str) or not value.strip() or len(value)>max_length:
        raise ValueError('A bounded, nonblank name is required')
    return value.strip()

def parse_objective(row):
    if not isinstance(row,dict) or set(row)!={'metric','direction','target'}:
        raise ValueError('Objective requires metric, direction and target')
    metric=valid_name(row['metric'])
    if row['direction'] not in ('min','max') or not numeric(row['target']):
        raise ValueError('Invalid objective direction or threshold')
    return {'metric':metric,'direction':row['direction'],'target':row['target']}

def parse_factor(base,row):
    if not isinstance(row,dict) or set(row)!={'path','values'}:
        raise ValueError('Factor requires path and values')
    reference=locate(base,row['path'])
    values=row['values']
    if not isinstance(values,list) or not 1<=len(values)<=MAX_VALUES:
        raise ValueError('Factor requires 1–12 levels')
    for value in values:
        validate_json(value)
        if reference is not None and type(reference) is not type(value):
            if not (numeric(reference) and numeric(value)):
                raise ValueError('Factor levels must match the configuration field type')
    if len(set(map(canonical,values)))!=len(values):
        raise ValueError('Duplicate factor levels')
    return {'path':row['path'],'values':deepcopy(values)}

def combinations(factors,method):
    if method=='factorial':
        return [dict(zip((f['path'] for f in factors),values))
                for values in product(*(f['values'] for f in factors))]
    if method=='one-at-a-time':
        return [{}]+[{f['path']:v} for f in factors for v in f['values']]
    raise ValueError('Unknown design method')

def validate_design(raw, modes):
    validate_json(raw)
    if not isinstance(raw,dict):
        raise ValueError('Study must be an object')
    required={'title','mode','baseline','factors','seeds','method','objectives'}
    if set(raw)!=required:
        raise ValueError('Study requires '+', '.join(sorted(required)))
    title=valid_name(raw['title'])
    mode=raw['mode']
    if not isinstance(mode,str) or mode not in modes:
        raise ValueError('Unknown simulation mode')
    baseline=raw['baseline']
    if not isinstance(baseline,(dict,list)):
        raise ValueError('Baseline must be an object or array')
    factors=raw['factors']
    if not isinstance(factors,list) or len(factors)>MAX_FACTORS:
        raise ValueError('At most six factors')
    factors=[parse_factor(baseline,row) for row in factors]
    paths=[f['path'] for f in factors]
    if len(set(paths))!=len(paths) or any(a!=b and b.startswith(a+'/') for a in paths for b in paths):
        raise ValueError('Factors must address distinct, non-overlapping fields')
    seeds=raw['seeds']
    if not isinstance(seeds,list) or not 1<=len(seeds)<=MAX_REPEATS:
        raise ValueError('Provide 1–10 repetitions')
    if any(type(s) is not int or not 0<=s<=2147483647 for s in seeds) or len(set(seeds))!=len(seeds):
        raise ValueError('Seeds must be distinct bounded integers')
    seed_path=modes[mode].seed_path
    if not seed_path and len(seeds)!=1:
        raise ValueError('Deterministic input mode has no seed parameter; use one repetition')
    if seed_path in paths:
        raise ValueError('Use the seed list rather than a seed factor')
    objectives=raw['objectives']
    if not isinstance(objectives,list) or len(objectives)>12:
        raise ValueError('At most twelve objectives')
    objectives=[parse_objective(row) for row in objectives]
    metric_names=set(modes[mode].metric_names)
    if any(o['metric'] not in metric_names for o in objectives):
        raise ValueError('Objective references an unsupported metric')
    if len({(o['metric'],o['direction']) for o in objectives})!=len(objectives):
        raise ValueError('Duplicate objective')
    if raw['method']=='factorial':
        size=math.prod(len(f['values']) for f in factors)
    elif raw['method']=='one-at-a-time':
        size=1+sum(len(f['values']) for f in factors)
    else:
        raise ValueError('Unknown design method')
    if size*len(seeds)>MAX_RUNS:
        raise ValueError(f'Study exceeds {MAX_RUNS} runs')
    return {'title':title,'mode':mode,'baseline':deepcopy(baseline),'factors':factors,
            'seeds':list(seeds),'method':raw['method'],'objectives':objectives}

def configurations(plan, mode):
    seen=set()
    for changes in combinations(plan['factors'],plan['method']):
        config=deepcopy(plan['baseline'])
        for path,value in changes.items():
            replace(config,path,value)
        signature=digest(config)
        if signature in seen:
            continue
        seen.add(signature)
        for seed in plan['seeds']:
            data=deepcopy(config)
            if mode.seed_path:
                replace(data,mode.seed_path,seed)
            yield {'variant':signature[:16],'changes':changes,'seed':seed,
                   'configuration':data,'configuration_hash':digest(data)}
