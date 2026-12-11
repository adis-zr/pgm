"""Independent controls for the signed Gram replay, without fitting a matrix."""
from fractions import Fraction as F

import numpy as np
import pytest

from research.fm45.verifygap import T, charge, verify_gap


@pytest.fixture()
def example(tmp_path):
    # Two independent binary variables and a deliberately non-optimal rank-one
    # factor. Cross residuals are outer([2,-1], [3,-2]). Their absolute row
    # sums plus 9*n give pads [46,41,45,42]. The diameters are 9 and 25.
    k, gr = [2, 2], [[0], [1]]
    tabs = {(i,): {(0,): F(1), (1,): F(1)} for i in range(2)}
    path = tmp_path / 'proof.npz'
    L = np.array([[2], [-1], [3], [-2]], np.int32)
    np.savez(path, L=L)
    return (k, tabs, gr, path), L


def claim(mode):
    cost = {'plain': 32771, 'sharp': 9467}[mode]  # u=1 including the log allowance
    scores = [96+4*cost, 112+4*cost]
    m = 1 - F(max(scores), 4*T)
    return dict(mode=mode, cost_ticks=[cost, cost], max_pad=46, score_ticks=scores,
                m=str(m), margin=float(m))


@pytest.mark.parametrize('mode', ['plain', 'sharp'])
def test_arbitrary_gram(example, mode):
    args, L = example
    proof = claim(mode)
    assert verify_gap(*args, proof) == F(proof['m'])
    # Same Gram certificate in a different coordinate system.
    np.savez(args[-1], L=np.column_stack([np.zeros_like(L), -L]).astype(np.int64))
    assert verify_gap(*args, proof) == F(proof['m'])


@pytest.mark.parametrize('edit', [
    dict(mode='invalid'), dict(mode='plain'), dict(m='1'), dict(margin=1.0),
    dict(cost_ticks=[0, 0]), dict(max_pad=45), dict(score_ticks=[0, 0]),
])
def test_reject_false_claim(example, edit):
    args, _ = example
    with pytest.raises(ValueError):
        verify_gap(*args, claim('sharp') | edit)


@pytest.mark.parametrize('mutate', [
    lambda L: L[:-1], lambda L: L[:, :0], lambda L: L.astype(float),
    lambda L: L+1, lambda L: np.full_like(L, -(1 << 63), dtype=np.int64),
])
def test_reject_bad_gram(example, mutate):
    args, L = example
    np.savez(args[-1], L=mutate(L))
    with pytest.raises(ValueError):
        verify_gap(*args, claim('plain'))


def test_reject_changed_table(example):
    args, _ = example
    args[1][0, 1] = {(a, b): F(2 if a == b else 1) for a in range(2) for b in range(2)}
    with pytest.raises(ValueError, match='edge costs'):
        verify_gap(*args, claim('sharp'))


@pytest.mark.parametrize('u,expected', [(512, 5362611223), (716, 10997886639),
                                         (717, 11300200106), (2047, 158471319347),
                                         (2048, 269375075917), (16384, T)])
def test_sharp_boundaries(u, expected):
    assert charge(u, 3, 'sharp') == expected
