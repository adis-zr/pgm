"""Serial paired replay of a frozen input inventory; source arms are explicit.

No production policy changes, retries, outcome-based selection or budget changes.
The existing independently written output/contract readers are reused unchanged.
"""
import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time

from benchmarks.external import return_boundaries12 as boundary
from benchmarks.external import run_query_performance9 as reader

PGM = ('BASELINE', 'CANDIDATE')


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def save(path, value):
    temp = Path(str(path)+'.pending')
    temp.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')
    temp.replace(path)


def source(root):
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=root).decode().strip()
    if git('status', '--porcelain'):
        raise ValueError('source must be clean: '+str(root))
    return dict(path=str(root), commit=git('rev-parse', 'HEAD'), tree=git('rev-parse', 'HEAD^{tree}'))


def natives(path):
    return {str(p.relative_to(path)): sha(p) for p in sorted(path.rglob('*')) if p.is_file()}


def freeze(a):
    a.out.mkdir(exist_ok=False)
    prior = json.loads(a.inventory.read_text())
    tasks = []
    for cohort, inventory in prior['tasks_by_cohort'].items():
        for task in inventory:
            task = dict(task, cohort=cohort)
            for kind in ('model', 'evidence'):
                if sha(task[kind]) != task[kind+'_sha256']:
                    raise ValueError('input hash mismatch: '+task[kind])
            # The public API discovers evidence by the model sidecar name.
            # Checking a detached evidence pathname alone cannot bind its read.
            if sha(str(task['model']) + '.evid') != task['evidence_sha256']:
                raise ValueError('model sidecar evidence does not match the task')
            tasks.append(task)
    if a.tasks:
        names=set(a.tasks.split(','));tasks=[t for t in tasks if t['name'] in names]
        if {t['name'] for t in tasks}!=names:raise ValueError('unknown selected task')
    tasks.sort(key=lambda t: digest([t['cohort'], t['name'], t['model_sha256']]))
    roots = {arm: dict(source(root), cache=str(cache), natives=natives(cache))
             for arm, root, cache in [('BASELINE', a.baseline, a.baseline_cache),
                                      ('CANDIDATE', a.candidate, a.candidate_cache)]}
    baseline_identity=json.loads(a.baseline_identity.read_text())
    if roots['BASELINE']['commit'] != baseline_identity['instrumented_commit']:
        raise ValueError('baseline identity mismatch')
    if baseline_identity['actual_main']=='8effacbba4db06de5fc7314fec25067b2b32d274':
        patch=subprocess.check_output(['git','diff','--binary',baseline_identity['actual_main'],'HEAD'],cwd=a.baseline)
        if hashlib.sha256(patch).hexdigest()!=baseline_identity['patch_sha256']:
            raise ValueError('main receipt-only patch changed')
    roots['BASELINE']['logical_baseline']=baseline_identity

    qualification = json.loads(Path(prior['libdai_qualification_path']).read_text())
    if qualification.get('all_ok') is not True or qualification['binary_sha256'] != sha(prior['libdai_binary']):
        raise ValueError('unqualified libDAI binary')
    jobs = []
    for replicate in (1, 2):
        for index, task in enumerate(tasks):
            seed = int(digest(['pgm-flow17', task['model_sha256'], task['cohort'],
                               task.get('queries'), replicate])[:15], 16)
            arms = list(PGM if (index+replicate) % 2 else reversed(PGM))
            if a.comparators and replicate == 1:
                arms += ['LIBDAI_JT', 'LIBDAI_BP']
            for arm in arms:
                jobs.append(dict(id='%04d-%s-r%d' % (index, arm, replicate), task=index,
                                 arm=arm, seed=seed, replicate=replicate))
    config = dict(schema='pgm-flow22-benchmark/1', inventory=str(a.inventory),
        inventory_sha256=sha(a.inventory), roots=roots, tasks=tasks, jobs=jobs,
        runtime_python=sys.executable, python_sha256=sha(Path(sys.executable).resolve()),
        libdai_binary=prior['libdai_binary'], libdai_sha256=sha(prior['libdai_binary']),
        libdai_qualification=qualification, budget_s=20, epsilon='1/200', delta='1/1000000',
        memory_mib=3072, exposure='previously exposed regression inputs; no unseen-model or speed claim',
        protocol=dict(output_validation=prior['protocol']['output_validation'],
                      policy_versions={'BASELINE':a.baseline_version, 'CANDIDATE':'structural-portfolio-13'},
                      acceptance='no completion or original-coordinate losses; every >1.25x and >0.1s slow pair explained with a measured bound or named exception; exceptions cannot waive answer losses',
                      initial_named_exceptions=[],instrumentation=baseline_identity),
        supervisor=str(a.candidate/'benchmarks/external/strict_supervisor.py'),
        harness_sha256=sha(__file__),
        request_cap_sum_s=sum(tasks[j['task']].get('outer_seconds',20) for j in jobs))
    save(a.out/'FREEZE.json', config)
    print(json.dumps(dict(frozen=str(a.out), tasks=len(tasks), jobs=len(jobs),
                          request_cap_sum_s=config['request_cap_sum_s'])), flush=True)


