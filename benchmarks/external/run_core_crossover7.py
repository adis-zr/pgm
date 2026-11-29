#!/usr/bin/env python3
"""Bounded core-import diagnostic orchestration. No production or release arm."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import run_regression7 as timed
import fixed_work_regression7 as fixed

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PLAN = REPO / 'documentation/query-adaptive-round7-investigation/CORE_CROSSOVER_PLAN.json'
MODULE = HERE / 'core_import_crossover7.py'


def command(c, j, folder):
    scripts = Path(c['harness_root']) / 'benchmarks/external'
    return [c['runtime_python'], str(scripts / 'core_import_crossover7.py'), '--package-root', c['roots'][j['package']]['path'],
            '--core-root', c['roots'][j['core']]['path'], '--fixed-harness', str(scripts / 'fixed_work_regression7.py'),
            '--model', c['task']['model'], '--seed', str(j['seed']), '--prefix', str(c['cross_plan']['draw_prefix']),
            '--seconds', str(c['cross_plan']['internal_seconds']), '--output', str(folder / 'result.json')]


def freeze(a):
    c = json.loads((a.timed_run / 'FREEZE.json').read_text())
    c['harness_commit'] = timed.common.git(REPO, 'rev-parse', 'HEAD')
    for p in [Path(__file__), MODULE, PLAN, REPO / 'documentation/query-adaptive-round7-investigation/BUDGET_AMENDMENT_2.json']:
        c['harness_files'][str(p.relative_to(REPO))] = timed.sha(p)
    c['cross_plan'] = json.loads(PLAN.read_text())
    c['task'] = next(t for t in c['tasks'] if t['name'] == c['cross_plan']['task'])
    timed.verify_task(c['task'])
    c['frozen_identity_sha256'] = timed.digest(timed.identity(c))
    c['schema'] = 'PGM_CORE_IMPORT_CROSSOVER7_FREEZE_1'
    if (a.run_dir / 'FREEZE.json').exists(): raise RuntimeError('Immutable freeze already exists')
    a.run_dir.mkdir(parents=True, exist_ok=True)
    timed.atomic_json(a.run_dir / 'FREEZE.json', c)


def run(a):
    c = json.loads((a.run_dir / 'FREEZE.json').read_text())
    if (a.run_dir / 'runs').exists(): raise RuntimeError('Never overwrite or silently repeat jobs')
    ledger = a.run_dir / 'RECEIPTS.jsonl'
    for j in c['cross_plan']['jobs']:
        folder = a.run_dir / 'runs' / j['id']; folder.mkdir(parents=True)
        before = timed.identity(c); timed.verify_task(c['task'])
        timed.atomic_json(folder / 'identity_before.json', before)
        cmd = command(c, j, folder)
        outer = [c['runtime_python'], str(HERE / 'strict_supervisor.py'), '--ledger', str(ledger),
                 '--scope', 'core_import_crossover7', '--job', j['id'], '--timeout', str(c['cross_plan']['outer_seconds']),
                 '--mem-gib', '3', '--interval', '.01', '--cwd', c['roots'][j['package']]['path'],
                 '--stdout', str(folder / 'stdout.log'), '--stderr', str(folder / 'stderr.log')]
        env = timed.launch_environment(c, j['package'])
        for k, v in env.items(): outer += ['--env', k + '=' + v]
        outer += ['--', *cmd]
        timed.atomic_json(folder / 'launch.json', dict(job=j, command=cmd, supervisor=outer, environment=env))
        with (folder / 'supervisor.log').open('xb') as log:
            subprocess.run(outer, cwd=c['roots'][j['package']]['path'], env=timed.common.environment(c, j['package']), stdout=log, stderr=log)
        receipt = timed.common.terminal_receipt(ledger, j['id'])
        timed.verify_task(c['task']); after = timed.identity(c)
        timed.atomic_json(folder / 'identity_after.json', after)
        row = dict(job=j, receipt=receipt, identity_ok=before == after,
                   artifacts={p.name: timed.sha(p) for p in folder.iterdir() if p.is_file()})
        timed.atomic_json(folder / 'cell.json', row)
        print(json.dumps(dict(job=j['id'], outcome=receipt['outcome'], wall_s=receipt['wall_s'])), flush=True)
    return analyze(a)


def analyze(a):
    c = json.loads((a.run_dir / 'FREEZE.json').read_text()); issues = []; outputs = {}; metrics = []
    for name, digest in c['harness_files'].items():
        if timed.sha(REPO / name) != digest: issues.append('harness:' + name)
    receipts = timed.inherited.checks.receipts(a.run_dir / 'RECEIPTS.jsonl')
    if len(receipts) != len(c['cross_plan']['jobs']): issues.append('receipt_inventory')
    for j in c['cross_plan']['jobs']:
        f = a.run_dir / 'runs' / j['id']
        try:
            row = json.loads((f / 'cell.json').read_text()); r = json.loads((f / 'result.json').read_text())
            for name, digest in row['artifacts'].items():
                if Path(name).name != name or timed.sha(f / name) != digest: issues.append('artifact:' + j['id'] + ':' + name)
            for boundary in ('before', 'after'):
                if timed.digest(json.loads((f / ('identity_' + boundary + '.json')).read_text())) != c['frozen_identity_sha256']:
                    issues.append('identity:' + j['id'])
            match = [x for x in receipts if x['job'] == j['id']]
            if len(match) != 1 or match[0] != row['receipt'] or not timed.receipt_ok(row['receipt'], c['cross_plan']['outer_seconds']):
                issues.append('receipt:' + j['id'])
            launch = json.loads((f / 'launch.json').read_text())
            if row['job'] != j or launch['job'] != j or launch['environment'] != timed.launch_environment(c, j['package']): issues.append('job:' + j['id'])
            original_folder = Path(launch['command'][launch['command'].index('--output') + 1]).parent
            if launch['command'] != command(c, j, original_folder): issues.append('command:' + j['id'])
            identity = r['crossover_identity']
            expected_core = str(Path(c['roots'][j['core']]['path']) / 'src/pgm/algorithms/structural/core.py')
            expected_hash = c['roots'][j['core']]['sources']['src/pgm/algorithms/structural/core.py']
            if identity['core_origin'] != expected_core or identity['core_sha256'] != expected_hash or not identity['blockres_core_is_designated']:
                issues.append('core:' + j['id'])
            if identity['package']['head'] != c['roots'][j['package']]['commit']: issues.append('package:' + j['id'])
            for field, name in [('crossover_harness_sha256', 'core_import_crossover7.py'), ('fixed_harness_sha256', 'fixed_work_regression7.py')]:
                if identity[field] != c['harness_files']['benchmarks/external/' + name]: issues.append('executed_harness:' + j['id'])
            if identity['integrated_sha256'] != c['roots'][j['package']]['sources']['src/pgm/algorithms/block/integrated.py']: issues.append('integrated:' + j['id'])
            if r['seed'] != j['seed'] or r['tiny_qualification'] is not False: issues.append('execution_mode:' + j['id'])
            if r['published'] != 0 or not r['diagnostic_only'] or not r['all_prefixes_captured'] or r['requested_prefixes'] != [c['cross_plan']['draw_prefix']]: issues.append('capture:' + j['id'])
            if r['binding'] != {k: c['task'][k] for k in ('model_sha256', 'evidence_sha256')}: issues.append('binding:' + j['id'])
            outputs[j['id']] = r
            metrics.append(dict(job=j, profiling=r['profiling'], wall_s=row['receipt']['wall_s']))
        except (OSError, ValueError, KeyError, TypeError) as e: issues.append('missing_or_invalid:' + j['id'] + ':' + repr(e))
    contrasts = []; parity = []
    for seed in (1, 2):
        arms = {j['arm']: outputs.get(j['id']) for j in c['cross_plan']['jobs'] if j['seed'] == seed}
        if any(r is None for r in arms.values()): parity.append(dict(seed=seed, status='INCOMPLETE')); continue
        comparisons = {key: fixed.compare(arms['AA'], arms[key]) for key in ('AC', 'CA', 'CC')}
        identical = all(x['status'] == 'IDENTICAL' for x in comparisons.values())
        parity.append(dict(seed=seed, status='IDENTICAL' if identical else 'INCOMPARABLE', comparisons=comparisons))
        if not identical: continue
        for numerator, denominator in [('AC','AA'),('CC','CA'),('CA','AA'),('CC','AC')]:
            n, d = arms[numerator]['profiling'], arms[denominator]['profiling']
            contrasts.append(dict(seed=seed, contrast=numerator+'/'+denominator,
                cpu_ratio=n['primary_function_cpu_ns']/d['primary_function_cpu_ns'],
                wall_ratio=n['primary_function_wall_ns']/d['primary_function_wall_ns']))
    result = dict(schema='PGM_CORE_IMPORT_CROSSOVER7_ANALYSIS_1', validity='PASS' if not issues else 'FAIL',
                  issues=issues, cells=len(outputs), metrics=metrics, parity=parity, contrasts=contrasts,
                  charged_s=sum(r['wall_s'] for r in receipts), historical_integration_status='HOLD_UNCHANGED',
                  warning='Profiled fixed-work import crossover, not a production speed or equivalence claim.')
    target = a.output_dir or a.run_dir; target.mkdir(parents=True, exist_ok=True)
    timed.atomic_json(target / 'ANALYSIS.json', result)
    print(json.dumps(dict(validity=result['validity'], parity=parity, contrasts=contrasts)), flush=True)
    return 0 if not issues and all(p['status'] == 'IDENTICAL' for p in parity) else 1


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('action', choices=['freeze','run','analyze'])
    p.add_argument('--run-dir', type=Path, required=True); p.add_argument('--timed-run', type=Path); p.add_argument('--output-dir', type=Path)
    a = p.parse_args(); a.run_dir = a.run_dir.resolve()
    raise SystemExit(globals()[a.action](a))
