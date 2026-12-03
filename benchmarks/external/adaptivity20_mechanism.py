"""Controlled work experiments; no timing thresholds and no benchmark-name rules.

In-memory clocks include query/planning, execution and serialization. Process
startup/input parsing are covered by the separate public CLI external campaign.
Exact enumeration is independent of the production planning and arithmetic.
"""
import argparse
from fractions import Fraction as F
from itertools import product
import hashlib
import json
import math
from pathlib import Path
import subprocess
import time

import numpy as np
from pgm.algorithms.block import integrated as I
from pgm.algorithms.response import spectral_heatbath_run as H
from pgm.planning.elimination import compile_mini_bucket
from pgm.planning.construction import plan_mini_bucket_resources
from pgm.planning.lifecycle import plan_attempt


def fixture(n, k, topology, weak=False):
    edges=[(v,v+1) for v in range(n-1)]
    if topology=='cycle': edges.append((0,n-1))
    factors=[dict(scope=(v,),values=[F(100+a+v,100) if weak else F(1+a+v) for a in range(k)]) for v in range(n)]
    for j,(u,v) in enumerate(edges):
        factors.append(dict(scope=(u,v),values=[F(100+(a+b+j)%3,100) if weak else F(1+(2*a+b+j)%5)
            for a in range(k) for b in range(k)]))
    return dict(cards=[k]*n,evidence={},factors=factors)


def enumerate_truth(model):
    z=F(0);numerators={(v,a):F(0) for v,k in enumerate(model['cards']) for a in range(k)}
    for x in product(*(range(k) for k in model['cards'])):
        w=F(1)
        for f in model['factors']:
            ix=0
            for v in f['scope']:ix=ix*model['cards'][v]+x[v]
            w*=f['values'][ix]
        z+=w
        for v,a in enumerate(x):numerators[v,a]+=w
    return z,{q:w/z for q,w in numerators.items()}


