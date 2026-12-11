"""Check the signed Bochner margin without the fitter or numerical solver.

The log grid is reconstructed from exact rational tables. The supplied Gram
factor is an arbitrary witness, independent of how or whether it was fitted.
Rows and regional diameters use independent feature indices and integer sums.
"""
from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations, product
import math

import numpy as np

from research.fm44.replay import check, log_tick, T

GRID = 2048


@lru_cache(maxsize=32768)
def charge(u, cardinality, mode):
    """Rational upper bound in T ticks, rearranged to avoid rounded powers."""
    check(mode in ('plain', 'sharp') and u >= 0 and cardinality >= 2, 'edge charge input')
    if u >= 8*GRID:
        return T
    if u >= GRID:
        # tanh(d/4) bounded using exp(d/2) <= ((32+d)/(32-d))^8.
        a, b = (32*GRID+u)**8, (32*GRID-u)**8
        return math.ceil(F((a-b)*T, a+b))
    d = F(u, GRID)
    coefficient = F(1, 8)
    if mode == 'sharp':
        z = F(1, 12) if cardinality == 2 else F(27*(cardinality-1), 256)
        upper = F(math.isqrt(math.floor(z * 10**8)) + 1, 10000)
        check(upper**2 > z, 'cardinality bound')
        lookup = ((F(1,4),730), (F(7,20),740), (F(1,2),760), (F(3,4),800), (1,860))
        oscillation = next(F(value,10000) for limit,value in lookup if d <= limit)
        coefficient = min(coefficient, upper / (2*(2-d)**2), oscillation)
    # Cancel (2-d) after substituting E and K into t K^2 / (1 - t E).
    correction = d**4 * (4+d) / ((2+d)*(4-d)*(16*(2-d)-d**2*(2+d)))
    return math.ceil(T * (coefficient*d**2 + d**3/64 + correction))


def features(k, groups):
    coordinates = [(i, a) for group in groups for i in group for a in range(k[i])]
    where = {point: j for j, point in enumerate(coordinates)}
    check(len(where) == len(coordinates) and 1 <= len(where) <= 1024, 'feature space')
    assignments = []
    for group in groups:
        check(group and math.prod(k[i] for i in group) <= 32, 'regional state count')
        assignments.append([tuple(where[i, a] for i, a in zip(group, values))
                            for values in product(*(range(k[i]) for i in group))])
    return where, assignments


def interaction(k, tabs, groups, mode):
    owner = {i: r for r, g in enumerate(groups) for i in g}
    check(set(owner) == {i for (i,) in (s for s in tabs if len(s) == 1)}, 'factor coverage')
    where, assignments = features(k, groups)
    A = np.zeros((len(where), len(where)), dtype=np.int64)
    for scope, table in tabs.items():
        check(len(scope) in (1,2), 'factor arity')
        if len(scope) == 1:
            continue
        i, j = scope
        check(i < j, 'canonical pair')
        if owner[i] == owner[j]:
            continue
        # Anchor both axes at state zero, then center the contrast matrix.
        # log_tick uses two directed MPFR conversions from the original fractions.
        t = [[log_tick(table[a,b]) for b in range(k[j])] for a in range(k[i])]
        contrast = [[x - row[0] - t[0][b] + t[0][0] for b, x in enumerate(row)]
                    for row in t]
        rows = list(map(sum, contrast))
        cols = list(map(sum, zip(*contrast)))
        grand = sum(rows)
        for a, b in product(range(k[i]), range(k[j])):
            tick = contrast[a][b] + (grand - rows[a]*k[i] - cols[b]*k[j]) // (k[i]*k[j])
            p, q = where[i,a], where[j,b]
            A[p,q] = A[q,p] = tick
    totals = [0] * len(groups)
    for r, s in combinations(range(len(groups)), 2):
        left, right = assignments[r], assignments[s]
        # Sum the actual one-hot entries. Contrast all unordered pairs of
        # left states and take the exact range over right states.
        costs = [[sum(int(A[p,q]) for p in x for q in y) for y in right] for x in left]
        span = 0
        for row, other in combinations(costs, 2):
            diff = [a-b for a, b in zip(row, other)]
            span = max(span, max(diff)-min(diff))
        # The producer also pays for missing pairs. Retain that conservative
        # choice so its exact recorded cost vector is independently checkable.
        allowance = 36 * len(groups[r]) * len(groups[s])
        u = math.ceil(F((span + allowance)*GRID, T))
        edge_charge = charge(u, min(len(left), len(right)), mode)
        totals[r] += edge_charge
        totals[s] += edge_charge
        if u >= GRID:
            for p, q in product(set().union(*left), set().union(*right)):
                A[p,q] = A[q,p] = 0
    return A, assignments, totals


def certify(A, assignments, totals, L):
    """Recompute row corrections and diameters from any safely scaled Gram."""
    n = len(A)
    check(L.dtype in (np.int32, np.int64) and L.ndim == 2 and L.shape[0] == n
          and 1 <= L.shape[1] <= 1024, 'Gram shape or type')
    # Check extrema before absolute values to catch the signed minimum.
    check(int(L.min()) >= -(1<<21) and int(L.max()) <= 1<<21, 'Gram range')
    L = L.astype(np.int64)
    # Dot products have absolute size <= 2^52. Each centered log has magnitude
    # <= 2400*T + 1. All cross-row sums below accumulate as Python integers.
    blocks = [sorted(set().union(*items)) for items in assignments]
    pads = [9*n]*n
    for local in blocks:
        outside = sorted(set(range(n))-set(local))
        residual = L[local] @ L[outside].T + A[np.ix_(local, outside)]
        for index, row in zip(local, residual):
            pads[index] += sum(abs(int(x)) for x in row)
    scores = []
    for choices, cost in zip(assignments, totals, strict=True):
        # A feature difference has at most ten entries for 32-state regions.
        # The int64 squared norm is <= 10^2 * 2^52. Debits use Python integers.
        images = [L[list(x)].sum(axis=0) for x in choices]
        diameter = 0
        for i, j in combinations(range(len(choices)), 2):
            difference = images[i] - images[j]
            support = set(choices[i]) ^ set(choices[j])
            diameter = max(diameter, int(difference @ difference) + sum(pads[x] for x in support))
        scores.append(diameter + 4*cost)
    return max(pads), scores


def verify_gap(k, tabs, groups, witness, proof):
    """Return the proved positive margin or raise on a false or invalid claim."""
    mode = proof['mode']
    if mode == 'color':
        from .color45 import verify_color
        return verify_color(k, tabs, groups, witness, proof)
    check(mode in ('plain','sharp'), 'gap method')
    A, assignments, totals = interaction(k, tabs, groups, mode)
    check(totals == proof['cost_ticks'], 'edge costs')
    with np.load(witness, allow_pickle=False) as record:
        check(record.files.count('L') == 1, 'Gram data')
        max_pad, scores = certify(A, assignments, totals, record['L'])
    check(max_pad == proof['max_pad'] and scores == proof['score_ticks'], 'signed Gram proof')
    margin = 1 - F(max(scores), 4*T)
    check(margin > 0 and margin == F(proof['m']) and float(margin) == proof['margin'], 'signed margin')
    return margin
