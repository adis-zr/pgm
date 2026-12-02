"""A common demanded bucket tape drives both existing recovery executors.

The full-demand program supplies the fixed-arithmetic comparison.
These tiny mixed-cardinality checks compare all retained arrays and envelopes,
then independently enumerate the original factors, including disconnected mass.
"""
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from math import inf
from types import SimpleNamespace

import numpy as np
import pytest

from pgm.algorithms.block import integrated as I
from pgm.planning import computation as C


def fixture(*, zero_scalar=False, zeros=False):
    cards = [2, 3, 2, 2, 3, 2]
    scopes = [(0, 1), (1, 5), (2, 3), (3, 5), (4, 5), ()]
    factors = []
    for i, scope in enumerate(scopes):
        shape = tuple(cards[v] for v in scope)
        size = int(np.prod(shape)) if shape else 1
        values = (np.arange(size, dtype=float) + i + 1).reshape(shape)
        if zeros and scope:
            values.reshape(-1)[0] = 0
        if zero_scalar and not scope:
            values[...] = 0
        factors.append(I.FT(scope, values, 0, F(0)))
    return cards, factors, list(range(5)), SimpleNamespace(scope=(5,))


def shared(targets, *, cap=None, zero_scalar=False, zeros=False):
    cards, factors, order, block = fixture(zero_scalar=zero_scalar, zeros=zeros)
    sb = I.SharedBlock(block, factors, order, cards, {5: 0}, targets,
                       plan_byte_cap=cap)
    return sb, cards, factors


def truth_numerators(cards, factors, target, boundary=None, outward=None):
    result = [F(0) for _ in range(cards[target])]
    mass = F(0)
    for state in product(*(range(k) for k in cards)):
        if boundary is not None and state[5] != boundary:
            continue
        weight = F(1)
        for f in factors:
            value = f.M[tuple(state[v] for v in f.scope)] if f.scope else f.M.item()
            weight *= F(float(value)) * F(2) ** f.e
        if outward is not None:
            weight *= F(float(outward.M[state[5]])) * F(2) ** outward.e
        mass += weight
        result[state[target]] += weight
    return mass, result


@pytest.mark.parametrize('targets,reverse,numerators', [({0}, 2, 1), ({2, 4}, 3, 2),
                                                       (set(), 0, 0), (None, 5, 5)])
@pytest.mark.parametrize('zeros', [False, True])
def test_pac_tape_keeps_fixed_work_arithmetic_and_global_mass(targets, reverse, numerators, zeros):
    actual, cards, factors = shared(targets, zeros=zeros)
    legacy, _, _ = shared(None, zeros=zeros)
    assert actual.program is not None and legacy.program is not None
    assert actual.rho_f == legacy.rho_f and actual.tol == legacy.tol
    assert actual.bytes_per_sample <= legacy.bytes_per_sample
    assert actual.fixed_workspace_bytes <= legacy.fixed_workspace_bytes
    states = np.array([[0], [1], [1], [0]], dtype=np.int64)
    for _ in range(3):
        got = actual.responses(states)
        full = legacy.responses(states)
        before = (full[0][:, [legacy.cols.index(q) for q in actual.cols]], full[1], full[2])
        for candidate, reference in zip(got, before):
            np.testing.assert_array_equal(candidate, reference)
        assert actual.last_execution_counts['completed']
        assert actual.last_execution_counts['forward_steps'] == 5
        assert actual.last_execution_counts['reverse_steps'] == reverse
        assert actual.last_execution_counts['numerators'] == numerators
    assert actual.execution_counts['calls'] == 3
    assert actual.execution_counts['rows'] == 12
    assert actual.execution_counts['symbolic_rebuilds'] == 0
    assert legacy.execution_counts['symbolic_rebuilds'] == 0
    assert actual.computation_plan['construction_count'] == 1
    assert actual.computation_plan['execution_counts'] is actual.execution_counts
    assert actual.computation_plan['metadata_bytes'] == actual.program_metadata_bytes > 0
    for row, boundary in enumerate(states[:, 0]):
        mass, _ = truth_numerators(cards, factors, 0, int(boundary))
        root_value = F(float(got[1][row])) * F(2) ** int(got[2][row])
        assert root_value * (1 - actual.rho_f) <= mass <= root_value * (1 + actual.rho_f)
        for col, (var, state) in enumerate(actual.cols):
            _, numerator = truth_numerators(cards, factors, var, int(boundary))
            assert abs(F(float(got[0][row, col])) - numerator[state] / mass) <= actual.rho_f


