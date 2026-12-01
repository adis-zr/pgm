"""Legacy products keep their contract; initial lowerings keep exact bounds."""
from copy import deepcopy
from fractions import Fraction as F
from itertools import product

import pytest

from pgm.algorithms.structural import conditional_bounds as C


def factor(scope, values):
    return dict(scope=tuple(scope), values=list(map(F, values)))


def source():
    # Reversed and parallel occurrences, a unary-supported hard zero, a
    # conditioned ternary, a positive scalar and an unrelated uniform variable.
    return dict(cards=[3, 2, 2, 2, 3], evidence={3: 1}, factors=[
        factor((0,), [2, 0, 5]), factor((1, 0), [1, 4, 3, 2, 7, 5]),
        factor((0, 1), [2, 5, 3, 7, 1, 4]),
        factor((2, 0), [3, 0, 8, 2, 0, 9]),
        factor((3, 2, 0), range(1, 13)), factor((1, 2), [9, 2, 1, 6]),
        factor((), [F(7, 11)])])


def small_source():
    return dict(cards=[3, 2], evidence={}, factors=[
        factor((0,), [2, 3, 5]), factor((1,), [7, 11]),
        factor((0, 1), [1, 4, 3, 2, 5, 1])])


def weight(model, assignment):
    if any(assignment[v] != a for v, a in model.get('evidence', {}).items()):
        return F(0)
    result = F(1)
    for occurrence in model['factors']:
        index = 0
        for v in occurrence['scope']:
            index = index * model['cards'][v] + assignment[v]
        result *= occurrence['values'][index]
    return result


def oracle(model):
    rows = {state: weight(model, state)
            for state in product(*(range(k) for k in model['cards']))}
    mass = sum(rows.values(), F(0))
    assert mass > 0
    truth = {(v, a): sum((w for state, w in rows.items() if state[v] == a), F(0)) / mass
             for v, k in enumerate(model['cards']) for a in range(k)}
    return rows, truth


def check(model, result):
    _, truth = oracle(model)
    assert result['positive_mass_witness']
    assert result['stats']['ledger_identity']
    assert result['stats']['workspace_live_bytes'] == 0
    assert result['stats']['ledger_live_bytes'] == result['stats']['retained_output_bytes']
    for v, row in result['bounds'].items():
        for a, (lo, hi) in enumerate(row):
            assert 0 <= lo <= truth[v, a] <= hi <= 1
        assert sum(lo for lo, _ in row) <= 1 <= sum(hi for _, hi in row)


class ObservedBudget(C._Budget):
    def __init__(self, *, max_bits=C.MAX_BITS, max_entries=C.MAX_ENTRIES):
        super().__init__(None, 64 << 20, max_bits, max_entries)
        self.matrices, self.holds, self.arithmetic = [], [], []

    def matrix(self, n, m):
        self.matrices.append((n, m))
        return super().matrix(n, m)

    def hold(self, value):
        self.holds.append(value)
        return super().hold(value)

    def _admit(self, a, b, kind):
        super()._admit(a, b, kind)
        self.arithmetic.append((kind, a, b))


def prepared(model):
    return C._prepare(model, C._Budget(None, 64 << 20, C.MAX_BITS, C.MAX_ENTRIES))


def legacy_initial(m, v, budget):
    # The previous caller, using the unchanged default _products contract.
    lower, upper, _ = C._products(m, v, budget)
    budget.allocate(128 + 16 * len(lower))
    return ([budget.hold(budget.div(C.ONE, budget.sum(row))) for row in upper],
            [budget.hold(budget.div(C.ONE, budget.sum(row))) for row in lower])


@pytest.mark.parametrize('variable', [0, 1, 2, 4])
def test_actual_matrix_holds_and_every_rational_operand_preserve_default_contract(variable):
    m = prepared(source()); k, degree = len(m[3][variable]), len(m[5][variable])
    legacy, explicit, cheap = ObservedBudget(), ObservedBudget(), ObservedBudget()
    expected = C._products(m, variable, legacy)
    assert C._products(m, variable, explicit, collect_extremes=True) == expected
    actual = C._products(m, variable, cheap, collect_extremes=False)
    assert actual[:2] == expected[:2] and actual[2] == {}
    assert set(expected[2]) == set(m[5][variable])
    assert legacy.matrices == explicit.matrices == [(k, k)] * (2 + 2*degree)
    assert cheap.matrices == [(k, k), (k, k)]
    assert len(legacy.holds) - len(cheap.holds) == 2*degree*k*k
    assert legacy.entries - cheap.entries == 2*degree*k*k
    assert legacy.arithmetic == explicit.arithmetic == cheap.arithmetic
    assert legacy.operations == explicit.operations == cheap.operations
    assert cheap.live <= legacy.live and cheap.peak <= legacy.peak
    if degree:
        assert cheap.live < legacy.live and cheap.peak < legacy.peak
        assert cheap.polls < legacy.polls


def test_initial_bounds_match_independent_exact_odds_and_joint_conditionals():
    model = small_source(); m = prepared(model)
    old, new = ObservedBudget(), ObservedBudget()
    expected, actual = legacy_initial(m, 0, old), C._initial(m, 0, new)
    assert expected == actual == ([F(1, 18), F(9, 46), F(5, 19)],
                                  [F(8, 19), F(18, 37), F(25, 36)])
    assert new.operations < old.operations
    assert len(old.matrices) == 4 and len(new.matrices) == 2
    assert len(new.holds) < len(old.holds)
    # Compute each complete conditional from source joint weights, without
    # any prepared edge, odds-product or extrema implementation.
    rows, truth = oracle(model)
    for state in range(2):
        denominator = sum((w for assignment, w in rows.items() if assignment[1] == state), F(0))
        for a in range(3):
            conditional = rows[a, state] / denominator
            assert actual[0][a] <= conditional <= actual[1][a]
            assert actual[0][a] <= truth[0, a] <= actual[1][a]


