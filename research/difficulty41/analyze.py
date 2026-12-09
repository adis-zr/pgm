"""FM41 offline audit and Observatory tables. Uses only committed metadata and saved receipts."""
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from statistics import median
import csv
import json
import math
import sys

from phases import phases, API_KEYS, OWNED_KEYS
from work import admission  # arithmetic on returned metadata, never a planner invocation


HERE = Path(__file__).resolve().parent
DOC = HERE.parents[1] / 'documentation/difficulty41'
SERIES = ('low', 'high', 'odd')


def read(f):
    return json.loads(f.read_text()) if f.is_file() else {}


def hashfile(f):
    return sha256(f.read_bytes()).hexdigest()


def write(f, x):
    f.write_text(json.dumps(x, indent=2, sort_keys=True, allow_nan=False) + '\n')


def flatten(x):
    if isinstance(x, (list, dict)):
        return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return x


def export(out, name, rows):
    write(out / (name + '.json'), rows)
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with (out / (name + '.csv')).open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=keys, lineterminator='\n')
        writer.writeheader()
        for row in rows:
            writer.writerow({k: flatten(v) for k, v in row.items()})


def fields(d, names):
    return {k: d.get(k) for k in names.split()}


def series(j):
    if j.get('family') == 'odd':
        return 'odd'
    if j.get('family') == 'bipartite':
        return 'low' if j['p_quarters'] == 1 else 'high'
    return j['family']


def ordering(jobs):
    """Check actual launch positions against logical IDs, independent of the generator."""
    for i, j in enumerate(jobs):
        if j['arm'] == 'reference' or j['family'] not in ('bipartite', 'odd'):
            continue
        k = int(j['repetition'])
        expected = 'A' if j['family'] == 'odd' else 'ASC' if j['p_quarters'] == 1 else 'CSA'
        order = expected[k-1:] + expected[:k-1]
        pos = j['position'] - 1
        assert order[pos] == {None: 'A', 'stream': 'S', 'support': 'C'}[j.get('force')]
        first = jobs[i - pos]
        assert (first['request_id'], first['repetition'], first['position']) == (j['request_id'], k, 1)
    fresh = [j for j in jobs if j['arm'] == 'primary']
    assert [(j['m'], series(j), j['scope']) for j in fresh] == [
        (m, s, q) for m in (18, 20, 22, 24) for s in SERIES for q in ('ALL', 'FOCUSED')]
    assert sum(j['requested'] for j in fresh) == 1104
    assert sum(j['requested'] for j in jobs if j['arm'] == 'anchor') == 32928