@pytest.mark.parametrize('targets,reverse', [({0}, 2), ({2, 4}, 3), (set(), 0), (None, 5)])
@pytest.mark.parametrize('zeros', [False, True])
def test_exact_tape_keeps_numerators_exponents_envelopes(targets, reverse, zeros):
    cards, factors, order, _ = fixture(zeros=zeros)
    outward = I.FT((5,), np.array([2., 7.]), 3, F(0))
    record = {}; old_record = {}
    got = I.block_numerators_exact(factors, order, outward, cards, inf, targets,
                                   plan_record=record)
    before = I.block_numerators_exact(factors, order, outward, cards, inf, None,
                                      plan_record=old_record)
    assert set(got) <= set(before)
    assert record['status'] == 'READY' and old_record['status'] == 'READY'
    assert record['execution_counts']['completed']
    assert record['execution_counts']['forward_steps'] == 5
    assert record['execution_counts']['reverse_steps'] == reverse
    assert old_record['execution_counts']['reverse_steps'] == 5
    for var in got:
        np.testing.assert_array_equal(got[var].M, before[var].M)
        assert got[var].e == before[var].e and got[var].rho == before[var].rho
        _, numerator = truth_numerators(cards, factors, var, outward=outward)
        for state, exact in enumerate(numerator):
            value = F(float(got[var].M[state])) * F(2) ** got[var].e
            assert value * (1 - got[var].rho) <= exact <= value * (1 + got[var].rho)


def test_unqueried_zero_component_keeps_zero_normalizer_and_responses():
    actual, cards, factors = shared({0}, zero_scalar=True)
    states = np.array([[0], [1]], dtype=np.int64)
    response, root, _ = actual.responses(states)
    assert np.count_nonzero(root) == np.count_nonzero(response) == 0
    assert actual.last_execution_counts['reverse_steps'] == 2
    outward = I.FT((5,), np.array([2., 3.]), 0, F(0))
    got = I.block_numerators_exact(factors, list(range(5)), outward, cards, inf, {0})
    assert np.count_nonzero(got[0].M) == 0


def test_multiple_message_roots_keep_zero_safe_other_root_product():
    cards, factors, order, block = fixture()
    # The unqueried branch can vanish on one clamped boundary assignment.
    factors[4].M[:, 0] = 0
    actual = I.SharedBlock(block, factors, order, cards, {5: 0}, {0})
    before = I.SharedBlock(block, factors, order, cards, {5: 0}, {0})
    states = np.array([[0], [1]], dtype=np.int64)
    got = actual.responses(states)
    for a, b in zip(got, before.responses(states)):
        np.testing.assert_array_equal(a, b)
    assert got[1][0] == 0 and got[1][1] > 0
    assert np.count_nonzero(got[0][0]) == 0


def test_mandatory_plan_refusal_prevents_execution(monkeypatch):
    def refused(*args, **kwargs):
        raise C.PlanRefused('FORECAST', 'injected bounded metadata refusal')
    monkeypatch.setattr(C, 'compile_bucket_program', refused)
    monkeypatch.setattr(I.SharedBlock, 'responses', lambda *a, **k: pytest.fail('refused plan reached execution'))
    with pytest.raises(I.RangeRefused, match='FORECAST'):
        shared({0})
    cards, factors, order, _ = fixture()
    with pytest.raises(I.RangeRefused, match='FORECAST'):
        I.block_numerators_exact(factors, order, factors[4], cards, inf, {0})


