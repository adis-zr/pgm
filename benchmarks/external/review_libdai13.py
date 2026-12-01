#!/usr/bin/env python3
"""Read-only, stdlib MAR discrepancy/cost supplement; never executes inference.

Requires a completed, valid campaign analysis. Reuses its frozen completion
decisions after binding every selected raw artifact/receipt, but independently
parses emitted MAR decimals as Fractions. JT is a floating comparator, not an
independent rational oracle. BP convergence is never an accuracy certificate.
"""
from __future__ import annotations
import argparse
import ast
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import statistics

REPO = Path(__file__).resolve().parents[2]
ALLOWANCE_SOURCE = 'benchmarks/external/analyze_performance4.py'
LIMITATION = ('Descriptive post-campaign supplement. Differences are between emitted floating-point JT and BP marginals, '
    'not errors against independent mathematical truth. BP points and convergence are not certificates. '
    'PGM full completion requires its certified contract; comparator full completion supplies points only. '
    'Successful runtime ratios condition on mutual completion; all failures remain in inventory and charged expense. '
    'No statistical superiority or accuracy guarantee is inferred.')


def sha(path):
    with Path(path).open('rb') as stream: return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def safe_relative(value):
    path = Path(value)
    if not value or path.is_absolute() or '..' in path.parts: raise ValueError('Unsafe artifact/input path')
    return path


def numerical_allowance(source, freeze):
    path = source/ALLOWANCE_SOURCE
    digest = sha(path)
    if freeze['harness_files'].get(path.name) != digest: raise ValueError('Comparison allowance source differs from freeze')
    assignments = [n.value for n in ast.parse(path.read_text()).body if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == 'ALLOWANCE' for t in n.targets)]
    if len(assignments) != 1: raise ValueError('Ambiguous declared comparison allowance')
    value = assignments[0]
    if (not isinstance(value, ast.Call) or not isinstance(value.func, ast.Name) or value.func.id != 'F'
        or len(value.args) != 2 or value.keywords or any(not isinstance(a, ast.Constant) or type(a.value) is not int for a in value.args)):
        raise ValueError('Unsupported comparison allowance declaration')
    return F(*(a.value for a in value.args)), digest


def metadata(task, source, run, dense):
    paths = {key: (run if dense else source)/safe_relative(task[key+'_relative']) for key in ('model', 'evidence')}
    for key, path in paths.items():
        if sha(path) != task[key+'_sha256']: raise ValueError('Frozen input changed:' + task['name'])
    with paths['model'].open() as stream:
        tokens = (word for line in stream for word in line.split())
        if next(tokens) not in ('MARKOV', 'BAYES'): raise ValueError('Invalid UAI header')
        n = int(next(tokens)); cards = [int(next(tokens)) for _ in range(n)]
    ev = iter(paths['evidence'].read_text().split()); count = int(next(ev))
    pairs = [(int(next(ev)), int(next(ev))) for _ in range(count)]; evidence = dict(pairs)
    if count < 0 or len(evidence) != count or next(ev, None) is not None: raise ValueError('Invalid evidence inventory')
    if n <= 0 or any(k <= 0 for k in cards) or any(v < 0 or v >= n or a < 0 or a >= cards[v] for v, a in pairs): raise ValueError('Invalid model metadata')
    full = {(v, a) for v, k in enumerate(cards) if v not in evidence for a in range(k)}
    requested = full if task.get('queries') is None else {tuple(p) for p in task['queries']}
    recorded = task.get('requested_coordinates')
    if (not requested <= full or task.get('queries') is not None and len(requested) != len(task['queries'])
        or recorded is not None and (len(requested) != len(recorded) or requested != {tuple(p) for p in recorded})):
        raise ValueError('Frozen requested-coordinate inventory differs')
    return cards, evidence, sorted(requested)


