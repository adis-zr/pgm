"""Controlled original-input replay: expire only the existing construction window."""
import argparse
from fractions import Fraction as F
import inspect
import json
from pathlib import Path
import time

from pgm.algorithms.block import integrated as I
from pgm.backends.base import memory_policy
from pgm.model.uai import load_bound
from pgm.planning.problem import QueryProblem

p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--cut',action='store_true');p.add_argument('--infeasible-only',action='store_true');p.add_argument('--record',type=Path,required=True);a=p.parse_args()
prior=a.record
original=json.loads(prior.read_text()); path=original['input']; bound=load_bound(path,memory_bytes=3<<30)
memory_policy(I,3<<30)
problem=QueryProblem.from_bound(bound,queries=None,epsilon=F(1,200),request_delta=F(1,1000000),mode='auto',seed=original['seed'],memory_bytes=3<<30,deadline=time.monotonic()+60)
record={'input':path,'binding':bound.binding,'seed':original['seed'],'budget_s':16.0,'cut':a.cut,'shared':[],'injections':[]}
real_recover=I.recover_query_table_float; real_init=I.SharedBlock.__init__
injected=False
def recover(*args,**kwargs):
    global injected
    if a.cut and not injected:
        frame=inspect.currentframe().f_back
        if a.infeasible_only:
            loc=frame.f_locals;i=loc['i']
            probe=I.SharedBlock(loc['live'][i],loc['blockfac'][i],loc['iorder'][i],loc['cards'],loc['pos'],target_variables=loc['target_variables'],deadline=loc['deadline'])
            minimum=probe.bytes_per_sample+probe.fixed_workspace_bytes+(loc['K']*8*7+16*len(loc['S']))
            del probe
            if minimum<=I.BATCH_BUDGET:
                return real_recover(*args,**kwargs)
        cutoff=frame.f_locals['cdead'];before=time.monotonic()
        time.sleep(max(0.0,cutoff-before)+.005)
        record['injections'].append(dict(kind='existing_soft_construction_cut',delay_s=time.monotonic()-before,cutoff=cutoff,hard_deadline=frame.f_locals['deadline']))
        injected=True
    return real_recover(*args,**kwargs)
def shared(self,*args,**kwargs):
    real_init(self,*args,**kwargs)
    record['shared'].append(dict(targets=len(self.cols),bytes_per_sample=self.bytes_per_sample,fixed_workspace_bytes=self.fixed_workspace_bytes,
        metadata_bytes=self.program_metadata_bytes,arithmetic=str(self.arithmetic.dtype),max_union=self.max_union,
        certificate_per_draw=(original['K']*8*7+16*len(self.pos)),batch_budget=I.BATCH_BUDGET))
I.recover_query_table_float=recover;I.SharedBlock.__init__=shared
start=time.monotonic()
result=I.solve(path,16.0,eps=F(1,200),delta=F(1,2000000),seed=original['seed'],schedule='targeted',model=bound.model,binding=bound.binding,query_problem=problem)
record.update(wall_s=time.monotonic()-start,result=result)
a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(record,indent=2,default=str)+'\n')
print(json.dumps({k:record[k] for k in ['cut','wall_s','injections']}))
print(json.dumps({k:result.get(k) for k in ['outcome','published','K','refusal','phases_s']}))
