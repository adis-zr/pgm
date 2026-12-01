"""A completed GAC pass needs another round only when its quotient changes it."""
from copy import deepcopy
from fractions import Fraction as F
from itertools import combinations, product

import pytest

from pgm.algorithms.block import support_closure as C


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    monkeypatch.setattr(C, 'tnow', lambda: 1.)


def _factor(cards, scope, allowed, weight=lambda a: 1):
    return dict(scope=scope, values=[F(weight(a)) if allowed(a) else F(0)
        for a in product(*(range(cards[v]) for v in scope))])


def _assignments(model):
    return product(*(range(card) for card in model['cards']))


def _weight(model, assignment):
    if any(assignment[v] != state for v, state in model.get('evidence', {}).items()):
        return F(0)
    result = F(1)
    for factor in model['factors']:
        index = 0
        for v in factor['scope']:
            index = index * model['cards'][v] + assignment[v]
        result *= F(factor['values'][index])
    return result


def _enumerate(model):
    weights = {a: _weight(model, a) for a in _assignments(model)}
    numerators = {(v, state): sum((w for a, w in weights.items() if a[v] == state), F(0))
        for v, card in enumerate(model['cards']) for state in range(card)}
    return weights, sum(weights.values(), F(0)), numerators


def _decoded(closure, assignment):
    result = []
    for v in range(len(closure['decoders'])):
        rep, mapping = closure['decoders'][v]
        state = None if rep is None else closure['rep_states'][rep][assignment[closure['rid'][rep]]]
        result.append(mapping[state])
    return tuple(result)


def _check(model, max_rounds=50):
    """Independent full-table weights, Z, singleton numerators and decoder check."""
    before = deepcopy(model)
    closure = C.compile_closure(model, 10., 64 << 20, max_rounds=max_rounds)
    assert model == before
    original, z, numerators = _enumerate(model)
    reduced, reduced_z, reduced_numerators = _enumerate(closure['reduced_model'])
    decoded = {assignment: _decoded(closure, assignment) for assignment in reduced}
    assert len(set(decoded.values())) == len(decoded)
    for assignment, weight in reduced.items():
        assert original[decoded[assignment]] == closure['scalar'] * weight
    assert {a for a, w in original.items() if w > 0} == {
        decoded[a] for a, w in reduced.items() if w > 0}
    assert z == closure['scalar'] * reduced_z
    for coordinate, numerator in numerators.items():
        v, state = coordinate
        recovered = sum((w for a, w in reduced.items() if decoded[a][v] == state), F(0))
        assert numerator == closure['scalar'] * recovered
    queries = list(numerators)
    qix = {coordinate: j for j, coordinate in enumerate(reduced_numerators)}
    unpublished, failed = C.decode_rows(closure, model['cards'], model.get('evidence', {}),
        queries, qix, {}, [], False)
    assert unpublished == {} and failed == []
    assert 'positive_mass_witness' not in closure
    assert 'positive_mass_witness' not in closure['stats']
    if z > 0:
        rows = {j: dict(lo=n/reduced_z, hi=n/reduced_z, point=n/reduced_z, guarantee='EXACT')
            for coordinate, n in reduced_numerators.items() for j in [qix[coordinate]]}
        answers, failed = C.decode_rows(closure, model['cards'], model.get('evidence', {}),
            queries, qix, rows, [], True)
        assert failed == [] and set(answers) == set(range(len(queries)))
        for j, coordinate in enumerate(queries):
            assert answers[j]['lo'] == answers[j]['hi'] == answers[j]['point'] == numerators[coordinate]/z
    return closure


def _gac_only():
    cards = [3, 3, 3]
    # Reverse propagation order requires several internal GAC rounds. The
    # surviving 2x2 supports are full, weighted and non-bijective.
    return dict(cards=cards, evidence={}, factors=[
        _factor(cards, (2, 1), lambda a: (a[0] == 0) == (a[1] == 0), lambda a: 1+2*a[0]+3*a[1]),
        _factor(cards, (1, 0), lambda a: (a[0] == 0) == (a[1] == 0), lambda a: 2+3*a[0]+5*a[1]),
        dict(scope=(0,), values=[F(0), F(2), F(3)])])


