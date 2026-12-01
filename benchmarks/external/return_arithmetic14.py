#!/usr/bin/env python3
"""Round14 fixed-work identity against the frozen round13 engine.

The unchanged 24-cell shared/exact fixture inventory checks identical numerical
state, independent rational truth and independently valid execution counters.
These controls do not exercise adaptive retirement or native numerator omission;
those mechanisms have separate nonvacuous controls. The exact source delta is
frozen and replayed. No timing or inference-coverage claim follows from identity.
"""
from __future__ import annotations
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

if __package__:
    from . import computation_plan11_mechanism as mechanism
    from . import run_query_performance9 as inherited
    from . import analyze_query_performance9 as validation
else:
    import computation_plan11_mechanism as mechanism
    import run_query_performance9 as inherited
    import analyze_query_performance9 as validation

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
BASELINE='f734fed6c83eb62895994a0793c544cf8d7c70c8'
HARNESS=tuple(sorted(set(inherited.HARNESS_NAMES)|{'return_arithmetic14.py','computation_plan11_mechanism.py','fixed_work_regression7.py','strict_supervisor.py'}))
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



def archived_source_identity(config, issues):
    roots={key:dict(commit=value['commit'],sources=value['source_manifest'])
           for key,value in config['roots'].items()}
    roots['harness']=dict(commit=config['harness_root']['commit'],
        sources={'benchmarks/external/'+name:digest for name,digest in config['harness'].items()})
    return validation.source_objects(dict(roots=roots),issues,repo=REPO)


# Declared before measurement. Every difference must appear, including version
# and runtime transport changes; an inventory is disclosure, not a soundness proof.
SOURCE_CHANGE_CONTRACT = {
    'src/pgm/__init__.py': 'Version changes from 0.3.7 to 0.3.8.',
    'src/pgm/algorithms/block/integrated.py':
        'Retire published PAC coordinate elementwise work and wholly retired responses; preserve live reduction layout and all global weight updates.',
    'src/pgm/algorithms/structural/cex_executor.py':
        'Transport requested numerator demand separately from required reverse contexts, and expose actual operation counters.',
    'src/pgm/algorithms/structural/cex_kernel.cpp':
        'Omit unrequested ancestor numerator arithmetic while retaining forward, root and required reverse context operations.',
    'src/pgm/backends/worker.py':
        'Emit trusted requested rows only after full validation; clear unaccepted mass witnesses on every suppressed result.',
    'src/pgm/runtime/attempts.py':
        'Retain explicit worker validation and emission counts without interpreting aggregate counts as coordinate erasure.',
    'src/pgm/validation/publication.py':
        'Validate all raw rows and full-state simplex constraints before requested projection; retain fatal refusal and mass semantics.',
}
PROTECTED_PREFIXES = ('src/pgm/',)


def inference_source_review(config):
    manifests = {key: {name: digest for name, digest in root['source_manifest'].items()
                      if name.startswith(PROTECTED_PREFIXES)}
                 for key, root in config['roots'].items()}
    left, right = manifests['baseline'], manifests['candidate']
    differences = sorted(name for name in set(left) | set(right)
                         if left.get(name) != right.get(name))
    declared = set(SOURCE_CHANGE_CONTRACT)
    unexpected = sorted(set(differences) - declared)
    missing = sorted(declared - set(differences))
    additions_or_deletions = sorted(name for name in differences
                                   if name not in left or name not in right)
    valid = bool(left) and not unexpected and not missing and not additions_or_deletions
    return dict(status='DECLARED_CHANGES' if valid else 'INVALID',
                baseline_files=len(left), candidate_files=len(right),
                unchanged_files=sum(left.get(name) == right.get(name)
                                    for name in set(left) & set(right)),
                differences=[dict(path=name, baseline_sha256=left.get(name),
                                  candidate_sha256=right.get(name),
                                  reason=SOURCE_CHANGE_CONTRACT.get(name))
                             for name in differences],
                unexpected_changes=unexpected, missing_declared_changes=missing,
                additions_or_deletions=additions_or_deletions,
                scope=list(PROTECTED_PREFIXES),
                limitation='Source changes are disclosed, not proved sound by this inventory; fixed-work arithmetic is checked separately.')


def source_review_faults(config):
    faults = []
    current = inference_source_review(config)
    if config.get('source_change_contract') != SOURCE_CHANGE_CONTRACT:
        faults.append('source change declaration differs')
    if config.get('inference_source_review') != current:
        faults.append('frozen inference source delta differs')
    if current['status'] != 'DECLARED_CHANGES':
        faults.append('undeclared, omitted, added or deleted inference source')
    return faults


