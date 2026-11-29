#!/usr/bin/env python3
"""Frozen, serial A/A/C diagnostic of the round-7 preservation HOLD.

This runs the unchanged public CLI. It does not confer release eligibility.
Setup verifies already-built native caches; it never builds or benchmarks them.
"""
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
    from . import run_query_projection7 as inherited
    from . import run_performance4 as common
    from .query_reader5 import check_public_output
else:
    import run_query_projection7 as inherited
    import run_performance4 as common
    from query_reader5 import check_public_output

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PLAN = REPO / 'documentation/query-adaptive-round7-investigation/PLAN.json'
BASELINE = 'b26959890dcf75c1fa72f822d31482655d4dad39'
CANDIDATE = '00e3c24e82e0f2aded73a0cdc6550bf9435c6067'
ARMS = ('A', 'B', 'C')
VERSIONS = {'A': 'structural-portfolio-7', 'B': 'structural-portfolio-7', 'C': 'structural-portfolio-8'}
HARNESS_NAMES = tuple(sorted(set(inherited.HARNESS_NAMES) | {
    'run_regression7.py', 'analyze_regression7.py', 'query_reader5.py',
    'fixed_work_regression7.py', 'run_fixed_work_regression7.py'}))
sha = common.sha
atomic_json = common.atomic_json


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def build_inventory(plan):
    """Select only already-bound external inputs and committed query contracts."""
    spec = plan['timed_diagnostic']
    full = {t['name']: t for t in inherited.task_inventory('all_marginal')}
    queries = {t['name']: t for t in inherited.task_inventory('query')}
    bindings = plan['input_bindings']
    if sha(REPO / bindings['source']) != bindings['source_sha256']:
        raise ValueError('Declared input binding source changed')
    for cohort, lookup in (('all_marginal', full), ('query', queries)):
        for binding in bindings[cohort]:
            actual = inherited.input_binding(lookup[binding['name']])
            if any(actual.get(key) != value for key, value in binding.items()):
                raise ValueError('Declared input/query binding differs: ' + binding['name'])
    names = spec['loss_models'] + [spec['sentinel']] + spec['query_guards']
    if len(names) != len(set(names)):
        raise ValueError('Duplicate requested task')
    tasks = []
    for name in names:
        task = dict((full if name in spec['loss_models'] else queries)[name])
        task.setdefault('outer_seconds', 20)
        task.setdefault('pgm_seconds', task['outer_seconds'] - .5)
        task.setdefault('epsilon', '1/200'); task.setdefault('delta', '1/1000000')
        task.setdefault('mode', 'auto'); task.setdefault('profile', 'all20')
        tasks.append(task)
    jobs = []
    def append(task, arm, block, seed, position, cohort):
        jobs.append(dict(index=len(jobs), task=task, arm=arm, block=block, seed=seed,
                         position=position, cohort=cohort,
                         job=f'{task}__{arm}__b{block}_s{seed}'))
    for block in spec['blocks']:
        for name in spec['loss_models']:
            for position, arm in enumerate(block['order'], 1):
                append(name, arm, block['id'], block['seed'], position, 'loss_models')
    for block in spec['blocks']:
        for position, arm in enumerate(block['order'], 1):
            append(spec['sentinel'], arm, block['id'], block['seed'], position, 'sentinel')
    for seed in spec['query_guard_seeds']:
        for name in spec['query_guards']:
            for position, arm in enumerate(('A', 'C') if seed == 1 else ('C', 'A'), 1):
                append(name, arm, seed, seed, position, 'query_guard')
    if len(jobs) != spec['expected_cells'] or len({j['job'] for j in jobs}) != len(jobs):
        raise ValueError('Wrong or duplicate diagnostic matrix')
    # The declared job array is authoritative. Independently check its exact
    # balanced design and contract against inherited bound tasks, then retain
    # every declared field and its explicit identity in the executable freeze.
    declared = spec['jobs']; task_map = {t['name']: t for t in tasks}
    if len(declared) != len(jobs): raise ValueError('Declared job count differs')
    normalized = []
    for expected, actual in zip(jobs, declared):
        task = task_map[expected['task']]
        fields = dict(task=expected['task'], arm=expected['arm'], block=expected['block'], seed=expected['seed'],
            slot=expected['position'], sequence=expected['index'] + 1,
            group='primary' if expected['cohort'] == 'loss_models' else expected['cohort'],
            inventory='all_marginal' if expected['cohort'] == 'loss_models' else 'query',
            outer_seconds=task['outer_seconds'], pgm_seconds=task['pgm_seconds'])
        if any(actual.get(key) != value for key, value in fields.items()):
            raise ValueError('Declared job order/contract differs from design: ' + str(actual))
        normalized.append(dict(actual, index=actual['sequence'] - 1, position=actual['slot'],
            cohort=expected['cohort'], job=actual['id']))
    jobs = normalized
    if len({j['job'] for j in jobs}) != len(jobs): raise ValueError('Duplicate declared job ID')
    for job in jobs:
        if Path(job['job']).name != job['job'] or job['arm'] not in ARMS:
            raise ValueError('Unsafe job')
    return tasks, jobs


