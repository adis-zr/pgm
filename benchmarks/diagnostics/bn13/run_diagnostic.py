"""Bounded BN_13 diagnostic, isolated from the original scored campaign."""
from pathlib import Path
import argparse, hashlib, json, os, platform, subprocess, sys, time

REPO=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(REPO/'benchmarks/external'))
import run_performance as campaign
from benchmark_validity import check_public_output

def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,v):
    p.write_text(json.dumps(v,indent=2,sort_keys=True)+'\n')
def git(root,*args):
    return subprocess.check_output(['git','-C',str(root),*args],text=True).strip()
def manifest(root,relative=False):
    paths=[root/x for x in git(root,'ls-files','src').splitlines()]
    return {str(p.relative_to(root) if relative else p):sha(p) for p in paths if p.is_file()}
def verify(f):
    for group in ['sources','harness','natives','inputs']:
        for p,digest in f[group].items():
            if sha(p)!=digest:raise RuntimeError('Frozen identity changed: '+p)
    if sha(Path(sys.executable).resolve())!=f['python_sha256']:raise RuntimeError('Python identity changed')
    for role,root in f['roots'].items():
        if git(root,'rev-parse','HEAD')!=f['commits'][role]:raise RuntimeError('Source HEAD changed')
        if git(root,'status','--porcelain','--untracked-files=no'):raise RuntimeError('Source worktree dirty')
def freeze(root):
    out=root/'runs';out.mkdir(exist_ok=True)
    path=out/'FREEZE.json'
    if path.exists():raise RuntimeError('Freeze already exists')
    protocol=json.loads((REPO/'documentation/performance/bn13/PROTOCOL.json').read_text())
    old=json.loads((root/'prior_raw/FREEZE.json').read_text())
    t=next(t for t in old['tasks'] if t['name']=='BN_13')
    for key in ('model','evidence'):t[key]=str(REPO/t[key+'_relative'])
    roots={k:str(root/k) for k in ['baseline','candidate']}
    sources={p:h for r in roots.values() for p,h in manifest(Path(r)).items()}
    harness={str(p):sha(p) for p in HERE.glob('*.py')}
    harness.update({str(REPO/'documentation/performance/bn13/PROTOCOL.json'):sha(REPO/'documentation/performance/bn13/PROTOCOL.json')})
    for name in ['run_performance.py','run_suite.py','benchmark_validity.py','strict_supervisor.py']:
        p=REPO/'benchmarks/external'/name;harness[str(p)]=sha(p)
    natives={}
    for role in roots:
        for oldp,digest in old['roots'][role]['natives'].items():
            marker='/setup/native/'+role+'/'
            if marker in oldp:
                p=root/'prior_raw/setup/native'/role/oldp.split(marker,1)[1]
                assert sha(p)==digest
                natives[str(p)]=digest
    inputs={t[k]:t[k+'_sha256'] for k in ['model','evidence']}
    commits={role:git(r,'rev-parse','HEAD') for role,r in roots.items()}
    assert commits=={k:protocol['base' if k=='baseline' else 'candidate'] for k in roots}
    assert not git(REPO,'status','--porcelain')
    f=dict(protocol=protocol,roots=roots,commits=commits,sources=sources,harness=harness,natives=natives,inputs=inputs,
           task=t,python=str(Path(sys.executable).absolute()),python_sha256=sha(Path(sys.executable).resolve()),
           harness_commit=git(REPO,'rev-parse','HEAD'),archived_freeze_sha256=sha(root/'prior_raw/FREEZE.json'),
           old_compilers=old['compilers'],contracts=old['contracts'],old_output_protocol=old['protocol'],
           host=dict(platform=platform.platform(),machine=platform.machine(),python=sys.version,cpu_count=os.cpu_count()),
           pip_freeze=subprocess.check_output([sys.executable,'-m','pip','freeze'],text=True).splitlines(),
           frozen_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))
    assert f['python_sha256']==old['python_sha256']
    verify(f);save(path,f)
    print(json.dumps(dict(frozen=True,harness_commit=f['harness_commit'],python_matches=True)),flush=True)
