"""Contract linking a simulator mode to study metrics and example configuration."""
from dataclasses import dataclass
from typing import Callable
from copy import deepcopy

@dataclass(frozen=True)
class Mode:
    title: str
    run: Callable
    metrics: Callable
    metric_names: tuple
    baseline: object
    factors: tuple
    objectives: tuple
    seed_path: str | None='/seed'
    seeds: tuple=(17,42,91)

    def example(self,key):
        return {'title':self.title+' study','mode':key,'baseline':deepcopy(self.baseline),
                'factors':deepcopy(list(self.factors)),'seeds':list(self.seeds) if self.seed_path else [0],
                'method':'factorial','objectives':deepcopy(list(self.objectives))}

    def metadata(self,key):
        return {'id':key,'title':self.title,'metrics':list(self.metric_names),
                'seeded':self.seed_path is not None,'example':self.example(key)}

def factor(path,*values):
    return {'path':path,'values':list(values)}

def target(metric,direction,value):
    return {'metric':metric,'direction':direction,'target':value}

def extract(keys, source=None):
    def metrics(result):
        row=result[source] if source else result
        return {key:row.get(key) for key in keys}
    return metrics
