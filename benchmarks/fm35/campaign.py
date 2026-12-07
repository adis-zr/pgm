"""Sequential, prospectively bounded public integration qualification.

Run from the source checkout; every inference child uses an installed wheel
outside it. Preparation only copies hash-verified original input/reference bytes.
Certificate checks are written separately from raw observations and receipts.
"""
import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import time

BASE='e6b865b69179add73e19c526279a6f0accae7a20'
LIMIT=5400
NUMERIC=('outcome','answers','positive_mass_witness','attempts','phase','fingerprint',
         'question_fingerprint','work','queries','epsilon','delta')

def read(p):return json.loads(Path(p).read_text())
def save(p,d):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(d,sort_keys=True,indent=2)+'\n')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def digest(d):return hashlib.sha256(json.dumps(d,sort_keys=True).encode()).hexdigest()
def git(root,*args):return subprocess.check_output(['git',*args],cwd=root,text=True).strip()


def prepare(a):
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    root=a.repo.resolve();work=root.parent
    source33=work/'evidence/fm33/FM33';source34=work/'evidence/fm34/FM34/evidence'
    sources={}
    for source in (source33,source34):
        for p in source.rglob('*'):
            if p.is_file() and (p.suffix in ('.uai','.evid','.json')):
                sources.setdefault(sha(p),p)
    paths={};relocations=[]
    def copied(identity,name,original):
        if identity in paths:return paths[identity]
        src=sources[identity];dst=out/'inputs'/name;dst.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(src,dst);assert sha(dst)==identity
        paths[identity]=str(dst)
        relocations.append(dict(original=original,source=str(src),path=str(dst),sha256=identity))
        return str(dst)
    panel=[]
    for r in read(source33/'INVENTORY.json'):
        t=r['task'];index=r['index'];name=t['model_name']
        model=copied(t['model_sha256'],name+'.uai',t['model'])
        evidence=copied(t['evidence_sha256'],name+'.uai.evid',t['model']+'.evid')
        # Distinct models can share evidence bytes; each needs its own sidecar.
        if evidence!=model+'.evid':shutil.copyfile(evidence,model+'.evid')
        reference=copied(r['reference_sha256'],name+'.reference.json',r['reference_path'])
        query=copied(r['query_sha256'],f'query-{index:04d}.json',r['query_path'])
        assert read(query)==t['queries']
        old=source33/'requests'/f'{index:04d}'/'plain/result.json'
        original=out/'historical'/f'fm33-{index:04d}.json';original.parent.mkdir(exist_ok=True)
        shutil.copyfile(old,original)
        panel.append(dict(name=t['name'],model=model,queries=read(query),query_file=query,
            reference=reference,reference_sha256=r['reference_sha256'],historical=str(original),
            historical_sha256=sha(original),index=index,scope=t['scope'],stratum=r['stratum'],
            epsilon='1/200',delta='0',mode='deterministic',seed=1,
            binding={k:t[k] for k in ('model_sha256','evidence_sha256')}))
    assert len(panel)==80 and sum(len(t['queries']) for t in panel)==67662
    controls=[]
    for r in read(source34/'INVENTORY.json'):
        t=r['task'];index=r['index'];name=t['model_name']
        model=copied(t['model_sha256'],name+'.uai',t['model'])
        evidence=copied(t['evidence_sha256'],name+'.uai.evid',t['model']+'.evid')
        if evidence!=model+'.evid':shutil.copyfile(evidence,model+'.evid')
        reference=copied(r['reference_sha256'],name+'.reference.json',r['reference_path'])
        original=out/'historical'/f'fm34-{index:04d}.json'
        shutil.copyfile(source34/'requests'/f'{index:04d}'/'plain/result.json',original)
        controls.append(dict(name=t['name']+'--'+r['group'],model=model,queries=t['queries'],
            reference=reference,reference_sha256=r['reference_sha256'],historical=str(original),
            historical_sha256=sha(original),index=index,forced=r['forced'],epsilon='1/200',
            delta='0',mode='deterministic',seed=1,binding={k:t[k] for k in ('model_sha256','evidence_sha256')}))
    # Reconstruct the original Round27 preparation algorithm from the same 28
    # original models. Preserve its hash order, query/contract choices and seeds.
    from pgm.model.uai import read_uai
    from benchmarks.external.promedas27 import DEVELOPMENT
    preservation=[]
    models={Path(t['model']).stem:t for t in panel if t['stratum']=='real'}
    assert len(models)==28
    for name,t in sorted(models.items()):
        model,b=read_uai(t['model']);vs=[v for v in range(len(model['cards'])) if v not in model['evidence']]
        ordered=sorted(vs,key=lambda v:digest(['promedas23-query',b['model_sha256'],v]))
        for scope,qs in [('single',[(ordered[0],1)]),('eight',[(v,s) for v in ordered[:8] for s in (0,1)]),('all',None)]:
            preservation.append(dict(t,name=name+'--'+scope,queries=qs,scope=scope,
                epsilon='1/200',delta='1/1000000',mode='auto',model_name=name))
    contrast=sorted(DEVELOPMENT,key=lambda n:digest(['promedas23-contracts',n]))[:4]
    for t in tuple(preservation):
        if t['model_name'] not in contrast or t['scope']!='single':continue
        for label,mode,eps in [('exact','exact','1/200'),('tight','deterministic','1/1000'),('loose','auto','1/20')]:
            preservation.append(dict(t,name=t['name']+'--'+label,scope='contract-'+label,mode=mode,epsilon=eps))
    preservation.sort(key=lambda t:digest(['promedas23-order',t['name']]))
    assert len(preservation)==96
    for group,items in [('panel',panel),('controls',controls),('preservation',preservation)]:
        for i,t in enumerate(items):save(out/'tasks'/group/f'{i:04d}.json',t)
    save(out/'INVENTORY.json',dict(panel=panel,controls=controls,preservation=preservation))
    save(out/'RELOCATIONS.json',relocations)
    runner=out/'runner';runner.mkdir()
    shutil.copyfile(Path(__file__).with_name('pgm_fm35_probe.py'),runner/'pgm_fm35_probe.py')
    save(out/'PREPARED.json',dict(base=BASE,inputs=len(relocations),coordinates=67662,
        original80_inventory_sha256=sha(source33/'INVENTORY.json'),
        original34_inventory_sha256=sha(source34/'INVENTORY.json'),
        round27_driver_sha256=sha(root/'benchmarks/external/promedas27.py')))


