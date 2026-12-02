"""The native scout reuses exact batched closure without losing source weights."""
from copy import deepcopy
from fractions import Fraction as F
from itertools import product
import time

import pytest

from pgm.algorithms.structural import closure_scout, reduction
from pgm.planning.features import PlanningRefused


def weight(model, assignment):
    if any(assignment[v] != a for v, a in model.get("evidence", {}).items()):
        return F(0)
    value = F(1)
    for factor in model["factors"]:
        index = 0
        for variable in factor["scope"]:
            index = index * model["cards"][variable] + assignment[variable]
        value *= factor["values"][index]
    return value


def marginals(model):
    rows = [[F(0) for _ in range(card)] for card in model["cards"]]
    total = F(0)
    for assignment in product(*(range(card) for card in model["cards"])):
        value = weight(model, assignment)
        total += value
        for variable, state in enumerate(assignment):
            rows[variable][state] += value
    assert total > 0
    return [[value / total for value in row] for row in rows]


def decoded_assignment(result, assignment):
    decoded = []
    for entry in result["decoder"]:
        if entry["kind"] == "fixed":
            decoded.append(entry["state"])
        else:
            target = assignment[entry["variable"]]
            choices = [i for i, state in enumerate(entry["state_map"]) if state == target]
            assert len(choices) == 1
            decoded.append(choices[0])
    return tuple(decoded)


def check_exact_identity(model):
    before = deepcopy(model)
    result = closure_scout.reduce(model, time.monotonic()+20, byte_ceiling=64 << 20)
    assert model == before and result["status"] == "REDUCED"
    reduced = result["model"]
    scalar = F(result["certificate"]["scalar"])
    represented_positive = set()
    for assignment in product(*(range(card) for card in reduced["cards"])):
        original = decoded_assignment(result, assignment)
        assert weight(model, original) == scalar * weight(reduced, assignment)
        if weight(reduced, assignment) > 0:
            represented_positive.add(original)
    original_positive = {a for a in product(*(range(card) for card in model["cards"])) if weight(model, a) > 0}
    assert represented_positive == original_positive
    points = marginals(reduced)
    bounds = [[(p, p) for p in row] for row in points]
    lifted_bounds, lifted = reduction.lift(result, bounds, points)
    assert lifted == marginals(model)
    assert lifted_bounds == [[(p, p) for p in row] for row in lifted]
    return result


def relation(cards, scope, predicate, weights):
    return dict(scope=scope, values=[F(weights(a)) if predicate(a) else F(0)
                                    for a in product(*(range(cards[v]) for v in scope))])


@pytest.mark.parametrize("last,missing", [(F(2, 7), False), (F(3, 7), False), (F(2, 7), True)])
def test_constant_proof_requires_full_coverage_and_all_equal_values_without_hashing(monkeypatch, last, missing):
    # Hashing rationals is unrelated to this proof and can be much more
    # expensive than equality. Exercise constants, a late unequal witness and
    # a missing positive row against the exhaustive weight/decoder oracle.
    def forbidden_hash(_):
        raise AssertionError("constant detection must not hash rational weights")
    monkeypatch.setattr(F, "__hash__", forbidden_hash)
    values = [F(2, 7)] * 8
    values[-1] = F(0) if missing else last
    model = dict(cards=[2, 2, 2], evidence={}, factors=[
        dict(scope=(0, 1, 2), values=values),
        dict(scope=(0,), values=[F(3, 5), F(4, 5)]),
    ])
    result = check_exact_identity(model)
    assert F(result["certificate"]["scalar"]) == (F(2, 7) if not missing and last == F(2, 7) else F(1))


def test_weighted_duplicate_occurrences_scalar_and_alias_are_preserved():
    cards = [2, 2, 2]
    alias = relation(cards, (0, 1), lambda a: a[0] == a[1], lambda a: (2, 3)[a[0]])
    model = dict(cards=cards, evidence={}, factors=[alias, deepcopy(alias),
                 dict(scope=(2,), values=[F(0), F(7)]),
                 dict(scope=(), values=[F(5, 11)])])
    result = check_exact_identity(model)
    assert len(result["model"]["cards"]) == 1
    assert len(result["model"]["factors"]) == 2
    assert F(result["certificate"]["scalar"]) == F(35, 11)
    assert marginals(model)[0] == [F(4, 13), F(9, 13)]