def _exposed_relation():
    cards = [2, 2, 2]
    # Initially every pair projection of the ternary factor is full. Once
    # 0=1 is substituted, its remaining projection forces 0=2 next round.
    return dict(cards=cards, evidence={}, factors=[
        _factor(cards, (0, 1), lambda a: a[0] == a[1], lambda a: 2+a[0]),
        _factor(cards, (2, 1, 0), lambda a: a[1] != a[2] or a[0] == a[2],
            lambda a: 1+3*a[0]+2*a[1]+a[2])])


def _cycle(permutation):
    cards = [len(permutation)] * 3
    return dict(cards=cards, evidence={}, factors=[
        _factor(cards, (0, 1), lambda a: a[0] == a[1], lambda a: 2+a[0]),
        _factor(cards, (1, 2), lambda a: a[0] == a[1], lambda a: 3+a[0]),
        _factor(cards, (0, 2), lambda a: a[1] == permutation[a[0]], lambda a: 5+a[0])])


def test_gac_deletions_with_identity_quotient_finish_in_one_outer_round(monkeypatch):
    calls = []
    quotient = C.quotient

    def counted(*args, **kwargs):
        result = quotient(*args, **kwargs)
        calls.append(result[3])
        return result

    monkeypatch.setattr(C, 'quotient', counted)
    closure = _check(_gac_only(), max_rounds=1)
    assert len(calls) == closure['stats']['rounds'] == 1
    assert closure['stats']['deleted_states'] == 3
    assert closure['stats']['trace'][0]['gac']['rounds'] > 1
    assert closure['reduced_model']['cards'] == [2, 2, 2]
    assert closure['stats']['exact_local_entry_checks'] == 8  # two reversed binary scopes
    assert closure['stats']['substitution_proof']['identity_domain_entries'] == 2  # canonical unary scope
    assert closure['scalar'] == 1 and not closure['identity']
    for key in ('bijection_relations', 'constant_factors', 'cycle_removed_root_states', 'removed_inconsistent_rows'):
        assert calls[0][key] == 0


def test_full_support_low_rank_weights_do_not_become_support_aliases():
    model = dict(cards=[2, 2], evidence={}, factors=[
        dict(scope=(1, 0), values=[F(2), F(4), F(3), F(6)])])
    closure = _check(model, max_rounds=1)
    assert closure['identity'] and closure['stats']['bijection_relations'] == 0
    assert closure['reduced_model']['cards'] == [2, 2]


def test_weighted_reversed_aliases_duplicates_evidence_and_scalars_keep_exact_mass():
    cards = [3, 2, 2]
    relation = _factor(cards, (2, 1), lambda a: a[0] == 1-a[1], lambda a: 2+3*a[0])
    model = dict(cards=cards, evidence={0: 1}, factors=[relation, deepcopy(relation),
        _factor(cards, (2, 0, 1), lambda a: True, lambda a: F(1+2*a[0]+3*a[1]+5*a[2], 7)),
        dict(scope=(0,), values=[F(2), F(3), F(5)]), dict(scope=(), values=[F(7, 11)])])
    closure = _check(model)
    assert closure['stats']['rounds'] == 2
    assert closure['reduced_model']['cards'] == [2]
    assert closure['decoders'][0] == (None, {None: 1})
    assert closure['scalar'] == F(21, 11)
    assert len(closure['reduced_model']['factors']) == 3


def test_substitution_exposes_a_relation_requiring_a_later_quotient():
    model = _exposed_relation()
    before = deepcopy(model)
    for limit in (0, 1, 2):
        with pytest.raises(C.ClosureRefused, match='no fixed point'):
            C.compile_closure(model, 10., 64 << 20, max_rounds=limit)
        assert model == before
    closure = _check(model, max_rounds=3)
    assert closure['stats']['rounds'] == 3
    assert [row['quotient']['bijection_relations'] for row in closure['stats']['trace']] == [1, 1, 0]
    assert closure['reduced_model']['cards'] == [2]


def test_cycle_deletion_then_fixed_variable_and_constant_removal_need_later_rounds():
    model = _cycle((0, 2, 1))
    with pytest.raises(C.ClosureRefused, match='no fixed point'):
        C.compile_closure(model, 10., 64 << 20, max_rounds=2)
    closure = _check(model, max_rounds=3)
    assert closure['stats']['rounds'] == 3
    assert closure['stats']['cycle_removed_states'] == 2
    assert closure['stats']['fixed_nonobserved_variables'] == 3
    assert closure['reduced_model'] == dict(cards=[], factors=[], evidence={})
    assert closure['scalar'] == 30


