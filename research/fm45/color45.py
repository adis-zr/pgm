"""One-sided color completion for positive pair factors. See COLOR.md.

The fit can be inexact. The reported margin is checked on the original
rational tables, using the proposed scaling floats as *exact dyadics*.
"""
from collections import defaultdict
from fractions import Fraction as F
import math
import time

import numpy as np

ROOT = 1 << 25
UNIT = ROOT * ROOT


def _require(test, message):
    if not test:
        raise ValueError(message)


def _propose(k, sites, edges, tabs, pos):
    """Sinkhorn row/column scaling followed by a single contrast eigensolve."""
    dim = sum(k[i] for i in sites)
    target = np.zeros((dim, dim))
    batches = defaultdict(list)
    ns = 0
    for i, j in edges:
        batches[k[i], k[j]].append((i, j))
        ns += k[i]+k[j]
    scales = {}
    rounds = 0
    for (r, c), pairs in batches.items():
        a = np.asarray([tabs[p] for p in pairs], dtype=np.float64)
        _require(a.shape == (len(pairs), r, c) and np.isfinite(a).all() and a.min() > 0,
                 'color proposal table')
        if r == c == 2:
            # Equalize the two column sums after row normalization.
            lograt = .25*(np.log(a[:, :, 0]).sum(1) - np.log(a[:, :, 1]).sum(1))
            cols = np.exp(np.stack((-lograt, lograt), axis=1))
        else:
            cols = np.ones((len(pairs), c))
            for t in range(24):
                rows = c / (a @ cols[:, :, None])[:, :, 0]
                sums = (a.transpose(0, 2, 1) @ rows[:, :, None])[:, :, 0]
                rounds = max(rounds, t+1)
                if np.max(abs(sums*cols - r)) < 1e-13:
                    break
                cols = r / sums
        rows = c / (a @ cols[:, :, None])[:, :, 0]
        w = a*rows[:, :, None]*cols[:, None, :]
        _require(np.isfinite(w).all() and w.min() > 0, 'color scaling range')
        delta = w - 1.
        for n, (i, j) in enumerate(pairs):
            scales[i, j] = (rows[n], cols[n])
            ii, jj = slice(pos[i], pos[i]+r), slice(pos[j], pos[j]+c)
            target[ii, jj], target[jj, ii] = delta[n], delta[n].T

    # B B^T is block diagonal. Each block has diagonal one and vanishes
    # along the all-ones vector. Projection error is paid by the checker.
    rank = dim-len(sites)
    B = np.zeros((dim, rank))
    inv = np.zeros_like(B)
    for z, i in enumerate(sites):
        q, u = k[i], pos[i]
        for h in range(1, q):
            col = u-z+h-1
            b = math.sqrt(q / ((q-1)*h*(h+1)))
            B[u:u+h, col] = b
            B[u+h, col] = -h*b
        inv[u:u+q] = B[u:u+q] * ((q-1)/q)
    C = inv.T @ target @ inv
    ev, U = np.linalg.eigh((C+C.T)/2)
    _require(np.isfinite(ev).all(), 'color spectrum range')
    d = max(0., float(ev[-1]))
    stats = dict(edges=len(edges), colors=dim, fit_dim=rank, scale_count=ns,
                 balancing_rounds=rounds, proposed_margin=1-d)
    if d >= 1:
        return None, stats
    L = (B @ U) * np.sqrt(np.maximum(d-ev, 0.))
    ticks = np.rint(ROOT*L)
    _require(np.isfinite(ticks).all() and np.max(abs(ticks)) <= ROOT, 'color Gram range')
    s = np.empty(ns)
    t = 0
    for edge in edges:
        for vec in scales[edge]:
            s[t:t+len(vec)] = vec
            t += len(vec)
    _require(np.isfinite(s).all() and (s > 0).all(), 'color scales')
    return dict(color_L=ticks.astype(np.int32), color_s=s), stats


def _certify(k, sites, edges, tabs, pos, witness):
    """Pay all off-block errors by adding a checked diagonal to each Gram block."""
    L = witness['color_L'].astype(np.int64)
    gram = L @ L.T
    if gram.diagonal().max() >= UNIT:
        return None
    error = abs(gram)
    for i in sites:
        I = slice(pos[i], pos[i]+k[i])
        error[I, I] = 0
    scales = iter(float(x).as_integer_ratio() for x in witness['color_s'])
    for i, j in edges:
        rows = [next(scales) for _ in range(k[i])]
        cols = [next(scales) for _ in range(k[j])]
        entries = iter(tabs[i, j].flat)
        for p, (u, v) in enumerate(rows, pos[i]):
            for q, (a, b) in enumerate(cols, pos[j]):
                x = next(entries)
                _require(isinstance(x, F) and x > 0, 'color positive rational only')
                num, den = int(x.numerator)*u*a, int(x.denominator)*v*b
                if num >= 2*den:
                    return None
                delta = (int(gram[p, q])-UNIT)*den + UNIT*num
                error[p, q] = error[q, p] = (abs(delta)+den-1)//den
    fees = error.sum(axis=1)
    cost = int((gram.diagonal()+fees).max())
    return cost, int(fees.max())


