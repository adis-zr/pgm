"""Automatic policy stopping is distinct from explicit recovery capability."""
from copy import deepcopy
from fractions import Fraction as F
from itertools import product
import json
import math

import numpy as np
import pytest

from pgm.algorithms.block import integrated as I
from pgm.algorithms.block import recovery_plan as R
from pgm.algorithms.block import recovery_work as W
from pgm.algorithms.quotient import coarse_envelope as CE

from test_query_adaptive14_recovery_plan import (
    fixture, prepare, materialize, values, conditional_oracle, digest,
)
import test_query_adaptive14_recovery_wiring as wiring


class RecordingBudget(CE.Budget):
    def __init__(self, cap, fail=None):
        super().__init__(cap)
        self.charges, self.fail = [], fail

    def charge(self, size, what):
        self.charges.append((size, what))
        if what == self.fail:
            raise CE.Refused('MEMORY', 'controlled admission: ' + what)
        return super().charge(size, what)


def parameters(data, budget, **overrides):
    result = {k: v for k, v in data.items() if k != 'source'}
    result.update(targets=list(data['order']), query_fingerprint=digest(('all', data['order'])),
                  budget=budget, deadline=101., execution_deadline=102.,
                  retained_byte_cap=8 << 20, max_response_error=F(1, 10**6),
                  numerical_base=F(0), previous_rho=F(0), epsilon=F(1, 200),
                  outer_deadline=103.)
    result.update(overrides)
    return result


def forbidden(*args, **kwargs):
    pytest.fail('incomparable automatic policy performed optional exact preparation')


def forbid_alternatives(monkeypatch):
    monkeypatch.setattr(I, 'SharedBlock', forbidden)
    monkeypatch.setattr(W, 'legacy_work', forbidden)
    monkeypatch.setattr(W, 'shared_work', forbidden)
    monkeypatch.setattr(W, 'inspection_workspace_bytes', forbidden)
    monkeypatch.setattr(W, 'shared_inspection_workspace_bytes', forbidden)


def assert_incomparable(record):
    comparison, decision = record['comparison'], record['decision']
    assert record['status'] == 'INCUMBENT' and record['executed'] is None
    assert comparison['strictly_positive_inputs'] is False
    assert comparison['operation_counts_admissible'] is False
    assert comparison['legacy'] is comparison['shared'] is None
    assert comparison['exact_legacy_inspection'] == 'SKIPPED_POLICY_INCOMPARABLE'
    assert comparison['exact_shared_inspection'] == 'SKIPPED_POLICY_INCOMPARABLE'
    assert comparison['shared_reserved_bytes'] == comparison['shared_program_bytes'] == 0
    assert comparison['shared_program_fingerprint'] is None
    assert comparison['shared_response_error_bound'] is None
    assert 'shared_compiler_refusal' not in comparison and 'shared_refusal' not in comparison
    assert 'work_inspection_workspace_bytes' not in comparison
    assert 'shared_work_inspection_workspace_bytes' not in comparison
    assert decision['proposed'] == R.ALIGNED
    assert decision['legacy_score'] is decision['shared_score'] is None
    assert not decision['complete_model'] and not decision['elapsed_time_guarantee']
    json.dumps(record, allow_nan=False)


