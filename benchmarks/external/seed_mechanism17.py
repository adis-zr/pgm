"""Predeclared structural seed parity and recognition-work experiment.

Each source executes in its own interpreter. Both pay for the parent order;
the old executor repeats it, while the new executor consumes that order and
the complete planned schedule. Timings include both planning and arithmetic.
"""
import argparse
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def worker(a):
    import numpy as np
    from pgm.algorithms.quotient import coarse_envelope as CE, joint_proposal as JP, unified_planner as UP
    cases=json.loads(a.out.read_text())['cases']
    rows=[]
    for case in cases:
        n,k,shape,fanin=case['n'],case['card'],case['shape'],case['fanin']
        m=CE.Canon(); m.cards=[k]*n; m.orig_of=list(range(n))
        m.psi=[[F(11+(v+s)%5,13) for s in range(k)] for v in range(n)]
        edges=[(v,v+1) for v in range(n-1)]
        if shape=='cycle':edges += [(n-1,0)]
        if shape=='clique':edges=[(v,w) for v in range(n) for w in range(v+1,n)]
        if shape=='disconnected':edges=[e for e in edges if e[0]!=n//2-1]
        m.factors=[]
        for i,edge in enumerate(edges):
            axes=edge if i%2 else edge[::-1]
            m.factors.append((axes,[F(13+(j*7+i)%11,19) for j in range(k*k)]))
        # Equal occurrences must remain separate; every case exercises them.
        axes,vals=m.factors[0];m.factors.append((axes,list(vals)))
        profile=dict(JP.PROFILE_PRODUCTION,fanin=fanin,V_seed=1024)
        budget=CE.Budget(64<<20); clock=CE.Clock(time.monotonic()+20,{})
        counts=dict(parent_order=0,executor_order=0,group=0)
        real_order,real_group=CE.elimination_order,JP.JointCompile._groups
        def order(*args,**kwargs):
            counts['executor_order']+=1;return real_order(*args,**kwargs)
        def group(self,*args,**kwargs):
            counts['group']+=1;return real_group(self,*args,**kwargs)
        CE.elimination_order=order;JP.JointCompile._groups=group
        start=time.perf_counter();plan=None
        try:
            parent_order,_=UP.order_and_volume(m.cards,[s for s,_ in m.factors],clock,budget)
            counts['parent_order']+=1
            after_parent=time.perf_counter()
            if a.arm=='CANDIDATE':
                plan=JP.compile_seed_plan(m,parent_order,profile,budget,clock)
                execution_order=parent_order
            else:
                execution_order,_=CE.elimination_order(m.cards,[s for s,_ in m.factors],clock,budget)
            after_plan=time.perf_counter()
            kwargs=dict(plan=plan) if plan is not None else {}
            prop,record,owned=JP.compile_seed(m,execution_order,profile,budget,clock,**kwargs)
            end=time.perf_counter()
            samples=prop.sample(np.random.default_rng(123456),128)
            # Depending on the historical ABI sample returns X or (X, log q).
            x=samples[0] if isinstance(samples,tuple) else samples
            law=dict(order=list(execution_order),cap=[int(prop.B[0]),str(prop.B[1])],
                conditionals=[dict(z=v,parents=list(prop.conds[v].parents),counts=prop.conds[v].counts.tolist())
                              for v in sorted(prop.conds)],
                samples=x.tolist(),densities=[str(prop.q_exact(row)) for row in x[:8]])
            rows.append(dict(case=case,arm=a.arm,status='PASS',law_sha256=sha(law),
                total_s=end-start,parent_order_s=after_parent-start,plan_s=after_plan-after_parent,
                execution_s=end-after_plan,recognitions=counts.copy(),retained_bytes=owned,
                peak_named_bytes=budget.peak,physical_plan=plan.record() if plan else None,
                checked_cells=record['checker']['cells_checked']))
            budget.release(owned);prop=None
        except Exception as error:
            rows.append(dict(case=case,arm=a.arm,status='FAIL',error=repr(error)))
        finally:
            if plan is not None:plan.close()
            CE.elimination_order=real_order;JP.JointCompile._groups=real_group
        rows[-1]['ledger_after_release']=budget.live
    print(json.dumps(rows),flush=True)


def run(a):
    a.out.mkdir(exist_ok=False)
    cases=[dict(shape=s,n=n,card=k,fanin=f,replicate=r)
        for s in ('chain','cycle','clique','disconnected')
        for n,k in ((8,2),(16,3)) for f in (2,16) for r in (1,2)]
    manifest=dict(cases=cases,roots={arm:dict(path=str(root),commit=subprocess.check_output(
        ['git','rev-parse','HEAD'],cwd=root).decode().strip()) for arm,root in
        [('BASELINE',a.baseline),('CANDIDATE',a.candidate)]},
        scope='seed construction: global sources retained for every query; no seed query-discount claim',
        harness_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (a.out/'FREEZE.json').write_text(json.dumps(manifest,indent=2)+'\n')
    results={}
    for arm,root in [('BASELINE',a.baseline),('CANDIDATE',a.candidate)]:
        env=dict(os.environ,PYTHONPATH=str(root/'src')+':'+str(root))
        start=time.monotonic()
        result=subprocess.run([sys.executable,__file__,'worker','--out',str(a.out/'FREEZE.json'),'--arm',arm],
            env=env,cwd=root,text=True,capture_output=True)
        (a.out/(arm+'.stdout')).write_text(result.stdout)
        (a.out/(arm+'.stderr')).write_text(result.stderr)
        if result.returncode:raise RuntimeError(arm+' failed: '+result.stderr[-600:])
        rows=json.loads(result.stdout);results[arm]=rows
        (a.out/(arm+'.json')).write_text(json.dumps(dict(rows=rows,process_wall_s=time.monotonic()-start),indent=2)+'\n')
    pairs=[]
    for old,new in zip(results['BASELINE'],results['CANDIDATE']):
        pairs.append(dict(case=old['case'],same_law=old.get('law_sha256')==new.get('law_sha256')
            and old['status']==new['status']=='PASS',
            clean=old['ledger_after_release']==new['ledger_after_release']==0,
            baseline=old,candidate=new))
    summary=dict(pairs=len(pairs),same_law=sum(x['same_law'] for x in pairs),
        clean=sum(x['clean'] for x in pairs),baseline_s=sum(x['baseline'].get('total_s',0) for x in pairs),
        candidate_s=sum(x['candidate'].get('total_s',0) for x in pairs),records=pairs)
    (a.out/'SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({k:v for k,v in summary.items() if k!='records'}),flush=True)
    if summary['same_law']!=len(pairs) or summary['clean']!=len(pairs):raise SystemExit(1)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['run','worker'])
    p.add_argument('--out',type=Path,required=True);p.add_argument('--arm')
    p.add_argument('--baseline',type=Path);p.add_argument('--candidate',type=Path)
    a=p.parse_args();globals()[a.action](a)
