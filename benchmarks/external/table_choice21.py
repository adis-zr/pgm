"""Frozen forced-arm comparison; graph/query coupling twins and exact oracles.

All arms include planning, construction, sampling, checking and JSON encoding.
Imports/input generation/oracle work are excluded, and CLI startup is measured
separately. No timing outcome is dropped, retried or converted into success.
"""
import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import subprocess
import time

from pgm.algorithms.block import integrated as I


def fixture(n, strength):
    return dict(cards=[2]*n,evidence={},factors=[
        dict(scope=(i,j),values=[F(1),F(strength),F(strength),F(1)])
        for i in range(n) for j in range(i+1,n)]+[
        dict(scope=(0,),values=[F(2),F(1)])])


def truth(n,strength):
    # Independent exhaustive integer arithmetic. A configuration with k ones
    # has k(n-k) disagreeing complete-graph edges and one unary multiplier.
    nums=[[0,0] for _ in range(n)];z=0
    for bits in range(1<<n):
        k=bits.bit_count();w=strength**(k*(n-k))*(1 if bits&1 else 2);z+=w
        for v in range(n):nums[v][(bits>>v)&1]+=w
    return {(v,a):F(nums[v][a],z) for v in range(n) for a in (0,1)}


def solve(case,arm,seed):
    model=fixture(14,case['strength'])
    binding=dict(model_sha256=hashlib.sha256(repr(model).encode()).hexdigest(),
                 evidence_sha256=hashlib.sha256(b'0').hexdigest())
    kwargs=dict(table_policy='adaptive') if arm=='chooser' else dict(
        table_policy='forced',forced_mb_cap=int(arm.split('-')[1]),
        forced_full_risk=arm.startswith('full'))
    return I.solve('in-memory',case['budget'],seed=seed,model=model,binding=binding,
        table_cap=1,enum_cap=0,mb_cap=case['maximum'],eps=F(case['epsilon']),delta=F(case['delta']),
        support_closure=False,evidence_expansion=False,layered_contraction=False,
        ancestral_response=False,crosscheck=False,requested_queries=case['queries'],**kwargs)


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    if subprocess.check_output(['git','status','--porcelain'],text=True).strip():raise RuntimeError('dirty source')
    a.out.mkdir(exist_ok=False)
    base=dict(strength=1,epsilon='1/20',delta='1/1000',queries=None,maximum=16384,budget=2.)
    cases=[dict(base|changes,name=name) for name,changes in (
        ('weak',{}),('strong',dict(strength=4)),('loose',dict(epsilon='1/10')),
        ('accurate',dict(epsilon='1/100')),('confident',dict(delta='1/1000000000')),
        ('single',dict(strength=4,queries=[(1,0)])),('restricted',dict(strength=4,maximum=4096)))]
    protocol=dict(commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        cases=cases,repetitions=2,seeds=[2101,2102],
        measurement='in-memory solve and result serialization; independent truth and imports excluded',
        risk_comparison='matched shares versus one forced arm with full block risk, reported separately',
        ordering='chooser first in repetition 1, last in repetition 2; forced arm order reversed')
    (a.out/'FREEZE.json').write_text(json.dumps(protocol,indent=2)+'\n')
    truths={c:truth(14,c) for c in (1,4)};rows=[];faults=[]
    for rep in range(2):
        for case in cases:
            caps=[x for x in (1024,4096,16384) if x<=case['maximum']]
            arms=['chooser']+[f'{kind}-{cap}' for kind in ('matched','full') for cap in caps]
            if rep:arms.reverse()
            for arm in arms:
                start=time.perf_counter();result=solve(case,arm,2101+rep)
                encoded=json.dumps(result,default=str);wall=time.perf_counter()-start
                name=f"{case['name']}-r{rep+1}-{arm}"
                (a.out/(name+'.json')).write_text(encoded+'\n')
                requested={(v,s) for v in ([1] if case['queries'] else range(14)) for s in (0,1)}
                answered={(r['var'],r['state']):r for r in result['answers'] if r['guarantee']!='NOT_PUBLISHED'}
                for q,r in answered.items():
                    lo,hi,pt=map(F,(r['lo'],r['hi'],r['point']))
                    if not lo<=truths[case['strength']][q]<=hi:faults.append([name,'containment',q])
                    if not lo<=pt<=hi or max(pt-lo,hi-pt)>F(case['epsilon']):faults.append([name,'contract',q])
                log=result['mechanism'].get('table_adaptation',{})
                row=dict(case=case['name'],arm=arm,replicate=rep+1,total_s=wall,
                    complete=requested<=answered.keys() and wall<=case['budget'],
                    published=len(answered),requested=len(requested),outcome=result['outcome'],
                    counts=log.get('counts'),caps=[s['instruction']['cap'] for s in log.get('stages',[])],
                    total_draws=log.get('total_draws'),construction_s=log.get('total_construction_s'),
                    planning_s=log.get('planning_s'),risk=log.get('risk'))
                rows.append(row)
                with (a.out/'ROWS.jsonl').open('a') as f:f.write(json.dumps(row)+'\n')
                print(json.dumps(row),flush=True)
    comparisons=[]
    for case in cases:
        for rep in (1,2):
            group=[r for r in rows if r['case']==case['name'] and r['replicate']==rep]
            c=next(r for r in group if r['arm']=='chooser')
            for risk in ('matched','full'):
                sufficient=[r for r in group if r['arm'].startswith(risk) and r['complete']]
                best=min(sufficient,key=lambda r:r['total_s']) if sufficient else None
                comparisons.append(dict(case=case['name'],replicate=rep,risk=risk,
                    chooser_complete=c['complete'],chooser_s=c['total_s'],chooser_caps=c['caps'],
                    best_arm=best['arm'] if best else None,best_s=best['total_s'] if best else None,
                    ratio=c['total_s']/best['total_s'] if best and c['complete'] else None))
    counts=Counter()
    for r in rows:
        if r['arm']=='chooser':counts.update(r['counts'] or {})
    result=dict(rows=len(rows),faults=faults,counts=dict(counts),comparisons=comparisons,
                incomplete=[r for r in rows if not r['complete']])
    (a.out/'SUMMARY.json').write_text(json.dumps(result,indent=2)+'\n')
    if faults:raise SystemExit(1)


if __name__=='__main__':main()