def contract(task, arm):
    return dict(inherited.checks.CONTRACTS['PGM_EXPERIMENTAL'], policy='automatic',
                policy_version=VERSIONS[arm], epsilon=task['epsilon'], delta=task['delta'], mode=task['mode'])


def command(config, task, job, folder):
    cmd = [config['runtime_python'], '-m', 'pgm', '--input', task['model'],
           '--output', str(folder / 'result.json'), '--budget', str(task['pgm_seconds']),
           '--memory-mib', '3072', '--seed', str(job['seed']), '--epsilon', task['epsilon'],
           '--delta', task['delta'], '--mode', task['mode']]
    if task.get('queries') is not None:
        for variable, state in task['queries']:
            cmd += ['--query', f'{variable}:{state}']
    return cmd


def launch_environment(config, arm):
    env = common.environment(config, arm)
    return {key: env[key] for key in ('PYTHONPATH', 'PGM_NATIVE_CACHE', 'CC', 'CXX',
            'PYTHONHASHSEED', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
            'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')}


def supervisor_command(config, task, job, folder, ledger):
    cmd = [config['runtime_python'], str(Path(config['harness_root']) / 'benchmarks/external/strict_supervisor.py'),
           '--ledger', str(ledger), '--scope', 'regression7_timed', '--job', job['job'],
           '--timeout', str(task['outer_seconds']), '--mem-gib', '3', '--interval', '.01',
           '--cwd', config['roots'][job['arm']]['path'], '--stdout', str(folder / 'stdout.log'),
           '--stderr', str(folder / 'stderr.log')]
    for key, value in launch_environment(config, job['arm']).items():
        cmd += ['--env', key + '=' + value]
    return cmd + ['--', *command(config, task, job, folder)]


def identity(config):
    """Hash each arm independently, including separate native caches."""
    observed = {}
    for arm, root in config['roots'].items():
        common.clean_tree(root['path'])
        observed[arm] = dict(commit=common.git(root['path'], 'rev-parse', 'HEAD'),
            sources=inherited.source_manifest(Path(root['path'])),
            natives={path: sha(path) for path in root['natives']})
        expected = {key: root[key] for key in ('commit', 'sources', 'natives')}
        if observed[arm] != expected:
            raise RuntimeError('Source/native identity changed: ' + arm)
    common.clean_tree(config['harness_root'])
    if common.git(config['harness_root'], 'rev-parse', 'HEAD') != config['harness_commit']:
        raise RuntimeError('Harness commit changed')
    for name, expected in config['harness_files'].items():
        if sha(Path(config['harness_root']) / name) != expected:
            raise RuntimeError('Harness changed: ' + name)
    if sha(Path(config['runtime_python']).resolve()) != config['python_sha256']:
        raise RuntimeError('Interpreter changed')
    for key in ('CC', 'CXX'):
        if sha(config['compilers'][key]) != config['compilers'][key + '_sha256']:
            raise RuntimeError('Compiler changed')
    return dict(roots=observed, harness_commit=config['harness_commit'],
                harness_files=config['harness_files'], python_sha256=config['python_sha256'])


