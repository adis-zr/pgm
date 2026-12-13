"""Offline DENSE-QUERY-3 scoring from acquired receipts after independent verification.
No inference, no sampler imports or generated disorder. See SCORING.md.
"""
from collections import Counter
import csv
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import oracle

sys.set_int_max_str_digits(100000)  # bounded input, exact rational gates
CAP = 3 * 2**30
THRESHOLD = Q(1, 100)
FIELD = 'joint-field-innovation-v1'
COSTS = 'core_products known_core_products core_upper observations updates words rejected_words refills refill_bytes eigensolves solve_dimension_cubes mpfr100_logs gram_lanes'.split()
CLOCKS = 'cold_s cpu_s audit_s audit_cpu_s cold_plus_audit_s monitor_cpu_s audit_monitor_cpu_s total_cpu_with_monitors_s'.split()
DIAGNOSTICS = 'prefix_s coarse_s early_gates_s serialization_s cold_less_screen_and_logs_s'.split()
MONITOR = 'peak_rss gap_s hwm_bytes samples exit violation'.split()
STORAGE = 'receipt_bytes audit_bytes cost_bytes slot_bytes'.split()
LEFT = ['L0','L1','L2','L3']
UNITS = ['core_products', 'words', 'updates', 'observations', 'refills', 'refill_bytes', 'rejected_words',
         'gram_lanes', 'mpfr100_logs', 'eigensolves', 'solve_dimension_cubes'] + CLOCKS + STORAGE


def get(p, default=None):
    if not p.is_file():
        return default
    try:
        return json.loads(p.read_bytes())
    except (ValueError, UnicodeError):
        return default  # A truncated publication cannot earn credit.


def digest(p):
    return sha256(p.read_bytes()).hexdigest() if p.is_file() else None


def add(*xs):
    return None if any(x is None for x in xs) else sum(xs)


def ratio(a, b):
    return a / b if a is not None and b else None


def tally(values):
    return dict(sorted(Counter(values).items()))


def writecsv(path, rows, fallback=('slot',)):
    cols = list(dict.fromkeys(k for row in rows for k in row)) or fallback
    with path.open('w', encoding='utf-8', newline='') as f:
        out = csv.DictWriter(f, cols, lineterminator='\n')
        out.writeheader()
        for row in rows:
            out.writerow({k: json.dumps(v, default=str, sort_keys=True, separators=(',', ':'))
                          if isinstance(v, (dict, list, tuple)) else v for k, v in row.items()})



ARMS = 'GAFHCP'
GRADES = dict(PAC=1,DETERMINISTIC=2,EXACT=3)
COMPARISONS = ('PC','HC','HP','AF','HA','HF','CA','CF','PA','PF','HG','CG','PG','AG','FG')
KEYS = (0,1)


def schedule():
    rows=[]
    for key,target,seq in [(0,'X','GAFHCP'),(0,'Y','PCHFAG'),(1,'Y','CPHAGF'),(1,'X','FGAHPC')]:
        for arm in seq:
            rows.append(dict(slot=f'{len(rows):02}',i=key,key=key,n=128,target=target,arm=arm,tilt=1))
    return rows


def within(m, limit):
    return (m.get('ok') is True and m.get('exit') == 0
            and m.get('end', float('inf')) <= m.get('start',0)+limit == m.get('hard_deadline')
            and max(m.get('peak_rss') or 0, m.get('hwm_bytes') or 0) <= CAP)


def reason_label(launched, valid_input, answer, run, audit_run, audit, complete, full):
    if not launched:
        return 'unlaunched'
    if not valid_input:
        return 'input mismatch'
    if complete:
        return 'verified'
    if audit.get('predispatch') or audit.get('disposition')=='NONDISPATCH':
        return 'pre-dispatch refusal'
    if audit.get('disposition')=='INTERRUPTED':
        return 'dispatched interruption'
    if max(run.get('peak_rss') or 0, run.get('hwm_bytes') or 0) > CAP or 'mem' in str(run.get('violation')).lower():
        return 'memory'
    if (run.get('end') or 0) > run.get('start',0)+19.5 or any(s in str(run.get('violation')).lower() for s in ('time', 'deadline', 'watchdog')):
        return 'cold deadline'
    if not within(run, 19.5) or not full:
        return 'process or publication failure'
    if answer.get('outcome') == 'ALARM':
        return 'validity alarm'
    if not within(audit_run, 180):
        return 'audit failure'
    if answer.get('outcome') == 'COMPLETE':
        return 'unverified completion'
    if not audit.get('verified'):
        return 'unverified refusal'
    why = ' '.join(str(x) for x in [answer.get('reason'), audit.get('reason'),
                                   (answer.get('public') or {}).get('outcome')]).lower()
    for fragments, msg in [(('deadline', 'timeout', 'cutoff', 'budget'), 'internal deadline or budget'),
                           (('memory',), 'memory'), (('unsupported', 'ineligible'), 'unsupported'),
                           (('invalid',), 'invalid')]:
        if any(k in why for k in fragments):
            return msg
    return 'refusal'