def freeze(a):
    out=a.out.resolve();root=a.repo.resolve();work=root.parent
    inv=read(out/'INVENTORY.json');jobs=[]
    for rep in (1,2):
        for i,t in enumerate(inv['preservation']):
            seed=int(digest(['promedas23-seed',t['binding']['model_sha256'],rep])[:15],16)
            arms=['base','candidate']
            if (i+rep)%2:arms.reverse()
            for arm in arms:jobs.append(dict(id=f'preserve-{rep}-{i:04d}-{arm}',group='preservation',index=i,
                arm=arm,rep=rep,seed=seed,internal=7.5,outer=8,kind='cli'))
    for i,t in enumerate(inv['controls']):
        jobs.append(dict(id=f'fidelity-{i:04d}',group='controls',index=i,arm='candidate',rep=1,
                         seed=1,internal=120,outer=122,kind='kernel'))
    for i,t in enumerate(inv['panel']):
        arms=['base','candidate'] if i%2==0 else ['candidate','base']
        for arm in arms:jobs.append(dict(id=f'panel-{i:04d}-{arm}',group='panel',index=i,arm=arm,
                                        rep=1,seed=1,internal=120,outer=122,kind='public'))
        jobs.append(dict(id=f'replay-{i:04d}',group='panel',index=i,arm='candidate',rep=1,
                         seed=1,internal=600,outer=602,kind='replay',conditional='candidate invoked promoted portfolio'))
    assert git(root,'status','--porcelain')==''
    files={str(p.relative_to(out)):sha(p) for top in ('inputs','historical','tasks','runner')
           for p in (out/top).rglob('*') if p.is_file()}
    cfg=dict(schema='pgm.fm35-campaign/1',base=BASE,candidate=git(root,'rev-parse','HEAD'),
        src=git(root,'rev-parse','HEAD:src'),tests=git(root,'rev-parse','HEAD:tests'),
        repo=str(root),out=str(out),limit=LIMIT,jobs=jobs,files=files,
        inventory_sha256=sha(out/'INVENTORY.json'),harness_sha256=sha(__file__),
        python={arm:str(work/(arm+'-wheel')/'bin/python') for arm in ('base','candidate')},
        observer=str(work/'evidence/fm33/FM33/frozen_observer'),
        supervisor=str(root/'benchmarks/external/strict_supervisor.py'),
        wheel_sha256={arm:{p.name:sha(p) for p in (work/'fm35/wheels'/arm).glob('*.whl')} for arm in ('base','candidate')},
        native_files={str(p.relative_to(work)):sha(p) for p in Path(os.environ['PGM_NATIVE_CACHE']).rglob('*') if p.is_file()},
        observer_files={p.name:sha(p) for p in (work/'evidence/fm33/FM33/frozen_observer').iterdir() if p.is_file()},
        native_cache=os.environ['PGM_NATIVE_CACHE'],environment={k:v for k,v in os.environ.items()
            if k in ('CC','CXX','LD_LIBRARY_PATH','CPATH','LIBRARY_PATH','PGM_NATIVE_CACHE',
                     'OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')},
        comparison='raw records and owned receipts separate from independent reference, geometry and preservation validation',
        budget_rule='reserve whole next outer limit before every launch; charge actual owned closure; stop at first unfit job',
        replay_rule='consume recorded physical plan, preserve admissions; compare numerical fields and directed arithmetic; observer time diagnostic only')
    save(out/'FREEZE.json',cfg)
    print(json.dumps(dict(candidate=cfg['candidate'],jobs=len(jobs),freeze_sha256=sha(out/'FREEZE.json'))))


