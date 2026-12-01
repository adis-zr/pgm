"""Exact identity substitution versus frozen I and independent finite sums."""
import ast
from collections import deque
from copy import deepcopy
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations, product
import json
from math import inf, prod
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

from pgm.algorithms.block import support_closure as C
from pgm.algorithms.structural import closure_scout as S
from pgm.planning.features import PlanningRefused


FROZEN = '5cbfc86e7d4b0aa36b7eb6aab413c15a7bd6edf5'
FROZEN_SHA = 'f04768a4e7843b932b7df82223d14e44014397282f94a19adc688ad7cb116176'


@pytest.fixture(autouse=True)
def clocks(monkeypatch):
    monkeypatch.setattr(C, 'tnow', lambda: 1.)
    monkeypatch.setattr(S, 'time', SimpleNamespace(monotonic=lambda: 1.))


@pytest.fixture(scope='module')
def legacy():
    root = Path(__file__).resolve().parents[1]
    source = subprocess.check_output(['git', 'show', FROZEN + ':src/pgm/algorithms/block/support_closure.py'], cwd=root)
    assert sha256(source).hexdigest() == FROZEN_SHA
    node = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == 'quotient')
    namespace = dict(F=F, product=product, combinations=combinations, deque=deque,
        prod=prod, inf=inf, ZeroEvidence=C.ZeroEvidence, ClosureRefused=C.ClosureRefused,
        tnow=lambda: C.tnow())
    exec(compile(ast.Module(body=[node], type_ignores=[]), '<frozen-I-quotient>', 'exec'), namespace)
    return namespace['quotient']


def compare_quotient(legacy, domains, factors, detect=True):
    before = deepcopy((domains, factors))
    old = legacy(domains, factors, detect, 10.)
    new = C.quotient(domains, factors, detect, 10.)
    assert (domains, factors) == before
    assert new[:3] == old[:3]
    for key, value in old[3].items():
        if key != 'exact_local_entry_checks': assert new[3][key] == value
    assert (new[3]['exact_local_entry_checks'] + new[3]['identity_substitution_domain_entries']
            == old[3]['exact_local_entry_checks'])
    return new


def weight(model, states):
    if any(states[v] != a for v, a in model.get('evidence', {}).items()): return F(0)
    result = F(1)
    for factor in model['factors']:
        index = 0
        for v in factor['scope']: index = index * model['cards'][v] + states[v]
        result *= factor['values'][index]
    return result


def truth(model, closure):
    """Original and reduced full weights, Z and every decoded numerator."""
    original = {a: weight(model, a) for a in product(*(range(k) for k in model['cards']))}
    reduced = closure['reduced_model']
    after = {a: weight(reduced, a) for a in product(*(range(k) for k in reduced['cards']))}
    lifted = {}
    for a in after:
        decoded = []
        for v in range(len(model['cards'])):
            rep, mapping = closure['decoders'][v]
            state = None if rep is None else closure['rep_states'][rep][a[closure['rid'][rep]]]
            decoded.append(mapping[state])
        lifted[a] = tuple(decoded)
        assert original[lifted[a]] == closure['scalar'] * after[a]
    assert len(set(lifted.values())) == len(lifted)
    assert {a for a, w in original.items() if w} == {lifted[a] for a, w in after.items() if w}
    z = sum(original.values(), F(0)); zr = sum(after.values(), F(0))
    assert z == closure['scalar'] * zr
    queries = [(v, s) for v, k in enumerate(model['cards']) for s in range(k)]
    qix = {(v, s): j for j, (v, s) in enumerate((v, s) for v, k in enumerate(reduced['cards']) for s in range(k))}
    rows = {}
    for j, (v, s) in enumerate(queries):
        left = sum((w for a, w in original.items() if a[v] == s), F(0))
        right = sum((w for a, w in after.items() if lifted[a][v] == s), F(0))
        assert left == closure['scalar'] * right
    assert C.decode_rows(closure, model['cards'], model.get('evidence', {}), queries, qix, {}, [], False) == ({}, [])
    assert 'positive_mass_witness' not in closure and 'positive_mass_witness' not in closure['stats']
    if z:
        for coordinate, j in qix.items():
            v, s = coordinate
            p = sum((w for a, w in after.items() if a[v] == s), F(0)) / zr
            rows[j] = dict(lo=p, hi=p, point=p, guarantee='EXACT')
        answers, failed = C.decode_rows(closure, model['cards'], model.get('evidence', {}), queries, qix, rows, [], True)
        assert not failed and set(answers) == set(range(len(queries)))
        for j, (v, s) in enumerate(queries):
            p = sum((w for a, w in original.items() if a[v] == s), F(0)) / z
            assert answers[j]['lo'] == answers[j]['hi'] == answers[j]['point'] == p
    return z