def compare(left,right):
    """Same-family identity, independent of old full-recovery counter assumptions."""
    reasons=[]
    for key in ('schema','case','mode','seed','fixture','reference_program'):
        if left.get(key)!=right.get(key):reasons.append(key)
    for key in ('python','numpy','machine','byteorder','thread_environment','native_modules','mapped_numerical_libraries'):
        if left.get('runtime',{}).get(key)!=right.get('runtime',{}).get(key):reasons.append('runtime.'+key)
    if left.get('truth_faults') or right.get('truth_faults'):reasons.append('independent truth')
    for arm,record in (('baseline',left),('candidate',right)):
        if record.get('numerical_sha256')!=mechanism.fixed.digest(record.get('numerical')):
            reasons.append(arm+' numerical digest')
        reasons.extend(arm+' plan '+fault for fault in mechanism.plan_faults(record))
        counts,ref=record.get('instrumented_counts',{}),record.get('reference_program',{})
        if record.get('mode')=='shared':
            if (counts.get('shared_forward')!=ref.get('forward_steps',-1)*3
                    or counts.get('shared_backward')!=ref.get('reverse_steps',-1)*3):
                reasons.append(arm+' instrumented shared steps')
        elif counts.get('exact_forward')!=ref.get('forward_steps'):
            reasons.append(arm+' instrumented exact steps')
    if reasons:return dict(status='INVALID',reasons=reasons,counter_gate='FAIL',diagnostic_only=True)
    same=left.get('numerical')==right.get('numerical')
    counters=left.get('instrumented_counts')==right.get('instrumented_counts')
    # Plan validation above checks actual counted operations against an independent
    # fixture tape in both arms, including empty/zero responses and root work.
    return dict(status='IDENTICAL' if same else 'DIFFERENT',
        counter_gate='PASS' if counters else 'FAIL',
        baseline_counts=left.get('instrumented_counts'),candidate_counts=right.get('instrumented_counts'),
        diagnostic_only=True,performance_claim=False)


def freeze(args):
    if args.run_dir.exists() and any(p.name!='.runner.lock' or p.is_symlink() or not p.is_file() for p in args.run_dir.iterdir()):
        raise RuntimeError('Mechanism freeze destination must be empty apart from its regular runner lock')
    roots={'baseline':Path(args.baseline_root).resolve(),'candidate':Path(args.candidate_root).resolve()}
    if inherited.git(roots['baseline'],'rev-parse','HEAD')!=BASELINE:raise RuntimeError('Wrong baseline')
    if inherited.git(roots['candidate'],'rev-parse','HEAD')!=args.candidate_commit:raise RuntimeError('Wrong candidate')
    inherited.git(roots['candidate'],'merge-base','--is-ancestor',BASELINE,args.candidate_commit)
    inventory=jobs()
    if sum(j['outer_seconds']+2 for j in inventory)>300:raise RuntimeError('Reservation exceeds300s')
    config=dict(schema='PGM_RETURN_ARITHMETIC_14',python=str(Path(sys.executable).absolute()),
                python_sha256=sha(Path(sys.executable).resolve()),
                roots={k:dict(path=str(p),commit=inherited.git(p,'rev-parse','HEAD'),source_manifest=inherited.source_manifest(p)) for k,p in roots.items()},
                harness={name:sha(HERE/name) for name in HARNESS},
                harness_root=dict(path=str(REPO),commit=inherited.git(REPO,'rev-parse','HEAD')),jobs=inventory,total_ceiling_s=300,
                numerical_projection='Arrays and float bits, exponents, rho, cols, conservative workspace/chunk inputs, root and certificate state; plan metadata separately validated.',
                required_mechanism='Both shared-plan arms retain identical fixed-work numerical state and independently valid identical counters. Adaptive retirement and native demand have separate controls; no timing gain is claimed here.',
                native_execution='NumPy only; no archived native binaries executed',frozen_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))
    config['source_change_contract'] = dict(SOURCE_CHANGE_CONTRACT)
    config['inference_source_review'] = inference_source_review(config)
    identity(config)
    issues=source_review_faults(config)
    archived_source_identity(config,issues)
    if issues:raise RuntimeError('Uncommitted or invalid frozen source: '+str(issues))
    args.run_dir.mkdir(parents=True,exist_ok=True);write(args.run_dir/'FREEZE.json',config)
    print(json.dumps({'frozen':True,'cells':len(inventory),'ceiling_s':300}))
    return 0


def run(args):
    config=json.loads((args.run_dir/'FREEZE.json').read_text());identity(config)
    ledger=args.run_dir/'RECEIPTS.jsonl';(args.run_dir/'runs').mkdir(exist_ok=True)
    if list((args.run_dir/'runs').iterdir()) or ledger.exists():raise RuntimeError('No silent continuation or retry')
    for job in config['jobs']:
        identity(config);charged=inherited.charged_seconds([ledger])
        if charged+job['outer_seconds']+2>300:raise RuntimeError('Mechanism ceiling reached')
        folder=args.run_dir/'runs'/job['job'];folder.mkdir()
        root=config['roots'][job['arm']]['path']
        command=[config['python'],str(HERE/'computation_plan11_mechanism.py'),'cell','--source-root',root,
                 '--case',job['case'],'--mode',job['mode'],'--seed',str(job['seed']),'--output',str(folder/'result.json')]
        supervisor=[config['python'],str(HERE/'strict_supervisor.py'),'--ledger',str(ledger),
                    '--scope','return_arithmetic14','--job',job['job'],'--timeout',str(job['outer_seconds']),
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
            '--scope','return_arithmetic14','--job',job['job'],'--timeout',str(job['outer_seconds']),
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
            or start.get('mem_cap_gib')!=3 or start.get('scope')!='return_arithmetic14'):faults.append('start binding')
    if receipt.get('timeout_s')!=job['outer_seconds'] or receipt.get('mem_cap_gib')!=3 or receipt.get('scope')!='return_arithmetic14':faults.append('receipt contract')
    return faults