def structural(model, cap):
    started=time.perf_counter()
    scopes=[f['scope'] for f in model['factors']];cards=model['cards']
    plan=compile_mini_bucket(scopes,cards,cap)
    planned=time.perf_counter()
    factors=[I.FT(tuple(f['scope']),np.array(f['values'],dtype=float).reshape([cards[v] for v in f['scope']]),0,F(0)) for f in model['factors']]
    result=I.MBFloat(factors,cards,cap,math.inf,program=plan)
    value=F(1)
    for root in result.scalars:value*=F(float(root.M))*F(2)**root.e
    record=dict(order=list(plan.order),groups=[len(s.groups) for s in plan.steps],
        work=sum(g.volume*len(g.inputs) for s in plan.steps for g in s.groups),
        peak_volume=max(g.volume for s in plan.steps for g in s.groups),
        memory=dict(plan.memory),metadata_bytes=plan.metadata_bytes,
        value=str(value),rho=str(result.rhoU),splits=result.splits,
        planning_s=planned-started)
    json.dumps(record)
    record['total_s']=time.perf_counter()-started
    return record,value,result.rhoU


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.out.mkdir(exist_ok=False)
    if subprocess.check_output(['git','status','--porcelain'],text=True).strip():raise RuntimeError('dirty source')
    commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    protocol=dict(commit=commit,statistical_repetitions=2,seed=20,budget_s=3.,
        measured='in-memory planning through serialized result',excluded='imports, input generation, independent oracle',
        statistical_cases=[['loose','1/10','1/1000'],['accurate','1/20','1/1000'],['confident','1/10','1/1000000']],
        arms=['reference_checkpoints','adaptive_checkpoints'],claim='minimal sufficient first declared raw checkpoint where it fits; no global algorithm optimality claim')
    (a.out/'FREEZE.json').write_text(json.dumps(protocol,indent=2)+'\n')
    faults=[];rows=[]
    for k in (2,3):
        for topology in ('path','cycle'):
            model=fixture(6,k,topology);truth,_=enumerate_truth(model)
            for rep in range(7):
                row,value,rho=structural(model,k**6)
                row.update(kind='graph_cardinality',cardinality=k,topology=topology,replicate=rep)
                if row['splits'] or not value*(1-rho)<=truth<=value*(1+rho):faults.append(['normalizer',k,topology,rep])
                rows.append(row)
    model=fixture(6,3,'cycle');scopes=[f['scope'] for f in model['factors']]
    # Two real memory contracts, chosen from named-plan bytes before execution.
    plans={cap:I.mb_plan(scopes,model['cards'],cap) for cap in (729,27,9,3)}
    peaks={cap:max(p['metadata_bytes']+p['forward_bytes']+p['peak_step_bytes'],
        p['metadata_bytes']+p['log_bytes']+p['sampler_row_bytes']) for cap,p in plans.items()}
    for available in sorted(set(peaks.values())):
        start=time.perf_counter()
        selected,plan,tried=plan_mini_bucket_resources(scopes,model['cards'],729,0,math.inf,None,
            usable_bytes=available,recovery_bytes=0,batch_bytes=0,cap_ladder=[27,9,3],
            compile_program=I.mb_plan,measure_rate=lambda *a,**k:(_ for _ in ()).throw(AssertionError('no timed calibration')),
            clock=time.monotonic)
        expected=next((cap for cap in (729,27,9,3) if peaks[cap]<=available),None)
        if selected!=expected:faults.append(['resource-choice',available,selected,expected])
        rows.append(dict(kind='memory',available=available,selected=selected,competitors=peaks,tried=tried,total_s=time.perf_counter()-start))
    if len({r['selected'] for r in rows if r['kind']=='memory'})<2:faults.append(['resource fixture does not change decision'])
    model=fixture(4,2,'cycle',weak=True);_,truth=enumerate_truth(model)
    binding=dict(model_sha256=hashlib.sha256(repr(model).encode()).hexdigest(),evidence_sha256=hashlib.sha256(b'0').hexdigest())
    for rep in range(2):
        for label,epsilon,delta in protocol['statistical_cases']:
            for adaptive in ((False,True) if rep%2==0 else (True,False)):
                start=time.perf_counter()
                result=H.solve_response(model,binding,3.,2.65,20,F(epsilon),F(delta),
                    policy='revised',response=True,interaction_builder='adaptive',adaptive_plan=adaptive)
                encoded=json.dumps(result,default=str)
                total=time.perf_counter()-start
                name=f'{label}-{rep}-{int(adaptive)}'
                (a.out/(name+'.json')).write_text(encoded+'\n')
                mech=result['mechanism'];cp=mech.get('checkpoint_plan',{})
                row=dict(kind='statistical',case=label,replicate=rep,adaptive=adaptive,epsilon=epsilon,delta=delta,
                    total_s=total,outcome=result['outcome'],published=result['published'],K=result['K'],
                    first_checkpoint=(cp.get('plan') or [None])[0],recorded=mech.get('transitions',{}).get('recorded'),
                    phases=result['phases_s'],plan=cp)
                if result['published']!=len(truth):faults.append(['statistical completion',name,result['outcome'],result['published']])
                for r in result['answers']:
                    if r['guarantee']=='NOT_PUBLISHED':continue
                    q=(r['var'],r['state']);lo,hi=F(r['lo']),F(r['hi'])
                    if not lo<=truth[q]<=hi:faults.append(['empirical containment',name,q])
                    if max(F(r['point'])-lo,hi-F(r['point']))>F(epsilon):faults.append(['radius',name,q])
                rows.append(row)
    adaptive={r['case']:r for r in rows if r['kind']=='statistical' and r['adaptive'] and r['replicate']==0}
    if not adaptive['accurate']['first_checkpoint']>adaptive['loose']['first_checkpoint']:faults.append(['epsilon adaptivity'])
    if not adaptive['confident']['first_checkpoint']>adaptive['loose']['first_checkpoint']:faults.append(['confidence adaptivity'])
    # Every method receives a whole process envelope. Already-paid setup is
    # never refunded, and optional work cannot consume the final return window.
    for backend in ('structural','block','quotient','response'):
        for paid in (0.,.5,1.8):
            plan=plan_attempt(now=10.+paid,deadline=12.,backend=backend,fraction=.25,automatic=True,
                request_budget=2.,request_start=10.,incumbent=True,choice_index=0)
            if plan.envelope.attempt_return>12. or abs(plan.record['complete_cost']['already_paid_s']-paid)>1e-12:
                faults.append(['paid-cost',backend,paid])
            rows.append(dict(kind='lifecycle',paid=paid,**plan.record))
    output=dict(protocol=protocol,rows=rows,faults=faults,passed=not faults)
    (a.out/'SUMMARY.json').write_text(json.dumps(output,indent=2,default=str)+'\n')
    print(json.dumps(dict(passed=not faults,faults=faults,rows=len(rows))))
    if faults:raise SystemExit(1)

if __name__=='__main__':main()