def public_numeric(d):
    attempt=next((x for x in d.get('attempts',[]) if (x.get('mechanism') or {}).get('route')=='promedas_portfolio'),None)
    if attempt is None:return None,None
    plan=attempt['configuration']['promedas_portfolio']['plan'];m=attempt['mechanism']
    rows=[];method={}
    # The numerical executor keeps the first certified row. Completed public
    # portfolio calls have only this producer; source metadata is not arithmetic.
    for r in d['answers']:
        if r['guarantee']=='NOT_PUBLISHED':continue
        rows.append({k:r[k] for k in ('variable','state','lo','hi','point','guarantee')})
    expected=dict(answers=rows,positive_mass_witness=d['positive_mass_witness'],
                  attempts=m['portfolio_attempts'],work=m['work'])
    return plan,expected


def run(a):
    out=a.out.resolve();cfg=read(out/'FREEZE.json');inv=read(out/'INVENTORY.json')
    assert sha(out/'INVENTORY.json')==cfg['inventory_sha256']
    assert git(cfg['repo'],'status','--porcelain')==''
    if not a.resume:
        assert sha(__file__)==cfg['harness_sha256'] and git(cfg['repo'],'rev-parse','HEAD')==cfg['candidate']
    else:
        assert git(cfg['repo'],'rev-parse','HEAD:src')==cfg['src']
        assert git(cfg['repo'],'rev-parse','HEAD:tests')==cfg['tests']
        original=subprocess.check_output(['git','show',cfg['candidate']+':benchmarks/fm35/campaign.py'],cwd=cfg['repo'])
        assert hashlib.sha256(original).hexdigest()==cfg['harness_sha256']
    for name,h in cfg['files'].items():assert sha(out/name)==h,name
    ledger=out/'LAUNCH_RECEIPTS.jsonl';stopped=False;done=set()
    if not a.resume:
        assert not ledger.exists(),'do not overwrite a campaign'
        ledger.touch();spent=0
        save(out/'STARTED.json',dict(time=time.time(),freeze_sha256=sha(out/'FREEZE.json')))
    else:
        previous=[json.loads(x) for x in ledger.read_text().splitlines()]
        done={x['job']['id'] for x in previous};spent=sum(x['owned_wall_s'] for x in previous)
        recovery=out/'RECOVERY_CHARGES.jsonl'
        if recovery.exists():spent+=sum(json.loads(x)['charged_s'] for x in recovery.read_text().splitlines())
        snapshot=dict(time=time.time(),head=git(cfg['repo'],'rev-parse','HEAD'),source=cfg['src'],tests=cfg['tests'],original_freeze_sha256=sha(out/'FREEZE.json'),previous_ledger_sha256=sha(ledger),completed=len(done),prior_spent_s=spent,reason='execution environment restart; resume only missing jobs in original order')
        save(out/('RESUME-'+str(len(done))+'.json'),snapshot)
    for position,job in enumerate(cfg['jobs']):
        if job['id'] in done:continue
        folder=out/'runs'/job['id']
        if folder.exists():
            assert a.resume
            if (folder/'SKIPPED.json').exists() or (folder/'UNRUN_BUDGET.json').exists():continue
            raw=[json.loads(x) for x in (folder/'OWNED.jsonl').read_text().splitlines()] if (folder/'OWNED.jsonl').exists() else []
            assert not any(r.get('kind')=='RECEIPT' for r in raw),'completed receipt needs explicit reconciliation'
            charge=job['outer'] if (folder/'LAUNCH.json').exists() else 0
            interrupted=out/'interrupted'/job['id'];interrupted.parent.mkdir(exist_ok=True)
            assert not interrupted.exists(),'do not overwrite earlier interruption'
            folder.rename(interrupted);spent+=charge
            with (out/'RECOVERY_CHARGES.jsonl').open('a') as f:
                f.write(json.dumps(dict(job=job['id'],charged_s=charge,reason='environment terminated before terminal ownership receipt; full allowed charge',evidence=str(interrupted)))+'\n');f.flush();os.fsync(f.fileno())
        folder.mkdir(parents=True)
        task=dict(inv[job['group']][job['index']],seed=job['seed'])
        save(folder/'task.json',task)
        plan=None
        if job['kind']=='replay':
            origin=out/'runs'/f"panel-{job['index']:04d}-candidate"/'result.json'
            if origin.exists():plan,expected=public_numeric(read(origin))
            if plan is None:
                save(folder/'SKIPPED.json',dict(reason='NO_PROMOTED_PORTFOLIO',not_an_inference_result=True));continue
            save(folder/'expected.json',expected)
        if stopped or spent+job['outer']>cfg['limit']:
            stopped=True;save(folder/'UNRUN_BUDGET.json',dict(spent=spent,required_outer=job['outer'],limit=cfg['limit']));continue
        if job['kind']=='kernel':plan=read(task['historical'])['plan']
        if plan is not None:save(folder/'plan.json',plan)
        env=dict(os.environ,**cfg['environment'],PYTHONPATH=str(out/'runner'))
        env.pop('PGM_WORK_LEDGER_DIR',None);env.pop('PGM_WORK_SOURCE',None)
        python=cfg['python'][job['arm']]
        if job['kind']=='cli':
            command=[python,'-m','pgm','--input',task['model'],'--output',str(folder/'result.json'),
                '--budget',str(job['internal']),'--memory-mib','3072','--epsilon',task['epsilon'],
                '--delta',task['delta'],'--mode',task['mode'],'--seed',str(job['seed'])]
            for v,s in task['queries'] or []:command+=['--query',f'{v}:{s}']
        else:
            command=[python,'-m','pgm_fm35_probe','kernel' if plan is not None else 'public',
                '--task',str(folder/'task.json'),'--out',str(folder/'result.json'),'--seconds',str(job['internal'])]
            if plan is not None:command+=['--plan',str(folder/'plan.json')]
        if job['kind']=='replay':
            env.update(PYTHONPATH=cfg['observer']+os.pathsep+str(out/'runner'),
                       PGM_WORK_LEDGER_DIR=str(folder/'work'),PGM_WORK_SOURCE=cfg['candidate'])
        receipts=folder/'OWNED.jsonl'
        supervisor=[cfg['python']['candidate'],cfg['supervisor'],'--ledger',str(receipts),
            '--scope','fm35','--job',job['id'],'--timeout',str(job['outer']),
            '--mem-gib','3','--interval','.02','--cwd',str(out/'runner'),
            '--stdout',str(folder/'stdout.log'),'--stderr',str(folder/'stderr.log'),'--',*command]
        save(folder/'LAUNCH.json',dict(job=job,command=command,supervisor=supervisor,environment={k:env[k] for k in (*cfg['environment'],'PYTHONPATH','PGM_WORK_LEDGER_DIR','PGM_WORK_SOURCE') if k in env},
            reservation=dict(prior_owned_s=spent,outer_reserved_s=job['outer'],cap_s=cfg['limit'])))
        started=time.monotonic()
        with (folder/'supervisor.log').open('w') as log:
            proc=subprocess.run(supervisor,env=env,cwd=out/'runner',stdout=log,stderr=log)
        owned=time.monotonic()-started;spent+=owned
        raw=[json.loads(x) for x in receipts.read_text().splitlines()] if receipts.exists() else []
        terminal=next((r for r in reversed(raw) if r.get('kind')=='RECEIPT'),None)
        entry=dict(job=job,position=position,owned_wall_s=owned,cumulative_owned_s=spent,
            supervisor_returncode=proc.returncode,terminal=terminal,result_sha256=sha(folder/'result.json') if (folder/'result.json').exists() else None)
        with ledger.open('a') as f:f.write(json.dumps(entry)+'\n');f.flush();os.fsync(f.fileno())
        result=read(folder/'result.json') if (folder/'result.json').exists() else {}
        print(json.dumps(dict(position=position+1,id=job['id'],outcome=result.get('outcome'),
            published=result.get('published',len(result.get('answers',[]))),owned_s=owned,cumulative_s=spent)),flush=True)
        if terminal is None or terminal.get('cleanup_unresolved') or terminal.get('outcome') in ('LAUNCH_FAILED','SUPERVISOR_ERROR_AFTER_LAUNCH'):
            save(out/'LAUNCH_FAILURE.json',entry)
            break
    save(out/'FINISHED.json',dict(owned_wall_s=spent,limit=cfg['limit'],budget_stopped=stopped,
        candidate_source_unchanged=git(cfg['repo'],'rev-parse','HEAD:src')==cfg['src'] and git(cfg['repo'],'rev-parse','HEAD:tests')==cfg['tests'] and git(cfg['repo'],'status','--porcelain')==''))