def slot(root, row):
    d = root/'slots'/row['slot']
    inp = root/'inputs'
    i, a, t = row['i'], row['arm'], row['target']
    full = get(d/'answer.json')
    publication = get(d/'publication.json') or {}
    isolation = get(d/'isolation.json') or {}
    start = get(d/'start.json') or {}
    answer = full or get(d/'prefix.json') or {}
    run = get(d/'supervision.json') or {}
    audit_run = get(d/'audit_supervision.json') or {}
    audit = get(d/'audit.json') or {}
    cost = get(d/'cost.json') or {}
    opened=root/'launch'/(row['slot'].removeprefix('c')+'-start.json')
    launched = bool(opened.exists() or (d/'start.json').exists() or run or audit_run or answer or cost)
    mapping = get(inp/f'{i}-map.json') or {}
    site = mapping.get('roles', {}).get(t)
    inv = (get(inp/'invariants.json') or {}).get(str(i), {})
    raw = [inp/f'{i}.uai', inp/f'{i}.uai.evid', inp/f'{i}-{t}.json']
    used = [d/'model.uai', d/'model.uai.evid', d/'query.json']
    intended = [digest(p) for p in raw]
    same_input = (all(intended) and [digest(p) for p in used] == intended
                  and site is not None and (get(raw[2]) or {}).get('sites') == [site]
                  and start.get('row') == row and inv.get('model_sha256') == intended[0]
                  and inv.get('map_sha256') == digest(inp/f'{i}-map.json'))
    run_ok = within(run, 19.5)
    audit_ok = within(audit_run, 180)
    replay = bool(launched and same_input and audit_ok and audit.get('verified') is True
                  and (answer.get('budget') or {}).get('start') == run.get('start')
                  and isolation.get('isolated') is True)
    public = answer.get('public') or {}
    internal_ok = (a != 'G' or public.get('hard_deadline_respected') is True)
    timely = bool(publication.get('timely') is True
                  and run.get('start') is not None and publication.get('cutoff') == run['start']+(.001 if row.get('kind')=='budget' else 19.5)
                  and run['start'] <= publication.get('visible',float('inf')) <= publication['cutoff'])
    complete = bool(replay and full and run_ok and internal_ok and timely and isolation.get('isolated') is True
                    and audit.get('complete') is True and answer.get('outcome') == 'COMPLETE'
                    and audit.get('grade') in GRADES and len(answer.get('answers',[]))==4
                    and (d/'dispatch.json').is_file())
    label = reason_label(launched, same_input, answer, run, audit_run, audit, complete, full)
    gates = (audit.get('gates') or []) if replay else []
    suff = [g['level'] for g in gates if g['ok']]
    first = min(suff, default=None)
    if replay and a != 'G' and first != audit.get('first'):
        raise ValueError(('gate replay mismatch', row))
    if complete and a != 'G':
        expected_last = 2 if a == 'F' else first
        if first is None or not gates or gates[-1]['level'] != expected_last or not gates[-1]['ok']:
            raise ValueError(('gate not qualifying or wrong policy', row))
    grade = audit.get('grade') if complete else None
    producer = audit.get('producer') if complete else None
    calls = cost.get('subcalls') or []
    byname = {c['name']: c for c in calls}
    core = cost.get('core_products')
    R = byname.get('R', {}).get('core_products')
    left = add(*(byname.get(name, {}).get('core_products') for name in LEFT))
    # Distinguish an actual zero from a failed or missing accounting record.
    right_attempt = a != 'G' and ('R' in byname or 'R' in (answer.get('calls') or {}))
    def size(name):
        path = d/name
        return path.stat().st_size if path.is_file() else None
    s = dict(**row, site=site, model_sha256=intended[0], query_sha256=intended[2],
             map_sha256=digest(inp/f'{i}-map.json'), left_sha256=inv.get('canonical_left_sha256'),
             launched=launched, same_input=same_input if launched else None,
             classification=label, outcome=answer.get('outcome'), reason=answer.get('reason'),
             public_outcome=public.get('outcome'), public_backend=public.get('backend'),
             public_path=[x.get('backend') for x in public.get('attempts',[])] if public else None,
             reported_grade=answer.get('guarantee'), audit_reason=audit.get('reason'),
             radius=audit.get('radius') if complete else None,
             achieved_radius=float(Q(audit['radius'])) if complete and audit.get('radius') is not None else None,
             isolated=isolation.get('isolated'), timely=timely if publication else None,
             discrepancies=cost.get('discrepancies'),
             within_cold=run_ok if launched else None, audit_ok=audit_ok if launched else None,
             checked_prefix=replay, complete=complete, grade=grade, producer=producer,
             verified_coordinates=4*int(complete), field_compatible=complete and (a != 'G' or producer == FIELD),
             first=first, last=gates[-1]['level'] if gates else None,
             reached=len(gates) if a != 'G' else None,
             right_attempt=right_attempt if launched and a != 'G' and (full or right_attempt) else None,
             left_products=left, right_products=R if right_attempt else (0 if complete and a != 'G' else None),
             cold_s=run.get('cold_s'), cpu_s=run.get('cpu_s'), audit_s=audit_run.get('cold_s'),
             audit_cpu_s=audit_run.get('cpu_s'), cold_plus_audit_s=add(run.get('cold_s'),audit_run.get('cold_s')),
             monitor_cpu_s=run.get('monitor_cpu_s'), audit_monitor_cpu_s=audit_run.get('monitor_cpu_s'),
             receipt_bytes=size('answer.json'), audit_bytes=size('audit.json'), cost_bytes=size('cost.json'),
             slot_bytes=sum(p.stat().st_size for p in d.rglob('*') if p.is_file()) if launched else None,
             total_cpu_with_monitors_s=add(run.get('cpu_s'), audit_run.get('cpu_s'),
                                            run.get('monitor_cpu_s'), audit_run.get('monitor_cpu_s')),
             **{k:cost.get(k) for k in DIAGNOSTICS},
             **{k:run.get(k) for k in MONITOR}, **{'audit_'+k:audit_run.get(k) for k in MONITOR},
             **{k:cost.get(k) for k in COSTS})
    for j in range(3):
        g = next((g for g in gates if g['level']==j), None)
        s[f'g{j}'] = g['ok'] if g else None
        s[f'radius{j}'] = float(Q(g['radius'])) if g else None
    s['earned_skip'] = bool(a == 'A' and complete and first in (0,1) and not right_attempt)
    s['disposition']=audit.get('disposition')
    s['opening_only']=opened.exists() and not run
    if s['opening_only']:
        s['classification']='reserved launch without terminal evidence'
    s['dispatch_record']=(d/'dispatch.json').is_file() if launched else None
    s['assessed']=bool(launched and audit_ok and same_input and audit
                       and (audit.get('verified') or audit.get('disposition')=='INTERRUPTED'))
    s['unverified_release']=bool(answer.get('answers') and not complete)
    s['censored_price']=bool(launched and core is None)
    s['burn_products']=add(*(4*c['n']*c['U_done'] if c.get('U_done') is not None else None
                              for c in calls)) if calls else None
    s['counts']=[byname.get(k,{}).get('observations',0) for k in oracle.NAMES] if complete and a!='G' else None
    s['priority']=answer.get('priority')
    s['path']=[v.get('chosen') for v in answer.get('actions',[])] if a in 'HCP' and replay else None
    s['number_of_forecasts']=sum(len(v.get('forecasts',[])) for v in answer.get('actions',[])) if replay else None
    r_ok = bool(replay and audit.get('b') and len(audit['b'])==4)
    s['R_certificate'] = r_ok if right_attempt else None
    s['R_disposition'] = (None if not right_attempt else 'no verified R certificate' if not r_ok else
                          'wide original gate' if s['g2'] is False else 'original verified' if complete
                          else 'certificate without original credit')
    if a in 'HCP':
        s['R_certificate']=None
        s['R_disposition']=('progressive statistics' if right_attempt else None)
    if complete and a in 'AF' and (not r_ok if right_attempt else not s['earned_skip']):
        raise ValueError(('R policy or certificate',row))
    s['ideal0_floor'] = str(ideal_floor(gates[0].get('p') or audit.get('p'))) if gates and (gates[0].get('p') or audit.get('p')) else None
    s['ideal0_floor_decimal'] = float(Q(s['ideal0_floor'])) if s['ideal0_floor'] is not None else None
    s['ideal0_necessarily_wide'] = Q(s['ideal0_floor']) > THRESHOLD/2 if s['ideal0_floor'] is not None else None
    s['left_observations'] = add(*(byname.get(name,{}).get('observations') for name in LEFT))
    s['right_observations'] = byname.get('R',{}).get('observations')
    if complete and a != 'G' and core is not None and left is not None and s['right_products'] is not None:
        if core != left + s['right_products']:
            s['discrepancies'] = (s['discrepancies'] or [])+['counter mismatch']
    if s['discrepancies'] or core is None or (a != 'G' and (left is None or s['right_products'] is None)):
        # No paired work credit for a disputed accounting row.
        s['field_compatible'] = False
    return s, audit, gates, calls, mapping