def mar(path, cards, evidence):
    """Exact arithmetic on serialized decimals; preserve full MAR validation."""
    tokens = iter(path.read_text().split()); result = {}
    if next(tokens) != 'MAR' or int(next(tokens)) != len(cards): raise ValueError('Invalid MAR header')
    for v, k in enumerate(cards):
        if int(next(tokens)) != k: raise ValueError('Invalid MAR cardinality')
        values = [F(next(tokens)) for _ in range(k)]
        # Same existing run_suite.read_mar tolerances, evaluated rationally.
        if any(p < 0 or p > 1 for p in values) or abs(sum(values)-1) > F(1, 10**7): raise ValueError('Invalid MAR probability row')
        if v in evidence and any(abs(p-int(a == evidence[v])) > F(1, 10**10) for a, p in enumerate(values)): raise ValueError('MAR evidence mismatch')
        result.update({(v, a): p for a, p in enumerate(values)})
    if next(tokens, None) is not None: raise ValueError('Trailing MAR data')
    return result


def cell(run, job, task, receipt, bindings):
    folder = run/'runs'/job['job']; path = folder/'cell.json'; row = read(path)
    bindings[str(path.relative_to(run))] = sha(path)
    if any(row.get(k) != value for k, value in job.items()): raise ValueError('Cell/job binding differs')
    if (row.get('receipt_jid') != receipt['jid'] or row['wall_s'] != receipt['wall_s']
        or row['receipt_outcome'] != receipt['outcome'] or row['returncode'] != receipt['returncode']): raise ValueError('Cell/receipt differs')
    for key in ('model_sha256', 'evidence_sha256', 'query_sha256'):
        if row.get(key) != task.get(key): raise ValueError('Cell/input binding differs')
    for name, digest in row['artifact_sha256'].items():
        if Path(name).name != name or sha(folder/name) != digest: raise ValueError('Raw artifact changed:' + job['job'])
        bindings[str((folder/name).relative_to(run))] = digest
    if not {'launch.json', 'stdout.log', 'stderr.log', 'supervisor.log'} <= set(row['artifact_sha256']): raise ValueError('Missing raw artifact binding')
    if type(receipt['wall_s']) not in (int, float) or not math.isfinite(receipt['wall_s']) or receipt['wall_s'] < 0: raise ValueError('Invalid cost')
    complete = all(row.get(k) is True for k in ('identity_before_ok', 'identity_after_ok', 'identity_ok', 'output_valid', 'contract_valid', 'all_queries_returned'))
    complete = bool(complete and receipt['outcome'] == 'COMPLETED' and receipt['returncode'] == 0 and receipt['wall_s'] <= task['outer_seconds']
        and receipt.get('cleanup_unresolved') is False and receipt.get('group_empty_at_receipt') is True and receipt.get('nested_groups_live_at_receipt') == 0)
    if complete != row['complete_within_contract']: raise ValueError('Recorded completion differs')
    return dict(job=job['job'], task=job['task'], cohort=job['cohort'], arm=job['arm'], replicate=1,
        complete=complete, converged=row.get('converged_within_contract', False), wall_s=receipt['wall_s'],
        outer_seconds=task['outer_seconds'], outcome=receipt['outcome'], solver_outcome=row.get('solver_outcome'),
        published=(len(task['requested_coordinates']) if complete else 0) if job['arm'].startswith('LIBDAI') else row.get('published', 0),
        censored=bool(row.get('censored_output') or row.get('resource_nonanswer')))


def summarize(cells):
    out = {}
    for arm in sorted({c['arm'] for c in cells}):
        rows = [c for c in cells if c['arm'] == arm]; success = [c for c in rows if c['complete']]
        out[arm] = dict(cells=len(rows), complete=len(success), noncomplete=len(rows)-len(success),
            converged=sum(c['converged'] for c in rows), censored=sum(c['censored'] for c in rows),
            outcomes=dict(sorted(Counter(c['outcome'] for c in rows).items())),
            charged_wall_s=sum(c['wall_s'] for c in rows), noncomplete_charged_wall_s=sum(c['wall_s'] for c in rows if not c['complete']),
            successful_median_wall_s=statistics.median(c['wall_s'] for c in success) if success else None,
            deadline_penalized_total_s=sum(c['wall_s'] if c['complete'] else c['outer_seconds'] for c in rows),
            published_coordinates=sum(c['published'] or 0 for c in rows))
    return out


