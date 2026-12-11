"""Exact differential checks for reduce45, with no sampler or model generator imports."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import combinations, product
import json
import math
from random import Random

import numpy as np
import pytest

if __package__ and "." in __package__:
    from . import reduce45 as mod
else:
    import reduce45 as mod


def factors(k, free, edges, seed=71):
    rng = Random(seed)
    tables = {}
    for s in [(i,) for i in free] + [tuple(sorted(e)) for e in edges]:
        shape = tuple(k[i] for i in s)
        vals = [F(rng.randrange(1, 19), rng.randrange(1, 23)) for _ in range(math.prod(shape))]
        tables[s] = np.array(vals, object).reshape(shape)
    return tables


def weight(tables, x):
    return math.prod(f[tuple(x[i] for i in s)] for s, f in tables.items())


def verify(k, free, src, query, limit=None):
    """Compare every positive retained fiber against the full original joint."""
    before = {s: t.copy() for s, t in src.items()}
    left, work, decoded, log = mod.reduce(k, free, src, query, limit=limit)
    assert json.loads(json.dumps(log)) == log
    assert set(src) == set(before) and all(np.array_equal(src[s], f) for s, f in before.items())
    assert left and left == sorted(set(free)-set(log["order"]))
    assert log["n_eliminated"] == len(free)-len(left) == len(set(log["order"]))
    assert all(len(s) <= 2 and set(s).issubset(left) and tuple(sorted(s)) == s for s in work)
    assert all((i,) in work for i in left)
    assert all(isinstance(z, F) and z > 0 for f in work.values() for z in f.flat)
    assert set(decoded) == set(query)-set(left)
    # Forward composition on scopes alone is an independent check of reverse axes.
    edges = {s for s in src if len(s) == 2}
    boundaries = {}
    for v, row in zip(log["order"], log["steps"], strict=True):
        b = tuple(sorted({j for s in edges if v in s for j in s if j != v}))
        assert row == dict(v=v, boundary=list(b), fill=(len(b)==2 and b not in edges))
        assert len(b) <= 2
        for i, prior in boundaries.items():
            if v in prior:
                assert set(prior)-{v} <= set(b)
                boundaries[i] = b
        if v in query:
            boundaries[v] = b
        edges = {s for s in edges if v not in s}
        if len(b) == 2:
            edges.add(b)
    assert edges == {s for s in work if len(s) == 2}
    for i, (b, t) in decoded.items():
        assert b == boundaries[i] and set(b) <= set(left)
        assert t.dtype == object and t.shape == tuple(k[j] for j in (*b, i))
        assert all(isinstance(z, F) and z > 0 for z in t.flat)
        assert np.all(t.sum(axis=-1) == 1)

    scale = F(log["scale"])
    assert scale > 0
    z = defaultdict(F)
    marginal = defaultdict(F)
    for row in product(*(range(k[i]) for i in free)):
        x = dict(zip(free, row))
        r = tuple(x[i] for i in left)
        value = weight(src, x)
        z[r] += value
        for i in decoded:
            marginal[r, i, x[i]] += value
    for row, total in z.items():
        x = dict(zip(left, row))
        assert total == scale*weight(work, x)
        for i, (b, t) in decoded.items():
            prefix = tuple(x[j] for j in b)
            for a in range(k[i]):
                assert t[prefix + (a,)] == marginal[row, i, a] / total
    return left, work, decoded, log


@pytest.mark.parametrize("mask", range(64))
def test_every_graph_on_four_vertices(mask):
    # Nonconsecutive original ids mimic a sliced evidence domain.
    k, free = [2, 4, 3, 3, 2, 2], [5, 0, 2, 3]
    edges = [e for b, e in enumerate(combinations(free, 2)) if mask & (1 << b)]
    src = factors(k, free, edges, mask)
    for limit in [0, 1, 2, None]:
        verify(k, free, src, set(free), limit)
    verify(k, free, src, {2, 5})


@pytest.mark.parametrize("seed", range(15))
def test_mixed_paths_pair_conditionals_and_query_cone(seed):
    # A clique cannot be peeled. The path from 3 to 7 forces propagation
    # of a joint boundary law through several degree-two buckets.
    k = [2 + ((i + seed) % 3 == 0) for i in range(8)]
    free = list(range(len(k)))
    edges = [*combinations([0, 3, 6, 7], 2), (3, 1), (1, 4), (4, 5), (5, 2), (2, 7)]
    src = factors(k, free, edges, seed)
    query = {1, 2, 3, 4, 5}
    left, _, decoded, log = verify(k, free, src, query)
    assert left == [0, 3, 6, 7]
    assert all(b == (3, 7) for b, _ in decoded.values())
    assert log["n_fills"] == 3 and log["reverse_buckets"] == 4
    _, _, decoded, log = verify(k, free, src, {0})
    assert not decoded and log["reverse_buckets"] == 0


def test_priority_and_disconnected_constant_decoder():
    # Order should prefer the triangle, which creates no new pair, over the cycle.
    k = [2]*8
    edges = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 4)]
    src = factors(k, range(8), edges)
    left, _, decoded, log = verify(k, range(8), src, set(range(8)))
    assert log["order"][:2] == [7, 4] and len(left) == 1
    assert decoded[7][0] == ()
    assert all(decoded[i][0] == () for i in (4, 5, 6))


def test_joint_decoder_can_differ_from_product():
    # 0 sees the strongly correlated pair (1,2). The mean of the conditional
    # must weight their four states jointly, even with exact singleton marginals.
    k = [2]*4
    src = {(i,): np.array([F(1), F(1)], object) for i in range(4)}
    def table(values):
        return np.array([F(v) for v in values], object).reshape(2, 2)
    src[0, 1] = table([7, 1, 1, 3])
    src[0, 2] = table([8, 2, 1, 5])
    src[1, 2] = table([100, 1, 1, 100])
    src[1, 3] = table([2, 3, 1, 1])
    src[2, 3] = table([1, 1, 1, 1])
    left, _, decoded, log = verify(k, range(4), src, set(range(4)))
    assert left == [3] and log["order"] == [0, 1, 2]
    pair = np.empty((2, 2), object)
    cond = np.empty_like(pair)
    for i,j in product(range(2), repeat=2):
        z = [weight(src, [v, i, j, 0]) for v in (0, 1)]
        pair[i,j] = sum(z)
        cond[i,j] = z[0] / pair[i,j]
    pair /= pair.sum()
    wrong = (cond * np.outer(pair.sum(1), pair.sum(0))).sum()
    assert decoded[0][1][0, 0] == (cond * pair).sum() != wrong


def test_guard_rolls_back_to_a_verified_prefix(monkeypatch):
    k = [2]*6
    src = factors(k, range(6), [(i, (i+1)%6) for i in range(6)])
    monkeypatch.setattr(mod, "_MAX_REVERSE", 0)
    _, _, _, trace = verify(k, range(6), src, set(range(6)))
    assert trace["rollback"] and 0 < len(trace["order"]) < 5


def test_large_fractions_do_not_invalidate_other_components():
    k = [2]*3
    src = factors(k, range(3), [])
    src[0,][0] = F(1, 2**5000)
    left, _, _, trace = verify(k, range(3), src, {0, 1, 2})
    assert left == [0] and trace["skipped"] == [{"v": 0, "reason": "fraction_bits"}]


def test_zero_query_and_single_vertex():
    k = [3]
    _, _, d, tr = verify(k, [0], factors(k, [0], []), set())
    assert tr["scale"] == "1" and not d


@pytest.mark.parametrize("bad", ["scope", "state", "shape", "value", "float", "limit"])
def test_reject_invalid_data(bad):
    k = [2, 3]
    src = factors(k, range(2), [(0, 1)])
    if bad == "scope":
        src[1, 0] = src.pop((0, 1)).T
    if bad == "shape":
        src[0, 1] = src[0, 1].T
    if bad == "value":
        src[1,][1] = F(0)
    if bad == "float":
        src[0, 1] = src[0, 1].astype(float)
    with pytest.raises(ValueError):
        mod.reduce(k, [0, 1], src, {2} if bad == "state" else {0},
                   limit=-1 if bad == "limit" else None)