def construct(k, gr, tabs):
    """Return (margin, proof, witness, stats). A zero margin means no certificate."""
    start = time.perf_counter()
    sites = sorted(s[0] for s in tabs if len(s) == 1)
    _require(sites and [tuple(g) for g in gr] == [(i,) for i in sites], 'color singletons')
    pos = {}
    n = 0
    for i in sites:
        _require(0 <= i < len(k) and 2 <= k[i] <= 16 and tabs[i,].shape == (k[i],)
                 and all(isinstance(x, F) and x > 0 for x in tabs[i,]), 'color singleton table')
        pos[i] = n
        n += k[i]
    _require(n <= 1024 and all(len(s) in (1, 2) for s in tabs), 'color dimension')
    edges = sorted(s for s in tabs if len(s) == 2)
    _require(all(i in pos and j in pos and i < j for i, j in edges), 'color edge order')
    with np.errstate(all='ignore'):
        witness, stats = _propose(k, sites, edges, tabs, pos)
    mid = time.perf_counter()
    bound = _certify(k, sites, edges, tabs, pos, witness) if witness is not None else None
    stats.update(fit_s=mid-start, check_s=time.perf_counter()-mid)
    if bound is None or bound[0] >= UNIT:
        why = 'proposal' if witness is None else 'exact residual'
        return F(0), dict(mode='color', margin=0., m='0', refused=why), {}, stats
    cost, fee = bound
    m = F(UNIT-cost, UNIT)
    proof = dict(mode='color', margin=float(m), m=str(m), root=ROOT, max_cost_ticks=cost,
                 max_row_fee_ticks=fee)
    return m, proof, witness, stats


def verify_color(k, tabs, groups, witness, proof):
    """Independent witness replay on FM44 replay.source-style scalar fractions.

    Input and positivity are checked by replay.source. Reductions must be replayed
    before this call. No floating proposal values are trusted as approximations.
    """
    sites = sorted(s[0] for s in tabs if len(s) == 1)
    _require(sites and list(map(tuple, groups)) == [(i,) for i in sites], 'tagged partition')
    _require(all(0 <= i < len(k) and 2 <= k[i] <= 16 for i in sites), 'tagged cardinalities')
    color = [(i, a) for i in sites for a in range(k[i])]
    dim = len(color)
    address = {key: t for t, key in enumerate(color)}
    _require(dim <= 1024 and all(len(s) in (1, 2) for s in tabs), 'tagged dimension')
    pairs = sorted(s for s in tabs if len(s) == 2)
    _require(all(i < j and (i, 0) in address and (j, 0) in address for i, j in pairs),
             'tagged pairs')
    with np.load(witness, allow_pickle=False) as saved:
        _require(sorted(saved.files) == ['color_L', 'color_s'], 'color inventory')
        raw, scales = saved['color_L'], saved['color_s']
    _require(raw.dtype == np.int32 and raw.shape == (dim, dim-len(sites)), 'color factor')
    _require(scales.dtype == np.float64 and scales.shape == (sum(k[i]+k[j] for i, j in pairs),)
             and np.isfinite(scales).all() and (scales > 0).all(), 'color scale')
    L = raw.astype(np.int64)
    _require(abs(L).max() <= 2**25, 'color entry')
    count = 2**50
    G = L @ L.T
    fees = [0]*dim
    weights = iter(F.from_float(float(s)) for s in scales)
    for i, j in pairs:
        r, c = [next(weights) for _ in range(k[i])], [next(weights) for _ in range(k[j])]
        for a in range(k[i]):
            for b in range(k[j]):
                p, q = address[i, a], address[j, b]
                x = tabs[i, j][a, b]
                _require(isinstance(x, F) and x > 0, 'positive pair')
                scaled = F(int(x.numerator), int(x.denominator))*r[a]*c[b]
                fee = math.ceil(abs(int(G[p, q]) + count*(scaled-1)))
                fees[p] += fee
                fees[q] += fee
    # Every missing edge is the constant table one. Its Gram error still counts.
    for p, (i, _) in enumerate(color):
        for q in range(p+1, dim):
            j = color[q][0]
            if i != j and (i, j) not in tabs:
                fee = abs(int(G[p, q]))
                fees[p] += fee
                fees[q] += fee
    cost = max(int(G[p, p])+fees[p] for p in range(dim))
    m = 1-F(cost, count)
    _require(m > 0 and proof == dict(mode='color', margin=float(m), m=str(m), root=2**25,
                                    max_cost_ticks=cost, max_row_fee_ticks=max(fees)),
             'color margin')
    return m