def test_automatic_false_property_skips_all_alternatives_after_complete_binding(monkeypatch):
    data = fixture(3, zero=True)
    monkeypatch.setattr(I, 'tnow', lambda: 100.)
    baseline, baseline_budget = prepare(data, list(data['order']), deadline=101.,
        query_fingerprint=digest(('all', data['order'])), bound_first=True)
    expected = (baseline.demand.input_fingerprint, baseline.demand.fingerprint)
    assert baseline.shared is not None and baseline.comparison['legacy'] is not None
    baseline.close()
    assert baseline_budget.live == 0
    budget = RecordingBudget(64 << 20)
    budget.charge(4096, 'caller state')
    observed = []
    original = R._input_hash

    def bind(*args, **kwargs):
        result = original(*args, **kwargs)
        observed.append(result)
        return result

    monkeypatch.setattr(R, '_input_hash', bind)
    forbid_alternatives(monkeypatch)
    attempt = R.attempt_conditional(**parameters(data, budget))
    try:
        assert observed == [(expected[0], False)]
        assert attempt.record['demand_fingerprint'] == expected[1]
        assert_incomparable(attempt.record)
        assert attempt.artifact is None
        assert attempt.retained_bytes == 65536
        assert budget.live == 4096 + 65536
        assert not any('shared source copies' in label or 'indexed recovery inspection' in label
                       for _, label in budget.charges)
    finally:
        attempt.close()
    assert budget.live == 4096
    assert attempt.close() == 0


@pytest.mark.parametrize('bound_first', [False, True])
def test_private_zero_preparation_keeps_both_materialization_capabilities(monkeypatch, bound_first):
    data = fixture(3, zero=True)
    calls = []
    constructor, legacy, shared = I.SharedBlock, W.legacy_work, W.shared_work

    def construct(*args, **kwargs):
        calls.append('constructor')
        return constructor(*args, **kwargs)

    def inspect_legacy(*args, **kwargs):
        calls.append('legacy')
        return legacy(*args, **kwargs)

    def inspect_shared(*args, **kwargs):
        calls.append('shared')
        return shared(*args, **kwargs)

    monkeypatch.setattr(I, 'SharedBlock', construct)
    monkeypatch.setattr(W, 'legacy_work', inspect_legacy)
    monkeypatch.setattr(W, 'shared_work', inspect_shared)
    plan, budget = prepare(data, bound_first=bound_first)
    try:
        assert sorted(calls) == ['constructor', 'legacy', 'shared']
        assert R.common_core_decision(plan)['proposed'] == R.ALIGNED
        oracle = conditional_oracle(data)
        for lowering in (R.ALIGNED, R.CONDITIONAL):
            with materialize(plan, lowering) as artifact:
                assert artifact.representation == lowering and artifact.record['completed']
                table = values(artifact)
                for row, boundary in enumerate(product(*(range(data['cards'][v]) for v in plan.demand.boundary))):
                    mass, expected = oracle[boundary]
                    if mass == 0:
                        assert np.all(table[row] == 0)
                        continue
                    for column, coordinate in enumerate(plan.demand.columns):
                        value = F(float(table[row, column]))
                        if lowering == R.ALIGNED:
                            value /= F(float(data['block'].M.reshape(-1)[row]))
                        assert abs(value - expected[coordinate]) <= F(1, 10**6)
    finally:
        plan.close()
    assert budget.live == 0


def test_positive_policy_only_preparation_has_identical_complete_records_and_values():
    data = fixture(3)
    old, old_budget = prepare(data, bound_first=True)
    new, new_budget = prepare(data, bound_first=True, automatic_policy_only=True)
    try:
        assert old.demand == new.demand
        assert old.comparison == new.comparison
        assert R.common_core_decision(old) == R.common_core_decision(new)
        assert new.shared is not None and new.comparison['legacy'] is not None
        for lowering in (R.ALIGNED, R.CONDITIONAL):
            with materialize(old, lowering) as left, materialize(new, lowering) as right:
                np.testing.assert_array_equal(values(left).view(np.uint64), values(right).view(np.uint64))
                assert left.rhos == right.rhos
    finally:
        old.close(); new.close()
    assert old_budget.live == new_budget.live == 0


@pytest.mark.parametrize('flag', [None, 0, 1, 'automatic', []])
def test_policy_only_flag_is_strict_and_refuses_before_binding(monkeypatch, flag):
    data = fixture(3, zero=True)
    monkeypatch.setattr(R, '_input_hash', forbidden)
    with pytest.raises(R.RecoveryRefused, match='automatic policy-only') as error:
        prepare(data, bound_first=True, automatic_policy_only=flag)
    assert error.value.kind == 'INVALID_PLAN'


