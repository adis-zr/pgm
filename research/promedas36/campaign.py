"""Exactly one frozen ordered public campaign and a separately bounded reference pass."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from .common import BASE,SRC,TESTS,read,save,sha

def git(repo,*args):return subprocess.check_output(['git',*args],cwd=repo,text=True).strip()

def freeze(out,repo):
    out=Path(out).resolve();repo=Path(repo).resolve();assert not (out/'FREEZE.json').exists()
    assert git(repo,'status','--porcelain')==''
    assert git(repo,'rev-parse','HEAD:src')==SRC and git(repo,'rev-parse','HEAD:tests')==TESTS
    inv=read(out/'INVENTORY.json');jobs=[]
    for t in inv['tasks']:jobs.append(dict(id=t['id'],task=t['id'],arm='candidate',outer=122,internal=120))
    for R in (64,128):
        for profile in 'AC':
            for arm in ('base','JTREE','BP'):
                id=f'{profile}{R:03d}-ALL';jobs.append(dict(id=id+'-'+arm,task=id,arm=arm,outer=122,internal=120))
    assert len(jobs)==44
    files={str(p.relative_to(out)):sha(p) for top in ('inputs','controls','tasks','runner','wheels','native-cache')
           for p in (out/top).rglob('*') if p.is_file() and '__pycache__' not in str(p)}
    for name in ('INVENTORY.json','PREDICTIONS.json','ENVIRONMENT.json'):files[name]=sha(out/name)
    binary=out/'setup/libdai/flow29/libdai-ir-v1/libdai_plain'
    build=read(binary.parent/'BUILD.json');assert sha(binary)==build['binaries']['libdai_plain']
    assert read(out/'setup/libdai-requalification/LIBDAI_QUALIFICATION.json')['all_ok']
    cfg=dict(schema='pgm.fm36/1',base=BASE,freeze_commit=git(repo,'rev-parse','HEAD'),src=SRC,tests=TESTS,
             repo=str(repo),out=str(out),jobs=jobs,files=files,limit=5400,reference_limit=1800,reference_outer=110,
             environment=read(out/'ENVIRONMENT.json'),python={arm:str(out/f'{arm}-wheel/bin/python') for arm in ('candidate','base')},
             reference_python=sys.executable,libdai=str(binary),libdai_sha256=sha(binary),
             algorithms=dict(JTREE='JTREE[inference=SUMPROD,updates=HUGIN,maxmem=3221225472]',
                             BP='BP[inference=SUMPROD,updates=SEQMAX,logdomain=0,tol=1e-9,maxiter=10000,damping=0.0,maxtime=120]'),
             epoch=time.time(),campaign_rule='reserve full 122; charge actual ownership closure; no rerun; primary first; comparisons last',
             references='separate, sequential after primary/comparison; 110s per model under cumulative 1800s')
    save(out/'FREEZE.json',cfg);print('freeze',sha(out/'FREEZE.json'),flush=True)

def launch(cfg,job,folder,command,env,spent,limit):
    assert not folder.exists();folder.mkdir(parents=True)
    if spent+job['outer']>limit:
        save(folder/'UNRUN_BUDGET.json',dict(spent=spent,reservation=job['outer'],limit=limit));return None
    receipts=folder/'OWNED.jsonl'
    supervisor=[cfg['python']['candidate'],str(Path(cfg['out'])/'runner/strict_supervisor.py'),
        '--ledger',str(receipts),'--scope','fm36','--job',job['id'],'--timeout',str(job['outer']),
        '--mem-gib','3','--interval','.02','--cwd',str(Path(cfg['out'])/'runner'),
        '--stdout',str(folder/'stdout.log'),'--stderr',str(folder/'stderr.log'),'--',*command]
    save(folder/'LAUNCH.json',dict(job=job,command=command,supervisor=supervisor,
        reservation=dict(prior_owned_s=spent,outer_reserved_s=job['outer'],cap_s=limit),
        environment={k:env[k] for k in (*cfg['environment'],'PYTHONPATH') if k in env}))
    start=time.monotonic()
    with (folder/'supervisor.log').open('w') as log:p=subprocess.run(supervisor,env=env,cwd=cfg['out'],stdout=log,stderr=log)
    owned=time.monotonic()-start
    rows=[json.loads(l) for l in receipts.read_text().splitlines()] if receipts.exists() else []
    terminal=next((r for r in reversed(rows) if r.get('kind')=='RECEIPT'),None)
    record=dict(job=job,owned_wall_s=owned,cumulative_owned_s=spent+owned,terminal=terminal,returncode=p.returncode)
    assert terminal and terminal.get('cleanup_unresolved') is False,'ownership must close before another launch'
    return record

def run(out,references=False):
    out=Path(out).resolve();cfg=read(out/'FREEZE.json');repo=Path(cfg['repo'])
    assert git(repo,'rev-parse','HEAD')==cfg['freeze_commit'] and git(repo,'status','--porcelain')==''
    for p,h in cfg['files'].items():assert sha(out/p)==h,p
    assert sha(cfg['libdai'])==cfg['libdai_sha256']
    ledger=out/('REFERENCE_RECEIPTS.jsonl' if references else 'LAUNCH_RECEIPTS.jsonl')
    assert not ledger.exists(),'retain first outcomes; no second campaign'
    ledger.touch();spent=0;inv=read(out/'INVENTORY.json')
    jobs=([dict(id=m['name'],model=m,outer=cfg['reference_outer']) for m in inv['models']]
          if references else cfg['jobs'])
    for job in jobs:
        folder=out/('references' if references else 'runs')/job['id'];env=dict(os.environ,**cfg['environment'])
        for k in ('PGM_WORK_LEDGER_DIR','PGM_WORK_SOURCE','PGM_IR_LEDGER_DIR'):env.pop(k,None)
        if references:
            m=job['model'];env['PYTHONPATH']=str(repo)
            command=[cfg['reference_python'],'-m','research.promedas36.reference',m['model'],m['semantic'],str(folder/'result.json')]
            limit=cfg['reference_limit']
        else:
            task=read(out/'tasks'/(job['task']+'.json'));env['PYTHONPATH']=str(out/'runner');limit=cfg['limit']
            if job['arm'] in ('candidate','base'):
                command=[cfg['python'][job['arm']],str(out/'runner/public_probe.py'),str(out/'tasks'/(job['task']+'.json')),str(folder/'result.json')]
            else:
                query=out/'tasks'/(job['task']+'.txt')
                # Query text construction is charged to the ordinary comparator wrapper below.
                command=[cfg['python']['candidate'],str(out/'runner/comparator_probe.py'),str(out/'tasks'/(job['task']+'.json')),
                         str(folder),cfg['libdai'],cfg['algorithms'][job['arm']]]
        record=launch(cfg,job,folder,command,env,spent,limit)
        if record is None:continue
        spent=record['cumulative_owned_s']
        record['result_sha256']=sha(folder/'result.json') if (folder/'result.json').exists() else None
        with ledger.open('a') as f:f.write(json.dumps(record)+'\n');f.flush();os.fsync(f.fileno())
        result=read(folder/'result.json') if (folder/'result.json').exists() else {}
        print(json.dumps(dict(id=job['id'],outcome=result.get('outcome'),published=result.get('published'),
                             owned_s=round(record['owned_wall_s'],3),cumulative_s=round(spent,3),closure=record['terminal']['outcome'])),flush=True)
    save(out/('REFERENCES_FINISHED.json' if references else 'FINISHED.json'),dict(owned_s=spent,limit=limit,
         source_unchanged=git(repo,'rev-parse','HEAD:src')==SRC,tests_unchanged=git(repo,'rev-parse','HEAD:tests')==TESTS))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','run','references']);p.add_argument('out');p.add_argument('--repo',default='pgm');a=p.parse_args()
    if a.action=='freeze':freeze(a.out,a.repo)
    else:run(a.out,a.action=='references')