def test_expired_construction_is_terminal_before_plan_or_tables(monkeypatch):
    cards, factors, order, block = fixture()
    monkeypatch.setattr(I, 'tnow', lambda: 2.)
    def forbidden(*args, **kwargs):
        pytest.fail('no compiler work after the request deadline')
    monkeypatch.setattr(C, 'compile_bucket_program', forbidden)
    with pytest.raises(I.Deadline):
        I.SharedBlock(block, factors, order, cards, {5: 0}, {0}, deadline=1.)
    with pytest.raises(I.Deadline):
        I.block_numerators_exact(factors, order, factors[4], cards, 1., {0})


def test_missing_required_context_is_a_refusal_not_an_invented_identity():
    actual, _, _ = shared({0})
    actual.program = replace(actual.program, needed_message_ids=frozenset())
    with pytest.raises(I.RangeRefused, match='without a consumer derivative'):
        actual.responses(np.array([[0]], dtype=np.int64))
    assert not actual.last_execution_counts['completed']
    assert actual.execution_counts['calls'] == 0
    assert actual.computation_plan['last_execution_counts'] is actual.last_execution_counts
    assert actual.computation_plan['execution_counts_scope'] == 'completed_calls_only'


def test_deadline_during_batch_retains_honest_incomplete_work_record(monkeypatch):
    actual, _, _ = shared({0})
    ticks = iter([0.] * (1 + len(actual.facs) + 2) + [2.])
    monkeypatch.setattr(I, 'tnow', lambda: next(ticks, 2.))
    with pytest.raises(I.Deadline):
        actual.responses(np.array([[0]], dtype=np.int64), deadline=1.)
    assert actual.last_execution_counts['forward_steps'] == 2
    assert not actual.last_execution_counts['completed']
    assert actual.execution_counts['calls'] == 0


def test_evidence_restricted_singleton_domain_is_not_removed_from_forward_mass():
    cards = [2, 1, 2]
    factors = [I.FT((0, 1), np.array([[2.], [5.]]), 0, F(0)),
               I.FT((1, 2), np.array([[3., 7.]]), 0, F(0))]
    actual = I.SharedBlock(SimpleNamespace(scope=(2,)), factors, [0, 1], cards, {2: 0}, {0})
    baseline = I.SharedBlock(SimpleNamespace(scope=(2,)), factors, [0, 1], cards, {2: 0}, {0})
    states = np.array([[0], [1]], dtype=np.int64)
    for a, b in zip(actual.responses(states), baseline.responses(states)):
        np.testing.assert_array_equal(a, b)
    assert actual.execution_counts['forward_steps'] == actual.execution_counts['reverse_steps'] == 2


def test_compiler_deadline_refusal_is_terminal_even_if_a_test_clock_recedes(monkeypatch):
    monkeypatch.setattr(I, 'tnow', lambda: 0.)
    def refused(*args, **kwargs):
        raise C.PlanRefused('DEADLINE', 'the authoritative compiler poll expired')
    monkeypatch.setattr(C, 'compile_bucket_program', refused)
    cards, factors, order, block = fixture()
    with pytest.raises(I.Deadline):
        I.SharedBlock(block, factors, order, cards, {5: 0}, {0}, deadline=1.)


def _solve_exact_plan_transaction_control():
    # Contract only leaf 0: the triangle's next output has volume four, above
    # table_cap=2. The exact separator pass must then call interior recovery.
    scopes = [(0, 1), (1, 2), (2, 3), (1, 3)]
    values = [[1, 2, 3, 5], [2, 3, 5, 7], [3, 5, 7, 11], [5, 7, 11, 13]]
    model = dict(cards=[2] * 4, evidence={}, factors=[
        dict(scope=scope, values=list(map(F, vals)))
        for scope, vals in zip(scopes, values)])
    return I.solve('<exact-plan-transaction-control>', budget=10, model=model,
                   binding={'test': 'exact_plan_transaction'},
                   support_closure=False, evidence_expansion=False,
                   layered_contraction=False, ancestral_response=False,
                   table_cap=2, enum_cap=0, mb_cap=64, route='exact',
                   crosscheck=False, requested_queries=[(0, 0)])