def verify_task(task):
    if any(sha(task[k]) != task[k + '_sha256'] for k in ('model', 'evidence')):
        raise RuntimeError('Input bytes changed: ' + task['name'])
    if task.get('requested_coordinates') is not None:
        if inherited.coordinate_hash(task['requested_coordinates']) != task['query_sha256']:
            raise RuntimeError('Query binding changed')


def setup(args):
    target = args.run_dir / 'setup'
    if (target / 'SETUP.json').exists():
        raise RuntimeError('Setup exists')
    roots = {arm: dict(path=str(getattr(args, 'root_' + arm.lower()).resolve()),
                      native_cache=str(getattr(args, 'cache_' + arm.lower()).resolve())) for arm in ARMS}
    if len({r['path'] for r in roots.values()}) != 3 or len({r['native_cache'] for r in roots.values()}) != 3:
        raise ValueError('A, B and C require distinct source roots and native caches')
    config = dict(runtime_python=str(Path(sys.executable).absolute()),
                  python_sha256=sha(Path(sys.executable).resolve()), roots=roots,
                  compilers=inherited.checks.resolve_compilers(), harness_root=str(REPO))
    target.mkdir(parents=True, exist_ok=True)
    for arm, root in roots.items():
        common.clean_tree(root['path'])
        root['commit'] = common.git(root['path'], 'rev-parse', 'HEAD')
        if root['commit'] != (CANDIDATE if arm == 'C' else BASELINE):
            raise RuntimeError('Wrong arm commit: ' + arm)
        if common.git(root['path'], 'rev-parse', '--abbrev-ref', 'HEAD') != 'HEAD':
            raise RuntimeError('Arm must be detached: ' + arm)
        root['sources'] = inherited.source_manifest(Path(root['path']))
        root['natives'] = common.native_manifest(config, arm)
    config['setup_kind'] = 'identity/native verification only; no inference or native build'
    atomic_json(target / 'SETUP.json', config)


def freeze(args):
    if (args.run_dir / 'FREEZE.json').exists():
        raise RuntimeError('Freeze is immutable')
    config = json.loads((args.run_dir / 'setup/SETUP.json').read_text())
    plan = json.loads(PLAN.read_text())
    tasks, jobs = build_inventory(plan)
    common.clean_tree(REPO)
    config.update(schema='PGM_REGRESSION7_DIAGNOSTIC_1', plan=plan, plan_sha256=sha(PLAN),
        harness_commit=common.git(REPO, 'rev-parse', 'HEAD'),
        harness_files={str((HERE / name).relative_to(REPO)): sha(HERE / name) for name in HARNESS_NAMES},
        tasks=tasks, jobs=jobs, expected_cells=len(jobs),
        scored_ceiling_s=plan['timed_diagnostic']['ceiling_s'],
        protocol={'output_validation': json.loads(inherited.PROTOCOL_PATH.read_text())['output_validation']},
        historical_integration_status='HOLD_UNCHANGED', release='NOT_A_RELEASE_EXPERIMENT',
        frozen_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        host={'platform': platform.platform(), 'machine': platform.machine(), 'python': sys.version},
        dependencies=subprocess.check_output([config['runtime_python'], '-m', 'pip', 'freeze'], text=True).splitlines())
    config['harness_files'][str(PLAN.relative_to(REPO))] = sha(PLAN)
    for name in ('PROTOCOL.md', 'BUDGET_DECLARATION.json', 'BUDGET_AMENDMENT_1.json'):
        path = PLAN.parent / name
        config['harness_files'][str(path.relative_to(REPO))] = sha(path)
    config['setup_sha256'] = sha(args.run_dir / 'setup/SETUP.json')
    for task in tasks:
        verify_task(task)
    config['frozen_identity_sha256'] = digest(identity(config))
    # Self-contained input/native bytes, without invoking or requiring libDAI.
    artifacts = args.run_dir / 'artifacts'; artifacts.mkdir()
    paths = {path for root in config['roots'].values() for path in root['natives']}
    paths |= {task[key] for task in tasks for key in ('model', 'evidence')}
    config['archived_artifacts'] = {}
    for source in sorted(paths):
        target = artifacts / (sha(source) + '_' + Path(source).name)
        if not target.exists():
            shutil.copyfile(source, target)
        config['archived_artifacts'][source] = dict(path=str(target.relative_to(args.run_dir)), sha256=sha(target))
    atomic_json(args.run_dir / 'FREEZE.json', config)
    print(json.dumps(dict(frozen=True, cells=len(jobs), release=config['release'])), flush=True)


