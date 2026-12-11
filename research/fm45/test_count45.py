"""Direct exact controls independent of the FM45 experiment generator."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations, product
import json
from math import comb
import os
from pathlib import Path
from random import Random
import subprocess
import sys

from gmpy2 import mpq, mpz
import pytest

if __package__ and '.' in __package__:
    from . import count45
else:
    import count45


def write(path, n, factors, evidence):
    text = ['MARKOV', str(n), ' '.join(['2']*n), str(len(factors))]
    for axes, _ in factors:
        text.append(' '.join(map(str, (len(axes), *axes))))
    for _, vals in factors:
        text.extend((str(len(vals)), ' '.join(map(str, vals))))
    path.write_text('\n'.join(text)+'\n')
    ev = [len(evidence), *(t for item in evidence.items() for t in item)]
    Path(str(path)+'.evid').write_text(' '.join(map(str, ev))+'\n')


def clique(flips, x='9', y='10'):
    factors = []
    for i, j in combinations(range(len(flips)), 2):
        axes = (i, j) if (i+j)%3 == 0 else (j, i)
        a, b = (x, y) if flips[i] == flips[j] else (y, x)
        factors.append((axes, (a, b, b, a)))
    return factors


def raw_counts(n, factors, evidence):
    tables = [(s, list(map(F, vals))) for s, vals in factors]
    totals = {str(v): [F(0), F(0)] for v in range(n) if v not in evidence}
    z = F(0)
    for state in product(range(2), repeat=n):
        if any(state[v] != x for v, x in evidence.items()):
            continue
        w = F(1)
        for s, vals in tables:
            off = 0
            for v in s:
                off = 2*off + state[v]
            w *= vals[off]
        z += w
        for v, row in totals.items():
            row[state[int(v)]] += w
    return z, {v: [str(x/z) for x in row] for v, row in totals.items()}


def test_reversed_signed_rational_table_vs_full_enumeration(tmp_path):
    rng = Random(937)
    path = tmp_path/'integer.uai'
    for n in range(1, 9):
        for trial in range(4):
            labels = [rng.randrange(2) for _ in range(n)]
            labels[0] = trial % 2
            factors = clique(labels, '0.375', '19/23')
            factors.extend([((), ('4/9',)), ((0,), ('1e-3', '5/8'))])
            for v in range(n):
                factors.append(((v,), (F(v+3, n+9), F(rng.randint(1, 7), v+2))))
            rng.shuffle(factors)
            fixed = {v: rng.randrange(2) for v in range(n)
                     if trial == 3 or (trial and rng.random() < .4)}
            write(path, n, factors, fixed)
            a = count45.solve(path)
            z, truth = raw_counts(n, factors, fixed)
            assert a['status'] == 'EXACT' and a['positive_mass_witness']
            assert a['binding']['model_sha256'] == sha256(path.read_bytes()).hexdigest()
            assert a['binding']['evidence_sha256'] == sha256(Path(str(path)+'.evid').read_bytes()).hexdigest()
            assert a['points'] == truth
            assert F(a['clamped_weight']) == F(a['mass_scale'])*F(a['integer_mass']) == z
            assert a['flips'] == [t ^ labels[0] for t in labels]
            if truth:
                v = next(iter(truth))
                sub = count45.solve(path, v)
                assert sub['points'] == {v: truth[v]}
                assert F(sub['clamped_weight']) == z


def test_clamped_pairs_and_omitted_unaries(tmp_path):
    path = tmp_path/'small.uai'
    write(path, 3, clique([0, 0, 0], '1/3', '2/3'), {0: 0, 1: 1})
    a = count45.solve(path)
    assert a['points'] == {'2': ['1/2', '1/2']}
    assert a['clamped_weight'] == '8/27'
    for query in ('0', '2,2', '4', '-1'):
        assert count45.solve(path, query)['status'] == 'REFUSED'


@pytest.mark.parametrize('bad', ['flat', 'cycle', 'axis', 'scaled', 'duplicate', 'missing', 'zero'])
def test_broken_graph_or_table_refused_even_on_observed_edge(tmp_path, bad):
    path = tmp_path/'bad.uai'
    factors = clique([0, 1, 0, 1])
    axes, vals = factors[0]
    if bad == 'flat':
        factors[0] = axes, (1, 1, 1, 1)
    elif bad == 'cycle':
        factors[0] = axes, (9, 10, 10, 9)
    elif bad == 'axis':
        factors[0] = axes, (10, 9, 10, 9)
    elif bad == 'scaled':
        factors[0] = axes, (20, 18, 18, 20)
    elif bad == 'duplicate':
        factors.append((axes[::-1], vals))
    elif bad == 'missing':
        factors[0] = ((0,), (1, 2))
    elif bad == 'zero':
        factors[0] = axes, (10, 9, 9, 0)
    write(path, 4, factors, {0: 0, 1: 1})
    a = count45.solve(path)
    assert a['status'] == 'REFUSED' and 'points' not in a and 'clamped_weight' not in a


def test_192_closed_form_with_small_python_digit_limit(tmp_path):
    """Identical oriented unaries permit direct binomial moments without DP."""
    n = 192
    path = tmp_path/'large.uai'
    out = tmp_path/'large.json'
    labels = [int(i%5 in (2, 4)) for i in range(n)]
    factors = clique(labels)
    factors += [((i,), (3, 2) if labels[i] else (2, 3)) for i in range(n)]
    write(path, n, factors, {0: 1})
    subprocess.run([sys.executable, str(Path(count45.__file__)), str(path), '--output', str(out)],
                   env=dict(os.environ, PYTHONINTMAXSTRDIGITS='640'), check=True, timeout=40)
    a = json.loads(out.read_bytes())
    assert a['status'] == 'EXACT' and a['rows'] == n and a['work']['checked_edges'] == comb(n, 2)
    assert len(a['clamped_weight']) > 4300
    z, free_ones = mpz(0), mpz(0)
    for k in range(n):
        d = (k+1)*(n-k-1)
        value = (mpz(comb(n-1, k)) * 2**(n-k-1) * 3**(k+1)
                 * mpz(9)**(comb(n, 2)-d) * mpz(10)**d)
        z += value
        free_ones += k*value
    assert mpq(a['clamped_weight']) == z == mpq(a['mass_scale'])*mpz(a['integer_mass'])
    p = mpq(free_ones, (n-1)*z)
    assert set(a['points']) == {str(i) for i in range(1, n)}
    for i in range(1, n):
        expected = [1-p, p] if not labels[i] else [p, 1-p]
        assert list(map(mpq, a['points'][str(i)])) == expected
