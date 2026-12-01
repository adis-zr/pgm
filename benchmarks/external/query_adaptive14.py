#!/usr/bin/env python3
"""Explicit round14 diagnosis/external/dense experiment identities and control.

Frozen round13 modules supply readers and mathematical validators only. This
module owns its arm/source routing, inventory, schedule, accounting and replay;
no inherited module constants are mutated and no fourth PGM arm is relabelled.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import sys
import time

if __package__:
    from . import return_boundaries12 as r12
    from . import query_properties13_dense as dense13
else:
    import return_boundaries12 as r12
    import query_properties13_dense as dense13

inherited, validation, common, checks = r12.inherited, r12.validation, r12.common, r12.checks
sha, atomic_json, git = inherited.sha, inherited.atomic_json, inherited.git
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PROTOCOL_NOTE = REPO / 'documentation/query-adaptive14/PROTOCOL.md'
BASELINE = '8effacbba4db06de5fc7314fec25067b2b32d274'
HELD = 'd1d6520aff5a3a7e59e799f3e0c7734f784df814'
ROUND13 = 'f734fed6c83eb62895994a0793c544cf8d7c70c8'
PGM_ARMS = ('MAIN_AUTOMATIC', 'HELD_AUTOMATIC', 'ROUND13_AUTOMATIC', 'PGM_AUTOMATIC')
COMPARATORS = ('LIBDAI_JT', 'LIBDAI_BP')
ROOT_KEYS = dict(zip(PGM_ARMS, ('baseline', 'held', 'round13', 'candidate')))
COHORTS = ('all_marginal', 'query')
DIAGNOSIS = (
    ('all_marginal', 'BN_12'), ('query', 'CSP_12--single2'),
    ('query', 'Pedigree_13--single2'), ('query', 'DBN_16--single8_deterministic'),
    ('query', 'ObjectDetection_56--small8'), ('query', 'fs-07--all8'),
    ('query', '1jer--all8'), ('all_marginal', 'ObjectDetection_30'),
    ('query', 'generic_n32_c4_clique_half_single'), ('query', 'generic_n32_c4_clique_two_single'),
)
HARNESS_NAMES = tuple(sorted(set(r12.HARNESS_NAMES) |
    {Path(name).name for name in dense13.EXTRA_SOURCES if name.startswith('benchmarks/external/')} |
    {'query_adaptive14.py', 'query_adaptive14_analysis.py'}))


def protocol(panel):
    if panel not in ('stage_a', 'external', 'dense'):
        raise ValueError('Unknown round14 panel')
    pgm = list(PGM_ARMS if panel == 'external' else PGM_ARMS[2:])
    comparators = [] if panel == 'stage_a' else list(COMPARATORS)
    return dict(schema='PGM_QUERY_ADAPTIVE_PLAN_14', panel=panel,
        pgm_arms=pgm, arms=pgm + comparators, comparators=comparators,
        replicates=[1, 2, 3] if panel == 'stage_a' else [1, 2],
        comparator_replicates=[] if panel == 'stage_a' else [1],
        comparisons={name: arm for name, arm in (
            ('candidate_vs_main', 'MAIN_AUTOMATIC'), ('candidate_vs_held', 'HELD_AUTOMATIC'),
            ('candidate_vs_round13', 'ROUND13_AUTOMATIC')) if arm in pgm},
        expected_cells={'stage_a': 60, 'external': 1210, 'dense': 288}[panel],
        total_ceiling_s={'stage_a': 1800, 'external': 12000, 'dense': 6000}[panel],
        expected_roots=['baseline', 'held', 'round13', 'candidate', 'harness'] if panel == 'external' else ['round13', 'candidate', 'harness'],
        cohorts={'stage_a': dict(all_marginal=2, query=8), 'external': dict(all_marginal=61, query=60),
                 'dense': dict(all_marginal=24, query=24)}[panel],
        memory_mib=3072, epsilon='1/200', delta='1/1000000', per_cell_cleanup_reserve_s=2,
        policy_versions={arm: 'structural-portfolio-9' if arm == 'PGM_AUTOMATIC' else 'structural-portfolio-8' for arm in pgm},
        output_validation=dict(claimed_publication_timestamps='finite_within_cli_and_recorded_api_budgets',
            late_empty_deadline_refusal='typed_nonanswer_with_clean_outer_completion',
            nonzero_exit_comparator='censored_nonanswer', resource_killed_comparator='censored_nonanswer'),
        exposure='Previously exposed round13 regression data; no untouched holdout or population claim.',
        ordering='Fixed hash-ordered tasks; diagnostic adjacent pairs alternate with task/repeat; final PGM hash blocks reverse on repeat2.',
        statistical_decision=None, speed_claim=False)


def root_key(config, arm):
    plan = config['protocol']
    if arm not in plan['arms']:
        raise ValueError('Arm absent from frozen round14 panel: ' + arm)
    if arm in ROOT_KEYS:
        return ROOT_KEYS[arm]
    if arm in COMPARATORS:
        return 'baseline' if plan['panel'] == 'external' else 'round13'
    raise ValueError('Unknown arm: ' + arm)


def build_jobs(tasks_by_cohort, panel):
    plan = protocol(panel)
    if set(tasks_by_cohort) != set(COHORTS):
        raise ValueError('Expected all-marginal and query cohorts')
    ordered = []
    for cohort in COHORTS:
        values = tasks_by_cohort[cohort]
        if len({task['name'] for task in values}) != len(values):
            raise ValueError('Duplicate task')
        ordered.extend((cohort, task) for task in values)
    ordered.sort(key=lambda value: inherited.digest(['query-adaptive14-task-v1', panel, value[0], inherited.input_binding(value[1])]))
    jobs = []
    for repeat in plan['replicates']:
        for task_index, (cohort, task) in enumerate(ordered):
            if panel == 'stage_a':
                arms = list(plan['pgm_arms'])
                if (task_index + repeat) % 2:
                    arms.reverse()
            else:
                arms = sorted(plan['pgm_arms'], key=lambda arm: inherited.digest(
                    ['query-adaptive14-block-v1', panel, cohort, inherited.input_binding(task), arm]))
                if repeat == 2:
                    arms.reverse()
            pair = cohort + '--' + task['name'] + '--r' + str(repeat)
            if repeat in plan['comparator_replicates']:
                arms += sorted(plan['comparators'], key=lambda arm: inherited.digest(['query-adaptive14-comparator', pair, arm]))
            seed = (int(inherited.digest(['dense13-seed', task['model_sha256'], task['evidence_sha256'], task['query_sha256'], repeat])[:16], 16) & ((1 << 63) - 1)
                    if task.get('panel') in dense13.PANELS else inherited.derived_seed(task, cohort, repeat))
            for position, arm in enumerate(arms):
                jobs.append(dict(job=inherited.job_name(task, arm, repeat, cohort), phase=panel, cohort=cohort,
                    task=task['name'], arm=arm, replicate=repeat, seed=seed,
                    pair_id=pair, pair_position=position, schedule_index=len(jobs)))
    if len({job['job'] for job in jobs}) != len(jobs):
        raise ValueError('Duplicate job identity')
    return jobs


def cell_contract(config, task, arm):
    root_key(config, arm)
    if arm not in PGM_ARMS:
        return None
    result = dict(checks.CONTRACTS['PGM_EXPERIMENTAL'])
    result.update(policy='automatic', policy_version=config['protocol']['policy_versions'][arm],
        epsilon=task.get('epsilon', config['epsilon']), delta=task.get('delta', config['delta']), mode=task.get('mode', 'auto'))
    return result


def projection_diagnostic(raw, requested_coordinates):
    records = []
    for index, attempt in enumerate(raw.get('attempts') or []):
        if isinstance(attempt, dict) and 'worker_publication_projection' in attempt:
            records.append(dict(index=index, accepted=attempt.get('accepted'),
                                worker_publication_projection=attempt['worker_publication_projection']))
    return dict(requested_coordinate_count=len({tuple(value) for value in requested_coordinates}),
        raw_published=raw.get('published'), attempt_projections=records,
        count_deficit_is_not_unique_coordinate_loss=True, erasure_inferred_from_counts=False,
        count_meanings='validated inventory/publications precede projection; emitted inventory/publications are worker transport. Public requested rows and original risk family have separate meanings. Missing payloads remain unknown.')


def source_manifest(root):
    root = Path(root)
    result = r12.source_manifest(root)
    for name in HARNESS_NAMES:
        path = root / 'benchmarks/external' / name
        if path.is_file():
            result[str(path.relative_to(root))] = sha(path)
    for name in ('documentation/query-adaptive14/PROTOCOL.md', *dense13.EXTRA_SOURCES,
                 'research/campaigns/hp/hp_gen.py'):
        if (root / name).is_file():
            result[name] = sha(root / name)
    return dict(sorted(result.items()))


def command(config, task, arm, replicate, folder, seed=None, job=None):
    root_key(config, arm)
    # The public automatic CLI is identical across PGM roles; source selection
    # is explicit in root_key/environment and is never changed in the raw job.
    return inherited.command(config, task, 'MAIN_AUTOMATIC' if arm in PGM_ARMS else arm,
                             replicate, folder, seed=seed, job=job)


def launch_supervisor(config, task, job, folder, ledger, scope):
    key = root_key(config, job['arm'])
    cmd = command(config, task, job['arm'], job['replicate'], folder, job=job)
    env = inherited.environment(config, key)
    harness = Path(config['roots']['harness']['path'])
    supervisor = [config['runtime_python'], str(harness / 'benchmarks/external/strict_supervisor.py'),
        '--ledger', str(ledger), '--scope', scope, '--job', job['job'],
        '--timeout', str(task.get('outer_seconds', config.get('budget_s', 20))), '--mem-gib', '3',
        '--interval', '.01', '--cwd', config['roots'][key]['path'], '--stdout', str(folder / 'stdout.log'),
        '--stderr', str(folder / 'stderr.log'), '--env', 'PYTHONPATH=' + env['PYTHONPATH'],
        '--env', 'PGM_NATIVE_CACHE=' + env['PGM_NATIVE_CACHE'], '--', *cmd]
    return cmd, supervisor


def supervised(config, task, arm, replicate, folder, ledger, scope, job):
    if arm != job['arm'] or replicate != job['replicate']:
        raise ValueError('Supervised job binding differs')
    env = inherited.environment(config, root_key(config, arm))
    cmd, supervisor = launch_supervisor(config, task, job, folder, ledger, scope)
    atomic_json(folder / 'launch.json', dict(command=cmd, supervisor=supervisor, task=task, arm=arm,
        replicate=replicate, job=job, launched_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        identity_before_ok=True, environment={key: env[key] for key in ('PYTHONPATH', 'PGM_NATIVE_CACHE',
            'CC', 'CXX', 'PYTHONHASHSEED', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS')}))
    with (folder / 'supervisor.log').open('xb') as stream:
        subprocess.run(supervisor, cwd=config['roots']['harness']['path'],
            env=inherited.environment(config, 'harness'), stdout=stream, stderr=stream, check=False)


framework_faults = r12.framework_faults
computation_faults = r12.computation_faults
computation_records = r12.computation_records
return_diagnostic = r12.return_diagnostic


def read_cell(config, task, job, folder, receipt, identity_ok):
    arm, replicate = job['arm'], job['replicate']
    outer = task.get('outer_seconds', config['budget_s'])
    row = dict(job, model_sha256=task['model_sha256'], evidence_sha256=task['evidence_sha256'],
        query_sha256=task.get('query_sha256'), split='exposed_regression', wall_s=receipt['wall_s'],
        budget_s=outer, receipt_outcome=receipt['outcome'], returncode=receipt['returncode'],
        peak_rss_bytes=receipt['peak_tree_rss_bytes'], receipt_jid=receipt['jid'],
        identity_before_ok=False, identity_after_ok=identity_ok, identity_ok=False)
    try:
        launch = json.loads((folder/'launch.json').read_text())
        original = config.get('setup_task', task) if job['cohort'] == 'setup' else next((t for t in config.get('tasks_by_cohort', {}).get(job['cohort'], []) if t['name'] == job['task']), task)
        cmd = launch['command']
        original_folder = Path(cmd[cmd.index('--output')+1]).parent if arm in PGM_ARMS else Path(cmd[3]).parent
        if launch.get('job') != job or launch.get('task') != original or launch.get('arm') != arm or launch.get('replicate') != replicate:
            raise ValueError('Frozen launch binding mismatch')
        if receipt.get('job') != job['job'] or cmd != command(config, original, arm, replicate, original_folder, job=job):
            raise ValueError('Frozen command/receipt mismatch')
        rootkey = root_key(config, arm)
        expected_env = inherited.environment(config, rootkey)
        fields = ('PYTHONPATH', 'PGM_NATIVE_CACHE', 'CC', 'CXX', 'PYTHONHASHSEED', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS')
        if launch.get('environment') != {key: expected_env[key] for key in fields}:
            raise ValueError('Frozen launch environment mismatch')
        ledger = (original_folder.parent if job['cohort'] == 'setup' else original_folder.parent.parent)/'RECEIPTS.jsonl'
        scope = 'query_adaptive14_'+job['cohort']
        _, expected_supervisor = launch_supervisor(config, original, job, original_folder, ledger, scope)
        if launch.get('supervisor') != expected_supervisor:
            raise ValueError('Frozen supervisor mismatch')
        row['identity_before_ok'] = launch.get('identity_before_ok') is True
        row['identity_ok'] = bool(identity_ok and row['identity_before_ok'])
        if inherited.prior.censored_comparator(config, arm, receipt) or inherited.censored_runtime_failure(config, arm, receipt):
            row.update(inherited.prior.censored_fields(receipt))
        elif arm in PGM_ARMS and receipt.get('outcome') in {'TIMEOUT_KILL', 'MEMORY_KILL'}:
            # The external supervisor killed this attempt; no partial output is an accepted result.
            row.update(output_valid=True, contract_valid=True, all_queries_returned=False,
                published=0, published_rows={}, K=len(inherited.requested_coordinates(task)),
                resource_nonanswer=True, guarantee='NONE')
        else:
            view = dict(config, budget_s=outer, pgm_allowance_s=outer-.5)
            row.update(inherited.prior.check_public_output(view, folder/'result.json', task, cell_contract(config, task, arm), receipt)
                       if arm in PGM_ARMS else inherited.check_libdai_query(folder, task))
            if arm in PGM_ARMS:
                raw = json.loads((folder/'result.json').read_text())
                framework = framework_faults(raw, task, job, config)+computation_faults(raw)
                programs=computation_records(raw)
                row['computation_records']=programs
                row['return_diagnostic'] = return_diagnostic(raw, row.get('published', 0))
                row['publication_projection_audit'] = projection_diagnostic(raw, inherited.requested_coordinates(task))
                row.update(framework_faults=framework, framework_valid=not framework,
                    framework_entry_refusal=raw.get('query_problem') is None)
                if framework:
                    row['contract_valid'] = False
                    row['contract_faults'] = list(row.get('contract_faults') or [])+framework
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as error:
        row.update(output_valid=False, contract_valid=False, all_queries_returned=False, validation_error=repr(error))
    row['complete_within_contract'] = bool(row['identity_ok'] and row.get('output_valid') and row.get('contract_valid')
        and row.get('all_queries_returned') and receipt['outcome'] == 'COMPLETED' and receipt['returncode'] == 0
        and receipt['wall_s'] <= outer and receipt.get('cleanup_unresolved') is False
        and receipt.get('group_empty_at_receipt') is True and receipt.get('nested_groups_live_at_receipt') == 0)
    row['converged_within_contract'] = row['complete_within_contract'] and (arm != 'LIBDAI_BP' or bool(row.get('converged')))
    row['artifact_sha256'] = {name: sha(folder/name) for name in ('launch.json', 'result.json', 'output.MAR',
        'side.json', 'stdout.log', 'stderr.log', 'supervisor.log') if (folder/name).is_file()}
    return row


def receipt_binding_faults(config, original_task, job, receipt, start, launch):
    faults = []
    outer = original_task.get('outer_seconds', config['budget_s'])
    scope = 'query_adaptive14_'+job['cohort']
    cwd = config['roots'][root_key(config, job['arm'])]['path']
    for record in (receipt, start):
        if record.get('job') != job['job'] or record.get('scope') != scope or record.get('timeout_s') != outer or record.get('mem_cap_gib') != 3:
            faults.append('receipt/start contract binding')
    if start.get('cmd') != launch.get('command') or start.get('cwd') != cwd or start.get('jid') != receipt.get('jid'):
        faults.append('start launch binding')
    return faults


def validate_config_declaration(config):
    plan = protocol(config['panel'])
    if config['protocol'] != plan or set(config['roots']) != set(plan['expected_roots']):
        raise RuntimeError('Frozen role/phase declaration changed')
    expected = dict(budget_s=20, pgm_allowance_s=19.5, memory_mib=3072, epsilon=plan['epsilon'],
                    delta=plan['delta'], total_ceiling_s=plan['total_ceiling_s'])
    if any(config.get(key) != value for key, value in expected.items()):
        raise RuntimeError('Frozen resource/confidence contract changed')
    for key, commit in (('baseline', BASELINE), ('held', HELD), ('round13', ROUND13)):
        if key in config['roots'] and config['roots'][key].get('commit') != commit:
            raise RuntimeError('Frozen reference source changed: ' + key)


def verify_identity(config):
    validate_config_declaration(config)
    for key, root in config['roots'].items():
        common.clean_tree(root['path'])
        if git(root['path'], 'rev-parse', 'HEAD') != root['commit'] or source_manifest(root['path']) != root['sources']:
            raise RuntimeError('Source identity changed: ' + key)
        for path, digest in root['natives'].items():
            if sha(path) != digest:
                raise RuntimeError('Native changed: ' + path)
    for name, digest in config['harness_files'].items():
        if sha(HERE / name) != digest:
            raise RuntimeError('Harness changed: ' + name)
    for name, digest in config['normative_documents'].items():
        if sha(REPO / name) != digest:
            raise RuntimeError('Normative source changed: ' + name)
    for name, digest in config['input_manifests'].items():
        if sha(HERE / name) != digest:
            raise RuntimeError('Input manifest changed: ' + name)
    for name, digest in (('runtime_python', 'python_sha256'), ('libdai_binary', 'libdai_sha256'),
                         ('libdai_qualification_path', 'libdai_qualification_sha256')):
        if sha(config[name]) != config[digest]:
            raise RuntimeError('Runtime artifact changed: ' + name)
    for name in ('CC', 'CXX'):
        if sha(config['compilers'][name]) != config['compilers'][name + '_sha256']:
            raise RuntimeError('Compiler changed')


def config_from_args(args):
    plan = protocol(args.panel)
    candidates = dict(baseline=args.baseline_root, held=args.held_root, round13=args.round13_root,
                      candidate=args.candidate_root, harness=str(REPO))
    roots = {}
    if not isinstance(args.candidate_commit, str) or len(args.candidate_commit) != 40 or any(c not in '0123456789abcdef' for c in args.candidate_commit):
        raise ValueError('A full candidate Git commit is required')
    expected = dict(baseline=BASELINE, held=HELD, round13=ROUND13, candidate=args.candidate_commit)
    for key in plan['expected_roots']:
        if not candidates[key]:
            raise ValueError('Missing source root: ' + key)
        path = Path(candidates[key]).resolve()
        common.clean_tree(path)
        commit = git(path, 'rev-parse', 'HEAD')
        if key in expected and commit != expected[key]:
            raise RuntimeError('Unexpected source commit: ' + key)
        roots[key] = dict(path=str(path), commit=commit, sources=source_manifest(path),
                          native_cache=str(args.run_dir / 'setup/native' / key), natives={})
    git(roots['candidate']['path'], 'merge-base', '--is-ancestor', ROUND13, args.candidate_commit)
    binary, qualification = Path(args.libdai).resolve(), Path(args.qualification).resolve()
    qualified = json.loads(qualification.read_text())
    if qualified.get('all_ok') is not True or qualified.get('binary_sha256') != sha(binary):
        raise RuntimeError('libDAI qualification does not bind the executable')
    return dict(schema='PGM_QUERY_ADAPTIVE_14', panel=args.panel, protocol=plan, roots=roots, run_directory=str(args.run_dir),
        runtime_python=str(Path(sys.executable).absolute()), python_sha256=sha(Path(sys.executable).resolve()),
        compilers=checks.resolve_compilers(), libdai_binary=str(binary), libdai_sha256=sha(binary),
        libdai_qualification_path=str(qualification), libdai_qualification_sha256=sha(qualification),
        budget_s=20, pgm_allowance_s=19.5, memory_mib=3072, epsilon=plan['epsilon'], delta=plan['delta'],
        total_ceiling_s=plan['total_ceiling_s'], parent_evidence_root=str(Path(args.round13_evidence_root).resolve()),
        harness_files={name: sha(HERE / name) for name in HARNESS_NAMES},
        input_manifests={name: sha(HERE / name) for name in common.MANIFEST_NAMES},
        normative_documents={str(PROTOCOL_NOTE.relative_to(REPO)): sha(PROTOCOL_NOTE)},
        charge_scope='This named panel phase only; aggregate and other named-phase admissions remain separately recorded.',
        prior_charge_ledgers=[str(Path(name).resolve()) for name in args.prior_charge_ledger])


def _safe_relative(value):
    return validation._safe_relative(value)


def _copy_bytes(source, target, expected):
    source, target = Path(source), Path(target)
    if source.is_symlink() or not source.is_file() or sha(source) != expected:
        raise RuntimeError('Input source changed: ' + str(source))
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if target.is_symlink() or sha(target) != expected:
            raise RuntimeError('Conflicting copied input: ' + str(target))
    else:
        with source.open('rb') as before, target.open('xb') as after:
            shutil.copyfileobj(before, after, 1 << 20)
    if sha(source) != expected or sha(target) != expected:
        raise RuntimeError('Input changed during exclusive copy')


def _relocated(task, root):
    result = dict(task)
    for name in ('model', 'evidence'):
        relative = task[name + '_relative']
        if not _safe_relative(relative):
            raise ValueError('Unsafe frozen input path')
        path = (Path(root) / relative).resolve()
        if not path.is_relative_to(Path(root).resolve()):
            raise ValueError('Escaping frozen input path')
        result[name] = str(path)
    return result


def _copy_task(task, root, group):
    result = dict(task)
    base = task['model_sha256'][:16] + '_' + Path(task['model']).name
    model_relative = 'inputs/' + group + '/' + base
    evidence_relative = model_relative + '.evid'
    for name, relative in (('model', model_relative), ('evidence', evidence_relative)):
        _copy_bytes(task[name], root / relative, task[name + '_sha256'])
        result[name + '_relative'] = relative
        result[name] = str(root / relative)
    result['exposure_status'] = 'exposed_round13_regression'
    return result


def prepare(args):
    """Copy and authenticate existing data under supervision; never regenerate."""
    root = args.run_dir
    config = json.loads((root / 'setup/STATE.json').read_text())
    parent = Path(config['parent_evidence_root'])
    provenance = root / 'provenance'
    provenance.mkdir()
    parent_files = {}
    for name in ('regression-final/FREEZE.json', 'dense/FREEZE.json', 'dense/INPUTS.json'):
        source = parent / name
        relative = 'provenance/' + name.replace('/', '__')
        digest = sha(source)
        _copy_bytes(source, root / relative, digest)
        parent_files[relative] = digest
    external = json.loads((parent / 'regression-final/FREEZE.json').read_text())
    dense_frozen = json.loads((parent / 'dense/FREEZE.json').read_text())
    dense_inputs = json.loads((parent / 'dense/INPUTS.json').read_text())
    if (external.get('schema') != 'PGM_RETURN_BOUNDARIES_12'
            or dense_frozen.get('schema') != 'PGM_QUERY_PROPERTIES_DENSE_13'
            or any(value['roots']['candidate']['commit'] != ROUND13 for value in (external, dense_frozen))):
        raise RuntimeError('Unexpected round13 input provenance')
    if sha(parent / 'dense/INPUTS.json') != dense_frozen['inputs_sha256']:
        raise RuntimeError('Parent dense inputs differ from its frozen hash')
    old_dense_models = dense_inputs['models']
    if Counter(model['panel'] for model in old_dense_models) != dense13.PANELS:
        raise RuntimeError('Dense property-panel inventory changed')
    dense_models = []
    for model in old_dense_models if config['panel'] != 'external' else []:
        live = dense13.relocated(model, parent / 'dense')
        parsed = dense13.read_model(live['model'])
        if parsed['cards'] != model['cards'] or sorted(map(list, parsed['evidence'].items())) != model['evidence_assignments']:
            raise RuntimeError('Dense domains/evidence changed: ' + model['name'])
        if dense13.properties(parsed) != model['properties']:
            raise RuntimeError('Dense property source changed: ' + model['name'])
        if model['panel'] != 'generic' and dense13.exact_truth(parsed) != model['truth']:
            raise RuntimeError('Dense exact oracle changed: ' + model['name'])
        if model['panel'] == 'generic' and model.get('truth') is not None:
            raise RuntimeError('Unexpected generic exact target')
        dense_models.append(_copy_task(live, root, 'dense'))
    dense_tasks = dense13.tasks_from_models(dense_models)
    for values in dense_tasks.values():
        for task in values:
            task['exposure_status'] = 'exposed_round13_regression'
    if config['panel'] != 'external':
        for cohort in COHORTS:
            originals = {task['name']: task for task in dense_frozen['tasks_by_cohort'][cohort]}
            if {task['name'] for task in dense_tasks[cohort]} != set(originals):
                raise RuntimeError('Dense question inventory changed')
            for task in dense_tasks[cohort]:
                if semantic_task(task) != semantic_task(originals[task['name']]):
                    raise RuntimeError('Dense question semantics changed: ' + task['name'])
    external_tasks = external['tasks_by_cohort']
    if {key: len(value) for key, value in external_tasks.items()} != dict(all_marginal=61, query=60):
        raise RuntimeError('External parent task inventory differs')
    tasks = {key: [] for key in COHORTS}
    for cohort in COHORTS:
        candidates = external_tasks[cohort] if config['panel'] == 'external' else dense_tasks[cohort]
        if config['panel'] == 'stage_a':
            candidates = external_tasks[cohort] + dense_tasks[cohort]
            candidates = [task for task in candidates if (cohort, task['name']) in DIAGNOSIS]
        for task in candidates:
            if 'inputs/dense/' in task.get('model_relative', ''):
                current = dict(task)
            else:
                current = _copy_task(task, root, 'external')
            inherited.verify_input(current)
            tasks[cohort].append(current)
    if {key: len(value) for key, value in tasks.items()} != config['protocol']['cohorts']:
        raise RuntimeError('Prepared task inventory differs from phase declaration')
    if config['panel'] == 'stage_a' and {(cohort, t['name']) for cohort, ts in tasks.items() for t in ts} != set(DIAGNOSIS):
        raise RuntimeError('Diagnostic task selection differs')
    atomic_json(root / 'INPUTS.json', dict(schema='PGM_QUERY_ADAPTIVE_INPUTS_14', panel=config['panel'],
        tasks_by_cohort=tasks, dense_models=dense_models if config['panel'] != 'external' else [],
        parent_files=parent_files, exposure='exposed_round13_regression'))
    return 0


def source_objects(frozen, issues, repo=None):
    """Authenticate every source root from Git blobs, including the detached harness."""
    repo = Path(repo or REPO).resolve()
    records = {}
    if set(frozen.get('roots', {})) != set(protocol(frozen['panel'])['expected_roots']):
        issues.append('Frozen round14 source role inventory differs')
    for key, root in sorted(frozen.get('roots', {}).items()):
        before = len(issues)
        commit, sources = root.get('commit'), root.get('sources')
        checked = 0
        if not isinstance(commit, str) or len(commit) != 40 or any(c not in '0123456789abcdef' for c in commit):
            issues.append('Invalid frozen source commit:' + key)
            records[key] = dict(status='FAIL', checked_files=0)
            continue
        if not isinstance(sources, dict) or not sources:
            issues.append('Missing frozen source closure:' + key)
            records[key] = dict(status='FAIL', checked_files=0)
            continue
        paths = []
        for relative, digest in sorted(sources.items()):
            if not _safe_relative(relative) or not isinstance(digest, str) or len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
                issues.append('Invalid frozen source binding:' + key + ':' + str(relative))
            else:
                paths.append(relative)
        try:
            request = ''.join(commit + ':' + relative + '\n' for relative in paths).encode()
            process = subprocess.run(['git', '-C', str(repo), 'cat-file', '--batch'], input=request, capture_output=True, timeout=90)
            if process.returncode:
                raise ValueError('Git object read failed')
            data, offset = process.stdout, 0
            for relative in paths:
                end = data.find(b'\n', offset)
                if end < 0:
                    raise ValueError('Truncated Git header')
                header, offset = data[offset:end], end + 1
                if header.endswith(b' missing'):
                    issues.append('Frozen source object missing:' + key + ':' + relative)
                    continue
                fields = header.split()
                if len(fields) != 3 or fields[1] != b'blob':
                    raise ValueError('Expected Git blob')
                size = int(fields[2])
                if size < 0 or data[offset + size:offset + size + 1] != b'\n':
                    raise ValueError('Truncated Git blob')
                digest = hashlib.sha256(data[offset:offset + size]).hexdigest()
                offset += size + 1
                checked += 1
                if digest != sources[relative]:
                    issues.append('Frozen source object differs:' + key + ':' + relative)
            if offset != len(data):
                raise ValueError('Unexpected Git trailing bytes')
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            issues.append('Source object verification failed:' + key + ':' + type(error).__name__)
        records[key] = dict(status='CHECKED' if len(issues) == before and checked == len(sources) else 'FAIL', commit=commit, source_files=len(sources), checked_files=checked)
    return dict(status='CHECKED' if set(records) == set(protocol(frozen['panel'])['expected_roots']) and all(r['status'] == 'CHECKED' for r in records.values()) else 'FAIL', roots=records,
                scope='SHA256 of frozen Git blobs; no original checkout path is read.')

def archived_identity(root, frozen, issues):
    root = Path(root).resolve()
    archives = frozen.get('archived_artifacts') or {}
    required = {frozen['libdai_binary']: frozen['libdai_sha256'], frozen['libdai_qualification_path']: frozen['libdai_qualification_sha256']}
    for record in frozen['roots'].values():
        for original, digest in record.get('natives', {}).items():
            if original in required and required[original] != digest:
                issues.append('Conflicting executed artifact identity:' + original)
            required[original] = digest
    for original in sorted(set(required) - set(archives)):
        issues.append('Executed artifact absent from packet:' + original)
    checked = []
    for original, record in sorted(archives.items()):
        relative = record.get('path')
        if not _safe_relative(relative):
            issues.append('Unsafe archived artifact:' + original)
            continue
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            issues.append('Missing/escaping archived artifact:' + original)
            continue
        digest = sha(path)
        if digest != record.get('sha256') or original in required and digest != required[original]:
            issues.append('Archived artifact hash differs:' + original)
        checked.append(dict(path=relative, sha256=digest))
    for name, digest in sorted(frozen.get('input_manifests', {}).items()):
        path = HERE / name
        if Path(name).name != name or not path.is_file() or sha(path) != digest:
            issues.append('Input manifest differs:' + name)
    objects = source_objects(frozen, issues)
    return dict(required_artifacts=len(required), archived_artifacts=len(archives), verified_packet_files=checked, source_objects=objects)


def semantic_task(task):
    """Source content and query contract, excluding relocatable provenance paths."""
    return {key: value for key, value in task.items() if key not in
            ('model', 'evidence', 'model_relative', 'evidence_relative', 'exposure_status')}


def _events(path):
    path = Path(path)
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def _closed_ledger(path):
    events = _events(path)
    starts = [record.get('jid') for record in events if record.get('kind') == 'START']
    receipts = [record for record in events if record.get('kind') == 'RECEIPT']
    ends = [record.get('jid') for record in receipts]
    if len(set(starts)) != len(starts) or Counter(starts) != Counter(ends):
        raise ValueError('Charge ledger is not closed with unique terminal receipts: ' + str(path))
    faults = validation.validate_execution_order([dict(job=record['job']) for record in receipts], events)
    if faults:
        raise ValueError('Charge ledger is not serial: ' + str(path))
    for receipt in receipts:
        if (receipt.get('cleanup_unresolved') is not False or receipt.get('group_empty_at_receipt') is not True
                or receipt.get('nested_groups_live_at_receipt') != 0):
            raise ValueError('Charge ledger has unresolved owned processes')
    inherited.charged_seconds([path])
    return receipts


def prior_charge_snapshot(config, root):
    records = []
    for index, value in enumerate(config.pop('prior_charge_ledgers', [])):
        source = Path(value)
        if not source.is_file():
            raise ValueError('Prior charge ledger is missing')
        _closed_ledger(source)
        relative = 'prior-charges/' + str(index).zfill(3) + '-' + source.name
        digest = sha(source)
        _copy_bytes(source, root / relative, digest)
        records.append(dict(original=str(source), path=relative, sha256=digest))
    config['prior_charge_receipts'] = records
    # Duplicate receipt identities cannot be hidden by supplying two aliases.
    inherited.charged_seconds([root / item['path'] for item in records])


def charge_paths(root, config, include_run=True):
    paths = [root / item['path'] for item in config.get('prior_charge_receipts', [])]
    paths.append(root / 'setup/RECEIPTS.jsonl')
    if include_run:
        paths.append(root / 'RECEIPTS.jsonl')
    return paths


def admit(root, config, timeout, job):
    charged = inherited.charged_seconds(charge_paths(root, config))
    if charged + timeout + config['protocol']['per_cell_cleanup_reserve_s'] > config['total_ceiling_s']:
        atomic_json(root / 'BUDGET_STOP.json', dict(status='INCOMPLETE', charged_s=charged,
            next_job=job, next_outer_s=timeout, ceiling_s=config['total_ceiling_s']))
        raise RuntimeError('Prospective phase allowance exhausted before ' + job)


def build_native(args):
    """Both compilation and the loaded-artifact probe share the owned supervisor."""
    config = json.loads((args.run_dir / 'setup/STATE.json').read_text())
    key = args.root_key
    if key not in {root_key(config, arm) for arm in config['protocol']['pgm_arms']}:
        raise ValueError('Unplanned native source role')
    from pgm.algorithms.structural import cex_executor, stream_float
    from pgm.algorithms.response import heatbath_native
    cex_executor.load(cex_executor.build())
    stream_float._load_verified(stream_float.build())
    heatbath_native.build()
    manifest = common.native_manifest(config, key)
    if not manifest:
        raise RuntimeError('Native probe produced no authenticated artifacts')
    atomic_json(args.run_dir / 'setup' / (key + '_build') / 'NATIVE.json', manifest)
    print(json.dumps(dict(source_role=key, authenticated_artifacts=len(manifest))), flush=True)
    return 0


def step_spec(config, name):
    if name == 'prepare':
        return ([config['runtime_python'], str(Path(config['roots']['harness']['path']) / 'benchmarks/external/query_adaptive14.py'),
                 'prepare', '--run-dir', config['run_directory']], 'candidate', 180)
    if name.endswith('_build') and name[:-6] in {root_key(config, arm) for arm in config['protocol']['pgm_arms']}:
        return ([config['runtime_python'], str(Path(config['roots']['harness']['path']) / 'benchmarks/external/query_adaptive14.py'),
                 'build-native', '--run-dir', config['run_directory'], '--root-key', name[:-6]], name[:-6], 180)
    raise ValueError('Unknown setup step')


def supervised_step(root, config, name):
    target, ledger = root / 'setup' / name, root / 'setup/RECEIPTS.jsonl'
    command_args, key, timeout = step_spec(config, name)
    job = 'query-adaptive14-' + name
    if target.exists() or any(row.get('job') == job for row in _events(ledger)):
        raise RuntimeError('Previously attempted setup step cannot be rerun: ' + name)
    admit(root, config, timeout, job)
    verify_identity(config)
    target.mkdir()
    supervisor = inherited.supervise_command(config, command_args, job, target, ledger,
        'query_adaptive14_setup_step', timeout, key)
    atomic_json(target / 'launch.json', dict(command=command_args, supervisor=supervisor, source_role=key,
        timeout_s=timeout, job=job, identity_before_ok=True))
    receipt = inherited.terminal_receipt(ledger, job)
    if (receipt['outcome'] != 'COMPLETED' or receipt['returncode'] != 0 or receipt.get('cleanup_unresolved') is not False
            or receipt.get('group_empty_at_receipt') is not True or receipt.get('nested_groups_live_at_receipt') != 0):
        raise RuntimeError('Setup step failed; preserve this attempt: ' + name)
    verify_identity(config)
    return receipt


def setup(args):
    root, target = args.run_dir, args.run_dir / 'setup'
    if target.exists():
        raise RuntimeError('Setup is single-attempt; preserve existing evidence and use a new run directory')
    config = config_from_args(args)
    target.mkdir(parents=True)
    prior_charge_snapshot(config, root)
    atomic_json(target / 'STATE.json', config)
    for key in (root_key(config, arm) for arm in config['protocol']['pgm_arms']):
        supervised_step(root, config, key + '_build')
        config['roots'][key]['natives'] = json.loads((target / (key + '_build') / 'NATIVE.json').read_text())
        if not config['roots'][key]['natives']:
            raise RuntimeError('Native build produced no authenticated artifacts')
        atomic_json(target / 'STATE.json', config)
    task = _copy_task(inherited.prepare_setup_task(target), root, 'setup')
    config['setup_task'] = task
    atomic_json(target / 'SMOKE_TASK.json', task)
    rows = []
    for arm in config['protocol']['arms']:
        job = dict(job=inherited.job_name(task, arm, 1, 'setup'), phase='setup', cohort='setup', task=task['name'],
            arm=arm, replicate=1, seed=inherited.derived_seed(task, 'setup', 1), pair_id='setup',
            pair_position=len(rows), schedule_index=len(rows))
        admit(root, config, 20, job['job'])
        folder = target / (task['name'] + '_' + arm)
        folder.mkdir()
        verify_identity(config); inherited.verify_input(task)
        supervised(config, task, arm, 1, folder, target / 'RECEIPTS.jsonl', 'query_adaptive14_setup', job)
        verify_identity(config); inherited.verify_input(task)
        receipt = inherited.terminal_receipt(target / 'RECEIPTS.jsonl', job['job'])
        row = read_cell(config, task, job, folder, receipt, True)
        atomic_json(folder / 'cell.json', row)
        rows.append(row)
    config.update(smoke=rows, smoke_all_valid=all(row.get('complete_within_contract') is True for row in rows))
    atomic_json(target / 'STATE.json', config)
    atomic_json(target / 'SETUP.json', config)
    if not config['smoke_all_valid']:
        raise RuntimeError('Setup smoke failed; preserve all outcomes')
    return 0


def validate_inputs(root, config, payload, check_bytes=True):
    plan = protocol(config['panel'])
    if (payload.get('schema') != 'PGM_QUERY_ADAPTIVE_INPUTS_14' or payload.get('panel') != config['panel']
            or payload.get('exposure') != 'exposed_round13_regression'):
        raise ValueError('Unexpected round14 input schema/exposure')
    for relative, digest in payload['parent_files'].items():
        if not _safe_relative(relative) or sha(root / relative) != digest:
            raise ValueError('Parent provenance file changed')
    if set(payload['parent_files']) != {'provenance/regression-final__FREEZE.json',
            'provenance/dense__FREEZE.json', 'provenance/dense__INPUTS.json'}:
        raise ValueError('Parent provenance inventory differs')
    external = json.loads((root / 'provenance/regression-final__FREEZE.json').read_text())
    dense_frozen = json.loads((root / 'provenance/dense__FREEZE.json').read_text())
    original_models = json.loads((root / 'provenance/dense__INPUTS.json').read_text())
    if any(value['roots']['candidate']['commit'] != ROUND13 for value in (external, dense_frozen)):
        raise ValueError('Parent candidate is not frozen round13')
    if dense_frozen['inputs_sha256'] != sha(root / 'provenance/dense__INPUTS.json'):
        raise ValueError('Original dense input hash differs')
    models = payload['dense_models']
    expected_models = [] if config['panel'] == 'external' else original_models['models']
    if len(models) != len(expected_models) or {model['name'] for model in models} != {model['name'] for model in expected_models}:
        raise ValueError('Copied dense model inventory differs')
    for model, old in zip(sorted(models, key=lambda m: m['name']), sorted(expected_models, key=lambda m: m['name'])):
        if semantic_task(model) != semantic_task(old):
            raise ValueError('Copied dense model metadata differs')
        if check_bytes:
            inherited.verify_input(_relocated(model, root))
    regenerated_dense = dense13.tasks_from_models(models)
    tasks = payload['tasks_by_cohort']
    if set(tasks) != set(COHORTS) or {key: len(values) for key, values in tasks.items()} != plan['cohorts']:
        raise ValueError('Input task inventory differs')
    for cohort in COHORTS:
        originals = external['tasks_by_cohort'][cohort] if config['panel'] == 'external' else dense_frozen['tasks_by_cohort'][cohort]
        if config['panel'] == 'stage_a':
            originals = external['tasks_by_cohort'][cohort] + dense_frozen['tasks_by_cohort'][cohort]
            originals = [task for task in originals if (cohort, task['name']) in DIAGNOSIS]
        byname = {task['name']: task for task in originals}
        if len(byname) != len(tasks[cohort]) or {task['name'] for task in tasks[cohort]} != set(byname):
            raise ValueError('Selected source questions differ')
        regenerated = {task['name']: task for task in regenerated_dense[cohort]}
        for task in tasks[cohort]:
            if semantic_task(task) != semantic_task(byname[task['name']]):
                raise ValueError('Selected question contract differs: ' + task['name'])
            if task.get('panel') in dense13.PANELS and semantic_task(task) != semantic_task(regenerated[task['name']]):
                raise ValueError('Dense question recipe differs')
            if task.get('exposure_status') != 'exposed_round13_regression':
                raise ValueError('Missing exposed-data disclosure')
            if check_bytes:
                inherited.verify_input(_relocated(task, root))
    return tasks


def setup_evidence_manifest(root):
    return {str(path.relative_to(root)): sha(path) for path in sorted((root / 'setup').rglob('*'))
        if path.is_file() and not path.is_relative_to(root / 'setup/native')
        and path.name not in {'STATE.json', 'SETUP.json', 'RECEIPTS.jsonl'}}


def freeze(args):
    root = args.run_dir
    if (root / 'FREEZE.json').exists():
        raise RuntimeError('Freeze is immutable; use verify to inspect it')
    config = json.loads((root / 'setup/SETUP.json').read_text())
    verify_identity(config)
    if config.get('smoke_all_valid') is not True:
        raise RuntimeError('Setup is not qualified')
    supervised_step(root, config, 'prepare')
    payload = json.loads((root / 'INPUTS.json').read_text())
    tasks = validate_inputs(root, config, payload)
    jobs = build_jobs(tasks, config['panel'])
    plan = config['protocol']
    if len(jobs) != plan['expected_cells']:
        raise RuntimeError('Matrix differs from declared scope')
    config.update(tasks_by_cohort=tasks, expected_cells=plan['expected_cells'], arms=plan['arms'],
        replicates=plan['replicates'], comparator_replicates=plan['comparator_replicates'],
        inputs_sha256=sha(root / 'INPUTS.json'), setup_sha256=sha(root / 'setup/SETUP.json'),
        setup_receipts=dict(path='setup/RECEIPTS.jsonl', sha256=sha(root / 'setup/RECEIPTS.jsonl')),
        setup_evidence=setup_evidence_manifest(root),
        pre_scoring_charged_s=inherited.charged_seconds(charge_paths(root, config, include_run=False)))
    if (root / 'JOBS.json').exists() or (root / 'artifacts').exists():
        raise RuntimeError('Interrupted freeze requires a preserved, separate attempt')
    atomic_json(root / 'JOBS.json', dict(schema='PGM_QUERY_ADAPTIVE_JOBS_14', panel=config['panel'], jobs=jobs))
    config['jobs_sha256'] = sha(root / 'JOBS.json')
    common.archive_native_artifacts(config, root)
    verify_identity(config)
    atomic_json(root / 'FREEZE.json', config)
    print(json.dumps(dict(frozen=True, panel=config['panel'], cells=len(jobs), pre_scoring_s=config['pre_scoring_charged_s'])), flush=True)
    return 0


def load_jobs(root, config):
    validate_config_declaration(config)
    plan = protocol(config['panel'])
    if config.get('schema') != 'PGM_QUERY_ADAPTIVE_14' or config.get('protocol') != plan:
        raise ValueError('Wrong phase schema or protocol')
    if set(config['roots']) != set(plan['expected_roots']):
        raise ValueError('Frozen source roles differ')
    for key, commit in (('baseline', BASELINE), ('held', HELD), ('round13', ROUND13)):
        if key in config['roots'] and config['roots'][key]['commit'] != commit:
            raise ValueError('Frozen reference source differs')
    if (config.get('expected_cells') != plan['expected_cells'] or config.get('arms') != plan['arms']
            or config.get('replicates') != plan['replicates'] or config.get('comparator_replicates') != plan['comparator_replicates']):
        raise ValueError('Frozen matrix declaration differs')
    if sha(root / 'INPUTS.json') != config['inputs_sha256'] or sha(root / 'JOBS.json') != config['jobs_sha256']:
        raise ValueError('Frozen input or job manifest changed')
    tasks = validate_inputs(root, config, json.loads((root / 'INPUTS.json').read_text()))
    if tasks != config['tasks_by_cohort']:
        raise ValueError('Frozen questions differ from input manifest')
    expected = build_jobs(tasks, config['panel'])
    if (len(expected) != plan['expected_cells'] or json.loads((root / 'JOBS.json').read_text()) !=
            dict(schema='PGM_QUERY_ADAPTIVE_JOBS_14', panel=config['panel'], jobs=expected)):
        raise ValueError('Jobs differ from frozen recipe')
    return expected


def run(args):
    root = args.run_dir
    config = json.loads((root / 'FREEZE.json').read_text())
    verify_identity(config)
    jobs = load_jobs(root, config)
    if str(Path(sys.executable).absolute()) != config['runtime_python']:
        raise RuntimeError('Wrong runtime interpreter')
    ledger = root / 'RECEIPTS.jsonl'
    existing = [json.loads(path.read_text()) for path in (root / 'runs').glob('*/cell.json')]
    receipts = checks.receipts(ledger)
    if (existing or receipts) and not args.continue_run:
        raise RuntimeError('Existing run requires explicit completed-prefix continuation')
    inherited.check_execution_prefix(jobs, [row['job'] for row in existing], receipts)
    tasks = {(cohort, task['name']): task for cohort, values in config['tasks_by_cohort'].items() for task in values}
    count = 0
    for job in jobs:
        task, folder = tasks[job['cohort'], job['task']], root / 'runs' / job['job']
        if (folder / 'cell.json').exists():
            row = json.loads((folder / 'cell.json').read_text())
            receipt = inherited.terminal_receipt(ledger, job['job'])
            validation.old.check_cell_artifacts(folder, row, faults := [])
            checked = read_cell(config, task, job, folder, receipt, True)
            if faults or checked != row or not row.get('identity_ok'):
                raise RuntimeError('Prior cell changed: ' + job['job'])
            continue
        if folder.exists() or any(record.get('job') == job['job'] for record in _events(ledger)):
            raise RuntimeError('Unfinished prior launch; preserve it without retry: ' + job['job'])
        verify_identity(config); inherited.verify_input(task)
        admit(root, config, task.get('outer_seconds', config['budget_s']), job['job'])
        folder.mkdir(parents=True)
        supervised(config, task, job['arm'], job['replicate'], folder, ledger, 'query_adaptive14_' + job['cohort'], job)
        receipt = inherited.terminal_receipt(ledger, job['job'])
        error = None
        try:
            verify_identity(config); inherited.verify_input(task)
        except (OSError, ValueError, RuntimeError) as exc:
            error = repr(exc)
        row = read_cell(config, task, job, folder, receipt, error is None)
        if error:
            row['identity_error'] = error
        atomic_json(folder / 'cell.json', row)
        print(json.dumps({key: row.get(key) for key in ('job', 'complete_within_contract', 'published', 'wall_s', 'validation_error')}), flush=True)
        if error:
            raise RuntimeError('Identity changed; stopping')
        count += 1
        if args.max_cells and count >= args.max_cells:
            return 0
    return 0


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
    expected_jobs = ['query-adaptive14-' + name for name in expected_steps]
    expected_jobs += [row['job'] for row in config.get('smoke', [])]
    expected_jobs += ['query-adaptive14-prepare']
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
        job = 'query-adaptive14-' + name
        if len(starts[job]) != 1 or len(terminals[job]) != 1:
            issues.append('Setup step start/terminal differs:' + job); continue
        start, receipt = starts[job][0], terminals[job][0]
        cmd, key, timeout = step_spec(config, name)
        if (start.get('cmd') != cmd or start.get('cwd') != config['roots'][key]['path']
                or start.get('jid') != receipt.get('jid') or any(value.get('scope') != 'query_adaptive14_setup_step'
                or value.get('timeout_s') != timeout or value.get('mem_cap_gib') != 3 for value in (start, receipt))
                or receipt.get('outcome') != 'COMPLETED' or receipt.get('returncode') != 0):
            issues.append('Setup step command/resource binding differs:' + job)
        launch = json.loads((root / 'setup' / name / 'launch.json').read_text())
        if launch.get('command') != cmd or launch.get('job') != job or launch.get('source_role') != key or launch.get('timeout_s') != timeout:
            issues.append('Setup step launch differs:' + job)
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
    ceiling = protocol(config['panel'])['total_ceiling_s']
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


def analyze(args):
    if __package__:
        from . import query_adaptive14_analysis as analyzer
    else:
        import query_adaptive14_analysis as analyzer
    return analyzer.analyze(args)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('setup', 'build-native', 'prepare', 'freeze', 'run', 'analyze', 'verify'))
    parser.add_argument('--run-dir', type=Path, required=True)
    parser.add_argument('--panel', choices=('stage_a', 'external', 'dense'))
    parser.add_argument('--root-key')
    for key in ('baseline-root', 'held-root', 'round13-root', 'candidate-root', 'candidate-commit', 'round13-evidence-root'):
        parser.add_argument('--' + key)
    parser.add_argument('--libdai', default=os.environ.get('PGM_LIBDAI'))
    parser.add_argument('--qualification', default=os.environ.get('PGM_LIBDAI_QUALIFICATION'))
    parser.add_argument('--prior-charge-ledger', action='append', default=[],
        help='Closed prior receipts in THIS named phase only (for example Stage A controls); actual wall charges count. Other phases and aggregate admission remain separate.')
    parser.add_argument('--continue-run', action='store_true')
    parser.add_argument('--max-cells', type=int)
    args = parser.parse_args(argv)
    args.run_dir = args.run_dir.expanduser().resolve()
    if args.max_cells is not None and args.max_cells <= 0:
        parser.error('--max-cells must be positive')
    if args.action == 'setup':
        required = ['panel', 'round13_root', 'candidate_root', 'candidate_commit', 'round13_evidence_root', 'libdai', 'qualification']
        if args.panel == 'external': required += ['baseline_root', 'held_root']
        if any(getattr(args, key) is None for key in required):
            parser.error('setup requires its panel, all scored source roots, full candidate commit, round13 evidence root and qualified libDAI paths')
    if args.action in ('prepare', 'build-native'):
        return (prepare if args.action == 'prepare' else build_native)(args)  # Parent owns the exclusive lock.
    with inherited.exclusive_run(args.run_dir):
        if args.action == 'verify':
            config = json.loads((args.run_dir / 'FREEZE.json').read_text())
            verify_identity(config)
            load_jobs(args.run_dir, config)
            return 0
        return globals()[args.action](args)


if __name__ == '__main__':
    raise SystemExit(main())
