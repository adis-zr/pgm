"""Original CLI contract with one explicitly charged structural launch delay.

This is a causal stress control, not a production latency forecast. The frozen
task, seed, accuracy and all CLI/API/worker return boundaries stay unchanged.
"""
import argparse
import json
from pathlib import Path
import time

from pgm.__main__ import main
from pgm.runtime import attempts

p=argparse.ArgumentParser()
p.add_argument('--freeze',type=Path,required=True)
p.add_argument('--out',type=Path,required=True)
p.add_argument('--replicate',type=int,required=True)
p.add_argument('--delay',type=float,required=True)
a=p.parse_args()
config=json.loads(a.freeze.read_text())
index=next(i for i,t in enumerate(config['tasks']) if t['name']=='CSP_12--single2')
task=config['tasks'][index]
job=next(j for j in config['jobs'] if j['task']==index and j['replicate']==a.replicate and j['arm']=='CANDIDATE')
real=attempts.subprocess.Popen
injections=[]
def launch(command,*args,**kwargs):
    if '--job' in command and command[command.index('--job')+1]=='0-structural':
        started=time.monotonic();time.sleep(a.delay)
        injections.append(dict(requested_s=a.delay,charged_s=time.monotonic()-started))
    return real(command,*args,**kwargs)
attempts.subprocess.Popen=launch
argv=['--input',task['model'],'--output',str(a.out),'--budget',str(task['pgm_seconds']),
      '--memory-mib','3072','--epsilon',task['epsilon'],'--delta',task['delta'],
      '--mode',task['mode'],'--seed',str(job['seed'])]
for v,s in task['queries']:argv+=['--query',f'{v}:{s}']
main(argv)
r=json.loads(a.out.read_text())
Path(str(a.out)+'.injection.json').write_text(json.dumps(dict(injections=injections,argv=argv),indent=2)+'\n')
print(json.dumps(dict(outcome=r['outcome'],published=r['published'],wall_s=r['wall_s'],
    injections=injections,attempts=[{k:t.get(k) for k in ('backend','outcome','wall_s','worker_wall_s','compute_stage','allowance_s')}
                                  for t in r['attempts']]),allow_nan=False))