def test_higher_arity_pair_projection_keeps_coupled_weights_and_evidence():
    cards = [3, 3, 2, 2]
    coupled = relation(cards, (2, 1, 0), lambda a: a[1] == (a[2]+1) % 3,
                       lambda a: 1 + 2*a[0] + 3*a[2])
    model = dict(cards=cards, evidence={3: 1}, factors=[coupled,
        dict(scope=(0,), values=[F(1, 2), F(2, 3), F(5, 7)]),
        dict(scope=(3, 2), values=[F(9), F(8), F(2), F(7)])])
    result = check_exact_identity(model)
    assert result["decoder"][3] == dict(kind="fixed", state=1, cardinality=2)
    assert result["stats"]["bijection_relations"] > 0


def test_inconsistent_cycle_deletes_only_the_unsupported_states():
    cards = [3, 3, 3]
    identity = lambda a: a[0] == a[1]
    model = dict(cards=cards, evidence={}, factors=[
        relation(cards, (0, 1), identity, lambda a: a[0]+2),
        relation(cards, (1, 2), identity, lambda a: a[0]+3),
        relation(cards, (0, 2), lambda a: a[1] == (0, 2, 1)[a[0]], lambda a: a[0]+5)])
    result = check_exact_identity(model)
    assert result["model"]["cards"] == []
    assert all(entry["state"] == 0 for entry in result["decoder"])
    assert result["stats"]["cycle_removed_states"] == 2


def test_contradictory_cycle_is_an_exact_zero_proof():
    cards = [2, 2, 2]
    model = dict(cards=cards, evidence={}, factors=[
        relation(cards, (0, 1), lambda a: a[0] == a[1], lambda a: 2),
        relation(cards, (1, 2), lambda a: a[0] == a[1], lambda a: 3),
        relation(cards, (0, 2), lambda a: a[0] != a[1], lambda a: 5)])
    assert all(weight(model, a) == 0 for a in product(range(2), repeat=3))
    before = deepcopy(model)
    result = closure_scout.reduce(model, time.monotonic()+20, byte_ceiling=64 << 20)
    assert result["status"] == "ZERO_EVIDENCE" and result["model"] is None
    assert model == before


def test_batch_closure_composes_a_whole_chain_in_one_quotient():
    cards = [2] * 32
    model = dict(cards=cards, evidence={}, factors=[
        relation(cards, (i, i+1), lambda a: a[0] == a[1], lambda a: (2, 3)[a[0]])
        for i in range(31)])
    result = closure_scout.reduce(model, time.monotonic()+20, byte_ceiling=64 << 20)
    assert result["status"] == "REDUCED" and result["model"]["cards"] == [2]
    assert result["stats"]["trace"][0]["largest_component"] == 32
    assert result["stats"]["rounds"] <= 2
    points = marginals(result["model"])
    assert points == [[F(2**31, 2**31+3**31), F(3**31, 2**31+3**31)]]
    _, lifted = reduction.lift(result, [[(p, p) for p in points[0]]], points)
    assert lifted == points * 32


def test_variable_and_factor_permutations_do_not_change_original_probabilities():
    original = dict(cards=[2, 3, 2], evidence={}, factors=[
        dict(scope=(2, 0), values=[F(0), F(2), F(5), F(0)]),
        dict(scope=(1, 0), values=[F(1), F(3), F(2), F(5), F(7), F(11)])])
    check_exact_identity(original)
    permutation = [2, 0, 1]  # old variable -> new variable
    cards = [None] * 3
    for old, new in enumerate(permutation):
        cards[new] = original["cards"][old]
    renamed = dict(cards=cards, evidence={}, factors=[
        dict(scope=tuple(permutation[v] for v in f["scope"]), values=list(f["values"]))
        for f in reversed(original["factors"])])
    check_exact_identity(renamed)
    renamed_truth = marginals(renamed)
    assert [renamed_truth[permutation[v]] for v in range(3)] == marginals(original)


def test_tiny_positive_weights_are_not_treated_as_support_zeros():
    small = F(1, 10**400)
    model = dict(cards=[2, 2], evidence={}, factors=[
        dict(scope=(0, 1), values=[small, F(0), F(0), 2*small]),
        dict(scope=(0,), values=[F(3), F(5)])])
    result = check_exact_identity(model)
    assert result["model"]["cards"] == [2]
    assert marginals(model)[0] == [F(3, 13), F(10, 13)]


