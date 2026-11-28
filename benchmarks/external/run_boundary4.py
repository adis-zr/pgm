#!/usr/bin/env python3
"""Run the separately frozen eight-cell BN_13 inner-deadline intervention.

Reuse the immutable development source closure, not this checkout's engine.
This writes no primary or original-development files and makes no release claim.
"""
from __future__ import annotations
import argparse
import copy
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PLAN = REPO / 'documentation/performance/round4/BN13_BOUNDARY_DECLARATION.json'


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def scheduled_cells(plan):
    cells = []
    for repeat in plan['replicates']:
        for index, policy in enumerate(plan['policies']):
            pair = ['BASE_' + policy.upper(), 'PGM_' + policy.upper()]
            if not (index + repeat) % 2: pair.reverse()
            cells.extend(dict(task=plan['task'], arm=arm, replicate=repeat) for arm in pair)
    if (plan['task'] != 'BN_13' or plan['policies'] != ['accepted', 'automatic']
            or plan['replicates'] != [1, 2] or len(cells) != plan['cells'] or len(cells) != 8
            or {cell['arm'] for cell in cells} != set(plan['arms'])
            or len({(cell['task'], cell['arm'], cell['replicate']) for cell in cells}) != 8):
        raise ValueError('Boundary declaration differs from the fixed eight-cell intervention')
    return cells


def load_frozen_modules(source):
    scripts = Path(source['roots']['candidate']['path']) / 'benchmarks/external'
    names = ('run_performance4', 'analyze_performance4', 'run_suite', 'benchmark_validity')
    for name in names:
        filename = name + '.py'
        if sha(scripts / filename) != source['harness_files'][filename]:
            raise RuntimeError('Frozen diagnostic dependency changed: ' + filename)
        sys.modules.pop(name, None)
    sys.path.insert(0, str(scripts))
    runner = importlib.import_module('run_performance4')
    analyzer = importlib.import_module('analyze_performance4')
    if runner.HERE.resolve() != scripts.resolve() or analyzer.h.REPO.resolve() != scripts.parent.parent.resolve():
        raise RuntimeError('Imported runner or validator from a different source checkout')
    return runner, analyzer


def diagnostic_command(runner, config, task, arm, repeat, folder):
    if arm not in config['diagnostic_plan']['arms']:
        raise ValueError('Not a declared boundary arm')
    command = runner.command(config, task, arm, repeat, folder)
    index = command.index('--budget')
    if command[index + 1] != '19.5':
        raise RuntimeError('Inherited command contract changed')
    command[index + 1] = str(config['pgm_allowance_s'])
    return command


def verify(config, runner):
    if sha(config['source_development_freeze_path']) != config['source_development_freeze_sha256']:
        raise RuntimeError('Source development freeze changed')
    runner.verify_identity(config['source_config'])
    for path, digest in config['diagnostic_files'].items():
        if sha(path) != digest:
            raise RuntimeError('Boundary helper/declaration changed: ' + path)
    if str(Path(sys.executable).absolute()) != config['runtime_python']:
        raise RuntimeError('Use the frozen interpreter')
    for task in config['tasks']:
        for field in ('model', 'evidence'):
            if sha(task[field]) != task[field + '_sha256']:
                raise RuntimeError('Boundary input bytes changed')


