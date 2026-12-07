"""One closed owned job per invocation; frozen order and no automatic replay."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

BASE='4d2425d9392c93a936160cfe3da90c8ee5cc2543'
FM36='608aa8bb5fc274fcc45a8d815f918476ca647566'
PRIMARY=['A096-ALL','B096-ALL','D096-ALL','A128-ALL','B128-ALL',
         'B128-FOCUSED','C128-FOCUSED','C128-ALL','D128-ALL','D128-FOCUSED']
CONTROLS=['A032-FOCUSED','C032-FOCUSED','A064-ALL','C064-ALL']

def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def git(repo,*args):return subprocess.check_output(['git',*args],cwd=repo,text=True).strip()

def freeze(out,repo):
    out=Path(out).resolve();repo=Path(repo).resolve()
    assert not (out/'FREEZE.json').exists() and not git(repo,'status','--porcelain')
    jobs=[dict(id='CONTROL-'+t,task=t,arm='candidate',cohort='control') for t in CONTROLS]
    jobs += [dict(id=t,task=t,arm='candidate',cohort='primary') for t in PRIMARY]
    for t in ['A064-ALL','C064-ALL','A128-ALL','C128-ALL']:
        for arm in ['base','JTREE','BP']:
            jobs.append(dict(id=t+'-'+arm,task=t,arm=arm,cohort='comparison'))
    for j in jobs:j.update(outer=122,internal=120)
    assert len(jobs)==26
    files={str(p.relative_to(out)):sha(p) for top in ['inputs','controls','tasks','runner','wheels','native-cache','comparator','references','setup']
           for p in (out/top).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
    for name in ['ENVIRONMENT.json','INVENTORY.json','ORIGINAL_FREEZE.json','ORIGINAL_MANIFEST.json',
                 'AUTHORIZATION.txt','PREDICTIONS.json','ORIGINAL_PREDICTIONS.json',
                 'ORIGINAL_REFERENCE_RECEIPTS.jsonl','ORIGINAL_COMPLETE_EVIDENCE.tar.xz',
                 'FIELD_MARSHAL_REVIEW.md']:
        files[name]=sha(out/name)
    unchanged={name:git(repo,'rev-parse','HEAD:'+name)==git(repo,'rev-parse',BASE+':'+name)
               for name in ['src/pgm/algorithms','src/pgm/planning','src/pgm/policies','src/pgm/contracts.py']}
    assert all(unchanged.values())
    save(out/'FREEZE.json',dict(schema='pgm.fm36r/1',base=BASE,fm36_delivery=FM36,
        commit=git(repo,'rev-parse','HEAD'),src=git(repo,'rev-parse','HEAD:src'),tests=git(repo,'rev-parse','HEAD:tests'),
        repo=str(repo),out=str(out),jobs=jobs,files=files,unchanged=unchanged,limit=5400,
        environment=read(out/'ENVIRONMENT.json'),python={arm:str(out/(arm+'-wheel/bin/python')) for arm in ['candidate','base']},
        libdai=str(out/'comparator/libdai_plain'),
        algorithms=dict(JTREE='JTREE[inference=SUMPROD,updates=HUGIN,maxmem=3221225472]',
                        BP='BP[inference=SUMPROD,updates=SEQMAX,logdomain=0,tol=1e-9,maxiter=10000,damping=0.0,maxtime=120]'),
        epoch=time.time(),rule='One invocation per next job; reserve122; charge actual closed controller/supervisor ownership. Any missing terminal receipt blocks subsequent launches. No rerun.',
        references='Reuse unchanged, binding-verified original FM36 analytical references. No new reference computation. B32 reference and numerical-proof obligations remain open.'))
    print(json.dumps(dict(freeze_sha256=sha(out/'FREEZE.json'),jobs=len(jobs))))

def next_job(out):
    out=Path(out).resolve();cfg=read(out/'FREEZE.json');repo=Path(cfg['repo'])
    assert git(repo,'rev-parse','HEAD')==cfg['commit'] and git(repo,'status','--porcelain')=='', 'frozen source changed'
    assert (out/'PROSPECTIVE_SAVE.json').exists(), 'save prospective evidence before inference'
    for name,h in cfg['files'].items():assert sha(out/name)==h,name
    ledger=out/'LAUNCH_RECEIPTS.jsonl';rows=[json.loads(x) for x in ledger.read_text().splitlines()] if ledger.exists() else []
    assert [r['job'] for r in rows]==cfg['jobs'][:len(rows)]
    for r in rows:
        assert r['terminal']['group_empty_at_receipt'] and not r['terminal']['cleanup_unresolved'] and not r['terminal']['nested_groups_live_at_receipt']
    spent=sum(r['owned_wall_s'] for r in rows)
    if len(rows)==len(cfg['jobs']):
        print(json.dumps(dict(done=True,owned_s=spent,jobs=len(rows))));return
    job=cfg['jobs'][len(rows)];folder=out/'runs'/job['id']
    assert not folder.exists(), 'Prior launch did not close; do not replay or hide its outcome'
    folder.mkdir(parents=True)
    if spent+job['outer']>cfg['limit']:
        save(folder/'UNRUN_BUDGET.json',dict(prior=spent,reservation=job['outer'],cap=cfg['limit']))
        raise SystemExit('UNRUN_BUDGET')
    env=dict(os.environ,**cfg['environment'],PYTHONPATH=str(out/'runner'))
    for k in ['PGM_WORK_LEDGER_DIR','PGM_WORK_SOURCE','PGM_IR_LEDGER_DIR','GBIDI_OWNER_DIR','GBIDI_PARENT_JID']:env.pop(k,None)
    task=out/'tasks'/(job['task']+'.json')
    if job['arm'] in ['candidate','base']:
        command=[cfg['python'][job['arm']],str(out/'runner/public_probe.py'),str(task),str(folder/'result.json')]
    else:
        command=[cfg['python']['candidate'],str(out/'runner/comparator_probe.py'),str(task),str(folder),cfg['libdai'],cfg['algorithms'][job['arm']]]
    supervisor=[cfg['python']['candidate'],str(out/'runner/strict_supervisor.py'),'--ledger',str(folder/'OWNED.jsonl'),
        '--scope','fm36r','--job',job['id'],'--timeout','122','--mem-gib','3','--interval','.02',
        '--cwd',str(out/'runner'),'--stdout',str(folder/'stdout.log'),'--stderr',str(folder/'stderr.log'),'--',*command]
    save(folder/'LAUNCH.json',dict(job=job,command=command,supervisor=supervisor,
        reservation=dict(prior_owned_s=spent,outer_reserved_s=122,cap_s=cfg['limit']),environment=cfg['environment'],epoch=time.time()))
    start=time.monotonic()
    with (folder/'supervisor.log').open('w') as log:
        process=subprocess.run(supervisor,cwd=out/'runner',env=env,stdout=log,stderr=log)
    owned=time.monotonic()-start
    receipts=[json.loads(x) for x in (folder/'OWNED.jsonl').read_text().splitlines()]
    terminal=next((x for x in reversed(receipts) if x.get('kind')=='RECEIPT'),None)
    assert terminal and terminal.get('group_empty_at_receipt') and terminal.get('cleanup_unresolved') is False and not terminal.get('nested_groups_live_at_receipt'), 'ownership must close'
    record=dict(job=job,owned_wall_s=owned,cumulative_owned_s=spent+owned,terminal=terminal,returncode=process.returncode,
                result_sha256=sha(folder/'result.json') if (folder/'result.json').exists() else None)
    save(folder/'CLOSED.json',record)
    with ledger.open('a') as f:f.write(json.dumps(record)+'\n');f.flush();os.fsync(f.fileno())
    if len(rows)+1==len(cfg['jobs']):save(out/'FINISHED.json',dict(jobs=len(cfg['jobs']),owned_s=spent+owned,limit=cfg['limit'],all_owned_closed=True))
    result=read(folder/'result.json') if (folder/'result.json').exists() else {}
    print(json.dumps(dict(id=job['id'],outcome=result.get('outcome'),published=result.get('published'),owned_s=owned,
                         cumulative_s=spent+owned,closure=terminal['outcome'],index=len(rows)+1)),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['freeze','next']);parser.add_argument('out');parser.add_argument('--repo')
    a=parser.parse_args();freeze(a.out,a.repo) if a.action=='freeze' else next_job(a.out)
