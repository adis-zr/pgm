"""Offline scalar replay for the two instrumented controls only.

No calls to the kernel, fitting code or random generator. Rebuild every
conditional from exact factors. Check each reciprocal history, hitting
time and loop count against the *one* private trajectory per control.
"""
from base64 import b64decode
from fractions import Fraction as F
from hashlib import sha256
import math
from struct import iter_unpack

import numpy as np

from fieldaudit import source, _unpack, same


def check(ok, what):
    if not ok:
        raise ValueError('private trace: ' + what)


def radius(count, rec, a):
    grid = 1 << 40
    u = (count - F(a['ell'])/F(a['eta'])) * (1 << 30) * grid
    if u <= 0:
        return grid
    worst = 0
    for stats, padding in zip(rec, a['padding_ticks'], strict=True):
        lower, upper = [], []
        for (s, t), h in zip(stats, padding, strict=True):
            off = grid//4 + (h << 18)
            lower.append(max(0, math.floor(u/s)-off))
            upper.append(min(grid, grid-math.floor(u/t)+off))
        lo = [max(x, grid-sum(upper)+y) for x, y in zip(lower, upper)]
        hi = [min(y, grid-sum(lower)+x) for x, y in zip(lower, upper)]
        check(all(0 <= x <= y <= grid for x, y in zip(lo, hi))
              and sum(lo) <= grid <= sum(hi), 'simplex')
        left, right = -1, grid
        while right-left > 1:
            test = (left+right)//2
            small = [max(x, y-test) for x, y in zip(lo, hi)]
            large = [min(y, x+test) for x, y in zip(lo, hi)]
            if sum(small) <= grid <= sum(large) and all(x <= y for x, y in zip(small, large)):
                right = test
            else:
                left = test
        worst = max(worst, right)
    return worst


def verify_tape(model, result):
    a = result['mechanism']['joint_field']
    diag = result['diagnostic']
    n, k = len(a['free']), len(a['sites'])
    check((n, k) in ((4, 1), (8, 8)) and diag['n'] == n and diag['k'] == k
          and diag['public_credit'] is False and diag['abi'] == 1
          and diag['source_sha256'] == a['native_build']['source_sha256'], 'identity')
    check(0 < diag['inner_ns'] <= diag['wrapped_ns']
          and diag['observer_residual_ns'] == diag['wrapped_ns'] - diag['inner_ns'],
          'instrumentation times')
    raw = b64decode(diag['tape_b64'], validate=True)
    check(len(raw) == 8*a['updates'] and sha256(raw).hexdigest() == diag['tape_sha256']
          and diag['fetched_bytes'] == 65536*((len(raw)+65535)//65536), 'stream')
    words = iter_unpack('<Q', raw)
    binding, tabs, _ = source(model, n)
    check(a['binding'] == binding, 'source')
    tab = {scope: {coord: float(value/max(row.values())) for coord, value in row.items()}
           for scope, row in tabs.items()}
    unary = [[tab[i,][s,] for s in range(4)] for i in range(n)]
    # Rebuild the original pair axis order, retaining the unit self block.
    def factor(i, j, x, s):
        if i < j:
            return tab[i, j][s, x]
        if i > j:
            return tab[j, i][x, s]
        return 1.0

    pairs = [[[[factor(i, j, x, s) for s in range(4)] for x in range(4)]
              for j in range(n)] for i in range(n)]
    ticks = np.load(_unpack(a['coefficients_b64']), allow_pickle=False)
    coeff = (ticks.astype(np.float64) / (1 << 22)).tolist()
    padding = [[v/(1 << 22) for v in site] for site in a['padding_ticks']]
    counts = dict(updates=0, observations=0, words=0, update_products=0,
                  snapshot_products=0, correction_products=0,
                  conditional_divisions=0, reciprocal_divisions=0)
    rec = [[[0, 0] for _ in range(4)] for _ in range(k)]
    state = [0]*n
    prefixes = additions = 0

    def weights(i, counter):
        w = unary[i].copy()
        for j, x in enumerate(state):
            values = pairs[i][j][x]
            for label in range(4):
                w[label] *= values[label]
                counts[counter] += 1
        return w, w[0]+w[1]+w[2]+w[3]

    def step():
        nonlocal prefixes, additions
        (word,) = next(words)
        counts['words'] += 1
        site = (word >> 53) % n
        w, total = weights(site, 'update_products')
        draw = (word % (1 << 53)) * 2.**-53 * total
        prefix = w[0]
        label = 0
        while label < 3:
            prefixes += 1
            check(abs(prefix-draw) > 2.**-37 * total, 'ambiguous transition')
            if draw < prefix:
                break
            label += 1
            prefix += w[label]
            additions += 1
        state[site] = label
        counts['updates'] += 1

    def snapshot():
        law = []
        for i in range(n):
            w, total = weights(i, 'snapshot_products')
            for s in range(4):
                w[s] /= total
                counts['conditional_divisions'] += 1
            law.append(w)
        for row, site in enumerate(a['sites']):
            for target in range(4):
                estimate = law[site][target]
                for j in range(n):
                    c = coeff[row][target][j]
                    terms = []
                    for label in range(4):
                        terms.append(c[label] * law[j][label])
                        counts['correction_products'] += 1
                    estimate += ((terms[0]+terms[1]) + (terms[2]+terms[3])) - c[state[j]]
                for side, val in enumerate((estimate, 1.0-estimate)):
                    den = val + padding[row][target] + .25 - 2.**-28
                    check(.20 < den < 80., 'range')
                    rec[row][target][side] += int((1 << 30)/den) + 2
                    counts['reciprocal_divisions'] += 1
        counts['observations'] += 1

    batches = []
    burn = a['burn']
    while burn:
        size = min(60000, burn)
        for _ in range(size):
            step()
        batches.append([size, False, 1, counts['updates'], 0])
        burn -= size
    radii = []
    check(len(diag['looks']) == len(a['history']), 'number of looks')
    for idx, (target, claimed) in enumerate(a['history']):
        while counts['observations'] < target:
            batch = min(128, target-counts['observations'])
            for _ in range(batch):
                for _ in range(8*n):
                    step()
                snapshot()
            batches.append([8*n, True, batch, counts['updates'], counts['observations']])
        check(same(diag['looks'][idx], [target, rec]), 'look statistics')
        radii.append(radius(target, rec, a))
        check(radii[-1] == claimed, 'look inversion')
    check(same(batches, diag['batches']) and same(rec, a['reciprocal_sum_ticks'])
          and next(words, None) is None, 'batch or terminal mismatch')
    check(same(counts, diag['counters']), 'count mismatch')
    return dict(equal=True, differences=[], scalar_loop_tally=counts, prefix_tests=prefixes,
                prefix_additions=additions, native_batches=len(batches), radii=radii,
                tape_sha256=diag['tape_sha256'], native_wrapped_ns=diag['wrapped_ns'],
                native_inner_ns=diag['inner_ns'], observer_residual_ns=diag['observer_residual_ns'],
                stream_packing_ns=diag['stream_packing_ns'])
