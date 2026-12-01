"""Raw-evidence replay for the explicitly frozen round14 experiment roles.

No source checkout, compiler, solver or archived binary is executed. Source
identities are authenticated from Git blobs; every actual input read is relocated
inside the evidence directory. Original paths only reconstruct recorded launches.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from fractions import Fraction as F
import json
import math
from pathlib import Path
import statistics

if __package__:
    from . import query_adaptive14 as runner
else:
    import query_adaptive14 as runner

inherited, validation, checks = runner.inherited, runner.validation, runner.checks
sha, atomic_json = runner.sha, runner.atomic_json


def _mar(path, task):
    """Preserve serialized decimal values after the public MAR reader validates."""
    cards, evidence = checks.metadata(task)
    tokens = iter(path.read_text().split()); points = {}
    if next(tokens) != 'MAR' or int(next(tokens)) != len(cards):
        raise ValueError('MAR header differs')
    for variable, cardinality in enumerate(cards):
        if int(next(tokens)) != cardinality:
            raise ValueError('MAR cardinality differs')
        row = [F(next(tokens)) for _ in range(cardinality)]
        if any(p < 0 or p > 1 for p in row) or abs(sum(row)-1) > F(1, 10**7):
            raise ValueError('MAR probability row differs')
        if variable in evidence and any(abs(p-int(state == evidence[variable])) > F(1, 10**10) for state, p in enumerate(row)):
            raise ValueError('MAR evidence differs')
        points.update({(variable, state): p for state, p in enumerate(row)})
    if next(tokens, None) is not None:
        raise ValueError('Trailing MAR tokens')
    return points


def _dense_truths(root, payload, issues):
    truths = {}
    for model in payload.get('dense_models', []):
        task = runner._relocated(model, root)
        inherited.verify_input(task)
        parsed = runner.dense13.read_model(task['model'])
        if parsed['cards'] != model['cards'] or sorted(map(list, parsed['evidence'].items())) != model['evidence_assignments']:
            issues.append('Dense source domains/evidence differ:' + model['name'])
        if runner.dense13.properties(parsed) != model['properties']:
            issues.append('Dense source support/rank disclosure differs:' + model['name'])
        if model['panel'] == 'generic':
            if model.get('truth') is not None:
                issues.append('Generic dense model has an undeclared oracle:' + model['name'])
            continue
        truth = runner.dense13.exact_truth(parsed, limit=1024)
        if truth != model['truth'] or truth['positive_mass'] is not True:
            issues.append('Dense independent exact oracle differs:' + model['name'])
        truths[model['model_sha256'], model['evidence_sha256']] = truth['rows']
    return truths


def _summary(rows, jobs, pairs, plan, metrics):
    arms = {}
    for arm in plan['arms']:
        selected = [row for row in rows if row['arm'] == arm]
        completed = [row for row in selected if row.get('complete_within_contract') is True]
        walls = [row['wall_s'] for row in selected]
        planned = sum(job['arm'] == arm for job in jobs)
        expected = defaultdict(list)
        actual = defaultdict(list)
        for job in jobs:
            if job['arm'] == arm: expected[job['cohort'], job['task']].append(job)
        for row in selected: actual[row['cohort'], row['task'], row['replicate']].append(row)
        task_repeats = []
        for (cohort, task), task_jobs in sorted(expected.items()):
            repeats = []
            for job in sorted(task_jobs, key=lambda value: value['replicate']):
                candidates = actual[cohort, task, job['replicate']]
                row = candidates[0] if len(candidates) == 1 else None
                metric = metrics.get(job['job'])
                repeats.append(dict(replicate=job['replicate'], recorded=row is not None,
                    complete=row.get('complete_within_contract') is True if row else None,
                    coverage={key: metric[key] for key in ('coordinate_coverage', 'complete_variable_coverage',
                        'published_coordinates', 'complete_variables', 'requested_coordinates', 'requested_variables')} if metric else None,
                    point_coordinates=(row.get('K', 0) or 0) if row and row.get('complete_within_contract') and arm in runner.COMPARATORS else 0,
                    point_coverage=float(row.get('complete_within_contract') is True) if row and arm in runner.COMPARATORS else None,
                    point_output_only=arm in runner.COMPARATORS))
            task_repeats.append(dict(cohort=cohort, task=task,
                required_replicates=sorted(job['replicate'] for job in task_jobs), repeats=repeats,
                complete_every_repeat=bool(repeats) and all(value['complete'] is True for value in repeats)))
        every = [dict(cohort=value['cohort'], task=value['task']) for value in task_repeats if value['complete_every_repeat']]
        arms[arm] = dict(cells=len(selected), planned_cells=planned, missing_cells=planned-len(selected),
            complete=len(completed), noncomplete=len(selected)-len(completed),
            complete_every_repeat=len(every), complete_every_repeat_tasks=every, task_repeats=task_repeats,
            by_replicate={str(rep): dict(planned_cells=sum(job['arm'] == arm and job['replicate'] == rep for job in jobs),
                recorded_cells=sum(row['replicate'] == rep for row in selected),
                complete=sum(row['replicate'] == rep for row in completed)) for rep in sorted({job['replicate'] for job in jobs if job['arm'] == arm})},
            converged=sum(row.get('converged_within_contract') is True for row in selected),
            published=sum(row.get('published', 0) or 0 for row in selected) if arm in plan['pgm_arms'] else None,
            point_coordinates=sum(row.get('K', 0) or 0 for row in completed) if arm in runner.COMPARATORS else 0,
            outcomes=dict(sorted(Counter(row.get('receipt_outcome', 'UNKNOWN') for row in selected).items())),
            censored=sum(bool(row.get('censored_output') or row.get('resource_nonanswer')) for row in selected),
            charged_wall_s=sum(walls),
            median_successful_wall_s=statistics.median(row['wall_s'] for row in completed) if completed else None,
            below_accepted_attempt_max=sum(bool((row.get('return_diagnostic') or {}).get('below_accepted_attempt_max')) for row in selected))
    comparisons = {}
    for name, reference in plan['comparisons'].items():
        values = pairs[name]
        expected_pairs = sum(job['arm'] == 'PGM_AUTOMATIC' for job in jobs)
        comparisons[name] = dict(reference=reference, paired_cells=len(values), expected_pairs=expected_pairs,
            missing_pairs=expected_pairs-len(values),
            completion_gains=[dict(task=p['task'], replicate=p['replicate']) for p in values if p['differences']['completion'] > 0],
            completion_losses=[dict(task=p['task'], replicate=p['replicate']) for p in values if p['differences']['completion'] < 0],
            coordinate_gains=sum(len(p['coordinate_gains']) for p in values),
            coordinate_losses=sum(len(p['coordinate_losses']) for p in values),
            variable_gains=sum(len(p['variable_gains']) for p in values),
            variable_losses=sum(len(p['variable_losses']) for p in values))
    costs = []
    for reference in [arm for arm in plan['arms'] if arm != 'PGM_AUTOMATIC']:
        bykey = {(row['cohort'], row['task'], row['replicate']): row for row in rows if row['arm'] == reference}
        matched = []
        for row in rows:
            other = bykey.get((row['cohort'], row['task'], row['replicate']))
            if (row['arm'] == 'PGM_AUTOMATIC' and other and row.get('complete_within_contract')
                    and other.get('complete_within_contract') and other['wall_s'] > 0):
                matched.append(dict(task=row['task'], replicate=row['replicate'], candidate_wall_s=row['wall_s'],
                    reference_wall_s=other['wall_s'], ratio=row['wall_s']/other['wall_s']))
        costs.append(dict(reference=reference, mutual_completions=len(matched),
            median_paired_wall_ratio=statistics.median(value['ratio'] for value in matched) if matched else None,
            matched_cells=matched, descriptive_only=True))
    return dict(arms=arms, comparisons=comparisons, costs=costs)


def analyze(args):
    root = Path(args.run_dir).resolve()
    config = json.loads((root/'FREEZE.json').read_text())
    plan = runner.protocol(config['panel']); jobs = runner.load_jobs(root, config); issues = []
    archive = runner.archived_identity(root, config, issues)
    for name, digest in config['harness_files'].items():
        if Path(name).name != name or sha(runner.HERE/name) != digest:
            issues.append('Analyzer/harness differs:' + name)
    for relative, digest in config['normative_documents'].items():
        if not runner._safe_relative(relative) or sha(runner.REPO/relative) != digest:
            issues.append('Normative document differs:' + relative)
    payload = json.loads((root/'INPUTS.json').read_text())
    # load_jobs already authenticates the input recipe and every copied byte.
    truths = _dense_truths(root, payload, issues)
    originals = {(cohort, task['name']): task for cohort, values in config['tasks_by_cohort'].items() for task in values}
    tasks = {key: runner._relocated(task, root) for key, task in originals.items()}
    rows = []
    for path in sorted((root/'runs').glob('*/cell.json')):
        row = json.loads(path.read_text()); rows.append(row)
        if path.parent.name != row.get('job'):
            issues.append('Cell directory/job differs:' + path.parent.name)
    inventory = inherited.check_job_inventory(config, jobs, rows)
    missing = [value.removeprefix('Missing cell:') for value in inventory if value.startswith('Missing cell:')]
    issues += [value for value in inventory if not value.startswith('Missing cell:')]
    events = runner._events(root/'RECEIPTS.jsonl')
    order_faults = validation.validate_execution_order(jobs, events)
    pending = [value for value in order_faults if value == 'Unclosed outer START']
    issues += [value for value in order_faults if value != 'Unclosed outer START']
    receipts = checks.receipts(root/'RECEIPTS.jsonl')
    starts, terminals = defaultdict(list), defaultdict(list)
    for event in events:
        if event.get('kind') == 'START': starts[event.get('job')].append(event)
    for receipt in receipts: terminals[receipt.get('job')].append(receipt)
    byjob = {job['job']: job for job in jobs}
    if any(name not in byjob or len(values) != 1 for name, values in terminals.items()):
        issues.append('Unexpected/duplicate terminal receipt')
    budget = runner.budget_accounting(root, config, receipts, issues)
    recomputed, published, metrics, points, used_oracles = [], {}, {}, {}, set()
    compared_fields = ('output_valid', 'contract_valid', 'all_queries_returned', 'complete_within_contract',
        'published', 'published_rows', 'K', 'wall_s', 'receipt_jid', 'receipt_outcome', 'returncode',
        'artifact_sha256', 'computation_records', 'return_diagnostic', 'publication_projection_audit',
        'converged_within_contract', 'framework_faults', 'identity_before_ok', 'identity_after_ok', 'identity_ok')
    for row in rows:
        job = byjob.get(row.get('job'))
        if job is None:
            continue
        name = job['job']
        if len(starts[name]) != 1 or len(terminals[name]) != 1:
            pending.append('Missing start/terminal for recorded cell:' + name)
            continue
        receipt = terminals[name][0]; task = tasks[job['cohort'], job['task']]
        original = originals[job['cohort'], job['task']]; folder = root/'runs'/name
        try:
            launch = json.loads((folder/'launch.json').read_text())
            issues.extend(fault+':'+name for fault in runner.receipt_binding_faults(config, original, job, receipt, starts[name][0], launch))
            fault = validation.receipt_outcome_fault(receipt, job['arm'])
            if fault: issues.append(fault+':'+name)
            if any(type(receipt.get(key)) not in (int, float) or not math.isfinite(receipt[key]) or receipt[key] < 0
                    for key in ('wall_s', 'peak_tree_rss_bytes')):
                issues.append('Invalid receipt metric:' + name)
                continue
            if any(row.get(key) is not True for key in ('identity_before_ok', 'identity_after_ok', 'identity_ok')):
                issues.append('Execution identity failed:' + name)
            validation.old.check_cell_artifacts(folder, row, issues)
            inherited.verify_input(task)
            checked = runner.read_cell(config, task, job, folder, receipt, row.get('identity_ok') is True)
            for field in compared_fields:
                if checked.get(field) != row.get(field): issues.append('Recomputed cell differs:' + name + ':' + field)
            if (not checked.get('output_valid') or not checked.get('contract_valid')) and not checked.get('censored_output'):
                issues.append('Output/contract invalid:' + name + ':' + str(checked.get('validation_error') or checked.get('validation_faults') or checked.get('contract_faults')))
            checked['panel'] = task.get('panel', 'external'); recomputed.append(checked)
            if job['arm'] in plan['pgm_arms']:
                pubs = checked.get('published_rows') or {}; cards, evidence = checks.metadata(task)
                if validation.prior.partial_simplex_faults(pubs, cards, evidence): issues.append('Partial simplex fault:' + name)
                binding = task['model_sha256'], task['evidence_sha256']
                published[(':'.join(binding), job['cohort']+':'+job['task']+':'+job['arm'], job['replicate'])] = pubs
                metrics[name] = validation.metric_record(task, checked, pubs, receipt['wall_s'])
                if binding in truths:
                    if pubs: used_oracles.add(binding)
                    for coordinate, value in pubs.items():
                        if coordinate not in truths[binding] or not F(value['lo']) <= F(truths[binding][coordinate]) <= F(value['hi']):
                            issues.append('Independent exact oracle conflict:' + name + ':' + coordinate)
            elif checked.get('complete_within_contract'):
                points[job['cohort'], job['task'], job['arm'], job['replicate']] = _mar(folder/'output.MAR', task)
        except (OSError, ValueError, KeyError, TypeError, IndexError, StopIteration) as error:
            issues.append('Raw cell replay failed:' + name + ':' + type(error).__name__ + ':' + str(error))
    deterministic, pac = validation.prior.interval_conflicts(published)
    if deterministic: issues.append('Deterministic interval conflict')
    if pac: issues.append('PAC interval conflict')
    jt_compared, jt_outside, errors = 0, 0, []
    for row in recomputed:
        task = tasks[row['cohort'], row['task']]
        # Comparator repetition one is the declared reference for all PGM repeats.
        jt = points.get((row['cohort'], row['task'], 'LIBDAI_JT', 1))
        if row['arm'] in plan['pgm_arms'] and jt:
            for coordinate, value in (row.get('published_rows') or {}).items():
                key = tuple(map(int, coordinate.split(':')))
                if key in jt:
                    jt_compared += 1
                    jt_outside += max(F(value['lo'])-jt[key], jt[key]-F(value['hi']), F(0)) > validation.prior.ALLOWANCE
        elif row['arm'] in runner.COMPARATORS and row.get('complete_within_contract'):
            point = points.get((row['cohort'], row['task'], row['arm'], row['replicate']))
            truth = truths.get((task['model_sha256'], task['evidence_sha256']))
            if row['arm'] == 'LIBDAI_JT' and truth is None: continue
            reference = {tuple(map(int, key.split(':'))): F(value) for key, value in truth.items()} if truth else jt
            if point is None or reference is None: continue
            requested = inherited.requested_coordinates(task)
            differences = [abs(point[key]-reference[key]) for key in sorted(requested)]
            maximum = max(differences, default=F(0)); epsilon = F(task.get('epsilon', config['epsilon']))
            errors.append(dict(job=row['job'], reference='independent exact rational truth' if truth else 'JT floating comparator',
                requested_coordinates=len(requested), max_absolute_error=str(maximum), max_absolute_error_float=float(maximum),
                coordinates_above_epsilon=sum(value > epsilon for value in differences),
                coordinates_above_allowance=sum(value > validation.prior.ALLOWANCE for value in differences),
                epsilon=str(epsilon), allowance=str(validation.prior.ALLOWANCE), converged=row.get('converged_within_contract')))
            if truth and row['arm'] == 'LIBDAI_JT' and maximum > validation.prior.ALLOWANCE:
                issues.append('JT independent oracle disagreement:' + row['job'])
    if jt_outside: issues.append('PGM/JT disagreement')
    pairs = {name: {cohort: validation.paired_metrics(jobs, metrics, cohort, baseline=reference)
        for cohort in runner.COHORTS} for name, reference in plan['comparisons'].items()}
    cohorts, panels = {}, {}
    for cohort in runner.COHORTS:
        selected = [row for row in recomputed if row['cohort'] == cohort]
        planned = [job for job in jobs if job['cohort'] == cohort]
        cohorts[cohort] = _summary(selected, planned, {name: values[cohort] for name, values in pairs.items()}, plan, metrics)
        for panel in sorted({tasks[job['cohort'], job['task']].get('panel', 'external') for job in planned}):
            subset = [job for job in planned if tasks[job['cohort'], job['task']].get('panel', 'external') == panel]
            names = {job['task'] for job in subset}
            panels[cohort+'/'+panel] = _summary([row for row in selected if row['task'] in names], subset,
                {name: [pair for pair in values[cohort] if pair['task'] in names] for name, values in pairs.items()}, plan, metrics)
    complete = not pending and len(rows) == len(receipts) == len(recomputed) == len(jobs) == plan['expected_cells']
    losses = any(value['completion_losses'] or value['coordinate_losses'] or value['variable_losses']
        for cohort in cohorts.values() for value in cohort['comparisons'].values())
    pair_complete = all(value['missing_pairs'] == 0 for cohort in cohorts.values() for value in cohort['comparisons'].values())
    result = dict(schema='PGM_QUERY_ADAPTIVE_ANALYSIS_14', panel=config['panel'], freeze_sha256=sha(root/'FREEZE.json'),
        jobs_sha256=sha(root/'JOBS.json'), inputs_sha256=sha(root/'INPUTS.json'),
        validity='FAIL' if issues else 'PASS' if complete and pair_complete else 'INCOMPLETE',
        completeness='PASS' if complete else 'INCOMPLETE', recorded_cells=len(rows), expected_cells=plan['expected_cells'],
        missing_cells=missing, pending_evidence=sorted(set(pending)), issues=sorted(set(issues)),
        archive_identity=archive, budget=budget, charged_s=budget['total_at_analysis_s'], ceiling_s=plan['total_ceiling_s'],
        cohorts=cohorts, panels=panels, pairs=pairs, deterministic_conflicts=deterministic, pac_conflicts=pac,
        jt_coordinates_compared=jt_compared, jt_outside_allowance=jt_outside, numerical_comparison_allowance=str(validation.prior.ALLOWANCE),
        exact_oracle_models=len(truths), oracle_models_with_scored_coordinates=len(used_oracles), comparator_point_errors=errors,
        observed_preservation='OBSERVED_LOSSES' if losses else 'NO_OBSERVED_LOSS' if pair_complete else 'INCOMPLETE',
        release='REVIEW_REQUIRED', statistical_decision=None, speed_claim=False,
        censored=[dict(job=row['job'], arm=row['arm'], outcome=row['receipt_outcome'], reason=row.get('censored_reason'))
            for row in recomputed if row.get('censored_output') or row.get('resource_nonanswer')],
        return_diagnostics=[dict(job=row['job'], cohort=row['cohort'], task=row['task'], arm=row['arm'], replicate=row['replicate'],
            **row['return_diagnostic']) for row in recomputed if row.get('return_diagnostic')],
        publication_projection_audits=[dict(job=row['job'], **row['publication_projection_audit']) for row in recomputed if row.get('publication_projection_audit')],
        computation_execution=[dict(job=row['job'], programs=row['computation_records']) for row in recomputed if row.get('computation_records')],
        note='Exposed regression only. BP point/convergence outputs are not certificates; JT is a floating comparator. Count deficits alone never establish erasure. No statistical noninferiority, runtime dominance or automatic promotion claim.')
    atomic_json(root/'ANALYSIS.json', result); atomic_json(root/'PAIRS.json', pairs)
    atomic_json(root/'RETURN_BOUNDARIES.json', dict(return_diagnostics=result['return_diagnostics'], publication_projection_audits=result['publication_projection_audits']))
    lines = ['# Query-adaptive regression: '+config['panel'], '',
        'Validity: '+result['validity']+'. Inventory: '+result['completeness']+'. Preservation: '+result['observed_preservation']+'.', '',
        '| Cohort / panel | Arm | Complete / recorded / planned | All repeats / tasks | Censored | Charged seconds |', '|---|---|---:|---:|---:|---:|']
    for group, summary in panels.items():
        for arm, value in summary['arms'].items():
            lines.append(f"| {group} | {arm} | {value['complete']}/{value['cells']}/{value['planned_cells']} | {value['complete_every_repeat']}/{len(value['task_repeats'])} | {value['censored']} | {value['charged_wall_s']:.6g} |")
    lines += ['', '| Cohort | Comparison | Completion gains / losses | Coordinate gains / losses | Variable gains / losses | Unpaired |', '|---|---|---:|---:|---:|---:|']
    for cohort, summary in cohorts.items():
        for name, value in summary['comparisons'].items():
            lines.append(f"| {cohort} | {name} | {len(value['completion_gains'])}/{len(value['completion_losses'])} | {value['coordinate_gains']}/{value['coordinate_losses']} | {value['variable_gains']}/{value['variable_losses']} | {value['missing_pairs']} |")
    lines += ['', 'Total admitted-phase charge: '+format(budget['total_at_analysis_s'], '.6g')+' / '+str(plan['total_ceiling_s'])+' seconds.',
        '', result['note'], '', 'JSON retains all comparisons, same-repeat mutual-success costs, raw replay faults, independent oracle checks and projection metadata.']
    (root/'REPORT.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(panel=config['panel'], validity=result['validity'], cells=len(rows), issues=len(result['issues']),
        observed_preservation=result['observed_preservation'])), flush=True)
    return 0 if result['validity'] == 'PASS' else 1