def _assert_exact_plan_deadline_inventory(result, helper_hits, phase):
    assert helper_hits == [(0,)], 'the exact interior-recovery branch must execute'
    assert result['mechanism']['eliminated_vars'] == 1
    assert result['mechanism']['mb_unsplit'] is True
    assert result['outcome'] == 'DEADLINE'
    assert result['deadline_phase'] == phase
    assert result['K'] == 8
    assert {(r['var'], r['state']) for r in result['answers']} == {
        (v, state) for v in range(4) for state in range(2)}
    assert len(result['answers']) == 8
    assert result['published'] == 0
    assert all(r['guarantee'] == 'NOT_PUBLISHED' for r in result['answers'])
    assert result['positive_mass_witness'] is not True


@pytest.mark.parametrize('expiry', ['helper_entry', 'compiler'])
def test_exact_outer_deadline_does_not_publish_unconstructed_plan(monkeypatch, expiry):
    clock = {'value': 0.}
    monkeypatch.setattr(I, 'tnow', lambda: clock['value'])
    monkeypatch.setattr(I.BR, 'tnow', lambda: clock['value'])
    helper_hits = []
    compiler_hits = []
    original = I.block_numerators_exact

    def helper(*args, **kwargs):
        helper_hits.append(tuple(args[1]))
        if expiry == 'helper_entry':
            clock['value'] = 10.
        return original(*args, **kwargs)

    def refused(*args, **kwargs):
        compiler_hits.append(True)
        raise C.PlanRefused('DEADLINE', 'injected authoritative compiler expiry')

    monkeypatch.setattr(I, 'block_numerators_exact', helper)
    monkeypatch.setattr(C, 'compile_bucket_program', refused)
    result = _solve_exact_plan_transaction_control()
    _assert_exact_plan_deadline_inventory(
        result, helper_hits,
        'block_plan_entry' if expiry == 'helper_entry' else 'shared_computation_plan')
    assert compiler_hits == ([] if expiry == 'helper_entry' else [True])
    assert result['mechanism'].get('computation_plans', []) == []
    assert result['mechanism'].get('computation_plan_count', 0) == 0
    assert result['mechanism']['exact_recovery_program_bytes_reserved'] == 0


def test_exact_outer_execution_deadline_keeps_ready_incomplete_plan(monkeypatch):
    clock = {'value': 0.}
    monkeypatch.setattr(I, 'tnow', lambda: clock['value'])
    monkeypatch.setattr(I.BR, 'tnow', lambda: clock['value'])
    helper_hits = []
    execution_hits = []
    active = {'helper': False}
    original_helper = I.block_numerators_exact
    original_eliminate = I.ft_eliminate

    def helper(*args, **kwargs):
        helper_hits.append(tuple(args[1]))
        active['helper'] = True
        return original_helper(*args, **kwargs)

    def eliminate(*args, **kwargs):
        result = original_eliminate(*args, **kwargs)
        if active['helper']:
            execution_hits.append(args[1])
            clock['value'] = 10.
        return result

    monkeypatch.setattr(I, 'block_numerators_exact', helper)
    monkeypatch.setattr(I, 'ft_eliminate', eliminate)
    result = _solve_exact_plan_transaction_control()
    _assert_exact_plan_deadline_inventory(result, helper_hits, 'block_root_derivatives')
    assert execution_hits == [0]
    assert result['mechanism']['computation_plan_count'] == 1
    record, = result['mechanism']['computation_plans']
    assert record['status'] == 'READY'
    assert record['executor'] == 'block_exact'
    assert record['metadata_bytes'] > 0
    assert result['mechanism']['exact_recovery_program_bytes_reserved'] == record['metadata_bytes']
    assert record['execution_counts_scope'] == 'single_call_including_incomplete_work'
    assert record['execution_counts']['forward_steps'] == 1
    assert record['execution_counts']['reverse_steps'] == 0
    assert record['execution_counts']['completed'] is False
