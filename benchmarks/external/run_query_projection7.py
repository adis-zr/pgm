#!/usr/bin/env python3
"""Serial frozen query-projection experiment with same-host libDAI controls."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

if __package__:
    from . import run_performance4 as common
    from . import run_performance5 as previous
    from . import run_suite as checks
    from .benchmark_validity import censored_comparator,censored_fields
    from .query_reader5 import check_public_output
else:
    import run_performance4 as common
    import run_performance5 as previous
    import run_suite as checks
    from benchmark_validity import censored_comparator,censored_fields
    from query_reader5 import check_public_output

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
BASELINE_COMMIT='b26959890dcf75c1fa72f822d31482655d4dad39'
ARMS=('BASE_AUTOMATIC','PGM_AUTOMATIC','LIBDAI_JT','LIBDAI_BP')
QUERY_ARMS=('BASE_AUTOMATIC','PGM_AUTOMATIC','PGM_UNPROJECTED','LIBDAI_JT','LIBDAI_BP')
POLICIES={arm:'automatic' for arm in QUERY_ARMS if not arm.startswith('LIBDAI')}
ROOT_KEYS={arm:'baseline' if arm.startswith('BASE_') else 'candidate' for arm in POLICIES}
PROTOCOL_PATH=HERE/'QUERY_PROJECTION7_PLAN.json'
HARNESS_NAMES=tuple(sorted(set(previous.HARNESS_NAMES)|{'run_query_projection7.py','analyze_query_projection7.py','unprojected_ablation7.py','replay_query_projection7.py','QUERY_PROJECTION7_PLAN.json','QUERY_PROJECTION7_PLAN.md','CONDITIONAL_ROUND6_INPUT_BINDINGS.json','QUERY_PROJECTION7_EVAL.json'}))
sha=checks.sha
atomic_json=common.atomic_json
git=common.git
clean_tree=common.clean_tree
environment=common.environment
terminal_receipt=common.terminal_receipt
exclusive_run=common.exclusive_run


def source_manifest(root):
    result=common.source_manifest(root)
    for name in HARNESS_NAMES:
        path=root/'benchmarks/external'/name
        if path.is_file():result[str(path.relative_to(root))]=sha(path)
    return dict(sorted(result.items()))


def coordinate_hash(coordinates):
    return hashlib.sha256(json.dumps(coordinates,separators=(',',':')).encode()).hexdigest()


def input_binding(task):
    """Bind prior requested coordinates and contracts without machine paths."""
    names=('name','original_task','model_sha256','evidence_sha256','profile','query_sha256','outer_seconds','pgm_seconds','epsilon','delta','mode')
    result={key:task[key] for key in names if key in task}
    if 'requested_coordinates' in task:
        result['coordinate_count']=len(task['requested_coordinates'])
        result['coordinates_sha256']=coordinate_hash(task['requested_coordinates'])
        result['requested_variables']=task['requested_variables']
        result['query_is_all']=task.get('queries') is None
    return result


def task_inventory(cohort,protocol=None):
    if cohort=='unseen':
        manifest=HERE/'QUERY_PROJECTION7_EVAL.json'
        records=json.loads(manifest.read_text())
        tasks=checks.tasks_from_manifest(manifest)
        if len(tasks)!=10 or len({t['model_sha256'] for t in tasks})!=10:
            raise ValueError('Expected ten unique held-out external models')
        exposed={t['model_sha256'] for t in previous.task_inventory('all_marginal')}
        if any(t['model_sha256'] in exposed for t in tasks):
            raise ValueError('Held-out panel overlaps exposed input bindings')
        selection=records.get('selection',{});query_selection=records.get('query_selection',{})
        if (selection.get('metadata_only') is not True or selection.get('no_solver_executed') is not True
            or query_selection.get('solver_outcomes_consulted') is not False
            or query_selection.get('numeric_truth_consulted') is not False
            or query_selection.get('tag')!='query-adaptive7-query-v1'):
            raise ValueError('Held-out selection must attest outcome blindness')
        for task in tasks:
            cards,evidence=checks.metadata(task)
            available=[v for v in range(len(cards)) if v not in evidence]
            if not available:raise ValueError('Held-out query has no unobserved variable')
            variable=min(available,key=lambda v:hashlib.sha256((task['model_sha256']+'\nquery-adaptive7-query-v1\n'+str(v)).encode()).hexdigest())
            coordinates=[[variable,a] for a in range(cards[variable])]
            if task.get('query')!=coordinates or task.get('query_sha256')!=coordinate_hash(coordinates) or task.get('query_variable')!=variable:
                raise ValueError('Held-out query selection differs from frozen hash rule')
            expected={'outer_wall_seconds':8,'epsilon':'1/200','delta':'1e-6','mode':'auto',
                'internal_allowance_policy':'unchanged existing single8 policy'}
            if task.get('contract')!=expected or task.get('query_profile')!='single8' or task.get('query_selection_tag')!='query-adaptive7-query-v1':
                raise ValueError('Held-out query contract differs')
            task.update(split='held_out_model',exposure_status='held_out_model',requested_variables=[variable],
                queries=coordinates,requested_coordinates=coordinates,outer_seconds=8,pgm_seconds=7.5,
                epsilon='1/200',delta='1/1000000',mode='auto',profile='single8')
        return tasks
    tasks=previous.task_inventory(cohort)
    reference=json.loads((HERE/'CONDITIONAL_ROUND6_INPUT_BINDINGS.json').read_text())
    if [input_binding(task) for task in tasks]!=reference[cohort]['bindings']:
        raise ValueError('Prior frozen external/query inventory changed')
    # Old prospective labels describe historical selection, not this round.
    for task in tasks:
        task.update(split='exposed_regression',exposure_status='exposed_regression')
    return tasks


def job_name(task,arm,replicate):return common.job_name(task,arm,replicate)

def schedule(frozen):return common.schedule(frozen)

def cell_contract(config,task,arm):
    if arm not in POLICIES:return None
    policy=POLICIES[arm]
    result=dict(checks.CONTRACTS['PGM_ACCEPTED' if policy=='accepted' else 'PGM_EXPERIMENTAL'])
    version=config['protocol']['policy_versions'][arm]
    result.update(policy=policy,policy_version=version,epsilon=task.get('epsilon',config['epsilon']),
                  delta=task.get('delta',config['delta']),mode=task.get('mode','auto'))
    return result


def command(config,task,arm,replicate,folder):
    outer=task.get('outer_seconds',config.get('budget_s',20))
    if arm in POLICIES:
        root=config.get('roots',{}).get(ROOT_KEYS[arm],{}).get('path')
        # Both pinned arms use the sole automatic public CLI. No creator-path probe during replay.
        entry,selector=['-m','pgm'],[]
        command=[config['runtime_python']]
        if arm=='PGM_UNPROJECTED':
            command += [str(Path(config['roots']['candidate']['path'])/'benchmarks/external/unprojected_ablation7.py')]
        else:command += entry
        command += ['--input',task['model'],'--output',str(folder/'result.json'),'--budget',str(outer-.5),
            '--memory-mib','3072','--seed',str(replicate),'--epsilon',task.get('epsilon','1/200'),
            '--delta',task.get('delta','1/1000000'),'--mode',task.get('mode','auto'),*selector]
        if task.get('queries') is not None:
            for variable,state in task['queries']:command += ['--query',f'{variable}:{state}']
        return command
    algorithm=('JTREE[inference=SUMPROD,updates=HUGIN,maxmem=8589934592]' if arm=='LIBDAI_JT' else
        f'BP[inference=SUMPROD,updates=SEQMAX,logdomain=0,tol=1e-9,maxiter=10000,damping=0.0,maxtime={max(.1,outer-1):g}]')
    return [config['libdai_binary'],task['model'],task['evidence'],str(folder/'output.MAR'),str(folder/'side.json'),algorithm]


def requested_coordinates(task):
    cards,evidence=checks.metadata(task)
    full={(v,a) for v,k in enumerate(cards) if v not in evidence for a in range(k)}
    query=task.get('queries')
    requested=full if query is None else {tuple(pair) for pair in query}
    if not requested<=full or (query is not None and len(query)!=len(requested)):
        raise ValueError('Invalid requested comparator coordinates')
    return requested


def check_libdai_query(folder,task):
    """Validate complete MAR first, then align outputs with the frozen question.

    The libDAI executable still pays for its full all-marginal solve and output.
    This analysis-only projection never deducts cost or strengthens its guarantee.
    """
    checked=checks.check_libdai(folder,task)
    points=checks.read_mar(folder/'output.MAR',task)
    requested=requested_coordinates(task)
    selected={key:points[key] for key in sorted(requested)}
    checked.update(output_coordinates=len(selected),full_mar_coordinates=len(points),K=len(requested),
        query_projection='full_MAR_then_requested_coordinates',
        requested_points={f'{v}:{a}':point for (v,a),point in selected.items()},
        comparator_computation='full_all_marginal',charged_wall='full_supervised_end_to_end')
    return checked


def supervised(config,task,arm,replicate,folder,ledger,scope):
    env=environment(config,ROOT_KEYS.get(arm,'candidate'))
    candidate=Path(config['roots']['candidate']['path'])
    command_=command(config,task,arm,replicate,folder)
    sup=[config['runtime_python'],str(candidate/'benchmarks/external/strict_supervisor.py'),'--ledger',str(ledger),
         '--scope',scope,'--job',job_name(task,arm,replicate),'--timeout',str(task.get('outer_seconds',config.get('budget_s',20))),
         '--mem-gib','3','--interval','.01','--cwd',str(candidate),'--stdout',str(folder/'stdout.log'),'--stderr',str(folder/'stderr.log'),
         '--env','PYTHONPATH='+env['PYTHONPATH'],'--env','PGM_NATIVE_CACHE='+env['PGM_NATIVE_CACHE'],'--',*command_]
    atomic_json(folder/'launch.json',dict(command=command_,supervisor=sup,task=task,arm=arm,replicate=replicate,
        launched_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),environment={k:env[k] for k in ('PYTHONPATH','PGM_NATIVE_CACHE','CC','CXX','PYTHONHASHSEED','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS')}))
    with (folder/'supervisor.log').open('ab') as log:subprocess.run(sup,cwd=candidate,env=environment(config),stdout=log,stderr=log)


def read_cell(config,task,arm,replicate,folder,receipt,identity_ok):
    outer=task.get('outer_seconds',config.get('budget_s',20))
    row=dict(job=job_name(task,arm,replicate),task=task['name'],original_task=task.get('original_task',task['name']),
        profile=task.get('profile','all20'),arm=arm,replicate=replicate,split=task.get('split','exposed_regression'),family=task.get('family'),
        historical_group=task.get('historical_group'),model_sha256=task['model_sha256'],evidence_sha256=task['evidence_sha256'],
        query_sha256=task.get('query_sha256'),wall_s=receipt['wall_s'],budget_s=outer,receipt_outcome=receipt['outcome'],
        returncode=receipt['returncode'],peak_rss_bytes=receipt['peak_tree_rss_bytes'],cleanup_unresolved=receipt.get('cleanup_unresolved'),identity_ok=identity_ok,receipt_jid=receipt['jid'])
    try:
        if censored_comparator(config,arm,receipt):row.update(censored_fields(receipt))
        else:
            view=dict(config,budget_s=outer,pgm_allowance_s=outer-.5)
            row.update(check_public_output(view,folder/'result.json',task,cell_contract(config,task,arm),receipt) if arm in POLICIES else check_libdai_query(folder,task))
        if arm in POLICIES:
            raw=json.loads((folder/'result.json').read_text())
            for name in ('attempts','planning','dispatch','phase_timings','diagnostic_enclosures','query_diagnostics'):
                if name in raw:row[name]=raw[name]
    except (OSError,ValueError,KeyError,StopIteration,TypeError) as error:
        row.update(output_valid=False,contract_valid=False,all_queries_returned=False,validation_error=repr(error))
    row['complete_within_contract']=bool(identity_ok and row.get('all_queries_returned') and row.get('output_valid') and row.get('contract_valid')
        and receipt['outcome']=='COMPLETED' and receipt['returncode']==0 and receipt['wall_s']<=outer
        and receipt.get('cleanup_unresolved') is False and receipt.get('group_empty_at_receipt') is True and receipt.get('nested_groups_live_at_receipt')==0)
    row['converged_within_contract']=row['complete_within_contract'] and (arm!='LIBDAI_BP' or bool(row.get('converged')))
    row['artifact_sha256']={name:sha(folder/name) for name in ('launch.json','result.json','output.MAR','side.json','stdout.log','stderr.log','supervisor.log') if (folder/name).is_file()}
    return row


def config_from_args(args):
    baseline=Path(args.baseline_root).expanduser().resolve()
    if git(baseline,'rev-parse','HEAD')!=BASELINE_COMMIT:raise RuntimeError('Baseline must be published b269598')
    binary=Path(args.libdai).expanduser().resolve();qualification=Path(args.qualification).expanduser().resolve()
    record=json.loads(qualification.read_text())
    if record.get('all_ok') is not True or record.get('binary_sha256')!=sha(binary):raise RuntimeError('libDAI qualification does not bind binary')
    protocol=json.loads(PROTOCOL_PATH.read_text())
    return dict(runtime_python=str(Path(sys.executable).absolute()),python_sha256=sha(Path(sys.executable).resolve()),
        roots={key:dict(path=str(path),native_cache=str(args.run_dir/'setup/native'/key)) for key,path in (('baseline',baseline),('candidate',REPO))},
        compilers=checks.resolve_compilers(),libdai_binary=str(binary),libdai_sha256=sha(binary),libdai_qualification_path=str(qualification),
        libdai_qualification_sha256=sha(qualification),protocol=protocol,protocol_sha256=sha(PROTOCOL_PATH),epsilon='1/200',delta='1/1000000',budget_s=20)


def setup(args):
    target=args.run_dir/'setup';target.mkdir(parents=True,exist_ok=True)
    if (target/'SETUP.json').exists():raise RuntimeError('Setup exists')
    if args.setup_from:
        config=json.loads((args.setup_from/'setup/SETUP.json').read_text())
        if config['protocol_sha256']!=sha(PROTOCOL_PATH):raise RuntimeError('Setup protocol differs')
        for key in config['roots']:
            if common.native_manifest(config,key)!=config['roots'][key]['natives']:raise RuntimeError('Setup native changed')
        atomic_json(target/'SETUP.json',config);return
    config=config_from_args(args)
    for key in config['roots']:
        script=('import pgm.algorithms.structural.cex_executor as C,pgm.algorithms.structural.stream_float as S,pgm.algorithms.response.heatbath_native as H; '
                'p=C.build(); C.load(p); q=S.build(); S._load_verified(q); H.build(); print("built")')
        proc=subprocess.run([config['runtime_python'],'-c',script],cwd=config['roots'][key]['path'],env=environment(config,key),text=True,capture_output=True,timeout=1800)
        atomic_json(target/(key+'_build.json'),dict(returncode=proc.returncode,stdout=proc.stdout,stderr=proc.stderr))
        if proc.returncode:raise RuntimeError('Native build failed:'+proc.stderr[-1000:])
        config['roots'][key]['natives']=common.native_manifest(config,key)
    fixture=target/'fixture';fixture.mkdir();model=fixture/'asym2.uai';shutil.copyfile(REPO/'tests/parity/fixtures/asym2.uai',model)
    evidence=model.with_suffix('.uai.evid');evidence.write_text('0\n')
    task=dict(name='setup_asym2',model=str(model),evidence=str(evidence),model_sha256=sha(model),evidence_sha256=sha(evidence))
    smoke={}
    for arm in ARMS:
        folder=target/arm;folder.mkdir();supervised(config,task,arm,1,folder,target/'RECEIPTS.jsonl','query_projection7_setup')
        row=read_cell(config,task,arm,1,folder,terminal_receipt(target/'RECEIPTS.jsonl',job_name(task,arm,1)),True)
        atomic_json(folder/'cell.json',row);smoke[arm]=row
    query_smoke={}
    cards,evidence_values=checks.metadata(task)
    variable=next(v for v in range(len(cards)) if v not in evidence_values)
    coordinates=[[variable,a] for a in range(cards[variable])]
    query_task=dict(task,name='setup_asym2_query',queries=coordinates,requested_coordinates=coordinates,
        query_sha256=coordinate_hash(coordinates),requested_variables=[variable],outer_seconds=8,pgm_seconds=7.5,
        epsilon='1/200',delta='1/1000000',mode='auto',profile='setup_single8')
    for arm in QUERY_ARMS:
        folder=target/('QUERY_'+arm);folder.mkdir()
        supervised(config,query_task,arm,1,folder,target/'RECEIPTS.jsonl','query_projection7_query_setup')
        receipt=terminal_receipt(target/'RECEIPTS.jsonl',job_name(query_task,arm,1))
        row=read_cell(config,query_task,arm,1,folder,receipt,True)
        good=bool(row.get('output_valid') and row.get('contract_valid') and receipt.get('outcome')=='COMPLETED'
            and receipt.get('returncode')==0 and receipt.get('wall_s',float('inf'))<=8
            and receipt.get('cleanup_unresolved') is False and receipt.get('group_empty_at_receipt') is True
            and receipt.get('nested_groups_live_at_receipt')==0)
        good=good and row['complete_within_contract']
        row['setup_gate_passed']=good;atomic_json(folder/'cell.json',row);query_smoke[arm]=row
    config.update(smoke=smoke,query_smoke=query_smoke,
        smoke_all_valid=all(row['complete_within_contract'] for row in smoke.values()) and all(row['setup_gate_passed'] for row in query_smoke.values()))
    atomic_json(target/'SETUP.json',config)
    if not config['smoke_all_valid']:raise RuntimeError('Setup smoke failed')


def freeze(args):
    if (args.run_dir/'FREEZE.json').exists():raise RuntimeError('Freeze immutable')
    config=json.loads((args.run_dir/'setup/SETUP.json').read_text());protocol=json.loads(PROTOCOL_PATH.read_text())
    if not config.get('smoke_all_valid') or config['protocol_sha256']!=sha(PROTOCOL_PATH) or config['protocol']!=protocol:raise RuntimeError('Setup/protocol not qualified')
    if protocol['baseline_commit']!=BASELINE_COMMIT or protocol['schema']!='PGM_QUERY_PROJECTION_PLAN_7':raise RuntimeError('Plan identity')
    for key,root in config['roots'].items():
        clean_tree(root['path']);
        if git(root['path'],'rev-parse','--abbrev-ref','HEAD')!='HEAD':raise RuntimeError('Scored source must be a detached checkout:'+key)
        root['commit']=git(root['path'],'rev-parse','HEAD');root['sources']=source_manifest(Path(root['path']))
        if key=='baseline' and root['commit']!=BASELINE_COMMIT:raise RuntimeError('Baseline moved')
        if common.native_manifest(config,key)!=root['natives']:raise RuntimeError('Native changed after setup')
    tasks=task_inventory(args.cohort,protocol);arms=list(QUERY_ARMS if args.cohort=='query' else ARMS)
    expected={'all_marginal':488,'query':600,'unseen':80}[args.cohort]
    if len(tasks)*len(arms)*2!=expected:raise RuntimeError('Matrix mismatch')
    config.update(schema='PGM_QUERY_PROJECTION_7',cohort=args.cohort,frozen_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
        tasks=tasks,arms=arms,replicates=[1,2],expected_cells=expected,pgm_allowance_s=19.5,memory_mib=3072,
        scored_ceiling_s=protocol['budget'][{'all_marginal':'all_marginal_seconds','query':'query_seconds','unseen':'unseen_seconds'}[args.cohort]],
        contracts={arm:cell_contract(config,{},arm) for arm in arms if arm in POLICIES},
        harness_files={name:sha(HERE/name) for name in HARNESS_NAMES},input_manifests={name:sha(HERE/name) for name in common.MANIFEST_NAMES},
        setup_sha256=sha(args.run_dir/'setup/SETUP.json'),host=dict(platform=platform.platform(),machine=platform.machine(),python=sys.version),
        dependencies=subprocess.check_output([config['runtime_python'],'-m','pip','freeze'],text=True).splitlines())
    common.archive_native_artifacts(config,args.run_dir);verify_identity(config);atomic_json(args.run_dir/'FREEZE.json',config)
    print(json.dumps(dict(frozen=True,cohort=args.cohort,cells=expected,commits={k:v['commit'] for k,v in config['roots'].items()})),flush=True)


def verify_identity(config):
    for key,root in config['roots'].items():
        clean_tree(root['path'])
        if git(root['path'],'rev-parse','HEAD')!=root['commit'] or source_manifest(Path(root['path']))!=root['sources']:raise RuntimeError('Source changed:'+key)
        for path,digest in root['natives'].items():
            if sha(path)!=digest:raise RuntimeError('Native changed:'+path)
    for name,digest in config['harness_files'].items():
        if sha(HERE/name)!=digest:raise RuntimeError('Harness changed:'+name)
    for name,digest in config['input_manifests'].items():
        if sha(HERE/name)!=digest:raise RuntimeError('Manifest changed:'+name)
    for key,digest_key in (('runtime_python','python_sha256'),('libdai_binary','libdai_sha256'),('libdai_qualification_path','libdai_qualification_sha256')):
        if sha(config[key])!=config[digest_key]:raise RuntimeError('Runtime changed:'+key)
    for key in ('CC','CXX'):
        if sha(config['compilers'][key])!=config['compilers'][key+'_sha256']:raise RuntimeError('Compiler changed')


def run(args):
    config=json.loads((args.run_dir/'FREEZE.json').read_text());verify_identity(config)
    if str(Path(sys.executable).absolute())!=config['runtime_python']:raise RuntimeError('Use frozen interpreter')
    ledger=args.run_dir/'RECEIPTS.jsonl';executed=0
    for task,arm,repeat in schedule(config):
        job=job_name(task,arm,repeat);folder=args.run_dir/'runs'/job
        if (folder/'cell.json').exists():
            row=json.loads((folder/'cell.json').read_text());receipt=terminal_receipt(ledger,job)
            if row.get('receipt_jid')!=receipt['jid'] or row.get('identity_ok') is not True or (row['task'],row['arm'],row['replicate'])!=(task['name'],arm,repeat):raise RuntimeError('Invalid prior cell:'+job)
            for name,digest in row['artifact_sha256'].items():
                if Path(name).name!=name or sha(folder/name)!=digest:raise RuntimeError('Prior artifact changed:'+job)
            continue
        verify_identity(config)
        if any(sha(task[key])!=task[key+'_sha256'] for key in ('model','evidence')):raise RuntimeError('Input changed')
        if folder.exists():
            receipt=terminal_receipt(ledger,job);launch=json.loads((folder/'launch.json').read_text())
            if launch['task']!=task or launch['arm']!=arm or launch['replicate']!=repeat:raise RuntimeError('Prior launch mismatch')
        else:
            charge=sum(r['wall_s'] for r in checks.receipts(ledger))
            if charge+task.get('outer_seconds',20)>config['scored_ceiling_s']:
                atomic_json(args.run_dir/'BUDGET_STOP.json',dict(status='INCOMPLETE',charged_s=charge,next_job=job));return
            folder.mkdir(parents=True);supervised(config,task,arm,repeat,folder,ledger,'query_projection7_'+config['cohort']);receipt=terminal_receipt(ledger,job)
        error=None
        try:
            verify_identity(config)
            if any(sha(task[key])!=task[key+'_sha256'] for key in ('model','evidence')):raise RuntimeError('Input changed during cell')
        except (OSError,ValueError,RuntimeError) as exc:error=repr(exc)
        row=read_cell(config,task,arm,repeat,folder,receipt,error is None)
        if error:row['identity_error']=error
        atomic_json(folder/'cell.json',row)
        print(json.dumps({key:row.get(key) for key in ('job','complete_within_contract','solver_outcome','wall_s','guarantee','validation_error','contract_faults')}),flush=True)
        if error:raise RuntimeError('Identity changed;campaign stopped')
        executed+=1
        if args.max_cells and executed>=args.max_cells:return
    rows=[json.loads(path.read_text()) for path in sorted((args.run_dir/'runs').glob('*/cell.json'))]
    atomic_json(args.run_dir/'CELLS.json',rows);atomic_json(args.run_dir/'RUN_RETURN.json',dict(cells=len(rows),expected=config['expected_cells'],charged_s=sum(r['wall_s'] for r in checks.receipts(ledger))))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=('setup','freeze','run','analyze'))
    parser.add_argument('--run-dir',type=Path,required=True);parser.add_argument('--cohort',choices=('all_marginal','query','unseen'),default='all_marginal')
    parser.add_argument('--baseline-root',default=str(REPO.parent/'baseline_b269598'));parser.add_argument('--libdai',default=os.environ.get('PGM_LIBDAI',str(HERE/'comparators/libdai/libdai_mar')))
    parser.add_argument('--qualification',default=os.environ.get('PGM_LIBDAI_QUALIFICATION',str(HERE/'provenance/LIBDAI_QUALIFICATION.json')))
    parser.add_argument('--setup-from',type=Path);parser.add_argument('--max-cells',type=int)
    args=parser.parse_args(argv);args.run_dir=args.run_dir.expanduser().resolve()
    if args.max_cells is not None and args.max_cells<=0:parser.error('--max-cells positive')
    with exclusive_run(args.run_dir):
        if args.action=='analyze':
            if __package__:from .analyze_query_projection7 import main as analyze
            else:from analyze_query_projection7 import main as analyze
            return analyze([str(args.run_dir)])
        return globals()[args.action](args)

if __name__=='__main__':raise SystemExit(main())
