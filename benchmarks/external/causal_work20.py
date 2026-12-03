"""Fixed-work and injected-cut diagnostics; never counted as scored completions."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import resource
import time

from pgm.model.uai import load_bound
from pgm.planning.problem import QueryProblem
from pgm.algorithms.block import integrated as I
from pgm.backends.base import memory_policy

p=argparse.ArgumentParser()
p.add_argument('--model',type=Path,required=True)
p.add_argument('--out',type=Path,required=True)
p.add_argument('--seed',type=int,default=1)
p.add_argument('--draws',type=int,default=102400)
p.add_argument('--kind',choices=['fixed_work','support_cut'],default='fixed_work')
a=p.parse_args()
bound=load_bound(a.model,memory_bytes=3<<30)
record=dict(kind=a.kind,input=str(a.model),binding=bound.binding,seed=a.seed)
start=time.monotonic(); cpu=time.process_time(); usage=resource.getrusage(resource.RUSAGE_SELF)
if a.kind=='support_cut':
    from pgm.algorithms.structural import native_exact as N,closure_scout
    real=closure_scout.reduce; seen=[]
    def delayed(*args,**kw):
        seen.append(dict(deadline=kw['deadline'],entry=time.monotonic()))
        time.sleep(.15)
        return real(*args,**kw)
    closure_scout.reduce=delayed
    result=N.solve(bound.model,deadline=start+2.,cap_bytes=3<<30,
        configuration=dict(identity=None,support_scout=True,scout_seconds=.1))
    record.update(injections=seen,result=result)
else:
    memory_policy(I,3<<30)
    problem=QueryProblem.from_bound(bound,queries=None,epsilon=F(1,10**12),request_delta=F(1,1000000),
        mode='auto',seed=a.seed,memory_bytes=3<<30,deadline=start+90.)
    observations={}; draws=[0]; hashes={k:hashlib.sha256() for k in ['states','responses','weights']}
    actual_sample=I.MBFloat.sample_batch; actual_update=I.Certificate.update_batch
    def sample(self,*args,**kwargs):
        if draws[0]>=a.draws:raise I.Deadline('declared fixed-work prefix complete')
        result=actual_sample(self,*args,**kwargs)
        draws[0]+=len(result[0]);hashes['states'].update(result[0].tobytes())
        return result
    def update(self,X,f):
        hashes['responses'].update(f.tobytes()); hashes['weights'].update(X.tobytes())
        return actual_update(self,X,f)
    I.MBFloat.sample_batch=sample;I.Certificate.update_batch=update
    def observe(owner,name):
        actual=getattr(owner,name)
        def call(*args,**kwargs):
            wall=time.monotonic();cpu=time.process_time()
            try:return actual(*args,**kwargs)
            finally:
                d=observations.setdefault(name,dict(calls=0,wall_s=0.,cpu_s=0.))
                d['calls']+=1;d['wall_s']+=time.monotonic()-wall;d['cpu_s']+=time.process_time()-cpu
        setattr(owner,name,call)
    for owner,name in [(I.MBFloat,'__init__'),(I.MBFloat,'sample_batch'),
                       (I.MBFloat,'prepare_sampler'),(I,'recover_query_table_float'),
                       (I.Certificate,'update_batch')]:observe(owner,name)
    result=I.solve(str(a.model),60.,eps=F(1,10**12),delta=F(1,2000000),seed=a.seed,
        schedule='targeted',model=bound.model,binding=bound.binding,query_problem=problem)
    record.update(requested_draws=a.draws,generated_draws=draws[0],observations=observations,
        prefix_hashes={k:h.hexdigest() for k,h in hashes.items()},result=result)
after=resource.getrusage(resource.RUSAGE_SELF)
record.update(wall_s=time.monotonic()-start,cpu_s=time.process_time()-cpu,
    minor_faults=after.ru_minflt-usage.ru_minflt,major_faults=after.ru_majflt-usage.ru_majflt,
    voluntary_context_switches=after.ru_nvcsw-usage.ru_nvcsw,involuntary_context_switches=after.ru_nivcsw-usage.ru_nivcsw)
a.out.parent.mkdir(parents=True,exist_ok=True)
a.out.write_text(json.dumps(record,indent=2,default=str)+'\n')
print(json.dumps(dict(kind=a.kind,wall_s=record['wall_s'],cpu_s=record['cpu_s'],
    status=result.get('outcome',result.get('status')),published=result.get('published'),K=result.get('K'),
    draws=(result.get('mechanism') or {}).get('draws'),phases=result.get('phases_s'))),flush=True)