def compare_closure(monkeypatch, legacy, model, max_rounds=50):
    before = deepcopy(model)
    new = C.compile_closure(model, 10., 64 << 20, max_rounds=max_rounds)
    def old_quotient(*args, **kwargs):
        d, f, m, stats = legacy(*args, **kwargs)
        stats.update(identity_substitution_factors=0, identity_substitution_rows=0,
                     identity_substitution_domain_entries=0)
        return d, f, m, stats
    with monkeypatch.context() as patch:
        patch.setattr(C, 'quotient', old_quotient)
        old = C.compile_closure(model, 10., 64 << 20, max_rounds=max_rounds)
    assert model == before
    assert {k: v for k, v in new.items() if k != 'stats'} == {k: v for k, v in old.items() if k != 'stats'}
    for key in ('rounds', 'deleted_states', 'fixed_nonobserved_variables', 'bijection_relations',
                'cycle_removed_states', 'live_bytes_estimate', 'byte_ceiling'):
        assert new['stats'][key] == old['stats'][key]
    proof = new['stats']['substitution_proof']
    assert proof['exact_entry_comparisons'] == new['stats']['exact_local_entry_checks']
    assert proof['exact_entry_comparisons'] + proof['identity_domain_entries'] == old['stats']['exact_local_entry_checks']
    truth(model, new)
    return new


def factor(cards, scope, allowed=lambda a: True, value=lambda a: 1):
    return dict(scope=scope, values=[F(value(a)) if allowed(a) else F(0)
        for a in product(*(range(cards[v]) for v in scope))])


@pytest.mark.parametrize('sparse', [False, True])
def test_identity_has_no_cartesian_replay_and_fresh_weight_preserving_copy(monkeypatch, legacy, sparse):
    domains = {0: {0, 1}, 1: {0, 1, 2}}
    rows = {a: F(1+2*a[0]+a[1], 7) for a in product(range(2), range(3)) if not sparse or a != (1, 2)}
    expected = legacy(domains, [((0, 1), rows)], False, 10.)
    monkeypatch.setattr(C, 'product', lambda *args: pytest.fail('identity substitution replayed a Cartesian domain'))
    actual = C.quotient(domains, [((0, 1), rows)], False, 10.)
    assert actual[:3] == expected[:3]
    copy = actual[1][0][1]
    assert copy is not rows and all(copy[a] is w for a, w in rows.items())
    assert actual[3]['exact_local_entry_checks'] == 0
    assert actual[3]['identity_substitution_factors'] == 1
    assert actual[3]['identity_substitution_rows'] == len(rows)
    assert actual[3]['identity_substitution_domain_entries'] == 6
    copy[(0, 0)] = F(99)
    assert rows[(0, 0)] != 99
    rows[(1, 1)] = F(88)
    assert copy[(1, 1)] != 88


def test_identity_still_filters_direct_rows_outside_current_domains(legacy):
    domains = {0: {1, 2}, 1: {0, 1}}
    rows = {a: F(1+3*a[0]+a[1]) for a in product(range(4), range(2))}
    new = compare_quotient(legacy, domains, [((0, 1), rows)], False)
    assert set(new[1][0][1]) == set(product((1, 2), range(2)))
    assert new[3]['removed_inconsistent_rows'] == 4
    assert new[3]['identity_substitution_domain_entries'] == 4
    with pytest.raises(C.ZeroEvidence): C.quotient(domains, [((0,), {(0,): F(1)})], False, 10.)


