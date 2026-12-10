"""FM44 discovery checks. Run after make -C research/fm44.

Only tiny models are generated here. Exact identities and deterministic controls
are distinct from finite-seed tests, which cannot establish a tail probability.
"""
from collections import Counter
from fractions import Fraction as F
from itertools import combinations, product
import json
import math
from pathlib import Path
from random import Random
import sys
from unittest.mock import patch

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import geometry as geo
import solve as engine
import truth


def model(tmp_path, cards, factors, evidence=()):
    path = tmp_path / "tiny.uai"
    rows = ["MARKOV", str(len(cards)), " ".join(map(str, cards)), str(len(factors))]
    for scope, vals in factors:
        rows.append(" ".join(map(str, [len(scope), *scope])))
    for scope, vals in factors:
        rows.append(" ".join(map(str, [len(vals), *vals])))
    path.write_text("\n".join(rows) + "\n")
    ev = [len(evidence), *(x for pair in evidence for x in pair)]
    Path(str(path) + ".evid").write_text(" ".join(map(str, ev)))
    return path


def run(path, *options):
    output = path.with_suffix(".json")
    with patch.object(sys, "argv", ["solve.py", str(path), "--output", str(output), *options]):
        engine.main()
    return json.loads(output.read_bytes())


def validate(record, path, variables=None):
    exact = truth.solve(path, method="brute")
    assert exact["status"] == "EXACT"
    assert record["complete"] and record["positive_mass_witness"]
    for key, digest in exact["binding"].items():
        assert record["binding"][key] == digest
    lo, hi = record["binding"]["log2_Z_outer"]
    assert F(2)**lo <= F(exact["clamped_weight"]) <= F(2)**hi
    targets = set(exact["points"]) if variables is None else set(map(str, variables))
    assert targets == set(record["boxes"]) == set(record["points"])
    assert record["variables"] == sorted(map(int, targets))
    assert record["published"] == record["K"] == sum(len(exact["points"][i]) for i in targets)
    scale = record["scale"]
    assert scale == geo.ONE
    for i in targets:
        assert sum(record["points"][i]) == scale
        for (l, h), p, v in zip(record["boxes"][i], record["points"][i],
                                exact["points"][i], strict=True):
            assert 0 <= l <= p <= h <= scale
            assert l <= scale * F(v) <= h
            assert F(max(h-p, p-l), scale) <= F(record["request"]["epsilon"])
    return exact


@pytest.mark.parametrize("seed", range(24))
def test_split_random_asymmetric_odd_and_even(tmp_path, seed):
    # The odd edge, evidence, duplicate occurrences and orientation vary independently.
    rng = Random(seed)
    n = 5 + seed % 4
    k = [2] * n
    m = n // 2
    E = [(i, j) for i in range(m) for j in range(m, n)]
    if seed & 1:
        E.append((1, 0))
    scopes = [(), *((i,) for i in range(n)), (m, 0)]
    scopes += [s if rng.getrandbits(1) else s[::-1] for s in E]
    factors = [(s, [F(rng.randrange(1, 64), rng.randrange(1, 16))
                    for _ in range(2**len(s))]) for s in scopes]
    ev = [(m, 1)] if seed % 3 == 0 else []
    path = model(tmp_path, k, factors, ev)
    full = run(path, "--delta", "0")
    assert full["route"] == "split"
    validate(full, path)
    sparse = run(path, "--variables", f"0,{n-1}", "--delta", "0")
    validate(sparse, path, [0, n-1])
    assert sparse["response_visits"] <= full["response_visits"]


def test_tiny_nonzero_singleton_below_float_range(tmp_path):
    # Its state-one probability underflows binary64. Its upper bound stays positive.
    table = [2**86, 2**86, F(1, 2**86), F(1, 2**86)]
    path = model(tmp_path, [2]*8, [((0, j), table) for j in range(1, 8)])
    result = run(path, "--delta", "0")
    exact = validate(result, path)
    p = F(exact["points"]["0"][1])
    assert p == F(1, 1 + 2**1204) and float(p) == 0
    assert result["points"]["0"][1] == 0 < result["boxes"]["0"][1][1]


def triangle(tmp_path):
    return model(tmp_path, [2]*3, [((0,), [2, 1]), ((1, 0), [2, 1, 1, 2]),
                 ((0, 2), [2, 1, 1, 2]), ((2, 1), [F(3, 2), 1, 1, F(3, 2)])])


