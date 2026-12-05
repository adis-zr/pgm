"""Reproducible work-scaling panel. Counters never authorize inference."""
from __future__ import annotations
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

BASELINE = '46379545caa7bcb6cd6fbff7fbb8b220008ea538'


def digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(p, data):
    Path(p).write_text(json.dumps(data, indent=2, allow_nan=False)+'\n')


def prepare(a):
    from pgm.model.uai import read_uai
    from pgm.algorithms.block import signed_evidence as S
    a.out.mkdir(parents=True, exist_ok=False)
    inp = a.out/'inputs'; inp.mkdir()
    prior = json.loads(a.inventory.read_text())
    unique = {x['model_name']: x for x in prior['tasks']}
    tasks, models = [], []
    for name, item in sorted(unique.items()):
        p = inp/(name+'.uai'); ep = Path(str(p)+'.evid')
        for key, dest in [('model',p), ('evidence',ep)]:
            if sha(item[key]) != item[key+'_sha256']:
                raise ValueError('input identity changed: '+name)
            shutil.copyfile(item[key],dest)
        model,binding = read_uai(p)
        order = sorted((v for v in range(len(model['cards'])) if v not in model['evidence']),
                       key=lambda v: digest(['promedas28-query',binding['model_sha256'],v]))
        plan = S.recognize(model,None,binding,float('inf'))
        info = dict(name=name, model=str(p.resolve()), **binding, variables=len(order),
                    roots=len(plan.roots), findings=len(plan.findings), gates=len(plan.gates),
                    entries=sum(len(f['values']) for f in model['factors']),query_order=order,
                    source_member=item['source_member'],source_archive_sha256=item['source_archive_sha256'])
        models.append(info)
        sizes = sorted(set(min(k,len(order)) for k in (1,2,4,8,16,32,64,128,256,len(order))))
        for k in sizes:
            tasks.append(dict(name=f'{name}--k{k}',model_name=name,model=info['model'],
                model_sha256=binding['model_sha256'], evidence_sha256=binding['evidence_sha256'],
                panel='scope',x=k,total_variables=len(order),queries=[(v,s) for v in order[:k] for s in (0,1)],
                epsilon='1/200',delta='1/1000000',mode='auto',findings=info['findings']))
    save(a.out/'INVENTORY.json',dict(schema='pgm.promedas-work-inventory/1',baseline=BASELINE,
         tasks=tasks,models=models,protocol_sha256=sha(Path(__file__).parents[2]/'documentation/promedas28/PROTOCOL.md')))
    print(json.dumps(dict(models=len(models),tasks=len(tasks))))


def validate(result, task):
    """Independent public geometry and inventory check, not a replacement proof."""
    if result.get('binding') != {k: task[k] for k in ('model_sha256','evidence_sha256')}:
        raise ValueError('source binding differs')
    if any(Fraction(result[k])!=Fraction(task[k]) for k in ('epsilon','delta')) or result['mode']!=task['mode']:
        raise ValueError('requested contract differs')
    expected = {tuple(x) for x in task['queries']}
    answers = result.get('answers',[])
    if len(answers) != len(expected): raise ValueError('inventory length differs')
    seen, published = set(),set(); groups={}
    eps=Fraction(task['epsilon'])
    for row in answers:
        q=(row.get('variable',row.get('var')),row['state'])
        if q not in expected or q in seen: raise ValueError('duplicate/foreign coordinate')
        seen.add(q)
        if row['guarantee']=='NOT_PUBLISHED': continue
        if row['guarantee'] not in ('EXACT','DETERMINISTIC','PAC'):raise ValueError('unknown guarantee')
        lo,hi,point=(Fraction(row[k]) for k in ('lo','hi','point'))
        if not 0<=lo<=point<=hi<=1 or max(point-lo,hi-point)>eps:
            raise ValueError('invalid interval')
        if task['mode']=='exact' and (row['guarantee']!='EXACT' or lo!=hi):
            raise ValueError('exact contract weakened')
        if task['mode']=='deterministic' and row['guarantee'] not in ('DETERMINISTIC','EXACT'):
            raise ValueError('deterministic contract weakened')
        if row['guarantee']=='EXACT' and lo!=hi: raise ValueError('inexact exact row')
        published.add(q)
        low,high=groups.get(q[0],(Fraction(0),Fraction(2))) # binary family; omitted states stay [0,1]
        groups[q[0]]=(low+lo,high-1+hi)
    if any(not lo<=1<=hi for lo,hi in groups.values()):raise ValueError('infeasible binary simplex')
    if published and result.get('positive_mass_witness') is not True:
        raise ValueError('missing positive mass')
    if result.get('published') != len(published): raise ValueError('false published count')
    if result.get('outcome')=='COMPLETE' and published!=expected: raise ValueError('false completion')
    return sorted(published)


def numerical_work(result):
    records=[]; native=[]
    def walk(x):
        if isinstance(x,dict):
            if 'executed_recovery' in x and 'subsets' in x:
                records.append({k:x[k] for k in ('subsets','roots','findings','executed_recovery',
                    'common_denominator_bits','max_root_denominator_bits','query_plan') if k in x})
            if isinstance(x.get('counters'),dict) and 'multiplications' in x['counters']:
                native.append(x['counters'])
            for k,v in x.items():
                if k not in ('executed_recovery','query_plan','counters'):walk(v)
        elif isinstance(x,list):
            for v in x:walk(v)
    # Only attempt mechanisms: planner forecasts and transport copies are not work.
    for attempt in result.get('attempts',[]): walk(attempt.get('mechanism',{}))
    return dict(signed=records,native=native)


