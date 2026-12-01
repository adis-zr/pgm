"""Construction limits are local; numerical deadlines and witnesses are not.

Clocks and conservative metadata charges control the relevant boundaries. The
executors still run their real arithmetic, including original-model truth checks.
"""
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from math import inf, prod
from types import SimpleNamespace

import numpy as np
import pytest

from pgm.algorithms.block import integrated as I
from pgm.planning import computation as C
from pgm.runtime.deadlines import publication_reserve


@pytest.mark.parametrize('remaining', [-1., 0., 0.01, 1., 1.5, 10., inf])
def test_optional_allowance_matches_existing_policy(remaining):
    assert I._recovery_construction_allowance(remaining) == publication_reserve(remaining)


def _factors():
    return [I.FT((0, 1), np.array([[1., 2.], [3., 5.]]), 0, F(0)),
            I.FT((1,), np.array([7., 11.]), 0, F(0))]


def _exact(cap=None, deadline=10.):
    record = {}
    values = I.block_numerators_exact(_factors(), [0],
        I.FT((1,), np.array([2., 3.]), 0, F(0)), [2, 2], deadline, {0},
        plan_byte_cap=cap, plan_record=record)
    return values, record


@pytest.mark.parametrize('executor', ['exact', 'pac'])
def test_optional_allowance_falls_back_to_identical_arithmetic(monkeypatch, executor):
    clock = {'now': 0.}
    monkeypatch.setattr(I, 'tnow', lambda: clock['now'])
    if executor == 'exact':
        expected, _ = _exact(cap=0)
    else:
        expected = I.SharedBlock(SimpleNamespace(scope=(1,)), _factors(), [0],
            [2, 2], {1: 0}, {0}, deadline=10., plan_byte_cap=0)
    original = C.compile_bucket_program
    hits = []

    def consume_allowance(*args, **kwargs):
        hits.append(kwargs['deadline'])
        clock['now'] = 0.15
        return original(*args, **kwargs)

    monkeypatch.setattr(C, 'compile_bucket_program', consume_allowance)
    if executor == 'exact':
        got, record = _exact()
        np.testing.assert_array_equal(got[0].M, expected[0].M)
        assert (got[0].e, got[0].rho) == (expected[0].e, expected[0].rho)
        # Enumerating the two boundary states gives these exact numerators.
        for state, truth in enumerate([80, 207]):
            value = F(float(got[0].M[state])) * F(2) ** got[0].e
            assert value * (1 - got[0].rho) <= truth <= value * (1 + got[0].rho)
    else:
        got = I.SharedBlock(SimpleNamespace(scope=(1,)), _factors(), [0],
            [2, 2], {1: 0}, {0}, deadline=10.)
        record = got.computation_plan
        states = np.array([[0], [1]], dtype=np.int64)
        for candidate, baseline in zip(got.responses(states), expected.responses(states)):
            np.testing.assert_array_equal(candidate, baseline)
        assert got.program is None and got.program_metadata_bytes == 0
    assert hits == [10.], 'the outer deadline is passed through unchanged'
    assert record['status'] == 'FALLBACK'
    assert record['kind'] == 'CONSTRUCTION_ALLOWANCE'
    assert record['global_forward_retained'] is True


def test_hard_expiry_wins_when_compiler_crosses_both_cutoffs(monkeypatch):
    clock = {'now': 0.}
    monkeypatch.setattr(I, 'tnow', lambda: clock['now'])
    original = C.compile_bucket_program

    def exhaust_outer(*args, **kwargs):
        clock['now'] = 10.
        return original(*args, **kwargs)

    monkeypatch.setattr(C, 'compile_bucket_program', exhaust_outer)
    with pytest.raises(I.Deadline, match='shared_computation_plan'):
        _exact()


def _solve(model, **options):
    params = dict(budget=10., model=model, binding={'test': 'construction13'},
        support_closure=False, evidence_expansion=False,
        layered_contraction=False, ancestral_response=False,
        table_cap=2, enum_cap=0, mb_cap=64, route='exact', crosscheck=False)
    params.update(options)
    return I.solve('<construction13>', **params)


def _two_blocks_model():
    scopes = [(0, 2), (1, 3), (2, 3), (3, 4), (2, 4)]
    return dict(cards=[2] * 5, evidence={}, factors=[
        dict(scope=scope, values=[F(i + j + 1) for j in range(4)])
        for i, scope in enumerate(scopes)])


def _assert_no_publication(result):
    assert result['positive_mass_witness'] is None
    assert result['published'] == 0
    assert len(result['answers']) == result['K']
    assert all(row['guarantee'] == 'NOT_PUBLISHED' for row in result['answers'])


@pytest.mark.parametrize('phase', ['contract', 'constant_block_recovery'])
def test_actual_local_construction_poll_is_typed_and_withholds_pending(monkeypatch, phase):
    clock = {'now': 0.}
    monkeypatch.setattr(I, 'tnow', lambda: clock['now'])
    monkeypatch.setattr(I.BR, 'tnow', lambda: clock['now'])
    name = 'contract' if phase == 'contract' else 'recover_query_table'
    original = getattr(I.BR, name)
    hits = []

    def local_poll(*args, **kwargs):
        hits.append(True)
        clock['now'] = 5.
        # Actual legacy code raises its own Deadline at the supplied cutoff.
        return original(*args, **kwargs)

    monkeypatch.setattr(I.BR, name, local_poll)
    model = dict(cards=[2, 2, 2], evidence={}, factors=[
        dict(scope=(0, 1), values=list(map(F, [1, 2, 3, 5])))])
    result = _solve(model)
    assert hits == [True]
    assert result['outcome'] == 'LOCAL_CONSTRUCTION_LIMIT'
    record = result['mechanism']['local_construction_limit']
    assert record['phase'] == phase
    assert record['source_phase'] == ('contract' if phase == 'contract' else 'recover')
    assert record['construction_deadline_offset_s'] == 5.
    assert record['remaining_outer_s'] == 5.
    _assert_no_publication(result)  # includes factorless variable 2


