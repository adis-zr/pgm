"""Development controls. Build the sampler with make -C research/fm45 first."""
from fractions import Fraction as F
from itertools import combinations, product
import json
from math import prod
from pathlib import Path
from random import Random
import subprocess
import sys

import numpy as np
import pytest

from research.campaigns.hp import hp_gen
from research.fm44.geometry import centered
from research.fm45 import families, oracle45, replay45
from research.fm45.verifygap import verify_gap

HERE = Path(__file__).resolve().parent


def regional_gap(cards, groups, tables):
    """Build the entire random-scan transition matrix directly from joint weights."""
    states = list(product(*(range(k) for k in cards)))
    masses = [prod(table[tuple(x[i] for i in scope)] for scope, table in tables.items())
              for x in states]
    z = sum(masses)
    pi = np.array([float(w/z) for w in masses])
    P = np.zeros((len(states), len(states)))
    for group in groups:
        outside = set(range(len(cards))) - set(group)
        for i, x in enumerate(states):
            destinations = [j for j, y in enumerate(states) if all(x[v] == y[v] for v in outside)]
            assert len(destinations) == prod(cards[v] for v in group)
            total = sum(masses[j] for j in destinations)
            for j in destinations:
                P[i, j] += float(masses[j]/total/len(groups))
    np.testing.assert_allclose(P.sum(axis=1), 1, rtol=0, atol=1e-14)
    sym = np.sqrt(pi[:, None]/pi[None, :])*P
    np.testing.assert_allclose(sym, sym.T, rtol=0, atol=1e-14)
    spectrum = np.linalg.eigvalsh(sym)
    assert abs(spectrum[-1]-1) < 1e-12 and spectrum[0] >= -1e-12
    return 1-spectrum[-2]


@pytest.mark.parametrize('groups', [
    [(0, 1), (2, 3), (4,)],
    [(4, 1, 0), (2, 3)],
    [(4, 2, 3, 0), (1,)],
])
@pytest.mark.parametrize('seed,heavy', [(451, False), (452, False), (453, True)])
def test_regional_spectrum(tmp_path, monkeypatch, groups, seed, heavy):
    # Resolve the same bare geometry import as the engine CLI.
    monkeypatch.syspath_prepend(str(HERE.parent/'fm44'))
    from research.fm45.gap45 import construct

    rng = Random(seed)
    cards = [2, 3, 2, 2, 2]
    owner = {v: r for r, group in enumerate(groups) for v in group}
    tables = {(i,): np.array([F(rng.randint(2, 11)) for _ in range(k)], object)
              for i, k in enumerate(cards)}
    # Keep strong internal edges. A single strong cross-region edge exercises
    # the omission branch, with all remaining cross-region edges weak.
    omitted = tuple(sorted((groups[0][0], groups[1][0])))
    for i, j in combinations(range(len(cards)), 2):
        t = np.empty((cards[i], cards[j]), object)
        for a, b in np.ndindex(t.shape):
            if owner[i] == owner[j]:
                t[a, b] = F(rng.randint(1, 20))
            elif heavy and (i, j) == omitted:
                t[a, b] = F(2 if a == b else 1)
            else:
                t[a, b] = F(rng.randint(97, 103), 100)
        tables[i, j] = t
    numerical = regional_gap(cards, groups, tables)
    scalar = {s: dict(np.ndenumerate(t)) for s, t in tables.items()}
    path = tmp_path/'gram.npz'
    for mode in ('plain', 'sharp'):
        margin, proof, witness, stats = construct(cards, groups, centered(tables), mode)
        assert stats['removed'] == int(heavy)
        np.savez(path, **witness)
        verified = verify_gap(cards, scalar, groups, path, proof)
        assert verified == margin > 0
        assert float(verified/len(groups)) <= numerical + 1e-12


@pytest.mark.parametrize('variables,answers,decoders', [('all', 60, 13), ('0,6,9,18,20', 14, 4)])
def test_fringe_replay(tmp_path, variables, answers, decoders):
    path, record, witness = tmp_path/'fringe.uai', tmp_path/'result.json', tmp_path/'proof.npz'
    hp_gen.write(str(path), families.fringe('dev-test-live', 6))
    subprocess.run([sys.executable, HERE/'engine.py', path, '--route', 'pac', '--method', 'sharp',
                    '--variables', variables, '--seed', '45006', '--budget', '7',
                    '--witness', witness, '--output', record], check=True, timeout=15)
    d = json.loads(record.read_bytes())
    assert d['complete'] and d['published'] == answers, d.get('reason', d['outcome'])
    replay = replay45.replay(path, record, witness)
    assert replay['status'] == 'PASS' and replay['eliminated'] == 13
    assert replay['decoders'] == decoders and replay['K'] == answers

    # Compare every original-state probability against independent exact
    # integer elimination. This checks one fixed run, not the coverage level.
    truth = oracle45.solve(path, variables)
    assert truth['status'] == 'EXACT' and truth['points'].keys() == d['points'].keys()
    assert all(d['binding'][key] == value for key, value in truth['binding'].items())
    low, high = d['binding']['log2_Z_outer']
    assert F(2)**low <= F(truth['clamped_weight']) <= F(2)**high
    for v, probabilities in truth['points'].items():
        for actual, point, (lo, hi) in zip(probabilities, d['points'][v], d['boxes'][v], strict=True):
            assert lo <= F(actual)*d['scale'] <= hi
            assert abs(F(actual)-F(point, d['scale'])) <= F(1, 200)

    bad = tmp_path/'changed.json'
    bad.write_text(json.dumps(d | {'decoder_hash': '0'*64}))
    with pytest.raises(ValueError, match='decoder hash'):
        replay45.replay(path, bad, witness)
    # Bridge 18 depends on core sites 0 and 1. Observing at site 2 is invalid.
    other = next(r for r, g in enumerate(d['groups']) if 2 in g)
    labels = sorted([other if v == 18 else r, v, a] for r, v, a in d['labels'])
    bad.write_text(json.dumps(d | {'labels': labels}))
    with pytest.raises(ValueError, match='wrong decoder observer'):
        replay45.replay(path, bad, witness)
    path.with_suffix('.uai.evid').write_text('2 7 1 12 1\n')
    with pytest.raises(ValueError, match='input hash'):
        replay45.replay(path, record, witness)