def clean_completed(receipt,budget):
    return (receipt.get('outcome')=='COMPLETED' and receipt.get('returncode')==0
        and receipt.get('wall_s',float('inf'))<=budget
        and receipt.get('group_empty_at_receipt') is True
        and receipt.get('cleanup_unresolved') is False
        and receipt.get('nested_groups_live_at_receipt')==0)


def run(a):
    inv=json.loads(a.inventory.read_text())
    tasks=[x for x in inv['tasks'] if not a.panel or x['panel'] in a.panel.split(',')]
    if a.ladder=='short':tasks=[x for x in tasks if x['panel']!='scope' or x['x'] in (1,8,x['total_variables'])]
    if a.limit:tasks=tasks[:a.limit]
    a.out.mkdir(parents=True,exist_ok=False)
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=a.root,text=True).strip()
    jobs=[dict(id=f'{i:04d}-{arm}',task=t,arm=arm) for i,t in enumerate(tasks) for arm in a.arms.split(',')]
    save(a.out/'FREEZE.json',dict(schema='pgm.promedas28-run/1',source=commit,root=str(a.root),
        inventory_sha256=sha(a.inventory),harness_sha256=sha(__file__),jobs=jobs,
        budget_s=a.budget,outer_s=a.outer if a.outer is not None else a.budget+2,memory_mib=3072,meter=str(a.meter) if a.meter else None,
        cache=str(a.cache),python=sys.version,created_at=time.time()))
    for i,job in enumerate(jobs):
        t=job['task']; folder=a.out/job['id'];folder.mkdir()
        if sha(t['model'])!=t['model_sha256'] or sha(t['model']+'.evid')!=t['evidence_sha256']:
            raise ValueError('source changed')
        env=dict(os.environ,PYTHONPATH=str(a.root/'src')+':'+str(a.root),PGM_NATIVE_CACHE=str(a.cache),
            OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
        if a.meter:
            trace=folder/'work';trace.mkdir()
            env.update(PGM_WORK_LEDGER_DIR=str(trace.resolve()),PGM_WORK_SOURCE=str(a.root.resolve()),
                       PYTHONPATH=str(a.meter)+':'+env['PYTHONPATH'])
        module=['-m','pgm'] if job['arm']=='AUTO' else ['-m','benchmarks.external.force_complete24',
                                                                  '--force-backend',job['arm'].lower()]
        command=[sys.executable,*module,'--input',t['model'],'--output',str((folder/'result.json').resolve()),
            '--budget',str(a.budget),'--memory-mib','3072','--epsilon',t['epsilon'],'--delta',t['delta'],
            '--mode',t['mode'],'--seed',str(int(digest(t['name'])[:12],16))]
        for v,s in t['queries']:command+=['--query',f'{v}:{s}']
        sup=[sys.executable,str(a.root/'benchmarks/external/strict_supervisor.py'),
            '--ledger',str((folder/'RECEIPTS.jsonl').resolve()),'--scope','promedas28','--job',job['id'],
            '--timeout',str(a.outer if a.outer is not None else a.budget+2),'--mem-gib','3','--interval','.02','--',*command]
        save(folder/'launch.json',dict(command=command,supervisor=sup,source=commit))
        started=time.monotonic()
        with (folder/'stdout.log').open('w') as out,(folder/'stderr.log').open('w') as err:
            completed=subprocess.run(sup,cwd=a.root,env=env,stdout=out,stderr=err)
        d=json.loads((folder/'result.json').read_text()) if (folder/'result.json').exists() else {}
        receipt=[json.loads(s) for s in (folder/'RECEIPTS.jsonl').read_text().splitlines()
                 if json.loads(s).get('kind')=='RECEIPT'][-1]
        outer_ok=clean_completed(receipt,a.outer if a.outer is not None else a.budget+2)
        err=None; published=[]
        if d:
            try:published=validate(d,t)
            except (ValueError,KeyError,TypeError) as error:err=str(error)
        row=dict(id=job['id'],task=t['name'],model=t['model_name'],panel=t['panel'],x=t['x'],arm=job['arm'],
                 source=commit,complete=d.get('outcome')=='COMPLETE' and not err and outer_ok,
                 outcome=d.get('outcome','KILLED_OR_NO_OUTPUT'),guarantee=d.get('guarantee'),
                 published=len(published),expected=len(t['queries']),validation_error=err,
                 wall_s=time.monotonic()-started,backend=d.get('backend'),returncode=completed.returncode,outer_complete=outer_ok,
                 work=numerical_work(d),attempts=len(d.get('attempts',[])))
        with (a.out/'CELLS.jsonl').open('a') as f:f.write(json.dumps(row)+'\n');f.flush()
        print(json.dumps(dict(done=i+1,total=len(jobs),task=t['name'],arm=job['arm'],complete=row['complete'],
                             outcome=row['outcome'],wall_s=round(row['wall_s'],3))),flush=True)
    save(a.out/'COMPLETE.json',dict(jobs=len(jobs),source=commit))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('prepare','run'))
    p.add_argument('--out',type=Path,required=True);p.add_argument('--inventory',type=Path,required=True)
    p.add_argument('--root',type=Path);p.add_argument('--cache',type=Path);p.add_argument('--meter',type=Path)
    p.add_argument('--budget',type=float,default=30);p.add_argument('--arms',default='AUTO')
    p.add_argument('--outer',type=float)
    p.add_argument('--panel');p.add_argument('--limit',type=int);p.add_argument('--ladder',default='full',choices=('full','short'))
    a=p.parse_args();globals()[a.action](a)