@pytest.mark.parametrize('passes', [0, 1, 2, 3])
@pytest.mark.parametrize('queries', [None, [(0, 1)], [(3, 0)], []])
def test_completed_full_solver_bounds_mass_and_reduced_work_match_legacy(monkeypatch, passes, queries):
    model = source(); before = deepcopy(model)
    with monkeypatch.context() as patch:
        patch.setattr(C, '_initial', legacy_initial)
        old = C.solve(model, queries, max_passes=passes, epsilon=F(1, 10**10))
    new = C.solve(model, queries, max_passes=passes, epsilon=F(1, 10**10))
    assert model == before
    assert old['status'] == new['status'] == 'BOUNDS'
    assert old['bounds'] == new['bounds']
    for key in ('initial_variables', 'conditional_neighbor_updates', 'completed_passes',
                'positive_cartesian_witness', 'retained_output_bytes'):
        assert old['stats'][key] == new['stats'][key], key
    assert new['stats']['rational_operations'] <= old['stats']['rational_operations']
    if new['stats']['initial_variables']:
        assert new['stats']['rational_operations'] < old['stats']['rational_operations']
    assert new['stats']['workspace_peak_bytes'] <= old['stats']['workspace_peak_bytes']
    assert new['stats']['peak_entries'] <= old['stats']['peak_entries']
    check(model, old); check(model, new)


def test_real_neighbor_propagation_still_collects_and_uses_extrema(monkeypatch):
    model = dict(cards=[2, 2], evidence={}, factors=[
        factor((0, 1), [9, 1, 1, 9]), factor((1,), [1, 1000])])
    calls = []; products = C._products
    def observe(m, v, budget, *, collect_extremes=True):
        result = products(m, v, budget, collect_extremes=collect_extremes)
        calls.append((v, collect_extremes, tuple(result[2])))
        return result
    monkeypatch.setattr(C, '_products', observe)
    initial = C.solve(model, [(0, 0)], max_passes=0)
    assert calls == []  # Initial symmetry needs no stored neighbor extrema.
    improved = C.solve(model, [(0, 0)], max_passes=1)
    assert initial['bounds'][0][0] == (F(1, 10), F(9, 10))
    assert improved['stats']['conditional_neighbor_updates'] > 0
    assert max(hi-lo for lo, hi in improved['bounds'][0]) < F(1, 100)
    assert calls and all(collect and neighbors for _, collect, neighbors in calls)
    check(model, improved)


def test_only_removed_matrix_entries_change_tight_storage_admission():
    m = prepared(small_source())
    cheap, old = ObservedBudget(max_entries=18), ObservedBudget(max_entries=18)
    result = C._products(m, 0, cheap, collect_extremes=False)
    assert result[2] == {} and cheap.entries == 18
    with pytest.raises(C.Refused, match='conditional workspace admission') as error:
        C._products(m, 0, old)
    assert error.value.kind == 'MEMORY'
    assert len(old.matrices) == 3  # two accumulators, then the first unused matrix
    assert cheap.operations > old.operations


def test_bit_guard_and_exact_operation_prefix_are_unchanged():
    m = prepared(small_source()); old, cheap = ObservedBudget(max_bits=5), ObservedBudget(max_bits=5)
    for budget, collect in ((old, True), (cheap, False)):
        with pytest.raises(C.Refused) as error:
            C._products(m, 0, budget, collect_extremes=collect)
        assert error.value.kind == 'BITS'
    assert old.arithmetic == cheap.arithmetic and old.arithmetic


@pytest.mark.parametrize('kind', ['DEADLINE', 'MEMORY'])
def test_later_initial_refusal_preserves_the_same_completed_owned_row(monkeypatch, kind):
    model = small_source()
    first = C.solve(model, [(1, 0)], max_passes=0, epsilon=F(1, 10**10))
    initial = C._initial; calls = []
    def stop_second(m, v, budget):
        calls.append(v)
        if len(calls) == 2:
            if kind == 'DEADLINE': budget.deadline = 0.
            else: budget.cap = budget.live
        return initial(m, v, budget)
    monkeypatch.setattr(C, '_initial', stop_second)
    result = C.solve(model, max_passes=0, epsilon=F(1, 10**10))
    assert calls == [1, 0] and result['status'] == kind
    assert result['bounds'] == first['bounds'] and set(result['bounds']) == {1}
    assert result['stats']['retained_output_bytes'] > 0
    check(model, result)


@pytest.mark.parametrize('extra,status', [
    (factor((), [0]), 'ZERO_EVIDENCE'),
    (factor((2,), [0, 0]), 'ZERO_EVIDENCE'),
    (factor((0, 2), [1, 0, 2, 3, 4, 5]), 'INELIGIBLE'),
])
def test_full_model_mass_and_support_checks_still_precede_initial_work(monkeypatch, extra, status):
    model = dict(cards=[3, 2, 2], evidence={}, factors=small_source()['factors'] + [extra])
    monkeypatch.setattr(C, '_initial', lambda *a, **k: pytest.fail('unproved model reached initial odds'))
    result = C.solve(model, [(0, 0)])
    assert result['status'] == status and not result['bounds']
    assert not result['positive_mass_witness'] and result['stats']['ledger_identity']