def order(x, y):
    if x is None or y is None:
        return 'censored'
    return 'earlier' if x<y else 'tie' if x==y else 'reverse'


def pair(i, data):
    members = {(t,a):data[i,t,a][0] for t in 'XY' for a in ARMS}
    s = members['X','A']
    out = dict(i=i, n=s['n'], key=s['key'], tilt=s['tilt'], primary=i in KEYS)
    for a in ARMS:
        for t in 'XY':
            k = a+'_'+t+'_'
            for name in ('slot','complete','classification','grade','first','last','right_attempt',
                         'left_products','right_products','core_products','cold_s','cpu_s','audit_s'):
                out[k+name] = members[t,a][name]
        matched = all(members[t,a]['complete'] for t in 'XY')
        out[a+'_both'] = matched
        for unit in UNITS:
            out[a+'_sum_'+unit] = add(*(members[t,a][unit] for t in 'XY')) if matched else None
        if a in 'AF':
            for diag in DIAGNOSTICS + ['left_products','right_products']:
                out[a+'_sum_'+diag] = add(*(members[t,a][diag] for t in 'XY')) if matched else None
            # F permits a checked early gate before a failed paid tail.
            x,y = [members[t,a]['first'] if a == 'F' or members[t,a]['complete'] else None for t in 'XY']
            out[a+'_order'] = order(x,y)
            out[a+'_solve_contrast'] = x in (0,1) and y == 2
            out[a+'_0_vs_1'] = (x,y) == (0,1)
    if all(members[t,a]['field_compatible'] for t in 'XY' for a in 'AF'):
        for side in ['left_products','right_products']:
            x,y = out['A_sum_'+side],out['F_sum_'+side]
            out['F_minus_A_'+side] = y-x if None not in (x,y) else None
        out['F_minus_A_omission'] = sum(members[t,'F']['right_products'] for t in 'XY'
                                         if members[t,'A']['earned_skip'])
        out['F_minus_A_continuing'] = sum(members[t,'F']['right_products']-members[t,'A']['right_products']
                                           for t in 'XY' if not members[t,'A']['earned_skip'])
        overall = out['F_sum_core_products']-out['A_sum_core_products']
        if overall != out['F_minus_A_left_products'] + out['F_minus_A_omission'] + out['F_minus_A_continuing']:
            raise ValueError('cost decomposition')
        out['F_minus_A_total'] = overall
    a,f = out['A_order'],out['F_order']
    out['order'] = 'censored' if 'censored' in [a,f] else a if a==f else 'discordant'
    out['contrary'] = 'reverse' in [a,f]
    out['stream_level_mismatch'] = (None if out['order']=='censored' else
                                    any(out['A_'+t+'_first'] != out['F_'+t+'_first'] for t in 'XY'))
    out['clean_direction'] = a == f == 'earlier'
    out['solve_contrast'] = out['A_solve_contrast'] and out['F_solve_contrast']
    out['strict_solve_contrast'] = out['solve_contrast'] and out['F_both']
    out['both_0_vs_1'] = out['A_0_vs_1'] and out['F_0_vs_1']
    for ctrl in 'FG':
        match = out['A_both'] and out[ctrl+'_both']
        field_match = match and all(members[t,a]['field_compatible'] for t in 'XY' for a in ('A',ctrl))
        for unit in UNITS:
            x,y = out['A_sum_'+unit],out[ctrl+'_sum_'+unit]
            valid = (match if unit in CLOCKS + STORAGE else field_match) and None not in (x,y)
            out['A_over_'+ctrl+'_'+unit] = ratio(x,y) if valid else None
            out['A_less_than_'+ctrl+'_'+unit] = x < y if valid else None
    return out