class TupleKey(tuple): pass
class IntState(int): pass


@pytest.mark.parametrize('key', [(False,), (0.,), (IntState(0),), TupleKey((0,))])
def test_noncanonical_equal_keys_keep_legacy_normalization(legacy, key):
    new = compare_quotient(legacy, {0: {0, 1}}, [((0,), {key: F(2), (1,): F(3)})], False)
    assert new[3]['identity_substitution_factors'] == 0
    assert new[3]['exact_local_entry_checks'] == 2
    assert all(type(a) is tuple and all(type(x) is int for x in a) for a in new[1][0][1])


@pytest.mark.parametrize('state', [False, 0., IntState(0)])
def test_noncanonical_domain_states_keep_legacy_reconstructed_key_types(legacy, state):
    new = compare_quotient(legacy, {0: {state, 1}}, [((0,), {(0,): F(2), (1,): F(3)})], False)
    assert new[3]['identity_substitution_factors'] == 0
    assert new[3]['exact_local_entry_checks'] == 2
    key = next(a for a in new[1][0][1] if a == (0,))
    assert type(key[0]) is type(state)


def test_malformed_arity_uses_original_refusal(legacy):
    for quotient in (legacy, C.quotient):
        with pytest.raises(AssertionError): quotient({0: {0, 1}}, [((0,), {(0, 7): F(2)})], False, 10.)


def test_reversed_axes_still_enumerate_and_canonicalize(legacy, monkeypatch):
    domains = {0: {0, 1}, 1: {0, 1, 2}}
    rows = {a: F(1+2*a[0]+a[1]) for a in product(range(3), range(2))}
    visits = []
    def counted(*axes):
        for a in product(*axes): visits.append(a); yield a
    monkeypatch.setattr(C, 'product', counted)
    new = compare_quotient(legacy, domains, [((1, 0), rows)], False)
    assert len(visits) == new[3]['exact_local_entry_checks'] == 6
    assert new[3]['identity_substitution_factors'] == 0


def test_cycle_restricted_identity_root_keeps_membership_filter(legacy):
    domains = {v: set(range(4)) for v in range(3)}
    equal = {(a, a): F(a+2) for a in range(4)}
    permutation = (0, 1, 3, 2)
    fs = [((0, 1), equal), ((1, 2), dict(equal)),
          ((0, 2), {(a, permutation[a]): F(a+3) for a in range(4)}),
          ((0,), {(a,): F(a+5) for a in range(4)})]
    new = compare_quotient(legacy, domains, fs)
    assert new[0] == {0: {0, 1}} and new[3]['cycle_removed_root_states'] == 2
    assert new[1][-1][1] == {(0,): F(5), (1,): F(6)}
    assert new[3]['identity_substitution_factors'] == 1
    assert new[3]['identity_substitution_rows'] == 2
    assert new[3]['removed_inconsistent_rows'] == 8


def test_duplicate_occurrences_constants_and_scalars_remain_distinct(legacy):
    rows = {(0,): F(2, 3), (1,): F(5, 7)}
    fs = [((0,), rows), ((0,), rows), ((0,), {(0,): F(7), (1,): F(7)}), ((), {(): F(2, 3)})]
    new = compare_quotient(legacy, {0: {0, 1}}, fs)
    assert len(new[1]) == 2 and new[1][0][1] is not new[1][1][1]
    assert new[3]['constant_factors'] == 2 and F(new[3]['constant_multiplier']) == F(14, 3)
    assert new[3]['identity_substitution_factors'] == 4