def validate(task,d):
    truth=read(task['reference']);refs={(r.get('variable',r.get('var')),r['state']):r for r in truth['answers']}
    if task['queries'] is None:
        requested=set(refs)
    else:requested={tuple(q) for q in task['queries']}
    errors=[];published=set();labels={};max_error=F(0)
    if d.get('binding')!=task['binding']:errors.append('source binding')
    if d.get('hard_deadline_respected') is False:errors.append('late API return')
    for r in d.get('answers',[]):
        if r.get('guarantee')=='NOT_PUBLISHED':continue
        q=r.get('variable',r.get('var')),r['state'];g=r['guarantee']
        if q not in requested or q in published:errors.append('foreign/duplicate coordinate');continue
        lo,hi,p=map(F,(r['lo'],r['hi'],r['point']));eps=F(task['epsilon'])
        if not 0<=lo<=p<=hi<=1 or max(p-lo,hi-p)>eps:errors.append('geometry')
        if g=='EXACT' and lo!=hi:errors.append('false EXACT')
        if task['mode']=='exact' and g!='EXACT':errors.append('exact mode')
        if task['mode']=='deterministic' and g not in ('EXACT','DETERMINISTIC'):errors.append('deterministic mode')
        ref=refs[q];rl,rh=F(ref['lo']),F(ref['hi'])
        err=max(abs(p-rl),abs(p-rh));max_error=max(max_error,err)
        if lo>rh or hi<rl:errors.append('disjoint independent reference')
        if err>eps:errors.append('independent point-error upper bound')
        published.add(q);labels[q]=g
    if published and not d.get('positive_mass_witness'):errors.append('missing global mass')
    complete=d.get('outcome')=='COMPLETE' and published==requested and d.get('positive_mass_witness') is True
    return dict(valid=not errors,errors=sorted(set(errors)),complete=complete,published=len(published),
        coordinates=sorted(published),labels={f'{v}:{s}':g for (v,s),g in labels.items()},
        max_reference_error_upper=str(max_error),reference_sha256=sha(task['reference']))