def test_policy_only_requires_its_explicit_bound_first_selector():
    with pytest.raises(R.RecoveryRefused) as error:
        prepare(fixture(3, zero=True), automatic_policy_only=True)
    assert error.value.kind == 'INVALID_PLAN'


@pytest.mark.parametrize('failure', ['negative', 'nan', 'dtype', 'range', 'deadline', 'unexpected'])
def test_first_zero_never_hides_later_eligible_snapshot_failure(monkeypatch, failure):
    data = fixture(3, zero=True)
    target = data['order'][0]
    extra = deepcopy(data['factors'][-1])
    data['trace_ft'][data['step_of'][target]].append(extra)
    if failure == 'negative': extra.M.flat[0] = -1.
    elif failure == 'nan': extra.M.flat[0] = np.nan
    elif failure == 'dtype': extra.M = extra.M.astype(np.float32)
    elif failure == 'range': extra.R = -1
    budget = RecordingBudget(64 << 20)
    budget.charge(4096, 'caller state')
    original, seen = R._ft_hash, []

    def visit(ft, clock, cards, **kwargs):
        seen.append(ft)
        if ft is extra and failure == 'deadline':
            raise R.RecoveryRefused('DEADLINE', 'later table remains mandatory')
        if ft is extra and failure == 'unexpected':
            raise ArithmeticError('unexpected later table defect')
        return original(ft, clock, cards, **kwargs)

    monkeypatch.setattr(R, '_ft_hash', visit)
    forbid_alternatives(monkeypatch)
    with pytest.raises(ArithmeticError if failure == 'unexpected' else R.RecoveryRefused):
        prepare(data, [target], budget=budget, bound_first=True, automatic_policy_only=True)
    assert seen[-1] is extra and budget.live == 4096


@pytest.mark.parametrize('failure', ['source', 'query', 'reduction', 'provenance', 'target', 'columns'])
def test_policy_decline_does_not_relax_binding_or_full_state_inventory(monkeypatch, failure):
    data = fixture(3, zero=True)
    options = dict(bound_first=True, automatic_policy_only=True)
    if failure == 'source': data['source_binding'] = {'source_sha256': 'bad'}
    elif failure == 'query': options['query_fingerprint'] = 'bad'
    elif failure == 'reduction': data['reduction_fingerprint'] = 'bad'
    elif failure == 'provenance': data['factors'].append(data['factors'][0])
    elif failure == 'target': options['targets'] = [0]
    else: options['output_columns'] = [(data['order'][0], 0)]
    budget = RecordingBudget(64 << 20); budget.charge(4096, 'caller state')
    forbid_alternatives(monkeypatch)
    targets = options.pop('targets', None)
    with pytest.raises(R.RecoveryRefused) as error:
        prepare(data, targets, budget=budget, **options)
    assert error.value.kind == 'BINDING' and budget.live == 4096


@pytest.mark.parametrize('lowering', [R.ALIGNED, R.CONDITIONAL])
def test_policy_only_plan_never_invents_materialization_workspace(lowering):
    plan, budget = prepare(fixture(3, zero=True), bound_first=True, automatic_policy_only=True)
    before = budget.live
    try:
        with pytest.raises(R.RecoveryRefused) as error:
            materialize(plan, lowering)
        assert error.value.kind == 'INCOMPARABLE' and budget.live == before
    finally:
        plan.close()
    assert budget.live == 0


def test_policy_only_plan_still_rehashes_a_mutated_input_before_refusing_workspace():
    plan, budget = prepare(fixture(3, zero=True), bound_first=True, automatic_policy_only=True)
    try:
        plan.factors[0].M.flat[0] *= .75
        with pytest.raises(R.RecoveryRefused) as error:
            materialize(plan, R.ALIGNED)
        assert error.value.kind == 'BINDING'
    finally:
        plan.close()
    assert budget.live == 0