def shadow(row,audit,gates):
    # Offline only. A accepts at 0 without evaluating 1. Never fabricate a stage.
    info = {k:row[k] for k in ('slot','i','n','key','tilt','target','arm','complete','first','g0','g1','g2')}
    for j in (0,1):
        observed = [row['g'+str(k)] for k in range(j+1)]
        passes = True if True in observed else False if None not in observed else None
        info['through_'+str(j)] = passes
    levels = {g['level']:g for g in gates}
    for key,before,after in [('early',levels.get(0),levels.get(1)),
                             ('final',audit.get('raw_R_gate'),levels.get(2))]:
        if before and after:
            info[key+'_without'] = before['radius']
            info[key+'_with'] = after['radius']
            info[key+'_enables'] = not before['ok'] and after['ok']
            info[key+'_radius_tighter'] = Q(after['radius']) < Q(before['radius'])
            info[key+'_box_tighter'] = any(Q(x)<Q(u) or Q(v)<Q(y)
                                           for (x,y),(u,v) in zip(before['box'],after['box'],strict=True))
    return info


def ideal_floor(p, labels=range(4)):
    """All delta masses occur at level 0. Half diameter is a lower bound only."""
    return max(max(Q(0), max(Q(box[x][0]) for box in p) -
                          min(Q(box[x][1]) for box in p)) for x in labels)/2


