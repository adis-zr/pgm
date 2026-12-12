"""Offline DENSE-QUERY-1 scoring from acquired receipts after independent verification.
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

CAP = 3 * 2**30
THRESHOLD = Q(1, 100)
FIELD = 'joint-field-innovation-v1'
COSTS = 'core_products known_core_products core_upper observations updates words rejected_words refills refill_bytes eigensolves solve_dimension_cubes mpfr100_logs gram_lanes'.split()
CLOCKS = 'cold_s cpu_s audit_s audit_cpu_s cold_plus_audit_s monitor_cpu_s audit_monitor_cpu_s'.split()
DIAGNOSTICS = 'prefix_s coarse_s early_gates_s serialization_s cold_less_screen_and_logs_s'.split()
MONITOR = 'peak_rss gap_s hwm_bytes exit violation'.split()
UNITS = ['core_products', 'words', 'updates', 'observations', 'refills', 'refill_bytes', 'rejected_words',
         'gram_lanes', 'mpfr100_logs', 'eigensolves', 'solve_dimension_cubes'] + CLOCKS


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
            out.writerow({k: json.dumps(v, sort_keys=True, separators=(',', ':'))
                          if isinstance(v, (dict, list)) else v for k, v in row.items()})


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
    grade = audit.get('grade') if complete else None
    producer = audit.get('producer') if complete else None
    calls = cost.get('subcalls') or []
    byname = {c['name']: c for c in calls}
    core = cost.get('core_products')
    R = byname.get('R', {}).get('core_products')
    left = add(*(byname.get(name, {}).get('core_products') for name in ['L0','L1']))
    # Distinguish an actual zero from a failed or missing accounting record.
    right_attempt = a != 'G' and ('R' in byname or 'R' in (answer.get('calls') or {}))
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
             **{k:cost.get(k) for k in DIAGNOSTICS},
             **{k:run.get(k) for k in MONITOR}, **{'audit_'+k:audit_run.get(k) for k in MONITOR},
             **{k:cost.get(k) for k in COSTS})
    for j in range(3):
        g = next((g for g in gates if g['level']==j), None)
        s[f'g{j}'] = g['ok'] if g else None
        s[f'radius{j}'] = float(Q(g['radius'])) if g else None
    if complete and a != 'G' and core is not None and left is not None and s['right_products'] is not None:
        if core != left + s['right_products']:
            s['discrepancies'] = (s['discrepancies'] or [])+['counter mismatch']
    if s['discrepancies']:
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
            for key, bounds in [('r',g['r']), ('t',g['t']), ('h',g['h']), ('p0',audit['p0'][x]),
                                ('p1',audit['p1'][x]), ('spread',g['spread'][x]), ('final',g['box'][x])]:
                rec[key+'_lo'], rec[key+'_hi'] = bounds
            for key in ('radius','slack','point','impact','final_lo','final_hi','spread_lo','spread_hi'):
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
            valid = (match if unit in CLOCKS else field_match) and None not in (x,y)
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
             A_grade=a['grade'],control_grade=b['grade'],grade_change=(a['grade']!=b['grade']) if both else None)
    for unit in UNITS:
        valid = both and (unit in CLOCKS or (a['field_compatible'] and b['field_compatible']))
        m['A_'+unit] = a[unit]
        m['control_'+unit] = b[unit]
        m['A_over_control_'+unit] = ratio(a[unit],b[unit]) if valid else None
        m['control_minus_A_'+unit] = b[unit]-a[unit] if valid and None not in (a[unit],b[unit]) else None
    return m


def shadow(row):
    # Offline only. A accepts at 0 without evaluating 1. Never fabricate a stage.
    info = {k:row[k] for k in ('slot','i','n','key','tilt','target','arm','complete','first','g0','g1','g2')}
    for j in (0,1):
        observed = [row['g'+str(k)] for k in range(j+1)]
        passes = True if True in observed else False if None not in observed else None
        info['through_'+str(j)] = passes
    return info


def h_shift(tplus,tminus,r):
    """Shared-r enclosure of |h(tplus,r) - h(tminus,r)|. All operations exact.
    The derivative in r for fixed x <= y has the sign of a - c*r**2.
    Enclose the possible interior maximum from above by rounding sqrt(a*c) down.
    """
    from math import isqrt
    lo,hi = r
    def delta(x,y,z):
        return abs(x-y)*z/((1-x+x*z)*(1-y+y*z))
    def maximum(x,y):
        a = (1-x)*(1-y)
        b = x*(1-y)+y*(1-x)
        c = x*y
        if a >= c*hi**2:
            return delta(x,y,hi)
        if a <= c*lo**2:
            return delta(x,y,lo)
        lower_sqrt = Q(isqrt(int((a*c) * 2**160)), 2**80)
        return min(Q(1), abs(x-y)/(b+2*lower_sqrt))
    # h increases in t at every admissible r. The order in t need not track tilt.
    x,y = max(tplus[0],tminus[0]),min(tplus[1],tminus[1])
    lower = min(delta(x,y,z) for z in r) if x>y else Q(0)
    upper = max(maximum(tplus[0],tminus[1]),maximum(tplus[1],tminus[0]))
    if not 0 <= lower <= upper <= 1:
        raise ValueError('invalid tilt interval')
    return lower,upper


def sensitivity(i, target, data):
    # i denotes the positive-tilt block. Use its left receipt once, shared across tilts.
    plus,ap,gp,_,mp = data[i,target,'F']
    minus,am,gm,_,mm = data[i-1,target,'F']
    rec = dict(n=plus['n'], key=plus['key'], target=target, plus_slot=plus['slot'],
               minus_slot=minus['slot'], comparison='unavailable')
    if not (gp and gm):
        return rec,[]
    identical = (mp == mm and plus['site'] == minus['site'] and
                 plus['left_sha256'] and plus['left_sha256'] == minus['left_sha256']
                 and plus['map_sha256'] == minus['map_sha256'] and ap.get('cut')
                 and ap['cut'] == am.get('cut'))
    if not identical:
        rec['comparison'] = 'identity mismatch'
        return rec,[]
    p,m = gp[-1],gm[-1]
    right_both = p['level'] == m['level'] == 2
    tp,tm,r = [tuple(map(Q,bounds)) for bounds in (p['t'],m['t'],p['r'])]
    dl,dh = h_shift(tp,tm,r)
    rec.update(right_both=right_both, plus_level=p['level'],minus_level=m['level'],
               site=plus['site'], classes=ap['cut']['classes'], risk_upper='1/500000',
               r_lo=r[0],r_hi=r[1],t_plus_lo=tp[0],t_plus_hi=tp[1],t_minus_lo=tm[0],t_minus_hi=tm[1],
               h_shift_lo=dl,h_shift_hi=dh,h_shift_lo_decimal=float(dl),h_shift_hi_decimal=float(dh))
    rows = []
    for x in range(4):
        left,right = map(Q,p['spread'][x])
        spread_lo,spread_hi = max(0,left,-right),max(abs(left),abs(right))
        lower,upper = dl*spread_lo, dh*spread_hi
        rows.append(dict(n=plus['n'], key=plus['key'], target=target, plus_slot=plus['slot'],
                         minus_slot=minus['slot'], public_label=x,generator_label=generator_label(plus,mp,x),
                         abs_spread_lo=spread_lo,abs_spread_hi=spread_hi,
                         shift_lo=lower,shift_hi=upper,shift_lo_decimal=float(lower),
                         shift_hi_decimal=float(upper),above_2eps=lower > THRESHOLD))
    lo = max(x['shift_lo'] for x in rows)
    hi = max(x['shift_hi'] for x in rows)
    rec.update(comparison='above 2eps' if lo > THRESHOLD else 'inconclusive',
               upper_at_most_2eps=hi <= THRESHOLD,above_2eps_labels=sum(x['above_2eps'] for x in rows),
               linf_lo=lo,linf_hi=hi,linf_lo_decimal=float(lo),linf_hi_decimal=float(hi))
    return rec,rows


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
               right_attempts=sum(s['right_attempt'] is True for s in spent))
    for group,sub in [('spent',spent),('successful',success),('failed',failed)]:
        out[group] = {u: add(*(s[u] for s in sub)) for u in UNITS}
        out[group].update({u:add(*(s[u] for s in sub)) for u in DIAGNOSTICS})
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
    fig.savefig(path,facecolor='white',metadata={'Software':'DENSE-QUERY-1'})
    plt.close(fig)


def score(root,out):
    planned = schedule()
    if get(root/'schedule.json') != planned:
        raise ValueError('inventory disagrees with preregistration')
    data,ledger,gate_rows,calls = {},[],[],[]
    for row in planned:
        record = slot(root,row)
        data[row['i'],row['target'],row['arm']] = record
        s,a,g,sub,mapping = record
        ledger.append(s)
        gate_rows.extend(gate_labels(row,a,g,mapping))
        for part in sub:
            fields = ['status','reason','native_state','U','U_done','per_snapshot_core','margin',
                      'B','ell','eta','branch','additional_to_next_look_if_uninterrupted']
            calls.append(dict(**row, name=part['name'], n_field=part.get('n'), k_field=part.get('k'),
                              reported_s=(part.get('measured_s') or {}).get('inclusive'),
                              **{k:part.get(k) for k in fields+COSTS}))
    pairs = [pair(i,data) for i in range(8)]
    matches = [match(data[i,t,'A'][0],data[i,t,b][0]) for i,t,b in product(range(8),'XY','FG')]
    shadow_rows = [shadow(s) for s in ledger if s['arm'] in 'AF']
    sens,labels = [],[]
    for i,t in product(range(1,8,2),'XY'):
        s,rows = sensitivity(i,t,data)
        sens.append(s)
        labels.extend(rows)
    summary = verdict(ledger,pairs,matches,shadow_rows,sens)
    out.mkdir(parents=True,exist_ok=True)
    for dest,rows in [('ledger',ledger),('pairs',pairs),('matches',matches),('gates',gate_rows),
                      ('sensitivity',sens),('sensitivity_labels',labels),('shadow',shadow_rows),('subcalls',calls)]:
        writecsv(out/(dest+'.csv'),rows)
    (out/'summary.json').write_text(json.dumps(summary,sort_keys=True,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    plot(data,out/'work.png')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: score.py EVIDENCE_ROOT NEW_TABLE_DIR')
    score(Path(sys.argv[1]),Path(sys.argv[2]))
