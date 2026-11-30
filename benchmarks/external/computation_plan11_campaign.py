#!/usr/bin/env python3
"""Frozen, supervised fixed-work supplement; no public inference outputs."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

if __package__:
    from . import computation_plan11_mechanism as mechanism
    from . import run_query_performance9 as inherited
else:
    import computation_plan11_mechanism as mechanism
    import run_query_performance9 as inherited

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
BASELINE='8effacbba4db06de5fc7314fec25067b2b32d274'
HARNESS=tuple(sorted(set(inherited.HARNESS_NAMES)|{'computation_plan11_campaign.py','computation_plan11_mechanism.py','fixed_work_regression7.py','strict_supervisor.py'}))
sha=inherited.sha;write=inherited.atomic_json


def jobs():
    result=[]
    for mode in ('shared','exact'):
        for case in mechanism.CASES:
            for arm in ('baseline','candidate'):
                result.append(dict(job=f'{mode}--{case}--{arm}--s17',arm=arm,case=case,mode=mode,seed=17,outer_seconds=8))
    # Independent seed repetition of the mandatory branching reduction.
    for mode in ('shared','exact'):
        for arm in ('candidate','baseline'):
            result.append(dict(job=f'{mode}--branch_single--{arm}--s23',arm=arm,case='branch_single',mode=mode,seed=23,outer_seconds=8))
    return result


def identity(config):
    for key,value in config['roots'].items():
        inherited.common.clean_tree(value['path'])
        if inherited.git(value['path'],'rev-parse','HEAD')!=value['commit'] or inherited.source_manifest(Path(value['path']))!=value['source_manifest']:
            raise RuntimeError('Source identity changed:'+key)
    for name,value in config['harness'].items():
        if sha(HERE/name)!=value:raise RuntimeError('Harness changed:'+name)
    if sha(Path(config['python']).resolve())!=config['python_sha256']:raise RuntimeError('Interpreter changed')


def freeze(args):
    if args.run_dir.exists() and any(p.name!='.runner.lock' or p.is_symlink() or not p.is_file() for p in args.run_dir.iterdir()):
        raise RuntimeError('Mechanism freeze destination must be empty apart from its regular runner lock')
    roots={'baseline':Path(args.baseline_root).resolve(),'candidate':Path(args.candidate_root).resolve()}
    if inherited.git(roots['baseline'],'rev-parse','HEAD')!=BASELINE:raise RuntimeError('Wrong baseline')
    if inherited.git(roots['candidate'],'rev-parse','HEAD')!=args.candidate_commit:raise RuntimeError('Wrong candidate')
    inventory=jobs()
    if sum(j['outer_seconds']+2 for j in inventory)>400:raise RuntimeError('Reservation exceeds400s')
    config=dict(schema='PGM_COMPUTATION_PLAN_MECHANISM_11',python=str(Path(sys.executable).absolute()),
                python_sha256=sha(Path(sys.executable).resolve()),
                roots={k:dict(path=str(p),commit=inherited.git(p,'rev-parse','HEAD'),source_manifest=inherited.source_manifest(p)) for k,p in roots.items()},
                harness={name:sha(HERE/name) for name in HARNESS},jobs=inventory,total_ceiling_s=400,
                numerical_projection='Arrays and float bits, exponents, rho, cols, conservative workspace/chunk inputs, root and certificate state; plan metadata separately validated.',
                required_mechanism='Shared and exact branch_single retain identical numerical outputs and independently witnessed work reduction in both seeds17/23.',
                native_execution='NumPy only; no archived native binaries executed',frozen_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))
    identity(config);args.run_dir.mkdir(parents=True,exist_ok=True);write(args.run_dir/'FREEZE.json',config)
    print(json.dumps({'frozen':True,'cells':len(inventory),'ceiling_s':400}))
    return 0


def run(args):
    config=json.loads((args.run_dir/'FREEZE.json').read_text());identity(config)
    ledger=args.run_dir/'RECEIPTS.jsonl';(args.run_dir/'runs').mkdir(exist_ok=True)
    if list((args.run_dir/'runs').iterdir()) or ledger.exists():raise RuntimeError('No silent continuation or retry')
    for job in config['jobs']:
        identity(config);charged=inherited.charged_seconds([ledger])
        if charged+job['outer_seconds']+2>400:raise RuntimeError('Mechanism ceiling reached')
        folder=args.run_dir/'runs'/job['job'];folder.mkdir()
        root=config['roots'][job['arm']]['path']
        command=[config['python'],str(HERE/'computation_plan11_mechanism.py'),'cell','--source-root',root,
                 '--case',job['case'],'--mode',job['mode'],'--seed',str(job['seed']),'--output',str(folder/'result.json')]
        supervisor=[config['python'],str(HERE/'strict_supervisor.py'),'--ledger',str(ledger),
                    '--scope','computation_plan11_mechanism','--job',job['job'],'--timeout',str(job['outer_seconds']),
                    '--mem-gib','3','--interval','.01','--cwd',root,'--stdout',str(folder/'stdout.log'),
                    '--stderr',str(folder/'stderr.log'),'--',*command]
        env=dict(os.environ,PYTHONPATH=str(Path(root)/'src'),PYTHONHASHSEED='0',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')
        write(folder/'launch.json',dict(job=job,command=command,supervisor=supervisor,source=config['roots'][job['arm']],environment={k:env[k] for k in ('PYTHONPATH','PYTHONHASHSEED','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS')}))
        with (folder/'supervisor.log').open('w') as log: subprocess.run(supervisor,env=env,stdout=log,stderr=subprocess.STDOUT,check=False)
        receipt=inherited.terminal_receipt(ledger,job['job']);identity(config)
        row=dict(job,identity_ok=True,receipt=receipt,artifact_sha256={p.name:sha(p) for p in folder.iterdir() if p.is_file()})
        write(folder/'cell.json',row);print(json.dumps({'job':job['job'],'outcome':receipt['outcome'],'returncode':receipt['returncode']}),flush=True)
    return 0


def launch_faults(config,job,launch,receipt,starts):
    faults=[];root=config['roots'][job['arm']];cmd=launch.get('command',[])
    if launch.get('job')!=job or launch.get('source')!=root:faults.append('launch binding')
    if len(cmd)!=13:
        faults.append('launch command')
    else:
        expected=[config['python'],str(Path(cmd[1]).parent/'computation_plan11_mechanism.py'),'cell',
                  '--source-root',root['path'],'--case',job['case'],'--mode',job['mode'],
                  '--seed',str(job['seed']),'--output',cmd[-1]]
        if cmd!=expected or Path(cmd[-1]).name!='result.json':faults.append('launch command')
        folder=Path(cmd[-1]).parent;ledger=folder.parent.parent/'RECEIPTS.jsonl'
        expected_supervisor=[config['python'],str(Path(cmd[1]).parent/'strict_supervisor.py'),'--ledger',str(ledger),
            '--scope','computation_plan11_mechanism','--job',job['job'],'--timeout',str(job['outer_seconds']),
            '--mem-gib','3','--interval','.01','--cwd',root['path'],'--stdout',str(folder/'stdout.log'),
            '--stderr',str(folder/'stderr.log'),'--',*cmd]
        if launch.get('supervisor')!=expected_supervisor:faults.append('supervisor binding')
    expected_env=dict(PYTHONPATH=str(Path(root['path'])/'src'),PYTHONHASHSEED='0',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')
    if launch.get('environment')!=expected_env:faults.append('launch environment')
    if len(starts)!=1:faults.append('start inventory')
    else:
        start=starts[0]
        if (start.get('cmd')!=cmd or start.get('jid')!=receipt.get('jid') or start.get('cwd')!=root['path']
            or start.get('job')!=job['job'] or start.get('timeout_s')!=job['outer_seconds']
            or start.get('mem_cap_gib')!=3 or start.get('scope')!='computation_plan11_mechanism'):faults.append('start binding')
    if receipt.get('timeout_s')!=job['outer_seconds'] or receipt.get('mem_cap_gib')!=3 or receipt.get('scope')!='computation_plan11_mechanism':faults.append('receipt contract')
    return faults


def result_faults(config,job,result):
    faults=[];root=config['roots'][job['arm']]
    if result.get('schema')!=mechanism.SCHEMA or any(result.get(k)!=job[k] for k in ('case','mode','seed')):faults.append('result binding')
    if result.get('source')!=dict(root=root['path'],head=root['commit'],pgm_module=str(Path(root['path'])/'src/pgm/__init__.py')):faults.append('import binding')
    if result.get('harness_sha256')!=config['harness']['computation_plan11_mechanism.py']:faults.append('worker harness')
    if result.get('published')!=0 or result.get('diagnostic_only') is not True:faults.append('diagnostic publication')
    for module,value in result.get('runtime',{}).get('imported_pgm_sources',{}).items():
        relative='src/'+module.replace('.','/')+'.py'
        if relative not in root['source_manifest']:relative=relative[:-3]+'/__init__.py'
        if root['source_manifest'].get(relative)!=value:faults.append('imported source:'+module)
    return faults


def analyze(args):
    config=json.loads((args.run_dir/'FREEZE.json').read_text());records={};issues=[];cells=[]
    receipts=inherited.checks.receipts(args.run_dir/'RECEIPTS.jsonl')
    events=[json.loads(line) for line in (args.run_dir/'RECEIPTS.jsonl').read_text().splitlines() if line.strip()]
    if config.get('schema')!='PGM_COMPUTATION_PLAN_MECHANISM_11' or config.get('jobs')!=jobs() or config.get('total_ceiling_s')!=400 or config['roots']['baseline']['commit']!=BASELINE:issues.append('frozen design changed')
    for name,expected in config['harness'].items():
        if sha(HERE/name)!=expected:issues.append('harness changed:'+name)
    if [e['job'] for e in events if e.get('kind')=='START']!=[j['job'] for j in config['jobs']]:issues.append('execution order')
    if len(receipts)!=len(config['jobs']) or len({r['jid'] for r in receipts})!=len(receipts):issues.append('terminal receipt inventory')
    for job in config['jobs']:
        folder=args.run_dir/'runs'/job['job']
        if not (folder/'cell.json').exists():issues.append('missing cell:'+job['job']);continue
        cell=json.loads((folder/'cell.json').read_text());cells.append(cell)
        receipt=[r for r in receipts if r['job']==job['job']]
        if len(receipt)!=1 or cell.get('receipt')!=receipt[0]:issues.append('receipt differs:'+job['job']);continue
        receipt=receipt[0]
        if any(cell.get(k)!=v for k,v in job.items()):issues.append('cell job mismatch:'+job['job'])
        launch=json.loads((folder/'launch.json').read_text())
        starts=[e for e in events if e.get('kind')=='START' and e.get('job')==job['job']]
        issues.extend(v+':'+job['job'] for v in launch_faults(config,job,launch,receipt,starts))
        if not cell.get('identity_ok') or receipt['outcome']!='COMPLETED' or receipt['returncode']!=0 or receipt.get('cleanup_unresolved') is not False or receipt.get('group_empty_at_receipt') is not True or receipt.get('nested_groups_live_at_receipt')!=0:issues.append('invalid completion:'+job['job'])
        for name,expected in cell['artifact_sha256'].items():
            if Path(name).name!=name or sha(folder/name)!=expected:issues.append('artifact changed:'+job['job'])
        if (folder/'result.json').exists():
            result=json.loads((folder/'result.json').read_text())
            issues.extend(v+':'+job['job'] for v in result_faults(config,job,result))
            records[job['mode'],job['case'],job['seed'],job['arm']]=result
    pairs=[]
    for mode,case,seed in sorted({(j['mode'],j['case'],j['seed']) for j in config['jobs']}):
        left=records.get((mode,case,seed,'baseline'));right=records.get((mode,case,seed,'candidate'))
        pair=dict(mode=mode,case=case,seed=seed)
        if left is None or right is None:pair.update(status='MISSING')
        else:pair.update(mechanism.compare(left,right))
        pairs.append(pair)
    charge=sum(r['wall_s'] for r in receipts)
    if charge>400:issues.append('mechanism ceiling exceeded')
    parity=all(p['status']=='IDENTICAL' and p.get('counter_gate')=='PASS' for p in pairs)
    mandatory=[p for p in pairs if p['case']=='branch_single']
    mechanism_gate=len(mandatory)==4 and all(p.get('actual_work_reduced') for p in mandatory)
    output=dict(schema='PGM_COMPUTATION_PLAN_MECHANISM_ANALYSIS_11',validity='PASS' if not issues and len(cells)==len(config['jobs']) else 'FAIL',
                fixed_work='IDENTICAL' if parity else 'FAIL',mechanism='SUPPORTED' if mechanism_gate else 'NOT_SUPPORTED',
                issues=issues,pairs=pairs,recorded_cells=len(cells),expected_cells=len(config['jobs']),charged_s=charge,ceiling_s=400,
                diagnostic_only=True,published=0,speed_claim=False)
    write(args.run_dir/'ANALYSIS.json',output)
    print(json.dumps({k:output[k] for k in ('validity','fixed_work','mechanism','recorded_cells','charged_s')}))
    return 0 if not issues and parity and mechanism_gate else 2


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('freeze','run','analyze'));parser.add_argument('--run-dir',required=True,type=Path)
    parser.add_argument('--baseline-root');parser.add_argument('--candidate-root');parser.add_argument('--candidate-commit')
    args=parser.parse_args(argv);args.run_dir=args.run_dir.expanduser().resolve()
    if args.action=='freeze' and any(getattr(args,k) is None for k in ('baseline_root','candidate_root','candidate_commit')):parser.error('freeze needs baseline/candidate roots and commit')
    with inherited.exclusive_run(args.run_dir):
        return globals()[args.action](args)
if __name__=='__main__':raise SystemExit(main())
