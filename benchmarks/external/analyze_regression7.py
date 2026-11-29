#!/usr/bin/env python3
"""Strict raw-result replay and descriptive A/A/C preservation diagnostics."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import statistics

if __package__:
    from . import run_regression7 as runner
else:
    import run_regression7 as runner

REPORTS = ('ANALYSIS.json', 'PAIRS.csv', 'WORK.json', 'REPORT.md')


def coverage(task, coordinates):
    cards, evidence = runner.inherited.checks.metadata(task)
    return {v for v, card in enumerate(cards) if v not in evidence
            and all(f'{v}:{state}' in coordinates for state in range(card))}


def pair_record(base, candidate, task):
    left = set(base.get('published_rows', {})); right = set(candidate.get('published_rows', {}))
    lv, rv = coverage(task, left), coverage(task, right)
    return dict(task=task['name'], block=candidate['block'], seed=candidate['seed'],
        comparison=candidate['arm'] + '_vs_' + base['arm'], cohort=candidate['cohort'],
        baseline_job=base['job'], candidate_job=candidate['job'],
        lost_coordinates=sorted(left - right), gained_coordinates=sorted(right - left),
        lost_complete_variables=sorted(lv - rv), gained_complete_variables=sorted(rv - lv),
        baseline_coordinates=len(left), candidate_coordinates=len(right),
        baseline_wall_s=base['wall_s'], candidate_wall_s=candidate['wall_s'],
        baseline_complete=base['complete_within_contract'], candidate_complete=candidate['complete_within_contract'],
        completion_loss=bool(base['complete_within_contract'] and not candidate['complete_within_contract']),
        wall_ratio=(candidate['wall_s'] / base['wall_s'] if base['wall_s'] > 0
                    and base['complete_within_contract'] and candidate['complete_within_contract'] else None))


def walk(value, path=()):
    if isinstance(value, dict):
        yield path, value
        for key, child in value.items():
            yield from walk(child, (*path, key))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from walk(child, (*path, str(index)))


# These fields describe recorded construction, not timing, observed samples or
# certificate decisions. Equality is a screening stratum, not a proof that the
# complete floating-point proposal tables or trajectories are identical.
CONSTRUCTION_FIELDS = ('route', 'blocks', 'separator_vars', 'mb_cap', 'mb_logU', 'mb_max_table',
    'mb_max_range_sum_bits', 'block_max_range_bits', 'mb_splits', 'mb_split_steps', 'mb_unsplit',
    'Kq', 'query_work', 'response_representation', 'dense_blocks', 'shared_blocks',
    'batch_requested', 'batch_used', 'shared_chunk', 'interior_queries_recovered',
    'interior_queries_failed', 'recovery_bytes', 'eps_num', 'eps_num_log2', 'rho_X',
    'rho_cap', 'rho_f', 'E_tot', 'delta_log_total', 'schedule')


def work_record(raw):
    streams = []; attempts = []
    for index, attempt in enumerate(raw.get('attempts') or []):
        mechanism = attempt.get('mechanism') or {}
        attempts.append({key: attempt.get(key) for key in ('backend', 'outcome', 'wall_s', 'worker_wall_s',
            'worker_timings', 'configuration', 'mechanism', 'allowance_s')})
        for path, node in walk(mechanism):
            if 'draws' not in node or not any(key in node for key in ('draws_per_s', 'ms_per_draw', 'cert_evals')):
                continue
            construction = {key: node[key] for key in CONSTRUCTION_FIELDS if key in node}
            trace = node.get('trace')
            # Untouched public attempt records may omit the worker's trace.
            # Never reconstruct fictitious checkpoint prefixes from cert_evals.
            streams.append(dict(attempt=index, path=list(path),
                construction=construction, construction_sha256=runner.digest(construction),
                draws=node.get('draws'), draws_per_s=node.get('draws_per_s'),
                attempt_wall_s=attempt.get('wall_s'), worker_wall_s=attempt.get('worker_wall_s'),
                work_density_draws_per_attempt_s=(node['draws'] / attempt['wall_s']
                    if type(node.get('draws')) in (int, float) and type(attempt.get('wall_s')) in (int, float)
                    and math.isfinite(attempt['wall_s']) and attempt['wall_s'] > 0 else None),
                ms_per_draw=node.get('ms_per_draw'), cert_evals=node.get('cert_evals'), cert_s=node.get('cert_s'),
                anytime_return=node.get('anytime_return'), trace=trace,
                checkpoint_prefixes=([row.get('draws') for row in trace] if isinstance(trace, list) else None),
                checkpoint_availability='recorded' if isinstance(trace, list) else 'not_retained_by_public_attempt_record',
                shared_rows=node.get('shared_rows'), shared_responses_s=node.get('shared_responses_s'),
                sum_X=node.get('sum_X'), sum_X2=node.get('sum_X2'), X_mean=node.get('X_mean'),
                max_X=node.get('max_X'), ESS=node.get('ESS')))
    return dict(planning=raw.get('planning'), dispatch=raw.get('dispatch'), phase_timings=raw.get('phase_timings'),
                attempts=attempts, streams=streams)


def throughput_block(rows, work):
    """Report all triples, including differing plans and absent rates."""
    result = dict(task=rows['C']['task'], block=rows['C']['block'], seed=rows['C']['seed'],
                  jobs={arm: row['job'] for arm, row in rows.items()})
    streams = {arm: work[row['job']]['streams'] for arm, row in rows.items()}
    result['stream_counts'] = {arm: len(items) for arm, items in streams.items()}
    if any(len(items) != 1 for items in streams.values()):
        return dict(result, status='UNAVAILABLE_OR_MULTIPLE_STREAMS', ratio=None)
    selected = {arm: items[0] for arm, items in streams.items()}
    result['construction_sha256'] = {arm: item['construction_sha256'] for arm, item in selected.items()}
    result['draws'] = {arm: item['draws'] for arm, item in selected.items()}
    result['rates'] = {arm: item['work_density_draws_per_attempt_s'] for arm, item in selected.items()}
    result['rate_definition'] = 'draws / attempt wall; includes constructor and certificate costs'
    result['reported_loop_rates'] = {arm: item['draws_per_s'] for arm, item in selected.items()}
    if len(set(result['construction_sha256'].values())) != 1:
        return dict(result, status='DIFFERENT_RECORDED_SIGNATURE', ratio=None)
    if any(type(rate) not in (int, float) or not math.isfinite(rate) or rate <= 0 for rate in result['rates'].values()):
        return dict(result, status='RATE_UNAVAILABLE', ratio=None)
    rates = result['rates']
    secondary = result['reported_loop_rates']
    secondary_valid = all(type(v) in (int, float) and math.isfinite(v) and v > 0 for v in secondary.values())
    return dict(result, status='RECORDED_SIGNATURE_MATCHED',
                ratio=rates['C'] / math.sqrt(rates['A'] * rates['B']), aa_ratio=rates['B'] / rates['A'],
                reported_loop_ratio=(secondary['C'] / math.sqrt(secondary['A'] * secondary['B']) if secondary_valid else None),
                reported_loop_aa_ratio=(secondary['B'] / secondary['A'] if secondary_valid else None))


def verify_artifacts(root, record, issues):
    for source, item in record['archived_artifacts'].items():
        path = root / item['path']
        if path.resolve().is_relative_to(root.resolve()) and path.is_file() and runner.sha(path) == item['sha256']:
            continue
        issues.append('Archived artifact missing/changed: ' + source)


def relocated_task(root, frozen, task):
    task = dict(task)
    for key in ('model', 'evidence'):
        item = frozen['archived_artifacts'][task[key]]
        task[key] = str(root / item['path'])
        if item['sha256'] != task[key + '_sha256']:
            raise ValueError('Archived input binding differs')
    runner.verify_task(task)
    return task


def analyze(root):
    root = Path(root); frozen = json.loads((root / 'FREEZE.json').read_text())
    if frozen['schema'] != 'PGM_REGRESSION7_DIAGNOSTIC_1':
        raise ValueError('Wrong freeze schema')
    issues = []; verify_artifacts(root, frozen, issues)
    for name, expected in frozen['harness_files'].items():
        path = runner.REPO / name
        if not path.is_file() or runner.sha(path) != expected:
            issues.append('Frozen harness differs: ' + name)
    if runner.digest(frozen['plan']) != runner.digest(json.loads((runner.REPO / 'documentation/query-adaptive-round7-investigation/PLAN.json').read_text())):
        issues.append('Frozen plan differs')
    tasks = {t['name']: relocated_task(root, frozen, t) for t in frozen['tasks']}
    original_tasks = {t['name']: t for t in frozen['tasks']}
    jobs = {j['job']: j for j in frozen['jobs']}
    if len(jobs) != frozen['expected_cells'] or len(tasks) != len(frozen['tasks']):
        issues.append('Duplicate/wrong frozen inventory')
    receipts = runner.inherited.checks.receipts(root / 'RECEIPTS.jsonl')
    by_receipt = defaultdict(list)
    for receipt in receipts:
        by_receipt[receipt.get('job')].append(receipt)
        for metric in ('wall_s', 'peak_tree_rss_bytes'):
            value = receipt.get(metric)
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                issues.append('Invalid receipt metric: ' + str(receipt.get('job')) + ':' + metric)
    if len({r.get('jid') for r in receipts}) != len(receipts): issues.append('Duplicate receipt IDs')
    files = sorted((root / 'runs').glob('*/cell.json'))
    rows = []; work = {}; seen = set()
    for path in files:
        row = json.loads(path.read_text()); job_name = row.get('job'); folder = path.parent
        if job_name not in jobs or folder.name != job_name or job_name in seen:
            issues.append('Unexpected/duplicate cell: ' + str(job_name)); continue
        seen.add(job_name); job = jobs[job_name]; task = tasks[job['task']]
        if any(row.get(key) != value for key, value in job.items()): issues.append('Frozen cell key differs: ' + job_name)
        terminal = by_receipt[job_name]
        if len(terminal) != 1:
            issues.append('Not exactly one terminal receipt: ' + job_name); continue
        receipt = terminal[0]
        for a, b in (('wall_s', 'wall_s'), ('receipt_outcome', 'outcome'), ('returncode', 'returncode'),
                     ('receipt_jid', 'jid'), ('peak_rss_bytes', 'peak_tree_rss_bytes')):
            if row.get(a) != receipt.get(b): issues.append('Cell/receipt mismatch: ' + job_name + ':' + a)
        if not runner.receipt_ok(receipt, task['outer_seconds']): issues.append('Outer contract failed: ' + job_name)
        required = {'launch.json', 'result.json', 'stdout.log', 'stderr.log', 'supervisor.log', 'identity_before.json', 'identity_after.json'}
        if not required <= set(row.get('artifact_sha256', {})): issues.append('Missing artifact hash: ' + job_name)
        for name, expected in row.get('artifact_sha256', {}).items():
            if Path(name).name != name or not (folder / name).is_file() or runner.sha(folder / name) != expected:
                issues.append('Cell artifact changed: ' + job_name + ':' + name)
        for boundary in ('before', 'after'):
            try:
                identity = json.loads((folder / ('identity_' + boundary + '.json')).read_text())
                if (identity.get('identity_sha256') != frozen['frozen_identity_sha256']
                        or runner.digest(identity['identity']) != frozen['frozen_identity_sha256']):
                    issues.append('Boundary identity differs: ' + job_name + ':' + boundary)
            except (OSError, KeyError, ValueError): issues.append('Boundary identity missing: ' + job_name + ':' + boundary)
        if row.get('identity_ok') is not True: issues.append('Recorded identity failed: ' + job_name)
        try:
            launch = json.loads((folder / 'launch.json').read_text()); original_task = original_tasks[job['task']]
            original_folder = Path(launch['command'][launch['command'].index('--output') + 1]).parent
            ledger = original_folder.parents[1] / 'RECEIPTS.jsonl'
            if (launch['job'] != job or launch['task'] != original_task
                    or launch['command'] != runner.command(frozen, original_task, job, original_folder)
                    or launch['supervisor'] != runner.supervisor_command(frozen, original_task, job, original_folder, ledger)
                    or launch['environment'] != runner.launch_environment(frozen, job['arm'])):
                raise ValueError('Frozen launch contract differs')
        except (OSError, KeyError, ValueError, IndexError) as exc:
            issues.append('Launch invalid: ' + job_name + ':' + str(exc))
        checked = runner.read_cell(frozen, task, job, folder, receipt, row.get('identity_ok') is True)
        for key in ('output_valid', 'contract_valid', 'all_queries_returned', 'complete_within_contract', 'published', 'K', 'published_rows'):
            if checked.get(key) != row.get(key): issues.append('Raw reader differs: ' + job_name + ':' + key)
        if not checked.get('output_valid') or not checked.get('contract_valid'):
            issues.append('Invalid public result: ' + job_name)
        rows.append(checked)
        try: work[job_name] = work_record(json.loads((folder / 'result.json').read_text()))
        except (OSError, ValueError): work[job_name] = dict(streams=[], raw_result_unavailable=True)
    missing = sorted(set(jobs) - seen)
    if set(by_receipt) - seen: issues.append('Terminal receipt without scored cell')
    if (root / 'CELLS.json').exists():
        stored = json.loads((root / 'CELLS.json').read_text())
        actual = [json.loads(path.read_text()) for path in files]
        if stored != actual: issues.append('CELLS differs from raw cell records')
    groups = defaultdict(dict)
    for row in rows: groups[(row['task'], row['block'], row['seed'])][row['arm']] = row
    pairs = []; throughput = []
    for (name, _, _), group in sorted(groups.items()):
        for base, candidate in (('A', 'B'), ('A', 'C'), ('B', 'C')):
            if base in group and candidate in group:
                pairs.append(pair_record(group[base], group[candidate], tasks[name]))
        if set(group) == set(runner.ARMS): throughput.append(throughput_block(group, work))
    charged = sum(r['wall_s'] for r in receipts)
    if charged > frozen['scored_ceiling_s']: issues.append('Frozen phase ceiling exceeded')
    rates = [row['ratio'] for row in throughput if row['status'] == 'RECORDED_SIGNATURE_MATCHED']
    per_model = {}
    for name in sorted({row['task'] for row in throughput}):
        items = [row for row in throughput if row['task'] == name]
        available = [row['ratio'] for row in items if row['ratio'] is not None]
        aa = [row['aa_ratio'] for row in items if row['ratio'] is not None]
        per_model[name] = dict(blocks=len(items), matched=len(available),
            median=statistics.median(available) if available else None,
            minimum=min(available) if available else None, maximum=max(available) if available else None,
            aa_median=statistics.median(aa) if aa else None,
            aa_minimum=min(aa) if aa else None, aa_maximum=max(aa) if aa else None,
            excluded=[dict(block=row['block'], reason=row['status']) for row in items if row['ratio'] is None])
    result = dict(schema='PGM_REGRESSION7_DIAGNOSTIC_ANALYSIS_1', expected_cells=len(jobs), recorded_cells=len(rows),
        completeness='PASS' if not missing else 'INCOMPLETE', missing=missing, validity='PASS' if not issues else 'FAIL',
        issues=sorted(set(issues)), charge_s=charged, ceiling_s=frozen['scored_ceiling_s'],
        historical_integration_status='HOLD_UNCHANGED', release='NOT_A_RELEASE_EXPERIMENT',
        pairs=pairs, throughput=throughput, throughput_per_model=per_model, throughput_matched_count=len(rates),
        recorded_signature_fields=list(CONSTRUCTION_FIELDS),
        missing_exact_signature_pieces=['full proposal tables', 'complete elimination order', 'complete response column/table digests'],
        throughput_C_over_geomean_AB_median=statistics.median(rates) if rates else None,
        notes=['A/A variability does not establish equivalence or erase a historical scored loss.',
               'Recorded-signature match means equality of the explicitly listed metadata; it does not prove identical construction or proposal tables.',
               'All plan-mismatched and rate-unavailable blocks are reported, not silently excluded.',
               'No timing significance or performance-equivalence claim is made.',
               'Primary throughput is work density: draws divided by full attempt wall. Secondary draws_per_s is the recorded completed stream-loop rate (sampling, responses and accumulator updates; excludes construction and certificate inversion), not a pure-sampler rate.',
               'Original round-7 HOLD remains unchanged regardless of these diagnostic outcomes.'])
    return result, work


def write_reports(target, result, work):
    target.mkdir(parents=True, exist_ok=True)
    runner.atomic_json(target / 'ANALYSIS.json', result); runner.atomic_json(target / 'WORK.json', work)
    columns = ('task', 'block', 'seed', 'cohort', 'comparison', 'baseline_coordinates', 'candidate_coordinates',
        'lost_coordinates', 'gained_coordinates', 'lost_complete_variables', 'gained_complete_variables',
        'baseline_complete', 'candidate_complete', 'completion_loss', 'baseline_wall_s', 'candidate_wall_s',
        'wall_ratio', 'baseline_job', 'candidate_job')
    with (target / 'PAIRS.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=columns); writer.writeheader()
        for row in result['pairs']:
            writer.writerow({key: json.dumps(row[key], separators=(',', ':')) if isinstance(row[key], list) else row[key] for key in columns})
    lines = ['# Round-7 A/A/C timed diagnostic', '',
        f"Validity: **{result['validity']}**. Cells: {result['recorded_cells']}/{result['expected_cells']}. "
        f"Charged supervisor seconds: {result['charge_s']:.3f}/{result['ceiling_s']}.", '',
        '**Original integration HOLD unchanged. This is not a release experiment.**', '',
        '| Comparison | Paired blocks | Blocks with coordinate losses | Lost coordinate instances | Complete-variable losses |',
        '|---|---:|---:|---:|---:|']
    for comparison in ('B_vs_A', 'C_vs_A', 'C_vs_B'):
        selected = [p for p in result['pairs'] if p['comparison'] == comparison]
        lines.append(f"| {comparison} | {len(selected)} | {sum(bool(p['lost_coordinates']) for p in selected)} | "
            f"{sum(len(p['lost_coordinates']) for p in selected)} | {sum(len(p['lost_complete_variables']) for p in selected)} |")
    lines += ['', f"Recorded-signature-matched throughput blocks: {result['throughput_matched_count']}. "
        f"Median C / sqrt(A × B): {result['throughput_C_over_geomean_AB_median']}.", '',
        'Exact loss/gain sets are in PAIRS.csv and ANALYSIS.json. Plan differences, missing rates and every throughput triple remain in ANALYSIS.json. '
        'WORK.json retains available phase, dispatch, plan and checkpoint metadata from the unchanged public records.', '']
    lines += ['- ' + note for note in result['notes']]
    if result['issues']: lines += ['', 'Validation issues:', '', *['- ' + issue for issue in result['issues']]]
    (target / 'REPORT.md').write_text('\n'.join(lines) + '\n')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('run_dir', type=Path)
    parser.add_argument('--output-dir', type=Path); parser.add_argument('--replay', action='store_true')
    args = parser.parse_args(argv); root = args.run_dir.resolve(); target = (args.output_dir or root).resolve()
    if args.replay and (target == root or target.is_relative_to(root)):
        parser.error('Replay output must be outside protected evidence')
    if args.replay and target.exists() and any(target.iterdir()): parser.error('Replay output must be empty')
    protected = {str(p.relative_to(root)): runner.sha(p) for p in root.rglob('*') if p.is_file()}
    result, work = analyze(root); write_reports(target, result, work)
    if args.replay:
        after = {str(p.relative_to(root)): runner.sha(p) for p in root.rglob('*') if p.is_file()}
        if after != protected: raise RuntimeError('Protected evidence changed during replay')
        matches = {name: (root / name).is_file() and (root / name).read_bytes() == (target / name).read_bytes() for name in REPORTS}
        runner.atomic_json(target / 'REPLAY.json', dict(byte_identical=all(matches.values()), matches=matches,
            protected_unchanged=True, historical_integration_status='HOLD_UNCHANGED'))
        if not all(matches.values()): return 2
    return 0 if result['validity'] == 'PASS' and result['completeness'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
