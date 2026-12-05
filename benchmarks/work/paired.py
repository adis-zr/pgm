"""Unmetered, alternating-order main/candidate answer preservation at 8 seconds."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from benchmarks.external.promedas28 import save,digest


def run(a):
    inv=json.loads(a.inventory.read_text());a.out.mkdir(parents=True,exist_ok=False)
    tasks=[t for t in inv['tasks'] if t['panel']=='scope' and t['x'] in (1,8,t['total_variables'])]
    tasks.sort(key=lambda t:digest(['work28-pairs',t['name']]))
    jobs=[]
    for i,t in enumerate(tasks):
        for rep in (1,2):
            arms=['BASELINE','CANDIDATE'] if (i+rep)%2 else ['CANDIDATE','BASELINE']
            jobs += [dict(id=f'{i:03d}-r{rep}-{arm}',task=t,arm=arm,rep=rep) for arm in arms]
    save(a.out/'FREEZE.json',dict(jobs=jobs,budget=7.5,outer=8,meaning='unmetered preservation; no timing equality gate'))
    rows=[]
    for i,j in enumerate(jobs):
        folder=a.out/j['id'];manifest=a.out/(j['id']+'.json');save(manifest,dict(tasks=[j['task']]))
        root=a.baseline if j['arm']=='BASELINE' else a.candidate
        cache=a.baseline_cache if j['arm']=='BASELINE' else a.candidate_cache
        cmd=[sys.executable,'-m','benchmarks.external.promedas28','run','--out',str(folder),
             '--inventory',str(manifest),'--root',str(root),'--cache',str(cache),'--budget','7.5','--outer','8']
        subprocess.run(cmd,check=True,stdout=subprocess.DEVNULL)
        r=json.loads((folder/'CELLS.jsonl').read_text());r.update(pair=j['task']['name'],rep=j['rep'],source_arm=j['arm'],folder=str(folder))
        rows.append(r)
        with (a.out/'CELLS.jsonl').open('a') as f:f.write(json.dumps(r)+'\n')
        print(json.dumps(dict(done=i+1,total=len(jobs),arm=j['arm'],task=j['task']['name'],complete=r['complete'])),flush=True)
    index={(r['pair'],r['rep'],r['source_arm']):r for r in rows}
    losses=[];conflicts=[]
    from fractions import Fraction as F
    for t in tasks:
        for rep in (1,2):
            b=index[t['name'],rep,'BASELINE'];c=index[t['name'],rep,'CANDIDATE']
            def answers(r):
                p=Path(r['folder'])/'0000-AUTO/result.json'
                if not p.exists():return {}
                return {(x['variable'],x['state']):x for x in json.loads(p.read_text())['answers'] if x['guarantee']!='NOT_PUBLISHED'}
            ba,ca=answers(b),answers(c)
            missing=ba.keys()-ca.keys()
            if missing or (b['complete'] and not c['complete']):losses.append(dict(task=t['name'],rep=rep,missing=len(missing)))
            for q in ba.keys()&ca.keys():
                if max(F(ba[q]['lo']),F(ca[q]['lo']))>min(F(ba[q]['hi']),F(ca[q]['hi'])):conflicts.append([t['name'],rep,*q])
    summary=dict(cells=len(rows),baseline_complete=sum(r['complete'] for r in rows if r['source_arm']=='BASELINE'),
        candidate_complete=sum(r['complete'] for r in rows if r['source_arm']=='CANDIDATE'),answer_losses=losses,interval_conflicts=conflicts)
    save(a.out/'SUMMARY.json',summary);print(json.dumps(summary))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for x in ('inventory','out','baseline','candidate','baseline-cache','candidate-cache'):p.add_argument('--'+x,type=Path,required=True)
    run(p.parse_args())
