#!/usr/bin/env python3
"""Round12: three-arm regression of deadline-safe return boundaries.

The round-9 supervision, seeds and exact output readers are reused without
changing their module constants. This smaller experiment has its own frozen
inventory and deliberately makes no statistical performance decision.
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
import statistics
import subprocess
import sys
import time

if __package__:
    from . import run_query_performance9 as inherited
    from . import analyze_query_performance9 as validation
    from . import return_boundaries12_identity as identity
else:
    import run_query_performance9 as inherited
    import analyze_query_performance9 as validation
    import return_boundaries12_identity as identity

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PLAN = HERE/'return_boundaries12_plan.json'
NOTE = HERE/'return_boundaries12_plan.md'
PROTOCOL_NOTE = REPO/'documentation/return-boundaries12/PROTOCOL.md'
BASELINE = '8effacbba4db06de5fc7314fec25067b2b32d274'
HELD = 'd1d6520aff5a3a7e59e799f3e0c7734f784df814'
ROOTS = ('baseline', 'held', 'candidate', 'harness')
PGM_ROOTS = ROOTS[:-1]
COMPARISONS = {'candidate_vs_main': 'MAIN_AUTOMATIC', 'candidate_vs_held': 'HELD_AUTOMATIC'}
COHORTS = ('all_marginal', 'query')
PGM_ARMS = ('MAIN_AUTOMATIC', 'HELD_AUTOMATIC', 'PGM_AUTOMATIC')
COMPARATORS = ('LIBDAI_JT', 'LIBDAI_BP')
ARMS = PGM_ARMS + COMPARATORS
ROOT_KEYS = {'MAIN_AUTOMATIC': 'baseline', 'HELD_AUTOMATIC': 'held', 'PGM_AUTOMATIC': 'candidate'}
HARNESS_NAMES = tuple(sorted(set(inherited.HARNESS_NAMES) | {'query_plan11.py', 'return_boundaries12.py', 'return_boundaries12_identity.py', 'return_boundaries12_plan.json', 'return_boundaries12_plan.md', 'computation_plan11_mechanism.py', 'computation_plan11_campaign.py'}))
sha, atomic_json, git = inherited.sha, inherited.atomic_json, inherited.git
common, checks = inherited.common, inherited.checks


def protocol():
    value = json.loads(PLAN.read_text())
    required = dict(schema='PGM_RETURN_BOUNDARIES_PLAN_12', baseline_commit=BASELINE, held_commit=HELD,
        cohorts=dict(all_marginal=61, query=60), arms=list(ARMS), replicates=[1, 2],
        comparator_replicates=[1], expected_cells=968, total_ceiling_s=9000, per_cell_cleanup_reserve_s=2, memory_mib=3072,
        epsilon='1/200', delta='1/1000000')
    if any(value.get(key) != expected for key, expected in required.items()):
        raise ValueError('Regression plan differs from executable design')
    if value.get('comparisons') != COMPARISONS:
        raise ValueError('Comparison references changed')
    if set(value.get('policy_versions', {})) != set(PGM_ARMS):
        raise ValueError('Missing policy provenance')
    if value.get('output_validation') != dict(
            claimed_publication_timestamps='finite_within_cli_and_recorded_api_budgets',
            late_empty_deadline_refusal='typed_nonanswer_with_clean_outer_completion',
            nonzero_exit_comparator='censored_nonanswer', resource_killed_comparator='censored_nonanswer'):
        raise ValueError('Output validation rules changed')
    return value


def build_jobs(tasks_by_cohort):
    if set(tasks_by_cohort) != set(COHORTS):
        raise ValueError('Expected the all-marginal and query cohorts')
    jobs = []
    for cohort in COHORTS:
        tasks = tasks_by_cohort[cohort]
        if len({task['name'] for task in tasks}) != len(tasks):
            raise ValueError('Duplicate task')
        for replicate in (1, 2):
            ordered = sorted(tasks, key=lambda task: inherited.digest(
                ['return12-order-v1', cohort, replicate, inherited.input_binding(task)]))
            for task in ordered:
                arms = sorted(PGM_ARMS, key=lambda arm: inherited.digest(
                    ['return12-triple-v1', cohort, inherited.input_binding(task), arm]))
                if replicate == 2:
                    arms.reverse()
                pair_id = cohort+'--'+task['name']+'--r'+str(replicate)
                if replicate == 1:
                    arms += sorted(COMPARATORS, key=lambda arm: inherited.digest(['return12-comparator', pair_id, arm]))
                for position, arm in enumerate(arms):
                    jobs.append(dict(job=inherited.job_name(task, arm, replicate, cohort), phase='primary',
                        cohort=cohort, task=task['name'], arm=arm, replicate=replicate,
                        seed=inherited.derived_seed(task, cohort, replicate), pair_id=pair_id,
                        pair_position=position, schedule_index=len(jobs)))
    if len({job['job'] for job in jobs}) != len(jobs):
        raise ValueError('Duplicate job')
    return jobs


def source_manifest(root):
    root = Path(root)
    result = inherited.source_manifest(root)
    for name in HARNESS_NAMES:
        path = root/'benchmarks/external'/name
        if path.is_file():
            result[str(path.relative_to(root))] = sha(path)
    for relative in ('benchmarks/external/return_boundaries12_plan.json',
                     'benchmarks/external/return_boundaries12_plan.md',
                     'documentation/return-boundaries12/PROTOCOL.md'):
        if (root/relative).is_file():
            result[relative] = sha(root/relative)
    return dict(sorted(result.items()))


def cell_contract(config, task, arm):
    if arm not in PGM_ARMS:
        return None
    result = dict(checks.CONTRACTS['PGM_EXPERIMENTAL'])
    result.update(policy='automatic', policy_version=config['protocol']['policy_versions'][arm],
        epsilon=task.get('epsilon', config['epsilon']), delta=task.get('delta', config['delta']),
        mode=task.get('mode', 'auto'))
    return result


def verify_identity(config):
    for key, root in config['roots'].items():
        common.clean_tree(root['path'])
        if git(root['path'], 'rev-parse', 'HEAD') != root['commit'] or source_manifest(root['path']) != root['sources']:
            raise RuntimeError('Source changed:'+key)
        for path, expected in root['natives'].items():
            if sha(path) != expected:
                raise RuntimeError('Native changed:'+path)
    for name, expected in config['harness_files'].items():
        if sha(HERE/name) != expected:
            raise RuntimeError('Harness changed:'+name)
    for name, expected in config['input_manifests'].items():
        if sha(HERE/name) != expected:
            raise RuntimeError('Input manifest changed:'+name)
    for name, expected in config['normative_documents'].items():
        if sha(REPO/name) != expected:
            raise RuntimeError('Plan changed:'+name)
    for pathkey, hashkey in (('runtime_python', 'python_sha256'), ('libdai_binary', 'libdai_sha256'),
                            ('libdai_qualification_path', 'libdai_qualification_sha256')):
        if sha(config[pathkey]) != config[hashkey]:
            raise RuntimeError('Runtime changed:'+pathkey)
    for key in ('CC', 'CXX'):
        if sha(config['compilers'][key]) != config['compilers'][key+'_sha256']:
            raise RuntimeError('Compiler changed')
    saved = config.get('setup_receipts')
    if saved and sha(saved['original_path']) != saved['sha256']:
        raise RuntimeError('Setup receipt ledger changed')


def config_from_args(args):
    plan = protocol()
    roots = dict(baseline=Path(args.baseline_root).resolve(), held=Path(args.held_root).resolve(),
        candidate=Path(args.candidate_root).resolve(), harness=REPO)
    expected = dict(baseline=BASELINE, held=HELD, candidate=args.candidate_commit)
    if not isinstance(args.candidate_commit, str) or len(args.candidate_commit) != 40:
        raise ValueError('Explicit full candidate commit required')
    for key, path in roots.items():
        common.clean_tree(path)
        if key in expected and git(path, 'rev-parse', 'HEAD') != expected[key]:
            raise RuntimeError('Wrong source commit:'+key)
    for ancestor, descendant in ((BASELINE, HELD), (HELD, args.candidate_commit)):
        if git(roots['candidate'], 'merge-base', '--is-ancestor', ancestor, descendant):
            raise RuntimeError('Unexpected ancestry output')
    binary, qualification = Path(args.libdai).resolve(), Path(args.qualification).resolve()
    record = json.loads(qualification.read_text())
    if record.get('all_ok') is not True or record.get('binary_sha256') != sha(binary):
        raise RuntimeError('Comparator qualification does not bind binary')
    return dict(schema='PGM_RETURN_BOUNDARIES_12', runtime_python=str(Path(sys.executable).absolute()),
        python_sha256=sha(Path(sys.executable).resolve()),
        roots={key: dict(path=str(path), commit=git(path, 'rev-parse', 'HEAD'), sources=source_manifest(path),
            native_cache=str(args.run_dir/'setup/native'/key), natives={}) for key, path in roots.items()},
        compilers=checks.resolve_compilers(), libdai_binary=str(binary), libdai_sha256=sha(binary),
        libdai_qualification_path=str(qualification), libdai_qualification_sha256=sha(qualification),
        protocol=plan, protocol_sha256=sha(PLAN), budget_s=20, pgm_allowance_s=19.5, memory_mib=3072,
        epsilon=plan['epsilon'], delta=plan['delta'], total_ceiling_s=plan['total_ceiling_s'],
        harness_files={name: sha(HERE/name) for name in HARNESS_NAMES if (HERE/name).is_file()},
        input_manifests={name: sha(HERE/name) for name in common.MANIFEST_NAMES},
        normative_documents={str(path.relative_to(REPO)): sha(path) for path in (PLAN, NOTE, PROTOCOL_NOTE)})


def command(config, task, arm, replicate, folder, seed=None, job=None):
    """Only the subprocess root differs between the three automatic arms."""
    if arm not in ARMS:
        raise ValueError('Unknown round12 arm')
    wire_arm = 'MAIN_AUTOMATIC' if arm in PGM_ARMS else arm
    return inherited.command(config, task, wire_arm, replicate, folder, seed=seed, job=job)


def launch_supervisor(config, task, job, folder, ledger, scope):
    arm = job['arm']
    cmd = command(config, task, arm, job['replicate'], folder, job=job)
    rootkey = ROOT_KEYS.get(arm, 'baseline')
    env = inherited.environment(config, rootkey)
    harness = Path(config['roots']['harness']['path'])
    root = Path(config['roots'][rootkey]['path'])
    sup = [config['runtime_python'], str(harness/'benchmarks/external/strict_supervisor.py'),
        '--ledger', str(ledger), '--scope', scope, '--job', job['job'],
        '--timeout', str(task.get('outer_seconds', config.get('budget_s', 20))),
        '--mem-gib', '3', '--interval', '.01', '--cwd', str(root), '--stdout', str(folder/'stdout.log'),
        '--stderr', str(folder/'stderr.log'), '--env', 'PYTHONPATH='+env['PYTHONPATH'],
        '--env', 'PGM_NATIVE_CACHE='+env['PGM_NATIVE_CACHE'], '--', *cmd]
    return cmd, sup


def supervised(config, task, arm, replicate, folder, ledger, scope, job):
    if arm != job['arm'] or replicate != job['replicate']:
        raise ValueError('Supervised arm/job mismatch')
    env = inherited.environment(config, ROOT_KEYS.get(arm, 'baseline'))
    cmd, sup = launch_supervisor(config, task, job, folder, ledger, scope)
    launch = dict(command=cmd, supervisor=sup, task=task, arm=arm, replicate=replicate, job=job,
        launched_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), identity_before_ok=True,
        environment={key: env[key] for key in ('PYTHONPATH', 'PGM_NATIVE_CACHE', 'CC', 'CXX',
            'PYTHONHASHSEED', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS')})
    atomic_json(folder/'launch.json', launch)
    with (folder/'supervisor.log').open('xb') as stream:
        subprocess.run(sup, cwd=config['roots']['harness']['path'], env=inherited.environment(config, 'harness'),
            stdout=stream, stderr=stream, check=False)


def expected_problem(task, job, config):
    """Independent descriptor binding from source headers; no production import."""
    cards, evidence = checks.metadata(task)
    with Path(task['model']).open() as stream:
        tokens = (word for line in stream for word in line.split())
        next(tokens); n = int(next(tokens))
        if [int(next(tokens)) for _ in range(n)] != cards:
            raise ValueError('Cardinality header mismatch')
        scopes = []
        for _ in range(int(next(tokens))):
            scopes.append(tuple(int(next(tokens)) for _ in range(int(next(tokens)))))
    queries = task.get('queries')
    requested = inherited.requested_coordinates(task)
    eps, delta = F(task.get('epsilon', config['epsilon'])), F(task.get('delta', config['delta']))
    mode = task.get('mode', 'auto')
    if mode == 'auto' and delta == 0: mode = 'deterministic'
    digest = hashlib.sha256(b'query-problem-1')
    def integer(value):
        payload = abs(value).to_bytes(max(1, (value.bit_length()+7)//8), 'big')
        digest.update(b'-' if value < 0 else b'+')
        digest.update(len(payload).to_bytes(8, 'big')); digest.update(payload)
    def sequence(values):
        integer(len(values))
        for value in values: integer(value)
    for key in ('evidence_sha256', 'model_sha256'):
        digest.update(key.encode('ascii')); digest.update(task[key].encode('ascii'))
    sequence(cards); integer(len(evidence))
    for pair in sorted(evidence.items()): sequence(pair)
    integer(len(scopes))
    for scope in scopes: sequence(scope)
    digest.update(b'all_nonobserved' if queries is None else b'explicit')
    if queries is not None:
        integer(len(queries))
        for pair in queries: sequence(pair)
    for value in (eps.numerator, eps.denominator, delta.numerator, delta.denominator,
                  job['seed'], config.get('memory_mib', 3072) << 20): integer(value)
    digest.update(mode.encode('ascii'))
    return dict(schema='query-problem-1', fingerprint=digest.hexdigest(),
        query_kind='all_nonobserved' if queries is None else 'explicit',
        requested_coordinate_count=len(requested), requested_variable_count=len({v for v, _ in requested}),
        retained_factor_count=len(scopes), evidence_conditioned_factor_count=sum(any(v in evidence for v in scope) for scope in scopes),
        representation='all_original_factors_with_conditioned_scopes', reduction='identity', original_state_mapping='identity',
        global_positive_mass_required=True, normalization_scope='entire_evidence_conditioned_model',
        epsilon=str(eps), request_delta=str(delta), mode=mode, seed=job['seed'], memory_bytes=config.get('memory_mib', 3072) << 20)


def framework_faults(raw, task, job, config):
    """Enforce the new common boundary, separately from interval geometry."""
    faults = []
    descriptor = raw.get('query_problem')
    if descriptor is None:
        empty = (raw.get('outcome') in {'DEADLINE', 'MEMORY', 'BITS', 'INVALID_TASK', 'BINDING'}
            and raw.get('published') == 0 and raw.get('guarantee') == 'NONE'
            and raw.get('positive_mass_witness') is not True and not raw.get('attempts') and not raw.get('dispatch')
            and isinstance(raw.get('answers'), list) and all(row.get('guarantee') == 'NOT_PUBLISHED'
                and all(row.get(field) is None for field in ('lo', 'hi', 'point')) for row in raw['answers']))
        return [] if empty else ['missing shared query problem']
    expected = expected_problem(task, job, config)
    if not isinstance(descriptor, dict):
        return ['invalid shared query problem']
    for key, value in expected.items():
        if descriptor.get(key) != value or type(descriptor.get(key)) is not type(value):
            faults.append('query problem '+key)
    if type(descriptor.get('descriptor_charge_bytes')) is not int or descriptor['descriptor_charge_bytes'] <= 0:
        faults.append('query problem descriptor charge')
    fingerprint = expected['fingerprint']
    shares = dict(structural=F(0), block=F(1, 2), quotient=F(1, 4), response=F(1, 4))
    capabilities = dict(structural=['EXACT', 'DETERMINISTIC'], block=['EXACT', 'DETERMINISTIC', 'PAC'],
        quotient=['EXACT', 'DETERMINISTIC', 'PAC'], response=['PAC'])
    allowed = ['EXACT'] if expected['mode'] == 'exact' else ['EXACT', 'DETERMINISTIC'] if expected['mode'] == 'deterministic' else ['EXACT', 'DETERMINISTIC', 'PAC']
    delta = F(expected['request_delta'])
    dispatch, attempts = raw.get('dispatch'), raw.get('attempts')
    if (not isinstance(dispatch, list) or not isinstance(attempts, list) or len(dispatch) > 4 or len(attempts) > len(dispatch)
            or any(not isinstance(item, dict) for item in dispatch+attempts)):
        return faults+['invalid dispatch/attempt inventory']
    names = [item.get('backend') for item in dispatch]
    if any(not isinstance(name, str) for name in names) or len(set(names)) != len(names) or any(name not in shares for name in names):
        return faults+['repeated/unknown planned backend']
    markers = [choice.get('attempted') for choice in dispatch]
    if any(type(value) is not bool for value in markers) or sum(value is True for value in markers) != len(attempts):
        faults.append('dispatch attempted inventory')
    attempt_index = 0
    for index, choice in enumerate(dispatch):
        name = choice['backend']; record = choice.get('planning_evidence')
        if not isinstance(record, dict):
            faults.append('missing planning evidence'); continue
        required = dict(schema='pgm.plan-evidence/1', problem_fingerprint=fingerprint, order=index,
            policy='automatic', policy_version=config['protocol']['policy_versions'][job['arm']],
            prospective_delta=str(delta*shares[name]), publication_guarantees=[g for g in capabilities[name] if g in allowed],
            guarantees_require_execution_certificate=True)
        for key, value in required.items():
            if record.get(key) != value:
                faults.append('plan evidence '+key)
        if not record.get('publication_guarantees'):
            faults.append('incompatible candidate guarantee')
        if choice.get('attempted') is not True:
            continue
        if attempt_index >= len(attempts):
            faults.append('dispatch attempted marker'); continue
        attempt = attempts[attempt_index]
        attempt_index += 1
        if attempt.get('backend') != name or attempt.get('expected_problem') != fingerprint:
            faults.append('attempt query binding')
        if attempt.get('delta') != str(delta*shares[name]) or attempt.get('planning_evidence') != record:
            faults.append('attempt prospective risk/evidence')
        if attempt.get('worker_wall_s') is not None:
            if attempt.get('worker_delta') != attempt.get('delta'):
                faults.append('worker risk echo')
            if attempt.get('worker_problem') != fingerprint and not (
                    attempt.get('worker_problem') is None and attempt.get('published', 0) == 0
                    and attempt.get('outcome') in {'DEADLINE', 'MEMORY', 'BITS', 'INVALID_TASK', 'BINDING'}):
                faults.append('worker query echo')
    return faults


def computation_records(raw):
    """Collect emitted program summaries, without treating them as certificates."""
    found=[]; stack=[raw]
    while stack:
        item=stack.pop()
        if isinstance(item,dict):
            if item.get('schema')=='pgm.bucket-program/1':found.append(item)
            else:
                for key,value in item.items():
                    if key=='computation_plans' and isinstance(value,list):found.extend(value)
                    else:stack.append(value)
        elif isinstance(item,list):stack.extend(item)
    return found


def computation_faults(raw):
    faults=[]
    for plan in computation_records(raw):
        if not isinstance(plan,dict):
            faults.append('computation invalid record');continue
        if plan.get('status')=='FALLBACK':
            if plan.get('metadata_bytes')!=0 or plan.get('global_forward_retained') is not True or not plan.get('kind'):
                faults.append('computation invalid fallback')
            continue
        if plan.get('schema')!='pgm.bucket-program/1':faults.append('computation schema')
        for flag in ('full_forward_retained','global_mass_retained','normalization_retained'):
            if plan.get(flag) is not True:faults.append('computation '+flag)
        if plan.get('status')!='READY' or plan.get('construction_count')!=1:faults.append('computation status/construction')
        fingerprint=plan.get('fingerprint')
        if not isinstance(fingerprint,str) or len(fingerprint)!=64 or any(c not in '0123456789abcdef' for c in fingerprint):faults.append('computation fingerprint')
        for key in ('source_count','step_count','target_count','root_count','metadata_bytes'):
            if type(plan.get(key)) is not int or plan[key]<0:faults.append('computation '+key)
        if plan.get('metadata_bytes',0)<=0:faults.append('computation charge')
        work=plan.get('work_counts'); counts=plan.get('execution_counts')
        if not isinstance(work,dict) or not isinstance(counts,dict):
            faults.append('computation missing counts');continue
        keys=('forward_buckets','forward_bag_volume','forward_message_entries','full_reverse_buckets','full_reverse_bag_volume',
              'reverse_buckets','reverse_bag_volume','requested_numerators','numerator_bag_volume','requested_output_states',
              'full_message_adjoint_count','full_message_adjoint_bag_volume','message_adjoint_count','message_adjoint_bag_volume','root_count','required_root_count')
        if any(type(work.get(k)) is not int or work[k]<0 for k in keys):
            faults.append('computation work domain');continue
        if (work['forward_buckets']!=plan['step_count'] or work['root_count']!=plan['root_count']
            or work['full_reverse_buckets']!=work['forward_buckets'] or work['full_reverse_bag_volume']!=work['forward_bag_volume']
            or work['reverse_buckets']>work['full_reverse_buckets'] or work['reverse_bag_volume']>work['full_reverse_bag_volume']
            or work['requested_numerators']>work['reverse_buckets'] or work['required_root_count']>work['root_count']
            or work['message_adjoint_count']>work['full_message_adjoint_count']
            or work['message_adjoint_bag_volume']>work['full_message_adjoint_bag_volume']):faults.append('computation inconsistent work')
        for key in ('calls','rows','forward_steps','reverse_steps','root_seeds','child_adjoints','numerators','symbolic_rebuilds'):
            if type(counts.get(key)) is not int or counts[key]<0:faults.append('computation executed '+key)
        if counts.get('symbolic_rebuilds')!=0:faults.append('computation compiled rebuild')
    return sorted(set(faults))


def return_diagnostic(raw, delivered):
    """Describe accepted attempts and final delivery; never manufacture a certificate.

    Accepted attempt counts can overlap, and requested-output filtering can
    reduce them. A maximum-count deficit is therefore a signal to inspect,
    not proof of invalidity or the exact number of lost unique coordinates.
    """
    attempt_fields = ('backend', 'outcome', 'accepted', 'published', 'guarantee', 'reason',
        'wall_s', 'worker_wall_s', 'worker_timings', 'work_deadline_s', 'return_deadline_s',
        'return_reserve_s', 'hard_deadline_respected', 'cleanup_unresolved', 'cleanup_final',
        'staged_candidate_rejected', 'rejected_inconsistent_candidate')
    attempts = [dict(index=index, **{key: item[key] for key in attempt_fields if key in item})
        for index, item in enumerate(raw.get('attempts') or []) if isinstance(item, dict)]
    counts = [item['published'] for item in attempts if item.get('accepted') is True
        and type(item.get('published')) is int and item['published'] >= 0]
    maximum = max(counts, default=0)
    suppression = []
    if raw.get('api_hard_deadline_respected') is False:
        suppression.append('API_DEADLINE')
    if raw.get('hard_deadline_respected') is False:
        suppression.append('CLI_OR_FINAL_DEADLINE')
    if any(item.get('outcome') == 'CLEANUP_UNRESOLVED' for item in attempts):
        suppression.append('ATTEMPT_CLEANUP')
    return dict(schema='pgm.return-diagnostic/1', final_outcome=raw.get('outcome'),
        delivered_coordinates=delivered, raw_published=raw.get('published'),
        accepted_attempts=sum(item.get('accepted') is True for item in attempts),
        max_accepted_attempt_published=maximum,
        below_accepted_attempt_max=delivered < maximum,
        maximum_count_deficit=max(0, maximum-delivered),
        count_deficit_is_not_unique_coordinate_loss=True,
        suppression_signals=suppression, attempts=attempts,
        timings={key: raw[key] for key in ('wall_s', 'api_wall_s', 'requested_budget_s',
            'hard_deadline_respected', 'api_hard_deadline_respected', 'cli_return_reserve_s',
            'cli_requested_budget_s', 'phase_timings') if key in raw},
        return_boundaries=raw.get('return_boundaries'),
        dispatch=raw.get('dispatch'), publication_sources=raw.get('publication_sources'))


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
        original = next((t for t in config.get('tasks_by_cohort', {}).get(job['cohort'], []) if t['name'] == job['task']), task)
        cmd = launch['command']
        original_folder = Path(cmd[cmd.index('--output')+1]).parent if arm in PGM_ARMS else Path(cmd[3]).parent
        if launch.get('job') != job or launch.get('task') != original or launch.get('arm') != arm or launch.get('replicate') != replicate:
            raise ValueError('Frozen launch binding mismatch')
        if receipt.get('job') != job['job'] or cmd != command(config, original, arm, replicate, original_folder, job=job):
            raise ValueError('Frozen command/receipt mismatch')
        rootkey = ROOT_KEYS.get(arm, 'baseline')
        expected_env = inherited.environment(config, rootkey)
        fields = ('PYTHONPATH', 'PGM_NATIVE_CACHE', 'CC', 'CXX', 'PYTHONHASHSEED', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS')
        if launch.get('environment') != {key: expected_env[key] for key in fields}:
            raise ValueError('Frozen launch environment mismatch')
        ledger = (original_folder.parent if job['cohort'] == 'setup' else original_folder.parent.parent)/'RECEIPTS.jsonl'
        scope = 'return_boundaries12_'+job['cohort']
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


def setup(args):
    target = args.run_dir/'setup'
    if target.exists():
        raise RuntimeError('Setup already exists; no silent retry')
    config = config_from_args(args)
    target.mkdir(parents=True)
    ledger = target/'RECEIPTS.jsonl'
    for key in PGM_ROOTS:
        folder = target/(key+'_build'); folder.mkdir()
        script = ('import pgm.algorithms.structural.cex_executor as C,pgm.algorithms.structural.stream_float as S,'
            'pgm.algorithms.response.heatbath_native as H; p=C.build(); C.load(p); q=S.build(); S._load_verified(q); H.build(); print("built")')
        verify_identity(config)
        if inherited.charged_seconds([ledger]) + 600 > config['total_ceiling_s']:
            raise RuntimeError('Insufficient setup build allowance')
        inherited.supervise_command(config, [config['runtime_python'], '-c', script], 'setup-build-'+key,
            folder, ledger, 'return_boundaries12_setup', 600, key)
        receipt = inherited.terminal_receipt(ledger, 'setup-build-'+key)
        if receipt['outcome'] != 'COMPLETED' or receipt['returncode'] != 0 or receipt.get('cleanup_unresolved') is not False:
            raise RuntimeError('Native build failed:'+key)
        config['roots'][key]['natives'] = common.native_manifest(config, key)
        verify_identity(config)
    task = inherited.prepare_setup_task(target)
    rows = []
    for arm in ARMS:
        if inherited.charged_seconds([ledger]) + 20 > config['total_ceiling_s']:
            raise RuntimeError('Insufficient setup smoke allowance')
        folder = target/(task['name']+'_'+arm); folder.mkdir()
        job = dict(job=inherited.job_name(task, arm, 1, 'setup'), phase='setup', cohort='setup', task=task['name'],
            arm=arm, replicate=1, seed=inherited.derived_seed(task, 'setup', 1), pair_id='setup',
            pair_position=len(rows), schedule_index=len(rows))
        verify_identity(config); inherited.verify_input(task)
        supervised(config, task, arm, 1, folder, ledger, 'return_boundaries12_setup', job)
        verify_identity(config); inherited.verify_input(task)
        receipt = inherited.terminal_receipt(ledger, job['job'])
        row = read_cell(config, task, job, folder, receipt, True)
        atomic_json(folder/'cell.json', row); rows.append(row)
    config.update(smoke=rows, smoke_all_valid=all(row['complete_within_contract'] for row in rows))
    atomic_json(target/'SETUP.json', config)
    if not config['smoke_all_valid']:
        raise RuntimeError('Setup smoke failed')
    return 0


def freeze(args):
    if (args.run_dir/'FREEZE.json').exists() or (args.run_dir/'JOBS.json').exists():
        raise RuntimeError('Freeze is immutable')
    config = json.loads((args.run_dir/'setup/SETUP.json').read_text())
    if config.get('smoke_all_valid') is not True or config['protocol'] != protocol():
        raise RuntimeError('Qualified setup/plan mismatch')
    verify_identity(config)
    for key in PGM_ROOTS:
        if common.native_manifest(config, key) != config['roots'][key]['natives']:
            raise RuntimeError('Native changed after setup')
    tasks = {cohort: inherited.task_inventory(cohort) for cohort in COHORTS}
    if {key: len(value) for key, value in tasks.items()} != config['protocol']['cohorts']:
        raise RuntimeError('Frozen task inventory differs')
    for values in tasks.values():
        for task in values:
            inherited.verify_input(task)
    jobs = build_jobs(tasks)
    if len(jobs) != config['protocol']['expected_cells']:
        raise RuntimeError('Frozen cell matrix differs')
    config.update(tasks_by_cohort=tasks, expected_cells=len(jobs), arms=list(ARMS), replicates=[1, 2],
        comparator_replicates=[1], frozen_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        host=dict(platform=platform.platform(), python=sys.version), setup_sha256=sha(args.run_dir/'setup/SETUP.json'),
        setup_receipts=dict(path='setup/RECEIPTS.jsonl', original_path=str(args.run_dir/'setup/RECEIPTS.jsonl'),
            sha256=sha(args.run_dir/'setup/RECEIPTS.jsonl')), external_charge_ledgers=[], archived_charge_ledgers={})
    config['pre_scoring_charged_s'] = inherited.charged_seconds([args.run_dir/'setup/RECEIPTS.jsonl'])
    atomic_json(args.run_dir/'JOBS.json', dict(schema='PGM_RETURN_BOUNDARIES_JOBS_12', jobs=jobs))
    config['jobs_sha256'] = sha(args.run_dir/'JOBS.json')
    common.archive_native_artifacts(config, args.run_dir)
    verify_identity(config)
    atomic_json(args.run_dir/'FREEZE.json', config)
    print(json.dumps(dict(frozen=True, cells=len(jobs), commits={key: root['commit'] for key, root in config['roots'].items()})), flush=True)
    return 0


def load_jobs(root, config):
    if sha(root/'JOBS.json') != config['jobs_sha256']:
        raise RuntimeError('Frozen jobs changed')
    value = json.loads((root/'JOBS.json').read_text())
    if value.get('schema') != 'PGM_RETURN_BOUNDARIES_JOBS_12' or value['jobs'] != build_jobs(config['tasks_by_cohort']):
        raise RuntimeError('Frozen jobs differ from deterministic recipe')
    return value['jobs']


def run(args):
    config = json.loads((args.run_dir/'FREEZE.json').read_text())
    verify_identity(config)
    if str(Path(sys.executable).absolute()) != config['runtime_python']:
        raise RuntimeError('Use frozen interpreter')
    jobs = load_jobs(args.run_dir, config)
    ledger = args.run_dir/'RECEIPTS.jsonl'
    existing = [json.loads(path.read_text()) for path in (args.run_dir/'runs').glob('*/cell.json')]
    if (existing or checks.receipts(ledger)) and not args.continue_run:
        raise RuntimeError('Existing cells require --continue-run; no cell is retried')
    inherited.check_execution_prefix(jobs, [row['job'] for row in existing], checks.receipts(ledger))
    taskmaps = {cohort: {task['name']: task for task in tasks} for cohort, tasks in config['tasks_by_cohort'].items()}
    executed = 0
    for job in jobs:
        folder = args.run_dir/'runs'/job['job']
        if (folder/'cell.json').exists():
            row = json.loads((folder/'cell.json').read_text())
            receipt = inherited.terminal_receipt(ledger, job['job'])
            if inherited.check_job_inventory(config, [job], [row]) or row.get('identity_ok') is not True or row.get('receipt_jid') != receipt['jid']:
                raise RuntimeError('Invalid existing cell:'+job['job'])
            for name, expected in row['artifact_sha256'].items():
                if Path(name).name != name or sha(folder/name) != expected:
                    raise RuntimeError('Prior artifact changed')
            continue
        if folder.exists() or any(receipt.get('job') == job['job'] for receipt in checks.receipts(ledger)):
            raise RuntimeError('Incomplete prior launch requires adjudication; never retry:'+job['job'])
        task = taskmaps[job['cohort']][job['task']]
        verify_identity(config); inherited.verify_input(task)
        charged = inherited.charged_seconds([ledger, args.run_dir/'setup/RECEIPTS.jsonl'])
        if charged + task.get('outer_seconds', 20) + config['protocol']['per_cell_cleanup_reserve_s'] > config['total_ceiling_s']:
            atomic_json(args.run_dir/'BUDGET_STOP.json', dict(status='INCOMPLETE', charged_s=charged, next_job=job['job']))
            return 2
        folder.mkdir(parents=True)
        supervised(config, task, job['arm'], job['replicate'], folder, ledger, 'return_boundaries12_'+job['cohort'], job)
        receipt = inherited.terminal_receipt(ledger, job['job'])
        error = None
        try:
            verify_identity(config); inherited.verify_input(task)
        except (OSError, ValueError, RuntimeError) as exc:
            error = repr(exc)
        row = read_cell(config, task, job, folder, receipt, error is None)
        if error:
            row['identity_error'] = error
        atomic_json(folder/'cell.json', row)
        print(json.dumps({key: row.get(key) for key in ('job', 'complete_within_contract', 'solver_outcome', 'wall_s', 'validation_error')}), flush=True)
        if error:
            raise RuntimeError('Identity changed; experiment stopped')
        executed += 1
        if args.max_cells and executed >= args.max_cells:
            return 0
    return 0


def summarize(rows, metrics, jobs, tasks):
    pairs = {comparison: {cohort: validation.paired_metrics(jobs, metrics, cohort, baseline=reference)
        for cohort in COHORTS} for comparison, reference in COMPARISONS.items()}
    output = {}
    for cohort in COHORTS:
        selected = [row for row in rows if row['cohort'] == cohort]
        arms = {}
        for arm in ARMS:
            values = [row for row in selected if row['arm'] == arm]
            required = 2 if arm in PGM_ARMS else 1
            arms[arm] = dict(cells=len(values), complete=sum(bool(row.get('complete_within_contract')) for row in values),
                complete_every_repeat=sorted(name for name in tasks[cohort] if
                    sum(row['task'] == name and bool(row.get('complete_within_contract')) for row in values) == required),
                published_coordinates=sum(row.get('published', 0) or 0 for row in values) if arm in PGM_ARMS else None,
                below_accepted_attempt_max=sum(bool((row.get('return_diagnostic') or {}).get('below_accepted_attempt_max')) for row in values))
        costs = []
        bykey = {(row['task'], row['arm'], row['replicate']): row for row in selected}
        for reference in ('MAIN_AUTOMATIC', 'HELD_AUTOMATIC', *COMPARATORS):
            ratios = []
            for (name, arm, repeat), row in bykey.items():
                other = bykey.get((name, reference, repeat))
                if arm == 'PGM_AUTOMATIC' and other and row.get('complete_within_contract') and other.get('complete_within_contract') and other['wall_s'] > 0:
                    ratios.append(row['wall_s']/other['wall_s'])
            costs.append(dict(reference=reference, mutual_completions=len(ratios),
                median_paired_wall_ratio=statistics.median(ratios) if ratios else None, descriptive_only=True))
        comparisons = {}
        for name, reference in COMPARISONS.items():
            values = pairs[name][cohort]
            comparisons[name] = dict(reference=reference, paired_cells=len(values),
                completion_gains=[dict(task=p['task'], replicate=p['replicate']) for p in values if p['differences']['completion'] > 0],
                completion_losses=[dict(task=p['task'], replicate=p['replicate']) for p in values if p['differences']['completion'] < 0],
                coordinate_gains=sum(len(p['coordinate_gains']) for p in values),
                coordinate_losses=sum(len(p['coordinate_losses']) for p in values),
                variable_gains=sum(len(p['variable_gains']) for p in values),
                variable_losses=sum(len(p['variable_losses']) for p in values))
        output[cohort] = dict(arms=arms, costs=costs, comparisons=comparisons)
    return output, pairs


def budget_accounting(root, config, receipts, issues):
    saved = config.get('setup_receipts') or {}
    if saved.get('path') != 'setup/RECEIPTS.jsonl' or sha(root/'setup/RECEIPTS.jsonl') != saved.get('sha256'):
        issues.append('Setup receipt ledger changed')
    setup = checks.receipts(root/'setup/RECEIPTS.jsonl')
    seen, pre, scored = set(), 0., 0.
    for phase, values in (('setup', setup), ('scored', receipts)):
        for receipt in values:
            jid, wall = receipt.get('jid'), receipt.get('wall_s')
            if not jid or jid in seen or type(wall) not in (int, float) or not math.isfinite(wall) or wall < 0:
                issues.append('Duplicate/invalid charged receipt:'+str(jid)); continue
            seen.add(jid)
            if phase == 'setup': pre += wall
            else: scored += wall
    if pre != config.get('pre_scoring_charged_s'):
        issues.append('Pre-scoring charge differs')
    if config.get('total_ceiling_s') != 9000 or pre + scored > 9000:
        issues.append('Compute ceiling exceeded or changed')
    return dict(pre_scoring_s=pre, scored_s=scored, total_at_analysis_s=pre+scored,
        total_unique_receipts=len(seen), total_ceiling_s=9000)


def receipt_binding_faults(config, original_task, job, receipt, start, launch):
    faults = []
    outer = original_task.get('outer_seconds', config['budget_s'])
    scope = 'return_boundaries12_'+job['cohort']
    cwd = config['roots'][ROOT_KEYS.get(job['arm'], 'baseline')]['path']
    for record in (receipt, start):
        if record.get('job') != job['job'] or record.get('scope') != scope or record.get('timeout_s') != outer or record.get('mem_cap_gib') != 3:
            faults.append('receipt/start contract binding')
    if start.get('cmd') != launch.get('command') or start.get('cwd') != cwd or start.get('jid') != receipt.get('jid'):
        faults.append('start launch binding')
    return faults


def analyze(args):
    root = args.run_dir
    config = json.loads((root/'FREEZE.json').read_text())
    if config.get('schema') != 'PGM_RETURN_BOUNDARIES_12':
        raise ValueError('Wrong experiment schema')
    jobs = load_jobs(root, config)
    issues = []
    if config.get('protocol') != protocol() or config['roots']['baseline']['commit'] != BASELINE or config['roots']['held']['commit'] != HELD:
        issues.append('Frozen protocol/baseline mismatch')
    archive = identity.archived_identity(root, config, issues)
    for relative, expected in config['normative_documents'].items():
        if sha(REPO/relative) != expected:
            issues.append('Normative document changed:'+relative)
    for name, expected in config['harness_files'].items():
        if sha(HERE/name) != expected:
            issues.append('Harness changed:'+name)
    tasks = {cohort: {task['name']: validation.relocate_task(task, config, REPO) for task in values}
             for cohort, values in config['tasks_by_cohort'].items()}
    if {cohort: len(values) for cohort, values in tasks.items()} != dict(all_marginal=61, query=60):
        issues.append('Task inventory differs')
    rows = [json.loads(path.read_text()) for path in sorted((root/'runs').glob('*/cell.json'))]
    issues.extend(inherited.check_job_inventory(config, jobs, rows))
    events = [json.loads(line) for line in (root/'RECEIPTS.jsonl').read_text().splitlines() if line.strip()]
    issues.extend(validation.validate_execution_order(jobs, events))
    receipts = checks.receipts(root/'RECEIPTS.jsonl')
    byreceipt = defaultdict(list)
    bystart = defaultdict(list)
    for event in events:
        if event.get('kind') == 'START': bystart[event.get('job')].append(event)
    for receipt in receipts:
        byreceipt[receipt['job']].append(receipt)
    if len({receipt['jid'] for receipt in receipts}) != len(receipts):
        issues.append('Duplicate receipt id')
    byjob = {job['job']: job for job in jobs}
    published, metrics, points, recomputed, censored = {}, {}, {}, [], []
    for row in rows:
        job = byjob.get(row.get('job'))
        if job is None or len(byreceipt[job['job']]) != 1:
            issues.append('Missing/unplanned terminal receipt:'+str(row.get('job'))); continue
        receipt = byreceipt[job['job']][0]
        fault = validation.receipt_outcome_fault(receipt, job['arm'])
        if fault:
            issues.append(fault+':'+job['job'])
        if receipt.get('cleanup_unresolved') is not False or receipt.get('group_empty_at_receipt') is not True or receipt.get('nested_groups_live_at_receipt') != 0:
            issues.append('Unresolved cleanup:'+job['job'])
        for field in ('wall_s', 'peak_tree_rss_bytes'):
            if type(receipt.get(field)) not in (int, float) or not math.isfinite(receipt[field]) or receipt[field] < 0:
                issues.append('Invalid receipt metric:'+job['job'])
        if any(row.get(key) is not True for key in ('identity_before_ok', 'identity_after_ok', 'identity_ok')):
            issues.append('Identity failed:'+job['job'])
        folder = root/'runs'/job['job']
        original = next(task for task in config['tasks_by_cohort'][job['cohort']] if task['name'] == job['task'])
        if len(bystart[job['job']]) != 1:
            issues.append('Missing/duplicate start:'+job['job'])
        else:
            launch = json.loads((folder/'launch.json').read_text())
            issues.extend(fault+':'+job['job'] for fault in receipt_binding_faults(config, original, job, receipt, bystart[job['job']][0], launch))
        validation.old.check_cell_artifacts(folder, row, issues)
        task = tasks[job['cohort']][job['task']]
        inherited.verify_input(task)
        if task.get('requested_coordinates') is not None and inherited.coordinate_hash(task['requested_coordinates']) != task.get('query_sha256'):
            issues.append('Query binding differs:'+job['job'])
        checked = read_cell(config, task, job, folder, receipt, row.get('identity_ok') is True)
        for field in ('output_valid', 'contract_valid', 'all_queries_returned', 'complete_within_contract', 'published', 'K', 'wall_s', 'receipt_jid', 'artifact_sha256', 'computation_records', 'return_diagnostic'):
            if checked.get(field) != row.get(field):
                issues.append('Recomputed cell differs:'+job['job']+':'+field)
        if (not checked.get('output_valid') or not checked.get('contract_valid')) and not checked.get('censored_output'):
            issues.append('Output/contract invalid:'+job['job']+':'+str(checked.get('validation_error') or checked.get('validation_faults') or checked.get('contract_faults')))
        if checked.get('censored_output'):
            censored.append(dict(job=job['job'], reason=checked.get('censored_reason')))
        if job['arm'] in PGM_ARMS:
            pubs = checked.get('published_rows') or {}
            cards, evidence = checks.metadata(task)
            if validation.prior.partial_simplex_faults(pubs, cards, evidence):
                issues.append('Partial simplex fault:'+job['job'])
            published[(task['model_sha256']+':'+task['evidence_sha256'], job['cohort']+':'+job['task']+':'+job['arm'], job['replicate'])] = pubs
            metrics[job['job']] = validation.metric_record(task, checked, pubs, receipt['wall_s'])
        elif job['arm'] == 'LIBDAI_JT' and checked.get('complete_within_contract'):
            points[job['cohort'], job['task']] = checks.read_mar(folder/'output.MAR', task)
        recomputed.append(checked)
    deterministic, pac = validation.prior.interval_conflicts(published)
    if deterministic:
        issues.append('Deterministic interval conflict')
    if pac:
        issues.append('PAC interval conflict')
    jt_checked = jt_outside = 0
    for row in recomputed:
        reference = points.get((row['cohort'], row['task']))
        if row['arm'] not in PGM_ARMS or reference is None:
            continue
        for coordinate, value in (row.get('published_rows') or {}).items():
            key = tuple(map(int, coordinate.split(':')))
            if key in reference:
                jt_checked += 1
                distance = max(F(value['lo'])-F(str(reference[key])), F(str(reference[key]))-F(value['hi']), F(0))
                jt_outside += distance > validation.prior.ALLOWANCE
    if jt_outside:
        issues.append('JT disagreement')
    budget = budget_accounting(root, config, receipts, issues)
    cohorts, pairs = summarize(recomputed, metrics, jobs, tasks)
    complete = len(rows) == len(receipts) == len(jobs) == config['expected_cells'] == 968
    losses = any(item['completion_losses'] or item['coordinate_losses'] or item['variable_losses']
        for cohort in cohorts.values() for item in cohort['comparisons'].values())
    result = dict(schema='PGM_RETURN_BOUNDARIES_ANALYSIS_12', freeze_sha256=sha(root/'FREEZE.json'),
        jobs_sha256=sha(root/'JOBS.json'), validity='FAIL' if issues else 'PASS' if complete else 'INCOMPLETE',
        completeness='PASS' if complete else 'INCOMPLETE', recorded_cells=len(rows), expected_cells=968,
        issues=sorted(set(issues)), archive_identity=archive, budget=budget, cohorts=cohorts, pairs=pairs,
        deterministic_conflicts=deterministic, pac_conflicts=pac, jt_coordinates_compared=jt_checked,
        jt_outside_allowance=jt_outside, censored_comparators=censored,
        observed_preservation='OBSERVED_LOSSES' if losses else 'NO_OBSERVED_LOSS',
        release='REVIEW_REQUIRED', statistical_decision=None, speed_claim=False,
        return_diagnostics=[dict(job=r['job'], cohort=r['cohort'], task=r['task'], arm=r['arm'], replicate=r['replicate'],
            **r['return_diagnostic']) for r in recomputed if r.get('return_diagnostic')],
        computation_execution=[dict(job=r['job'],programs=r['computation_records']) for r in recomputed if r.get('computation_records')],
        note='Exposed regression only; no statistical noninferiority, speed dominance, or automatic promotion claim.')
    atomic_json(root/'ANALYSIS.json', result)
    atomic_json(root/'PAIRS.json', pairs)
    atomic_json(root/'RETURN_BOUNDARIES.json', result['return_diagnostics'])
    lines = ['# Return-boundary regression', '', 'Validity: '+result['validity']+'. Inventory: '+result['completeness']+'.',
        'Observed preservation: '+result['observed_preservation']+'. Release: REVIEW_REQUIRED.', '',
        '| Cohort | Main complete | Held complete | Repair complete | JT complete | BP complete |',
        '|---|---:|---:|---:|---:|---:|']
    for cohort, value in cohorts.items():
        arms = value['arms']
        lines.append('| '+cohort+' | '+' | '.join(str(arms[arm]['complete'])+'/'+str(arms[arm]['cells']) for arm in ARMS)+' |')
    lines += ['', '| Cohort | Comparison | Completion gains / losses | Coordinate gains / losses | Complete-variable gains / losses |',
        '|---|---|---:|---:|---:|']
    for cohort, value in cohorts.items():
        for comparison, item in value['comparisons'].items():
            lines.append('| '+cohort+' | '+comparison+' | '+str(len(item['completion_gains']))+' / '+str(len(item['completion_losses']))+
                ' | '+str(item['coordinate_gains'])+' / '+str(item['coordinate_losses'])+
                ' | '+str(item['variable_gains'])+' / '+str(item['variable_losses'])+' |')
    lines += ['', '| Cohort | Repair/reference | Mutual completions | Median paired wall ratio |', '|---|---|---:|---:|']
    for cohort, value in cohorts.items():
        for item in value['costs']:
            ratio = item['median_paired_wall_ratio']
            lines.append('| '+cohort+' | '+item['reference']+' | '+str(item['mutual_completions'])+' | '+(format(ratio,'.6g') if ratio is not None else 'n/a')+' |')
    lines += ['', '| Cohort | Arm | Final count below an accepted attempt |', '|---|---|---:|']
    for cohort, value in cohorts.items():
        for arm in PGM_ARMS:
            lines.append('| '+cohort+' | '+arm+' | '+str(value['arms'][arm]['below_accepted_attempt_max'])+' |')
    lines += ['', 'Attempt counts may overlap or be filtered; a maximum-count deficit is diagnostic, not a unique-coordinate loss or certificate verdict.',
        'RETURN_BOUNDARIES.json retains every attempt/final comparison, optional admission record and suppression signal.',
        '', result['note'], '', 'Every raw output, terminal receipt, completion and partial-output loss remains in the packet.',
        'Comparator costs use same-repeat mutual completions only; BP point output is not a certificate; failed comparator cells stay censored.']
    (root/'REPORT.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(validity=result['validity'], cells=len(rows), observed_preservation=result['observed_preservation'], issues=len(result['issues']))), flush=True)
    return 0 if result['validity'] == 'PASS' else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('setup', 'freeze', 'run', 'analyze', 'verify'))
    parser.add_argument('--run-dir', type=Path, required=True)
    parser.add_argument('--baseline-root')
    parser.add_argument('--held-root')
    parser.add_argument('--candidate-root')
    parser.add_argument('--candidate-commit')
    parser.add_argument('--libdai', default=os.environ.get('PGM_LIBDAI'))
    parser.add_argument('--qualification', default=os.environ.get('PGM_LIBDAI_QUALIFICATION'))
    parser.add_argument('--continue-run', action='store_true')
    parser.add_argument('--max-cells', type=int)
    args = parser.parse_args(argv)
    args.run_dir = args.run_dir.expanduser().resolve()
    if args.max_cells is not None and args.max_cells <= 0:
        parser.error('--max-cells must be positive')
    if args.action == 'setup' and any(getattr(args, key) is None for key in ('baseline_root', 'held_root', 'candidate_root', 'candidate_commit', 'libdai', 'qualification')):
        parser.error('setup requires baseline/held/candidate roots, candidate commit and comparator provenance')
    with inherited.exclusive_run(args.run_dir):
        if args.action == 'verify':
            config = json.loads((args.run_dir/'FREEZE.json').read_text()); verify_identity(config); load_jobs(args.run_dir, config)
            return 0
        return globals()[args.action](args)


if __name__ == '__main__':
    raise SystemExit(main())