def totals(rows):
    spent = [s for s in rows if s['launched']]
    success = [s for s in spent if s['complete']]
    failed = [s for s in spent if not s['complete']]
    out = dict(scheduled=len(rows), launched=len(spent), verified=len(success),
               requested_coordinates=4*len(rows), verified_coordinates=4*len(success),
               classes=tally(s['classification'] for s in rows), grades=tally(str(s['grade']) for s in success),
               producers=tally(str(s['producer']) for s in success),
               first_verified=tally(str(s['first']) for s in success),
               checked_prefix_first=tally(str(s['first']) for s in spent if s['checked_prefix']),
               right_attempts=sum(s['right_attempt'] is True for s in spent),
               right_dispositions=tally(s['R_disposition'] for s in spent if s['R_disposition']),
               earned_skips=sum(s['earned_skip'] for s in spent),
               before_right_without_answer=[s['slot'] for s in failed if s['arm']=='A' and s['right_attempt'] is False],
               ideal0_necessarily_wide=[s['slot'] for s in spent if s['ideal0_necessarily_wide']])
    for group,sub in [('spent',spent),('successful',success),('failed',failed)]:
        out[group] = {u: add(*(s[u] for s in sub)) for u in UNITS}
        out[group].update({u:add(*(s[u] for s in sub)) for u in DIAGNOSTICS})
        out[group]['core_upper'] = add(*(s['core_upper'] for s in sub))
        out[group]['known_core_subtotal'] = sum((s['known_core_products'] or 0) for s in sub)
        out[group]['core_products_unknown_rows'] = sum(s['core_products'] is None for s in sub)
        for unit in ('peak_rss','hwm_bytes','gap_s','audit_peak_rss','audit_hwm_bytes','audit_gap_s'):
            out[group]['max_'+unit] = max((s[unit] for s in sub if s[unit] is not None),default=None)
    return out


def fixed_diagnostic(data,looks):
    """Measured F trajectories only. Keep failed F tails and missing stages visible."""
    records = []
    eligible = {}
    for i,t in product(KEYS,'XY'):
        s = data[i,t,'F'][0]
        a = data[i,t,'A'][0]
        right = next((c for c in data[i,t,'F'][3] if c['name']=='R'),{})
        paid = s['core_products'] if s['field_compatible'] else None
        left = s['left_products'] if s['checked_prefix'] and not s['discrepancies'] else None
        prior = s['first'] in (0,1)
        observed = {r['count']:r for r in looks if r['slot']==s['slot'] and r['name']=='R' and
                    r['original_pass'] is not None and r['positive_numerator'] and r['replayed']
                    and r['original_prefix_products'] is not None and left is not None}
        success = {m:r for m,r in observed.items() if r['original_pass']}
        first = min(success,default=None)
        price = success[first]['original_prefix_products'] if first is not None else None
        if s['R_certificate'] and s['g2'] is not None and left is not None:
            terminal = observed.get(s['right_observations'])
            if not terminal or terminal['original_pass'] != s['g2'] or (
                    paid is not None and terminal['original_prefix_products']!=paid):
                raise ValueError('missing or inconsistent terminal gate replay '+s['slot'])
        eligible[i,t] = success
        u,n = right.get('U'),right.get('n')
        rec = dict(i=i,n=s['n'],key=s['key'],tilt=s['tilt'],target=t,slot=s['slot'],
                   primary=i in KEYS,complete=s['complete'],first_level=s['first'],
                   A_paid=a['core_products'] if a['field_compatible'] else None,F_paid=paid,F_left=left,
                   F_R_burn=4*n*u if u is not None and n is not None else None,
                   F_R_rate=right.get('per_snapshot_core'),F_R_M=s['right_observations'],
                   F_first_level_price=left if prior else paid if s['first']==2 else None,
                   F_observed_valid_counts=sorted(observed), F_passing_counts=sorted(success),
                   F_first_R_count=first,F_first_R_price=price,
                   F_first_prefix_count=0 if prior else first,
                   F_first_prefix_price=left if prior else price)
        records.append(rec)
    common = sorted(set.intersection(*(set(eligible[i,t]) for i in KEYS for t in 'XY')))
    count = common[0] if common else None
    for rec in records:
        if rec['primary']:
            rec['common_count'] = count
            rec['F_common_price'] = (eligible[rec['i'],rec['target']][count]['original_prefix_products']
                                     if count is not None else None)
    def summarize(indices):
        group = [r for r in records if r['i'] in indices]
        d = {k:add(*(r[k] for r in group)) for k in (
            'A_paid','F_paid','F_left','F_R_burn','F_first_level_price','F_first_R_price',
            'F_first_prefix_price','F_common_price')}
        for k in ['F_paid','F_first_level_price','F_first_R_price','F_first_prefix_price','F_common_price']:
            d['A_over_'+k] = ratio(d['A_paid'],d[k])
        d['F_common_at_most_A'] = (d['F_common_price']<=d['A_paid']
                                    if None not in (d['A_paid'],d['F_common_price']) else None)
        return d
    return records, dict(common_passing_counts=common,first_common=count,
                         primary=summarize(KEYS),key0=summarize([0]),key1=summarize([1]))


