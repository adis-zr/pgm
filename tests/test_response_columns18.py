"""Independent columns keep scalar bits; invalid lanes refuse whole batches."""
import numpy as np
import pytest

from pgm.algorithms.block import sampler_native as N
from pgm.planning.responses import compile_indicators


def tape(q, mass):
    with np.errstate(divide='ignore'):
        logs = np.log2(mass)
    plan = compile_indicators([], [len(mass)], {0: 0})
    return N.DenseResponseTape([logs], [mass], [(0,)], [{0: 1}], {0: 0},
        [(0, q, [], None)], plan, q.shape[1])


@pytest.mark.parametrize('width', [1, 3, 4, 7, 16, 31, 32, 129])
def test_columns_keep_exact_division_and_clipping(width):
    rng = np.random.default_rng(781)
    mass = np.array([0., .125, 1., 3., 7.])
    q = rng.uniform(-1., 10., (5, width))
    states = np.array([[i] for i in range(5)] * 15, dtype=np.int64)
    expected = np.zeros((len(states), width))
    for row, (i,) in enumerate(states):
        if mass[i] > 0:
            for j in range(width):
                expected[row, j] = min(1., max(0., float(q[i, j])/float(mass[i])))
    _, actual, _, _ = tape(q, mass).execute(states, np.zeros(len(states)),
        np.zeros(len(states), dtype=bool), 10., 0, 0.)
    assert actual.tobytes() == expected.tobytes()


@pytest.mark.parametrize('bad', [float('nan'), float('inf'), -float('inf')])
@pytest.mark.parametrize('column', [0, 3, 6])
def test_invalid_column_never_publishes_a_batch(bad, column):
    q = np.ones((1, 7)); q[0, column] = bad
    with pytest.raises(ArithmeticError):
        tape(q, np.ones(1)).execute(np.zeros((1, 1), dtype=np.int64),
            np.zeros(1), np.zeros(1, dtype=bool), 1., 0, 0.)