def test_constant_extraction_still_requires_a_stability_round():
    model = dict(cards=[], evidence={}, factors=[dict(scope=(), values=[F(2, 3)])])
    with pytest.raises(C.ClosureRefused, match='no fixed point'):
        C.compile_closure(model, 10., 64 << 20, max_rounds=1)
    closure = _check(model, max_rounds=2)
    assert closure['stats']['rounds'] == 2 and closure['scalar'] == F(2, 3)


@pytest.mark.parametrize('model', [
    dict(cards=[2], evidence={}, factors=[dict(scope=(0,), values=[F(0), F(0)])]),
    dict(cards=[2], evidence={0: 1}, factors=[dict(scope=(0,), values=[F(2), F(0)])]),
    dict(cards=[2], evidence={}, factors=[dict(scope=(), values=[F(0)])]),
    _cycle((1, 0)),
])
def test_exact_zero_proofs_are_unchanged_and_atomic(model):
    before = deepcopy(model)
    assert _enumerate(model)[1] == 0
    with pytest.raises(C.ZeroEvidence):
        C.compile_closure(model, 10., 64 << 20)
    assert model == before


def test_nonempty_nonbijective_support_does_not_prove_global_positive_mass():
    # K4 cannot be colored with three colors, but every factor projection has
    # six supported pairs and GAC removes no state. Closure must not infer Z>0.
    cards = [3] * 4
    model = dict(cards=cards, evidence={}, factors=[
        _factor(cards, edge, lambda a: a[0] != a[1]) for edge in combinations(range(4), 2)])
    closure = _check(model, max_rounds=1)
    assert _enumerate(model)[1] == 0
    assert closure['identity'] and closure['stats']['rounds'] == 1
    assert closure['stats']['deleted_states'] == closure['stats']['bijection_relations'] == 0


@pytest.mark.parametrize('phase', ['entry', 'rows', 'gac', 'substitution', 'reduced_tables'])
def test_deadline_refusal_never_exposes_partial_closure_or_mutates_source(monkeypatch, phase):
    model = _gac_only(); before = deepcopy(model)
    clock = {'expired': phase == 'entry', 'polls': 0, 'active': False}
    partial_domains = []
    rows, gac, quotient = C.rows_from_model, C.gac, C.quotient
    threshold = dict(rows=2, gac=4).get(phase, len(model['factors'])+2)

    def now():
        if clock['active']:
            clock['polls'] += 1
            if clock['polls'] >= threshold: clock['expired'] = True
        return 10. if clock['expired'] else 1.

    def checked_rows(*args, **kwargs):
        if phase == 'rows': clock['active'] = True
        return rows(*args, **kwargs)

    def checked_gac(*args, **kwargs):
        if phase == 'gac': clock['active'] = True
        try:
            return gac(*args, **kwargs)
        except C.ClosureRefused:
            partial_domains.append(deepcopy(args[0]))
            raise

    def checked_quotient(*args, **kwargs):
        if phase == 'substitution': clock['active'] = True
        result = quotient(*args, **kwargs)
        if phase == 'reduced_tables': clock['expired'] = True
        return result

    monkeypatch.setattr(C, 'tnow', now)
    monkeypatch.setattr(C, 'rows_from_model', checked_rows)
    monkeypatch.setattr(C, 'gac', checked_gac)
    monkeypatch.setattr(C, 'quotient', checked_quotient)
    message = dict(entry='no allowance', rows='materialising the support rows', gac='support propagation',
        substitution='during substitution', reduced_tables='materialising the reduced tables')[phase]
    with pytest.raises(C.ClosureRefused, match=message):
        C.compile_closure(model, 10., 64 << 20)
    assert model == before
    if phase == 'gac': assert partial_domains[0][0] == {1, 2}
    monkeypatch.setattr(C, 'tnow', lambda: 1.)
    monkeypatch.setattr(C, 'rows_from_model', rows)
    monkeypatch.setattr(C, 'gac', gac)
    monkeypatch.setattr(C, 'quotient', quotient)
    _check(model, max_rounds=1)


def test_memory_refusal_is_atomic():
    model = _gac_only(); before = deepcopy(model)
    with pytest.raises(C.ClosureRefused, match='ceiling'):
        C.compile_closure(model, 10., 1)
    assert model == before