def receipt_ok(receipt, outer):
    return (receipt.get('outcome') == 'COMPLETED' and receipt.get('returncode') == 0
            and type(receipt.get('wall_s')) in (int, float) and 0 <= receipt['wall_s'] <= outer
            and receipt.get('cleanup_unresolved') is False and receipt.get('group_empty_at_receipt') is True
            and receipt.get('nested_groups_live_at_receipt') == 0)


def read_cell(config, task, job, folder, receipt, identity_ok):
    row = dict(job, model_sha256=task['model_sha256'], evidence_sha256=task['evidence_sha256'],
        query_sha256=task.get('query_sha256'), wall_s=receipt['wall_s'], budget_s=task['outer_seconds'],
        receipt_outcome=receipt['outcome'], returncode=receipt['returncode'],
        receipt_jid=receipt['jid'], peak_rss_bytes=receipt['peak_tree_rss_bytes'], identity_ok=identity_ok)
    try:
        view = dict(config, budget_s=task['outer_seconds'], pgm_allowance_s=task['pgm_seconds'])
        row.update(check_public_output(view, folder / 'result.json', task, contract(task, job['arm']), receipt))
    except (OSError, ValueError, KeyError, TypeError, StopIteration) as exc:
        row.update(output_valid=False, contract_valid=False, all_queries_returned=False, validation_error=repr(exc))
    row['complete_within_contract'] = bool(identity_ok and row.get('all_queries_returned')
        and row.get('output_valid') and row.get('contract_valid') and receipt_ok(receipt, task['outer_seconds']))
    row['artifact_sha256'] = {name: sha(folder / name) for name in ('launch.json', 'result.json',
        'stdout.log', 'stderr.log', 'supervisor.log', 'identity_before.json', 'identity_after.json') if (folder / name).is_file()}
    return row


