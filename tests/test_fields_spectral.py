"""Independent rational scan checks and hostile row-geometry witnesses."""
from fractions import Fraction as F
from itertools import combinations, product
from math import lcm

import numpy as np
import pytest

from pgm.algorithms.fields import spectral


def _model(n, strong, independent):
    unary = [F(1), F(2)**strong, F(3, 2), F(2)**(-strong)]
    factors = [((i,), [unary[(a+i) % 4] for a in range(4)]) for i in range(n)]
    for i, j in combinations(range(n), 2):
        table = [F((7+a)*(4+b), 51) * (1 if independent else
                 F(175+(3*a+8*b+5*a*b+i*j) % 16, 175)) for a, b in product(range(4), repeat=2)]
        factors.append(((j, i), table))
    factors.append(((0, 1), [F(1) if independent else F(146+((a+2)*(b+1)) % 7, 146)
                             for a, b in product(range(4), repeat=2)]))
    # Duplicate and reversed edges. Evaluate the oracle on the original
    # factors and pass only the reduced canonical tables to the constructor.
    tabs = {}
    for scope, weights in factors:
        table = np.asarray(weights, object).reshape((4,)*len(scope))
        key = tuple(sorted(scope))
        tabs[key] = tabs.get(key, 1) * (table if key == scope else table.T)
    return factors, tabs


def _check_scan(factors, n, g):
    """Ground constants and prove the spectral inequality via exact minors.

    This is the rational Poincare test used by the accepted experiment.
    Each grounded row gets a positive multiplier to clear denominators.
    """
    states = list(product(range(4), repeat=n))
    weights = []
    for state in states:
        w = F(1)
        for scope, table in factors:
            k = 0
            for i in scope:
                k = 4*k + state[i]
            w *= table[k]
        weights.append(w)
    mass = sum(weights)
    p = [w/mass for w in weights]
    A = []
    for h, (x, px) in enumerate(zip(states[:-1], p[:-1], strict=True)):
        row = [px*(g*py + int(h == j)*(1-g)) for j, py in enumerate(p)]
        for i in range(n):
            fiber = [j for j, y in enumerate(states) if x[:i]+x[i+1:] == y[:i]+y[i+1:]]
            den = sum(p[j] for j in fiber)
            for j in fiber:
                row[j] -= px*p[j]/(n*den)
        assert sum(row) == 0
        scale = lcm(*(x.denominator for x in row[:-1]))
        A.append([int(x*scale) for x in row[:-1]])
    last = 1
    for k in range(len(A)):
        pivot = A[k][k]
        assert pivot > 0
        for i in range(k+1, len(A)):
            for j in range(k+1, len(A)):
                value, remainder = divmod(pivot*A[i][j] - A[i][k]*A[k][j], last)
                assert remainder == 0
                A[i][j] = value
        last = pivot


@pytest.mark.parametrize('n,strong,independent', [(3, 0, False), (2, 40, False), (3, 3, True)])
def test_exact_scan_and_replay(n, strong, independent):
    factors, tabs = _model(n, strong, independent)
    args = [4]*n, list(range(n)), tabs
    margin, proof, witness, _ = spectral.construct(*args)
    assert margin > 0
    assert spectral.verify(*args, witness, proof) == margin
    _check_scan(factors, n, margin/n)
    for key, value in (
        ('mesh', 0), ('mode', 'sharp'), ('m', str(margin+F(1, 1 << 40))),
        ('max_pad', proof['max_pad']+1), ('margin', float(margin)-1),
        ('cost_ticks', [proof['cost_ticks'][0]+1] + proof['cost_ticks'][1:]),
        ('score_ticks', [proof['score_ticks'][0]+1] + proof['score_ticks'][1:])
    ):
        with pytest.raises(ValueError):
            spectral.verify(*args, witness, {**proof, key: value})
    for fake in [witness['L'].astype(float), np.zeros_like(witness['L']),
                 np.full_like(witness['L'], -(1 << 63), dtype=np.int64)]:
        with pytest.raises(ValueError):
            spectral.verify(*args, {'L': fake}, proof)


def test_weak_edge_and_site_domain():
    _, tabs = _model(2, 0, False)
    args = [4, 4], [0, 1], tabs
    with pytest.raises(TimeoutError):
        spectral.construct(*args, deadline=0)
    with pytest.raises(ValueError, match='four-state'):
        spectral.construct([4, 2], [0, 1], tabs)
    m, proof, witness, _ = spectral.construct(*args)
    # Same geometry in original labels with an intervening observed site.
    relabeled = {tuple(2*i for i in scope): table for scope, table in tabs.items()}
    assert spectral.verify([4, 4, 4], [0, 2], relabeled, witness, proof) == m
    tabs[0, 1][0, 0] *= 3
    with pytest.raises(ValueError, match='non-weak edge'):
        spectral.construct(*args)
    with pytest.raises(ValueError, match='non-weak edge'):
        spectral.verify(*args, witness, proof)
    tabs[0, 1][0, 0] = F(0)
    with pytest.raises(ValueError, match='non-positive'):
        spectral.construct(*args)


def test_untrusted_fit_cannot_establish_its_own_margin(monkeypatch):
    _, tabs = _model(2, 0, False)
    args = [4, 4], [0, 1], tabs
    for factor, message in ((np.full((8, 8), np.nan), 'proposal range'),
                            (np.eye(8)*2, 'no positive gap')):
        monkeypatch.setattr(spectral, '_propose', lambda *args: (factor, 0))
        with pytest.raises(ValueError, match=message):
            spectral.construct(*args)


def test_separable_and_missing_pairs():
    args = [4]*3, [0, 1, 2], {}
    margin, proof, witness, _ = spectral.construct(*args)
    assert 0 < margin <= 1
    assert spectral.verify(*args, witness, proof) == margin