@pytest.mark.parametrize('now,source', [(10., 'contract'), (4., 'contract'), (6., 'unknown')])
def test_outer_early_and_unknown_deadlines_are_never_reclassified(monkeypatch, now, source):
    clock = {'now': 0.}
    monkeypatch.setattr(I, 'tnow', lambda: clock['now'])
    monkeypatch.setattr(I.BR, 'tnow', lambda: clock['now'])

    def refuse(*args, **kwargs):
        clock['now'] = now
        raise I.Deadline(source)

    monkeypatch.setattr(I.BR, 'contract', refuse)
    result = _solve(_two_blocks_model())
    assert result['outcome'] == 'DEADLINE'
    assert result['deadline_phase'] == source
    assert 'local_construction_limit' not in result['mechanism']
    _assert_no_publication(result)


def test_enumeration_recovery_deadline_is_outside_typed_local_boundary(monkeypatch):
    clock = {'now': 0.}
    monkeypatch.setattr(I, 'tnow', lambda: clock['now'])
    monkeypatch.setattr(I.BR, 'tnow', lambda: clock['now'])
    hits = []

    def refuse(block, *args, **kwargs):
        assert block.scope, 'this control must reach nonconstant recovery'
        hits.append(True)
        clock['now'] = 5.
        raise I.Deadline('recover')

    monkeypatch.setattr(I.BR, 'recover_query_table', refuse)
    result = _solve(_two_blocks_model(), enum_cap=64)
    assert hits == [True]
    assert result['outcome'] == 'DEADLINE'
    assert 'local_construction_limit' not in result['mechanism']
    _assert_no_publication(result)


def test_sequential_exact_tapes_release_their_reservation(monkeypatch):
    monkeypatch.setattr(I, 'tnow', lambda: 0.)
    monkeypatch.setattr(I.BR, 'tnow', lambda: 0.)
    model = _two_blocks_model()
    original_plan = I.memory_plan
    original_compile = C.compile_bucket_program
    headroom = 96 << 10
    tape_charge = 64 << 10
    caps = []

    def limited_headroom(scopes, cards, requested_cap, base_bytes):
        cap, plan, tried = original_plan(scopes, cards, requested_cap, base_bytes)
        assert plan is not None
        block_bytes = sum(prod(cards[v] for v in scope) * 8 for scope in scopes)
        plan['reverse_live_bytes'] = (I.USABLE_BYTES - base_bytes - I.TILE_BUDGET
                                     - block_bytes - (64 << 20) - headroom)
        return cap, plan, tried

    def conservative_tape(*args, **kwargs):
        caps.append(kwargs['byte_cap'])
        if kwargs['byte_cap'] < tape_charge:
            raise C.PlanRefused('MEMORY', 'controlled conservative tape charge')
        return replace(original_compile(*args, **kwargs), metadata_bytes=tape_charge)

    monkeypatch.setattr(I, 'memory_plan', limited_headroom)
    monkeypatch.setattr(C, 'compile_bucket_program', conservative_tape)
    result = _solve(model, requested_queries=[(0, 0), (1, 0)])
    mechanism = result['mechanism']
    records = mechanism['computation_plans']
    assert len(caps) == len(records) == 2, 'both real interior blocks must execute'
    assert all(record['status'] == 'READY' for record in records)
    first_record_bytes = I._computation_record_bytes(records[0])
    retained = sum(I._computation_record_bytes(record) for record in records)
    assert caps == [headroom, headroom - first_record_bytes]
    assert caps[1] > headroom - tape_charge
    assert mechanism['exact_recovery_program_bytes_reserved'] == tape_charge
    assert mechanism['exact_recovery_program_bytes_constructed'] == 2 * tape_charge
    assert mechanism['exact_recovery_retained_record_bytes'] == retained
    assert mechanism['exact_recovery_metadata_peak_bytes'] == max(tape_charge + first_record_bytes, retained)
    assert result['positive_mass_witness'] is True
    rows = {(row['var'], row['state']): row for row in result['answers']}
    mass = F(0)
    numerators = {(v, s): F(0) for v in (0, 1) for s in range(2)}
    for assignment in product(range(2), repeat=5):
        weight = prod(factor['values'][2 * assignment[factor['scope'][0]] + assignment[factor['scope'][1]]]
                      for factor in model['factors'])
        mass += weight
        for v in (0, 1): numerators[v, assignment[v]] += weight
    for query, numerator in numerators.items():
        row = rows[query]
        assert F(row['lo']) <= numerator / mass <= F(row['hi'])
    assert result['published'] == 4


def test_compact_record_retention_obeys_byte_and_count_caps():
    record = {'status': 'FALLBACK', 'kind': 'MEMORY', 'metadata_bytes': 0}
    charge = I._computation_record_bytes(record)
    mechanism = {}
    assert I._record_computation_plan(mechanism, record, byte_cap=charge - 1) == 0
    assert mechanism['computation_plans'] == []
    for _ in range(16):
        assert I._record_computation_plan(mechanism, record.copy(), byte_cap=charge) == charge
    assert I._record_computation_plan(mechanism, record, byte_cap=charge) == 0
    assert len(mechanism['computation_plans']) == 16
    assert mechanism['computation_plan_count'] == 18
    assert mechanism['computation_plans_omitted'] == 2
