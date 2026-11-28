"""Independent artifact audit. Never imports engine or repository analysis code.

Do not execute during scoring. The RUN_RETURN guard requires all732 cells.
  python audit_round3.py --run-dir ../performance_run_3
Writes independent_audit.json, independent_pairs.csv and independent_audit.md
beside this script (or in --output-dir). Archived results remain unchanged.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
import statistics
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

ARMS = ('BASE_ACCEPTED', 'PGM_ACCEPTED', 'BASE_AUTOMATIC', 'PGM_AUTOMATIC', 'LIBDAI_JT', 'LIBDAI_BP')
PUBLIC = ARMS[:4]
PAIRS = {
    'accepted_preservation': ('PGM_ACCEPTED', 'BASE_ACCEPTED'),
    'automatic_vs_automatic': ('PGM_AUTOMATIC', 'BASE_AUTOMATIC'),
    'automatic_vs_accepted': ('PGM_AUTOMATIC', 'BASE_ACCEPTED'),
    'accepted_vs_jt': ('PGM_ACCEPTED', 'LIBDAI_JT'),
    'automatic_vs_jt': ('PGM_AUTOMATIC', 'LIBDAI_JT'),
}
OWN = ('accepted_preservation', 'automatic_vs_automatic')
EPS = F(1, 200)
SERIAL = F(1, 2_000_000_000)
LABELS = {'EXACT', 'DETERMINISTIC', 'DETERMINISTIC_RESIDUAL', 'PAC', 'PAC_EB', 'PAC_MARKOV', 'PAC_MARKOV_RESPONSE'}


def read(path):
    return json.loads(Path(path).read_text())


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''): h.update(block)
    return h.hexdigest()


def finite(x):
    return type(x) in (int, float) and math.isfinite(x) and x >= 0


def median(xs):
    return statistics.median(xs) if xs else None


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def metadata(task, frozen):
    paths = {}
    for field in ('model', 'evidence'):
        p = Path(task[field])
        if not p.exists() and task.get(field + '_relative'):
            p = Path(frozen['roots']['candidate']['path']) / task[field + '_relative']
        if sha(p) != task[field + '_sha256']: raise ValueError('input hash mismatch: ' + field)
        paths[field] = p
    with paths['model'].open() as f:
        tokens = (s for line in f for s in line.split())
        kind, n = next(tokens), int(next(tokens))
        cards = [int(next(tokens)) for _ in range(n)]
    evidence = list(map(int, paths['evidence'].read_text().split()))
    assert len(evidence) == 1 + 2 * evidence[0]
    ev = dict(zip(evidence[1::2], evidence[2::2]))
    assert len(ev) == evidence[0] and all(0 <= v < n and 0 <= a < cards[v] for v, a in ev.items())
    return {'kind': kind, 'n': n, 'cards': cards, 'evidence': ev,
            'expected': {(v, a) for v, k in enumerate(cards) if v not in ev for a in range(k)}}


def outer_ok(receipt):
    return bool(receipt.get('outcome') == 'COMPLETED' and receipt.get('returncode') == 0
                and finite(receipt.get('wall_s')) and 0 < receipt['wall_s'] <= 20
                and receipt.get('cleanup_unresolved') is False and receipt.get('group_empty_at_receipt') is True
                and receipt.get('nested_groups_live_at_receipt') == 0)


def public_result(d, task, meta, contract, receipt, frozen):
    """Independent rational publication and public-policy checker."""
    faults, policy_faults, pubs, seen = [], [], {}, set()
    for row in d.get('answers') or []:
        q = row.get('variable', row.get('var')), row.get('state')
        if any(type(x) is not int for x in q): faults.append('noninteger coordinate')
        if q in seen: faults.append('duplicate coordinate')
        seen.add(q)
        if q not in meta['expected']: faults.append('unexpected coordinate')
        label = row.get('guarantee')
        if label in ('NOT_PUBLISHED', 'NONE') or label is None and all(row.get(k) is None for k in ('lo', 'hi', 'point')): continue
        if label not in LABELS: faults.append('unknown row label')
        try:
            lo, hi, point = (F(str(row[k])) for k in ('lo', 'hi', 'point'))
            if not 0 <= lo <= point <= hi <= 1 or max(point - lo, hi - point) > EPS: faults.append('epsilon geometry')
            if label == 'EXACT' and not lo == point == hi: faults.append('nonpoint EXACT')
            pubs[q] = (lo, hi, point, label)
        except Exception as error: faults.append('bad rational: ' + repr(error))
    if seen != meta['expected']: faults.append('inventory')
    if d.get('K') != len(meta['expected']) or d.get('published') != len(pubs): faults.append('counts')
    if pubs and d.get('positive_mass_witness') is not True: faults.append('positive witness')
    if any((d.get('binding') or {}).get(k) != task[k] for k in ('model_sha256', 'evidence_sha256')): faults.append('binding')
    labels = {row[3] for row in pubs.values()}
    if len(pubs) == len(meta['expected']) and d.get('guarantee') not in ('EXACT', 'DETERMINISTIC', 'PAC'): faults.append('aggregate label')
    if pubs and d.get('guarantee') == 'EXACT' and labels != {'EXACT'}: faults.append('aggregate EXACT')
    if pubs and d.get('guarantee') == 'DETERMINISTIC' and any(x.startswith('PAC') for x in labels): faults.append('aggregate DETERMINISTIC')
    point_sum_error = F(0)
    for v, k in enumerate(meta['cards']):
        if v in meta['evidence'] or not all((v, a) in pubs for a in range(k)): continue
        row = [pubs[v, a] for a in range(k)]
        if not sum(x[0] for x in row) <= 1 <= sum(x[1] for x in row): faults.append('simplex box')
        point_sum_error = max(point_sum_error, abs(sum(x[2] for x in row) - 1))
    if d.get('policy') != contract['policy']: policy_faults.append('policy')
    if 'policy_version' in contract and d.get('policy_version') != contract['policy_version']: policy_faults.append('policy version')
    if str(d.get('epsilon')) != contract['epsilon'] or str(d.get('delta')) != contract['delta']: policy_faults.append('epsilon/delta')
    if d.get('hard_deadline_respected') is not True: policy_faults.append('deadline flag')
    if 'risk_shares' in contract:
        expected = {name: str(F(share) * F(contract['delta'])) for name, share in contract['risk_shares'].items()}
        if (d.get('risk_allocations') or {}) != expected: policy_faults.append('risk allocation identity')
    try:
        if sum((F(v) for v in (d.get('risk_allocations') or {}).values()), F(0)) > F(contract['delta']): policy_faults.append('risk allocation sum')
    except Exception: policy_faults.append('bad risk allocation')
    attempts = d.get('attempts') or []
    for a in attempts:
        if a.get('backend') not in contract['backends_allowed']: policy_faults.append('backend outside policy')
        for name, val in contract.get('configuration', {}).items():
            if (a.get('configuration') or {}).get(name) != val: policy_faults.append('attempt configuration:' + name)
        if a.get('outcome') in ('NOT_STARTED', 'CLEANUP_UNRESOLVED') or any((a.get(k) or {}).get('unresolved') for k in ('cleanup', 'cleanup_final', 'cleanup_interrupt')):
            policy_faults.append('attempt cleanup')
        if a.get('accepted') is False and a.get('staged_candidate_rejected') and len(attempts) == 1 and d.get('outcome') in ('COMPLETE', 'EXACT'):
            policy_faults.append('rejected candidate published')
    if pubs and any(x.startswith('PAC') for x in labels) and d.get('mode', 'auto') != 'auto': policy_faults.append('PAC outside auto mode')
    claimed = bool(pubs) or d.get('outcome') in ('COMPLETE', 'EXACT')
    if claimed:
        wall, request = d.get('wall_s'), d.get('requested_budget_s')
        if not finite(wall) or wall > frozen.get('pgm_allowance_s', 19.5): policy_faults.append('CLI publication time')
        if 'requested_budget_s' in d and (not finite(request) or request <= 0 or request > frozen.get('pgm_allowance_s', 19.5)): policy_faults.append('requested API budget')
        if 'api_wall_s' in d and (not finite(d['api_wall_s']) or not finite(request) or request <= 0 or d['api_wall_s'] > request or not finite(wall) or d['api_wall_s'] > wall): policy_faults.append('API publication time')
        if 'api_hard_deadline_respected' in d and d['api_hard_deadline_respected'] is not True: policy_faults.append('API publication flag')
    coherent_late_empty = bool(not faults and d.get('outcome') == 'DEADLINE' and d.get('guarantee') == 'NONE'
        and type(d.get('published')) is int and d['published'] == 0 and not pubs
        and d.get('hard_deadline_respected') is False and d.get('max_published_radius') is None
        and isinstance(d.get('answers'), list) and all(row.get('guarantee') == 'NOT_PUBLISHED' and all(row.get(k) is None for k in ('lo', 'hi', 'point')) for row in d['answers'])
        and finite(d.get('wall_s')) and outer_ok(receipt) and d['wall_s'] <= receipt['wall_s'])
    if coherent_late_empty: policy_faults = [x for x in policy_faults if x != 'deadline flag']
    valid = not faults and not policy_faults
    return {'valid': valid, 'output_valid': not faults, 'contract_valid': not policy_faults,
            'faults': sorted(set(faults)), 'contract_faults': sorted(set(policy_faults)),
            'full': valid and len(pubs) == len(meta['expected']) and d.get('outcome') in ('COMPLETE', 'EXACT'),
            'published': len(pubs), 'labels': dict(Counter(x[3] for x in pubs.values())),
            'max_radius': float(max((max(x[2] - x[0], x[1] - x[2]) for x in pubs.values()), default=F(0))),
            'point_sum_error': float(point_sum_error), 'late_empty_refusal': coherent_late_empty}, pubs


def mar_result(folder, meta):
    tokens = iter((folder / 'output.MAR').read_text().split())
    assert next(tokens) == 'MAR' and int(next(tokens)) == len(meta['cards'])
    points = {}
    for v, k in enumerate(meta['cards']):
        assert int(next(tokens)) == k
        row = [F(next(tokens)) for _ in range(k)]
        assert all(0 <= x <= 1 for x in row) and abs(sum(row) - 1) <= F(1, 10**7)
        if v in meta['evidence']: assert all(abs(x - int(a == meta['evidence'][v])) <= F(1, 10**10) for a, x in enumerate(row))
        points.update({(v, a): x for a, x in enumerate(row)})
    assert next(tokens, None) is None
    side = read(folder / 'side.json') if (folder / 'side.json').exists() else {}
    return {'valid': True, 'full': True, 'converged': side.get('converged') is True}, points


def kernels(raw):
    """One count per selected component; discovery copies are diagnostic only."""
    routes, selected, invalid, ignored = [], [], [], 0
    count_names = ('forward_rows', 'reverse_rows', 'multiplications', 'additions')
    for ai, attempt in enumerate(raw.get('attempts') or []):
        mech = attempt.get('mechanism') or {}
        routes.append(('attempt', ai, attempt.get('backend'), attempt.get('outcome'), mech.get('route'), attempt.get('structural_route')))
        for ci, component in enumerate((mech.get('stats') or {}).get('components') or []):
            stats = component.get('stats') or {}
            routes.append(('component', ai, ci, component.get('route')))
            ignored += sum('kernel_s' in (x.get('stats') or {}) for x in component.get('discovery') or [])
            if 'kernel_s' not in stats: continue
            count = stats.get('counters') or {}; seconds = stats['kernel_s']
            if not finite(seconds) or seconds <= 0 or stats.get('kernel_status') != 'OK' or not stats.get('semantic_plan_sha256') or any(type(count.get(n)) is not int or count[n] < 0 for n in count_names):
                invalid.append([ai, ci]); continue
            selected.append({'identity': [ai, ci, component.get('route'), stats['semantic_plan_sha256'], [count[n] for n in count_names]],
                             'seconds': seconds, 'variables': component.get('variables')})
    return {'routes': routes, 'selected': selected, 'invalid': invalid, 'seconds': sum(x['seconds'] for x in selected), 'ignored_discovery_kernel_copies': ignored}


def compare(rows, names, pair):
    candidate, base = PAIRS[pair]
    full = {arm: {name for name in names if all(rows[name, arm, r]['complete'] for r in (1, 2))} for arm in (candidate, base)}
    out = []
    for name in sorted(full[candidate] & full[base]):
        a = [rows[name, candidate, r]['wall_s'] for r in (1, 2)]; b = [rows[name, base, r]['wall_s'] for r in (1, 2)]
        ratios, savings = [x / y for x, y in zip(a, b)], [y - x for x, y in zip(a, b)]
        out.append({'task': name, 'candidate': candidate, 'baseline': base, 'candidate_walls': a, 'baseline_walls': b,
                    'ratios': ratios, 'saved_s': savings, 'ratio_of_medians': median(a) / median(b),
                    'confirmed_gain': all(x <= .8 for x in ratios) and all(x >= .1 for x in savings),
                    'confirmed_overhead': all(x > 1.25 for x in ratios) and all(x < -.1 for x in savings),
                    'faster_both': all(x < 1 for x in ratios), 'slower_both': all(x > 1 for x in ratios)})
    return {'candidate': candidate, 'baseline': base, 'mutual': sorted(full[candidate] & full[base]),
            'gains': sorted(full[candidate] - full[base]), 'losses': sorted(full[base] - full[candidate]),
            'median_ratio': median([x['ratio_of_medians'] for x in out]), 'per_task': out,
            'material_gains': [x['task'] for x in out if x['confirmed_gain']], 'overheads': [x['task'] for x in out if x['confirmed_overhead']]}


def coordinate_changes(rows, delivered, names):
    result = {}
    for pair in (*OWN, 'automatic_vs_accepted'):
        a, b = PAIRS[pair]; per_repeat, confirmed, totals = [], [], Counter()
        for name in sorted(names):
            eligible, lost_sets = [], []
            for rep in (1, 2):
                ak, bk = (name, a, rep), (name, b, rep)
                aa, bb = delivered.get(ak, {}), delivered.get(bk, {})
                lost, gained, common = set(bb) - set(aa), set(aa) - set(bb), set(aa) & set(bb)
                incomplete = not rows[ak]['complete'] and not rows[bk]['complete']
                if incomplete: eligible.append(rep); lost_sets.append(lost)
                if rows[ak]['complete'] and rows[bk]['complete']: continue
                def keys(qs): return ['%d:%d' % q for q in sorted(qs)]
                narrow = sum(aa[q][1] - aa[q][0] < bb[q][1] - bb[q][0] for q in common)
                wider = sum(aa[q][1] - aa[q][0] > bb[q][1] - bb[q][0] for q in common)
                labels = sum(aa[q][3] != bb[q][3] for q in common)
                per_repeat.append({'task': name, 'replicate': rep, 'mutual_incomplete': incomplete,
                                   'candidate_published': len(aa), 'baseline_published': len(bb), 'shared': len(common),
                                   'lost': keys(lost), 'gained': keys(gained), 'narrower': narrow, 'wider': wider, 'labels_changed': labels})
                totals.update({'lost': len(lost), 'gained': len(gained), 'narrower': narrow, 'wider': wider, 'labels_changed': labels})
            common_lost = lost_sets[0] & lost_sets[1] if eligible == [1, 2] else set()
            if common_lost: confirmed.append({'task': name, 'coordinates': ['%d:%d' % q for q in sorted(common_lost)]})
        result[pair] = {'per_repeat': per_repeat, 'totals': dict(totals), 'confirmed_losses': confirmed}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-dir', type=Path, default=Path(__file__).resolve().parent.parent / 'performance_run_3')
    parser.add_argument('--output-dir', type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args(); root, out = args.run_dir.resolve(), args.output_dir.resolve()
    # This is deliberately the first run-artifact read. Never perform a live audit.
    ret = read(root / 'RUN_RETURN.json')
    if ret.get('cells') != 732 or ret.get('expected') != 732: raise SystemExit('Refusing audit before full732-cell terminal return.')
    frozen = read(root / 'FREEZE.json'); spec = frozen['protocol']; issues, discrepancies = [], []
    assert spec['schema'] == 'PGM_UNTUNED_PERFORMANCE_PLAN_3' and frozen['arms'] == list(ARMS)
    assert frozen['roots']['candidate']['commit'].startswith('23a1136')
    assert frozen['roots']['baseline']['commit'] == 'a862f8e25ce214f5dbbe66b457e15a349c9004c1'
    tasks = {t['name']: t for t in frozen['tasks']}; assert len(tasks) == 61
    meta = {name: metadata(task, frozen) for name, task in tasks.items()}
    rr = [json.loads(s) for s in (root / 'RECEIPTS.jsonl').read_text().splitlines() if s.strip()]
    receipts = defaultdict(list)
    for r in rr:
        if r.get('kind') == 'RECEIPT': receipts[r['job']].append(r)
    rows, delivered, point_outputs, selected, raw_published = {}, {}, {}, {}, {}
    geometry = Counter(); max_radius = max_point_sum = 0.0; stored_cells = []
    for path in sorted((root / 'runs').glob('*/cell.json')):
        c = read(path); stored_cells.append(c['job']); key = c['task'], c['arm'], c['replicate']; folder = path.parent
        if key in rows: issues.append('duplicate key:' + repr(key))
        if key[0] not in tasks or key[1] not in ARMS or key[2] not in (1, 2): issues.append('unexpected cell:' + repr(key)); continue
        task = tasks[key[0]]; recs = receipts[c['job']]; receipt = recs[0] if len(recs) == 1 else {}
        if len(recs) != 1: issues.append('receipt count:' + c['job'])
        if c.get('receipt_jid') != receipt.get('jid'): issues.append('receipt incarnation:' + c['job'])
        for ck, rk in (('wall_s', 'wall_s'), ('receipt_outcome', 'outcome'), ('returncode', 'returncode'), ('peak_rss_bytes', 'peak_tree_rss_bytes')):
            if c.get(ck) != receipt.get(rk): issues.append('receipt field:' + c['job'] + ':' + ck)
        if c.get('identity_ok') is not True: issues.append('source identity:' + c['job'])
        input_ok = all(c.get(k) == task[k] for k in ('model_sha256', 'evidence_sha256'))
        if not input_ok: issues.append('input identity:' + c['job'])
        if receipt.get('cleanup_unresolved') is not False or receipt.get('group_empty_at_receipt') is not True or receipt.get('nested_groups_live_at_receipt') != 0:
            issues.append('cleanup:' + c['job'])
        for name, digest in (c.get('artifact_sha256') or {}).items():
            target = (folder / name).resolve()
            if not target.is_relative_to(folder.resolve()) or not target.is_file() or sha(target) != digest: issues.append('artifact hash:' + c['job'] + ':' + name)
        checked, pubs = {'valid': False, 'full': False}, {}
        killed_comparator = key[1] not in PUBLIC and receipt.get('outcome') in ('TIMEOUT_KILL', 'MEMORY_KILL')
        target = folder / ('result.json' if key[1] in PUBLIC else 'output.MAR')
        if killed_comparator:
            checked['censored'] = True
        elif target.exists():
            try:
                if key[1] in PUBLIC:
                    raw = read(target)
                    checked, pubs = public_result(raw, task, meta[key[0]], frozen['contracts'][key[1]], receipt, frozen)
                    selected[key] = kernels(raw)
                    raw_published[key] = pubs
                    geometry.update(checked['labels']); max_radius = max(max_radius, checked['max_radius']); max_point_sum = max(max_point_sum, checked['point_sum_error'])
                    if not checked['valid']: issues.append('public contract:' + c['job'] + ':' + repr(checked['faults'] + checked['contract_faults']))
                else:
                    checked, points = mar_result(folder, meta[key[0]])
                    point_outputs[key] = points
            except Exception as e: issues.append('parse:' + c['job'] + ':' + repr(e))
        elif outer_ok(receipt): issues.append('clean success missing output:' + c['job'])
        complete = bool(input_ok and c.get('identity_ok') is True and checked['valid'] and checked['full'] and len(recs) == 1 and outer_ok(receipt))
        if complete != c.get('complete_within_contract'): discrepancies.append({'job': c['job'], 'field': 'completion', 'stored': c.get('complete_within_contract'), 'independent': complete})
        if key[1] in PUBLIC and checked['valid'] and input_ok and c.get('identity_ok') is True and len(recs) == 1 and outer_ok(receipt): delivered[key] = pubs
        rows[key] = {'job': c['job'], 'task': key[0], 'arm': key[1], 'replicate': key[2], 'wall_s': receipt.get('wall_s'),
                     'complete': complete, 'converged': complete and checked.get('converged', key[1] != 'LIBDAI_BP'), 'check': checked,
                     'receipt_outcome': receipt.get('outcome'), 'peak_rss_bytes': receipt.get('peak_tree_rss_bytes')}
    expected = {(name, arm, r) for name in tasks for arm in ARMS for r in (1, 2)}
    missing = sorted(expected - set(rows)); extra = sorted(set(rows) - expected)
    receipt_count = sum(map(len, receipts.values())); charge = sum(r['wall_s'] for rs in receipts.values() for r in rs)
    if len(rows) != 732 or receipt_count != 732 or missing or extra: issues.append('full inventory')
    if set(receipts) != set(stored_cells): issues.append('receipt/cell job set')
    if charge > spec['contract']['scored_ceiling_seconds']: issues.append('scoring ceiling')
    if missing: raise SystemExit('Incomplete raw cell matrix: cannot compute final paired audit.')
    sets = {arm: sorted(name for name in tasks if all(rows[name, arm, r]['complete'] for r in (1, 2))) for arm in ARMS}
    one_only = {arm: sorted(name for name in tasks if sum(rows[name, arm, r]['complete'] for r in (1, 2)) == 1) for arm in ARMS}
    pairs = {pair: compare(rows, tasks, pair) for pair in PAIRS}
    jt_crossovers = {}
    for pair in OWN:
        candidate, baseline = PAIRS[pair]; records = []
        for name in sorted(tasks):
            if not all(rows[name, arm, r]['complete'] for arm in (candidate, baseline, 'LIBDAI_JT') for r in (1, 2)): continue
            current = [rows[name, candidate, r]['wall_s'] / rows[name, 'LIBDAI_JT', r]['wall_s'] for r in (1, 2)]
            prior = [rows[name, baseline, r]['wall_s'] / rows[name, 'LIBDAI_JT', r]['wall_s'] for r in (1, 2)]
            records.append({'task': name, 'candidate_over_jt': current, 'baseline_over_jt': prior,
                            'crossed_to_faster_both': all(x < 1 for x in current) and all(x >= 1 for x in prior),
                            'crossed_to_slower_both': all(x > 1 for x in current) and all(x <= 1 for x in prior)})
        jt_crossovers[pair] = records
    partial = coordinate_changes(rows, delivered, tasks)
    mechanism = {}
    for pair in (spec['mechanism']['primary_pair'], spec['mechanism']['secondary_pair']):
        a, b = PAIRS[pair]; matched, unmatched, per_rep = [], [], {}
        for rep in (1, 2):
            ratios = []
            for name in spec['mechanism']['cohort']:
                ak, bk = (name, a, rep), (name, b, rep); aa, bb = selected.get(ak), selected.get(bk)
                reason = None
                if not rows[ak]['complete'] or not rows[bk]['complete']: reason = 'not mutual full completion'
                elif not aa or not bb or not aa['selected'] or not bb['selected'] or aa['invalid'] or bb['invalid']: reason = 'selected kernel missing/invalid'
                elif aa['routes'] != bb['routes']: reason = 'attempt/component route sequence'
                elif [x['identity'] for x in aa['selected']] != [x['identity'] for x in bb['selected']]: reason = 'semantic plan or operation counts'
                if reason: unmatched.append({'task': name, 'replicate': rep, 'reason': reason}); continue
                ratio = aa['seconds'] / bb['seconds']; ratios.append(ratio)
                matched.append({'task': name, 'replicate': rep, 'candidate_s': aa['seconds'], 'baseline_s': bb['seconds'], 'ratio': ratio,
                                'kernel_components': len(aa['selected']), 'ignored_discovery_copies': [aa['ignored_discovery_kernel_copies'], bb['ignored_discovery_kernel_copies']],
                                'component_identities': [x['identity'] for x in aa['selected']]})
            per_rep[str(rep)] = median(ratios)
        verdict = 'INCONCLUSIVE' if unmatched else 'SUPPORTED' if all(x is not None and x <= .8 for x in per_rep.values()) else 'NOT_SUPPORTED'
        mechanism[pair] = {'verdict': verdict, 'median_ratios_by_repeat': per_rep, 'matched': matched, 'unmatched': unmatched}
    groups = {}
    for pair, comparison in pairs.items():
        by_family, by_size = defaultdict(list), defaultdict(list)
        for p in comparison['per_task']:
            n = meta[p['task']]['n']; size = '1-100' if n <= 100 else '101-1000' if n <= 1000 else '1001+'
            by_family[tasks[p['task']].get('family') or 'unclassified'].append(p)
            by_size[size].append(p)
        summary = lambda groups_: {label: {'tasks': [p['task'] for p in ps], 'n': len(ps), 'median_ratio': median([p['ratio_of_medians'] for p in ps]),
                                           'faster_both': sum(p['faster_both'] for p in ps), 'slower_both': sum(p['slower_both'] for p in ps)} for label, ps in sorted(groups_.items())}
        groups[pair] = {'family': summary(by_family), 'variable_count': summary(by_size)}
    jt_diagnostics, deterministic_conflicts = [], []
    for (name, arm, rep), pubs in delivered.items():
        jtkey = (name, 'LIBDAI_JT', rep)
        if not rows[jtkey]['complete']: continue
        jt = point_outputs.get(jtkey, {}); distances = [max(F(0), v[0] - jt[q], jt[q] - v[1]) for q, v in pubs.items() if q in jt]
        jt_diagnostics.append({'task': name, 'arm': arm, 'replicate': rep, 'coordinates': len(distances), 'outside': sum(d > SERIAL for d in distances), 'max_excursion': float(max(distances, default=F(0)))})
    aggregate_det = defaultdict(list)
    for (name, arm, rep), pubs in delivered.items():
        for q, v in pubs.items():
            if not v[3].startswith('PAC'): aggregate_det[name, q].append(v)
    for (name, q), vv in aggregate_det.items():
        if max(x[0] for x in vv) > min(x[1] for x in vv): deterministic_conflicts.append([name, '%d:%d' % q])
    if deterministic_conflicts: issues.append('deterministic conflicts')
    if any(d['outside'] for d in jt_diagnostics): issues.append('JT numerical diagnostic exclusion')
    prior = frozen.get('previous_candidate_reference') or {}; previous = {}
    try:
        prior_analysis, prior_freeze = Path(prior['analysis_path']), Path(prior['freeze_path'])
        assert sha(prior_analysis) == prior['analysis_sha256'] and sha(prior_freeze) == prior['freeze_sha256']
        pa, pf = read(prior_analysis), read(prior_freeze)
        assert pa['freeze_sha256'] == prior['freeze_sha256'] and pf['roots']['candidate']['commit'] == prior['engine_commit']
        old_tasks = {t['name']: t for t in pf['tasks']}
        assert set(old_tasks) == set(tasks) and all(old_tasks[n][k] == tasks[n][k] for n in tasks for k in ('model_sha256', 'evidence_sha256'))
        old = set(pa['complete_both'][prior['arm']]); assert len(old) == 52
        previous = {'previous': sorted(old), 'retained': sorted(old & set(sets['PGM_AUTOMATIC'])), 'lost': sorted(old - set(sets['PGM_AUTOMATIC']))}
    except Exception as e: issues.append('previous52 binding:' + repr(e))
    gates = {'validity': not issues and not discrepancies, 'full_matrix': len(rows) == receipt_count == 732 and not missing and not extra,
             'accepted_preservation': not set(sets['BASE_ACCEPTED']) - set(sets['PGM_ACCEPTED']),
             'automatic_union_preservation': not (set(sets['BASE_ACCEPTED']) | set(sets['BASE_AUTOMATIC'])) - set(sets['PGM_AUTOMATIC']),
             'previous52_preservation': bool(previous) and not previous['lost'],
             'accepted_overhead': not pairs['accepted_preservation']['overheads'], 'automatic_overhead': not pairs['automatic_vs_automatic']['overheads'],
             'partial_preservation': not any(partial[p]['confirmed_losses'] for p in OWN),
             'material_gain': any(pairs[p]['material_gains'] for p in OWN)}
    original_path = root / 'ANALYSIS.json'
    comparisons_to_analyzer = []
    if original_path.exists():
        official = read(original_path)
        def agrees(name, ours, theirs):
            equal = ours == theirs
            comparisons_to_analyzer.append({'claim': name, 'agree': equal, 'independent': ours, 'reported': theirs})
            if not equal: discrepancies.append({'claim': name, 'independent': ours, 'reported': theirs})
        agrees('completion_sets', sets, official.get('complete_both'))
        agrees('one_repeat_only', one_only, official.get('one_replicate_only'))
        if not math.isclose(charge, official.get('charge_s', -1), abs_tol=1e-8): discrepancies.append({'claim': 'charge', 'independent': charge, 'reported': official.get('charge_s')})
        for pair, p in pairs.items():
            op = official['pairs'][pair]
            agrees(pair + ':mutual', p['mutual'], op['mutual_both'])
            agrees(pair + ':completion_losses', p['losses'], op['comparator_only'])
            agrees(pair + ':overheads', p['overheads'], op['cost_flags'])
            if p['median_ratio'] is not None and not math.isclose(p['median_ratio'], op['median_wall_ratio'], rel_tol=1e-12): discrepancies.append({'claim': pair + ':median_ratio'})
        for pair in OWN:
            agrees(pair + ':material_gains', pairs[pair]['material_gains'], [x['task'] for x in official['material_gain']['pairs'][pair]['tasks']])
            normalized = lambda ll: {x['task']: sorted(x['coordinates']) for x in ll}
            agrees(pair + ':confirmed_coordinate_losses', normalized(partial[pair]['confirmed_losses']), normalized(official['partial_preservation']['pairs'][pair]['confirmed_losses']))
            agrees(pair + ':lost_coordinate_instances', partial[pair]['totals'].get('lost', 0), official['partial_coordinates'][pair]['lost_coordinate_instances'])
        for pair, m in mechanism.items():
            agrees(pair + ':kernel_verdict', m['verdict'], official['kernel_mechanism']['pairs'][pair]['verdict'])
            agrees(pair + ':kernel_repeat_medians', m['median_ratios_by_repeat'], official['kernel_mechanism']['pairs'][pair]['median_kernel_ratio_by_repeat'])
    else: comparisons_to_analyzer.append({'claim': 'ANALYSIS.json', 'status': 'not yet present; independent results still computed'})
    if discrepancies: gates['validity'] = False
    result = {'schema': 'ROUND3_INDEPENDENT_AUDIT_V1', 'source': str(root), 'script_sha256': sha(Path(__file__)), 'freeze_sha256': sha(root / 'FREEZE.json'),
              'candidate_commit': frozen['roots']['candidate']['commit'], 'baseline_commit': frozen['roots']['baseline']['commit'],
              'cells': len(rows), 'receipts': receipt_count, 'charge_s': charge, 'issues': issues, 'discrepancies': discrepancies,
              'complete_both': sets, 'one_repeat_only': one_only, 'pairs': pairs, 'partial_coordinates': partial, 'kernel_mechanism': mechanism,
              'groups': groups, 'jt_crossovers': jt_crossovers, 'previous52': previous, 'gates': gates, 'release': 'ELIGIBLE' if all(gates.values()) else 'HOLD',
              'geometry': {'published_instances': sum(geometry.values()), 'labels': dict(geometry), 'max_radius': max_radius, 'max_point_sum_error': max_point_sum},
              'jt_diagnostics': jt_diagnostics, 'deterministic_conflicts': deterministic_conflicts, 'analysis_comparison': comparisons_to_analyzer,
              'limits': ['Raw artifacts only; no inference invocation or new measurement.', 'All61 tasks are exposed; two repeats are descriptive, not a population confidence interval.',
                         'JT comparisons use same-repeat delivered publications and an explicit5e-10 serialization allowance, not exact truth.',
                         'Only selected component stats contribute kernel time; discovery copies are explicitly counted but excluded.',
                         'Mechanism can be INCONCLUSIVE while release passes; the frozen end-to-end material gate is separate.']}
    out.mkdir(parents=True, exist_ok=True)
    write(out / 'independent_audit.json', result)
    flat = [dict(pair=name, **p) for name, pair in pairs.items() for p in pair['per_task']]
    if flat:
        with (out / 'independent_pairs.csv').open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(flat[0])); writer.writeheader(); writer.writerows(flat)
    lines = ['# Independent round3 artifact audit', '', f"{len(rows)}/732 cells, {receipt_count} terminal receipts, {charge:.3f}s. Issues:{len(issues)}; analyzer discrepancies:{len(discrepancies)}. Independent release:{result['release']}.", '',
             '| Arm | Both-repeat completions | One-repeat only |', '|---|---:|---:|']
    lines += [f"| {arm} | {len(sets[arm])} | {len(one_only[arm])} |" for arm in ARMS]
    lines += ['', '| Same-policy comparison | Material gains | Confirmed overheads | Completion losses |', '|---|---|---|---|']
    for p in OWN: lines.append(f"| {p} | {', '.join(pairs[p]['material_gains']) or 'none'} | {', '.join(pairs[p]['overheads']) or 'none'} | {', '.join(pairs[p]['losses']) or 'none'} |")
    lines += ['', 'Confirmed partial-coordinate losses use the intersection of exact original variable:state keys across both repeats, restricted to mutually incomplete cells in both repeats. Equal counts on different keys do not qualify.']
    for p in OWN: lines.append(f"- {p}: {len(partial[p]['confirmed_losses'])} tasks with confirmed losses; {partial[p]['totals'].get('lost', 0)} per-repeat lost instances retained.")
    lines += ['', '| Kernel comparison | Verdict | Repeat1 median ratio | Repeat2 median ratio | Unmatched cells |', '|---|---|---:|---:|---:|']
    for p, m in mechanism.items(): lines.append(f"| {p} | {m['verdict']} | {m['median_ratios_by_repeat']['1']} | {m['median_ratios_by_repeat']['2']} | {len(m['unmatched'])} |")
    lines += ['', 'Kernel times are summed once per selected component. Route sequence, semantic plan and forward/reverse/multiplication/addition counts must match. Every unmatched cohort cell remains visible; matched-subset speedups do not silently satisfy the all-ten mechanism gate.', '',
              '| JT comparison | Mutual tasks | Median PGM/JT wall | PGM faster both | PGM slower both |', '|---|---:|---:|---:|---:|']
    for p in ('accepted_vs_jt', 'automatic_vs_jt'):
        q = pairs[p]; lines.append(f"| {p} | {len(q['mutual'])} | {q['median_ratio']} | {sum(x['faster_both'] for x in q['per_task'])} | {sum(x['slower_both'] for x in q['per_task'])} |")
    lines += ['', 'Family and fixed variable-count summaries, exact coordinate losses, all matched timing ratios, and comparisons with the primary analyzer are in independent_audit.json. Resource failures have no latency denominator. These are two-repeat exposed-panel results, not broad dominance or an asymptotic scaling theorem.', '',
              f"Published coordinate instances checked:{sum(geometry.values())}; maximum endpoint radius:{max_radius:.8g}; deterministic interval conflicts:{len(deterministic_conflicts)}; same-repeat JT exclusions after allowance:{sum(x['outside'] for x in jt_diagnostics)}.", '',
              'No solver, benchmark, build or test was invoked by this script; archived cell files were not modified.', '']
    (out / 'independent_audit.md').write_text('\n'.join(lines))
    print(json.dumps({'cells': len(rows), 'receipts': receipt_count, 'charge_s': charge, 'issues': issues, 'discrepancies': discrepancies,
                      'complete_both': {a: len(s) for a, s in sets.items()}, 'gates': gates, 'release': result['release'],
                      'kernel': {p: m['verdict'] for p, m in mechanism.items()}}, indent=2))


if __name__ == '__main__': main()
