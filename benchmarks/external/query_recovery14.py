#!/usr/bin/env python3
"""Prospective paired public-CLI recovery-wiring experiment; all first outcomes retained."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from fractions import Fraction as F
import json
import math
from pathlib import Path
import re
import shutil
import statistics
import sys
import time

if __package__:
    from . import query_adaptive14 as base
    from . import query_recovery14_oracle as oracle
    from . import query_adaptive14_analysis as summaries
else:
    import query_adaptive14 as base
    import query_recovery14_oracle as oracle
    import query_adaptive14_analysis as summaries

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
SELF='benchmarks/external/query_recovery14.py'
ORACLE='benchmarks/external/query_recovery14_oracle.py'
NOTE='documentation/query-adaptive14/RECOVERY_WIRING_PROTOCOL.md'
CORRECTION_NOTE='documentation/query-adaptive14/RECOVERY_GATE_CORRECTION.md'
ARMS=('MAIN_AUTOMATIC','PGM_AUTOMATIC')
COHORT='recovery_wiring'
DEMANDS=('all_interior','last_interior','separator_only')
sha,write,git=base.sha,base.atomic_json,base.git
inherited,validation,checks,common=base.inherited,base.validation,base.checks,base.common
SOURCE_DELTA={
 'src/pgm/algorithms/block/integrated.py':'PAC preparation and tagged response lookup; preserve the incumbent path when no bound demand is supplied.',
 'src/pgm/algorithms/block/recovery_plan.py':'Bound original column ordering, separate local planning and absolute execution deadlines, and common-core choice.',
 'src/pgm/algorithms/block/recovery_work.py':'Named heuristic decision record; no fitted rates or complete-cost claim.',
 'src/pgm/backends/block.py':'Forward the existing validated QueryProblem to recovery preparation.',
}
REQUIRED_DELTA={'src/pgm/algorithms/block/integrated.py','src/pgm/backends/block.py'}


def protocol(stage='full'):
    if stage not in ('preflight','full'):raise ValueError('Unknown wiring stage')
    preflight=stage=='preflight'
    return dict(stage=stage,cohort='recovery_preflight' if preflight else COHORT,setup_step_seconds=60 if preflight else 180,
        schema='PGM_QUERY_RECOVERY_WIRING_PLAN_14',panel='recovery_wiring',
        arms=list(ARMS),pgm_arms=list(ARMS),comparators=[],replicates=[1] if preflight else [1,2,3],comparator_replicates=[],
        expected_roots=['baseline','candidate','harness'],expected_cells=4 if preflight else 36,models=2,chain_lengths=[16,128],
        demands=['all_interior'] if preflight else list(DEMANDS),seed=1701,budget_s=20,pgm_allowance_s=19.5,memory_mib=3072,
        epsilon='1/25',delta='1/100',mode='auto',total_ceiling_s=160 if preflight else 800,per_cell_cleanup_reserve_s=2,
        policy_versions={arm:'structural-portfolio-9' for arm in ARMS},
        comparisons={'candidate_vs_legacy':'MAIN_AUTOMATIC'},
        source_delta=dict(SOURCE_DELTA),required_source_delta=sorted(REQUIRED_DELTA),
        ordering='Source/hash ordered contracts; three adjacent paired repeats, arm order alternates with contract index and repeat.',
        public_entry='python -m pgm; explicit query coordinates; no backend/cap override',
        exposure='Prospective synthetic reachability controls, not an untouched external holdout.',
        selector='recovery-common-core-1',cost_model_complete=False,reference_ancestor=base.ROUND13,
        output_validation=dict(claimed_publication_timestamps='finite_within_cli_and_recorded_api_budgets',
            late_empty_deadline_refusal='typed_nonanswer_with_clean_outer_completion',
            nonzero_exit_comparator='censored_nonanswer',resource_killed_comparator='censored_nonanswer'))


def source_manifest(root):
    result=base.source_manifest(Path(root))
    for relative in (SELF,ORACLE,NOTE):
        path=Path(root)/relative
        if path.is_file():result[relative]=sha(path)
    return dict(sorted(result.items()))


def source_delta(config):
    roots=config['roots']
    protected=lambda name:name.startswith('src/pgm/') or name=='pyproject.toml'
    left={k:v for k,v in roots['baseline']['sources'].items() if protected(k)}
    right={k:v for k,v in roots['candidate']['sources'].items() if protected(k)}
    changed=sorted(p for p in set(left)|set(right) if left.get(p)!=right.get(p))
    unexpected=sorted(set(changed)-set(SOURCE_DELTA))
    missing=sorted(REQUIRED_DELTA-set(changed))
    wrong=sorted(p for p in changed if p not in left or p not in right)
    return dict(valid=bool(left) and not unexpected and not missing and not wrong,
        unexpected=unexpected,missing=missing,added_or_deleted=wrong,
        differences=[dict(path=p,baseline_sha256=left.get(p),candidate_sha256=right.get(p),reason=SOURCE_DELTA.get(p)) for p in changed],
        unchanged_protected_files=sum(left.get(p)==right.get(p) for p in set(left)&set(right)))


def design(config):
    if config.get('schema')!='PGM_QUERY_RECOVERY_WIRING_14' or config.get('protocol')!=protocol(config.get('stage')):raise ValueError('Protocol changed')
    if set(config.get('roots',{}))!={'baseline','candidate','harness'}:raise ValueError('Source role inventory changed')
    for key in config['roots']:
        if not re.fullmatch('[0-9a-f]{40}',str(config['roots'][key].get('commit'))):raise ValueError('Explicit full commit required')
    if config['roots']['baseline']['commit']==config['roots']['candidate']['commit']:raise ValueError('Distinct source arms required')
    if config.get('source_delta')!=source_delta(config) or not config['source_delta']['valid']:raise ValueError('Undeclared wiring source delta')
    for key in ('budget_s','pgm_allowance_s','memory_mib','epsilon','delta','total_ceiling_s'):
        if config.get(key)!=protocol(config['stage'])[key]:raise ValueError('Resource/confidence contract changed:'+key)
    if config['stage']=='full' and not isinstance(config.get('preflight_reference'),dict):raise ValueError('Missing passed preflight reference')
    if config['stage']=='preflight' and config.get('preflight_reference') is not None:raise ValueError('Unexpected nested preflight')


def live_identity(config):
    design(config)
    for key,record in config['roots'].items():
        common.clean_tree(record['path'])
        if git(record['path'],'rev-parse','HEAD')!=record['commit'] or source_manifest(record['path'])!=record['sources']:
            raise RuntimeError('Source changed:'+key)
        for name,digest in record['natives'].items():
            if sha(name)!=digest:raise RuntimeError('Native changed:'+name)
    if sha(Path(config['runtime_python']).resolve())!=config['python_sha256']:raise RuntimeError('Interpreter changed')
    for key in ('CC','CXX'):
        if sha(config['compilers'][key])!=config['compilers'][key+'_sha256']:raise RuntimeError('Compiler changed')



def recovery_job_name(task,arm,replicate,cohort):
    """Own the new phase labels without extending any historical whitelist."""
    allowed={'recovery_preflight':(1,),'recovery_wiring':(1,2,3)}
    name=task.get('name')
    if cohort not in allowed or arm not in ARMS:
        raise ValueError('Unplanned recovery phase or arm')
    if type(replicate) is not int or replicate not in allowed[cohort]:
        raise ValueError('Unplanned recovery repetition')
    if (not isinstance(name,str) or re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]*',name) is None
            or '__' in name or name in ('.','..')):
        raise ValueError('Unsafe recovery task name')
    return f'{cohort}--{name}__{arm}__r{replicate}'

def jobs_for(tasks,stage='full'):
    plan=protocol(stage);count=2*len(plan['demands'])
    if len(tasks)!=count or len({t['name'] for t in tasks})!=count:raise ValueError('Wrong unique contract inventory')
    if Counter((t['chain_length'],t['demand']) for t in tasks)!=Counter((length,d) for length in (16,128) for d in plan['demands']):
        raise ValueError('Source/demand matrix changed')
    ordered=sorted(tasks,key=lambda task:inherited.digest(['recovery14-order',inherited.input_binding(task)]))
    jobs=[]
    for repeat in plan['replicates']:
        for index,task in enumerate(ordered):
            arms=list(ARMS)
            if (index+repeat)%2:arms.reverse()
            for position,arm in enumerate(arms):
                jobs.append(dict(job=recovery_job_name(task,arm,repeat,plan['cohort']),phase=plan['cohort'],cohort=plan['cohort'],
                    task=task['name'],arm=arm,replicate=repeat,seed=1701,
                    pair_id=task['name']+'--r'+str(repeat),pair_position=position,schedule_index=len(jobs)))
    return jobs


def tasks_from_models(models,stage='full'):
    if len(models)!=2 or sorted(m['chain_length'] for m in models)!=[16,128]:raise ValueError('Model inventory differs')
    tasks=[]
    for model in models:
        for demand in protocol(stage)['demands']:
            coordinates=oracle.query_coordinates(model['chain_length'],demand)
            tasks.append(dict(model,name=model['name']+'_'+demand,demand=demand,queries=coordinates,
                requested_coordinates=coordinates,requested_variables=sorted({v for v,_ in coordinates}),
                query_sha256=inherited.coordinate_hash(coordinates),profile=demand+'20',outer_seconds=20,
                epsilon='1/25',delta='1/100',mode='auto',split='recovery_wiring_control',
                exposure_status='prospective_synthetic_reachability'))
    return tasks



def preflight_manifest(root):
    result={}
    for path in sorted(Path(root).rglob('*')):
        if path.is_symlink():raise ValueError('Preflight evidence contains a symlink')
        if not path.is_file() or path.name=='.runner.lock' or path.is_relative_to(Path(root)/'setup/native'):continue
        result[str(path.relative_to(root))]=sha(path)
    return result


def preflight_gate(config,frozen,analysis):
    if frozen.get('stage')!='preflight' or frozen.get('protocol')!=protocol('preflight'):raise ValueError('Wrong preflight protocol')
    if (analysis.get('validity')!='PASS' or analysis.get('completeness')!='COMPLETE'
        or analysis.get('reachability')!='PASS' or analysis.get('recorded_cells')!=4):
        raise ValueError('Full comparison requires all four intended preflight executions')
    for key in ('baseline','candidate'):
        if frozen['roots'][key]['commit']!=config['roots'][key]['commit'] or frozen['roots'][key]['sources']!=config['roots'][key]['sources']:
            raise ValueError('Preflight source differs:'+key)


def check_preflight(root,config,replay=False):
    if config['stage']=='preflight':return None
    reference=config['preflight_reference'];proof=root/'preflight-proof'
    if preflight_manifest(proof)!=reference['evidence']:raise ValueError('Portable preflight evidence changed')
    frozen=json.loads((proof/'FREEZE.json').read_text());analysis=json.loads((proof/'ANALYSIS.json').read_text())
    preflight_gate(config,frozen,analysis)
    if replay:
        rebuilt=analyze(argparse.Namespace(run_dir=proof),write_outputs=False)
        if rebuilt!=analysis:raise ValueError('Independent preflight replay differs')
    return dict(status='PASS',cells=4,source_commits={k:frozen['roots'][k]['commit'] for k in ('baseline','candidate')},
                analysis_sha256=sha(proof/'ANALYSIS.json'),evidence_files=len(reference['evidence']),
                gate='Actual PAC and prescribed recovery for every preflight cell; no timing adoption claim.')

def prepare(args):
    root=args.run_dir
    config=json.loads((root/'setup/STATE.json').read_text())
    if config['stage']=='full':
        reference=config['preflight_reference'];source=Path(reference['original']);proof=root/'preflight-proof'
        if proof.exists():raise RuntimeError('No repeated preflight copy')
        with inherited.exclusive_run(source):
            if preflight_manifest(source)!=reference['evidence']:raise ValueError('Preflight changed before copy')
            for relative,digest in reference['evidence'].items():base._copy_bytes(source/relative,proof/relative,digest)
        write(root/'PREFLIGHT_VERIFICATION.json',check_preflight(root,config,replay=True))
    # The authenticated smoke copier already owns inputs/setup. Source
    # generation has its own exclusive directory and cannot replace either.
    source_dir=root/'inputs/recovery'
    if (root/'INPUTS.json').exists() or source_dir.exists() or source_dir.is_symlink():
        raise RuntimeError('No repeated source generation')
    if (root/'inputs').is_symlink():raise RuntimeError('Input directory must not be a symlink')
    source_dir.mkdir(parents=True)
    models=[]
    for length in (16,128):
        name='core28_chain'+str(length);path=source_dir/(name+'.uai')
        oracle.write_model(path,length)
        truth=oracle.oracle(path)
        if truth['chain_length']!=length or not truth['positive_mass']:raise ValueError('Invalid generated source oracle')
        models.append(dict(name=name,chain_length=length,panel='recovery_wiring',model=str(path),evidence=str(path)+'.evid',
            model_relative=str(path.relative_to(root)),evidence_relative=str(path.relative_to(root))+'.evid',
            model_sha256=sha(path),evidence_sha256=sha(str(path)+'.evid'),cards=truth['cards'],
            evidence_assignments=truth['evidence_assignments'],truth=truth))
    write(root/'INPUTS.json',dict(schema='PGM_QUERY_RECOVERY_INPUTS_14',models=models))
    return 0


def inputs(root,config,recompute_oracle=False):
    if config.get('inputs_sha256') and sha(root/'INPUTS.json')!=config['inputs_sha256']:raise ValueError('Input manifest changed')
    payload=json.loads((root/'INPUTS.json').read_text())
    if payload.get('schema')!='PGM_QUERY_RECOVERY_INPUTS_14':raise ValueError('Input schema changed')
    for model in payload['models']:
        task=base._relocated(model,root);inherited.verify_input(task)
        if recompute_oracle and oracle.oracle(Path(task['model']))!=model['truth']:raise ValueError('Independent source oracle changed')
    tasks=tasks_from_models(payload['models'],config['stage'])
    return payload,tasks


def prior_receipts(root,config):
    receipts=[]
    for record in config.get('prior_charge_receipts',[]):
        relative=record['path']
        if not base._safe_relative(relative) or not relative.startswith('prior-charges/'):raise ValueError('Unsafe prior ledger')
        if sha(root/relative)!=record['sha256']:raise ValueError('Prior ledger changed')
        values=base._closed_ledger(root/relative)
        if any(row.get('scope') not in {'query_recovery14_setup_step','query_adaptive14_setup','query_adaptive14_'+config['protocol']['cohort']} for row in values):
            raise ValueError('Prior ledger must belong only to this wiring phase')
        receipts+=values
    return receipts


def admit(root,config,timeout,job):
    prior_receipts(root,config)
    charge=inherited.charged_seconds(base.charge_paths(root,config))
    if charge+timeout+2>config['total_ceiling_s']:
        write(root/'BUDGET_STOP.json',dict(status='INCOMPLETE',charged_s=charge,next_job=job,next_outer_s=timeout,ceiling_s=config['total_ceiling_s']))
        raise RuntimeError('Wiring phase allowance exhausted')


def step_spec(config,name):
    prefix=[config['runtime_python'],str(Path(config['roots']['harness']['path'])/SELF)]
    if name=='prepare':return prefix+['prepare','--run-dir',config['run_directory']],'candidate',config['protocol']['setup_step_seconds']
    if name in ('baseline_build','candidate_build'):
        key=name[:-6]
        return prefix+['build-native','--run-dir',config['run_directory'],'--root-key',key],key,config['protocol']['setup_step_seconds']
    raise ValueError('Unknown setup step')


def supervised_step(root,config,name):
    folder=root/'setup'/name;ledger=root/'setup/RECEIPTS.jsonl';job='query-recovery14-'+name
    if folder.exists() or any(row.get('job')==job for row in base._events(ledger)):raise RuntimeError('No setup step retry')
    cmd,key,timeout=step_spec(config,name);admit(root,config,timeout,job);live_identity(config);folder.mkdir()
    sup=inherited.supervise_command(config,cmd,job,folder,ledger,'query_recovery14_setup_step',timeout,key)
    write(folder/'launch.json',dict(command=cmd,supervisor=sup,source_role=key,timeout_s=timeout,job=job,identity_before_ok=True))
    receipt=inherited.terminal_receipt(ledger,job)
    if not successful(receipt):raise RuntimeError('Setup failed; preserve first attempt:'+name)
    live_identity(config)


def successful(receipt):
    return (receipt.get('outcome')=='COMPLETED' and receipt.get('returncode')==0 and
        receipt.get('cleanup_unresolved') is False and receipt.get('group_empty_at_receipt') is True and
        receipt.get('nested_groups_live_at_receipt')==0)


def setup(args):
    root=args.run_dir
    if any(p.name!='.runner.lock' or not p.is_file() or p.is_symlink() for p in root.iterdir()):raise RuntimeError('Fresh setup directory required')
    roots={}
    for key,path,expected in (('baseline',args.baseline_root,args.baseline_commit),('candidate',args.candidate_root,args.candidate_commit),('harness',REPO,None)):
        if key!='harness' and not re.fullmatch('[0-9a-f]{40}',str(expected)):raise ValueError('Explicit full source commit required')
        path=Path(path).resolve();common.clean_tree(path);commit=git(path,'rev-parse','HEAD')
        if expected is not None and commit!=expected:raise ValueError('Wrong source:'+key)
        roots[key]=dict(path=str(path),commit=commit,sources=source_manifest(path),native_cache=str(root/'setup/native'/key),natives={})
    for key in ('baseline','candidate'):
        git(roots[key]['path'],'merge-base','--is-ancestor',base.ROUND13,roots[key]['commit'])
    config=dict(schema='PGM_QUERY_RECOVERY_WIRING_14',panel=COHORT,stage=args.stage,protocol=protocol(args.stage),roots=roots,run_directory=str(root),
        runtime_python=str(Path(sys.executable).absolute()),python_sha256=sha(Path(sys.executable).resolve()),compilers=checks.resolve_compilers(),
        budget_s=20,pgm_allowance_s=19.5,memory_mib=3072,epsilon='1/25',delta='1/100',total_ceiling_s=protocol(args.stage)['total_ceiling_s'],
        prior_charge_ledgers=args.prior_charge_ledger,charge_scope='Only this prospective wiring phase; other phase/aggregate admissions remain separate.')
    config['source_delta']=source_delta(config)
    if args.stage=='full':
        if args.preflight_run is None:raise ValueError('Full wiring comparison requires --preflight-run')
        prior=args.preflight_run.resolve()
        if prior==root or prior.is_relative_to(root) or root.is_relative_to(prior):raise ValueError('Preflight and full destinations must be disjoint')
        with inherited.exclusive_run(prior):
            frozen=json.loads((prior/'FREEZE.json').read_text());analysis=json.loads((prior/'ANALYSIS.json').read_text())
            preflight_gate(config,frozen,analysis)
            config['preflight_reference']=dict(original=str(prior),evidence=preflight_manifest(prior))
    else:
        if args.preflight_run is not None:raise ValueError('Preflight cannot depend on another pilot')
        config['preflight_reference']=None
    design(config)
    (root/'setup').mkdir();base.prior_charge_snapshot(config,root);prior_receipts(root,config)
    write(root/'setup/STATE.json',config)
    for key in ('baseline','candidate'):
        supervised_step(root,config,key+'_build')
        config['roots'][key]['natives']=json.loads((root/'setup'/(key+'_build')/'NATIVE.json').read_text())
        if not config['roots'][key]['natives']:raise RuntimeError('Native closure missing')
        write(root/'setup/STATE.json',config)
    task=base._copy_task(inherited.prepare_setup_task(root/'setup'),root,'setup')
    task.update(epsilon='1/25',delta='1/100',mode='auto',outer_seconds=20)
    config['setup_task']=task;write(root/'setup/SMOKE_TASK.json',task);rows=[]
    for index,arm in enumerate(ARMS):
        job=dict(job=inherited.job_name(task,arm,1,'setup'),phase='setup',cohort='setup',task=task['name'],arm=arm,
            replicate=1,seed=inherited.derived_seed(task,'setup',1),pair_id='setup',pair_position=index,schedule_index=index)
        admit(root,config,20,job['job']);folder=root/'setup'/(task['name']+'_'+arm);folder.mkdir()
        live_identity(config);inherited.verify_input(task)
        base.supervised(config,task,arm,1,folder,root/'setup/RECEIPTS.jsonl','query_adaptive14_setup',job)
        live_identity(config);receipt=inherited.terminal_receipt(root/'setup/RECEIPTS.jsonl',job['job'])
        row=base.read_cell(config,task,job,folder,receipt,True);write(folder/'cell.json',row);rows.append(row)
    config.update(smoke=rows,smoke_all_valid=all(row.get('complete_within_contract') is True for row in rows))
    write(root/'setup/STATE.json',config);write(root/'setup/SETUP.json',config)
    if not config['smoke_all_valid']:raise RuntimeError('Smoke failed; preserve outcomes')
    return 0


def archive_artifacts(root,config):
    target=root/'artifacts';target.mkdir();records={}
    for source in sorted({p for value in config['roots'].values() for p in value['natives']}):
        digest=sha(source);path=target/(digest+'_'+Path(source).name)
        if not path.exists():shutil.copyfile(source,path)
        if sha(path)!=digest:raise RuntimeError('Native archive copy differs')
        records[source]=dict(path=str(path.relative_to(root)),sha256=digest)
    config['archived_artifacts']=records


def freeze(args):
    root=args.run_dir
    if (root/'FREEZE.json').exists() or (root/'JOBS.json').exists():raise RuntimeError('Freeze is immutable')
    config=json.loads((root/'setup/SETUP.json').read_text());live_identity(config)
    if config.get('smoke_all_valid') is not True:raise RuntimeError('Setup incomplete')
    supervised_step(root,config,'prepare');payload,tasks=inputs(root,config)
    inventory=jobs_for(tasks,config['stage'])
    config.update(tasks_by_cohort={config['protocol']['cohort']:tasks},inputs_sha256=sha(root/'INPUTS.json'),
        setup_sha256=sha(root/'setup/SETUP.json'),setup_receipts=dict(path='setup/RECEIPTS.jsonl',sha256=sha(root/'setup/RECEIPTS.jsonl')),
        setup_evidence=base.setup_evidence_manifest(root),expected_cells=config['protocol']['expected_cells'],arms=list(ARMS),replicates=config['protocol']['replicates'],comparator_replicates=[],
        pre_scoring_charged_s=inherited.charged_seconds(base.charge_paths(root,config,include_run=False)))
    write(root/'JOBS.json',dict(schema='PGM_QUERY_RECOVERY_JOBS_14',jobs=inventory));config['jobs_sha256']=sha(root/'JOBS.json')
    if config['stage']=='full':config['preflight_verification_sha256']=sha(root/'PREFLIGHT_VERIFICATION.json')
    archive_artifacts(root,config);live_identity(config)
    issues=[];archived_identity(root,config,issues)
    if issues:raise ValueError('Source archive binding failed:'+str(issues))
    write(root/'FREEZE.json',config);print(json.dumps(dict(frozen=True,stage=config['stage'],cells=config['expected_cells'],pre_scoring_s=config['pre_scoring_charged_s'])),flush=True)
    return 0


def load(root):
    config=json.loads((root/'FREEZE.json').read_text());design(config)
    payload,tasks=inputs(root,config);inventory=jobs_for(tasks,config['stage'])
    if config.get('tasks_by_cohort')!={config['protocol']['cohort']:tasks} or config.get('expected_cells')!=config['protocol']['expected_cells']:raise ValueError('Frozen questions differ')
    if sha(root/'JOBS.json')!=config['jobs_sha256'] or json.loads((root/'JOBS.json').read_text())!=dict(schema='PGM_QUERY_RECOVERY_JOBS_14',jobs=inventory):raise ValueError('Frozen jobs differ')
    if config['stage']=='full':
        if sha(root/'PREFLIGHT_VERIFICATION.json')!=config.get('preflight_verification_sha256'):raise ValueError('Preflight verification changed')
        if json.loads((root/'PREFLIGHT_VERIFICATION.json').read_text())!=check_preflight(root,config):raise ValueError('Preflight gate changed')
    return config,payload,tasks,inventory


def run(args):
    root=args.run_dir;config,payload,tasks,inventory=load(root);live_identity(config)
    if (root/'runs').exists() or (root/'RECEIPTS.jsonl').exists():raise RuntimeError('No continuation or retry')
    (root/'runs').mkdir();byname={t['name']:t for t in tasks}
    for job in inventory:
        task=byname[job['task']];admit(root,config,20,job['job']);live_identity(config);inherited.verify_input(task)
        folder=root/'runs'/job['job'];folder.mkdir()
        base.supervised(config,task,job['arm'],job['replicate'],folder,root/'RECEIPTS.jsonl','query_adaptive14_'+job['cohort'],job)
        receipt=inherited.terminal_receipt(root/'RECEIPTS.jsonl',job['job']);live_identity(config);inherited.verify_input(task)
        row=base.read_cell(config,task,job,folder,receipt,True);write(folder/'cell.json',row)
        print(json.dumps(dict(job=job['job'],outcome=receipt['outcome'],published=row.get('published'))),flush=True)
        if receipt.get('cleanup_unresolved') is not False or receipt.get('group_empty_at_receipt') is not True or receipt.get('nested_groups_live_at_receipt')!=0:
            raise RuntimeError('Owned cleanup unresolved; stop before another solver')
    return 0


def archived_identity(root,config,issues,*,correction_review=False):
    records=validation.source_objects(config,issues,repo=REPO)
    for key,source in config['roots'].items():
        names=git(REPO,'ls-tree','-r','--name-only',source['commit'],'--','src/pgm','pyproject.toml').splitlines()
        if set(names)!={name for name in source['sources'] if name.startswith('src/pgm/') or name=='pyproject.toml'}:
            issues.append('Incomplete protected source closure:'+key)
    for key in ('baseline','candidate'):
        git(REPO,'merge-base','--is-ancestor',base.ROUND13,config['roots'][key]['commit'])
    for relative in (SELF,ORACLE,NOTE,*('benchmarks/external/'+name for name in base.HARNESS_NAMES)):
        # The supplemental checker authenticates the original SELF Git blob
        # above and records its new checker separately. No other dependency
        # may change, and ordinary analysis keeps the original strict rule.
        if correction_review and relative==SELF:continue
        if config['roots']['harness']['sources'].get(relative)!=sha(REPO/relative):issues.append('Analyzer dependency changed:'+relative)
    required={name:digest for record in config['roots'].values() for name,digest in record['natives'].items()}
    archives=config['archived_artifacts']
    if set(required)!=set(archives):issues.append('Native archive inventory differs')
    for original,record in archives.items():
        relative=record.get('path')
        if not base._safe_relative(relative) or not (root/relative).resolve().is_relative_to(root):issues.append('Unsafe native archive');continue
        if record.get('sha256')!=required.get(original) or sha(root/relative)!=required.get(original):issues.append('Archived native changed:'+original)
    return records


# Filled below with the same strict receipt/accounting replay as the broad
# campaign, adapted to this prospective panel's own setup names and ceiling.

root_key=base.root_key
_events=base._events
_closed_ledger=base._closed_ledger
_safe_relative=base._safe_relative
_relocated=base._relocated
setup_evidence_manifest=base.setup_evidence_manifest
read_cell=base.read_cell
receipt_binding_faults=base.receipt_binding_faults


def budget_accounting(root, config, receipts, issues):
    """Replay closed prior charges, every setup step, and each admission in order."""
    root = Path(root)
    pre_receipts, prior_files = [], []
    for record in config.get('prior_charge_receipts', []):
        relative = record.get('path')
        if not _safe_relative(relative) or not relative.startswith('prior-charges/'):
            issues.append('Unsafe prior charge ledger'); continue
        path = root / relative
        if not path.is_file() or sha(path) != record.get('sha256'):
            issues.append('Prior charge ledger differs:' + relative); continue
        try:
            values = _closed_ledger(path)
        except (OSError, ValueError, KeyError) as error:
            issues.append('Invalid prior charge ledger:' + relative + ':' + type(error).__name__); continue
        pre_receipts.extend(values)
        prior_files.append(dict(path=relative, sha256=sha(path), receipts=len(values)))
    ledger = root / 'setup/RECEIPTS.jsonl'
    if config.get('setup_receipts') != dict(path='setup/RECEIPTS.jsonl', sha256=sha(ledger)):
        issues.append('Setup receipt ledger changed')
    if sha(root / 'setup/SETUP.json') != config.get('setup_sha256'):
        issues.append('Setup source record changed')
    setup_config = json.loads((root / 'setup/SETUP.json').read_text())
    if any(config.get(key) != value for key, value in setup_config.items()) or setup_config.get('smoke_all_valid') is not True:
        issues.append('Setup/freeze identities differ')
    if setup_evidence_manifest(root) != config.get('setup_evidence'):
        issues.append('Setup evidence inventory or bytes differ')
    setup_receipts = checks.receipts(ledger)
    expected_steps = [key + '_build' for key in (root_key(config, arm) for arm in config['protocol']['pgm_arms'])]
    expected_jobs = ['query-recovery14-' + name for name in expected_steps]
    expected_jobs += [row['job'] for row in config.get('smoke', [])]
    expected_jobs += ['query-recovery14-prepare']
    events = _events(ledger)
    issues.extend('Setup:' + fault for fault in validation.validate_execution_order([dict(job=name) for name in expected_jobs], events))
    if [receipt['job'] for receipt in setup_receipts] != expected_jobs:
        issues.append('Setup receipt inventory differs')
    starts = defaultdict(list)
    terminals = defaultdict(list)
    for event in events:
        if event.get('kind') == 'START': starts[event.get('job')].append(event)
    for receipt in setup_receipts:
        terminals[receipt.get('job')].append(receipt)
    for name in expected_steps + ['prepare']:
        job = 'query-recovery14-' + name
        if len(starts[job]) != 1 or len(terminals[job]) != 1:
            issues.append('Setup step start/terminal differs:' + job); continue
        start, receipt = starts[job][0], terminals[job][0]
        cmd, key, timeout = step_spec(config, name)
        if (start.get('cmd') != cmd or start.get('cwd') != config['roots'][key]['path']
                or start.get('jid') != receipt.get('jid') or any(value.get('scope') != 'query_recovery14_setup_step'
                or value.get('timeout_s') != timeout or value.get('mem_cap_gib') != 3 for value in (start, receipt))
                or receipt.get('outcome') != 'COMPLETED' or receipt.get('returncode') != 0):
            issues.append('Setup step command/resource binding differs:' + job)
        launch = json.loads((root / 'setup' / name / 'launch.json').read_text())
        if launch.get('command') != cmd or launch.get('job') != job or launch.get('source_role') != key or launch.get('timeout_s') != timeout:
            issues.append('Setup step launch differs:' + job)
        original_folder=Path(config['run_directory'])/'setup'/name
        environment=inherited.environment(config,key)
        expected_supervisor=[config['runtime_python'],str(Path(config['roots']['harness']['path'])/'benchmarks/external/strict_supervisor.py'),
            '--ledger',str(Path(config['run_directory'])/'setup/RECEIPTS.jsonl'),'--scope','query_recovery14_setup_step',
            '--job',job,'--timeout',str(timeout),'--mem-gib','3','--interval','.01','--cwd',config['roots'][key]['path'],
            '--stdout',str(original_folder/'stdout.log'),'--stderr',str(original_folder/'stderr.log'),
            '--env','PYTHONPATH='+environment['PYTHONPATH'],'--env','PGM_NATIVE_CACHE='+environment['PGM_NATIVE_CACHE'],'--',*cmd]
        if launch.get('supervisor')!=expected_supervisor:issues.append('Setup supervisor differs:'+job)
        if name.endswith('_build'):
            saved = json.loads((root / 'setup' / name / 'NATIVE.json').read_text())
            if saved != config['roots'][key]['natives']:
                issues.append('Native build manifest differs:' + key)
    task = _relocated(config['setup_task'], root)
    inherited.verify_input(task)
    smoke = config.get('smoke', [])
    if [row['arm'] for row in smoke] != config['protocol']['arms']:
        issues.append('Setup smoke arm inventory differs')
    for index, row in enumerate(smoke):
        arm = row['arm']
        job = dict(job=inherited.job_name(config['setup_task'], arm, 1, 'setup'), phase='setup', cohort='setup',
            task=task['name'], arm=arm, replicate=1, seed=inherited.derived_seed(config['setup_task'], 'setup', 1),
            pair_id='setup', pair_position=index, schedule_index=index)
        if len(starts[job['job']]) != 1 or len(terminals[job['job']]) != 1:
            issues.append('Setup smoke start/terminal differs:' + job['job']); continue
        folder = root / 'setup' / (task['name'] + '_' + arm)
        receipt = terminals[job['job']][0]
        launch = json.loads((folder / 'launch.json').read_text())
        issues.extend('Setup:' + fault for fault in receipt_binding_faults(config, config['setup_task'], job,
            receipt, starts[job['job']][0], launch))
        validation.old.check_cell_artifacts(folder, row, issues)
        checked = read_cell(config, task, job, folder, receipt, True)
        if checked != row or json.loads((folder / 'cell.json').read_text()) != row or not checked.get('complete_within_contract'):
            issues.append('Setup smoke output differs or is incomplete:' + job['job'])
    prior_s = sum(record['wall_s'] for record in pre_receipts)
    pre_receipts += setup_receipts
    seen, total = set(), 0.0
    ceiling = protocol(config['stage'])['total_ceiling_s']
    for receipt in pre_receipts + receipts:
        jid, wall, outer = receipt.get('jid'), receipt.get('wall_s'), receipt.get('timeout_s')
        if not jid or jid in seen or type(wall) not in (int, float) or not math.isfinite(wall) or wall < 0:
            issues.append('Duplicate/invalid charged receipt:' + str(jid)); continue
        seen.add(jid)
        if type(outer) not in (int, float) or not math.isfinite(outer) or outer <= 0:
            issues.append('Invalid prospective allowance:' + str(jid))
        elif total + outer + 2 > ceiling:
            issues.append('Prospective phase admission exceeded:' + str(jid))
        if (receipt.get('cleanup_unresolved') is not False or receipt.get('group_empty_at_receipt') is not True
                or receipt.get('nested_groups_live_at_receipt') != 0):
            issues.append('Unresolved charged process cleanup:' + str(jid))
        total += wall
    pre = sum(receipt['wall_s'] for receipt in pre_receipts)
    if pre != config.get('pre_scoring_charged_s'):
        issues.append('Frozen pre-scoring charge differs')
    if config.get('total_ceiling_s') != ceiling or total > ceiling:
        issues.append('Phase compute ceiling exceeded or changed')
    return dict(prior_s=prior_s, setup_s=pre-prior_s, pre_scoring_s=pre, scored_s=total-pre,
        total_at_analysis_s=total, total_unique_receipts=len(seen), total_ceiling_s=ceiling,
        verified_prior_ledgers=prior_files,
        scope='Closed prior phase receipts plus native builds, smoke, copied-input verification and every scored first attempt. Analysis, qualification and delivery costs retain their separate supervised admission ledgers.')


def last_interior_zero_replay(raw,task,arm,mechanism,records,*,verified_source=False):
    """Zero later eliminations can still produce the last variable's dense table.

    This narrow exception needs an independently source-verified fixture and
    actual completed recovery evidence. A lower bound/proposal is insufficient.
    """
    integer=lambda value,expected:type(value) is int and value==expected
    digest=lambda value:isinstance(value,str) and re.fullmatch('[0-9a-f]{64}',value) is not None
    length=task.get('chain_length')
    if (verified_source is not True or task.get('demand')!='last_interior'
            or type(length) is not int or length not in (16,128) or arm not in ARMS):return False
    coordinates=[[27+length,0],[27+length,1]]
    if (task.get('name')!='core28_chain'+str(length)+'_last_interior'
            or task.get('cards')!=[2]*(28+length) or any(type(c) is not int for c in task.get('cards',[]))
            or task.get('evidence_assignments')!=[] or task.get('queries')!=coordinates
            or task.get('requested_coordinates')!=coordinates or task.get('requested_variables')!=[27+length]
            or task.get('query_sha256')!=inherited.coordinate_hash(coordinates)
            or any(type(v) is not int for key in ('queries','requested_coordinates') for row in task.get(key,[]) for v in row)):
        return False
    binding=raw.get('binding') or {};query=raw.get('query_problem') or {}
    if (any(not digest(task.get(key)) or binding.get(key)!=task.get(key) for key in ('model_sha256','evidence_sha256'))
            or query.get('schema')!='query-problem-1' or query.get('query_kind')!='explicit'
            or not integer(query.get('requested_coordinate_count'),2)
            or not integer(query.get('requested_variable_count'),1)):
        return False
    expected=dict(query_work=0,interior_queries_recovered=1,interior_query_cols=2,dense_blocks=1,
                  shared_blocks=0,recovery_program_bytes_retained=0)
    if (any(not integer(mechanism.get(key),value) for key,value in expected.items())
            or not integer(mechanism.get('conditional_dense_blocks') if arm=='PGM_AUTOMATIC' else mechanism.get('conditional_dense_blocks',0),0)
            or mechanism.get('response_representation')!='dense'):
        return False
    diagnostic_bytes=0
    if arm=='PGM_AUTOMATIC':
        if not isinstance(records,list) or len(records)!=1 or not isinstance(records[0],dict):return False
        record=records[0];decision=record.get('decision') or {};comparison=record.get('comparison') or {}
        legacy=comparison.get('legacy') or {};primary=legacy.get('primary_counts') or {};auxiliary=legacy.get('auxiliary_counts') or {}
        if (record.get('status')!='INCUMBENT' or record.get('executed')!='aligned_numerator_table'
                or record.get('incumbent_completed') is not True
                or not integer(record.get('incumbent_completed_targets'),1)
                or not integer(record.get('incumbent_query_work'),0)
                or decision.get('proposed')!='aligned_numerator_table' or not integer(decision.get('legacy_score'),14)
                or comparison.get('exact_legacy_inspection')!='COMPLETED'
                or comparison.get('operation_counts_admissible') is not True
                or comparison.get('strictly_positive_inputs') is not True
                or legacy.get('schema')!='recovery-scope-work-2' or legacy.get('method')!='legacy_aligned_numerators'
                or not integer(legacy.get('declared_primary_cost'),14)
                or set(primary)!={'mul','reduction_add','div','ldexp'}
                or any(not integer(primary.get(key),value) for key,value in dict(mul=12,reduction_add=0,div=0,ldexp=2).items())
                or any(not integer(auxiliary.get(key),value) for key,value in dict(replay_eliminations=0,requested_variables=1,output_writes=4).items())
                or not integer(record.get('diagnostic_retained_bytes'),65536)
                or not integer(record.get('retained_bytes'),65536)):
            return False
        diagnostic_bytes=record['diagnostic_retained_bytes']
    # Two boundary rows * two original target states * eight-byte float table.
    # Candidate diagnostic ownership is separately witnessed; it is not output.
    return integer(mechanism.get('recovery_bytes_retained'),diagnostic_bytes+32)


def wiring_diagnostic(raw,task,arm,*,verified_source=False,allow_last_zero=True):
    """A proposed selection is never evidence of executed recovery work."""
    observed=[]
    fingerprint=(raw.get('query_problem') or {}).get('fingerprint')
    fingerprint_valid=isinstance(fingerprint,str) and re.fullmatch('[0-9a-f]{64}',fingerprint) is not None
    expected_columns=2*task['chain_length'] if task['demand']=='all_interior' else 2 if task['demand']=='last_interior' else 0
    for index,attempt in enumerate(raw.get('attempts') or []):
        if not isinstance(attempt,dict) or attempt.get('backend')!='block':continue
        mechanism=attempt.get('mechanism')
        if not isinstance(mechanism,dict):
            observed.append(dict(attempt=index,payload_present=False,reachability_pass=False,unknown='worker mechanism missing'));continue
        lowering=mechanism.get('recovery_lowering')
        records=lowering.get('blocks',[]) if isinstance(lowering,dict) else []
        pac=mechanism.get('route')=='pac'
        draws=mechanism.get('draws');stream=type(draws) is int and draws>0
        columns=mechanism.get('interior_query_cols')==expected_columns
        conditional=[]
        for record in records:
            build=record.get('construction') or {};counts=build.get('execution_counts') or {}
            if (record.get('status')=='COMPLETED' and record.get('executed')=='conditional_response_table'
                and build.get('completed') is True and build.get('completed_boundary_rows')==2
                and build.get('completed_chunks')==1 and build.get('selection_origin')=='recovery-common-core-1'
                and build.get('experimental_explicit') is False
                and build.get('table_entries_written')==2*expected_columns
                and counts.get('calls')==1 and counts.get('rows')==2
                and counts.get('forward_steps')==task['chain_length']
                and counts.get('reverse_steps')==task['chain_length']
                and counts.get('numerators')==task['chain_length']
                and counts.get('symbolic_rebuilds')==0):conditional.append(record)
        if task['demand']=='separator_only':
            selected=columns and mechanism.get('query_work')==0 and mechanism.get('dense_blocks')==0 and mechanism.get('shared_blocks')==0
            if arm=='PGM_AUTOMATIC':selected=selected and isinstance(lowering,dict) and records==[]
        elif arm=='PGM_AUTOMATIC' and task['demand']=='all_interior':
            selected=columns and len(conditional)==1 and mechanism.get('conditional_dense_blocks')==1
        else:
            selected=columns and mechanism.get('dense_blocks')==1 and (mechanism.get('query_work') or 0)>0 and mechanism.get('conditional_dense_blocks',0)==0
            if arm=='PGM_AUTOMATIC':
                selected=selected and any(record.get('status')=='INCUMBENT' and record.get('executed')=='aligned_numerator_table'
                    and record.get('incumbent_completed') is True and record.get('incumbent_completed_targets')==1
                    and (record.get('incumbent_query_work') or 0)>0
                    and (record.get('decision') or {}).get('proposed')=='aligned_numerator_table' for record in records)
            # Preserve the historical positive-work branch exactly. The only
            # additional route is the verified last-variable zero-replay case.
            if allow_last_zero and not selected:
                selected=last_interior_zero_replay(raw,task,arm,mechanism,records,verified_source=verified_source)
        bound=(fingerprint_valid and isinstance(lowering,dict) and lowering.get('policy')=='recovery-common-core-1'
            and lowering.get('bound_query_fingerprint')==fingerprint
            and lowering.get('planning_window_restarts')==0) if arm=='PGM_AUTOMATIC' else fingerprint_valid
        observed.append(dict(attempt=index,payload_present=True,accepted=attempt.get('accepted'),pac_entered=pac,
            stream_executed=stream,expected_interior_columns=expected_columns,observed_interior_columns=mechanism.get('interior_query_cols'),
            selected_executed_gate=bool(selected),bound_query_gate=bound,reachability_pass=bool(pac and stream and selected and bound),
            lowering=lowering,worker_timings=attempt.get('worker_timings'),
            mechanism={key:mechanism.get(key) for key in ('route','blocks','separator_vars','mb_splits','batch_used','batch',
                'dense_blocks','conditional_dense_blocks','shared_blocks','response_representation','query_work','interior_queries_recovered',
                'recovery_bytes_retained','recovery_program_bytes_retained','recovery_byte_budget','draws','cert_evals','cert_s',
                'eps_num','eps_num_log2','shared_responses_s','blocks_window_to_shared','abandoned_batches','pac_retirement')},
            return_diagnostic=base.return_diagnostic(raw,raw.get('published',0))))
    return dict(attempts=observed,reachability_pass=any(value.get('reachability_pass') is True for value in observed),
        missing_payload_is_unknown=True,scope='Actual PAC stream plus completed prescribed recovery path; a miss is never a performance win.')



def execution_faults(row,receipt,arm,outer=20):
    faults=[]
    if any(row.get(key) is not True for key in ('identity_before_ok','identity_after_ok','identity_ok')):
        faults.append('Execution identity failed')
    outcome=validation.receipt_outcome_fault(receipt,arm)
    if outcome:faults.append(outcome)
    if any(type(receipt.get(key)) not in (int,float) or not math.isfinite(receipt[key]) or receipt[key]<0
           for key in ('wall_s','peak_tree_rss_bytes')):
        faults.append('Invalid receipt metric')
    elif receipt.get('outcome')=='COMPLETED' and receipt['wall_s']>outer:
        faults.append('Completed receipt exceeded outer deadline')
    return faults

def analyze(args,write_outputs=True):
    root=args.run_dir;config,payload,tasks,inventory=load(root);issues=[]
    archive=archived_identity(root,config,issues);inputs(root,config,recompute_oracle=True);prior_receipts(root,config)
    preflight=check_preflight(root,config,replay=True)
    byjob={job['job']:job for job in inventory};originals={t['name']:t for t in tasks}
    relocated={name:base._relocated(task,root) for name,task in originals.items()}
    rawrows=[]
    for path in sorted((root/'runs').glob('*/cell.json')):
        row=json.loads(path.read_text());rawrows.append(row)
        if path.parent.name!=row.get('job'):issues.append('Cell directory/job differs:'+path.parent.name)
    if any(path.is_dir() and path.name not in byjob for path in (root/'runs').iterdir()):issues.append('Unexpected cell directory')
    inventory_faults=inherited.check_job_inventory(config,inventory,rawrows)
    missing=[x for x in inventory_faults if x.startswith('Missing cell:')]
    issues += [x for x in inventory_faults if not x.startswith('Missing cell:')]
    events=base._events(root/'RECEIPTS.jsonl');receipts=checks.receipts(root/'RECEIPTS.jsonl')
    order_faults=validation.validate_execution_order(inventory,events)
    pending=[x for x in order_faults if x=='Unclosed outer START'];issues += [x for x in order_faults if x!='Unclosed outer START']
    starts=defaultdict(list);ends=defaultdict(list)
    for event in events:
        if event.get('kind')=='START':starts[event.get('job')].append(event)
    for receipt in receipts:ends[receipt.get('job')].append(receipt)
    if any(name not in byjob or len(values)!=1 for name,values in ends.items()):issues.append('Unexpected/duplicate terminal')
    budget=budget_accounting(root,config,receipts,issues)
    rows=[];metrics={};published={};diagnostics={};oracle_violations=[]
    for row in rawrows:
        name=row.get('job');job=byjob.get(name)
        if job is None:continue
        try:
            if any(row.get(key)!=value for key,value in job.items()):raise ValueError('Stored job changed')
            if len(starts[name])!=1 or len(ends[name])!=1:raise ValueError('Missing/duplicate terminal or START')
            folder=root/'runs'/name;receipt=ends[name][0];launch=json.loads((folder/'launch.json').read_text())
            original=originals[job['task']];task=relocated[job['task']]
            issues.extend(name+':'+fault for fault in base.receipt_binding_faults(config,original,job,receipt,starts[name][0],launch))
            issues.extend(name+':'+fault for fault in execution_faults(row,receipt,job['arm']))
            validation.old.check_cell_artifacts(folder,row,issues)
            checked=base.read_cell(config,task,job,folder,receipt,row.get('identity_ok') is True)
            if checked!=row:issues.append('Raw cell reconstruction differs:'+name)
            if not checked.get('output_valid') or not checked.get('contract_valid'):issues.append('Public contract invalid:'+name)
            rows.append(checked);pubs=checked.get('published_rows') or {}
            metrics[name]=validation.metric_record(task,checked,pubs,receipt['wall_s'])
            published[(task['model_sha256'],task['name']+':'+job['arm'],job['replicate'])]=pubs
            if validation.prior.partial_simplex_faults(pubs,task['cards'],dict(task['evidence_assignments'])):issues.append('Partial simplex fault:'+name)
            for coordinate,value in pubs.items():
                truth=F(task['truth']['rows'][coordinate])
                if not F(value['lo'])<=truth<=F(value['hi']):oracle_violations.append(dict(job=name,coordinate=coordinate,truth=str(truth),interval=value))
            raw=json.loads((folder/'result.json').read_text()) if (folder/'result.json').exists() else {}
            diagnostics[name]=wiring_diagnostic(raw,task,job['arm'],verified_source=True)
        except (OSError,ValueError,KeyError,TypeError,IndexError,AttributeError) as error:
            issues.append('Raw replay failed:'+str(name)+':'+type(error).__name__+':'+str(error))
    if oracle_violations:issues.append('Independent exact rational oracle conflict')
    deterministic,pac=validation.prior.interval_conflicts(published)
    if deterministic:issues.append('Deterministic interval conflict')
    if pac:issues.append('PAC interval conflict')
    pairs=validation.paired_metrics(inventory,metrics,config['protocol']['cohort'],baseline='MAIN_AUTOMATIC')
    summary=summaries._summary(rows,inventory,{'candidate_vs_legacy':pairs},config['protocol'],metrics)
    for arm,record in summary['arms'].items():
        selected=[row for row in rows if row['arm']==arm]
        record['reachable_cells']=sum(diagnostics.get(row['job'],{}).get('reachability_pass') is True for row in selected)
        record['reachability_misses']=[row['job'] for row in selected if diagnostics.get(row['job'],{}).get('reachability_pass') is not True]
    expected=config['protocol']['expected_cells']
    complete=len(rows)==expected and not missing and not pending and len(receipts)==expected
    output=dict(schema='PGM_QUERY_RECOVERY_WIRING_ANALYSIS_14',validity='PASS' if not issues else 'FAIL',
        completeness='COMPLETE' if complete else 'INCOMPLETE',stage=config['stage'],recorded_cells=len(rows),expected_cells=expected,
        reachability='PASS' if not issues and complete and all(diagnostics.get(row['job'],{}).get('reachability_pass') is True for row in rows) else 'NOT_ESTABLISHED',
        source_delta=config['source_delta'],archive_identity=archive,preflight=preflight,issues=issues,missing=missing,pending=pending,
        budget=budget,cells=rows,summary=summary,pairs=pairs,diagnostics=diagnostics,oracle_violations=oracle_violations,
        deterministic_conflicts=deterministic,pac_conflicts=pac,
        conclusion='Observed coverage and wall costs only. No timing-dominance, full-cost-model or external-regression repair claim.')
    if not write_outputs:return output
    write(root/'ANALYSIS.json',output)
    lines=['# Public recovery wiring comparison','',
        f"Raw validity: {output['validity']}; completeness: {output['completeness']}; intended execution: {output['reachability']}.",
        '', '| Arm | Complete | Requested coordinates published | Intended PAC/recovery executed | Charged cell wall s |',
        '| --- | ---: | ---: | ---: | ---: |']
    for arm,record in summary['arms'].items():
        lines.append(f"| {arm} | {record['complete']}/{record['planned_cells']} | {record['published']} | {record['reachable_cells']}/{record['planned_cells']} | {record['charged_wall_s']:.6f} |")
    lines += ['',f"Total phase charge including preparation/build/smoke: {budget['total_at_analysis_s']:.6f}/{config['total_ceiling_s']} seconds.",
        '', 'Every declared repeat, coordinate/whole-variable gain and loss, paired completed cost, exact oracle conflict and missing mechanism payload is retained in ANALYSIS.json.',
        '', output['conclusion']]
    if issues:lines += ['', 'Raw-evidence issues:', *('- '+str(value) for value in issues)]
    (root/'REPORT.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({key:output[key] for key in ('validity','completeness','recorded_cells','reachability')}),flush=True)
    return 0 if not issues and complete else 2



def correction_review(root,original_analysis_sha256):
    """Read-only, solver-free review of the already validated frozen full panel.

    The original oracle verdict is inherited and hash-bound, not recomputed.
    Serialized source identities, public raw cells, receipts and both diagnostic
    rules are independently checked. Original source roles are never relabeled.
    """
    root=Path(root).resolve()
    if (not isinstance(original_analysis_sha256,str)
            or re.fullmatch('[0-9a-f]{64}',original_analysis_sha256) is None
            or sha(root/'ANALYSIS.json')!=original_analysis_sha256):
        raise ValueError('Explicit original analysis SHA256 differs')
    before=preflight_manifest(root)
    if before.get('ANALYSIS.json')!=original_analysis_sha256:raise ValueError('Original analysis changed before review')
    reviewer=dict(git_head=git(REPO,'rev-parse','HEAD'),source_sha256=source_manifest(REPO),correction_note_sha256=sha(REPO/CORRECTION_NOTE))
    config,payload,tasks,inventory=load(root)
    original=json.loads((root/'ANALYSIS.json').read_text())
    if (config['stage']!='full' or config['protocol']['expected_cells']!=36
            or original.get('schema')!='PGM_QUERY_RECOVERY_WIRING_ANALYSIS_14'
            or original.get('validity')!='PASS' or original.get('completeness')!='COMPLETE'
            or original.get('recorded_cells')!=36 or original.get('expected_cells')!=36
            or original.get('reachability')!='NOT_ESTABLISHED'
            or any(original.get(key)!=[] for key in ('issues','missing','pending','oracle_violations','deterministic_conflicts','pac_conflicts'))):
        raise ValueError('Correction requires the preserved valid, complete full-panel nonpass')
    issues=[]
    archive=archived_identity(root,config,issues,correction_review=True)
    if original.get('archive_identity')!=archive or original.get('source_delta')!=config['source_delta']:
        issues.append('Original source identity differs')
    if original.get('preflight')!=check_preflight(root,config):issues.append('Original preflight identity differs')
    # This checks the exact serialized factor/domain/evidence identities only;
    # it does not evaluate the chain DP, core symmetry oracle, or any solver.
    for model in payload['models']:
        task=base._relocated(model,root)
        parsed=oracle._read_model(Path(task['model']));verified=oracle._verify(parsed)
        if (verified['chain_length']!=model['chain_length'] or parsed['cards']!=model['cards']
                or model['evidence_assignments']!=[]):issues.append('Serialized fixture contract differs:'+model['name'])
    events=base._events(root/'RECEIPTS.jsonl');receipts=checks.receipts(root/'RECEIPTS.jsonl')
    issues.extend(validation.validate_execution_order(inventory,events))
    starts=defaultdict(list);ends=defaultdict(list)
    for event in events:
        if event.get('kind')=='START':starts[event.get('job')].append(event)
    for receipt in receipts:ends[receipt.get('job')].append(receipt)
    names={job['job'] for job in inventory}
    if len(receipts)!=36 or set(ends)!=names or any(len(value)!=1 for value in ends.values()):
        issues.append('Terminal inventory differs')
    folders={path.name for path in (root/'runs').iterdir() if path.is_dir()}
    if folders!=names:issues.append('Cell directory inventory differs')
    originals={task['name']:task for task in tasks}
    old_cells=original.get('cells') or []
    issues.extend(inherited.check_job_inventory(config,inventory,old_cells))
    old_by_job={row['job']:row for row in old_cells}
    if set(original.get('diagnostics',{}))!=names:issues.append('Original diagnostic inventory differs')
    budget=budget_accounting(root,config,receipts,issues)
    if budget!=original.get('budget'):issues.append('Original charge accounting differs')
    reviewed=[]
    for job in inventory:
        name=job['job'];folder=root/'runs'/name
        try:
            original_task=originals[job['task']];task=base._relocated(original_task,root)
            row=json.loads((folder/'cell.json').read_text())
            if row!=old_by_job[name] or any(row.get(key)!=value for key,value in job.items()):
                raise ValueError('Original/stored cell differs')
            if len(starts[name])!=1 or len(ends[name])!=1:raise ValueError('Missing or duplicate START/terminal')
            receipt=ends[name][0];launch=json.loads((folder/'launch.json').read_text())
            issues.extend(name+':'+fault for fault in base.receipt_binding_faults(config,original_task,job,receipt,starts[name][0],launch))
            issues.extend(name+':'+fault for fault in execution_faults(row,receipt,job['arm']))
            validation.old.check_cell_artifacts(folder,row,issues)
            checked=base.read_cell(config,task,job,folder,receipt,row.get('identity_ok') is True)
            if checked!=row or not checked.get('output_valid') or not checked.get('contract_valid'):
                raise ValueError('Raw public cell reconstruction differs')
            raw=json.loads((folder/'result.json').read_text())
            prior=wiring_diagnostic(raw,task,job['arm'],allow_last_zero=False)
            if prior!=original['diagnostics'][name]:raise ValueError('Original diagnostic rule does not reproduce its saved result')
            revised=wiring_diagnostic(raw,task,job['arm'],verified_source=True)
            changed=prior!=revised
            if changed and (task['demand']!='last_interior' or prior['reachability_pass'] or not revised['reachability_pass']):
                raise ValueError('Change extends beyond the approved last-variable correction')
            reviewed.append(dict(job=name,arm=job['arm'],replicate=job['replicate'],chain_length=task['chain_length'],demand=task['demand'],
                original_reachability_pass=prior['reachability_pass'],corrected_reachability_pass=revised['reachability_pass'],
                correction_applied=changed,cell_sha256=sha(folder/'cell.json'),raw_sha256=sha(folder/'result.json'),
                original_diagnostic=prior,corrected_diagnostic=revised))
        except (OSError,ValueError,KeyError,TypeError,IndexError,AttributeError) as error:
            issues.append('Correction review failed:'+name+':'+type(error).__name__+':'+str(error))
    changed=[row for row in reviewed if row['correction_applied']]
    expected=Counter((length,arm,repeat) for length in (16,128) for arm in ARMS for repeat in (1,2,3))
    if Counter((row['chain_length'],row['arm'],row['replicate']) for row in changed)!=expected:
        issues.append('Expected exactly twelve prescribed last-variable corrections')
    if preflight_manifest(root)!=before:raise ValueError('Original evidence changed during review')
    if reviewer!=dict(git_head=git(REPO,'rev-parse','HEAD'),source_sha256=source_manifest(REPO),correction_note_sha256=sha(REPO/CORRECTION_NOTE)):
        raise ValueError('Correction reviewer source changed during review')
    if issues:raise ValueError('Correction review refused:'+json.dumps(issues,sort_keys=True))
    return dict(schema='PGM_QUERY_RECOVERY_GATE_CORRECTION_14',review_validity='PASS',
        original_verdict={key:original[key] for key in ('validity','completeness','reachability','recorded_cells','expected_cells')},
        corrected_reachability='PASS' if len(reviewed)==36 and all(row['corrected_reachability_pass'] for row in reviewed) else 'NOT_ESTABLISHED',
        corrected_cells=len(changed),reviewed_cells=len(reviewed),original_analysis_sha256=original_analysis_sha256,
        original_source_roots=config['roots'],original_archive_identity=archive,original_evidence_sha256=before,
        evidence_manifest_scope='All regular run files except .runner.lock and regenerable setup/native caches; archived executed native bytes are separately authenticated.',
        original_oracle_verdict=dict(oracle_violations=original['oracle_violations'],scope='Inherited from the hash-bound original full analysis; no oracle recomputation.'),
        reviewer=reviewer,
        cells=reviewed,issues=[],
        scope='Supplemental checker correction only. Original NOT_ESTABLISHED verdict and all frozen evidence remain unchanged. No new solver, oracle, timing, or performance result.')


def review_correction(args):
    root=args.run_dir.resolve();destination=args.review_dir.resolve()
    if destination==root or destination.is_relative_to(root) or root.is_relative_to(destination):
        raise ValueError('Correction output must be separate from the frozen evidence tree')
    if destination.exists() or args.review_dir.is_symlink():raise ValueError('Correction output must be a new directory')
    common.clean_tree(REPO)
    output=correction_review(root,args.original_analysis_sha256)
    destination.mkdir(parents=True,exist_ok=False)
    write(destination/'CORRECTION.json',output)
    lines=['# Supplemental recovery gate correction','',
        'Original intended-execution verdict: **'+output['original_verdict']['reachability']+'** (unchanged).',
        'Corrected checker verdict: **'+output['corrected_reachability']+'**.',
        '',str(output['corrected_cells'])+' of '+str(output['reviewed_cells'])+' cells use the verified last-variable zero-replay rule.',
        'The last variable has no later elimination, while its completed dense table still has two boundary rows and two target states.',
        '',output['scope'],
        '', 'The original source roots, Git-blob verification, complete evidence hash inventory, raw/cell digests, and original/corrected diagnostics are retained in CORRECTION.json.',
        'The original exact-oracle result is inherited from its explicitly pinned analysis. This review rechecks serialized fixture identities, public raw records, receipts and diagnostic semantics; it does not recompute the oracle.']
    (destination/'CORRECTION.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(review_validity=output['review_validity'],original_reachability=output['original_verdict']['reachability'],
                         corrected_reachability=output['corrected_reachability'],corrected_cells=output['corrected_cells'])),flush=True)
    return 0


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('setup','prepare','build-native','freeze','verify','run','analyze','review-correction'))
    parser.add_argument('--run-dir',type=Path,required=True)
    parser.add_argument('--baseline-root',type=Path);parser.add_argument('--baseline-commit')
    parser.add_argument('--candidate-root',type=Path);parser.add_argument('--candidate-commit')
    parser.add_argument('--stage',choices=('preflight','full'),default='full')
    parser.add_argument('--preflight-run',type=Path)
    parser.add_argument('--review-dir',type=Path);parser.add_argument('--original-analysis-sha256')
    parser.add_argument('--root-key');parser.add_argument('--prior-charge-ledger',action='append',default=[])
    args=parser.parse_args(argv);args.run_dir=args.run_dir.resolve()
    if args.action=='setup' and any(getattr(args,key) is None for key in ('baseline_root','baseline_commit','candidate_root','candidate_commit')):
        parser.error('setup requires both explicit source roots and full commits')
    if args.action=='review-correction':
        if args.review_dir is None or args.original_analysis_sha256 is None:
            parser.error('review-correction requires a new --review-dir and --original-analysis-sha256')
        # No lock creation or write in the immutable original run directory.
        return review_correction(args)
    # Child steps run inside the parent's existing directory lock and supervisor.
    if args.action=='prepare':return prepare(args)
    if args.action=='build-native':return base.build_native(args)
    with inherited.exclusive_run(args.run_dir):
        if args.action=='verify':
            config,_,_,_=load(args.run_dir);live_identity(config);return 0
        return globals()[args.action](args)

if __name__=='__main__':raise SystemExit(main())
