"""Tests for GSZ completion, including exact witness checks and tiny numerical spectra."""
from fractions import Fraction as F
from itertools import combinations, product
import json
import math
from random import Random

import numpy as np
import pytest

if __package__ and '.' in __package__:
    from .color45 import construct, verify_color
else:
    from color45 import construct, verify_color


def _problem(k, penalty, flipped=(), scaled=False):
    tabs = {(i,): np.array([F(a+1, 3) for a in range(q)], object) for i, q in enumerate(k)}
    for i, j in combinations(range(len(k)), 2):
        w = np.empty((k[i], k[j]), object)
        for a, b in np.ndindex(w.shape):
            x, y = ((a+1) % k[i] if i in flipped else a), ((b+1) % k[j] if j in flipped else b)
            w[a, b] = penalty if x == y else F(1)
        if scaled:
            row = np.array([F(1 << (i % 4), a+3) for a in range(k[i])], object)
            col = np.array([F(b+5, 1 << (j % 3)) for b in range(k[j])], object)
            w *= row[:, None]*col
            tabs[i,] /= row
            tabs[j,] /= col
        tabs[i, j] = w
    return tabs


def _replay(k, gr, tabs, path, proof, witness):
    src = {s: dict(np.ndenumerate(t)) for s, t in tabs.items()}
    np.savez_compressed(path, **witness)
    return verify_color(k, src, [list(g) for g in gr], path, json.loads(json.dumps(proof)))


def _heat_bath(k, tabs):
    """Construct the symmetrized transition matrix from exact assignment masses."""
    states = list(product(*(range(q) for q in k)))
    masses = [math.prod(t[tuple(x[i] for i in s)] for s, t in tabs.items()) for x in states]
    P = np.zeros((len(states), len(states)))
    for i in range(len(k)):
        partial = {}
        for h, x in enumerate(states):
            partial.setdefault(x[:i]+x[i+1:], []).append(h)
        for block in partial.values():
            total = sum(masses[h] for h in block)
            v = np.sqrt([float(masses[h]/total) for h in block])
            P[np.ix_(block, block)] += np.outer(v, v)/len(k)
    return 1-np.linalg.eigvalsh(P)[-2]


@pytest.mark.parametrize('q,penalty,n', [(2, F(1, 32), 64), (4, F(1, 5), 8), (3, F(1, 2), 4)])
def test_antiferromagnet(tmp_path, q, penalty, n):
    k = [q]*n
    groups = [(i,) for i in range(n)]
    tabs = _problem(k, penalty)
    m, proof, witness, stats = construct(k, groups, tabs)
    ideal = q*penalty/(q-1+penalty)
    assert 0 < m <= ideal and ideal - m < F(1, 100000)
    assert stats['proposed_margin'] == pytest.approx(float(ideal))
    assert _replay(k, groups, tabs, tmp_path/'af.npz', proof, witness) == m
    if n <= 4:
        assert _heat_bath(k, tabs) >= float(m)/n - 1e-12


def test_sign_gauge_and_scaling(tmp_path):
    k, groups = [2]*6, [(i,) for i in range(6)]
    margins = []
    for flipped, scaled in [((), False), ((0, 3), False), ((0, 3), True)]:
        tabs = _problem(k, F(1, 15), flipped, scaled)
        m, proof, witness, _ = construct(k, groups, tabs)
        assert _replay(k, groups, tabs, tmp_path/'sign.npz', proof, witness) == m
        assert _heat_bath(k, tabs) >= float(m)/len(groups) - 1e-12
        margins.append(m)
    assert min(margins) > F(12499, 100000) and max(margins) <= F(1, 8)


def test_mixed_cards_holes_and_missing_edges(tmp_path):
    rng = Random(539)
    k = [2, 3, 4, 3, 2]
    sites = [0, 2, 3, 4]
    gr = [(i,) for i in sites]
    for trial in range(6):
        tabs = {}
        for s in gr + [(0, 2), (0, 4), (2, 3), (3, 4)]:
            shape = tuple(k[i] for i in s)
            t = [F(100+rng.randrange(11), 100+rng.randrange(11)) for _ in range(math.prod(shape))]
            tabs[s] = np.array(t, object).reshape(shape)
        m, proof, witness, _ = construct(k, gr, tabs)
        assert m > 0
        assert _replay(k, gr, tabs, tmp_path/'mixed.npz', proof, witness) == m
        compact = {tuple(sites.index(i) for i in s): t for s, t in tabs.items()}
        assert _heat_bath([k[i] for i in sites], compact) >= float(m)/len(gr) - 1e-12


def test_independent_and_ferromagnetic_refusal(tmp_path):
    k = [2]*8
    g = [(i,) for i in range(8)]
    tabs = _problem(k, F(15))
    m, proof, witness, stats = construct(k, g, tabs)
    assert not m and not witness and 'refused' in proof and stats['proposed_margin'] < 0
    for n in [1, 8]:
        unaries = {s: tabs[s] for s in g[:n]}
        m, proof, witness, _ = construct(k, g[:n], unaries)
        assert _replay(k, g[:n], unaries, tmp_path/'independent.npz', proof, witness) == m == 1


def test_witness_tampering(tmp_path):
    k, g = [2]*5, [(i,) for i in range(5)]
    tabs = _problem(k, F(1, 2), (1, 4))
    m, proof, w, _ = construct(k, g, tabs)
    assert m > 0 and _replay(k, g, tabs, tmp_path/'ok.npz', proof, w) == m
    for field, value in [('color_L', 0), ('color_L', 2**26), ('color_s', -1),
                         ('color_s', 10.), ('color_s', math.nan)]:
        bad = {**w, field: np.full_like(w[field], value)}
        with pytest.raises(ValueError):
            _replay(k, g, tabs, tmp_path/'bad.npz', proof, bad)
    with pytest.raises(ValueError):
        _replay(k, g, tabs, tmp_path/'bad.npz', {**proof, 'm': '1'}, w)
    with pytest.raises(ValueError):
        _replay(k, g[::-1], tabs, tmp_path/'bad.npz', proof, w)
    tabs[0, 2][1, 1] *= 3
    with pytest.raises(ValueError):
        _replay(k, g, tabs, tmp_path/'bad.npz', proof, w)
    tabs[0, 2][1, 1] = F(0)
    with pytest.raises(ValueError):
        construct(k, g, tabs)