def analyze(a):
    out=a.out.resolve();cfg=read(out/'FREEZE.json');rows=[];checks=[];index={}
    for line in (out/'LAUNCH_RECEIPTS.jsonl').read_text().splitlines():
        receipt=json.loads(line);job=receipt['job'];folder=out/'runs'/job['id']
        d=read(folder/'result.json') if (folder/'result.json').exists() else {}
        task=read(folder/'task.json');check=validate(task,d)
        terminal=receipt.get('terminal') or {}
        check['owned_valid']=(terminal.get('natural_completion') is True and terminal.get('wall_s',1e9)<=job['outer'] and terminal.get('peak_tree_rss_bytes',1e99)<=3*(1<<30) and not terminal.get('cleanup_unresolved'))
        if not check['owned_valid']:
            check['valid']=False;check['errors'].append('owned execution failed or exceeded limit')
        check['job']=job['id']
        if job['kind']=='kernel':
            old=read(task['historical'])
            check['numerical_parity']=all(d.get(k)==old.get(k) for k in NUMERIC)
            check['parity_differences']=[k for k in NUMERIC if d.get(k)!=old.get(k)]
        if job['kind']=='replay':
            expected=read(folder/'expected.json')
            got=dict(answers=[{k:r[k] for k in ('variable','state','lo','hi','point','guarantee')} for r in d.get('answers',[])],
                positive_mass_witness=d.get('positive_mass_witness'),attempts=d.get('attempts'),work=d.get('work'))
            check['numerical_parity']=got==expected
            check['parity_differences']=[k for k in expected if got.get(k)!=expected[k]]
            ledgers=[read(p) for p in (folder/'work').glob('*.json') if not p.name.endswith('.start.json')]
            check['observer_terminal']=bool(ledgers) and all(x.get('terminal') for x in ledgers)
        rows.append(dict(job,**{k:check[k] for k in ('valid','complete','published')},outcome=d.get('outcome'),
            name=task['name'],scope=task.get('scope'),mode=task['mode'],guarantee=d.get('guarantee'),api_wall_s=d.get('api_wall_s',d.get('wall_s',d.get('elapsed_s'))),
            owned_wall_s=receipt['owned_wall_s'],peak_tree_rss_bytes=terminal.get('peak_tree_rss_bytes'),
            charged_work=d.get('work'),attempt_work=[dict(backend=x.get('backend'),work=x.get('work'),mechanism_work=(x.get('mechanism') or {}).get('work')) for x in d.get('attempts',[])],routes=[(x.get('mechanism') or {}).get('route',x['backend']) for x in d.get('attempts',[]) if 'backend' in x]))
        index[job['group'],job['index'],job['rep'],job['arm']]=check,d,rows[-1]
        checks.append(check)
    losses=[];slow=[];pairs=[]
    for key,(b,bd,br) in index.items():
        group,i,rep,arm=key
        if group!='preservation' or arm!='base':continue
        c,cd,cr=index.get((group,i,rep,'candidate'),({}, {}, {}))
        missing=set(map(tuple,b['coordinates']))-set(map(tuple,c.get('coordinates',[])))
        rank={'EXACT':0,'DETERMINISTIC':1,'PAC':2}
        weaker=[q for q,g in b['labels'].items() if rank.get(c.get('labels',{}).get(q),99)>rank[g]]
        if missing or weaker or b['complete'] and not c.get('complete'):
            losses.append(dict(index=i,rep=rep,missing=sorted(missing),weaker=weaker))
        if cr:
            ratio=cr['owned_wall_s']/br['owned_wall_s'];extra=cr['owned_wall_s']-br['owned_wall_s']
            pair=dict(index=i,rep=rep,base_s=br['owned_wall_s'],candidate_s=cr['owned_wall_s'],ratio=ratio,extra_s=extra,
                      base_routes=br['routes'],candidate_routes=cr['routes'])
            pairs.append(pair)
            if ratio>1.25 and extra>.1:slow.append(pair)
    groups={}
    for group in ('preservation','controls','panel'):
        for arm in ('base','candidate'):
            rs=[r for r in rows if r['group']==group and r['arm']==arm and r['kind']!='replay']
            groups[group+'_'+arm]=dict(requests=len(rs),complete=sum(r['complete'] and r['valid'] for r in rs),
                published=sum(r['published'] for r in rs if r['valid']),owned_wall_s=sum(r['owned_wall_s'] for r in rs))
    by_scope={}
    for row in rows:
        if row['group']!='preservation':continue
        key=f"rep{row['rep']}:{row['scope']}:{row['mode']}:{row['arm']}"
        by_scope.setdefault(key,[]).append(row)
    scope_summary={k:dict(requests=len(v),complete=sum(x['valid'] and x['complete'] for x in v),published=sum(x['published'] for x in v if x['valid']),owned_s=sum(x['owned_wall_s'] for x in v),median_owned_s=statistics.median(x['owned_wall_s'] for x in v)) for k,v in by_scope.items()}
    save(out/'validation/PRESERVATION_SCOPES.json',scope_summary)
    summary=dict(groups=groups,preservation_losses=losses,material_slow_pairs=slow,
        numerical_mismatches=[c for c in checks if c.get('numerical_parity') is False],
        invalid_results=[c for c in checks if not c['valid']],
        replays=sum(r['kind']=='replay' for r in rows),
        observer_missing=[c['job'] for c in checks if c.get('observer_terminal') is False],
        unrun_budget=len(list((out/'runs').glob('*/UNRUN_BUDGET.json'))),
        total_owned_s=sum(r['owned_wall_s'] for r in rows)+sum(json.loads(x)['charged_s'] for x in (out/'RECOVERY_CHARGES.jsonl').read_text().splitlines()) if (out/'RECOVERY_CHARGES.jsonl').exists() else sum(r['owned_wall_s'] for r in rows),limit=cfg['limit'])
    save(out/'validation/REFERENCE_AND_PARITY_CHECKS.json',checks)
    save(out/'validation/PRESERVATION_PAIRS.json',pairs)
    save(out/'RESULT_ROWS.json',rows);save(out/'SUMMARY.json',summary)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','freeze','run','analyze'])
    p.add_argument('--resume',action='store_true');p.add_argument('--out',type=Path,required=True);p.add_argument('--repo',type=Path,default=Path.cwd())
    a=p.parse_args();globals()[a.action](a)