def validate(config, task, job, folder, receipt):
    arm = job['arm']; outer = task.get('outer_seconds', 20)
    row = dict(job=job['id'], arm=arm, replicate=job['replicate'], seed=job['seed'],
        task=task['name'], cohort=task['cohort'], panel=task.get('panel'),
        wall_s=receipt['wall_s'], budget_s=outer, receipt_outcome=receipt['outcome'],
        returncode=receipt['returncode'], peak_rss_bytes=receipt['peak_tree_rss_bytes'])
    clean = (receipt['outcome']=='COMPLETED' and receipt['returncode']==0
        and receipt['wall_s']<=outer and receipt.get('cleanup_unresolved') is False
        and receipt.get('group_empty_at_receipt') is True
        and receipt.get('nested_groups_live_at_receipt')==0)
    try:
        if not clean:
            row.update(censored=True, published=0, output_valid=None, contract_valid=None,
                       all_queries_returned=False, contract_faults=[])
        elif arm in PGM:
            contract = dict(reader.checks.CONTRACTS['PGM_EXPERIMENTAL'], policy='automatic',
                policy_version=config['protocol']['policy_versions'][arm], epsilon=task.get('epsilon','1/200'),
                delta=task.get('delta','1/1000000'), mode=task.get('mode','auto'))
            view = dict(config, budget_s=outer, pgm_allowance_s=outer-.5)
            row.update(reader.prior.check_public_output(view, folder/'result.json', task, contract, receipt))
            raw = json.loads((folder/'result.json').read_text())
            faults = boundary.framework_faults(raw, task, job, config)+boundary.computation_faults(raw)
            if arm=='CANDIDATE' and raw.get('published',0):
                plan = raw.get('execution_plan') or {}
                if plan.get('schema')!='pgm.execution-plan/1' or plan.get('problem')!=(raw.get('query_problem') or {}).get('fingerprint'):
                    faults.append('missing or unbound executable request plan')
            row['contract_faults'] = sorted(set(row.get('contract_faults',[])+faults))
            row['contract_valid'] = row.get('contract_valid') is True and not faults
            row['execution_plan'] = raw.get('execution_plan')
            row['computation_plans'] = boundary.computation_records(raw)
            row['phase_timings'] = raw.get('phase_timings')
        else:
            row.update(reader.check_libdai_query(folder, task))
        truth = task.get('truth')
        if clean and truth:
            requested = reader.requested_coordinates(task)
            expected = {f'{v}:{s}':F(truth['rows'][f'{v}:{s}']) for v,s in requested}
            if arm in PGM:
                answers = json.loads((folder/'result.json').read_text())['answers']
                answered = {f"{r['variable']}:{r['state']}":r for r in answers if r.get('lo') is not None}
                errors = {k:float(abs(F(r['point'])-expected[k])) for k,r in answered.items()}
                row['oracle_interval_violations'] = sum(not F(r['lo'])<=expected[k]<=F(r['hi']) for k,r in answered.items())
            else:
                errors = {k:float(abs(F(str(x))-expected[k])) for k,x in row['requested_points'].items()}
            row['oracle_coordinates'] = len(errors)
            row['oracle_max_abs_error'] = max(errors.values(), default=0)
            row['oracle_errors_over_epsilon'] = sum(x>float(F(task.get('epsilon','1/200'))) for x in errors.values())
    except (OSError, ValueError, KeyError, TypeError, StopIteration) as error:
        row.update(output_valid=False, contract_valid=False, all_queries_returned=False,
                   validation_error=repr(error))
    row['complete'] = bool(clean and row.get('output_valid') and row.get('contract_valid') and row.get('all_queries_returned'))
    row['certified_complete'] = row['complete'] and arm in PGM
    row['converged_complete'] = row['complete'] and (arm!='LIBDAI_BP' or bool(row.get('converged')))
    row['artifact_sha256'] = {p.name:sha(p) for p in folder.iterdir() if p.is_file()}
    return row