def freeze(args, source, runner):
    target = args.run_dir / 'BOUNDARY_FREEZE.json'
    if target.exists() or args.run_dir == args.development_freeze.parent:
        raise RuntimeError('Use a new separate boundary directory; freeze is immutable')
    plan = json.loads(PLAN.read_text()); cells = scheduled_cells(plan)
    if plan['contract'] != dict(outer_seconds=20, pgm_seconds=9.5, memory_mib=3072,
                               epsilon='1/200', delta='1/1000000', grace_seconds=0):
        raise RuntimeError('Boundary contract changed')
    if (source.get('schema') != 'PGM_EXTERNAL_DEVELOPMENT_4'
            or source['roots']['baseline']['commit'] != plan['baseline_commit']
            or source['roots']['candidate']['commit'] != plan['candidate_commit']):
        raise RuntimeError('Boundary diagnostic requires the declared immutable development arms')
    ceiling = plan['budget']['development_ceiling_seconds']
    if args.charged_before is None or not math.isfinite(args.charged_before) or not 0 <= args.charged_before <= ceiling - 160:
        raise RuntimeError('Reserve all eight outer cells within the development ceiling before freezing')
    commit = runner.git(REPO, 'rev-parse', 'HEAD')
    files = [Path(__file__).resolve(), PLAN.resolve()]
    for path in files:
        relative = str(path.relative_to(REPO))
        committed = subprocess.check_output(['git', 'show', commit + ':' + relative], cwd=REPO)
        if hashlib.sha256(committed).hexdigest() != sha(path):
            raise RuntimeError('Commit the exact boundary helper/declaration before freezing')
    config = copy.deepcopy(source)
    task = next(task for task in source['tasks'] if task['name'] == plan['task'])
    config.update(schema='PGM_BN13_BOUNDARY_FREEZE_4', source_config=source,
        source_development_freeze_path=str(args.development_freeze), source_development_freeze_sha256=sha(args.development_freeze),
        diagnostic_commit=commit, diagnostic_files={str(path): sha(path) for path in files},
        diagnostic_plan=plan, cells=cells, tasks=[task], expected_cells=8, arms=plan['arms'],
        budget_s=20, pgm_allowance_s=9.5, diagnostic_ceiling_s=160,
        development_charge_before_s=args.charged_before, development_ceiling_s=ceiling,
        contracts={arm: dict(source['contracts'][arm], diagnostic_cli_allowance_s=9.5) for arm in plan['arms']},
        interpretation=plan['outcome'], primary_scored=False)
    # The inherited validation rules stay intact, but the public clock allowance
    # and explicit diagnostic contract are 9.5 seconds for both source versions.
    config['protocol'] = dict(schema='PGM_BOUNDARY_DIAGNOSTIC_PROTOCOL_4',
        output_validation=copy.deepcopy(source['protocol']['output_validation']),
        contract=plan['contract'], diagnostic_intervention=plan)
    verify(config, runner)
    runner.atomic_json(target, config)