def same_question(x,y):
    return all(x[f]==y[f] for f in ('key','target','site','query_sha256','map_sha256','model_sha256'))


def comparison(x,y):
    assert same_question(x,y)
    both=x['complete'] and y['complete']
    comparable=both and x['field_compatible'] and y['field_compatible']
    outcome=('unpaired' if not (x['launched'] and y['launched']) else
             'both' if both else 'gain' if x['complete'] else 'loss' if y['complete'] else 'neither')
    r=dict(key=x['key'],target=x['target'],contrast=x['arm']+y['arm'],slot=x['slot'],
           reference=y['slot'],outcome=outcome,assessed=x['assessed'] and y['assessed'],
           grade=x['grade'],reference_grade=y['grade'],weaker=both and GRADES[x['grade']]<GRADES[y['grade']],
           field_match=comparable)
    for u in UNITS+['left_products','right_products','burn_products']:
        ok=both and (u in CLOCKS+STORAGE or comparable) and None not in (x[u],y[u])
        r['observed_'+u]=x[u]
        r['reference_'+u]=y[u]
        r['matched_ratio_'+u]=ratio(x[u],y[u]) if ok else None
        r['saving_'+u]=y[u]-x[u] if ok else None
    if comparable and 'G' not in r['contrast']:
        assert r['saving_core_products']==r['saving_left_products']+r['saving_right_products']
        # Changes in paid burn can include an entire unopened handle.
        r['count_delta']=[b-a for a,b in zip(x['counts'],y['counts'],strict=True)]
        r['count_product_delta']=[a*b for a,b in zip(r['count_delta'],oracle.RATES,strict=True)]
        assert r['saving_core_products']==r['saving_burn_products']+sum(r['count_product_delta'])
    return r


def compare_set(rows,scope):
    counts=tally(x['outcome'] for x in rows)
    assessed=all(x['assessed'] for x in rows)
    weaker=sum(x['weaker'] for x in rows)
    r=dict(contrast=rows[0]['contrast'],scope=scope,scheduled=len(rows),outcomes=counts,
           assessed=assessed,weaker=weaker,coverage_preserved=assessed and not weaker and not counts.get('loss'))
    for unit in UNITS+['left_products','right_products','burn_products']:
        valid=[x for x in rows if x['saving_'+unit] is not None]
        chosen=[x['slot'] for x in valid]
        a,b=[sum(x[k+unit] for x in valid) for k in ('observed_','reference_')]
        r['matched_'+unit]=len(valid)
        r['sum_'+unit]=a if valid else None
        r['ref_sum_'+unit]=b if valid else None
        r['ratio_'+unit]=ratio(a,b)
        r['saving_'+unit]=b-a if valid else None
        if unit=='core_products':
            r['slots']=chosen
            r['field_outcome']=('incomplete' if len(valid)!=len(rows) else 'weaker' if weaker else
                               'tie' if a==b else 'loss' if a>b else 'win')
        if unit in ('cold_plus_audit_s','core_products','cpu_s','total_cpu_with_monitors_s'):
            paid=[x for x in rows if x['outcome']!='unpaired']
            for prefix in ('observed_','reference_'):
                r[prefix+'spent_paired_launches_'+unit]=add(*(x[prefix+unit] for x in paid)) if paid else None
    return r