def test_nonempty_support_closure_does_not_assert_positive_mass():
    # Pairwise inequality on an odd binary cycle has nonempty local support,
    # but the accepted bijection closure detects contradiction. A non-bijective
    # unsatisfiable example is unnecessary: the adapter contract itself must not
    # attach a witness to any successfully returned nonempty model.
    result = check_exact_identity(dict(cards=[2], evidence={}, factors=[
        dict(scope=(0,), values=[F(2), F(3)])]))
    assert result["model"]["cards"] == [2]
    assert "positive_mass_witness" not in result
    assert result["certificate"]["positive_mass"] == "not established by a nonempty support closure"


def test_expiry_and_memory_refuse_before_retained_constructor(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("retained constructor must not be entered")
    monkeypatch.setattr(closure_scout.SC, "compile_closure", forbidden)
    model = dict(cards=[2], evidence={}, factors=[])
    with pytest.raises(PlanningRefused) as error:
        closure_scout.reduce(model, time.monotonic()-1, byte_ceiling=64 << 20)
    assert error.value.kind == "DEADLINE"
    with pytest.raises(PlanningRefused) as error:
        closure_scout.reduce(model, time.monotonic()+20, byte_ceiling=1)
    assert error.value.kind == "MEMORY"


@pytest.mark.parametrize("factors", [
    [dict(scope=(), values=[F(10**1000)])],
    [dict(scope=(), values=[F(10**200)]) for _ in range(4)],
    [dict(scope=(), values=[F(1, 10**200)]) for _ in range(4)],
])
def test_decimal_scalar_limit_refuses_before_constructor_without_global_mutation(monkeypatch, factors):
    # The second and third inputs have individually admissible source strings;
    # only their product would exceed the ambient serialization limit.
    def forbidden(*args, **kwargs):
        raise AssertionError("constructor must not serialize an unadmitted scalar")
    def forbid_global_change(*args, **kwargs):
        raise AssertionError("the scout must not change interpreter-global limits")
    monkeypatch.setattr(closure_scout.sys, "get_int_max_str_digits", lambda: 640)
    monkeypatch.setattr(closure_scout.sys, "set_int_max_str_digits", forbid_global_change)
    monkeypatch.setattr(closure_scout.SC, "compile_closure", forbidden)
    model = dict(cards=[], evidence={}, factors=factors)
    before = deepcopy(model)
    with pytest.raises(PlanningRefused) as error:
        closure_scout.reduce(model, time.monotonic()+20, byte_ceiling=64 << 20)
    assert error.value.kind == "BITS" and model == before


@pytest.mark.parametrize("message,kind", [
    ("deadline during substitution", "DEADLINE"),
    ("live workspace estimate 100 B > ceiling 10 B", "MEMORY"),
    ("no fixed point after 50 rounds", "FORECAST"),
])
def test_retained_refusals_are_optional_and_typed(monkeypatch, message, kind):
    model = dict(cards=[2], evidence={}, factors=[dict(scope=(0,), values=[F(1), F(2)])])
    before = deepcopy(model)
    def refuse(*args, **kwargs):
        raise closure_scout.SC.ClosureRefused(message)
    monkeypatch.setattr(closure_scout.SC, "compile_closure", refuse)
    with pytest.raises(PlanningRefused) as error:
        closure_scout.reduce(model, time.monotonic()+20, byte_ceiling=64 << 20)
    assert error.value.kind == kind and model == before


def test_expiry_after_construction_cannot_return_a_candidate(monkeypatch):
    original = closure_scout.SC.compile_closure
    expired = False
    def construct(*args, **kwargs):
        nonlocal expired
        result = original(*args, **kwargs)
        expired = True
        return result
    def clock():
        return 11.0 if expired else 1.0
    monkeypatch.setattr(closure_scout.SC, "compile_closure", construct)
    monkeypatch.setattr(closure_scout.time, "monotonic", clock)
    with pytest.raises(PlanningRefused) as error:
        closure_scout.reduce(dict(cards=[2], evidence={}, factors=[]), 10.0, byte_ceiling=64 << 20)
    assert error.value.kind == "DEADLINE"