def test_strict_triangle_extension(tmp_path):
    path = triangle(tmp_path)
    k, free, tabs, _ = geo.read(path)
    A, I, features = geo.embed(k, [(i,) for i in free], geo.centered(tabs))
    initial, _ = geo.propose(A, I, features, 0)
    assert geo.check(A, I, features, initial)[0] < 0
    x, y = math.log(2), math.log(1.5)
    assert math.sqrt(8*x*x + y*y) > 2 > 2*math.sqrt(2)*x
    # Lift only the contrast direction on the first site.
    b = np.array([1., -1.]) / math.sqrt(2)
    M = A / geo.ONE
    M[:2, :2] += y*np.outer(b, b)
    l, U = np.linalg.eigh(M)
    L = U*np.sqrt(l-l[0])
    R = U*np.sqrt(l[-1]-l)
    m, _ = geo.check(A, I, features, (L, R))
    assert .0197 < m <= 1 - math.sqrt(2)*x
    assert geo.check(A, I, features, (L, 0*R))[0] <= 0
    for bad in [np.full_like(L, np.nan), L.astype("f"), 10*L]:
        with pytest.raises(ValueError):
            geo.check(A, I, features, (bad, R))
    exact = validate(run(path, "--delta", "0"), path)
    assert F(exact["clamped_weight"]) == F(69, 2)
    assert [F(exact["points"][str(i)][0]) for i in free] == [F(2, 3), F(13, 23), F(13, 23)]


def test_selected_clock_and_harmonic_product():
    X = list(product(range(2), repeat=3))
    # Integer weights, including the scalar needed to clear the 3/2 factor.
    w = np.array([2**((i==0)+(i==j)+(i==k)) * (2 + (j==k)) for i,j,k in X])
    assert w.sum() == 69
    pi = w / w.sum()
    Q = []
    for i in range(3):
        same = np.array([[a[:i]+a[i+1:] == b[:i]+b[i+1:] for b in X] for a in X])
        Q.append((same*w) / (same@w)[:, None])
    scan = sum(Q) / 3
    spectrum = lambda P: np.linalg.eigvalsh(np.sqrt(pi[:, None]/pi[None, :])*P)
    g = 1 - spectrum(scan)[-2]
    eta = 3*g/(1+3*g)
    for i, q in enumerate(Q):
        # Sum over the nonselected updates between recorded visits.
        K = q @ np.linalg.solve(np.eye(8)-scan+q/3, q/3)
        np.testing.assert_allclose(pi@K, pi, atol=1e-14)
        np.testing.assert_allclose(K*pi[:, None], K.T*pi[None, :], atol=1e-14)
        assert spectrum(K)[0] >= -1e-14 and spectrum(K)[-2] <= 1-eta+1e-14
        for a in (0, 1):
            Y = q @ np.array([x[i]==a for x in X], float)
            if i == a == 0:
                np.testing.assert_allclose(Y[:4], [8/9, 2/3, 2/3, 1/3])
            mu = pi @ Y
            for tick in engine.BET:
                shift = tick / geo.ONE
                H = (Y+shift)/(mu+shift)
                Fbet = H/((1-eta)*H+eta)
                bound = np.exp(eta*(1-1/H))
                assert np.all(bound <= Fbet + 1e-14)
                # Exact finite-state expectation evaluated numerically, no samples.
                for M in (1, 2, 8, 32):
                    v = (pi*Fbet) @ np.linalg.matrix_power(K*Fbet, M-1)
                    assert v.sum() <= 1+1e-13
    # Naive iid betting is invalid for a sticky two-state chain.
    H = np.array([.5, 1.5])
    assert (.5*H) @ np.array([[.75,.25],[.25,.75]]) @ H > 1


def grouped(path, seed):
    rng = Random(seed)
    cards = [2, 3, 3, 2, 2]
    scopes = [(), *((i,) for i in range(5)), (0, 2)]
    scopes += [s if rng.getrandbits(1) else s[::-1] for s in combinations(range(5), 2)]
    factors = [(s, [F(100+rng.randrange(6), 101)
                    for _ in range(math.prod(cards[v] for v in s))]) for s in scopes]
    factors.append(((4, 0), [77, 2, 1, 89]))
    return model(path, cards, factors, [(1, seed % 3)])


@pytest.mark.parametrize("seed", range(5))
def test_grouped_pac_original_coordinates(tmp_path, seed):
    path = grouped(tmp_path, seed)
    result = run(path, "--seed", str(seed))
    assert result["route"] == "pac" and result["groups"] == [[0, 4], [2], [3]]
    validate(result, path)
    focused = run(path, "--variables", "4,2", "--seed", str(seed))
    validate(focused, path, [4, 2])
    assert focused["counts"][2] == 0 and all(r < 2 for r, _, _ in focused["labels"])
    separate = run(path, "--regions", "single")
    assert not separate["complete"] and separate["published"] == 0


def mt64(seed):
    # Independent reproduction of the standardized mt19937_64 recurrence.
    mask = 2**64-1
    x = [seed]
    for i in range(1, 312):
        x.append((6364136223846793005*(x[-1]^(x[-1] >> 62))+i) & mask)
    while True:
        for i in range(312):
            y = (x[i] & 0xffffffff80000000) | (x[(i+1)%312] & 0x7fffffff)
            z = x[(i+156)%312] ^ (y>>1) ^ (0xb5026f5aa96619e9 if y&1 else 0)
            x[i] = z
            z ^= (z >> 29) & 0x5555555555555555
            z ^= (z << 17) & 0x71d67fffeda60000
            z ^= (z << 37) & 0xfff7eee000000000
            yield z ^ (z >> 43)