def supervised(config, runner, task, arm, repeat, folder, ledger):
    env = runner.environment(config, runner.ROOT_KEYS[arm])
    candidate = Path(config['roots']['candidate']['path'])
    command = diagnostic_command(runner, config, task, arm, repeat, folder)
    supervisor = [config['runtime_python'], str(candidate / 'benchmarks/external/strict_supervisor.py'),
        '--ledger', str(ledger), '--scope', 'performance_round4_boundary_diagnostic', '--job', runner.job_name(task, arm, repeat),
        '--timeout', '20', '--mem-gib', '3', '--interval', '0.01', '--cwd', str(candidate),
        '--stdout', str(folder / 'stdout.log'), '--stderr', str(folder / 'stderr.log'),
        '--env', 'PYTHONPATH=' + env['PYTHONPATH'], '--env', 'PGM_NATIVE_CACHE=' + env['PGM_NATIVE_CACHE'], '--', *command]
    runner.atomic_json(folder / 'launch.json', dict(command=command, supervisor=supervisor, task=task, arm=arm, replicate=repeat,
        contract=config['diagnostic_plan']['contract'], primary_scored=False,
        launched_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        environment={key: env[key] for key in ('PYTHONPATH', 'PGM_NATIVE_CACHE', 'CC', 'CXX', 'PYTHONHASHSEED', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS')}))
    with (folder / 'supervisor.log').open('ab') as log:
        subprocess.run(supervisor, cwd=candidate, env=runner.environment(config, 'candidate'), stdout=log, stderr=log)


def execute(args, config, runner, analyzer):
    verify(config, runner)
    ledger = args.run_dir / 'BOUNDARY_RECEIPTS.jsonl'; rows = []
    task = config['tasks'][0]
    for cell in config['cells']:
        arm, repeat = cell['arm'], cell['replicate']
        folder = args.run_dir / 'runs' / runner.job_name(task, arm, repeat)
        if (folder / 'launch.json').exists():
            receipt = runner.terminal_receipt(ledger, folder.name)
            if not (folder / 'cell.json').is_file():
                raise RuntimeError('Launched boundary cell needs reconciliation; never silently rerun')
            row = json.loads((folder / 'cell.json').read_text())
            if row.get('receipt_jid') != receipt['jid'] or row.get('identity_ok') is not True:
                raise RuntimeError('Invalid boundary resume cell')
            for name, digest in row.get('artifact_sha256', {}).items():
                if Path(name).name != name or sha(folder / name) != digest:
                    raise RuntimeError('Boundary artifact changed')
            rows.append(row); continue
        charge = sum(record['wall_s'] for record in runner.checks.receipts(ledger))
        if charge + 20 > config['diagnostic_ceiling_s'] or config['development_charge_before_s'] + charge + 20 > config['development_ceiling_s']:
            raise RuntimeError('Boundary/development ceiling cannot admit another whole cell')
        verify(config, runner); folder.mkdir(parents=True, exist_ok=True)
        supervised(config, runner, task, arm, repeat, folder, ledger)
        receipt = runner.terminal_receipt(ledger, folder.name)
        identity_error = None
        try: verify(config, runner)
        except Exception as error: identity_error = repr(error)
        row = runner.read_cell(config, task, arm, repeat, folder, receipt, identity_error is None)
        row.update(primary_scored=False, diagnostic_pgm_allowance_s=9.5, diagnostic_contract=config['diagnostic_plan']['contract'])
        if identity_error: row['identity_error'] = identity_error
        runner.atomic_json(folder / 'cell.json', row); rows.append(row)
        print(json.dumps({key: row.get(key) for key in ('job', 'published', 'solver_outcome', 'wall_s', 'output_valid', 'contract_valid', 'identity_ok')}), flush=True)
        if identity_error: raise RuntimeError('Boundary identity failure retained; stopped')
    raw = {}; delivered = {}; issues = []; terminal = runner.checks.receipts(ledger)
    for row in rows:
        key = (row['task'], row['arm'], row['replicate'])
        path = args.run_dir / 'runs' / row['job'] / 'result.json'
        receipt = runner.terminal_receipt(ledger, row['job'])
        if path.exists(): raw[key] = json.loads(path.read_text())
        if row.get('identity_ok') is not True: issues.append('identity: ' + row['job'])
        if (row.get('validation_faults') or row.get('contract_faults') or row.get('validation_error')
                or row.get('output_valid') is not True or row.get('contract_valid') is not True):
            issues.append('output contract: ' + row['job'])
        clean = (receipt.get('cleanup_unresolved') is False and receipt.get('group_empty_at_receipt') is True
                 and receipt.get('nested_groups_live_at_receipt') == 0)
        if not clean: issues.append('cleanup: ' + row['job'])
        if (row.get('output_valid') and row.get('contract_valid') and row.get('identity_ok') and clean
                and receipt.get('outcome') == 'COMPLETED' and receipt.get('returncode') == 0 and 0 < receipt['wall_s'] <= 20):
            delivered[key] = row.get('published_rows') or {}
        elif receipt.get('outcome') == 'COMPLETED' and receipt.get('returncode') == 0 and not path.exists():
            issues.append('successful process missing output: ' + row['job'])
    provenance = analyzer.publication_provenance(raw, delivered, issues)
    contrasts = []
    for policy in config['diagnostic_plan']['policies']:
        for repeat in (1, 2):
            baseline = delivered.get((task['name'], 'BASE_' + policy.upper(), repeat), {})
            candidate = delivered.get((task['name'], 'PGM_' + policy.upper(), repeat), {})
            contrasts.append(dict(policy=policy, replicate=repeat, baseline_published=len(baseline), candidate_published=len(candidate),
                gained_coordinates=sorted(set(candidate) - set(baseline)), lost_coordinates=sorted(set(baseline) - set(candidate)),
                positive_against_zero=bool(candidate) and not baseline))
    runner.atomic_json(args.run_dir / 'BOUNDARY_SUMMARY.json', dict(schema='PGM_BN13_BOUNDARY_SUMMARY_4',
        freeze_sha256=sha(args.run_dir / 'BOUNDARY_FREEZE.json'), primary_scored=False, interpretation=config['interpretation'],
        expected_cells=8, recorded_cells=len(rows), terminal_receipts=len(terminal),
        validity='PASS' if not issues and len(rows) == len(terminal) == 8 else 'FAIL', issues=issues,
        charged_s=sum(record['wall_s'] for record in terminal), contrasts=contrasts, publication_provenance=provenance,
        delivered={analyzer._cell_key(key): value for key, value in delivered.items()}, cells=rows))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('freeze', 'run'))
    parser.add_argument('--run-dir', type=Path, required=True)
    parser.add_argument('--development-freeze', type=Path, required=True)
    parser.add_argument('--charged-before', type=float, help='Total development seconds already charged; frozen before the intervention')
    args = parser.parse_args(argv)
    args.run_dir = args.run_dir.expanduser().resolve(); args.development_freeze = args.development_freeze.expanduser().resolve()
    source = json.loads(args.development_freeze.read_text())
    runner, analyzer = load_frozen_modules(source)
    with runner.exclusive_run(args.run_dir):
        if args.action == 'freeze': freeze(args, source, runner)
        else:
            config = json.loads((args.run_dir / 'BOUNDARY_FREEZE.json').read_text())
            if str(args.development_freeze) != config['source_development_freeze_path']:
                raise RuntimeError('Run uses a different source development freeze')
            execute(args, config, runner, analyzer)


if __name__ == '__main__':
    main()