def models():
    cards = [3, 2, 2]
    relation = factor(cards, (2, 1), lambda a: a[0] == 1-a[1], lambda a: 2+3*a[0])
    weighted = dict(cards=cards, evidence={0: 1}, factors=[relation, deepcopy(relation),
        factor(cards, (2, 0, 1), value=lambda a: F(1+2*a[0]+3*a[1]+5*a[2], 7)),
        dict(scope=(0,), values=list(map(F, [2, 3, 5]))), dict(scope=(), values=[F(7, 11)])])
    cards = [2, 2, 2]
    multiround = dict(cards=cards, evidence={}, factors=[
        factor(cards, (0, 1), lambda a: a[0] == a[1], lambda a: 2+a[0]),
        factor(cards, (2, 1, 0), lambda a: a[1] != a[2] or a[0] == a[2], lambda a: 1+3*a[0]+2*a[1]+a[2])])
    return [weighted, multiround,
        dict(cards=[2, 2], evidence={}, factors=[dict(scope=(0, 1), values=list(map(F, [2, 4, 3, 6])))]),
        dict(cards=[2, 2], evidence={}, factors=[dict(scope=(0, 1), values=list(map(F, [2, 0, 0, 3])))]),
        dict(cards=[2, 3], evidence={0: 1}, factors=[]),
        dict(cards=[], evidence={}, factors=[dict(scope=(), values=[F(2, 3)])])]


@pytest.mark.parametrize('model', models())
def test_full_closure_weight_decoder_mass_and_selected_publication(monkeypatch, legacy, model):
    compare_closure(monkeypatch, legacy, model)


def test_relation_exposure_still_requires_three_rounds(monkeypatch, legacy):
    model = models()[1]
    before = deepcopy(model)
    for rounds in (0, 1, 2):
        with pytest.raises(C.ClosureRefused, match='no fixed point'):
            C.compile_closure(model, 10., 64 << 20, max_rounds=rounds)
        assert model == before
    cl = compare_closure(monkeypatch, legacy, model, max_rounds=3)
    assert cl['stats']['rounds'] == 3
    assert [t['quotient']['bijection_relations'] for t in cl['stats']['trace']] == [1, 1, 0]


def test_opposite_parity_identity_closure_is_not_a_positive_mass_witness(monkeypatch, legacy):
    cards = [2] * 3
    model = dict(cards=cards, evidence={}, factors=[factor(cards, (0, 1, 2),
        lambda a, parity=p: sum(a) % 2 == parity) for p in (0, 1)])
    cl = compare_closure(monkeypatch, legacy, model)
    assert cl['identity'] and cl['stats']['rounds'] == 1
    assert cl['stats']['substitution_proof']['identity_factors'] == 2
    assert cl['stats']['exact_local_entry_checks'] == 0 and truth(model, cl) == 0


@pytest.mark.parametrize('model', [
    dict(cards=[2], evidence={}, factors=[dict(scope=(0,), values=[F(0), F(0)])]),
    dict(cards=[2], evidence={0: 1}, factors=[dict(scope=(0,), values=[F(2), F(0)])]),
    dict(cards=[2], evidence={}, factors=[dict(scope=(), values=[F(0)])]),
])
def test_exact_zero_remains_atomic(monkeypatch, legacy, model):
    before = deepcopy(model)
    for quotient in (C.quotient, legacy):
        with monkeypatch.context() as patch:
            patch.setattr(C, 'quotient', quotient)
            with pytest.raises(C.ZeroEvidence): C.compile_closure(model, 10., 64 << 20)
    assert model == before


def test_late_negative_source_is_still_validated_before_any_identity_substitution(monkeypatch):
    model = dict(cards=[2, 2], evidence={}, factors=[dict(scope=(0,), values=[F(2), F(3)]),
        dict(scope=(1,), values=[F(1), F(-1)])])
    before = deepcopy(model)
    monkeypatch.setattr(C, 'quotient', lambda *a, **k: pytest.fail('source validation was bypassed'))
    with pytest.raises(ValueError, match='negative'): C.compile_closure(model, 10., 64 << 20)
    assert model == before


