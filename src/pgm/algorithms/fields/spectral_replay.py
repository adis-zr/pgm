"""Independent replay of a row-geometry certificate from exact tables.

No fitting, sampler or discovery code. Reconstruct every integer debit,
including the MPFR rounding, the simplex cover and the Gram row sums.
An external audit may use this in addition to the runtime certificate.
"""
from fractions import Fraction as F
from itertools import combinations, product
import math

import gmpy2 as gp
import numpy as np

T = 2**40


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _log_tick(x):
    _check(x > 0, 'positive factor required')
    q = gp.mpq(x.numerator, x.denominator)
    with gp.context(precision=160, round=gp.RoundDown):
        lo = gp.log(gp.mpfr(q)) * T
    with gp.context(precision=160, round=gp.RoundUp):
        hi = gp.log(gp.mpfr(q)) * T
    with gp.context(precision=160, round=gp.RoundToNearest):
        tick = int(round(lo))
    _check(abs(tick) <= 600*T and tick - 0.5 < lo <= hi < tick + 0.5, 'log rounding')
    return tick


def _interaction(cards, free, tabs):
    n = len(free)
    where = {(i, a): 4*r+a for r, i in enumerate(free) for a in range(4)}
    _check(1 <= n <= 128 and len(where) == 4*n and
           all(0 <= i < len(cards) and cards[i] == 4 for i in free), 'feature space')
    A = np.zeros((4*n, 4*n), np.int64)
    for scope, table in tabs.items():
        _check(len(scope) in (1, 2) and all((i, 0) in where for i in scope), 'scope')
        if len(scope) == 1:
            continue
        i, j = scope
        _check(i < j, 'canonical pair')
        t = [[_log_tick(table[a, b]) for b in range(4)] for a in range(4)]
        # Remove row and column gauges before double centering.
        contrast = [[x-row[0]-t[0][b]+t[0][0] for b, x in enumerate(row)] for row in t]
        rows = list(map(sum, contrast))
        cols = list(map(sum, zip(*contrast)))
        grand = sum(rows)
        for a, b in product(range(4), repeat=2):
            tick = contrast[a][b] + (grand - 4*rows[a] - 4*cols[b])//16
            _check(abs(tick) <= T, 'centered table range')
            p, q = where[i, a], where[j, b]
            A[p, q] = A[q, p] = tick
    return A


def _neighbors(mesh):
    verts = [(a, b, c, mesh-a-b-c) for a in range(mesh+1)
             for b in range(mesh+1-a) for c in range(mesh+1-a-b)]
    index = {v: j for j, v in enumerate(verts)}
    pairs = []
    for s, u in enumerate(verts):
        for dx in product((-1, 0, 1), repeat=4):
            v = tuple(a+b for a, b in zip(u, dx))
            if v in index and s <= index[v]:
                pairs.append((s, index[v]))
    return np.array(verts, np.int64), np.array(pairs, np.intp)


def _fourth(rows, d, mesh, vertices, pairs):
    bounds = np.zeros((len(rows), len(vertices), 4), dtype=np.int64)
    for b, c in combinations(range(4), 2):
        g = rows[:, :, b] - rows[:, :, c]
        tmp = mesh*g[:, None, :] - (g @ vertices.T)[:, :, None]
        bounds = np.maximum(bounds, abs(tmp))
    heights = (bounds+mesh-1)//mesh + 4 + ((8192*d*d+8*2048**2-1)//(8*2048**2))[:, None, None]
    _check(np.all((heights >= 0) & (heights <= 4500)), 'fourth-power range')
    fourth = heights*heights
    fourth *= fourth
    p, q = pairs.T
    tot = np.zeros((len(rows), len(p)), dtype=np.int64)
    for i in range(4):
        tot += vertices[p, i]*fourth[:, q, i] + vertices[q, i]*fourth[:, p, i]
    return tot.max(axis=1)