@pytest.mark.parametrize('global_expiry', [False, True])
def test_final_commit_clock_and_attempt_local_global_semantics_remain(monkeypatch, global_expiry):
    data = fixture(3, zero=True); clock = {'now': 100.}
    budget = RecordingBudget(64 << 20); budget.charge(4096, 'caller state')
    poll = R._Clock.poll

    def expire(self, where):
        if where == 'recovery plan commit': clock['now'] = 103. if global_expiry else 101.
        return poll(self, where)

    monkeypatch.setattr(I, 'tnow', lambda: clock['now'])
    monkeypatch.setattr(R._Clock, 'poll', expire)
    forbid_alternatives(monkeypatch)
    if global_expiry:
        with pytest.raises(I.Deadline): R.attempt_conditional(**parameters(data, budget))
    else:
        attempt = R.attempt_conditional(**parameters(data, budget))
        assert attempt.record['status'] == 'LOCAL_REFUSAL'
        assert attempt.record['refusal_kind'] == 'DEADLINE' and attempt.artifact is None
        assert 'decision' not in attempt.record
        attempt.close()
    assert budget.live == 4096


@pytest.mark.parametrize('failure', ['diagnostic', 'plan'])
def test_existing_memory_admission_precedes_policy_decline(monkeypatch, failure):
    data = fixture(3, zero=True)
    monkeypatch.setattr(I, 'tnow', lambda: 100.)
    label = ('adaptive recovery diagnostic and serialization scratch' if failure == 'diagnostic'
             else 'recovery demand, digest and work-comparison metadata')
    budget = RecordingBudget(64 << 20, fail=label); budget.charge(4096, 'caller state')
    monkeypatch.setattr(R, '_input_hash', forbidden)
    if failure == 'diagnostic':
        with pytest.raises(CE.Refused): R.attempt_conditional(**parameters(data, budget))
    else:
        attempt = R.attempt_conditional(**parameters(data, budget))
        assert attempt.record['status'] == 'LOCAL_REFUSAL'
        assert attempt.record['refusal_kind'] == 'MEMORY' and attempt.artifact is None
        attempt.close()
    assert budget.live == 4096


def test_empty_policy_demand_never_claims_nonpositive_or_starts_an_alternative(monkeypatch):
    data = fixture(3, zero=True)
    monkeypatch.setattr(R, '_input_hash', forbidden)
    forbid_alternatives(monkeypatch)
    plan, budget = prepare(data, [], bound_first=True, automatic_policy_only=True)
    try:
        assert plan.comparison['strictly_positive_inputs'] is None
        assert R.common_core_decision(plan)['proposed'] == R.NONE
        assert plan.comparison['exact_shared_inspection'] == 'NOT_STARTED'
        with materialize(plan, 'automatic') as artifact:
            assert artifact.representation == R.NONE
    finally:
        plan.close()
    assert budget.live == 0