def review(args):
    run, source = args.run_dir.resolve(), args.source_root.resolve()
    bindings = {name: sha(run/name) for name in ('FREEZE.json', 'JOBS.json', 'RECEIPTS.jsonl', 'ANALYSIS.json')}
    freeze, analysis, jobs = read(run/'FREEZE.json'), read(run/'ANALYSIS.json'), read(run/'JOBS.json')['jobs']
    if (analysis.get('validity') != 'PASS' or analysis.get('recorded_cells') != len(jobs)
        or analysis.get('expected_cells') != len(jobs) or analysis.get('freeze_sha256') != bindings['FREEZE.json']
        or freeze['jobs_sha256'] != bindings['JOBS.json']): raise ValueError('Campaign must have complete valid bound analysis')
    allowance, allowance_sha = numerical_allowance(source, freeze)
    reader = source/'benchmarks/external/run_suite.py'
    if sha(reader) != freeze['harness_files']['run_suite.py']: raise ValueError('MAR validator source differs from freeze')
    receipts = [json.loads(line) for line in (run/'RECEIPTS.jsonl').read_text().splitlines() if line.strip()]
    receipts = [r for r in receipts if r.get('kind') == 'RECEIPT']; byreceipt = {r['job']: r for r in receipts}
    if len(byreceipt) != len(receipts) or set(byreceipt) != {j['job'] for j in jobs}: raise ValueError('Receipt inventory differs')
    tasks = {(cohort, t['name']): t for cohort, values in freeze['tasks_by_cohort'].items() for t in values}
    dense = freeze['schema'] == 'PGM_QUERY_PROPERTIES_DENSE_13'; meta = {}; rows = []; points = {}
    for job in jobs:
        if job['replicate'] != 1: continue
        task = tasks[job['cohort'], job['task']]; key = job['cohort'], job['task']
        if key not in meta: meta[key] = metadata(task, source, run, dense)
        task = dict(task, requested_coordinates=meta[key][2], outer_seconds=task.get('outer_seconds', freeze['budget_s']))
        row = cell(run, job, task, byreceipt[job['job']], bindings); rows.append(row)
        if job['arm'].startswith('LIBDAI') and row['complete']:
            folder = run/'runs'/job['job']; cards, evidence, _ = meta[key]
            points[key, job['arm']] = mar(folder/'output.MAR', cards, evidence)
            if job['arm'] == 'LIBDAI_BP' and row['converged'] != (read(folder/'side.json').get('converged') is True): raise ValueError('Convergence binding differs')
    bycell = {(r['cohort'], r['task'], r['arm']): r for r in rows}; differences = []; costs = {}
    for key, task in sorted(tasks.items()):
        left, right = points.get((key, 'LIBDAI_BP')), points.get((key, 'LIBDAI_JT'))
        if left is None or right is None: continue
        requested = meta[key][2]; epsilon = F(task.get('epsilon', freeze['epsilon']))
        delta = {coordinate: abs(left[coordinate]-right[coordinate]) for coordinate in requested}
        maximum = max(delta.values(), default=F(0)); worst = [list(k) for k, value in delta.items() if value == maximum]
        differences.append(dict(cohort=key[0], task=key[1], panel=task.get('panel'), epsilon=str(epsilon),
            model_sha256=task['model_sha256'], evidence_sha256=task['evidence_sha256'], query_sha256=task.get('query_sha256'),
            requested_coordinates=len(requested), max_absolute_discrepancy=str(maximum), max_absolute_discrepancy_float=float(maximum),
            worst_coordinates=worst[:10], coordinates_above_epsilon=sum(v > epsilon for v in delta.values()),
            coordinates_above_allowance=sum(v > allowance for v in delta.values()),
            bp_converged=bycell[key[0], key[1], 'LIBDAI_BP']['converged']))
    for cohort in sorted(freeze['tasks_by_cohort']):
        selected = [r for r in rows if r['cohort'] == cohort]; ratios = []
        for numerator, denominator in (('PGM_AUTOMATIC', 'LIBDAI_JT'), ('PGM_AUTOMATIC', 'LIBDAI_BP'), ('LIBDAI_BP', 'LIBDAI_JT')):
            matched = []
            for row in selected:
                other = bycell.get((cohort, row['task'], denominator))
                if row['arm'] == numerator and row['complete'] and other and other['complete'] and other['wall_s'] > 0:
                    matched.append(dict(task=row['task'], numerator_wall_s=row['wall_s'], denominator_wall_s=other['wall_s'], ratio=row['wall_s']/other['wall_s']))
            ratios.append(dict(numerator=numerator, denominator=denominator, mutual_completions=len(matched),
                median_wall_ratio=statistics.median(x['ratio'] for x in matched) if matched else None, tasks=matched))
        compared = [d for d in differences if d['cohort'] == cohort]
        costs[cohort] = dict(arms=summarize(selected), matched_success_costs=ratios, bp_vs_jt=dict(
            common_successful_tasks=len(compared), coordinates=sum(d['requested_coordinates'] for d in compared),
            max_absolute_discrepancy=max((d['max_absolute_discrepancy_float'] for d in compared), default=None),
            tasks_above_epsilon=sum(d['coordinates_above_epsilon'] > 0 for d in compared),
            coordinates_above_epsilon=sum(d['coordinates_above_epsilon'] for d in compared),
            tasks_above_allowance=sum(d['coordinates_above_allowance'] > 0 for d in compared),
            coordinates_above_allowance=sum(d['coordinates_above_allowance'] for d in compared),
            converged_tasks_above_epsilon=sum(d['bp_converged'] and d['coordinates_above_epsilon'] > 0 for d in compared)))
    # A concurrently edited campaign cannot become a stable supplemental report.
    for relative, digest in bindings.items():
        if sha(run/relative) != digest: raise ValueError('Evidence changed during review:' + relative)
    result = dict(schema='PGM_LIBDAI_POINT_REVIEW_13', label=args.label, replicate=1, frozen_schema=freeze['schema'],
        source_commits={k:v['commit'] for k, v in freeze['roots'].items()}, comparator_binary_sha256=freeze['libdai_sha256'],
        numerical_comparison_allowance=str(allowance), allowance_source=ALLOWANCE_SOURCE, allowance_source_sha256=allowance_sha,
        mar_validation_source_sha256=sha(reader), script_sha256=sha(__file__), evidence_sha256=dict(sorted(bindings.items())),
        completeness=dict(tasks=len(tasks), selected_cells=len(rows), expected_selected_cells=sum(j['replicate'] == 1 for j in jobs)),
        cohorts=costs, bp_jt_differences=differences, selected_cells=rows, limitation=LIMITATION)
    output = args.output_prefix; output.parent.mkdir(parents=True, exist_ok=True)
    json_path, md_path = Path(str(output)+'.json'), Path(str(output)+'.md')
    if json_path.exists() or md_path.exists(): raise FileExistsError('Supplement output already exists; choose a new label/path')
    json_path.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+'\n')
    lines = ['# libDAI point and cost review: '+args.label, '', 'Replicate 1; original supervised wall time, including parsing, inference and full MAR output.', '',
        '| Cohort | JT/BP common tasks | Coordinates | Max absolute difference | Tasks > epsilon | Coordinates > epsilon | Tasks > 5e-10 |', '|---|---:|---:|---:|---:|---:|---:|']
    for name, values in costs.items():
        d = values['bp_vs_jt']; lines.append('| '+name+' | '+' | '.join(str(d[k]) for k in ('common_successful_tasks','coordinates','max_absolute_discrepancy','tasks_above_epsilon','coordinates_above_epsilon','tasks_above_allowance'))+' |')
    lines += ['', '| Cohort / arm | Complete / cells | Censored | All charged seconds | Noncomplete charged seconds | Successful median seconds |', '|---|---:|---:|---:|---:|---:|']
    for name, values in costs.items():
        for arm, d in values['arms'].items():
            lines.append(f"| {name} / {arm} | {d['complete']}/{d['cells']} | {d['censored']} | {d['charged_wall_s']:.6g} | {d['noncomplete_charged_wall_s']:.6g} | {d['successful_median_wall_s']} |")
    lines += ['', 'The allowance '+str(allowance)+' is the existing frozen floating-comparator serialization allowance. Task epsilon is read from each frozen query. Neither threshold is a BP certificate.', '', LIMITATION,
        '', 'The JSON retains every selected cell, mutually successful runtime ratio, requested-coordinate discrepancy, raw-artifact hash, and the frozen/analysis/source bindings.']
    md_path.write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(output=str(json_path), cohorts={name:v['bp_vs_jt'] for name,v in costs.items()}), sort_keys=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-dir', type=Path, required=True); parser.add_argument('--source-root', type=Path, default=REPO)
    parser.add_argument('--output-prefix', type=Path, required=True); parser.add_argument('--label', required=True)
    review(parser.parse_args())
