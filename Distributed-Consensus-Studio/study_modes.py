from study.mode import Mode,factor,target,extract
from engine import simulate,config
keys=('availability','writes','reads','blocked_writes','blocked_reads','stale_reads',
      'messages','elections','repairs','lost_writes','divergent','committed','term')
MODES={}
for name,strategies in {'replication':('async','majority','all'),
                        'quorum':('weak','balanced','strong'),
                        'consensus':('majority','all')}.items():
    MODES[name]=Mode(name.title()+' study',simulate,extract(keys,'summary'),keys,config({'mode':name}),
                     (factor('/strategy',*strategies),factor('/scenario','healthy','partition','chaos')),
                     (target('availability','min',70),target('lost_writes','max',0)))