def test_same_per_factor_deadline_cutoff_with_no_partial_return(monkeypatch, legacy):
    fs = [((0,), {(0,): F(2), (1,): F(3)}), ((1,), {(0,): F(4), (1,): F(5)})]
    before = deepcopy(fs)
    for quotient in (legacy, C.quotient):
        calls = []
        def now(): calls.append(None); return 1. if len(calls) == 1 else 10.
        monkeypatch.setattr(C, 'tnow', now)
        with pytest.raises(C.ClosureRefused, match='during substitution'):
            quotient({0: {0, 1}, 1: {0, 1}}, fs, False, 10.)
        assert len(calls) == 2 and fs == before


def test_completed_identity_round_cannot_escape_later_global_expiry(monkeypatch):
    model = models()[2]; before = deepcopy(model)
    quotient = C.quotient; clock = {'now': 1.}
    def finish_then_expire(*a, **k):
        result = quotient(*a, **k); assert result[3]['identity_substitution_factors'] > 0
        clock['now'] = 10.; return result
    monkeypatch.setattr(C, 'tnow', lambda: clock['now'])
    monkeypatch.setattr(C, 'quotient', finish_then_expire)
    with pytest.raises(C.ClosureRefused, match='materialising the reduced tables'):
        C.compile_closure(model, 10., 64 << 20)
    assert model == before


def test_unchanged_workspace_ceiling_at_exact_and_one_byte_below(monkeypatch, legacy):
    model = models()[2]; before = deepcopy(model)
    cl = compare_closure(monkeypatch, legacy, model)
    required = cl['stats']['live_bytes_estimate']
    exact = C.compile_closure(model, 10., required)
    assert exact['reduced_model'] == cl['reduced_model']
    with pytest.raises(C.ClosureRefused, match='ceiling|estimate'):
        C.compile_closure(model, 10., required - 1)
    assert model == before


def test_sparse_large_cartesian_proof_has_bounded_counter_and_no_false_constant(monkeypatch):
    domains = {v: {0, 1} for v in range(128)}
    scope = tuple(domains); row = (0,) * len(scope)
    monkeypatch.setattr(C, 'product', lambda *args: pytest.fail('huge Cartesian replay'))
    result = C.quotient(domains, [(scope, {row: F(1)})], False, 10.)
    assert result[1] == [(scope, {row: F(1)})]
    assert result[3]['constant_factors'] == 0
    assert result[3]['identity_substitution_domain_entries'] is None
    assert result[3]['identity_substitution_rows'] == result[3]['identity_substitution_factors'] == 1
    assert len(json.dumps(result[3], allow_nan=False)) < 1024


@pytest.mark.parametrize('kind', ['identity', 'legacy', 'mixed'])
def test_scout_certificate_transports_actual_and_identity_proof_separately(kind):
    factors = []
    if kind != 'legacy': factors.append(dict(scope=(0,), values=[F(2), F(3)]))
    if kind != 'identity': factors.append(dict(scope=(1, 0), values=list(map(F, [1, 2, 3, 4, 5, 7]))))
    model = dict(cards=[2, 3], evidence={}, factors=factors)
    result = S.reduce(model, deadline=10., byte_ceiling=64 << 20)
    proof = result['certificate']['substitution_proof']
    assert proof == result['stats']['substitution_proof'] and proof is not result['stats']['substitution_proof']
    assert proof['exact_entry_comparisons'] == (0 if kind == 'identity' else 6)
    assert proof['identity_domain_entries'] == (0 if kind == 'legacy' else 2)
    assert result['certificate']['exact_local_entry_checks'] == proof['exact_entry_comparisons']
    assert result['certificate']['rule'] == 'w(D(y)) = scalar * w_reduced(y); the positive scalar cancels in marginals'
    assert result['certificate']['positive_mass'] == 'not established by a nonempty support closure'
    assert 'positive_mass_witness' not in result
    json.dumps(result['certificate'], allow_nan=False)


def test_scout_failure_cannot_return_an_identity_certificate(monkeypatch):
    model = models()[2]; before = deepcopy(model)
    monkeypatch.setattr(C, 'tnow', lambda: 10.)
    with pytest.raises(PlanningRefused) as error:
        S.reduce(model, deadline=10., byte_ceiling=64 << 20)
    assert error.value.kind == 'DEADLINE' and model == before