def result_faults(config,job,result):
    faults=[];root=config['roots'][job['arm']]
    if result.get('schema')!=mechanism.SCHEMA or any(result.get(k)!=job[k] for k in ('case','mode','seed')):faults.append('result binding')
    if result.get('source')!=dict(root=root['path'],head=root['commit'],pgm_module=str(Path(root['path'])/'src/pgm/__init__.py')):faults.append('import binding')
    if result.get('harness_sha256')!=config['harness']['computation_plan11_mechanism.py']:faults.append('worker harness')
    if result.get('published')!=0 or result.get('diagnostic_only') is not True:faults.append('diagnostic publication')
    imported=result.get('runtime',{}).get('imported_pgm_sources',{})
    if not {'pgm.algorithms.block.integrated','pgm.planning.computation'}<=set(imported):
        faults.append('missing imported inference source bindings')
    for module,value in imported.items():
        relative='src/'+module.replace('.','/')+'.py'
        if relative not in root['source_manifest']:relative=relative[:-3]+'/__init__.py'
        if root['source_manifest'].get(relative)!=value:faults.append('imported source:'+module)
    return faults


def analyze(args):
    config=json.loads((args.run_dir/'FREEZE.json').read_text());records={};issues=[];cells=[]
    receipts=inherited.checks.receipts(args.run_dir/'RECEIPTS.jsonl')
    actual_folders={p.name for p in (args.run_dir/'runs').iterdir() if p.is_dir()}
    if actual_folders!={j['job'] for j in config['jobs']}:issues.append('cell directory inventory')
    events=[json.loads(line) for line in (args.run_dir/'RECEIPTS.jsonl').read_text().splitlines() if line.strip()]
    if config.get('schema')!='PGM_RETURN_ARITHMETIC_14' or config.get('jobs')!=jobs() or config.get('total_ceiling_s')!=300 or config['roots']['baseline']['commit']!=BASELINE:issues.append('frozen design changed')
    for name,expected in config['harness'].items():
        if sha(HERE/name)!=expected:issues.append('harness changed:'+name)
    source_identity=archived_source_identity(config,issues)
    issues.extend(validation.validate_execution_order(config['jobs'],events))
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
        if set(cell.get('artifact_sha256',{}))!={'launch.json','result.json','stdout.log','stderr.log','supervisor.log'}:
            issues.append('artifact inventory:'+job['job'])
        if type(receipt.get('wall_s')) not in (int,float) or not 0<=receipt['wall_s']<=job['outer_seconds']:
            issues.append('cell resource deadline:'+job['job'])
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
        else:pair.update(compare(left,right))
        pairs.append(pair)
    if any(type(r.get('wall_s')) not in (int,float) or not math.isfinite(r['wall_s']) or r['wall_s']<0 for r in receipts):
        issues.append('Invalid receipt wall')
    charge=sum(r['wall_s'] for r in receipts if type(r.get('wall_s')) in (int,float) and math.isfinite(r['wall_s']) and r['wall_s']>=0)
    if charge>300:issues.append('mechanism ceiling exceeded')
    parity=all(p['status']=='IDENTICAL' and p.get('counter_gate')=='PASS' for p in pairs)
    source_review=inference_source_review(config)
    issues.extend(source_review_faults(config))
    output=dict(schema='PGM_RETURN_ARITHMETIC_ANALYSIS_14',validity='PASS' if not issues and len(cells)==len(config['jobs']) else 'FAIL',
                fixed_work='IDENTICAL' if parity else 'FAIL',inference_source=source_review,archive_identity=source_identity,
                issues=issues,pairs=pairs,recorded_cells=len(cells),expected_cells=len(config['jobs']),charged_s=charge,ceiling_s=300,
                diagnostic_only=True,published=0,speed_claim=False)
    write(args.run_dir/'ANALYSIS.json',output)
    print(json.dumps({k:output[k] for k in ('validity','fixed_work','recorded_cells','charged_s')}))
    return 0 if not issues and parity else 2


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('freeze','run','analyze'));parser.add_argument('--run-dir',required=True,type=Path)
    parser.add_argument('--baseline-root');parser.add_argument('--candidate-root');parser.add_argument('--candidate-commit')
    args=parser.parse_args(argv);args.run_dir=args.run_dir.expanduser().resolve()
    if args.action=='freeze' and any(getattr(args,k) is None for k in ('baseline_root','candidate_root','candidate_commit')):parser.error('freeze needs baseline/candidate roots and commit')
    with inherited.exclusive_run(args.run_dir):
        return globals()[args.action](args)
if __name__=='__main__':raise SystemExit(main())
