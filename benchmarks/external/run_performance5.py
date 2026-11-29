#!/usr/bin/env python3
"""Serial frozen full-suite regression and query/contract adaptivity campaign."""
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
    from . import run_suite as checks
    from .benchmark_validity import censored_comparator,censored_fields
    from .query_reader5 import check_public_output
else:
    import run_performance4 as common
    import run_suite as checks
    from benchmark_validity import censored_comparator,censored_fields
    from query_reader5 import check_public_output

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
BASELINE_COMMIT='67bca390807efc115a9ad89aa649526503685ef4'
ARMS=common.ARMS
QUERY_ARMS=('BASE_AUTOMATIC','PGM_AUTOMATIC','FORCE_STRUCTURAL','FORCE_BLOCK','FORCE_QUOTIENT','FORCE_RESPONSE')
POLICIES={**common.POLICIES,**{arm:'automatic' for arm in QUERY_ARMS if arm.startswith('FORCE_')}}
ROOT_KEYS={arm:'baseline' if arm.startswith('BASE_') else 'candidate' for arm in POLICIES}
PROTOCOL_PATH=HERE/'PERFORMANCE_ROUND5_PLAN.json'
HARNESS_NAMES=tuple(sorted(set(common.HARNESS_NAMES)|{'run_performance5.py','analyze_performance5.py','query_reader5.py','force_backend5.py','replay_performance5.py','PERFORMANCE_ROUND5_PLAN.json','PERFORMANCE_ROUND5_PLAN.md'}))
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


def task_inventory(cohort,protocol=None):
    tasks=common.task_inventory()
    if cohort=='all_marginal':return tasks
    protocol=protocol or json.loads(PROTOCOL_PATH.read_text())
    byname={task['name']:task for task in tasks}
    families=sorted({task.get('family') or 'unknown' for task in tasks},key=lambda family:hashlib.sha256(('PGM_QUERY_PANEL_5:'+family).encode()).hexdigest())[:10]
    if [record['family'] for record in protocol['query_panel']]!=families:raise ValueError('Panel family selection changed')
    output=[]
    for record in protocol['query_panel']:
        task=byname[record['task']]
        selected=min((t for t in tasks if (t.get('family') or 'unknown')==record['family']),key=lambda t:(t['model_sha256'],t['evidence_sha256']))
        if task!=selected or any(task[key]!=record[key] for key in ('model_sha256','evidence_sha256')):raise ValueError('Panel model selection changed')
        cards,evidence=checks.metadata(task)
        variables=sorted((v for v in range(len(cards)) if v not in evidence),key=lambda v:hashlib.sha256((task['model_sha256']+':'+str(v)).encode()).hexdigest())
        if variables!=record['variable_order']:raise ValueError('Panel variable order changed')
        for profile in protocol['query_profiles']:
            selected_variables=variables[:1] if profile['query']=='single' else variables[:5] if profile['query']=='small' else variables
            coordinates=[[v,a] for v in selected_variables for a in range(cards[v])]
            if coordinates!=record['queries'][profile['query']]:raise ValueError('Panel coordinates changed')
            output.append(dict(task,name=task['name']+'--'+profile['name'],original_task=task['name'],profile=profile['name'],
                queries=None if profile['query']=='all' else coordinates,requested_coordinates=coordinates,
                query_sha256=coordinate_hash(coordinates),requested_variables=selected_variables,
                outer_seconds=profile['outer_seconds'],pgm_seconds=profile['outer_seconds']-.5,
                epsilon=profile['epsilon'],delta=profile['delta'],mode=profile['mode']))
    if len(output)!=60:raise ValueError('Expected60 query contracts')
    return output


def job_name(task,arm,replicate):return common.job_name(task,arm,replicate)

def schedule(frozen):return common.schedule(frozen)

def cell_contract(config,task,arm):
    if arm not in POLICIES:return None
    policy=POLICIES[arm]
    result=dict(checks.CONTRACTS['PGM_ACCEPTED' if policy=='accepted' else 'PGM_EXPERIMENTAL'])
    version=config['protocol']['policy_versions']['PGM_AUTOMATIC' if arm.startswith('FORCE_') else arm]
    result.update(policy=policy,policy_version=version,epsilon=task.get('epsilon',config['epsilon']),
                  delta=task.get('delta',config['delta']),mode=task.get('mode','auto'))
    if arm.startswith('FORCE_'):result['backends_allowed']=[arm[6:].lower()]
    return result