def actions_table(meta,actions):
    for i,a in enumerate(actions):
        forecasts=a.get('forecasts',[])
        chosen=next((f for f in forecasts if f['action']==a.get('chosen')),None)
        row=dict(**meta,step=i+1)
        for k in ('counts','allowed','chosen','before','after','delta','products','ties'):
            row[k]=a.get(k)
        row['forecast_count']=len(forecasts)
        row['scores']=[(f['action'],f['products'],f['radius'],f['score']) for f in forecasts]
        if chosen:
            row['forecast_delta']=Q(a['before'])-Q(chosen['radius'])
            if a.get('delta') is not None:
                row['error_realized_minus_forecast']=Q(a['delta'])-row['forecast_delta']
        yield row


def gate_rows(meta,s,audit,gates,sub):
    for i,g in enumerate(gates):
        counts=g.get('counts')
        if counts is None and meta['arm'] in 'AF':
            byname={c['name']:c for c in sub}
            counts=[byname.get(k,{}).get('observations') for k in oracle.NAMES]
            if g['level']<2:
                counts[-1]=0
        d=dict(**meta,decision=i,online=not(meta['arm']=='F' and g['level']<2),
               counts=counts,radius_decimal=float(Q(g['radius'])),complete=s['complete'])
        d.update(g)
        d.setdefault('p',audit.get('p'))
        yield d


def right_looks(meta,s,audit,sub):
    right=next((r for r in sub if r['name']=='R'),{})
    if not s['checked_prefix'] or not right:
        return
    for x in audit.get('right_gates',[]):
        assert x['count'] in {l['count'] for l in audit['looks']['R']
                              if l['positive_numerator'] and l['replayed']}
        price=4*right['n']*right['U']+right['per_snapshot_core']*x['count']
        yield dict(**meta,name='R',count=x['count'],original_pass=x['ok'],original_radius=x['radius'],
                   positive_numerator=True,replayed=True,original_prefix_products=add(s['left_products'],price))


