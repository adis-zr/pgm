#!/usr/bin/env python3
"""Frozen paired repeated performance experiment; no production policy changes."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

if __package__:
    from . import run_pac_execution8 as prior
else:
    import run_pac_execution8 as prior

common, checks = prior.common, prior.checks
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PROTOCOL_PATH = HERE / 'QUERY_PERFORMANCE9_PLAN.json'
BASELINE_COMMIT = 'b26959890dcf75c1fa72f822d31482655d4dad39'
CANDIDATE_COMMIT = '00e3c24e82e0f2aded73a0cdc6550bf9435c6067'
COHORTS = ('all_marginal', 'query', 'former_unseen')
PGM_ARMS = ('MAIN_AUTOMATIC', 'PGM_AUTOMATIC')
AA_ARMS = ('MAIN_A', 'MAIN_B')
COMPARATORS = ('LIBDAI_JT', 'LIBDAI_BP')
ARMS = PGM_ARMS + COMPARATORS
POLICIES = {arm: 'automatic' for arm in PGM_ARMS + AA_ARMS}
ROOT_KEYS = {'MAIN_AUTOMATIC': 'baseline', 'PGM_AUTOMATIC': 'candidate',
             'MAIN_A': 'baseline', 'MAIN_B': 'baseline'}
VERSIONS = {arm: 'structural-portfolio-' + ('8' if arm == 'PGM_AUTOMATIC' else '7') for arm in POLICIES}
HARNESS_NAMES = tuple(sorted(set(prior.HARNESS_NAMES) | {
    'run_query_performance9.py', 'analyze_query_performance9.py', 'replay_query_performance9.py',
    'performance_statistics9.py', 'QUERY_PERFORMANCE9_PLAN.json', 'QUERY_PERFORMANCE9_PLAN.md'}))
sha, atomic_json, git = prior.sha, prior.atomic_json, prior.git
environment, terminal_receipt, exclusive_run = prior.environment, prior.terminal_receipt, prior.exclusive_run
input_binding, coordinate_hash = prior.input_binding, prior.coordinate_hash
requested_coordinates, check_libdai_query = prior.requested_coordinates, prior.check_libdai_query


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def task_inventory(cohort, protocol=None):
    if cohort == 'aa':
        return select_aa(prior.task_inventory('all_marginal'))
    return prior.task_inventory(cohort, protocol)


def select_aa(tasks):
    """Outcome-blind hash selection; no model-name/rate dispatch."""
    return sorted(tasks, key=lambda task: digest(['query-performance9-aa-v1', input_binding(task)]))[:8]


def derived_seed(task, cohort, replicate):
    value = ['query-performance9-seed-v1', task['model_sha256'], task['evidence_sha256'],
             cohort, task.get('profile', 'all20'), task.get('query_sha256'),
             task.get('queries'), replicate]
    return int(digest(value)[:16], 16) & ((1 << 63) - 1)


def job_name(task, arm, replicate, cohort='all_marginal'):
    if cohort not in (*COHORTS, 'aa', 'setup'):
        raise ValueError('Unsafe cohort')
    return cohort + '--' + common.job_name(task, arm, replicate)


def build_jobs(tasks_by_cohort):
    """A/A first; randomized pairs remain adjacent, four AB/four BA per task."""
    jobs = []
    for cohort in ('aa', *COHORTS):
        tasks = tasks_by_cohort[cohort]
        for replicate in range(1, 9):
            ordered = sorted(tasks, key=lambda task: digest(['order-v1', cohort, replicate, input_binding(task)]))
            for task in ordered:
                rep_order = sorted(range(1, 9), key=lambda rep: digest(['balance-v1', cohort, input_binding(task), rep]))
                arms = list(AA_ARMS if cohort == 'aa' else PGM_ARMS)
                if replicate in rep_order[4:]:
                    arms.reverse()
                pair_id = cohort + '--' + task['name'] + '--r' + str(replicate)
                seed = derived_seed(task, cohort, replicate)
                if cohort != 'aa' and replicate in (1, 5):
                    arms += sorted(COMPARATORS, key=lambda arm: digest(['comparator-order-v1', pair_id, arm]))
                for position, arm in enumerate(arms):
                    jobs.append(dict(job=job_name(task, arm, replicate, cohort), phase='aa' if cohort == 'aa' else 'primary',
                        cohort=cohort, task=task['name'], arm=arm, replicate=replicate, seed=seed,
                        pair_id=pair_id, pair_position=position, schedule_index=len(jobs)))
    if len({item['job'] for item in jobs}) != len(jobs):
        raise ValueError('Duplicate scheduled job')
    return jobs


def schedule(config, jobs=None):
    yield from (jobs if jobs is not None else config['jobs'])


def check_job_inventory(config, jobs, rows):
    """Explicit inventory permits sparse comparator repetitions, never missing cells."""
    expected = {job['job']: job for job in jobs}
    issues = []
    counts = Counter(row.get('job') for row in rows)
    if len(expected) != len(jobs):
        issues.append('Duplicate frozen jobs')
    issues += ['Missing cell:' + name for name in sorted(set(expected) - set(counts))]
    issues += ['Unexpected cell:' + str(name) for name in set(counts) - set(expected)]
    issues += ['Duplicate cell:' + str(name) for name, count in counts.items() if count != 1]
    for row in rows:
        job = expected.get(row.get('job'))
        if job is not None:
            for field in ('cohort', 'phase', 'task', 'arm', 'replicate', 'seed', 'pair_id', 'pair_position', 'schedule_index'):
                if row.get(field) != job[field]:
                    issues.append('Cell binding mismatch:' + job['job'] + ':' + field)
    return sorted(issues)


def cell_contract(config, task, arm):
    if arm not in POLICIES:
        return None
    result = dict(checks.CONTRACTS['PGM_EXPERIMENTAL'])
    result.update(policy='automatic', policy_version=VERSIONS[arm], epsilon=task.get('epsilon', config['epsilon']),
                  delta=task.get('delta', config['delta']), mode=task.get('mode', 'auto'))
    return result


def command(config, task, arm, replicate, folder, seed=None, job=None):
    if job is not None:
        if seed is not None and seed != job['seed']:
            raise ValueError('Conflicting seeds')
        seed = job['seed']
    outer = task.get('outer_seconds', config.get('budget_s', 20))
    if arm in POLICIES:
        if seed is None:
            raise ValueError('Frozen per-job seed required')
        cmd = [config['runtime_python'], '-m', 'pgm', '--input', task['model'], '--output', str(folder/'result.json'),
               '--budget', str(outer-.5), '--memory-mib', '3072', '--seed', str(seed),
               '--epsilon', task.get('epsilon', '1/200'), '--delta', task.get('delta', '1/1000000'),
               '--mode', task.get('mode', 'auto')]
        for variable, state in task.get('queries') or []:
            cmd += ['--query', f'{variable}:{state}']
        return cmd
    if arm not in COMPARATORS:
        raise ValueError('Unknown arm')
    return prior.command(config, task, arm, replicate, folder)


def launch_environment(config, arm):
    return environment(config, ROOT_KEYS.get(arm, 'baseline'))


def launch_supervisor(config, task, arm, replicate, folder, command, job=None):
    if job is None:
        raise ValueError('Frozen job required')
    env = launch_environment(config, arm)
    harness = Path(config['roots']['harness']['path'])
    root = Path(config['roots'][ROOT_KEYS.get(arm, 'baseline')]['path'])
    return [config['runtime_python'], str(harness/'benchmarks/external/strict_supervisor.py'),
        '--ledger', str(folder.parent.parent/'RECEIPTS.jsonl'), '--scope', 'query_performance9_'+job['cohort'],
        '--job', job['job'], '--timeout', str(task.get('outer_seconds', config.get('budget_s', 20))),
        '--mem-gib', '3', '--interval', '.01', '--cwd', str(root), '--stdout', str(folder/'stdout.log'),
        '--stderr', str(folder/'stderr.log'), '--env', 'PYTHONPATH='+env['PYTHONPATH'],
        '--env', 'PGM_NATIVE_CACHE='+env['PGM_NATIVE_CACHE'], '--', *command]


def supervise_command(config, cmd, job, folder, ledger, scope, timeout, root_key):
    env = environment(config, root_key)
    harness = Path(config['roots']['harness']['path'])
    root = Path(config['roots'][root_key]['path'])
    sup = [config['runtime_python'], str(harness/'benchmarks/external/strict_supervisor.py'),
           '--ledger', str(ledger), '--scope', scope, '--job', job, '--timeout', str(timeout),
           '--mem-gib', '3', '--interval', '.01', '--cwd', str(root), '--stdout', str(folder/'stdout.log'),
           '--stderr', str(folder/'stderr.log'), '--env', 'PYTHONPATH='+env['PYTHONPATH'],
           '--env', 'PGM_NATIVE_CACHE='+env['PGM_NATIVE_CACHE'], '--', *cmd]
    with (folder/'supervisor.log').open('xb') as stream:
        subprocess.run(sup, cwd=harness, env=environment(config, 'harness'), stdout=stream, stderr=stream, check=False)
    return sup


def supervised(config, task, arm, replicate, folder, ledger, scope, job):
    key = ROOT_KEYS.get(arm, 'baseline')
    env = environment(config, key)
    cmd = command(config, task, arm, replicate, folder, job['seed'])
    sup = launch_supervisor(config, task, arm, replicate, folder, cmd, job)
    # Setup has a separate receipt ledger but the same execution contract.
    sup[sup.index('--ledger')+1] = str(ledger)
    sup[sup.index('--scope')+1] = scope
    launch = dict(command=cmd, supervisor=sup, task=task, arm=arm, replicate=replicate, job=job,
                  launched_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                  identity_before_ok=True,
                  environment={k: env[k] for k in ('PYTHONPATH', 'PGM_NATIVE_CACHE', 'CC', 'CXX',
                      'PYTHONHASHSEED', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS')})
    atomic_json(folder/'launch.json', launch)
    with (folder/'supervisor.log').open('xb') as stream:
        subprocess.run(sup, cwd=config['roots']['harness']['path'], env=environment(config, 'harness'),
                       stdout=stream, stderr=stream, check=False)


def censored_runtime_failure(config, arm, receipt):
    """A failed libDAI process supplies no answer, even if it wrote MAR bytes."""
    rules = (config.get('protocol') or {}).get('output_validation') or {}
    return bool(rules.get('nonzero_exit_comparator') == 'censored_nonanswer'
        and arm in COMPARATORS and receipt.get('outcome') == 'NONZERO_EXIT'
        and type(receipt.get('returncode')) is int and receipt['returncode'] != 0
        and receipt.get('cleanup_unresolved') is False and receipt.get('group_empty_at_receipt') is True
        and receipt.get('nested_groups_live_at_receipt') == 0)


def read_cell(config, task, arm, replicate, folder, receipt, identity_ok, job=None):
    """Preserve existing exact geometry/resource readers, add immutable job binding."""
    if job is None:
        raise ValueError('Frozen job required')
    outer = task.get('outer_seconds', config.get('budget_s', 20))
    row = dict(job, original_task=task.get('original_task', task['name']), profile=task.get('profile', 'all20'),
        split='exposed_regression', family=task.get('family'), historical_group=task.get('historical_group'),
        model_sha256=task['model_sha256'], evidence_sha256=task['evidence_sha256'], query_sha256=task.get('query_sha256'),
        wall_s=receipt['wall_s'], budget_s=outer, receipt_outcome=receipt['outcome'], returncode=receipt['returncode'],
        peak_rss_bytes=receipt['peak_tree_rss_bytes'], cleanup_unresolved=receipt.get('cleanup_unresolved'),
        identity_ok=identity_ok, identity_before_ok=False, identity_after_ok=identity_ok, receipt_jid=receipt['jid'])
    try:
        launch = json.loads((folder/'launch.json').read_text())
        original_task = next((item for item in config.get('tasks_by_cohort', {}).get(job['cohort'], [])
                              if item['name'] == job['task']), task)
        # Reading a restored packet changes only file locations. Validate the
        # archived launch against its frozen original locations, not replay paths.
        launch_command = launch.get('command', [])
        if arm in POLICIES:
            original_folder = Path(launch_command[launch_command.index('--output')+1]).parent
        else:
            original_folder = Path(launch_command[3]).parent
        if (launch.get('job') != job or launch.get('task') != original_task or launch.get('arm') != arm
                or launch.get('replicate') != replicate or receipt.get('job') != job['job']
                or launch_command != command(config, original_task, arm, replicate, original_folder, job['seed'])):
            raise ValueError('Frozen launch/receipt binding mismatch')
        row['identity_before_ok'] = launch.get('identity_before_ok') is True
        row['identity_ok'] = bool(identity_ok and row['identity_before_ok'])
        if prior.censored_comparator(config, arm, receipt) or censored_runtime_failure(config, arm, receipt):
            row.update(prior.censored_fields(receipt))
        else:
            view = dict(config, budget_s=outer, pgm_allowance_s=outer-.5)
            row.update(prior.check_public_output(view, folder/'result.json', task, cell_contract(config, task, arm), receipt)
                       if arm in POLICIES else check_libdai_query(folder, task))
        if arm in POLICIES:
            raw = json.loads((folder/'result.json').read_text())
            for name in ('attempts', 'planning', 'dispatch', 'phase_timings', 'diagnostic_enclosures', 'query_diagnostics'):
                if name in raw:
                    row[name] = raw[name]
    except (OSError, ValueError, KeyError, StopIteration, TypeError, IndexError) as error:
        row.update(output_valid=False, contract_valid=False, all_queries_returned=False, validation_error=repr(error))
    row['complete_within_contract'] = bool(row['identity_ok'] and row.get('all_queries_returned') and row.get('output_valid')
        and row.get('contract_valid') and receipt['outcome'] == 'COMPLETED' and receipt['returncode'] == 0
        and receipt['wall_s'] <= outer and receipt.get('cleanup_unresolved') is False
        and receipt.get('group_empty_at_receipt') is True and receipt.get('nested_groups_live_at_receipt') == 0)
    row['converged_within_contract'] = row['complete_within_contract'] and (arm != 'LIBDAI_BP' or bool(row.get('converged')))
    row['artifact_sha256'] = {name: sha(folder/name) for name in ('launch.json', 'result.json', 'output.MAR', 'side.json',
        'stdout.log', 'stderr.log', 'supervisor.log') if (folder/name).is_file()}
    return row


def source_manifest(root):
    manifest = common.source_manifest(root)
    for name in HARNESS_NAMES:
        path = root/'benchmarks/external'/name
        if path.is_file():
            manifest[str(path.relative_to(root))] = sha(path)
    for name in ('PROTOCOL.md', 'BUDGET_DECLARATION.json', 'STATISTICS.md'):
        path = root/'documentation/performance/query_performance9'/name
        if path.is_file():
            manifest[str(path.relative_to(root))] = sha(path)
    return dict(sorted(manifest.items()))


def charged_seconds(paths):
    """One terminal receipt per jid; duplicate identities are a hard accounting error."""
    seen = set()
    total = 0.0
    for path in dict.fromkeys(map(str, paths)):
        for receipt in checks.receipts(path):
            jid = receipt['jid']
            wall = receipt['wall_s']
            if jid in seen or type(wall) not in (float, int) or not math.isfinite(wall) or wall < 0:
                raise ValueError('Duplicate or invalid charged receipt')
            seen.add(jid)
            total += wall
    return total


def verify_identity(config):
    for key, root in config['roots'].items():
        common.clean_tree(root['path'])
        if git(root['path'], 'rev-parse', 'HEAD') != root['commit'] or source_manifest(Path(root['path'])) != root['sources']:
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
    for relative, expected in config.get('normative_documents', {}).items():
        if sha(REPO/relative) != expected:
            raise RuntimeError('Normative document changed:'+relative)
    for path, record in config.get('archived_charge_ledgers', {}).items():
        if sha(path) != record['sha256']:
            raise RuntimeError('Frozen external charge ledger changed:'+path)
    setup_receipts = config.get('setup_receipts')
    if setup_receipts and sha(setup_receipts['original_path']) != setup_receipts['sha256']:
        raise RuntimeError('Frozen setup receipt ledger changed')
    for key, digest_key in (('runtime_python', 'python_sha256'), ('libdai_binary', 'libdai_sha256'),
                            ('libdai_qualification_path', 'libdai_qualification_sha256')):
        if sha(config[key]) != config[digest_key]:
            raise RuntimeError('Runtime changed:'+key)
    for key in ('CC', 'CXX'):
        if sha(config['compilers'][key]) != config['compilers'][key+'_sha256']:
            raise RuntimeError('Compiler changed')


def verify_input(task):
    for key in ('model', 'evidence'):
        if sha(task[key]) != task[key+'_sha256']:
            raise RuntimeError('Input changed:'+key+':'+task['name'])


def config_from_args(args):
    roots = {'baseline': Path(args.baseline_root).resolve(), 'candidate': Path(args.candidate_root).resolve(), 'harness': REPO}
    for key, expected in (('baseline', BASELINE_COMMIT), ('candidate', CANDIDATE_COMMIT)):
        if git(roots[key], 'rev-parse', 'HEAD') != expected:
            raise RuntimeError('Wrong frozen source:'+key)
    binary, qualification = Path(args.libdai).resolve(), Path(args.qualification).resolve()
    record = json.loads(qualification.read_text())
    if record.get('all_ok') is not True or record.get('binary_sha256') != sha(binary):
        raise RuntimeError('libDAI qualification does not bind binary')
    return dict(runtime_python=str(Path(sys.executable).absolute()), python_sha256=sha(Path(sys.executable).resolve()),
        roots={key: dict(path=str(path), native_cache=str(args.run_dir/'setup/native'/key), natives={}) for key, path in roots.items()},
        compilers=checks.resolve_compilers(), libdai_binary=str(binary), libdai_sha256=sha(binary),
        libdai_qualification_path=str(qualification), libdai_qualification_sha256=sha(qualification),
        protocol=json.loads(PROTOCOL_PATH.read_text()), protocol_sha256=sha(PROTOCOL_PATH), epsilon='1/200', delta='1/1000000',
        budget_s=20, scored_ceiling_s=21000, total_ceiling_s=24000, external_charge_ledgers=[str(p.resolve()) for p in args.charge_ledger])


def prepare_setup_task(target):
    """The public CLI binds adjacent model.evid bytes, as benchmark inputs do."""
    folder = target/'fixture'
    folder.mkdir()
    fixture = folder/'asym2.uai'
    shutil.copyfile(REPO/'tests/parity/fixtures/asym2.uai', fixture)
    evidence = Path(str(fixture)+'.evid')
    evidence.write_text('0\n')
    return dict(name='setup_asym2', model=str(fixture), evidence=str(evidence),
                model_sha256=sha(fixture), evidence_sha256=sha(evidence))


def setup(args):
    target = args.run_dir/'setup'
    if target.exists():
        raise RuntimeError('Setup exists; no silent retry')
    config = config_from_args(args)
    for root in config['roots'].values():
        common.clean_tree(root['path'])
    target.mkdir(parents=True)
    ledger = target/'RECEIPTS.jsonl'
    for key in ('baseline', 'candidate'):
        folder = target/(key+'_build'); folder.mkdir()
        script = ('import pgm.algorithms.structural.cex_executor as C,pgm.algorithms.structural.stream_float as S,'
                  'pgm.algorithms.response.heatbath_native as H; p=C.build(); C.load(p); q=S.build(); S._load_verified(q); H.build(); print("built")')
        if charged_seconds([ledger, *config['external_charge_ledgers']]) + 1800 > config['total_ceiling_s']:
            raise RuntimeError('Insufficient build allowance')
        supervise_command(config, [config['runtime_python'], '-c', script], 'setup-build-'+key, folder, ledger, 'query_performance9_setup', 1800, key)
        receipt = terminal_receipt(ledger, 'setup-build-'+key)
        if receipt['outcome'] != 'COMPLETED' or receipt['returncode'] != 0 or receipt.get('cleanup_unresolved') is not False:
            raise RuntimeError('Native build failed:'+key)
        config['roots'][key]['natives'] = common.native_manifest(config, key)
    task = prepare_setup_task(target)
    rows = []
    cards, _ = checks.metadata(task)
    coordinates = [[0, state] for state in range(cards[0])]
    query_task = dict(task, name='setup_asym2_query', queries=coordinates, requested_coordinates=coordinates,
        query_sha256=coordinate_hash(coordinates), requested_variables=[0], profile='setup_single8', outer_seconds=8)
    for selected, arms in ((task, ARMS), (query_task, PGM_ARMS)):
        for arm in arms:
            if charged_seconds([ledger, *config['external_charge_ledgers']]) + selected.get('outer_seconds', 20) > config['total_ceiling_s']:
                raise RuntimeError('Insufficient setup allowance')
            folder = target/(selected['name']+'_'+arm); folder.mkdir()
            job = dict(job=job_name(selected, arm, 1, 'setup'), phase='setup', cohort='setup', task=selected['name'], arm=arm,
                       replicate=1, seed=derived_seed(selected, 'setup', 1), pair_id='setup', pair_position=len(rows), schedule_index=len(rows))
            supervised(config, selected, arm, 1, folder, ledger, 'query_performance9_setup', job)
            row = read_cell(config, selected, arm, 1, folder, terminal_receipt(ledger, job['job']), True, job)
            atomic_json(folder/'cell.json', row); rows.append(row)
    config.update(smoke=rows, smoke_all_valid=all(row['complete_within_contract'] for row in rows))
    atomic_json(target/'SETUP.json', config)
    if not config['smoke_all_valid']:
        raise RuntimeError('Setup smoke failed')


def freeze(args):
    if (args.run_dir/'FREEZE.json').exists() or (args.run_dir/'JOBS.json').exists():
        raise RuntimeError('Freeze immutable')
    config = json.loads((args.run_dir/'setup/SETUP.json').read_text())
    if not config.get('smoke_all_valid') or config['protocol_sha256'] != sha(PROTOCOL_PATH):
        raise RuntimeError('Setup/protocol not qualified')
    required = ('run_query_performance9.py', 'analyze_query_performance9.py', 'replay_query_performance9.py',
                'performance_statistics9.py', 'QUERY_PERFORMANCE9_PLAN.json', 'QUERY_PERFORMANCE9_PLAN.md')
    if any(not (HERE/name).is_file() for name in required):
        raise RuntimeError('Required harness file absent')
    protocol = config['protocol']
    if (protocol.get('schema') != 'PGM_QUERY_PERFORMANCE_PLAN_9' or protocol.get('baseline_commit') != BASELINE_COMMIT
            or protocol.get('candidate_commit') != CANDIDATE_COMMIT or protocol.get('policy_versions') != VERSIONS
            or protocol.get('arms') != list(ARMS) or protocol.get('expected_cells') != 2748
            or protocol.get('budget', {}).get('total_seconds') != 24000
            or protocol.get('budget', {}).get('scored_seconds') != 21000):
        raise RuntimeError('Frozen protocol identity mismatch')
    for key, root in config['roots'].items():
        common.clean_tree(root['path'])
        root['commit'] = git(root['path'], 'rev-parse', 'HEAD')
        root['sources'] = source_manifest(Path(root['path']))
        if key != 'harness':
            expected = BASELINE_COMMIT if key == 'baseline' else CANDIDATE_COMMIT
            if root['commit'] != expected or git(root['path'], 'rev-parse', '--abbrev-ref', 'HEAD') != 'HEAD':
                raise RuntimeError('Engine must be pinned detached checkout:'+key)
            if common.native_manifest(config, key) != root['natives']:
                raise RuntimeError('Native changed after setup')
    tasks = {cohort: task_inventory(cohort) for cohort in COHORTS}
    tasks['aa'] = select_aa(tasks['all_marginal'])
    if [len(tasks[key]) for key in (*COHORTS, 'aa')] != [61, 60, 10, 8]:
        raise RuntimeError('Frozen task inventory count')
    strict_subset = [task for task in tasks['query'] if task.get('queries') is not None]
    if len(strict_subset) != 50:
        raise RuntimeError('Expected fifty strict-subset query contracts')
    for task in strict_subset:
        cards, evidence = checks.metadata(task)
        full = {(v, state) for v, card in enumerate(cards) if v not in evidence for state in range(card)}
        if not set(map(tuple, task['queries'])) < full:
            raise RuntimeError('Benefit panel contains a non-strict query')
    for cohort_tasks in tasks.values():
        for task in cohort_tasks:
            verify_input(task)
    jobs = build_jobs(tasks)
    if len(jobs) != 2748:
        raise RuntimeError('Frozen matrix mismatch')
    config.update(schema='PGM_QUERY_PERFORMANCE_9', tasks_by_cohort=tasks, expected_cells=len(jobs), arms=list(ARMS),
        replicates=list(range(1, 9)), comparator_replicates=[1, 5], pgm_allowance_s=19.5, memory_mib=3072,
        frozen_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        contracts={arm: cell_contract(config, {}, arm) for arm in POLICIES},
        harness_files={name: sha(HERE/name) for name in HARNESS_NAMES if (HERE/name).is_file()},
        input_manifests={name: sha(HERE/name) for name in common.MANIFEST_NAMES},
        normative_documents={str(path.relative_to(REPO)): sha(path) for path in (
            REPO/'documentation/performance/query_performance9/PROTOCOL.md',
            REPO/'documentation/performance/query_performance9/BUDGET_DECLARATION.json')},
        setup_sha256=sha(args.run_dir/'setup/SETUP.json'),
        host=dict(platform=platform.platform(), machine=platform.machine(), python=sys.version),
        dependencies=subprocess.check_output([config['runtime_python'], '-m', 'pip', 'freeze'], text=True).splitlines())
    atomic_json(args.run_dir/'JOBS.json', dict(schema='PGM_QUERY_PERFORMANCE_JOBS_9', jobs=jobs))
    config['jobs_sha256'] = sha(args.run_dir/'JOBS.json')
    common.archive_native_artifacts(config, args.run_dir)
    archive_charge_ledgers(config, args.run_dir)
    verify_identity(config)
    atomic_json(args.run_dir/'FREEZE.json', config)
    print(json.dumps(dict(frozen=True, cells=len(jobs), commits={k: v['commit'] for k, v in config['roots'].items()})), flush=True)


def archive_charge_ledgers(config, run_dir):
    """Freeze actual pre-scoring charges in a packet-portable form."""
    target = run_dir/'charge_ledgers'
    target.mkdir()
    config['archived_charge_ledgers'] = {}
    for original in config['external_charge_ledgers']:
        path = Path(original)
        expected = sha(path)
        saved = target/(expected+'_'+path.name)
        if not saved.exists():
            shutil.copyfile(path, saved)
        if sha(saved) != expected:
            raise RuntimeError('Charge ledger archive copy differs')
        config['archived_charge_ledgers'][str(path)] = dict(path=str(saved.relative_to(run_dir)), sha256=expected)
    path = run_dir/'setup/RECEIPTS.jsonl'
    config['setup_receipts'] = dict(path='setup/RECEIPTS.jsonl', original_path=str(path), sha256=sha(path))
    # Check duplicate IDs across all pre-scoring costs before admitting cells.
    config['pre_scoring_charged_s'] = charged_seconds([path, *config['external_charge_ledgers']])
    if config['pre_scoring_charged_s'] > config['total_ceiling_s']:
        raise RuntimeError('Pre-scoring charge already exceeds total ceiling')


def load_jobs(run_dir, config):
    if sha(run_dir/'JOBS.json') != config['jobs_sha256']:
        raise RuntimeError('Frozen jobs changed')
    packet = json.loads((run_dir/'JOBS.json').read_text())
    jobs = packet['jobs']
    if packet.get('schema') != 'PGM_QUERY_PERFORMANCE_JOBS_9' or jobs != build_jobs(config['tasks_by_cohort']):
        raise RuntimeError('Frozen jobs do not match deterministic recipe')
    return jobs


def check_execution_prefix(jobs, completed_jobs, receipts):
    """Continuation may only start after the exact already executed prefix."""
    names = [job['job'] for job in jobs]
    completed = list(completed_jobs)
    if len(set(completed)) != len(completed) or set(completed) != set(names[:len(completed)]):
        raise RuntimeError('Completed cells are not the frozen schedule prefix')
    receipt_names = [receipt.get('job') for receipt in receipts]
    if receipt_names != names[:len(receipt_names)]:
        raise RuntimeError('Receipts do not follow the frozen schedule prefix')
    # A terminal receipt without its row is an interrupted launch, never an
    # invitation to retry. The caller reports that pending folder explicitly.
    if len(receipt_names) not in (len(completed), len(completed)+1):
        raise RuntimeError('Receipt/cell prefix differs')


def run(args):
    config = json.loads((args.run_dir/'FREEZE.json').read_text())
    verify_identity(config)
    if str(Path(sys.executable).absolute()) != config['runtime_python']:
        raise RuntimeError('Use frozen interpreter')
    jobs = load_jobs(args.run_dir, config)
    ledger = args.run_dir/'RECEIPTS.jsonl'
    existing = list((args.run_dir/'runs').glob('*/cell.json'))
    if (existing or checks.receipts(ledger)) and not args.continue_run:
        raise RuntimeError('Existing execution: explicit --continue-run required; no cell is retried')
    check_execution_prefix(jobs, [json.loads(path.read_text())['job'] for path in existing], checks.receipts(ledger))
    task_maps = {cohort: {task['name']: task for task in tasks} for cohort, tasks in config['tasks_by_cohort'].items()}
    executed = 0
    for job in jobs:
        folder = args.run_dir/'runs'/job['job']
        if (folder/'cell.json').exists():
            row = json.loads((folder/'cell.json').read_text())
            receipt = terminal_receipt(ledger, job['job'])
            if check_job_inventory(config, [job], [row]) or row.get('identity_ok') is not True or row.get('receipt_jid') != receipt['jid']:
                raise RuntimeError('Invalid existing cell:'+job['job'])
            for name, expected in row['artifact_sha256'].items():
                if Path(name).name != name or sha(folder/name) != expected:
                    raise RuntimeError('Prior artifact changed')
            continue
        if folder.exists() or any(r.get('job') == job['job'] for r in checks.receipts(ledger)):
            raise RuntimeError('Incomplete prior launch requires adjudication; never retry:'+job['job'])
        if args.cohort and job['cohort'] != args.cohort:
            if executed:
                break
            raise RuntimeError('Requested cohort cannot skip the first pending frozen job:'+job['job'])
        task = task_maps[job['cohort']][job['task']]
        verify_identity(config); verify_input(task)
        scored = charged_seconds([ledger])
        total = charged_seconds([ledger, args.run_dir/'setup/RECEIPTS.jsonl', *config['external_charge_ledgers']])
        allowance = task.get('outer_seconds', 20)
        if scored + allowance > config['scored_ceiling_s'] or total + allowance > config['total_ceiling_s']:
            atomic_json(args.run_dir/'BUDGET_STOP.json', dict(status='INCOMPLETE', scored_s=scored, charged_s=total, next_job=job['job']))
            return 2
        folder.mkdir(parents=True)
        supervised(config, task, job['arm'], job['replicate'], folder, ledger, 'query_performance9_'+job['cohort'], job)
        receipt = terminal_receipt(ledger, job['job'])
        error = None
        try:
            verify_identity(config); verify_input(task)
        except (OSError, ValueError, RuntimeError) as exc:
            error = repr(exc)
        row = read_cell(config, task, job['arm'], job['replicate'], folder, receipt, error is None, job)
        if error:
            row['identity_error'] = error
        atomic_json(folder/'cell.json', row)
        print(json.dumps({key: row.get(key) for key in ('job', 'complete_within_contract', 'solver_outcome', 'wall_s', 'guarantee', 'validation_error')}), flush=True)
        if error:
            raise RuntimeError('Identity changed; experiment stopped')
        executed += 1
        if args.max_cells and executed >= args.max_cells:
            return 0
    rows = [json.loads(path.read_text()) for path in sorted((args.run_dir/'runs').glob('*/cell.json'))]
    atomic_json(args.run_dir/'CELLS.json', rows)
    atomic_json(args.run_dir/'RUN_RETURN.json', dict(cells=len(rows), expected=config['expected_cells'],
        charged_s=charged_seconds([ledger, args.run_dir/'setup/RECEIPTS.jsonl', *config['external_charge_ledgers']]),
        inventory_issues=check_job_inventory(config, jobs, rows)))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('setup', 'freeze', 'run', 'verify'))
    parser.add_argument('--run-dir', type=Path, required=True)
    parser.add_argument('--cohort', choices=(*COHORTS, 'aa'))
    parser.add_argument('--baseline-root')
    parser.add_argument('--candidate-root')
    parser.add_argument('--libdai', default=os.environ.get('PGM_LIBDAI'))
    parser.add_argument('--qualification', default=os.environ.get('PGM_LIBDAI_QUALIFICATION'))
    parser.add_argument('--charge-ledger', type=Path, action='append', default=[])
    parser.add_argument('--continue-run', action='store_true')
    parser.add_argument('--max-cells', type=int)
    args = parser.parse_args(argv)
    args.run_dir = args.run_dir.expanduser().resolve()
    if args.max_cells is not None and args.max_cells <= 0:
        parser.error('--max-cells must be positive')
    with exclusive_run(args.run_dir):
        if args.action == 'verify':
            config = json.loads((args.run_dir/'FREEZE.json').read_text()); verify_identity(config); load_jobs(args.run_dir, config)
            return 0
        return globals()[args.action](args)


if __name__ == '__main__':
    raise SystemExit(main())