def run(args):
    config = json.loads((args.run_dir / 'FREEZE.json').read_text()); identity(config)
    if str(Path(sys.executable).absolute()) != config['runtime_python']:
        raise RuntimeError('Use frozen interpreter')
    tasks = {t['name']: t for t in config['tasks']}; ledger = args.run_dir / 'RECEIPTS.jsonl'; executed = 0
    for job in config['jobs']:
        task = tasks[job['task']]; folder = args.run_dir / 'runs' / job['job']
        if (folder / 'cell.json').exists():
            row = json.loads((folder / 'cell.json').read_text())
            receipt = common.terminal_receipt(ledger, job['job'])
            if any(row.get(k) != v for k, v in job.items()) or row.get('receipt_jid') != receipt['jid'] or row.get('identity_ok') is not True:
                raise RuntimeError('Invalid prior cell')
            for name, expected in row['artifact_sha256'].items():
                if Path(name).name != name or sha(folder / name) != expected:
                    raise RuntimeError('Prior artifact changed')
            continue
        verify_task(task)
        before = identity(config)
        if folder.exists():
            # An interrupted driver may recover a finished supervisor receipt,
            # never launch a second cell under the same identity.
            receipt = common.terminal_receipt(ledger, job['job'])
            launch = json.loads((folder / 'launch.json').read_text())
            if launch['job'] != job or launch['task'] != task:
                raise RuntimeError('Prior launch mismatch')
        else:
            charge = sum(r['wall_s'] for r in inherited.checks.receipts(ledger))
            if charge + task['outer_seconds'] > config['scored_ceiling_s']:
                atomic_json(args.run_dir / 'BUDGET_STOP.json', dict(status='INCOMPLETE', charged_s=charge, next_job=job))
                break
            folder.mkdir(parents=True)
            atomic_json(folder / 'identity_before.json', dict(identity_sha256=digest(before), identity=before))
            cmd = supervisor_command(config, task, job, folder, ledger)
            atomic_json(folder / 'launch.json', dict(job=job, task=task, command=command(config, task, job, folder),
                supervisor=cmd, environment=launch_environment(config, job['arm']),
                launched_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())))
            with (folder / 'supervisor.log').open('ab') as log:
                subprocess.run(cmd, cwd=config['roots'][job['arm']]['path'], env=common.environment(config, job['arm']), stdout=log, stderr=log)
            receipt = common.terminal_receipt(ledger, job['job'])
        error = None
        try:
            verify_task(task); after = identity(config)
            atomic_json(folder / 'identity_after.json', dict(identity_sha256=digest(after), identity=after))
        except (OSError, ValueError, RuntimeError) as exc:
            error = repr(exc)
            atomic_json(folder / 'identity_after.json', dict(error=error))
        row = read_cell(config, task, job, folder, receipt, error is None)
        if error: row['identity_error'] = error
        atomic_json(folder / 'cell.json', row)
        print(json.dumps({key: row.get(key) for key in ('job', 'complete_within_contract', 'published', 'solver_outcome', 'wall_s', 'validation_error')}), flush=True)
        if error: raise RuntimeError('Identity changed; diagnostic stopped')
        executed += 1
        if args.max_cells and executed >= args.max_cells: break
    rows = [json.loads(p.read_text()) for p in sorted((args.run_dir / 'runs').glob('*/cell.json'))]
    atomic_json(args.run_dir / 'CELLS.json', rows)
    atomic_json(args.run_dir / 'RUN_RETURN.json', dict(cells=len(rows), expected=config['expected_cells'],
        charged_s=sum(r['wall_s'] for r in inherited.checks.receipts(ledger))))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('setup', 'freeze', 'run', 'analyze', 'replay'))
    parser.add_argument('--run-dir', required=True, type=Path)
    parser.add_argument('--output-dir', type=Path)
    parser.add_argument('--max-cells', type=int)
    for arm in ARMS:
        parser.add_argument('--root-' + arm.lower(), type=Path)
        parser.add_argument('--cache-' + arm.lower(), type=Path)
    args = parser.parse_args(argv); args.run_dir = args.run_dir.expanduser().resolve()
    if args.max_cells is not None and args.max_cells <= 0: parser.error('--max-cells must be positive')
    if args.action == 'setup' and any(getattr(args, name + '_' + arm.lower()) is None for arm in ARMS for name in ('root', 'cache')):
        parser.error('setup requires three roots and three caches')
    if args.action in ('analyze', 'replay'):
        if __package__: from . import analyze_regression7 as analyzer
        else: import analyze_regression7 as analyzer
        return analyzer.main([str(args.run_dir), *(['--output-dir', str(args.output_dir)] if args.output_dir else []), *(['--replay'] if args.action == 'replay' else [])])
    with common.exclusive_run(args.run_dir):
        return globals()[args.action](args)


if __name__ == '__main__':
    raise SystemExit(main())