def run(root,dest):
    if not __debug__:
        raise ValueError('assertions required')
    root=Path(root)
    dest=Path(dest)
    dest.mkdir(parents=True,exist_ok=True)
    assert get(root/'schedule.json')==schedule()
    seal=get(root/'sealed.json')
    assert seal and (seal['n']==24 or seal['problem']), 'seal before analysis'
    for folder in ('slots','launch'):
        here=root/folder
        assert seal[folder]=={str(p.relative_to(here)):digest(p) for p in here.rglob('*') if p.is_file()}
    data={}
    prefixes={}
    outputs={name:[] for name in ('ledger','pairs','gates','matches','comparisons','trajectories',
             'shadow','F_fixed','F_right','F_replay','F_states','F_orders','F_choices','F_alternatives','policies')}
    live={}
    for meta in schedule():
        i,t,a=meta['key'],meta['target'],meta['arm']
        info=slot(root,meta)
        data[i,t,a]=info
        s,audit,gates,sub,mapping=info
        outputs['ledger'].append(s)
        outputs['gates'].extend(gate_rows(meta,s,audit,gates,sub))
        if s['field_compatible']:
            # Reprice verified answers directly from the audited field proofs.
            stats=[f['field_stats'] for f in audit['fields']]
            checked_cost=sum(4*f['n']*v['updates']+(4*f['n']**2+16*len(v['looks'][-1]['sites'])*f['n'])*v['observations']
                             for f,v in zip(audit['fields'],stats,strict=True))
            assert s['core_products']==checked_cost
        if a in 'AF':
            outputs['shadow'].append(shadow(s,audit,gates))
        if a=='F':
            outputs['F_right'].extend(right_looks(meta,s,audit,sub))
            prefixes[i,t]=(oracle.Prefix(root/'slots'/s['slot'],audit)
                           if s['checked_prefix'] and audit.get('cut') and not s['discrepancies'] else None)
        if a in 'HCP':
            d=root/'slots'/s['slot']
            evidence=get(d/'answer.json') or get(d/'prefix.json') or {}
            acts=evidence.get('actions',[]) if s['checked_prefix'] else []
            live[i,t,a]=[r for r in acts if r.get('chosen') is not None]
            outputs['trajectories'].extend(actions_table(meta,acts))
            outputs['policies'].append(dict(**meta,complete=s['complete'],priority=s['priority'],
                path=s['path'],allocations=[v.get('counts') for v in gates],stop=s['counts'],
                gate_radii=[v['radius'] for v in gates],W=s['core_products']))
    fixed,fixed_totals=fixed_diagnostic(data,outputs['F_right'])
    outputs['F_fixed']=fixed
    oracle_results=[]
    for i in KEYS:
        paired=pair(i,data)
        for a in 'HCP':
            paired[a+'_different_choice']=oracle.common_choice(live[i,'X',a],live[i,'Y',a])
            paired[a+'_different_stop']=(data[i,'X',a][0]['counts']!=data[i,'Y',a][0]['counts']
                                         if paired[a+'_both'] else None)
        priorities=[data[i,t,a][0]['priority'] for t,a in product('XY','HCP')
                    if data[i,t,a][0]['complete']]
        assert not priorities or all(p==priorities[0] for p in priorities)
        outputs['pairs'].append(paired)
        result,paths,states,orders=oracle.challenge(i,[prefixes[i,t] for t in 'XY'])
        if priorities:
            for t in 'XY':
                prior=result['inventory'][t]['priority']
                assert prior is None or prior==priorities[0]
        oracle_results.append(result)
        outputs['F_replay'].extend(paths)
        outputs['F_states'].extend(states)
        outputs['F_orders'].extend(orders)
        outputs['F_alternatives'].extend(oracle.alternatives(result,paths,states))
        for path in paths:
            outputs['F_choices'].extend(actions_table(
                {k:path[k] for k in ('key','target','mode')},path.get('actions',[])))
    per_key={}
    for contrast in COMPARISONS:
        a,b=contrast
        rows=[comparison(data[i,t,a][0],data[i,t,b][0]) for i,t in product(KEYS,'XY')]
        outputs['matches'].extend(rows)
        grouped=[]
        for key in KEYS:
            grouped.append(compare_set([x for x in rows if x['key']==key],f'key {key}'))
        per_key[contrast]=[r['field_outcome'] for r in grouped]
        for t in 'XY':
            grouped.append(compare_set([x for x in rows if x['target']==t],f'target {t}'))
        grouped.append(compare_set(rows,'all'))
        outputs['comparisons'].extend(grouped)
    ledger=outputs['ledger']
    assert [x['slot'] for x in ledger if x['launched']]==[r['slot'] for r in schedule()[:seal['n']]]
    contrasts=[x['strict_solve_contrast'] for x in outputs['pairs']]
    choices=[x['P_different_choice'] for x in outputs['pairs']]
    challenge_pass=[r['P']['vs_common'] is not None and r['P']['vs_common']<0
                    and all(data[i,t,'F'][0]['complete'] for t in 'XY')
                    for i,r in enumerate(oracle_results)]
    operational=per_key['PC']==['win','win']
    repaid=per_key['AF']==['win','win']
    summary=dict(launches=sum(s['launched'] for s in ledger),
                 answers=sum(s['complete'] for s in ledger),coordinates=sum(s['verified_coordinates'] for s in ledger),
                 unverified_releases=[s['slot'] for s in ledger if s['unverified_release']],
                 unlaunched=[s['slot'] for s in ledger if not s['launched']],
                 arms={a:totals([s for s in ledger if s['arm']==a]) for a in ARMS},
                 per_key_field_comparisons=per_key,replication=dict(contrast=contrasts,
                 strictly_cheaper_both=repaid,positive=repaid and all(contrasts),fixed=fixed_totals),
                 primary=dict(operational_win=operational,first_different_live_choices=choices,
                 beats_best_common_on_F=challenge_pass,
                 stronger_claim=bool(operational and all(choices) and all(challenge_pass))),
                 hindsight=oracle_results)
    # Recompute the two prospective economic tests without the generic summary
    # or paired ratios. Missing, disputed or weaker rows can never qualify.
    for a,b in ['PC','AF']:
        for i in KEYS:
            valid=all(data[i,t,arm][0]['field_compatible'] for t,arm in product('XY',(a,b)))
            if valid:
                delta=sum(data[i,t,a][0]['core_products']-data[i,t,b][0]['core_products'] for t in 'XY')
                weaker=any(GRADES[data[i,t,a][0]['grade']]<GRADES[data[i,t,b][0]['grade']] for t in 'XY')
                label='weaker' if weaker else 'win' if delta<0 else 'loss' if delta>0 else 'tie'
            else:
                label='incomplete'
            assert per_key[a+b][i]==label
    for name,rows in outputs.items():
        writecsv(dest/(name+'.csv'),rows)
    (dest/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True,
                                                default=str,allow_nan=False)+'\n')
    return summary


if __name__=='__main__':
    result=run(Path(sys.argv[1]),Path(sys.argv[2]))
    print(json.dumps({k:r for k,r in result.items() if k not in ('arms','replication')},default=str))
