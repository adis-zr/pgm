#!/usr/bin/env python3
"""Round9: strict raw-evidence validation and frozen finite-panel performance inference.

The hard certificate/resource/source gates are inherited from round8. Timed
per-repeat losses remain visible but are not silently equated with invalidity.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess

if __package__:
    from . import run_query_performance9 as runner
    from . import analyze_pac_execution8 as old
    from . import performance_statistics9 as stats
else:
    import run_query_performance9 as runner
    import analyze_pac_execution8 as old
    import performance_statistics9 as stats
h = old.h
prior = old.prior
METRICS = ('completion', 'coordinate_coverage', 'complete_variable_coverage', 'time_utility')
REPORT_NAMES = ('ANALYSIS.json', 'PAIRS.csv', 'CONTRACTS.csv', 'REPORT.md')
PGM_ARMS = {'MAIN_AUTOMATIC', 'PGM_AUTOMATIC', 'MAIN_A', 'MAIN_B'}
PRIMARY_COUNTS = {'all_marginal': 61, 'query': 60, 'former_unseen': 10, 'aa': 8}


def _safe_relative(relative):
    return isinstance(relative, str) and bool(relative) and not Path(relative).is_absolute() and '..' not in Path(relative).parts and not any(c in relative for c in ('\n', '\r', '\0'))


def relocate_task(task, frozen, repo=None):
    """Resolve only authenticated checkout-relative input paths; never probe creator paths."""
    repo = Path(repo or runner.REPO).resolve()
    out = dict(task)
    for field in ('model', 'evidence'):
        relative = task.get(field + '_relative')
        if relative is None:
            original = Path(task[field])
            if not original.is_absolute():
                relative = str(original)
            else:
                for root in frozen.get('roots', {}).values():
                    try:
                        relative = str(original.relative_to(Path(root['path'])))
                        break
                    except ValueError:
                        pass
        if not _safe_relative(relative):
            raise ValueError('No safe relative input binding: ' + task['name'] + ':' + field)
        resolved = (repo / relative).resolve()
        if not resolved.is_relative_to(repo):
            raise ValueError('Input escapes restored checkout')
        out[field] = str(resolved)
    return out


def source_objects(frozen, issues, repo=None):
    """Authenticate every source root from Git blobs, including the detached harness."""
    repo = Path(repo or runner.REPO).resolve()
    records = {}
    if set(frozen.get('roots', {})) != {'baseline', 'candidate', 'harness'}:
        issues.append('Expected baseline, candidate and harness source roots')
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
    return dict(status='CHECKED' if set(records) == {'baseline', 'candidate', 'harness'} and all(r['status'] == 'CHECKED' for r in records.values()) else 'FAIL', roots=records,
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
        digest = h.sha(path)
        if digest != record.get('sha256') or original in required and digest != required[original]:
            issues.append('Archived artifact hash differs:' + original)
        checked.append(dict(path=relative, sha256=digest))
    for name, digest in sorted(frozen.get('input_manifests', {}).items()):
        path = runner.HERE / name
        if Path(name).name != name or not path.is_file() or h.sha(path) != digest:
            issues.append('Input manifest differs:' + name)
    objects = source_objects(frozen, issues)
    return dict(required_artifacts=len(required), archived_artifacts=len(archives), verified_packet_files=checked, source_objects=objects)



def budget_accounting(root, frozen, scored_receipts, issues):
    """Hash-bound portable pre-score ledgers plus unique scored terminal receipts."""
    root = Path(root).resolve()
    seen, precharge, prereceipts, files = set(), 0., 0, []
    archive = frozen.get('archived_charge_ledgers', {})
    originals = frozen.get('external_charge_ledgers', [])
    if len(originals) != len(set(originals)) or set(archive) != set(originals):
        issues.append('Archived prior charge ledger inventory differs')
    entries = [frozen.get('setup_receipts', {})] + [archive.get(original, {}) for original in originals]
    for record in entries:
        relative = record.get('path')
        if not _safe_relative(relative):
            issues.append('Missing/unsafe prior charge ledger')
            continue
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or not path.is_file() or h.sha(path) != record.get('sha256'):
            issues.append('Prior charge ledger missing or changed:' + relative)
            continue
        files.append(dict(path=relative, sha256=record['sha256']))
        for receipt in h.receipts(path):
            jid, wall = receipt.get('jid'), receipt.get('wall_s')
            if not jid or jid in seen or type(wall) not in (int, float) or not math.isfinite(wall) or wall < 0:
                issues.append('Duplicate/invalid prior charged receipt:' + str(jid))
                continue
            seen.add(jid)
            precharge += wall
            prereceipts += 1
    if precharge != frozen.get('pre_scoring_charged_s'):
        issues.append('Recomputed pre-scoring charge differs')
    scored = 0.
    for receipt in scored_receipts:
        jid, wall = receipt.get('jid'), receipt.get('wall_s')
        if not jid or jid in seen or type(wall) not in (int, float) or not math.isfinite(wall) or wall < 0:
            issues.append('Duplicate/invalid total charged receipt:' + str(jid))
            continue
        seen.add(jid)
        scored += wall
    total = precharge + scored
    if frozen.get('total_ceiling_s') != 24000 or frozen.get('scored_ceiling_s') != 21000:
        issues.append('Frozen compute ceilings differ from protocol')
    if total > frozen.get('total_ceiling_s', 0):
        issues.append('Total compute ceiling exceeded')
    return dict(pre_scoring_s=precharge, scored_s=scored, total_at_analysis_s=total, pre_scoring_receipts=prereceipts,
                total_unique_receipts=len(seen), total_ceiling_s=frozen.get('total_ceiling_s'), verified_prior_ledgers=files,
                scope='Frozen pre-scoring ledgers plus scored receipts. Later analysis/packaging costs are separately reconciled in the delivery sidecar.')

def validate_jobs(frozen, jobs, rows):
    """Exact manifest, not the Cartesian product of every arm and every repetition."""
    issues = []
    byjob = {}
    bindings = ('job', 'cohort', 'phase', 'task', 'arm', 'replicate', 'seed', 'pair_id', 'pair_position', 'schedule_index')
    tasks = frozen['tasks_by_cohort']
    for index, job in enumerate(jobs):
        name = job.get('job')
        if not isinstance(name, str) or Path(name).name != name or name in byjob:
            issues.append('Unsafe/duplicate planned job:' + str(name))
            continue
        byjob[name] = job
        if job.get('schedule_index') != index:
            issues.append('Planned schedule index mismatch:' + name)
        cohort = job.get('cohort')
        allowed = {'MAIN_A', 'MAIN_B'} if cohort == 'aa' else {'MAIN_AUTOMATIC', 'PGM_AUTOMATIC', 'LIBDAI_JT', 'LIBDAI_BP'}
        if cohort not in tasks or job.get('task') not in {t['name'] for t in tasks.get(cohort, [])} or job.get('arm') not in allowed:
            issues.append('Planned task/arm binding mismatch:' + name)
        repeats = (1, 5) if str(job.get('arm')).startswith('LIBDAI') else tuple(range(1, 9))
        if type(job.get('replicate')) is not int or job['replicate'] not in repeats:
            issues.append('Unplanned repetition:' + name)
        if type(job.get('seed')) is not int or job['seed'] < 0:
            issues.append('Invalid frozen seed:' + name)
    counts = Counter(r.get('job') for r in rows)
    for name, count in counts.items():
        if count != 1:
            issues.append('Duplicate recorded job:' + str(name))
    missing, extra = sorted(set(byjob) - set(counts)), sorted(set(counts) - set(byjob))
    if extra:
        issues.append('Unexpected scored cells')
    for row in rows:
        planned = byjob.get(row.get('job'))
        if planned and any(row.get(key) != planned.get(key) for key in bindings):
            issues.append('Cell/planned job binding differs:' + row['job'])
    # Count and pair balance are independently verified, not merely trusted in JOBS.json.
    expected = set()
    for cohort, ts in tasks.items():
        aa = cohort == 'aa'
        for task in ts:
            for arm in (('MAIN_A', 'MAIN_B') if aa else ('MAIN_AUTOMATIC', 'PGM_AUTOMATIC', 'LIBDAI_JT', 'LIBDAI_BP')):
                for repeat in ((1, 5) if arm.startswith('LIBDAI') else range(1, 9)):
                    expected.add((cohort, task['name'], arm, repeat))
    actual = [(j['cohort'], j['task'], j['arm'], j['replicate']) for j in jobs]
    if set(actual) != expected or len(actual) != len(expected):
        issues.append('Frozen JOBS does not match the prespecified arm/repetition design')
    pairs = defaultdict(list)
    for job in jobs:
        if job['arm'] in PGM_ARMS:
            pairs[job['pair_id']].append(job)
    order_counts = defaultdict(Counter)
    seen_seeds = {}
    for pair_id, pair in pairs.items():
        if len(pair) != 2 or {j['pair_position'] for j in pair} != {0, 1} or len({(j['cohort'], j['task'], j['replicate'], j['seed']) for j in pair}) != 1:
            issues.append('Unpaired/mismatched frozen seed:' + str(pair_id))
            continue
        j = pair[0]
        expected_arms = {'MAIN_A', 'MAIN_B'} if j['cohort'] == 'aa' else {'MAIN_AUTOMATIC', 'PGM_AUTOMATIC'}
        if {p['arm'] for p in pair} != expected_arms:
            issues.append('Wrong paired arms:' + str(pair_id))
        if j['seed'] in seen_seeds and seen_seeds[j['seed']] != pair_id:
            issues.append('Seed reused between independent pairs:' + str(pair_id))
        seen_seeds[j['seed']] = pair_id
        first = min(pair, key=lambda p: p['pair_position'])['arm']
        order_counts[j['cohort'], j['task']][first] += 1
    if any(sorted(count.values()) != [4, 4] for count in order_counts.values()):
        issues.append('Unbalanced AB/BA order')
    return dict(issues=issues, missing=missing, extra=extra, expected_jobs=len(expected), byjob=byjob)




def receipt_outcome_fault(receipt, arm=None):
    outcome = receipt.get('outcome')
    if isinstance(arm, str) and arm.startswith('LIBDAI') and outcome == 'NONZERO_EXIT' and receipt.get('returncode') not in (None, 0):
        return None  # External algorithm failure is a retained, censored nonanswer.
    if outcome not in {'COMPLETED', 'TIMEOUT_KILL', 'MEMORY_KILL'}:
        return 'Unexpected outer execution failure:' + str(outcome)
    if outcome == 'COMPLETED' and receipt.get('returncode') != 0:
        return 'Completed receipt has nonzero exit'
    return None

def validate_execution_order(jobs, events):
    """START/terminal alternation proves the observed ledger is a serial prefix."""
    issues, completed, active = [], [], None
    planned = [j['job'] for j in jobs]
    for event in events:
        kind = event.get('kind')
        if kind == 'START':
            if active is not None or len(completed) >= len(planned) or event.get('job') != planned[len(completed)]:
                issues.append('Execution order/overlap differs from frozen JOBS')
            if not event.get('jid'):
                issues.append('START lacks receipt identity')
            active = (event.get('job'), event.get('jid'))
        elif kind == 'SPAWNED':
            if active != (event.get('job'), event.get('jid')):
                issues.append('SPAWNED outside active job')
        elif kind == 'RECEIPT':
            if active != (event.get('job'), event.get('jid')):
                issues.append('Terminal receipt lacks matching serial START')
            completed.append(event.get('job'))
            active = None
        else:
            issues.append('Unknown outer ledger event:' + str(kind))
    if active is not None:
        issues.append('Unclosed outer START')
    if completed != planned[:len(completed)]:
        issues.append('Terminal receipts are not the frozen execution prefix')
    return issues

def metric_record(task, checked, delivered, wall_s):
    requested = runner.requested_coordinates(task)
    keys = {f'{v}:{a}' for v, a in requested}
    coordinates = keys & set(delivered)
    cards, evidence = h.metadata(task)
    variables = {v for v, _ in requested if v not in evidence}
    complete_variables = {v for v in variables if all(f'{v}:{a}' in coordinates for a in range(cards[v]))}
    complete = checked.get('complete_within_contract') is True
    deadline = float(task.get('outer_seconds', 20))
    if not math.isfinite(wall_s) or wall_s < 0 or deadline <= 0:
        raise ValueError('Invalid metric clock')
    if complete and wall_s > deadline:
        raise ValueError('Late completion cannot receive time utility')
    return dict(completion=float(complete), coordinate_coverage=len(coordinates) / len(keys) if keys else float(complete),
                complete_variable_coverage=len(complete_variables) / len(variables) if variables else float(complete),
                time_utility=1 - wall_s / deadline if complete else 0.,
                published_coordinates=sorted(coordinates), complete_variables=sorted(complete_variables),
                requested_coordinates=len(keys), requested_variables=len(variables), deadline_s=deadline,
                restricted_time_s=wall_s if complete else deadline,
                observed_completion_time_s=wall_s if complete else None,
                completion_time_censoring=None if complete else 'T > contract deadline (no answer under this contract)')


def paired_metrics(jobs, cells, cohort, candidate='PGM_AUTOMATIC', baseline='MAIN_AUTOMATIC'):
    bykey = {(j['cohort'], j['task'], j['arm'], j['replicate']): j for j in jobs}
    records = []
    for key, job in sorted(bykey.items()):
        if key[0] != cohort or key[2] != candidate:
            continue
        other = bykey.get((cohort, key[1], baseline, key[3]))
        if not other or job['job'] not in cells or other['job'] not in cells:
            continue
        if job['seed'] != other['seed'] or job['pair_id'] != other['pair_id']:
            raise ValueError('Paired metrics require identical frozen seed and pair identity')
        a, b = cells[job['job']], cells[other['job']]
        records.append(dict(cohort=cohort, task=key[1], replicate=key[3], seed=job['seed'], pair_id=job['pair_id'],
                            candidate=candidate, baseline=baseline,
                            differences={metric: a[metric] - b[metric] for metric in METRICS},
                            candidate_metrics={metric: a[metric] for metric in METRICS}, baseline_metrics={metric: b[metric] for metric in METRICS},
                            coordinate_gains=sorted(set(a['published_coordinates']) - set(b['published_coordinates'])),
                            coordinate_losses=sorted(set(b['published_coordinates']) - set(a['published_coordinates'])),
                            variable_gains=sorted(set(a['complete_variables']) - set(b['complete_variables'])),
                            variable_losses=sorted(set(b['complete_variables']) - set(a['complete_variables']))))
    return records


def performance_summary(jobs, cells, tasks):
    pairs = {cohort: paired_metrics(jobs, cells, cohort) for cohort in ('all_marginal', 'query', 'former_unseen')}
    pairs['aa'] = paired_metrics(jobs, cells, 'aa', 'MAIN_B', 'MAIN_A')
    ni, benefits = {}, {}
    for cohort in ('all_marginal', 'query'):
        for metric in METRICS:
            values = [p['differences'][metric] for p in pairs[cohort]]
            if values:
                ni[cohort + '.' + metric] = stats.paired_metric_interval(values, hypothesis_alpha=.00375, two_sided=True)
    strict = set()
    for name, task in tasks['query'].items():
        cards, evidence = h.metadata(task)
        full = {(v, a) for v, card in enumerate(cards) if v not in evidence for a in range(card)}
        if runner.requested_coordinates(task) < full:
            strict.add(name)
    strict_pairs = [p for p in pairs['query'] if p['task'] in strict]
    for metric in ('completion', 'time_utility'):
        values = [p['differences'][metric] for p in strict_pairs]
        if values:
            benefits[metric] = stats.paired_metric_interval(values, hypothesis_alpha=.01, two_sided=False)
    try:
        decision = stats.classify_performance(ni, benefits)
    except ValueError as error:
        decision = dict(decision='INCOMPLETE', reason=str(error))
    per_task = []
    for cohort, records in pairs.items():
        groups = defaultdict(list)
        for row in records:
            groups[row['task']].append(row)
        for name, group in sorted(groups.items()):
            per_task.append(dict(cohort=cohort, task=name, paired_repetitions=len(group),
                                 differences={metric: stats.paired_metric_interval([p['differences'][metric] for p in group], hypothesis_alpha=.05, two_sided=True) for metric in METRICS},
                                 completion_counts={label: sum(p[label + '_metrics']['completion'] for p in group) for label in ('candidate', 'baseline')},
                                 per_repeat=[dict(replicate=p['replicate'], differences=p['differences']) for p in group],
                                 descriptive_only=True, interval_scope='Individual 95% intervals, not multiplicity-adjusted; never release gates.'))
    return dict(noninferiority=ni, benefits=benefits, decision=decision, paired_records=pairs, per_task=per_task,
                strict_subset_tasks=sorted(strict), strict_subset_pairs=len(strict_pairs),
                aa=dict(descriptive_only=True, never_changes_gates=True, paired_repetitions=len(pairs['aa']),
                        metrics={metric: stats.paired_metric_interval([p['differences'][metric] for p in pairs['aa']], hypothesis_alpha=.05, two_sided=True) for metric in METRICS} if pairs['aa'] else {}),
                estimand='Equal-weight mean over the fixed exposed contracts and independently seeded paired repetitions. No unseen-model inference.',
                assumptions='Independent bounded paired observations with a stable target execution regime. AB/BA balance mitigates order effects but does not prove independence or stationarity. A/A is diagnostic only.')


def descriptive(rows, jobs, cells, tasks, points):
    """Latency and coverage against libDAI are descriptive, with explicit censoring."""
    bykey = {(r['cohort'], r['task'], r['arm'], r['replicate']): r for r in rows}
    cohorts = {}
    for cohort in tasks:
        cohort_jobs = [j for j in jobs if j['cohort'] == cohort]
        arms = sorted({j['arm'] for j in cohort_jobs})
        arm_summary = {}
        for arm in arms:
            scheduled = [j for j in cohort_jobs if j['arm'] == arm]
            observed = [bykey.get((cohort, j['task'], arm, j['replicate'])) for j in scheduled]
            observed = [r for r in observed if r]
            complete = [r for r in observed if r.get('complete_within_contract')]
            distributions = {}
            for name in sorted(tasks[cohort]):
                rr = [r for r in observed if r['task'] == name]
                if not rr:
                    continue
                answer = [r['wall_s'] for r in rr if r.get('complete_within_contract')]
                distributions[name] = dict(observed_repetitions=len(rr), completions=len(answer), completion_rate=len(answer) / len(rr),
                    completion_time_s=answer, nonanswers=len(rr) - len(answer), restricted_time_s=[r['wall_s'] if r.get('complete_within_contract') else float(tasks[cohort][name].get('outer_seconds', 20)) for r in rr],
                    outcome_counts=dict(sorted(Counter(r.get('solver_outcome') or r.get('receipt_outcome') or 'UNKNOWN' for r in rr).items())))
            arm_summary[arm] = dict(planned_cells=len(scheduled), recorded_cells=len(observed), complete_cells=len(complete),
                complete_every_repetition=sorted(name for name, d in distributions.items() if d['completions'] == d['observed_repetitions'] == (2 if arm.startswith('LIBDAI') else 8)),
                completion_rate=len(complete) / len(observed) if observed else None,
                output_kind='uncertified point estimates' if arm == 'LIBDAI_BP' else 'numerical exact-algorithm point estimates' if arm == 'LIBDAI_JT' else 'certified exact/deterministic/PAC intervals',
                by_task=distributions)
        comparisons = []
        if cohort != 'aa':
            for target in ('LIBDAI_JT', 'LIBDAI_BP'):
                for pgm in ('MAIN_AUTOMATIC', 'PGM_AUTOMATIC'):
                    for name in sorted(tasks[cohort]):
                        paired = []
                        for repeat in (1, 5):
                            a, b = bykey.get((cohort, name, pgm, repeat)), bykey.get((cohort, name, target, repeat))
                            if a and b:
                                paired.append(dict(replicate=repeat, pgm_complete=bool(a.get('complete_within_contract')), libdai_complete=bool(b.get('complete_within_contract')),
                                                   wall_ratio=a['wall_s'] / b['wall_s'] if a.get('complete_within_contract') and b.get('complete_within_contract') and b['wall_s'] > 0 else None,
                                                   pgm_wall_s=a['wall_s'] if a.get('complete_within_contract') else None, libdai_wall_s=b['wall_s'] if b.get('complete_within_contract') else None,
                                                   comparator_converged=b.get('converged_within_contract') if target == 'LIBDAI_BP' else None))
                        if paired:
                            ratios = [p['wall_ratio'] for p in paired if p['wall_ratio'] is not None]
                            comparisons.append(dict(task=name, pgm=pgm, comparator=target, mutual_completion_repetitions=len(ratios), median_wall_ratio=statistics.median(ratios) if ratios else None, paired=paired,
                                                    descriptive_only=True))
        cohorts[cohort] = dict(arms=arm_summary, libdai_comparisons=comparisons)
    errors = []
    for key, bp in points.items():
        cohort, name, arm, repeat = key
        if arm != 'LIBDAI_BP':
            continue
        jt = points.get((cohort, name, 'LIBDAI_JT', repeat))
        if jt is None:
            continue
        distances = [abs(bp[c] - jt[c]) for c in runner.requested_coordinates(tasks[cohort][name]) if c in bp and c in jt]
        errors.append(dict(cohort=cohort, task=name, replicate=repeat, compared_coordinates=len(distances),
                           max_absolute_error=max(distances, default=None), mean_absolute_error=sum(distances) / len(distances) if distances else None))
    return dict(cohorts=cohorts, bp_vs_jt_points=errors,
                interpretation='LibDAI full-MAR end-to-end costs are charged before query cropping. BP points are not certificates; JT is numerical exact-algorithm output. Latency ratios use mutual completions only and are not release gates. Missing full answers are censored and receive the full deadline in restricted-time summaries.')


def analyze(root):
    root = Path(root)
    frozen = json.loads((root / 'FREEZE.json').read_text())
    if frozen.get('schema') != 'PGM_QUERY_PERFORMANCE_9':
        raise ValueError('Not query performance round9 freeze')
    issues, faults = [], []
    archive = archived_identity(root, frozen, issues)
    for name, digest in frozen['harness_files'].items():
        if not _safe_relative(name) or not (runner.HERE / name).is_file() or h.sha(runner.HERE / name) != digest:
            issues.append('Frozen harness differs:' + name)
    jobs = runner.load_jobs(root, frozen)
    original_tasks = {cohort: {t['name']: t for t in ts} for cohort, ts in frozen['tasks_by_cohort'].items()}
    tasks = {cohort: {name: relocate_task(t, frozen) for name, t in ts.items()} for cohort, ts in original_tasks.items()}
    for cohort, ts in frozen['tasks_by_cohort'].items():
        if len(original_tasks[cohort]) != len(ts) or len(ts) != PRIMARY_COUNTS.get(cohort):
            issues.append('Frozen cohort task count differs:' + cohort)
    if set(tasks) != set(PRIMARY_COUNTS):
        issues.append('Missing/extra frozen cohort')
    rows = [json.loads(path.read_text()) for path in sorted((root / 'runs').glob('*/cell.json'))]
    inventory = validate_jobs(frozen, jobs, rows)
    issues.extend(inventory['issues'])
    ledger_events = [json.loads(line) for line in (root / 'RECEIPTS.jsonl').read_text().splitlines() if line.strip()]
    issues.extend(validate_execution_order(jobs, ledger_events))
    receipts = h.receipts(root / 'RECEIPTS.jsonl')
    byreceipt = defaultdict(list)
    for receipt in receipts:
        byreceipt[receipt.get('job')].append(receipt)
        outcome_fault = receipt_outcome_fault(receipt, inventory['byjob'].get(receipt.get('job'), {}).get('arm'))
        if outcome_fault:
            issues.append(outcome_fault + ':' + str(receipt.get('job')))
        for metric in ('wall_s', 'peak_tree_rss_bytes'):
            value = receipt.get(metric)
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                issues.append('Invalid receipt metric:' + str(receipt.get('job')) + ':' + metric)
    if len({r.get('jid') for r in receipts}) != len(receipts) or any(not r.get('jid') for r in receipts):
        issues.append('Missing/duplicate receipt ids')
    extra_receipts = sorted(set(byreceipt) - set(inventory['byjob']))
    if extra_receipts:
        issues.append('Receipt without planned job')
    published, delivered, raw_results, points, work, metrics = {}, {}, {}, {}, {}, {}
    censored, contracts, recomputed_rows = [], [], []
    for row in rows:
        job = inventory['byjob'].get(row.get('job'))
        if not job:
            continue
        cohort, name, arm, repeat = (job[k] for k in ('cohort', 'task', 'arm', 'replicate'))
        task, original = tasks[cohort][name], original_tasks[cohort][name]
        key = (cohort + '::' + name, arm, repeat)
        folder = root / 'runs' / job['job']
        terminal = byreceipt.get(job['job'], [])
        if len(terminal) != 1:
            issues.append('Not one terminal receipt:' + job['job'])
            continue
        receipt = terminal[0]
        if any(row.get(ck) != receipt.get(rk) for rk, ck in (('wall_s', 'wall_s'), ('outcome', 'receipt_outcome'), ('returncode', 'returncode'), ('peak_tree_rss_bytes', 'peak_rss_bytes'), ('jid', 'receipt_jid'))):
            issues.append('Cell/receipt mismatch:' + job['job'])
        if any(row.get(k) is not True for k in ('identity_ok', 'identity_before_ok', 'identity_after_ok')):
            issues.append('Recorded before/after identity failed:' + job['job'])
        if receipt.get('cleanup_unresolved') is not False or receipt.get('group_empty_at_receipt') is not True or receipt.get('nested_groups_live_at_receipt') != 0:
            issues.append('Unresolved cleanup:' + job['job'])
        artifact_ok = old.check_cell_artifacts(folder, row, issues)
        try:
            input_ok = all(h.sha(task[field]) == task[field + '_sha256'] == row.get(field + '_sha256') for field in ('model', 'evidence'))
            if task.get('requested_coordinates') is not None and runner.coordinate_hash(task['requested_coordinates']) != task.get('query_sha256'):
                input_ok = False
        except OSError:
            input_ok = False
        if not input_ok:
            issues.append('Input/query binding failed:' + job['job'])
        try:
            launch = json.loads((folder / 'launch.json').read_text())
            if launch.get('task') != original or launch.get('arm') != arm or launch.get('replicate') != repeat or launch.get('job') != job or launch.get('identity_before_ok') is not True:
                raise ValueError('Launch metadata differs')
            command = launch['command']
            original_folder = Path(command[command.index('--output') + 1]).parent if '--output' in command else Path(command[3]).parent
            expected_command = runner.command(frozen, original, arm, repeat, original_folder, job=job)
            if command != expected_command:
                raise ValueError('Command differs from frozen contract')
            expected_env = dict(PYTHONPATH=str(Path(frozen['roots'][runner.ROOT_KEYS.get(arm, 'baseline')]['path']) / 'src'),
                                PGM_NATIVE_CACHE=frozen['roots'][runner.ROOT_KEYS.get(arm, 'baseline')]['native_cache'],
                                CC=frozen['compilers']['CC'], CXX=frozen['compilers']['CXX'], PYTHONHASHSEED='0', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
            if launch.get('environment') != expected_env:
                raise ValueError('Environment differs from frozen source/native identity')
            expected_supervisor = runner.launch_supervisor(frozen, original, arm, repeat, original_folder, expected_command, job=job)
            if launch.get('supervisor') != expected_supervisor:
                raise ValueError('Supervisor differs from frozen contract')
        except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
            issues.append('Launch binding failed:' + job['job'] + ':' + str(error))
        checked = runner.read_cell(frozen, task, arm, repeat, folder, receipt, row.get('identity_ok') is True, job=job)
        for field in ('output_valid', 'contract_valid', 'all_queries_returned', 'complete_within_contract', 'published', 'K', 'identity_before_ok', 'identity_after_ok'):
            if checked.get(field) != row.get(field):
                issues.append('Recomputed ' + field + ' differs:' + job['job'])
        outer = task.get('outer_seconds', 20)
        if arm in PGM_ARMS and (folder / 'result.json').is_file():
            raw = json.loads((folder / 'result.json').read_text())
            raw_results[key], work[job['job']] = raw, old.work_record(raw)
            pubs = checked.get('published_rows') or {}
            published[key] = pubs
            cards, evidence = h.metadata(task)
            if prior.partial_simplex_faults(pubs, cards, evidence):
                issues.append('Partial simplex fault:' + job['job'])
            if not checked.get('output_valid') or not checked.get('contract_valid'):
                faults.append(dict(job=job['job'], validation_faults=checked.get('validation_faults'), contract_faults=checked.get('contract_faults'), error=checked.get('validation_error')))
            if input_ok and artifact_ok and row.get('identity_ok') is True and checked.get('output_valid') and checked.get('contract_valid') and old.checked_receipt(receipt, outer):
                delivered[key] = pubs
        elif arm.startswith('LIBDAI'):
            if checked.get('censored_output'):
                censored.append(dict(job=job['job'], reason=checked.get('censored_reason'), comparator_runtime_failure=receipt.get('outcome') == 'NONZERO_EXIT'))
            elif checked.get('output_valid') and checked.get('complete_within_contract'):
                points[cohort, name, arm, repeat] = h.read_mar(folder / 'output.MAR', task)
            elif receipt.get('outcome') == 'COMPLETED':
                faults.append(dict(job=job['job'], error=checked.get('validation_error')))
        elif receipt.get('outcome') == 'COMPLETED':
            issues.append('Completed PGM cell lacks readable output:' + job['job'])
        if not input_ok or not artifact_ok:
            checked['complete_within_contract'] = False
        recomputed_rows.append(dict(checked, cohort=cohort, task=name))
        if arm in PGM_ARMS:
            metrics[job['job']] = metric_record(task, checked, delivered.get(key, {}), receipt['wall_s'])
        contracts.append(dict(job=job['job'], cohort=cohort, task=name, arm=arm, replicate=repeat, seed=job['seed'], profile=task.get('profile', 'all20'),
                              complete=bool(checked.get('complete_within_contract')), wall_s=receipt['wall_s'], deadline_s=outer,
                              published=len(delivered.get(key, {})) if arm in PGM_ARMS else None, requested=checked.get('K'),
                              guarantee=checked.get('guarantee'), outcome=checked.get('solver_outcome') or receipt.get('outcome'),
                              metrics={m: metrics[job['job']][m] for m in METRICS} if job['job'] in metrics else None))
    if faults:
        issues.append('Raw output or contract faults')
    # Cross-profile and cross-cohort interval consistency uses exact input hashes.
    cross = {}
    for (qualified, arm, repeat), pubs in published.items():
        cohort, name = qualified.split('::', 1)
        task = tasks[cohort][name]
        cross[(task['model_sha256'] + ':' + task['evidence_sha256'], cohort + ':' + name + ':' + arm, repeat)] = pubs
    deterministic, pac = prior.interval_conflicts(cross)
    if deterministic:
        issues.append('Conflicting deterministic intervals')
    saved_classifier = prior._algorithm_class
    try:
        prior._algorithm_class = old.conditional_algorithm_class
        provenance = prior.publication_provenance(raw_results, delivered, issues)
    finally:
        prior._algorithm_class = saved_classifier
    conditional = old.conditional_records(raw_results, issues)
    projection = old.projection_records(raw_results, issues)
    jt_agreement = []
    for (qualified, arm, repeat), pubs in published.items():
        cohort, name = qualified.split('::', 1)
        references = [(r, points[cohort, name, 'LIBDAI_JT', r]) for r in (1, 5) if (cohort, name, 'LIBDAI_JT', r) in points]
        for reference_repeat, point in references:
            outside, count, maximum = 0, 0, F(0)
            for coordinate, published_row in pubs.items():
                c = tuple(map(int, coordinate.split(':')))
                if c not in point:
                    continue
                d = max(F(published_row['lo']) - F(str(point[c])), F(str(point[c])) - F(published_row['hi']), F(0))
                maximum = max(maximum, d)
                outside += d > prior.ALLOWANCE
                count += 1
            jt_agreement.append(dict(cohort=cohort, task=name, arm=arm, replicate=repeat, reference_replicate=reference_repeat, coordinates=count, outside_after_allowance=outside, max_distance=float(maximum)))
            if outside:
                issues.append('JT disagreement:' + qualified + ':' + arm + ':' + str(repeat))
    full = not inventory['missing'] and not inventory['extra'] and len(rows) == len(jobs) == frozen['expected_cells'] == 2748 and len(receipts) == len(jobs)
    charge = sum(r['wall_s'] for r in receipts if type(r.get('wall_s')) in (int, float) and math.isfinite(r['wall_s']) and r['wall_s'] >= 0)
    if charge > frozen['scored_ceiling_s']:
        issues.append('Scoring ceiling exceeded')
    budget = budget_accounting(root, frozen, receipts, issues)
    performance = performance_summary(jobs, metrics, tasks)
    valid = 'FAIL' if issues else 'PASS' if full else 'INCOMPLETE'
    scientific = performance['decision'].get('decision')
    decision = scientific if valid == 'PASS' and full else 'INVALID' if issues else 'INCOMPLETE'
    result = dict(schema='PGM_QUERY_PERFORMANCE_ANALYSIS_9', freeze_sha256=h.sha(root / 'FREEZE.json'), jobs_sha256=h.sha(root / 'JOBS.json'),
                  expected_cells=len(jobs), recorded_cells=len(rows), terminal_receipts=len(receipts), missing_cells=inventory['missing'], extra_cells=inventory['extra'], extra_receipts=extra_receipts,
                  validity=valid, completeness='PASS' if full else 'INCOMPLETE', validation_issues=sorted(set(issues)), artifact_faults=faults,
                  charge_s=charge, scored_ceiling_s=frozen['scored_ceiling_s'], budget_accounting=budget, archived_identity=archive,
                  statistics=performance, descriptive=descriptive(recomputed_rows, jobs, metrics, tasks, points),
                  publication_provenance=provenance, conditional_mechanism=conditional, projection_mechanism=projection, work_and_decisions=work,
                  censored_comparators=censored, deterministic_conflicts=deterministic, pac_conflicts=pac,
                  contract_cells=sorted(contracts, key=lambda r: r['job']),
                  geometry=dict(published_coordinate_instances=sum(len(p) for p in published.values()), jt_coordinate_comparisons=sum(r['coordinates'] for r in jt_agreement), jt_outside=sum(r['outside_after_allowance'] for r in jt_agreement)),
                  jt_agreement=jt_agreement,
                  release=dict(decision=decision, statistical_decision=scientific, production_merge_authorized=False, historical_hold_unchanged=True, mac_qualification_unresolved=True,
                               integration_status='Separate production qualification and review required; historical HOLDs unchanged.'),
                  limitations=[
                    'All61 external models,60 query contracts and10 former holdouts are exposed. Repeated contracts are not independent new models. Primary inference concerns this fixed suite only.',
                    'Hard certificate, geometry, risk, caller witness, inventory, source, native, input, deadline and cleanup checks are never relaxed. A PAC guarantee is not a runtime-completion probability.',
                    'Eight noninferiority intervals share error at most0.03; the two alternative benefit lower bounds share error at most0.02. Material benefit requires a positive lower bound and a frozen material point estimate, not a lower bound exceeding the material threshold.',
                    'Every timed completion, coordinate and complete-variable loss is retained descriptively. A/A and former-unseen performance never adjust primary gates, margins, repetitions or cell selection.',
                    'The confidence bounds assume independent bounded paired observations and a stable target execution regime. Balanced randomized order and A/A diagnostics do not prove these assumptions.',
                    'Failed full answers are censored at the contract; their normalized time utility is0. Actual early-refusal time does not earn a speedup. Nonanswer records do not supply observed full-answer times.',
                    'LibDAI full-MAR work and output are charged before cropping. BP gives uncertified points; JT uses the inherited numerical comparison tolerance. Successful-only ratios are descriptive.',
                    'Complete-variable coverage requires all original states, including for subset-state queries. Coordinates, distributions and full requests are distinct units.',
                    'Statistical PASS is not automatic production promotion. Existing Mac qualification and historical frozen results remain separate and unchanged.'])
    return frozen, rows, result


def write_report(root, result):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    (root / 'ANALYSIS.json').write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n')
    fields = ['cohort', 'task', 'replicate', 'seed', 'pair_id', 'candidate', 'baseline', *METRICS, 'lost_coordinates', 'lost_variables']
    with (root / 'PAIRS.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for cohort, rows in result['statistics']['paired_records'].items():
            for row in rows:
                writer.writerow({**{k: row[k] for k in fields if k in row}, **row['differences'], 'lost_coordinates': len(row['coordinate_losses']), 'lost_variables': len(row['variable_losses'])})
    fields = ['job', 'cohort', 'task', 'arm', 'replicate', 'seed', 'profile', 'complete', 'wall_s', 'deadline_s', 'published', 'requested', 'guarantee', 'outcome', *METRICS]
    with (root / 'CONTRACTS.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in result['contract_cells']:
            writer.writerow({**{k: row.get(k) for k in fields}, **(row['metrics'] or {})})
    lines = ['# Query performance round9', '', f"Validity: **{result['validity']}**. Completeness: **{result['completeness']}**. Statistical decision: **{result['release']['decision']}**.", '',
             f"{result['recorded_cells']}/{result['expected_cells']} cells; {result['charge_s']:.3f}s charged. Production merge is not authorized by this report.", '',
             '| Noninferiority comparison | Mean difference | Lower | Upper | Margin |', '|---|---:|---:|---:|---:|']
    for name, interval in result['statistics']['noninferiority'].items():
        metric = name.split('.', 1)[1]
        lines.append(f"|{name}|{interval['mean']:.6f}|{interval['lower']:.6f}|{interval['upper']:.6f}|{stats.NI_MARGINS[metric]:.2f}|")
    lines += ['', '| Proper-subset query benefit | Mean difference | One-sided lower | Point threshold |', '|---|---:|---:|---:|']
    for metric, interval in result['statistics']['benefits'].items():
        lines.append(f"|{metric}|{interval['mean']:.6f}|{interval['lower']:.6f}|{stats.BENEFIT_THRESHOLDS[metric]:.2f}|")
    lines += ['', '| Cohort | Arm | Complete cells | Planned | Contracts complete every repeat |', '|---|---|---:|---:|---:|']
    for cohort, summary in result['descriptive']['cohorts'].items():
        for arm, value in summary['arms'].items():
            lines.append(f"|{cohort}|{arm}|{value['complete_cells']}|{value['planned_cells']}|{len(value['complete_every_repetition'])}|")
    lines += ['', 'Individual timed losses remain visible:', '', '| Cohort | Lost coordinate instances | Lost distribution instances |', '|---|---:|---:|']
    for cohort, pairs in result['statistics']['paired_records'].items():
        lines.append(f"|{cohort}|{sum(len(p['coordinate_losses']) for p in pairs)}|{sum(len(p['variable_losses']) for p in pairs)}|")
    lines += ['', 'A/A diagnostics do not alter any primary decision. Per-task95% intervals are descriptive and are intentionally wide at eight repetitions. Full-answer noncompletions are censored, not fast answers.', '', 'Limitations:', '']
    lines += ['- ' + value for value in result['limitations']]
    if result['validation_issues']:
        lines += ['', 'Validation issues:', ''] + ['- ' + value for value in result['validation_issues']]
    (root / 'REPORT.md').write_text('\n'.join(lines) + '\n')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_dir', type=Path)
    parser.add_argument('--output-dir', type=Path)
    args = parser.parse_args(argv)
    _, _, result = analyze(args.run_dir)
    write_report(args.output_dir or args.run_dir, result)
    print(json.dumps({key: result[key] for key in ('validity', 'completeness', 'recorded_cells', 'charge_s', 'release')}))
    return 0 if result['validity'] == 'PASS' and result['release']['decision'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
