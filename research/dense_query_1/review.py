"""DENSE-QUERY-1 offline supplements. Run on verified evidence after replay.py.

Uses audited boxes as premises. Earlier scalar histories support conditional
operation counts only. No sampling, fitting, publication or re-scoring.
"""
import json
import sys
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path

GRID = 1 << 40
LEFT = Q(1, 400)
REMOTE = Q(1, 16)
EPS = Q(1, 200)


def read(path):
    return json.loads(path.read_bytes())


def h(t, r):
    return t*r / (1-t+t*r)


def contrast(audit):
    """Lower bound on the infinity norm of the true response difference."""
    return max(max(Q(c)-Q(b), Q(a)-Q(d), 0)
               for (a, b), (c, d) in zip(audit['p0'], audit['p1'], strict=True))


def ideal_floor(audit, gate):
    """Even with exact left information, require robustness to every t in this interval."""
    lo, hi = map(Q, gate['t'])
    rlo, rhi = map(Q, audit['r'])
    assert 0 <= lo <= hi <= 1 and 0 < rlo <= rhi
    width = min(h(hi, r)-h(lo, r) for r in (rlo, rhi))
    return width*contrast(audit)/2


def solved_mass(audit):
    b = audit['b']
    c0, c1 = audit['cut']['classes']
    lo = max(sum(Q(b[i][0]) for i in c1), 1-sum(Q(b[i][1]) for i in c0))
    hi = min(sum(Q(b[i][1]) for i in c1), 1-sum(Q(b[i][0]) for i in c0))
    assert (lo, hi) == tuple(map(Q, audit['gates'][2]['t']))
    return lo, hi


def sufficient_radius(audit, answer):
    """Sufficient with any compatible normalized right box of radius <= REMOTE."""
    rlo, rhi = map(Q, audit['r'])
    assert [len(g) for g in audit['cut']['classes']] == [2, 2]
    points = []
    for name, local in [('L0', 'p0'), ('L1', 'p1')]:
        sub = answer['calls'][name]['result']
        site = answer['plan']['questions'][name]['sites'][0]
        point = {v['state']: Q(v['point']) for v in sub['answers'] if v['variable'] == site}
        assert set(point) == set(range(4)) and sum(point.values()) == 1
        for j, (a, b) in enumerate(audit[local]):
            assert Q(a) <= point[j] <= Q(b)
            assert max(point[j]-Q(a), Q(b)-point[j]) <= LEFT
        points.append(point)
    s = max(abs(points[0][j]-points[1][j]) for j in range(4))
    width = min(1, 4*REMOTE*max(rhi, 1/rlo) + (rhi-rlo)/(4*rlo))
    return LEFT+s*width/2+Q(2, GRID)


def read_tilt(path, site):
    """Check every token outside the B unary when pairing tilted laws."""
    tokens = path.read_text().split()
    n = int(tokens[1])
    assert tokens[0] == 'MARKOV' and tokens[2:2+n] == ['4']*n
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
            assert size == 4 and unary is None
            unary = list(map(Q, tokens[i:i+4]))
            tokens[i:i+4] = ['B']*4
        i += size
    assert i == len(tokens) and unary is not None
    return tokens, unary


def paired_lower(plus, minus):
    """Only the F positive left boxes and the two F solved right boxes enter."""
    s, a = plus
    t, b = minus
    assert a['cut'] == b['cut'] and a['query_sha256'] == b['query_sha256']
    site = a['cut']['B']
    stripped, u = read_tilt(s/'model.uai', site)
    other, v = read_tilt(t/'model.uai', site)
    assert stripped == other
    c0, c1 = a['cut']['classes']
    ratios = [{u[j]/v[j] for j in c} for c in (c0, c1)]
    assert {frozenset(x) for x in ratios} == {frozenset([Q(1, 7)]), frozenset([Q(7)])}
    low, high = (b, a) if Q(7) in ratios[1] else (a, b)
    l, u = solved_mass(low)
    v, w = solved_mass(high)
    l, u = max(l, h(v, Q(1, 49))), min(u, h(w, Q(1, 49)))
    assert 0 <= l <= u <= 1
    rlo, rhi = map(Q, a['r'])
    endpoints = h(l, rlo), h(u, rhi)
    return contrast(a)*min(h(z, 49)-z for z in endpoints)


def main(root):
    fixed = {}
    totals = {key: Counter() for key in [0, 1]}
    verified = Counter()
    radii = []
    records = []
    for row in read(root/'schedule.json'):
        arm, block, target = row['arm'], row['i'], row['target']
        s = root/'slots'/row['slot']
        a = read(s/'audit.json')
        assert row == read(s/'start.json')['row'] and a['verified']
        if not a['complete']:
            assert (row['slot'], arm) == ('10', 'A') and not a['gates']
            continue
        verified[arm] += 1
        if arm == 'G':
            continue
        answer = read(s/'answer.json')
        bound = sufficient_radius(a, answer)
        assert bound <= EPS
        radii.append(bound)
        entry = dict(slot=s.name, arm=arm, target=target, first=a['first'], sufficient=bound)
        if arm == 'F':
            fixed[block, target] = s, a
            entry['ideal_floors'] = [ideal_floor(a, g) for g in a['gates'][:2]]
        if 'R' in answer['calls']:
            solved_mass(a)
            f = answer['calls']['R']['result']['mechanism']['joint_field']
            n = len(f['free'])
            m = next(m for m, e in f['history'] if Q(e, GRID) <= REMOTE)
            assert m == {32: 1024, 96: 2048}[n] and f['observations'] == 4*m
            entry['conditional_look'] = m
            entry['conditional_reduction'] = (36*n*n+16*n)*(f['observations']-m)
        records.append(entry)
        if block in (5, 7):
            work = sum(c['field_stats']['core_products'] for c in a['fields'])
            group = totals[row['key']]
            group[arm] += work
            group[arm+'_conditional'] += work-entry.get('conditional_reduction', 0)
            if arm == 'F':
                group['F_at_first_gate'] += work - (
                    a['fields'][-1]['field_stats']['core_products'] if a['first'] < 2 else 0)
    assert verified == {'G': 16, 'F': 16, 'A': 15}
    assert len(fixed) == 16 and sum('conditional_look' in r for r in records) == 24
    for group in totals.values():
        assert group['A_conditional'] < group['F_conditional'] < group['A'] == group['F_at_first_gate']
    paired = [paired_lower(fixed[i, 'Y'], fixed[i-1, 'Y']) for i in (1, 3, 5, 7)]
    assert min(paired) > 2*EPS
    return dict(post_hoc=True, verified=verified, primary_by_key=totals,
                Y_shift_lower_in_block_order=paired, max_sufficient=max(radii), rows=records)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    print(json.dumps(main(Path(sys.argv[1])), indent=2, default=str))