def schedule(phase):
    cells=[]
    if phase=='unobserved':
        for rep in [1,2]:
            for policy in ['accepted','automatic']:
                for seed in [1,2]:
                    arms=['baseline','candidate'] if (rep+seed)%2 else ['candidate','baseline']
                    cells.extend(dict(phase=phase,replicate=rep,seed=seed,policy=policy,arm=a,outer_s=20,inner_s=19.5) for a in arms)
    elif phase=='reserve':
        for seed in [1,2]:
            arms=['baseline','candidate'] if seed==1 else ['candidate','baseline']
            cells.extend(dict(phase=phase,replicate=1,seed=seed,policy='automatic',arm=a,outer_s=20,inner_s=19.5) for a in arms)
    else:
        for outer in [20,30]:
            for seed in [1,2]:
                arms=['baseline','candidate'] if (outer//10+seed)%2 else ['candidate','baseline']
                cells.extend(dict(phase=phase,replicate=1,seed=seed,policy='automatic',arm=a,outer_s=outer,inner_s=outer-.5) for a in arms)
    return cells
def execute(root,phase):
    out=root/'runs';fp=out/({'observed':'FREEZE_OBSERVED.json','reserve':'FREEZE_RESERVE.json'}.get(phase,'FREEZE.json'))
    f=json.loads(fp.read_text());verify(f)
    ledger=out/'RECEIPTS.jsonl'; rows=[]
    for c in schedule(phase):
        job=f"{phase}_{c['arm']}_{c['policy']}_s{c['seed']}_r{c['replicate']}_{c['outer_s']}s"
        folder=out/job
        if (folder/'launch.json').exists():
            if not (folder/'cell.json').exists():raise RuntimeError('Unreconciled launch; no automatic retry: '+job)
            rows.append(json.loads((folder/'cell.json').read_text()));continue
        spent=sum(x['wall_s'] for x in campaign.checks.receipts(ledger) if x['scope']==phase)
        if spent+c['outer_s']>f['protocol']['ceilings_s'][phase]:raise RuntimeError('Phase budget exhausted')
        verify(f);folder.mkdir(exist_ok=False)
        env={k:v for k,v in os.environ.items() if not k.startswith('GBIDI_') and k not in ['PYTHONPATH','PGM_NATIVE_CACHE','PGM_BN13_TRACE']}
        env.update(PYTHONPATH=str(Path(f['roots'][c['arm']])/'src'),PGM_NATIVE_CACHE=str(root/'prior_raw/setup/native'/c['arm']),
                   CXX=f['old_compilers']['CXX'],CC=f['old_compilers']['CC'],OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
                   MKL_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONHASHSEED='0')
        if phase in ('observed','reserve'):
            env['PYTHONPATH']+=os.pathsep+str(HERE);env['PGM_BN13_TRACE']=str(folder/'observer')
            if phase=='reserve':env['PGM_BN13_ENGINE_RESERVE']='0.25'
        cmd=[sys.executable,'-m','pgm','--input',f['task']['model'],'--output',str(folder/'result.json'),
             '--budget',str(c['inner_s']),'--memory-mib','3072','--seed',str(c['seed']),
             '--epsilon','1/200','--delta','1/1000000','--policy',c['policy']]
        sup=[sys.executable,str(REPO/'benchmarks/external/strict_supervisor.py'),'--ledger',str(ledger),
             '--scope',phase,'--job',job,'--timeout',str(c['outer_s']),'--mem-gib','3','--interval','.01',
             '--cwd',f['roots'][c['arm']],'--stdout',str(folder/'stdout.log'),'--stderr',str(folder/'stderr.log'),'--',*cmd]
        save(folder/'launch.json',dict(cell=c,command=cmd,supervisor=sup,environment={k:env[k] for k in ['PYTHONPATH','PGM_NATIVE_CACHE','CXX','OPENBLAS_NUM_THREADS','PYTHONHASHSEED']},started_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())))
        with (folder/'supervisor.log').open('w') as log:subprocess.run(sup,cwd=REPO,env=env,stdout=log,stderr=log)
        receipt=campaign.terminal_receipt(ledger,job);verify(f)
        raw=json.loads((folder/'result.json').read_text()) if (folder/'result.json').exists() else {}
        arm=('BASE_' if c['arm']=='baseline' else 'PGM_')+c['policy'].upper()
        vf=dict(protocol=f['old_output_protocol'],budget_s=c['outer_s'],pgm_allowance_s=c['inner_s'])
        try:checked=check_public_output(vf,folder/'result.json',f['task'],f['contracts'][arm],receipt)
        except Exception as e:checked=dict(output_valid=False,contract_valid=False,validation_error=repr(e))
        complete=bool(checked.get('all_queries_returned') and checked.get('output_valid') and checked.get('contract_valid') and receipt['outcome']=='COMPLETED' and receipt['returncode']==0 and receipt['wall_s']<=c['outer_s'] and receipt.get('cleanup_unresolved') is False and receipt.get('group_empty_at_receipt') is True and receipt.get('nested_groups_live_at_receipt')==0)
        row=dict(**c,job=job,identity_ok=True,complete=complete,outcome=raw.get('outcome'),published=raw.get('published'),wall_s=receipt['wall_s'],receipt=receipt,validation=checked,attempts=raw.get('attempts',[]),phase_timings=raw.get('phase_timings',{}))
        row['freeze_sha256']=sha(fp)
        if phase in ('observed','reserve'):
            events=folder/'observer/events.jsonl'
            records=[json.loads(line) for line in events.read_text().splitlines() if line.strip()] if events.exists() else []
            row['observer_qualified']=sum(x.get('event')=='installed' for x in records)==1 and any(x.get('event')=='natural_sets' for x in records) and any(x.get('event')=='state_checkpoint' for x in records)
        save(folder/'cell.json',row);rows.append(row)
        print(json.dumps({k:row[k] for k in ['job','complete','outcome','published','wall_s']}),flush=True)
        if phase in ('observed','reserve') and not row['observer_qualified']:raise RuntimeError('Observer missing or failed; evidence retained, no automatic rerun')
    save(out/(phase.upper()+'.json'),rows)