def original_chain_truth(source):
    """Independent exact chain messages plus all eight core assignments."""
    factors = source['factors']; unary, links, tail = factors[3], factors[4:-1], factors[-1]
    def value(factor, assignment):
        index = 0
        for v in factor['scope']: index = 2 * index + assignment[v]
        return factor['values'][index]
    count = len(source['cards']) - 3
    left = [[value(unary, {3: a}) for a in range(2)]]
    for i, factor in enumerate(links):
        v = 3 + i
        left.append([sum(left[-1][a] * value(factor, {v: a, v + 1: b}) for a in range(2))
                     for b in range(2)])
    mass, numerators = {}, {}
    for boundary in range(2):
        right = [None] * count
        right[-1] = [value(tail, {count + 2: a, 0: boundary}) for a in range(2)]
        for i in range(count - 2, -1, -1):
            v = i + 3
            right[i] = [sum(value(links[i], {v: a, v + 1: b}) * right[i + 1][b]
                            for b in range(2)) for a in range(2)]
        mass[boundary] = sum(left[-1][a] * right[-1][a] for a in range(2))
        numerators[boundary] = {(i + 3, a): left[i][a] * right[i][a]
                                for i in range(count) for a in range(2)}
    total = F(0); sums = {coordinate: F(0) for coordinate in numerators[0]}
    for states in product(range(2), repeat=3):
        assignment = dict(enumerate(states))
        weight = math.prod(value(f, assignment) for f in factors[:3])
        total += weight * mass[states[0]]
        for coordinate in sums: sums[coordinate] += weight * numerators[states[0]][coordinate]
    assert total > 0 and mass[1] == 0 and mass[0] > 0
    assert all(sums[v, 0] + sums[v, 1] == total for v in range(3, count + 3))
    return total, {coordinate: numerator / total for coordinate, numerator in sums.items()}


def test_bound_integrated_fixed_prefix_keeps_incumbent_global_weights_and_certificates(monkeypatch):
    old = wiring.run(monkeypatch, zero=True, policy='legacy')
    with monkeypatch.context() as patch:
        patch.setattr(I.SharedBlock, '__init__', forbidden)
        patch.setattr(W, 'legacy_work', forbidden)
        patch.setattr(W, 'shared_work', forbidden)
        new = wiring.run(monkeypatch, zero=True)
    before, after = old['result'], new['result']
    record = after['mechanism']['recovery_lowering']['blocks'][0]
    assert record['incumbent_completed'] and record['executed'] == R.ALIGNED
    assert record['comparison']['exact_shared_inspection'] == 'SKIPPED_POLICY_INCOMPARABLE'
    assert record['comparison']['legacy'] is record['comparison']['shared'] is None
    assert new['replays'] == old['replays'] and len(new['replays']) == 16
    assert not new['responses'] and not old['responses']
    assert len(new['samples']) == len(old['samples']) == 3
    assert len(new['batches']) == len(old['batches']) == 2
    assert len(new['checks']) == len(old['checks']) > 0
    for (sample_a, rng_a), (sample_b, rng_b) in zip(new['samples'], old['samples']):
        assert rng_a == rng_b
        for a, b in zip(sample_a, sample_b): wiring.bits(a, b)
    for a, b in zip(new['batches'], old['batches']):
        for key in ('X', 'f', 'SB', 'SXX'): wiring.bits(a[key], b[key])
        for key in ('t', 'K', 'alpha', 'eps'): assert a[key] == b[key]
    assert before['answers'] == after['answers'] and before['outcome'] == after['outcome']
    assert before['positive_mass_witness'] is after['positive_mass_witness'] is True
    for key in ('draws', 'sum_X', 'sum_X2', 'Kq', 'rho_X', 'rho_cap', 'eps_num',
                'query_work', 'dense_blocks', 'shared_blocks', 'conditional_dense_blocks'):
        assert before['mechanism'][key] == after['mechanism'][key]
    assert after['mechanism']['draws'] == 2048 and after['mechanism']['Kq'] == 32
    _, truth = original_chain_truth(fixture(16, zero=True)['source'])
    columns = [(v, a) for v in reversed(range(3, 19)) for a in range(2)]
    finite = 0
    for (ta, left), (tb, right) in zip(new['checks'], old['checks']):
        assert ta == tb
        for a, b in zip(left, right): wiring.bits(a, b)
        low, high = left
        for j, coordinate in enumerate(columns):
            if np.isfinite(low[j]) and np.isfinite(high[j]):
                finite += 1
                assert F(float(low[j])) <= truth[coordinate] <= F(float(high[j]))
    assert finite > 0
    for row in after['answers']:
        if row['guarantee'] != 'NOT_PUBLISHED':
            assert F(row['lo']) <= truth[row['var'], row['state']] <= F(row['hi'])