def run(a):
    config = json.loads((a.out/'FREEZE.json').read_text())
    if sha(__file__) != config['harness_sha256']:
        raise ValueError('harness changed after freeze')
    for root in config['roots'].values():
        if source(Path(root['path'])) != {k:root[k] for k in ('path','commit','tree')} or natives(Path(root['cache'])) != root['natives']:
            raise ValueError('source or native identity changed')
    if sha(config['libdai_binary']) != config['libdai_sha256']:
        raise ValueError('libDAI changed')
    ledger = a.out/'CELLS.jsonl'
    if ledger.exists():
        raise ValueError('campaign already started; no resume/retries')
    ledger.touch()
    for index, job in enumerate(config['jobs']):
        task = config['tasks'][job['task']]; arm = job['arm']
        for kind in ('model','evidence'):
            if sha(task[kind]) != task[kind+'_sha256']:
                raise ValueError('input changed')
        folder = a.out/'cells'/job['id']; folder.mkdir(parents=True)
        root = config['roots'][arm if arm in PGM else 'CANDIDATE']
        env = dict(os.environ, PYTHONPATH=root['path']+'/src:'+root['path'], PGM_NATIVE_CACHE=root['cache'])
        command = reader.command(config, task, 'MAIN_AUTOMATIC' if arm in PGM else arm,
                                 job['replicate'], folder, seed=job['seed'])
        receipts = folder/'RECEIPTS.jsonl'
        sup = [sys.executable, config['supervisor'], '--ledger', str(receipts), '--scope','flow22-cell',
               '--job',job['id'],'--timeout',str(task.get('outer_seconds',20)), '--mem-gib','3',
               '--interval','.01','--cwd',root['path'],'--stdout',str(folder/'stdout.log'),
               '--stderr',str(folder/'stderr.log'),'--',*command]
        save(folder/'launch.json', dict(command=command, supervisor=sup, job=job, source=root['commit']))
        with (folder/'supervisor.log').open('w') as log:
            subprocess.run(sup, cwd=root['path'], env=env, stdout=log, stderr=log)
        records = [json.loads(x) for x in receipts.read_text().splitlines()]
        receipt = [r for r in records if r.get('kind')=='RECEIPT'][-1]
        row = validate(config, task, job, folder, receipt)
        with ledger.open('a') as stream:
            stream.write(json.dumps(row, allow_nan=False)+'\n'); stream.flush(); os.fsync(stream.fileno())
        print(json.dumps(dict(done=index+1,total=len(config['jobs']),task=task['name'],arm=arm,
                              complete=row['complete'],wall_s=row['wall_s'],faults=row.get('contract_faults'),
                              error=row.get('validation_error'))), flush=True)
    for root in config['roots'].values():
        if source(Path(root['path'])) != {k:root[k] for k in ('path','commit','tree')} or natives(Path(root['cache'])) != root['natives']:
            raise ValueError('source or cache changed during campaign')
    save(a.out/'COMPLETE.json',dict(cells=len(config['jobs']),identity_verified=True))
    analyze(a)


def analyze(a):
    config=json.loads((a.out/'FREEZE.json').read_text())
    rows=[json.loads(x) for x in (a.out/'CELLS.jsonl').read_text().splitlines()]
    groups={}
    for cohort in sorted({r['cohort'] for r in rows}):
        for arm in sorted({r['arm'] for r in rows}):
            selected=[r for r in rows if r['cohort']==cohort and r['arm']==arm]
            groups[cohort+'/'+arm]=dict(cells=len(selected),complete=sum(r['complete'] for r in selected),
                certified_complete=sum(r['certified_complete'] for r in selected),
                converged_complete=sum(r['converged_complete'] for r in selected),
                wall_s=sum(r['wall_s'] for r in selected),
                contract_fault_cells=sum(r.get('contract_valid') is False for r in selected),
                oracle_coordinates=sum(r.get('oracle_coordinates',0) for r in selected),
                oracle_interval_violations=sum(r.get('oracle_interval_violations',0) for r in selected),
                oracle_errors_over_epsilon=sum(r.get('oracle_errors_over_epsilon',0) for r in selected),
                oracle_max_abs_error=max((r.get('oracle_max_abs_error',0) for r in selected),default=0))
    indexed={(r['cohort'],r['task'],r['replicate'],r['arm']):r for r in rows}
    gains=[]; losses=[]; ratios=[]
    for key, baseline in indexed.items():
        if key[-1]!='BASELINE': continue
        candidate=indexed.get((*key[:3],'CANDIDATE'))
        if candidate is None:continue
        if candidate['complete'] and not baseline['complete']:gains.append(key[:3])
        if baseline['complete'] and not candidate['complete']:losses.append(key[:3])
        if candidate['complete'] and baseline['complete']:
            ratios.append(candidate['wall_s']/baseline['wall_s'])
    summary=dict(expected_cells=len(config['jobs']),recorded_cells=len(rows),groups=groups,
        paired_gains=gains,paired_losses=losses,common_complete_pairs=len(ratios),
        median_candidate_baseline_wall_ratio=statistics.median(ratios) if ratios else None,
        faults=[{k:r.get(k) for k in ('job','task','contract_faults','validation_error')}
                for r in rows if r.get('contract_valid') is False])
    save(a.out/'SUMMARY.json',summary)
    print(json.dumps(summary),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['freeze','run','analyze'])
    p.add_argument('--out',type=Path,required=True)
    for name in ('inventory','baseline','candidate','baseline-cache','candidate-cache'):
        p.add_argument('--'+name,type=Path)
    p.add_argument('--comparators',action='store_true')
    p.add_argument('--tasks')
    p.add_argument('--baseline-identity',type=Path)
    p.add_argument('--baseline-version',default='structural-portfolio-8')
    args=p.parse_args(); globals()[args.action](args)