def reconcile(root, out):
    a, b, inv = (read(DOC / f) for f in ('FREEZE_A.json', 'FREEZE_B.json', 'INVENTORY.json'))
    assert hashfile(DOC / 'INVENTORY.json') == a['inventory'] == b['inventory']
    for path, h in {**inv['external'], **b['setups']}.items():
        assert hashfile(root / path) == h, path
    assert inv['fixtures'] == b['fixtures'] == a['fixtures'] == {
        f.name: hashfile(f) for f in (DOC / 'fixtures').iterdir() if f.is_file()}
    for name, digest in b['harness'].items():
        assert digest == hashfile(HERE / name), name
    assert a['contract'] == b['contract'] == hashfile(DOC / 'CONTRACT.txt')
    assert a['installation'] == b['installation'] == hashfile(root / 'setup/identity.json')
    assert a['order'] == b['order'] == [j['id'] for j in inv['evaluation']]
    assert a['confirmation_slots'] == b['confirmation_slots'] == inv['confirmation_slots']
    assert a['selection_rule'] == b['selection_rule'] == inv['selection']
    setup = inv['tests'] + [read(p)['job'] for p in sorted(DOC.glob('AMENDMENT*.json'))]
    selected = read(root / 'selection.json').get('jobs', [])
    evaluation = inv['evaluation'] + selected
    ordering(evaluation)
    assert len(inv['evaluation']) == 80 and len(selected) in (0, 14)
    assert len({j['id'] for j in evaluation}) == len(evaluation)
    assert b['prefix'] == [j['id'] for j in setup]
    assert len(setup) <= 8 and sum(j['outer'] for j in setup) <= 976
    assert sum(j['outer'] for j in inv['evaluation'] + inv['confirmation_slots']) == 5828
    jobs = setup + evaluation
    ledger = root / 'ledger.jsonl'
    source = ledger.read_bytes().splitlines(keepends=True)
    assert len(source) % 4 == 0
    assert sha256(b''.join(source[:len(b['prefix']) * 4])).hexdigest() == b['prefix_ledger']
    events = list(map(json.loads, source))
    used, previous, verified = 0, 0, 0
    owners, observed = [], {}
    for ix in range(0, len(events), 4):
        j = jobs[ix // 4]
        rid = j['id']
        folder = root / 'runs' / rid
        seq = events[ix:ix+4]
        reserve, spawn, t, c = seq
        assert [r['kind'] for r in seq] == ['RESERVE', 'SPAWNED', 'TERMINAL', 'CLOSE']
        assert all(r['id'] == rid for r in seq) and read(folder / 'job.json') == j
        assert t == dict(read(folder / 'terminal.json'), kind='TERMINAL')
        assert hashfile(folder / 'terminal.json') == c['terminal_sha256']
        assert t['closed'] and t['leader_reaped'] and not any(t[k] for k in (
            'live_groups', 'live_descendants', 'postcheck_children', 'postcheck_live_groups'))
        assert t['prior_s'] == reserve['prior_s'] == used and c['covered'] and c['outer_ok']
        assert previous < t['start'] < spawn['at'] <= t['exit_seen'] <= t['cleanup_end'] <= t['check_end'] <= c['at']
        assert t['pid'] == spawn['pid'] == spawn['pgid'] and t['pid'] in t['groups']
        assert c['through_terminal_s'] <= t['debit_s'] and c['through_terminal_s'] <= j['outer'] == t['reserved_s']
        future = [k for k in jobs[ix//4+1:] if k['arm'] != 'test']
        if not selected:
            future += inv['confirmation_slots']
        assert reserve['protected_remaining_slots'] == len(future)
        assert reserve['protected_remaining_s'] == sum(k['outer'] for k in future)
        assert t['debit_s'] == math.ceil(t['owned_s']) + 1
        assert math.isclose(c['through_terminal_s'], c['at']-t['start'], abs_tol=1e-7)
        assert t['peak_including_owner_bytes'] >= t['peak_tree_rss_bytes']
        assert reserve['prospective_s'] + reserve['protected_remaining_s'] <= 7200
        assert t['slot'] + reserve['protected_remaining_slots'] <= 102
        assert t['config_sha256'] == hashfile(folder / 'job.json') and t['inventory_sha256'] == a['inventory']
        assert t['installation_sha256'] == hashfile(root / 'setup/identity.json')
        assert all(reserve[k] == t[k] for k in reserve if k != 'kind')
        if j['arm'] != 'test':
            assert t['owner_sha256'] == hashfile(HERE / 'owner.py')
            assert t['checker_sha256'] == hashfile(HERE / 'check.py')
            assert t['payload_sha256'] == hashfile(HERE / ('probe.py' if 'query' in j else 'payload.py'))
        ident = read(root / 'setup/identity.json')
        assert t['cmd'][:3] == [ident['python'], '-I', '-B']
        if 'query' in j and (folder / 'probe.json').exists():
            probe = read(folder / 'probe.json')
            assert probe['policy'] == 'automatic' and probe['no_research_import']
            assert probe['force'] == j.get('force')
            assert all(Path(f).is_relative_to(ident['installed']) for f in probe['pgm_imports'].values())
            assert (folder / 'diagnostic.json').exists() == bool(j.get('force'))
        assert t['hashes'] == {str(p.relative_to(folder)): hashfile(p) for p in folder.rglob('*')
                               if p.is_file() and p.name != 'terminal.json'}
        verified += len(t['hashes'])
        previous = c['at']
        used += t['debit_s']
        assert used == t['cumulative_s'] and used <= 7200 and t['slot'] == 1 + ix // 4
        observed[rid] = (t, c)
        owners.append(dict(**fields(t, 'slot id arm status prior_s reserved_s protected_remaining_s '
            'protected_remaining_slots debit_s cumulative_s start deadline utc end_utc child_tree_cpu_s '
            'owner_cpu_s peak_tree_rss_bytes peak_including_owner_bytes samples owner_pid pid groups pids '
            'killed rc closed commit within_cap'), owned_s=c['through_terminal_s'], terminal_sha256=c['terminal_sha256']))
    assert set(observed) == {p.name for p in (root / 'runs').iterdir() if p.is_dir()}
    assert len(owners) <= len(jobs) <= 102 and previous <= inv['deadline_monotonic']
    assert len({x['commit'] for x in owners if x['arm'] != 'test'}) <= 1
    export(out, 'OWNERSHIP', owners)
    not_run = [dict(id=j['id'], arm=j['arm'], status='NOT_RUN', outer=j['outer'])
               for j in jobs if j['id'] not in observed]
    if not selected:
        not_run.extend(dict(j, id='confirmation-slot-' + str(i+1), arm='contingent', status='NOT_RUN')
                       for i, j in enumerate(inv['confirmation_slots']))
    write(out / 'NOT_RUN.json', not_run)
    totals = {}
    for arm in sorted({r['arm'] for r in owners} | {'all'}):
        group = [r for r in owners if arm == 'all' or r['arm'] == arm]
        totals[arm] = dict(jobs=len(group), **{k: sum(r[k] for r in group) for k in
            ('owned_s', 'debit_s', 'reserved_s', 'child_tree_cpu_s', 'owner_cpu_s')},
            peak_bytes=max(r['peak_including_owner_bytes'] for r in group),
            peak_tree_bytes=max(r['peak_tree_rss_bytes'] for r in group))
    meta = dict(totals=totals, verified_job_files=verified, external_hashes=len(inv['external']),
        setup_hashes=len(b['setups']), not_run=[j['id'] for j in not_run],
        unselected_confirmation_slots=14-len(selected), last=owners[-1]['id'],
        killed=[r['id'] for r in owners if r['killed']], events=len(events), reservations=len(owners),
        closures=len(owners), ledger_sha256=hashfile(ledger))
    write(out / 'AUDIT.json', meta)
    return evaluation, observed


def classify(r):
    """Separate lost structural candidates from the result of what actually ran."""
    if r['status'] == 'NOT_RUN':
        return 'NOT_RUN'
    if r['api_outcome'] == 'UNAVAILABLE':
        return 'UNAVAILABLE'
    if r['engine_complete']:
        return 'COMPLETE' if r['validated_complete'] else 'COMPLETE_UNVALIDATED'
    if r['status'] != 'COMPLETED':
        return r['status']
    if not r.get('api_in_time'):
        return 'API_DEADLINE'
    if r.get('native_stop_kind'):
        return 'NATIVE_' + str(r.get('native_stop_phase') or 'unspecified').upper() + '_' + r['native_stop_kind']
    if r.get('native_over_memory') and (r['family'] == 'odd' or r.get('stream_over_work')):
        return ('STREAM_WORK_AND_NATIVE_MEMORY' if r['family'] != 'odd' else 'ODD_AND_NATIVE_MEMORY')
    if r.get('native_over_work') and (r['family'] == 'odd' or r.get('stream_over_work')):
        return 'STRUCTURAL_WORK'
    if 'DEADLINE' in r['attempt_outcomes'] or r['api_outcome'] == 'DEADLINE':
        return 'ATTEMPT_DEADLINE'
    return r['api_outcome'] or 'UNRESOLVED'


def stage(j):
    if j['arm'] == 'reference':
        return 'reference'
    if j['arm'] == 'anchor':
        return 'anchor'
    if j.get('sentinel'):
        return 'anchor_companion'
    if j['repetition'] > 1:
        return 'confirmation_companion' if j.get('force') else 'confirmation_ordinary'
    return 'primary_companion' if j.get('force') else 'primary'


def collect(root, out):
    jobs, observed = reconcile(root, out)
    obs, attempts, refs, dispatch, cases, preservation = [], [], [], [], [], []
    for j in jobs:
        rid = j['id']
        folder = root / 'runs' / rid
        t, cl = observed.get(rid, ({}, {}))
        base = dict(**fields(j, 'id arm request_id case family m n p_quarters k scope repetition position sentinel requested'),
                    series=series(j), stage=stage(j), slot=t.get('slot'), status=t.get('status', 'NOT_RUN'),
                    owned_s=cl.get('through_terminal_s'), **j['binding'],
                    **fields(t, 'child_tree_cpu_s owner_cpu_s peak_tree_rss_bytes peak_including_owner_bytes'))
        d = read(folder / 'result.json')
        if j['arm'] == 'reference':
            refs.append(dict(**base, **fields(d, 'Z_bits crosscheck read_and_condition_s enumeration_s work'),
                 Z=str(d['Z']) if 'Z' in d else None, result_sha256=t.get('result_sha256'),
                 limit_reason=t.get('limit_reason')))
            cases.append(dict(**fields(j, 'case family m n p_quarters k edges cross_density density degrees '
                'degree_histogram components bipartite extra_edge source_entries model'), series=series(j), **j['binding']))
            continue
        w = read(folder / 'work.json') or []
        v = read(folder / 'validation.json')
        u = read(folder / 'unavailable.json')
        p = d.get('planning') or u.get('facts') or {}
        mc = p.get('method_choice') or u.get('method_choice') or {}
        force = j.get('force')
        intended = {'support': 'native_exact', 'stream': 'stream', None: 'automatic'}[force]
        a = w[0] if w else {}
        valid = v.get('status') == 'VALIDATED'
        qualified = bool(valid and v['complete'] and v['api_in_time'] and cl['outer_ok'] and t['closed']
                         and t['status'] == 'COMPLETED')
        direct = bool(qualified and len(w) == 1 and a['outcome'] == 'COMPLETE' and (
            not force or (a['route'] == intended and a['instruction'] == force and
                          a.get('forward_rows' if force == 'support' else 'configurations') is not None)))
        row = dict(**base, **fields(j, 'primary_index edges cross_density density source_entries seed inner outer query_sha256'),
            intended=intended, route=a.get('route'), instruction=a.get('instruction'), attempts=len(w),
            api_outcome=t.get('api_outcome'), guarantee=d.get('guarantee'), complete=v.get('complete', False),
            validation=v.get('status'), validated_complete=qualified, direct_success=direct,
            engine_complete=bool(v.get('complete') and v.get('api_in_time') and t['status'] == 'COMPLETED'),
            validated_coordinates=v.get('published', 0) if valid else 0, published=d.get('published', 0),
            **fields(v, 'reference_kind reference_sha256 reference_contained max_error_bound max_radius max_width api_in_time'),
            max_error_float=float(Fraction(v['max_error_bound'])) if v.get('published') and v.get('max_error_bound') else None,
            max_radius_float=float(Fraction(v['max_radius'])) if v.get('published') and v.get('max_radius') else None,
            **fields(p, 'binary_pairwise_bipartite pairwise_forest stream_native_admissible stream_work native_work '
                     'stream_query_forecast_refusal forecast_refusal stream_native_memory_bytes'),
            **fields(a, 'planned_width planned_peak_bag planned_forward_rows planned_reverse_rows width peak_bag '
                'forward_rows reverse_rows numerator_rows context_only_rows configurations global_ops recovery_ops adds '
                'mults max_label source_read order_heuristic native_bytes_estimate precision_bits endpoints'),
            global_positive_mass_required=(d.get('query_problem') or {}).get('global_positive_mass_required'),
            positive_mass_witness=d.get('positive_mass_witness'), api_error=d.get('error'),
            instructions=[x.get('structural_route') for x in d.get('dispatch', []) if x.get('backend') == 'structural'],
            attempt_routes=[x['route'] for x in w], attempt_outcomes=[x['outcome'] for x in w],
            attempt_reasons=[x.get('refusal_reason') or x.get('executor_refusal') or x.get('reason') for x in w],
            attempt_reason=a.get('reason'), unavailable_reason=u.get('reason'),
            first_admitted_route=u.get('first_route') if u else a.get('instruction'),
            first_admitted_backend=u.get('first_backend') if u else a.get('backend'),
            all_work_checks=all(all(x['reconciled'].values()) for x in w if x.get('reconciled'))
                            if any(x.get('reconciled') for x in w) else None)
        native_stop = a.get('executor_refusal') or {}
        if isinstance(native_stop, dict) and native_stop:
            stats = native_stop.get('stats') or {}
            row.update(native_stop_kind=native_stop.get('kind'), native_stop_reason=native_stop.get('reason'),
                       native_stop_phase=stats.get('phase'), native_kernel_status=stats.get('kernel_status'),
                       native_kernel_reason=stats.get('kernel_reason'))
        if w:
            raw = d['attempts'][0]
            row.update(last_worker_phase=(raw.get('last_worker_phase') or {}).get('phase'),
                       supervisor_outcome=(raw.get('supervisor_receipt') or {}).get('outcome'),
                       kernel_peak_logical_bytes=(a.get('measured') or {}).get('peak_logical_bytes'))
        if (folder / 'probe.json').is_file():
            row.update(phases(j, folder, cl))
        if force:
            trace = read(folder / 'diagnostic.json')
            if u:
                assert trace == u and not w and not d and trace['force'] == force
                first = (trace.get('candidates') or [{}])[0]
                native = (first.get('configuration') or {}).get('native_exact') or {}
                assert (first.get('backend') != 'structural' or first.get('structural_route') != force or
                        (force == 'support' and (not native.get('identity') or native.get('support_scout') or
                                                native.get('identity') != p.get('native_forecast'))))
            row['diagnostic_remaining_at_entry_s'] = trace.get('remaining_at_entry')
            row['diagnostic_first_reason'] = trace.get('first_reason')
            for code, label in [('support', 'contraction'), ('stream', 'stream')]:
                price = (trace.get('quotes') or {}).get(code) or {}
                row[label + '_precheck_remaining_s'] = price.get('remaining_seconds')
        if not row['published']:
            row.update(max_error_bound=None, max_radius=None, max_width=None)
        row['independent_containment'] = ('no publication' if not row['published'] else
            'whole' if valid and row['reference_contained'] == row['published'] else
            'overlap_only_on_some' if valid else 'unresolved')
        row['whole_containment_unknown_coordinates'] = row['published'] - (row['reference_contained'] or 0)
        row['selector_eligible'] = mc.get('status') == 'PRICED' if p else None
        row['selector_entered'] = bool(mc) if p else None
        row['selector_reason'] = mc.get('reason') or (
            'two admitted quotes' if mc.get('status') == 'PRICED' else
            'odd cycle rules out bipartite streaming' if j['family'] == 'odd' else
            'Promedas portfolio' if j['family'] == 'promedas' else 'outside comparison')
        if j['family'] in ('odd', 'bipartite') and p:
            native = p.get('native_forecast') or {}
            row.update(admission(j, p))
            for k, val in a.items():
                if k.startswith('prefix_') or k.startswith('planned_'):
                    row[k] = val
            row.update(candidate_native_bytes=native.get('native_bytes_estimate'),
                       candidate_order_rule=native.get('order_heuristic'), candidate_order=native.get('order'),
                       candidate_stream_configuration_count=sum(2**min(g) for g in p['bipartition_sizes'])
                           if p.get('binary_pairwise_bipartite') else None)
        row['frontier_reason'] = classify(row)
        if w and 'adds' in a:
            row['ops'] = a['adds'] + a['mults']
            assert row['ops'] == a['global_ops'] + a['recovery_ops']
            assert a['reconciled'] and all(a['reconciled'].values())
        for i, x in enumerate(w):
            raw = d['attempts'][i]
            assert x['attempt_fingerprint'] == raw.get('execution_plan_fingerprint')
            packet = (row.get('packet_audits') or [{} for _ in w])[i]
            attempts.append(dict(id=rid, index=i+1, packet_audit=packet,
                supervisor_outcome=(raw.get('supervisor_receipt') or {}).get('outcome'),
                checkpoint_validation=(raw.get('checkpoint_recovery') or {}).get('validated'), **{k: val for k, val in x.items()
                if k not in ('schedule', 'stats', 'measured')}, raw_work='runs/'+rid+'/work.json',
                **fields(raw, 'accepted last_worker_phase compute_stage compute_deadline_s work_deadline_s '
                              'return_deadline_s allowance_s return_reserve_s hard_deadline_respected '
                              'peak_tree_rss_bytes returncode worker_wall_s')))
        for i, x in enumerate(d.get('dispatch', [])):
            dispatch.append(dict(id=rid, index=i+1, **x))
        if j['arm'] == 'anchor':
            previous = read(root / 'history' / (rid + '.fm40.work.json'))
            historic = read(root / 'history' / (rid + '.fm40.job.json'))
            assert not historic.get('force') and historic['binding'] == j['binding']
            assert historic['query_sha256'] == j['query_sha256']
            prior = read(root / 'history' / ((j['case'] if j.get('sentinel') else rid) + '.reference.json'))
            lower = (Fraction(prior['all_driver_weight']) * Fraction(prior['conditional_Z'][0])
                     if j['family'] == 'promedas' else Fraction(prior['Z']))
            assert lower > 0
            work_keys = ('backend route outcome instruction precision_bits methods endpoints arithmetic adds mults '
                         'forward_rows reverse_rows global_ops recovery_ops configurations')
            before = [fields(x, work_keys) for x in previous]
            after = [fields(x, work_keys) for x in w]
            preservation.append(dict(id=rid, accepted=historic['id'], qualified=qualified, **(v.get('fm40') or {}),
                fm39=v.get('fm39'), independent_mass_lower=str(lower), reference_contained=v.get('reference_contained'),
                published=d.get('published'), fm40_work=before, observed_work=after, selected_work_equal=before == after))
        if j['arm'] == 'primary' and d and p:
            assert p.get('binary_pairwise_bipartite') == j['bipartite'] and p.get('source_entries') == j['source_entries']
        if v:
            ch = read(folder / 'coordinates.json')
            assert ch['columns'][7:] == ['contains_whole', 'point_pass', 'radius_pass']
            assert len(ch['rows']) == d['published']
            assert sum(r[7] is True for r in ch['rows']) == v['reference_contained']
            submitted = {(a['variable'], a['state']) for a in d['answers'] if a['guarantee'] != 'NOT_PUBLISHED'}
            assert len(submitted) == d['published'] and submitted == {(x[0], x[1]) for x in ch['rows']}
            if valid:
                assert all(r[8] and r[9] for r in ch['rows'])
            if v['reference_kind'] == 'exact integer':
                assert v['reference_contained'] == d['published']
            if j['arm'] != 'anchor' and not j.get('sentinel') and v['reference_sha256']:
                assert v['reference_sha256'] == hashfile(root / 'runs' / ('REF-' + j['case']) / 'result.json')
        obs.append(row)
    for name, records in [
        ('OBSERVATIONS', obs), ('PRIMARY', [r for r in obs if r['stage'] == 'primary']),
        ('ANCHORS', [r for r in obs if r['stage'] == 'anchor']),
        ('COMPANIONS', [r for r in obs if r['arm'] == 'forced']),
        ('REPEATS', [r for r in obs if r['stage'].startswith('confirmation')]),
        ('REFERENCES', refs), ('GRAPHS', cases), ('ATTEMPTS', attempts), ('DISPATCH', dispatch),
        ('PRESERVATION', preservation)]:
        export(out, name, records)
    return obs


def compare(rows, out):
    result = []
    for au in rows:
        if au['family'] != 'bipartite' or au['intended'] != 'automatic':
            continue
        arms = {r['intended']: r for r in rows if
                (r['request_id'], r['repetition']) == (au['request_id'], au['repetition'])}
        assert set(arms) == {'automatic', 'stream', 'native_exact'}
        assert len({(c['model_sha256'], c['evidence_sha256'], c['query_sha256']) for c in arms.values()}) == 1
        assert len({(c.get('problem_fingerprint'), c['reference_sha256']) for c in arms.values()
                    if c['validated_complete']}) <= 1
        row = fields(au, 'request_id series m n p_quarters scope repetition route comparison position stage')
        row.update(complete_pair=all(r['direct_success'] for r in arms.values()), auto_id=au['id'],
                   auto_complete=au['engine_complete'], auto_valid=au['validated_complete'])
        others = [('stream', 'stream'), ('native_exact', 'contraction')]
        successes = []
        for intended, label in others:
            c = arms[intended]
            row[label+'_id'] = c['id']
            row[label+'_successful'] = c['direct_success']
            row[label+'_outcome'] = c['api_outcome']
            row[label+'_forecast_s'] = au.get(label+'_forecast_s')
            if c['direct_success']:
                successes.append(label)
                if row[label+'_forecast_s'] is not None:
                    row[label+'_forecast_error_s'] = row[label+'_forecast_s'] - c['api_s']
        row['valid_companions'] = len(successes)
        row['rescues'] = successes if not au['engine_complete'] and au['status'] in (
            'COMPLETED', 'EXTERNAL_TIMEOUT', 'MEMORY_EXIT') else []
        row['completion_rescue'] = bool(row['rescues'])
        for clock in ('api', 'owned'):
            k = clock + '_s'
            row['auto_'+k] = au.get(k)
            candidates = []
            for intended, label in others:
                c = arms[intended]
                row[label+'_'+k] = c.get(k)
                if c['direct_success']:
                    candidates.append((c[k], label))
                    if au['validated_complete']:
                        row['auto_minus_'+label+'_'+k] = au[k] - c[k]
            if candidates:
                best, which = min(candidates)
                row['fastest_valid_'+clock] = which
                if au['validated_complete']:
                    row['regret_'+k] = au[k] - best
                    row['increase_'+clock] = au[k] / best - 1
                    row['flag_'+clock] = au[k] - best > .050 and au[k] > 1.25 * best
            if row['valid_companions'] == 2:
                row['stream_minus_contraction_'+k] = arms['stream'][k] - arms['native_exact'][k]
                if au['route'] in ('stream', 'native_exact'):
                    row['selected_method_gap_'+k] = arms[au['route']][k] - min(candidates)[0]
        result.append(row)
    export(out, 'PAIRS', result)
    return result


def confirmation(rows, pairs, root, out):
    inv = read(DOC / 'INVENTORY.json')
    selected = read(root / 'selection.json').get('jobs', [])
    result = []
    if selected:
        expected = []
        for series_name in SERIES:
            primary = [x for x in rows if x['stage'] == 'primary' and x['series'] == series_name]
            assert len(primary) == 8 and all(x['status'] != 'NOT_RUN' for x in primary)
            trigger = next((x for x in primary if not x['engine_complete']), primary[-1])
            key = trigger['request_id']
            source = read(root / 'selection.json')
            assert source['inventory_sha256'] == hashfile(DOC / 'INVENTORY.json')
            trace = source['series'][series_name]
            assert trace['selected'] == key and len(trace['rows']) == 8
            for marked, actual in zip(trace['rows'], primary, strict=True):
                assert marked['id'] == actual['id'] and marked['engine_complete'] == actual['engine_complete']
                assert marked['terminal_sha256'] == hashfile(root / 'runs' / actual['id'] / 'terminal.json')
            expected.extend(inv['contingent'][key])
            all_obs = [x for x in rows if x['request_id'] == key and x['intended'] == 'automatic']
            assert [r['repetition'] for r in all_obs] == [1, 2, 3]
            all_pairs = [r for r in pairs if r['request_id'] == key]
            assert len(all_pairs) == (0 if series_name == 'odd' else 3)
            limits = [r['frontier_reason'] for r in all_obs]
            validated = sum(x['validated_complete'] for x in all_obs)
            completed = sum(x['engine_complete'] for x in all_obs)
            agree = len(set(limits)) == 1 and limits[0] in {
                'STREAM_WORK_AND_NATIVE_MEMORY', 'ODD_AND_NATIVE_MEMORY', 'STRUCTURAL_WORK',
                'ATTEMPT_DEADLINE', 'API_DEADLINE'}
            if len(set(limits)) == 1 and limits[0].startswith('NATIVE_') and all(
                    r.get('native_stop_phase') and r.get('native_stop_kind') for r in all_obs):
                agree = True
            same_path = len({tuple(r['attempt_routes']) for r in all_obs}) == 1
            same_outcome = len({tuple(r['attempt_outcomes']) for r in all_obs}) == 1
            verdict = ('REPLICATED' if not completed and agree and same_path and same_outcome else
                       'NO_LIMIT_OBSERVED' if completed == 3 else 'UNSTABLE_OR_UNRESOLVED')
            record = dict(series=series_name, request_id=key, trigger_id=trigger['id'],
                selection_reason='first noncompletion' if not trigger['engine_complete'] else 'ceiling focused',
                ordinary_ids=[r['id'] for r in all_obs], ordinary_outcomes=[r['api_outcome'] for r in all_obs],
                routes=[r['attempt_routes'] for r in all_obs], attempt_outcomes=[r['attempt_outcomes'] for r in all_obs],
                completed=completed, validated=validated, limiting_reasons=limits, verdict=verdict)
            if all_pairs:
                record['rescues'] = [p['rescues'] for p in all_pairs]
                record['rescued_count'] = sum(p['completion_rescue'] for p in all_pairs)
                record['same_route_rescue_all_three'] = sorted(set.intersection(*(set(p['rescues']) for p in all_pairs)))
                for c in ('api', 'owned'):
                    flags = [p.get('flag_'+c) for p in all_pairs]
                    gaps = [p.get('regret_'+c+'_s') for p in all_pairs]
                    record['flags_'+c] = flags
                    record['regret_'+c+'_s'] = gaps
                    record['increase_'+c] = [p.get('increase_'+c) for p in all_pairs]
                    record['median_paired_regret_'+c+'_s'] = median(gaps) if None not in gaps else None
                    record['consequential_'+c] = all(flags) if None not in flags else None
            result.append(record)
        assert selected == expected
    export(out, 'CONFIRMATION', result)
    return result


def summarize(rows, pairs, root, out):
    fresh = [x for x in rows if x['stage'] == 'primary']
    covered = confirmation(rows, pairs, root, out)
    groups = []
    for dims in ('all', 'family', 'series', 'm', 'scope', 'series scope', 'series m', 'series m scope'):
        buckets = defaultdict(list)
        for x in fresh:
            buckets[tuple(x.get(k, 'all') for k in dims.split())].append(x)
        for key, subset in buckets.items():
            groups.append(dict(dimension=dims, **dict(zip(dims.split(), key)), requests=len(subset),
                **{f: sum(x[f] for x in subset) for f in ('complete', 'engine_complete', 'validated_complete', 'requested',
                    'published', 'validated_coordinates')}, routes=dict(Counter(r.get('route') or 'none' for r in subset)),
                not_run=sum(x['status'] == 'NOT_RUN' for x in subset)))
    export(out, 'COVERAGE', groups)
    ladders = []
    for s in SERIES:
        for scope in ('ALL', 'FOCUSED'):
            ladder = [x for x in fresh if x['series'] == s and x['scope'] == scope]
            fail = next((x for x in ladder if x['status'] != 'NOT_RUN' and not x['engine_complete']), None)
            success = [x for x in ladder if x['validated_complete']]
            unresolved = [x['request_id'] for x in ladder if x['engine_complete'] and not x['validated_complete']]
            repeated = next((r for r in covered if fail and r['request_id'] == fail['request_id']), None)
            status = ('LIMIT_OBSERVED' if fail else 'FRONTIER_NOT_REACHED' if all(x['engine_complete'] for x in ladder)
                      else 'INCOMPLETE')
            ladders.append(dict(series=s, scope=scope, sizes=[x['n'] for x in ladder],
                widths=[x.get('planned_width') for x in ladder], actual_routes=[x['attempt_routes'] for x in ladder],
                completed=[x['engine_complete'] for x in ladder], validated=[x['validated_complete'] for x in ladder],
                largest_validated=success[-1]['request_id'] if success else None,
                first_engine_noncompletion=fail['request_id'] if fail else None,
                first_noncompletion_reason=fail['frontier_reason'] if fail else None,
                later_validated=[x['request_id'] for x in success if fail and x['m'] > fail['m']],
                complete_unvalidated=unresolved, engine_frontier=status,
                confirmation=repeated['verdict'] if repeated else None))
    export(out, 'FRONTIER', ladders)
    write(out / 'CLOCKS.json', dict(owned_additive=OWNED_KEYS, api_additive=API_KEYS))
    flags = {k: [r['id'] for r in rows if r.get(k) is False] for k in (
        'packet_ok', 'choice_ok', 'price_equations_ok', 'consumption_ok', 'dispatch_ok', 'api_partition_ok',
        'owned_partition_ok', 'registration_ok', 'all_work_checks')}
    flags['missing_consumption_for_publication'] = [
        r['id'] for r in rows if r['published'] and r.get('consumption_ok') is not True]
    summaries = []
    for name, subset in [
        ('all_public_slots', rows), ('fresh_primary', fresh),
        ('all_fresh_including_companions_and_repeats', [x for x in rows if x.get('m') and x['m'] >= 18]),
        ('ordinary_anchors', [r for r in rows if r['stage'] == 'anchor']),
        ('promedas', [r for r in rows if r['family'] == 'promedas']),
        ('exact_reference', [r for r in rows if r.get('reference_kind') == 'exact integer'])]:
        summaries.append(dict(group=name, slots=len(subset), api_status=dict(Counter(
            x['api_outcome'] or x['status'] for x in subset)), **{k:sum(r[k] or 0 for r in subset) for k in (
                'requested', 'published', 'validated_coordinates', 'engine_complete', 'validated_complete',
                'reference_contained', 'whole_containment_unknown_coordinates')},
            max_error_float=max((x['max_error_float'] for x in subset if x.get('max_error_float') is not None), default=None),
            max_radius_float=max((x['max_radius_float'] for x in subset if x.get('max_radius_float') is not None), default=None)))
    export(out, 'VALIDATION', summaries)
    write(out / 'CHECKS.json', flags)
    print('Audit flags', flags)
    print('Calls', len(rows), 'Primary', len(fresh), 'Triplets', len(pairs),
          'Validated', sum(x['validated_complete'] for x in fresh))
    assert not any(flags.values()), flags


if __name__ == '__main__':
    root = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else DOC / 'analysis'
    out.mkdir(parents=True, exist_ok=True)
    rows = collect(root, out)
    summarize(rows, compare(rows, out), root, out)