def freeze_observed(root):
    out=root/'runs';target=out/'FREEZE_OBSERVED.json'
    if target.exists():raise RuntimeError('Observed freeze already exists')
    assert (out/'UNOBSERVED.json').is_file()
    assert not list(out.glob('observed_*/launch.json'))
    assert not git(REPO,'status','--porcelain')
    f=json.loads((out/'FREEZE.json').read_text())
    f['parent_freeze_sha256']=sha(out/'FREEZE.json')
    f['harness_commit']=git(REPO,'rev-parse','HEAD')
    f['harness']={p:sha(p) for p in f['harness']}
    f['harness'].update({str(p):sha(p) for p in HERE.glob('*.py')})
    amendment=REPO/'documentation/performance/bn13/AMENDMENT_1.json'
    f['harness'][str(amendment)]=sha(amendment)
    f['amendment']=json.loads(amendment.read_text())
    f['frozen_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
    verify(f);save(target,f)
    print(json.dumps(dict(observed_frozen=True,harness_commit=f['harness_commit'])),flush=True)

def freeze_reserve(root):
    out=root/'runs';target=out/'FREEZE_RESERVE.json'
    if target.exists():raise RuntimeError('Reserve freeze already exists')
    assert (out/'OBSERVED.json').is_file() and (root/'analysis/CHECKPOINT_ANALYSIS.json').is_file()
    assert not list(out.glob('reserve_*/launch.json'))
    assert not git(REPO,'status','--porcelain')
    f=json.loads((out/'FREEZE_OBSERVED.json').read_text())
    f['parent_freeze_sha256']=sha(out/'FREEZE_OBSERVED.json')
    f['harness_commit']=git(REPO,'rev-parse','HEAD')
    f['harness']={p:sha(p) for p in f['harness']}
    f['harness'].update({str(p):sha(p) for p in HERE.glob('*.py')})
    declaration=REPO/'documentation/performance/bn13/RESERVE_DIAGNOSTIC.json'
    f['harness'][str(declaration)]=sha(declaration)
    f['reserve_declaration']=json.loads(declaration.read_text())
    f['protocol']['ceilings_s']['reserve']=80
    f['frozen_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
    verify(f);save(target,f)
    print(json.dumps(dict(reserve_frozen=True,harness_commit=f['harness_commit'])),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','freeze_observed','freeze_reserve','unobserved','observed','reserve']);p.add_argument('--root',type=Path,required=True)
    a=p.parse_args();root=a.root.resolve()
    if a.action=='freeze':freeze(root)
    elif a.action=='freeze_observed':freeze_observed(root)
    elif a.action=='freeze_reserve':freeze_reserve(root)
    else:execute(root,a.action)