def _fee(u, size, mesh):
    d = F(u, 2048)
    lookup = ((F(1, 4), 730), (F(7, 20), 740), (F(1, 2), 760), (F(3, 4), 800), (1, 860))
    osc = next(F(value, 10000) for limit, value in lookup if d <= limit)
    c = F(math.isqrt(math.floor(F(81, 256) * 10**8)) + 1, 10000)
    coeff = min(F(1, 8), c/(2*(2-d)**2), osc)
    extra = d**3/64 + d**4*(4+d)/((2+d)*(4-d)*(16*(2-d)-d**2*(2+d)))
    pay = math.ceil(T*(coeff*d**2 + extra))
    if size is not None:
        sq = F(size, 2*mesh)*(F(T, 8*8192**2)/(1-d/6))**2
        root = math.isqrt(sq.numerator//sq.denominator)
        pay = min(pay, root + int(root*root < sq) + math.ceil(T*extra))
    return pay


def _debits(A, mesh):
    vertices, neighbors = _neighbors(mesh)
    n = len(A)//4
    edges = list(combinations(range(n), 2))
    totals = [0]*n
    for start in range(0, len(edges), 24):
        batch = edges[start:start+24]
        tables, spans = [], []
        for i, j in batch:
            a = A[4*i:4*i+4, 4*j:4*j+4]
            span = 0
            for r, s in combinations(range(4), 2):
                v = a[r]-a[s]
                span = max(span, int(max(v)-min(v)))
            u = math.ceil(F((span + 36)*2048, T))
            _check(u < 2048, 'non-weak edge')
            spans.append(u)
            tables.append((a*8192*2 + T)//(2*T))
        r = np.array(spans, np.int64)
        sel = np.flatnonzero(r <= 1024)
        sizes = {}
        if len(sel):
            tab, d = np.array(tables)[sel], r[sel]
            v = np.minimum(_fourth(tab, d, mesh, vertices, neighbors),
                           _fourth(tab.swapaxes(1, 2), d, mesh, vertices, neighbors))
            sizes = dict(zip(sel, map(int, v), strict=True))
        for pos, (i, j) in enumerate(batch):
            debit = _fee(spans[pos], sizes.get(pos), mesh)
            totals[i] += debit
            totals[j] += debit
    return totals


def _certify(A, totals, L):
    n = len(A)
    _check(isinstance(L, np.ndarray) and L.dtype in (np.int32, np.int64)
           and L.shape == (n, n), 'Gram shape or type')
    _check(int(L.min()) >= -(1 << 21) and int(L.max()) <= 1 << 21, 'Gram range')
    L = L.astype(np.int64)
    pads = [9*n]*n
    scores = []
    for i, cost in enumerate(totals):
        local = list(range(4*i, 4*i+4))
        outside = sorted(set(range(n)) - set(local))
        residual = L[local] @ L[outside].T + A[np.ix_(local, outside)]
        for index, row in zip(local, residual, strict=True):
            pads[index] += sum(abs(int(x)) for x in row)
        diameter = 0
        for a, b in combinations(local, 2):
            diff = L[a] - L[b]
            diameter = max(diameter, int(diff @ diff) + pads[a] + pads[b])
        scores.append(diameter + 4*cost)
    return max(pads), scores


def verify(cards, free, tabs, witness, proof):
    """Recompute a positive margin or reject the supplied certificate."""
    _check(proof['mode'] == 'rowgeom' and type(proof['mesh']) is int
           and proof['mesh'] == 8, 'certificate mode')
    A = _interaction(cards, free, tabs)
    totals = _debits(A, proof['mesh'])
    _check(totals == proof['cost_ticks'], 'cost vector')
    pad, scores = _certify(A, totals, witness['L'])
    _check(pad == proof['max_pad'] and scores == proof['score_ticks'], 'Gram scores')
    margin = 1 - F(max(scores), 4*T)
    _check(margin > 0 and str(margin) == proof['m'] and float(margin) == proof['margin'],
           'nonpositive or inconsistent margin')
    return margin