def command(config,task,arm,replicate,folder):
    outer=task.get('outer_seconds',config.get('budget_s',20))
    if arm in POLICIES:
        root=config.get('roots',{}).get(ROOT_KEYS[arm],{}).get('path')
        entry,selector=checks.policy_cli(root,POLICIES[arm])
        command=[config['runtime_python']]
        if arm.startswith('FORCE_'):
            command += [str(Path(config['roots']['candidate']['path'])/'benchmarks/external/force_backend5.py'),'--force-backend',arm[6:].lower()]
        else:command += entry
        command += ['--input',task['model'],'--output',str(folder/'result.json'),'--budget',str(outer-.5),
            '--memory-mib','3072','--seed',str(replicate),'--epsilon',task.get('epsilon','1/200'),
            '--delta',task.get('delta','1/1000000'),'--mode',task.get('mode','auto'),*selector]
        if task.get('queries') is not None:
            for variable,state in task['queries']:command += ['--query',f'{variable}:{state}']
        return command
    algorithm=('JTREE[inference=SUMPROD,updates=HUGIN,maxmem=8589934592]' if arm=='LIBDAI_JT' else
        'BP[inference=SUMPROD,updates=SEQMAX,logdomain=0,tol=1e-9,maxiter=10000,damping=0.0,maxtime=19]')
    return [config['libdai_binary'],task['model'],task['evidence'],str(folder/'output.MAR'),str(folder/'side.json'),algorithm]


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
        profile=task.get('profile','all20'),arm=arm,replicate=replicate,split='exposed_regression',family=task.get('family'),
        historical_group=task.get('historical_group'),model_sha256=task['model_sha256'],evidence_sha256=task['evidence_sha256'],
        query_sha256=task.get('query_sha256'),wall_s=receipt['wall_s'],budget_s=outer,receipt_outcome=receipt['outcome'],
        returncode=receipt['returncode'],peak_rss_bytes=receipt['peak_tree_rss_bytes'],cleanup_unresolved=receipt.get('cleanup_unresolved'),identity_ok=identity_ok,receipt_jid=receipt['jid'])
    try:
        if censored_comparator(config,arm,receipt):row.update(censored_fields(receipt))
        else:
            view=dict(config,budget_s=outer,pgm_allowance_s=outer-.5)
            row.update(check_public_output(view,folder/'result.json',task,cell_contract(config,task,arm),receipt) if arm in POLICIES else checks.check_libdai(folder,task))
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
    if git(baseline,'rev-parse','HEAD')!=BASELINE_COMMIT:raise RuntimeError('Baseline must be67bca39')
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
        folder=target/arm;folder.mkdir();supervised(config,task,arm,1,folder,target/'RECEIPTS.jsonl','adaptivity_setup')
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
        supervised(config,query_task,arm,1,folder,target/'RECEIPTS.jsonl','adaptivity_query_setup')
        receipt=terminal_receipt(target/'RECEIPTS.jsonl',job_name(query_task,arm,1))
        row=read_cell(config,query_task,arm,1,folder,receipt,True)
        good=bool(row.get('output_valid') and row.get('contract_valid') and receipt.get('outcome')=='COMPLETED'
            and receipt.get('returncode')==0 and receipt.get('wall_s',float('inf'))<=8
            and receipt.get('cleanup_unresolved') is False and receipt.get('group_empty_at_receipt') is True
            and receipt.get('nested_groups_live_at_receipt')==0)
        if not arm.startswith('FORCE_'):good=good and row['complete_within_contract']
        row['setup_gate_passed']=good;atomic_json(folder/'cell.json',row);query_smoke[arm]=row
    config.update(smoke=smoke,query_smoke=query_smoke,
        smoke_all_valid=all(row['complete_within_contract'] for row in smoke.values()) and all(row['setup_gate_passed'] for row in query_smoke.values()))
    atomic_json(target/'SETUP.json',config)
    if not config['smoke_all_valid']:raise RuntimeError('Setup smoke failed')


def freeze(args):
    if (args.run_dir/'FREEZE.json').exists():raise RuntimeError('Freeze immutable')
    config=json.loads((args.run_dir/'setup/SETUP.json').read_text());protocol=json.loads(PROTOCOL_PATH.read_text())
    if not config.get('smoke_all_valid') or config['protocol_sha256']!=sha(PROTOCOL_PATH) or config['protocol']!=protocol:raise RuntimeError('Setup/protocol not qualified')
    if protocol['baseline_commit']!=BASELINE_COMMIT or protocol['schema']!='PGM_QUERY_ADAPTIVITY_PLAN_5':raise RuntimeError('Plan identity')
    for key,root in config['roots'].items():
        clean_tree(root['path']);root['commit']=git(root['path'],'rev-parse','HEAD');root['sources']=source_manifest(Path(root['path']))
        if key=='baseline' and root['commit']!=BASELINE_COMMIT:raise RuntimeError('Baseline moved')
        if common.native_manifest(config,key)!=root['natives']:raise RuntimeError('Native changed after setup')
    tasks=task_inventory(args.cohort,protocol);arms=list(ARMS if args.cohort=='all_marginal' else QUERY_ARMS)
    expected=732 if args.cohort=='all_marginal' else 720
    if len(tasks)*len(arms)*2!=expected:raise RuntimeError('Matrix mismatch')
    config.update(schema='PGM_QUERY_ADAPTIVITY_5',cohort=args.cohort,frozen_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
        tasks=tasks,arms=arms,replicates=[1,2],expected_cells=expected,pgm_allowance_s=19.5,memory_mib=3072,
        scored_ceiling_s=14640 if args.cohort=='all_marginal' else 5760,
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
            folder.mkdir(parents=True);supervised(config,task,arm,repeat,folder,ledger,'query_adaptivity5_'+config['cohort']);receipt=terminal_receipt(ledger,job)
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
    parser.add_argument('--run-dir',type=Path,required=True);parser.add_argument('--cohort',choices=('all_marginal','query'),default='all_marginal')
    parser.add_argument('--baseline-root',default=str(REPO.parent/'baseline67'));parser.add_argument('--libdai',default=os.environ.get('PGM_LIBDAI',str(HERE/'comparators/libdai/libdai_mar')))
    parser.add_argument('--qualification',default=os.environ.get('PGM_LIBDAI_QUALIFICATION',str(HERE/'provenance/LIBDAI_QUALIFICATION.json')))
    parser.add_argument('--setup-from',type=Path);parser.add_argument('--max-cells',type=int)
    args=parser.parse_args(argv);args.run_dir=args.run_dir.expanduser().resolve()
    if args.max_cells is not None and args.max_cells<=0:parser.error('--max-cells positive')
    with exclusive_run(args.run_dir):
        if args.action=='analyze':
            if __package__:from .analyze_performance5 import main as analyze
            else:from analyze_performance5 import main as analyze
            return analyze([str(args.run_dir)])
        return globals()[args.action](args)

if __name__=='__main__':raise SystemExit(main())
