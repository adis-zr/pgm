"""Offline DENSE-QUERY-2 scoring from acquired receipts after independent verification.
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


def schedule():
    # Independent reconstruction. Reject a swapped arm, target or tilt.
    rows = []
    for i, (n, key, tilt) in enumerate(product([64, 128], [0, 1], [-1, 1])):
        for j, target in enumerate('XY' if i % 2 == 0 else 'YX'):
            for arm in ['GFA', 'FAG', 'AGF', 'GAF', 'AFG', 'FGA'][(2*i+j) % 6]:
                rows.append(dict(slot=f'{len(rows):02}', i=i, n=n, key=key,
                                 tilt=tilt, target=target, arm=arm))
    return rows


def within(m, limit):
    return (m.get('ok') is True and m.get('exit') == 0
            and m.get('cold_s', float('inf')) <= limit
            and max(m.get('peak_rss') or 0, m.get('hwm_bytes') or 0) <= CAP)


def reason_label(launched, valid_input, answer, run, audit_run, audit, complete, full):
    if not launched:
        return 'unlaunched'
    if not valid_input:
        return 'input mismatch'
    if complete:
        return 'verified'
    if max(run.get('peak_rss') or 0, run.get('hwm_bytes') or 0) > CAP or 'mem' in str(run.get('violation')).lower():
        return 'memory'
    if (run.get('cold_s') or 0) > 19.5 or any(s in str(run.get('violation')).lower() for s in ('time', 'deadline', 'watchdog')):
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
    launched = bool((d/'start.json').exists() or run or audit_run or answer or cost)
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
    internal_ok = (a != 'G' or (public.get('hard_deadline_respected') is True
                                and public.get('wall_s', float('inf')) <= 19.5))
    timely = bool(publication.get('timely') is True
                  and run.get('start') is not None and publication.get('cutoff') == run['start']+19.5
                  and run['start'] <= publication.get('visible',float('inf')) <= publication['cutoff'])
    complete = bool(replay and full and run_ok and internal_ok and timely and isolation.get('isolated') is True
                    and audit.get('complete') is True and answer.get('outcome') == 'COMPLETE')
    label = reason_label(launched, same_input, answer, run, audit_run, audit, complete, full)
    gates = (audit.get('gates') or []) if replay else []
    suff = [g['level'] for g in gates if g['ok']]
    first = min(suff, default=None)
    if replay and a != 'G' and first != audit.get('first'):
        raise ValueError(('gate replay mismatch', row))
    if complete and a != 'G':
        expected_last = first if a == 'A' else 2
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
    r_ok = bool(replay and audit.get('b') and len(audit['b'])==4)
    s['R_certificate'] = r_ok if right_attempt else None
    s['R_disposition'] = (None if not right_attempt else 'no verified R certificate' if not r_ok else
                          'wide original gate' if s['g2'] is False else 'original verified' if complete
                          else 'certificate without original credit')
    if complete and a != 'G' and (not r_ok if right_attempt else not s['earned_skip']):
        raise ValueError(('R policy or certificate',row))
    s['ideal0_floor'] = str(ideal_floor(audit['p'])) if gates else None
    s['ideal0_floor_decimal'] = float(Q(s['ideal0_floor'])) if gates else None
    s['ideal0_necessarily_wide'] = Q(s['ideal0_floor']) > THRESHOLD/2 if gates else None
    s['left_observations'] = add(*(byname.get(name,{}).get('observations') for name in LEFT))
    s['right_observations'] = byname.get('R',{}).get('observations')
    if complete and a != 'G' and core is not None and left is not None and s['right_products'] is not None:
        if core != left + s['right_products']:
            s['discrepancies'] = (s['discrepancies'] or [])+['counter mismatch']
    if s['discrepancies'] or core is None or (a != 'G' and (left is None or s['right_products'] is None)):
        # No paired work credit for a disputed accounting row.
        s['field_compatible'] = False
    return s, audit, gates, calls, mapping


def gate_labels(row, audit, gates, mapping):
    # Fractions in checker's probability units. Display-only floats get suffix _decimal.
    for g in gates:
        for x in range(4):
            label = generator_label(row, mapping, x)
            rec = dict(**row, level=g['level'], qualifies=g['ok'], public_label=x, generator_label=label,
                       radius=g['radius'], slack=g['slack'], point=g['point'][x], impact=g['impact'][x])
            rec.update(spread=g['spread'][x], tv=g.get('tv'), online=row['arm']=='A' or g['level']==2,
                       ideal0_label_floor=ideal_floor(audit['p'],[x]))
            rec['ideal0_label_floor_decimal'] = float(rec['ideal0_label_floor'])
            for j in range(4):
                rec[f'column{j}_B_label'] = audit['cut']['classes'][j][0]
                for key,bounds in [('a',audit['a'][j]),('r',g['r'][j]),('t',g['t'][j]),
                                   ('h',g['h'][j]),('p',audit['p'][j][x])]:
                    rec[f'{key}{j}_lo'],rec[f'{key}{j}_hi'] = bounds
            rec['final_lo'],rec['final_hi'] = g['box'][x]
            for key in ('radius','slack','point','impact','final_lo','final_hi','spread'):
                rec[key+'_decimal'] = float(Q(rec[key]))
            yield rec


def generator_label(row, mapping, public_label):
    q = mapping['sites'].index(mapping['roles'][row['target']])
    return mapping['labels'][q].index(public_label)


def order(x, y):
    if x is None or y is None:
        return 'censored'
    return 'earlier' if x<y else 'tie' if x==y else 'reverse'


def pair(i, data):
    members = {(t,a):data[i,t,a][0] for t in 'XY' for a in 'AFG'}
    s = members['X','A']
    out = dict(i=i, n=s['n'], key=s['key'], tilt=s['tilt'], primary=i in (5,7))
    for a in 'AFG':
        for t in 'XY':
            k = a+'_'+t+'_'
            for name in ('slot','complete','classification','grade','first','last','right_attempt',
                         'left_products','right_products','core_products','cold_s','cpu_s','audit_s'):
                out[k+name] = members[t,a][name]
        matched = all(members[t,a]['complete'] for t in 'XY')
        out[a+'_both'] = matched
        for unit in UNITS:
            out[a+'_sum_'+unit] = add(*(members[t,a][unit] for t in 'XY')) if matched else None
        if a != 'G':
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


def match(a,b):
    both = a['complete'] and b['complete']
    outcome = 'both' if both else 'gain' if a['complete'] else 'loss' if b['complete'] else 'neither'
    if not (a['launched'] and b['launched']):
        outcome = 'unpaired'
    m = dict(i=a['i'],n=a['n'],key=a['key'],tilt=a['tilt'],target=a['target'],control=b['arm'],
             A_slot=a['slot'],control_slot=b['slot'],outcome=outcome,
             A_reason=a['reason'],control_reason=b['reason'],
             A_grade=a['grade'],control_grade=b['grade'],grade_change=(a['grade']!=b['grade']) if both else None)
    for unit in UNITS:
        valid = both and (unit in CLOCKS + STORAGE or (a['field_compatible'] and b['field_compatible']))
        m['A_'+unit] = a[unit]
        m['control_'+unit] = b[unit]
        m['A_over_control_'+unit] = ratio(a[unit],b[unit]) if valid else None
        m['control_minus_A_'+unit] = b[unit]-a[unit] if valid and None not in (a[unit],b[unit]) else None
    return m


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


def read_tilt(path, site):
    """Verify all tokens outside the unary, preserving anonymous IDs and axes."""
    tokens = path.read_text().split()
    n = int(tokens[1])
    if tokens[0]!='MARKOV' or tokens[2:2+n]!=['4']*n:
        raise ValueError('source header')
    i = 3+n
    scopes = []
    for _ in range(int(tokens[i-1])):
        end = i+1+int(tokens[i])
        scopes.append(tokens[i+1:end])
        i = end
    unary = None
    for scope in scopes:
        size = int(tokens[i])
        i += 1
        if scope == [str(site)]:
            if unary is not None or size!=4:
                raise ValueError('B unary')
            unary = list(map(Q,tokens[i:i+4]))
            tokens[i:i+4] = ['B']*4
        i += size
    if i!=len(tokens) or unary is None:
        raise ValueError('missing unary or trailing data')
    return tokens,unary


def vertices(box):
    endpoints = [tuple(map(Q,x)) for x in box]
    candidates = set()
    for free in range(4):
        for triple in product(*(b for i,b in enumerate(endpoints) if i!=free)):
            v = 1-sum(triple)
            if endpoints[free][0] <= v <= endpoints[free][1]:
                candidates.add(triple[:free]+(v,)+triple[free:])
    if not candidates:
        raise ValueError('empty probability simplex')
    return sorted(candidates)


def bounds(values):
    x = list(values)
    if not x:
        raise ValueError('no positive group mass possible')
    return min(x),max(x)


def intersect(x,y):
    l,h = max(x[0],y[0]),min(x[1],y[1])
    if l>h:
        raise ValueError('inconsistent paired tilt intervals')
    return l,h


def H(v,s):
    return v*s / (1-v+v*s)


def paired_bounds(ap, tplus, tminus, C, Hgroup):
    """Use only plus left data. Signed tilts use common conditional cut weights."""
    vp,vm = vertices(tplus),vertices(tminus)
    def mass(t,group):
        return sum(t[j] for j in group)
    def conditional(v,group):
        return bounds(t[group[0]]/mass(t,group) for t in v if mass(t,group)>0)
    def shared(group):
        return intersect(conditional(vp,group),conditional(vm,group))
    qc,qh = shared(C),shared(Hgroup)
    plus_mass,minus_mass = (bounds(mass(t,C) for t in v) for v in (vp,vm))
    T = intersect(minus_mass,tuple(H(v,Q(1,49)) for v in plus_mass))
    a = vertices(ap['a'])
    rr = [[Q(num) for num in x] for x in ap['ratios']]
    p = [[tuple(map(Q,v)) for v in box] for box in ap['p']]
    def r(point):
        return [sum(point[i]*row[i] for i in range(4)) for row in rr]
    rv = [r(point) for point in a]
    def R(val,q,group):
        return q*val[group[0]] + (1-q)*val[group[1]]
    def P(val,q,group,x,side):
        return (q*val[group[0]]*p[group[0]][x][side] +
                (1-q)*val[group[1]]*p[group[1]][x][side])/R(val,q,group)
    def response(group,qs,x):
        return tuple(op(P(val,q,group,x,side) for val,q in product(rv,qs))
                     for side,op in enumerate([min,max]))
    rc,rh = (bounds(R(v,q,g) for v,q in product(rv,qs))
             for g,qs in [(C,qc),(Hgroup,qh)])
    rho = bounds(R(v,c,C)/R(v,h,Hgroup) for v,c,h in product(rv,qc,qh))
    z = tuple(H(v,s) for v,s in zip(T,rho,strict=True))
    candidates = list(z)
    if z[0] <= Q(1,8) <= z[1]:
        candidates.append(Q(1,8))
    dl,dh = bounds(H(v,49)-v for v in candidates)
    stats = dict(C_columns=C,H_columns=Hgroup, q_C_first=qc, q_H_first=qh,
                 q_C_second=(1-qc[1],1-qc[0]),q_H_second=(1-qh[1],1-qh[0]),
                 minus_C=minus_mass,plus_C=plus_mass,T=T,R_C=rc,R_H=rh,R_ratio=rho,z0=z,
                 full_mass_shift=(dl,dh),mass_shift_lo_decimal=float(dl),mass_shift_hi_decimal=float(dh),
                 a_vertices=len(a),t_plus_vertices=len(vp),t_minus_vertices=len(vm))
    rows = []
    for x in range(4):
        pc,ph = response(C,qc,x),response(Hgroup,qh,x)
        separation = max(Q(0),pc[0]-ph[1],ph[0]-pc[1]),max(pc[1]-ph[0],ph[1]-pc[0])
        lo,hi = separation[0]*dl,separation[1]*dh
        if not 0 <= lo <= hi <= 1:
            raise ValueError('invalid sensitivity bound')
        rows.append(dict(public_label=x,P_C=pc,P_H=ph,abs_separation=separation,
                         shift_lo=lo,shift_hi=hi,shift_lo_decimal=float(lo),shift_hi_decimal=float(hi),
                         comparison=classify(lo,hi)))
    return stats,rows


def classify(lo,hi):
    return ('above 2eps' if lo > THRESHOLD else
            'at most 2eps' if hi <= THRESHOLD else 'inconclusive')


def sensitivity(root,i,target,data):
    plus,ap,gp,_,mp = data[i,target,'F']
    minus,am,gm,_,mm = data[i-1,target,'F']
    header = dict(n=plus['n'], key=plus['key'], target=target, plus_slot=plus['slot'],
                  minus_slot=minus['slot'])
    unavailable = dict(**header, comparison='unavailable')
    if not (gp and gm and plus['R_certificate'] and minus['R_certificate'] and
            gp[-1]['level']==gm[-1]['level']==2):
        return unavailable,[dict(**unavailable,public_label=x) for x in range(4)]
    if not (mp==mm and plus['site']==minus['site'] and plus['left_sha256'] and
            plus['left_sha256']==minus['left_sha256'] and plus['query_sha256']==minus['query_sha256']
            and plus['map_sha256']==minus['map_sha256'] and ap['cut']==am['cut']
            and ap['cut']['B']==mp['roles']['B']):
        raise ValueError('different laws or coordinate bindings')
    kp,u = read_tilt(root/'slots'/plus['slot']/'model.uai',ap['cut']['B'])
    km,v = read_tilt(root/'slots'/minus['slot']/'model.uai',ap['cut']['B'])
    classes = [j for j, in ap['cut']['classes']]
    if kp!=km or sorted(classes)!=list(range(4)):
        raise ValueError('changed factors outside B or missing column')
    mult = [u[j]/v[j] for j in classes]
    C,Hgroup = ([j for j,m in enumerate(mult) if m==s] for s in (7,Q(1,7)))
    if len(C)!=2 or len(Hgroup)!=2:
        raise ValueError('wrong unary odds')
    stats,rows = paired_bounds(ap,gp[-1]['t'],gm[-1]['t'],C,Hgroup)
    for x,row in enumerate(rows):
        row.update(**header,generator_label=generator_label(plus,mp,x))
    lo,hi = (max(row['shift_'+side] for row in rows) for side in ('lo','hi'))
    return dict(**header,**stats,comparison=classify(lo,hi),right_both=True,
                site=plus['site'],B_labels=classes,unary_multipliers=mult,risk_upper='1/500000',
                upper_at_most_2eps=hi<=THRESHOLD,above_2eps_labels=sum(r['shift_lo']>THRESHOLD for r in rows),
                linf_lo=lo,linf_hi=hi,linf_lo_decimal=float(lo),linf_hi_decimal=float(hi)),rows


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


def matched_summary(rows):
    both = [s for s in rows if s['outcome']=='both']
    out = dict(inventory=tally(s['outcome'] for s in rows),
               grade_changes=sum(s['grade_change'] is True for s in rows),
               gain_slots=[s['A_slot'] for s in rows if s['outcome']=='gain'],
               loss_slots=[s['A_slot'] for s in rows if s['outcome']=='loss'])
    for unit in UNITS:
        comparable = [s for s in both if s['control_minus_A_'+unit] is not None]
        a,b = [sum(s[name+unit] for s in comparable) for name in ('A_','control_')]
        out[unit] = dict(comparable=len(comparable), A=a,control=b,A_over_control=ratio(a,b))
    return out


def shadow_summary(rows):
    out = {}
    for k in ('g0','g1','through_0','through_1'):
        out[k] = dict(qualified=sum(s[k] is True for s in rows),
                      unobserved=sum(s[k] is None for s in rows),
                      rejects=sum(s[k] is False for s in rows),
                      would_miss_completed=[s['slot'] for s in rows if s['complete'] and s[k] is False],
                      unknown_on_completed=[s['slot'] for s in rows if s['complete'] and s[k] is None],
                      covers_all_completions=(all(s[k] is True for s in rows if s['complete'])
                                              if any(s['complete'] for s in rows) else None))
    for stage in ('early','final'):
        for metric in ('enables','radius_tighter','box_tighter'):
            name = stage+'_'+metric
            out[name] = dict(observed=sum(s.get(name) is not None for s in rows),
                             count=sum(s.get(name) is True for s in rows))
    return out


def verdict(ledger,pairs,matches,shadow_rows,sens):
    primary = [p for p in pairs if p['primary']]
    if len(primary)!=2 or [p['i'] for p in primary] != [5,7]:
        raise ValueError('primary inventory')
    strict = all(p['strict_solve_contrast'] for p in primary)
    contrast = all(p['solve_contrast'] for p in primary)
    rule = lambda k: all(p[k] is True for p in primary)
    result = dict(
        launched=sum(s['launched'] for s in ledger),
        discrepant_cost_slots=[s['slot'] for s in ledger if s['discrepancies']],
        arms={a:totals([s for s in ledger if s['arm']==a]) for a in 'GFA'},
        by_n={str(n):{a:totals([s for s in ledger if s['arm']==a and s['n']==n])
                       for a in 'GFA'} for n in (64,128)},
        orders=tally(p['order'] for p in pairs), A_order=tally(p['A_order'] for p in pairs),
        F_order=tally(p['F_order'] for p in pairs),
        counts={k:sum(p[k] is True for p in pairs) for k in
                ['clean_direction','solve_contrast','both_0_vs_1','strict_solve_contrast',
                 'contrary','stream_level_mismatch']},
        contrary_blocks=[p['i'] for p in pairs if p['contrary']],
        primary=dict(blocks=[5,7], all_A=rule('A_both'),all_F=rule('F_both'),
                     clean_direction=rule('clean_direction'),solve_contrast=contrast,
                     strict_solve_contrast=strict,both_0_vs_1=rule('both_0_vs_1'),
                     core_gate=rule('A_less_than_F_core_products'),
                     cold_gate=rule('A_less_than_F_cold_s'),cpu_gate=rule('A_less_than_F_cpu_s'),
                     audit_gate=rule('A_less_than_F_audit_s'),
                     combined_gate=rule('A_less_than_F_cold_plus_audit_s')),
        matched={},shadow={},sensitivity={})
    for name,indices in [('panel',range(8)),('primary',[5,7]),('challenge',[0,1,2,3,4,6])]:
        result['matched'][name] = {a:matched_summary([m for m in matches if m['control']==a and m['i'] in indices])
                                   for a in 'FG'}
        result['shadow'][name] = {a:shadow_summary([s for s in shadow_rows if s['arm']==a and s['i'] in indices])
                                  for a in 'AF'}
        result['by_target_'+name] = {t:{
            'arm':{a:totals([s for s in ledger if s['target']==t and s['arm']==a and s['i'] in indices])
                   for a in 'GFA'},
            'matched':{a:matched_summary([m for m in matches if m['control']==a and
                                          m['target']==t and m['i'] in indices]) for a in 'FG'}}
            for t in 'XY'}
    aligned = [s for s in sens if 'linf_lo' in s]
    result['sensitivity'] = dict(
        counts={t:tally(s['comparison'] for s in sens if s['target']==t) for t in 'XY'},
        solved_both=sum(s['right_both'] for s in aligned),
        upper_at_most_2eps=sum(s['upper_at_most_2eps'] for s in aligned),
        risk_union_upper=str(Q(16,10**6)),
        Y_strictly_larger=[dict(n=x['n'],key=x['key']) for x in aligned for y in aligned
                           if x['target']=='X' and y['target']=='Y' and x['n']==y['n']
                           and x['key']==y['key'] and x['linf_hi'] < y['linf_lo']])
    return result


def reached_looks(row,s,audit,sub):
    """Only actual observations. Never convert the price ladder into observed looks."""
    original = {g['count']:g for g in audit.get('right_gates',[]) if g.get('gate') is not None}
    byname = audit.get('looks') or {}
    for part in sub:
        name = part['name']
        seen = byname.get(name,[])
        if not seen:
            field = next((x for x in audit.get('fields',[]) if x.get('kind')==name),{})
            seen = (field.get('field_stats') or {}).get('looks') or []
        if not seen:
            # Only retained scalar history, e.g. public arm G. Exclude unreached forecasts.
            seen = [dict(count=v['M'],radius_ticks=v['reported_radius_ticks'],
                         positive_numerator=v['positive_numerator'],replayed=False,
                         reason='scalar history only') for v in part.get('looks',[])
                    if v.get('reported_radius_ticks') is not None]
        prev = 0
        for j,look in enumerate(seen):
            count = look['count']
            price = None
            if part.get('U') is not None and part.get('n') is not None:
                rate = 36*part['n']**2 + 16*part['n']*part['k']
                price = 4*part['n']*part['U'] + rate*count
                if price is not None and part.get('core_products') is not None and price>part['core_products']:
                    raise ValueError('look costs exceed paid products')
            g = original.get(count) if name=='R' and s['checked_prefix'] else None
            rec = dict(**row,name=name,look=j+1,count=count,call_prefix_products=price,
                       additional_products=price-prev if price is not None and prev is not None else None,
                       subcall_status=part['status'],receipt_checked=s['checked_prefix'],
                       original_radius=g['radius'] if g else None,
                       original_radius_decimal=float(Q(g['radius'])) if g else None,
                       original_pass=g['ok'] if g else None,
                       original_box=g['gate']['box'] if g else None,
                       original_point=g['gate']['point'] if g else None,
                       original_prefix_products=add(s['left_products'],price) if g else None)
            for k in ('ticks_sha256','positive_numerator','replayed','reason','passes',
                      'radius_ticks','radius','sites','boxes'):
                rec[k] = look.get(k)
            rec['radius_decimal'] = float(Q(rec['radius'])) if rec['radius'] is not None else None
            yield rec
            prev = price


def fixed_diagnostic(data,looks):
    """Measured F trajectories only. Keep failed F tails and missing stages visible."""
    records = []
    eligible = {}
    for i,t in product(range(8),'XY'):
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
                   primary=i in (5,7),complete=s['complete'],first_level=s['first'],
                   A_paid=a['core_products'] if a['field_compatible'] else None,F_paid=paid,F_left=left,
                   F_R_burn=4*n*u if u is not None and n is not None else None,
                   F_R_rate=right.get('per_snapshot_core'),F_R_M=s['right_observations'],
                   F_first_level_price=left if prior else paid if s['first']==2 else None,
                   F_observed_valid_counts=sorted(observed), F_passing_counts=sorted(success),
                   F_first_R_count=first,F_first_R_price=price,
                   F_first_prefix_count=0 if prior else first,
                   F_first_prefix_price=left if prior else price)
        records.append(rec)
    common = sorted(set.intersection(*(set(eligible[i,t]) for i in [5,7] for t in 'XY')))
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
                         primary=summarize([5,7]),key0=summarize([5]),key1=summarize([7]))


def plot(data,path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    from matplotlib.ticker import MaxNLocator
    plt.rcdefaults()
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'text.color':'#142735',
                         'axes.labelcolor':'#142735','xtick.color':'#405968','ytick.color':'#142735'})
    colors = {'G':'#627087','F':'#bf641e','A':'#00786f'}
    fig,axes = plt.subplots(1,2,figsize=(14.8,10.8),dpi=150)
    fig.subplots_adjust(left=.103,right=.98,top=.815,bottom=.112,wspace=.275)
    fig.text(.035,.945,'Paid field sampling work by query',size=23,weight='bold')
    fig.text(.035,.907,'Core binary64 products in billions  ·  One cold request per bar  ·  Independent scales by size',
             size=12,color='#405968')
    legend = [Patch(facecolor=colors[a],label=label) for a,label in zip('GFA',
              ['G   Global','F   Fixed decomposition','A   Adaptive'])]
    legend += [Patch(facecolor='#e8edf0',edgecolor='#9d3941',hatch='///',label='Refused or uncredited')]
    fig.legend(handles=legend,ncol=len(legend),frameon=False,loc='center left',bbox_to_anchor=(.028,.87))
    for n,ax in zip([64,128],axes):
        first = 0 if n==64 else 4
        labels = [(i,t) for i in range(first,first+4) for t in 'XY']
        stars = [data[i,t,a][0] for i,t in labels for a in 'GFA']
        def known(s):
            return s['core_products'] if s['core_products'] is not None else s['known_core_products']
        xmax = max([.1]+[(known(s) or 0)/1e9 for s in stars])
        ax.set_xlim(0,1.31*xmax)
        ax.set_ylim(7.58,-.55)
        ax.set_yticks(range(8),[f"K{(i%4)//2}  {'+' if i%2 else '−'}   {t}" for i,t in labels])
        ax.tick_params(axis='y',length=0,pad=12,labelsize=11)
        ax.tick_params(axis='x',length=0,pad=9)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=6,steps=[1,2,2.5,5,10]))
        ax.set_axisbelow(True)
        ax.grid(axis='x',color='#dee5eb',linewidth=.7)
        ax.set_title(f'{n} variables  /  {n-32} remote',loc='left',weight='bold',size=14,pad=13)
        for spine in ax.spines.values():
            spine.set_visible(False)
        for j,(i,t) in enumerate(labels):
            if i in (5,7):
                ax.axhspan(j-.5,j+.5,facecolor='#e8f5f1',zorder=-2)
            if j in (2,4,6):
                ax.axhline(j-.5,color='#a7b9c3',lw=.9)
            for a,off in zip('GFA',[-.245,0,.245]):
                s = data[i,t,a][0]
                value = known(s)
                length = (value or 0)/1e9
                miss = not s['complete']
                ax.barh(j+off,length,height=.193,color=colors[a],
                        edgecolor='#9d3941' if miss else 'none',
                        hatch='////' if miss else None,lw=.7,zorder=2)
                if not s['launched']:
                    tag='unlaunched'
                elif value is None:
                    tag='unknown'
                else:
                    tag=('≥ ' if s['core_products'] is None else '')+f'{length:.3f}'
                if miss and s['launched']:
                    tag+='  ×'
                ax.text(length+.015*xmax,j+off,tag,va='center',size=8.6,
                        color='#9d3941' if miss else colors[a])
    fig.text(.035,.056,'Rows show disorder key, tilt and target. Shading marks the two primary positive-tilt pairs at 128 sites.',
             size=10.3)
    fig.text(.035,.028,'×  No verified publication     ≥  Known prefix only     Other work, including any global fallback, is itemized separately.',
             size=10.3,color='#405968')
    fig.savefig(path,facecolor='white',metadata={'Software':'DENSE-QUERY-2'})
    plt.close(fig)


def score(root,out):
    planned = schedule()
    if get(root/'schedule.json') != planned:
        raise ValueError('inventory disagrees with preregistration')
    data,ledger,gate_rows,calls,looks,phases = {},[],[],[],[],[]
    for row in planned:
        record = slot(root,row)
        data[row['i'],row['target'],row['arm']] = record
        s,a,g,sub,mapping = record
        ledger.append(s)
        gate_rows.extend(gate_labels(row,a,g,mapping))
        looks.extend(reached_looks(row,s,a,sub))
        cost = get(root/'slots'/row['slot']/'cost.json') or {}
        for phase in cost.get('orchestration',{}).get('phase_clocks',[]):
            phases.append(dict(**row, **phase))
        for part in sub:
            fields = ['status','reason','native_state','U','U_done','per_snapshot_core','margin',
                      'B','ell','eta','branch','additional_to_next_look_if_uninterrupted',
                      'workspace_bytes','retained_estimate_bytes','risk_inputs','absent_pairs','core_lower',
                      'actual_core_products','rejected_words_bounds','measured_s']
            calls.append(dict(**row, name=part['name'], n_field=part.get('n'), k_field=part.get('k'),
                              reported_s=(part.get('measured_s') or {}).get('inclusive'),
                              **{k:part.get(k) for k in fields+COSTS}))
    pairs = [pair(i,data) for i in range(8)]
    matches = [match(data[i,t,'A'][0],data[i,t,b][0]) for i,t,b in product(range(8),'XY','FG')]
    shadow_rows = [shadow(s,a,g) for s,a,g,_,_ in data.values() if s['arm'] in 'AF']
    fixed,common = fixed_diagnostic(data,looks)
    sens,labels = [],[]
    for i,t in product(range(1,8,2),'XY'):
        s,rows = sensitivity(root,i,t,data)
        sens.append(s)
        labels.extend(rows)
    summary = verdict(ledger,pairs,matches,shadow_rows,sens)
    summary['fixed_hindsight'] = common
    summary['sensitivity']['label_counts'] = {t:tally(r['comparison'] for r in labels if r['target']==t)
                                               for t in 'XY'}
    out.mkdir(parents=True,exist_ok=True)
    for dest,rows in [('ledger',ledger),('pairs',pairs),('matches',matches),('gates',gate_rows),
                      ('sensitivity',sens),('sensitivity_labels',labels),('shadow',shadow_rows),
                      ('subcalls',calls),('looks',looks),('fixed',fixed),('phases',phases)]:
        writecsv(out/(dest+'.csv'),rows)
    (out/'summary.json').write_text(json.dumps(summary,sort_keys=True,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    plot(data,out/'work.png')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: score.py EVIDENCE_ROOT NEW_TABLE_DIR')
    score(Path(sys.argv[1]),Path(sys.argv[2]))
