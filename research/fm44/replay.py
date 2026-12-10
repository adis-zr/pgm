"""Independent algebraic check of one completed FM44 PAC record.

python research/fm44/replay.py INPUT.uai RECORD.json WITNESS.npz

No solver imports or inference. Trusts the reported requests and accumulated
statistics as observations. Cannot authenticate a seed, trajectory, stopping
time, native arithmetic, memory or timing. The PAC interpretation requires the
random-bit, uniform scan and observation assumptions in THEORY.md. The check
uses MPFR directed log bounds and exact rational/integer arithmetic.
"""
import hashlib
import json
import math
import sys
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path

import gmpy2 as gp
import numpy as np

T, Q = 2**40, 2**32
SHIFTS = [F(4)**i for i in range(-2, 4)]
CLOCK = [4096]
while CLOCK[-1] * 3 // 2 <= 2**26:
    CLOCK.append(CLOCK[-1] * 3 // 2)


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def source(path, binding):
    raw = path.read_bytes()
    ep = Path(str(path) + '.evid')
    ev = ep.read_bytes() if ep.exists() else b'0'
    check((digest(raw), digest(ev)) == (binding['model_sha256'], binding['evidence_sha256']), 'input hash')
    it = iter(raw.split())
    check(next(it) == b'MARKOV', 'format')
    n = int(next(it))
    check(1 <= n <= 512, 'n')
    cards = [int(next(it)) for _ in range(n)]
    check(cards == binding['cards'] and min(cards) >= 2 and max(cards) <= 16 and sum(cards) <= 1024, 'cards')
    count, *pairs = map(int, ev.split())
    fixed = dict(zip(pairs[::2], pairs[1::2], strict=True))
    check(len(fixed) == count and all(0 <= i < n and 0 <= a < cards[i] for i, a in fixed.items())
          and binding['evidence'] == {str(i): a for i, a in fixed.items()}, 'evidence')
    free = sorted(set(range(n)) - fixed.keys())
    nf = int(next(it))
    check(nf == binding['factors'] and 0 <= nf <= 200000, 'factors')
    scopes = []
    for _ in range(nf):
        arity = int(next(it))
        check(0 <= arity <= 2, 'arity')
        scope = tuple(int(next(it)) for _ in range(arity))
        check(len(set(scope)) == arity and all(0 <= i < n for i in scope), 'scope')
        scopes.append(scope)
    tabs = {(i,): {(a,): F(1) for a in range(cards[i])} for i in free}
    low, high = 0, sum((cards[i]-1).bit_length() for i in free)
    for scope in scopes:
        check(int(next(it)) == math.prod(cards[i] for i in scope), 'length')
        key = tuple(sorted(set(scope)-fixed.keys()))
        exponents = []
        for states in product(*(range(cards[i]) for i in scope)):
            p = F(next(it).decode('ascii'))
            check(p > 0, 'nonpositive factor')
            exponents.append(p.numerator.bit_length() - p.denominator.bit_length())
            if key and all(fixed.get(i, a) == a for i, a in zip(scope, states)):
                pos = tuple(states[scope.index(i)] for i in key)
                tab = tabs.setdefault(key, {})
                tab[pos] = tab.get(pos, F(1)) * p
        low += min(exponents)-1
        high += max(exponents)+1
    check(next(it, None) is None and binding['log2_Z_outer'] == [low, high], 'source mass bound')
    return cards, free, tabs


def log_tick(x):
    # Bracket the true uncentered log independently. Require a unique nearest tick.
    q = gp.mpq(x.numerator, x.denominator)
    with gp.context(precision=160, round=gp.RoundDown):
        lo = gp.log(gp.mpfr(q)) * T
    with gp.context(precision=160, round=gp.RoundUp):
        hi = gp.log(gp.mpfr(q)) * T
    tick = round(lo)
    check(abs(tick) <= 600*T and tick-F(1, 2) < lo <= hi < tick+F(1, 2), 'log rounding')
    return tick


def verify_geometry(cards, tabs, groups, witness, proof):
    owner = {i: r for r, g in enumerate(groups) for i in g}
    axis = [(i, a) for g in groups for i in g for a in range(cards[i])]
    offset = {key: t for t, key in enumerate(axis)}
    dim = len(axis)
    A = np.zeros((dim, dim), np.int64)
    for scope, tab in tabs.items():
        if len(scope) < 2:
            continue
        i, j = scope
        if owner[i] == owner[j]:
            continue
        ticks = {key: log_tick(x) for key, x in tab.items()}
        for (a, b), v in ticks.items():
            # Average four-corner differences, independently of preparer's matrix formula.
            z = sum(v + ticks[c, d] - ticks[c, b] - ticks[a, d] for c, d in ticks) // len(ticks)
            p, q = offset[i, a], offset[j, b]
            A[p, q] = A[q, p] = z
    factors, residuals = [], []
    cluster = np.array([owner[i] for i, a in axis])
    with np.load(witness, allow_pickle=False) as data:
        for key, sign in [('L', 1), ('U', -1)]:
            x = data[key]
            check(x.ndim == 2 and x.dtype == np.int32 and x.shape == (dim, dim-len(owner)), 'Gram shape')
            x = x.astype(np.int64)
            check(abs(x).max() <= 2**21, 'Gram entries')
            factors.append(x)
            # At most 2^52 per dot. Sum with arbitrary precision for the row bound.
            E = abs(x @ x.T - sign*A)
            E[cluster[:, None] == cluster] = 0
            residuals.append(max(sum(map(int, row)) for row in E) + 9*dim)
    check(residuals == proof['gram_residual_ticks'], 'Gram residual')
    diameter = 0
    for g in groups:
        states = list(product(*(range(cards[i]) for i in g)))
        features = [[offset[i, a] for i, a in zip(g, x)] for x in states]
        images = [W[features].sum(axis=1) for W in factors]
        for i, j in combinations(range(len(states)), 2):
            norm = sum(int((r[i]-r[j]) @ (r[i]-r[j])) for r in images)
            correction = sum(residuals) * len(set(features[i]) ^ set(features[j]))
            diameter = max(diameter, norm + correction)
    margin = 1 - F(diameter, 4*T)
    check(diameter == proof['diameter_ticks'] and margin > 0 and margin == F(proof['m'])
          and float(margin) == proof['margin'], 'margin')
    return margin


def min_mass(cards, tabs, groups):
    # Evaluate each regional factor on the original coordinates of its scope.
    owner = {i: r for r, g in enumerate(groups) for i in g}
    grouped = {}
    for scope, table in tabs.items():
        grouped.setdefault(tuple(sorted({owner[i] for i in scope})), []).append((scope, table))
    costs = [0]*len(groups)
    B = sum((math.prod(cards[i] for i in g)-1).bit_length() for g in groups)
    for regions, terms in grouped.items():
        variables = sorted({i for s, _ in terms for i in s})
        w = []
        for row in product(*(range(cards[i]) for i in variables)):
            x = dict(zip(variables, row))
            w.append(math.prod(t[tuple(x[i] for i in s)] for s, t in terms))
        ratio = max(w)/min(w)
        cost = 1 + ratio.numerator.bit_length() - ratio.denominator.bit_length()
        check(ratio <= 2**cost, 'mass range')
        B += cost
        for r in regions:
            costs[r] += cost
    check(max(costs) <= 800, 'native product range')
    return B


def ceil_log(x):
    k = (math.ceil(x)-1).bit_length()
    return math.ceil(F(347, 500)*k)


def replay(model, record, witness):
    raw = record.read_bytes()
    d = json.loads(raw)
    check(d['complete'] is True and d['route'] == 'pac' and d['outcome'] == 'COMPLETE'
          and d['positive_mass_witness'] is True and d['guarantee'] == 'experimental PAC', 'not complete PAC')
    cards, free, tabs = source(model, d['binding'])
    req, groups = d['request'], d['groups']
    eps, delta = F(req['epsilon']), F(req['delta'])
    check(0 < eps < 1 and 0 < delta < 1 and req['route'] in ('pac', 'auto'), 'request')
    variables = req['variables']
    query = free if variables.lower() == 'all' else sorted(map(int, variables.split(',')))
    check(query and query == d['variables'] and len(set(query)) == len(query) and set(query) <= set(free), 'query')
    n = len(groups)
    check(n == d['n_blocks'] and sorted(sum(groups, [])) == free and
          all(1 <= len(g) <= 2 and math.prod(cards[i] for i in g) <= 16 for g in groups), 'partition')
    labels = [[r, i, a] for r, group in enumerate(groups) for i in group if i in query for a in range(cards[i])]
    K = len(labels)
    check(K == d['K'] == d['published'] == len(d['sums']) and d['labels'] == labels and d['scale'] == T, 'inventory')
    margin = verify_geometry(cards, tabs, groups, witness, d['proof'])
    gap, eta = margin/n, margin/(1+margin)
    B = min_mass(cards, tabs, groups)
    burn = math.ceil((F(347*B, 1000)+ceil_log(2/delta))/gap)
    check((gap, eta, B, burn) == (F(d['g']), F(d['eta']), d['B'], d['burn']), 'gap or burn')
    bets = {'all': list(range(6)), 'unit': [2]}[req['bets']]
    ell = ceil_log(4*K*len(CLOCK)*len(bets)/delta)
    check(d['shifts'] == bets and d['ell'] == ell and F(d['penalty']) == ell/eta, 'risk')
    counts = d['counts']
    active = {r for r, _, _ in labels}
    last = d['history'][-1]
    check(len(counts) == n and all(type(t) is int and (t in CLOCK if r in active else t == 0)
                                  for r, t in enumerate(counts)), 'local clock')
    check(min(counts[r] for r in active) == last['M'] and sum(counts) <= last['steps'] <= d['steps']
          and last['complete'] is True, 'checkpoint')
    bounds = {str(i): [] for i in query}
    for (r, i, a), row in zip(labels, d['sums']):
        N = counts[r]
        check(len(row) == 13 and all(type(x) is int and 0 <= x < 2**64 for x in row)
              and row[0] <= N*Q, 'observation range')
        mean = F(row[0], N*Q)
        check(row[0]/Q/N == d['empirical'][str(i)][a], 'observed mean')
        sides = []
        for pos, mu in [(1, mean), (7, 1-mean)]:
            for j, c in enumerate(SHIFTS):
                # Jensen lower check with two ticks for first-sum rounding.
                check(N*Q/(c+mu+F(2, Q)) <= row[pos+j] <= N*(Q/c+32), 'harmonic range')
            sides.append(max([0] + [math.floor(T*((N-ell/eta)*Q/row[pos+j]-SHIFTS[j])) for j in bets]))
        bounds[str(i)].append([sides[0], T-sides[1]])
    check(set(bounds) == set(d['points']) == set(d['boxes']), 'answer inventory')
    radius = width = 0
    for key, values in bounds.items():
        p = d['points'][key]
        check(len(p) == len(values) and all(type(x) is int for x in p) and sum(p) == T, 'simplex')
        box = []
        for j, (l, u) in enumerate(values):
            others = values[:j] + values[j+1:]
            lo = max(l, T-sum(z[1] for z in others))
            hi = min(u, T-sum(z[0] for z in others))
            check(0 <= lo <= p[j] <= hi <= T, 'point')
            box.append([lo, hi])
            radius = max(radius, p[j]-lo, hi-p[j])
            width = max(width, hi-lo)
        check(box == d['boxes'][key], 'interval')
    check(radius/T == d['worst_radius'] == last['radius'] and width/(2*T) == d['half_width'] == last['half']
          and radius <= eps*T, 'radius')
    return dict(status='PASS', scope='PAC algebra given observed sums, no trajectory or resource verification',
                model_sha256=d['binding']['model_sha256'], record_sha256=digest(raw),
                witness_sha256=digest(witness.read_bytes()), K=K, margin=str(margin), burn=burn, radius=radius/T)


if __name__ == '__main__':
    try:
        print(json.dumps(replay(*(Path(p) for p in sys.argv[1:]))))
    except Exception as error:
        print(json.dumps(dict(status='FAIL', reason=f'{type(error).__name__} {error}')))
        sys.exit(1)