def test_independent_chain_replay(tmp_path):
    path = grouped(tmp_path, 11)
    k, free, tabs, _ = geo.read(path)
    gr = [(0, 4), (2,), (3,)]
    arrays, labels, B = geo.compile_tables(k, gr, tabs, free)
    steps = 15000
    s = engine.Native(arrays, 11)
    try:
        s.run(steps, True)
        counts, sums = s.get()
    finally:
        s.close()
    # Recompute transition laws by conditioning the original integerized joint.
    _, _, _, factors, _ = truth.parse(path.read_bytes(), Path(str(path)+".evid").read_bytes())
    states = [list(product(*(range(k[i]) for i in g))) for g in gr]
    joint = {}
    for x in product(*(range(len(row)) for row in states)):
        z = {i: a for g, rows, t in zip(gr, states, x) for i, a in zip(g, rows[t])}
        mass = 1
        for scope, table in factors:
            idx = 0
            for i in scope:
                idx = k[i]*idx + z[i]
            mass *= int(table[idx])
        joint[x] = mass
    assert min(joint.values()) * (1<<B) >= sum(joint.values())
    laws = {}
    for x in joint:
        for r, states_r in enumerate(states):
            masses = [joint[x[:r]+(a,)+x[r+1:]] for a in range(len(states_r))]
            probs = [F(v, sum(masses)) for v in masses]
            responses = [sum(p for p, z in zip(probs, states_r) if z[gr[r].index(i)] == a)
                         for group, i, a in labels if group == r]
            laws[r, x] = (np.cumsum(probs), responses)
    gen = mt64(11)
    visits = [0]*len(gr)
    samples = [Counter() for _ in labels]
    x = (0,)*len(gr)
    for _ in range(steps):
        u = next(gen)
        while u < 2**64 % len(gr):
            u = next(gen)
        r = u % len(gr)
        cdf, ys = laws[r, x]
        v = F(next(gen)>>11, 2**53)
        a = next(a for a,p in enumerate(cdf) if v < p)
        x = x[:r]+(a,)+x[r+1:]
        visits[r] += 1
        if visits[r] <= counts[r]:
            for j, y in zip((j for j, lab in enumerate(labels) if lab[0]==r), ys, strict=True):
                samples[j][y] += 1
    assert counts == [max(cp for cp in engine.PLAN if cp<=v) for v in visits]
    for (r, _, _), vals, sums_j in zip(labels, samples, sums, strict=True):
        assert sum(vals.values()) == counts[r] > 0
        assert sums_j[0] == sum(int(y*engine.Q)*c for y,c in vals.items())
        for side in (0, 1):
            for h, shift in enumerate(engine.BET):
                total = sum(c*engine.Q/(F(shift, geo.ONE)+(y if side==0 else 1-y))
                            for y,c in vals.items())
                assert 0 <= sums_j[1+6*side+h]-total <= 12*counts[r]


def test_ambiguous_draw_withholds_everything(tmp_path):
    gen = mt64(4001)
    next(gen)
    p = F(next(gen)>>11, 2**53)
    path = model(tmp_path, [2], [((0,), [p, 1-p])])
    r = run(path, "--route", "pac")
    assert r["reason"] == "ambiguous transition"
    assert r["published"] == 0 and not r["points"] and not r["complete"]


@pytest.mark.parametrize("args", [("--variables", "1"), ("--variables", "2,2"),
                                  ("--delta", "0"), ("--route", "split")])
def test_refuse_bad_obligation(tmp_path, args):
    result = run(grouped(tmp_path, 3), *args)
    assert result["outcome"] == "REFUSED" and result["published"] == 0
    assert not result["points"] and not result["complete"]


@pytest.mark.parametrize("table", [[0,1,1,1], [1,1,1,-1], [1,2,3], [1,1,1,2**300]])
def test_refuse_invalid_or_unbounded_split(tmp_path, table):
    path = model(tmp_path, [2, 2], [((0, 1), table)])
    result = run(path, "--delta", "0")
    assert result["outcome"] == "REFUSED" and not result["complete"] and not result["points"]


def test_no_publication_with_wide_intervals():
    q = engine.Q
    n = engine.PLAN[0]
    sums = [[n*q//2]+[math.ceil(q/(.5+c/geo.ONE))*n for c in engine.BET]*2]*2
    r = engine.score([n], sums, [(0, 0, 0), (0, 0, 1)], F(n+1), geo.ONE//200, range(6))
    assert r["boxes"] == {0: [[0,geo.ONE],[0,geo.ONE]]}
    assert not r["complete"] and not r["points"]
