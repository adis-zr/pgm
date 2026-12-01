"""Independent lower bounds on completed legacy work, never on replay memory."""
from copy import deepcopy
from fractions import Fraction as F
from types import SimpleNamespace

import pytest

from pgm.algorithms.block import recovery_work as W
from pgm.algorithms.block import recovery_plan as R
from pgm.algorithms.block import integrated as I
from pgm.algorithms.quotient import coarse_envelope as CE
from test_query_adaptive14_recovery_indexed import (
    reference_legacy_work, scope_fixture, chain_scope_fixture, RecordingBudget,
    OversizedBeforeIteration,
)
from test_query_adaptive14_recovery_plan import fixture, prepare, materialize, values, chain_oracle


def lower_record(args):
    block, targets, cards, trace, trace_var, step_of = args
    lower = W.LegacyLowerBound(cards, block.scope, block.interior, targets,
                               step_of, trace_var)
    for x in targets:
        # Independent snapshot union; duplicate factors do not duplicate y.
        union = set()
        for factor in trace[step_of[x]]:
            if factor.facs <= block.facs:
                union.update(factor.scope)
        lower.observe(x, union)
    return lower.finish()


@pytest.mark.parametrize('permutation', ['original', 'reverse', 'rotate'])
@pytest.mark.parametrize('targets', [None, (0,), (2,), (2, 0), ()])
@pytest.mark.parametrize('duplicate,excluded', [(False, False), (True, False), (True, True)])
def test_lower_bound_never_exceeds_frozen_exact_physical_counts(
        permutation, targets, duplicate, excluded):
    scopes = [(), (0,), (0, 1), (1, 3), (), (2,), (2, 3), (0, 3), ()]
    if permutation == 'reverse':
        scopes.reverse()
    elif permutation == 'rotate':
        scopes = scopes[3:] + scopes[:3]
    args = scope_fixture((2, 3, 5, 7), scopes, (1, 0, 2), boundary=(3,),
                         targets=targets, duplicate_occurrence=duplicate, excluded=excluded)
    exact, lower = reference_legacy_work(*args), lower_record(args)
    assert lower['schema'] == 'legacy-recovery-lower-bound-1'
    assert lower['kind'] == 'LOWER_BOUND'
    assert lower['complete_model'] is False
    assert set(lower['primary_lower_counts']) == set(W.PRIMARY_CATEGORIES)
    assert lower['declared_primary_lower_bound'] == sum(lower['primary_lower_counts'].values())
    assert lower['declared_primary_lower_bound'] <= exact['declared_primary_cost']
    for key in W.PRIMARY_CATEGORIES:
        assert 0 <= lower['primary_lower_counts'][key] <= exact['primary_counts'][key]
    assert lower['guaranteed_replay_eliminations'] <= exact['auxiliary_counts'].get('replay_eliminations', 0)
    assert lower['requested_variables'] == len(args[1])
    assert not any('memory' in key or 'workspace' in key or 'reserve' in key for key in lower)


def test_chain128_bound_has_an_independent_closed_form_without_replay_pricing():
    n = 128
    lower = lower_record(chain_scope_fixture(n))
    eliminations = n * (n - 1) // 2
    # Each guaranteed binary elimination pays >=1 multiply,1 reduction,1ldexp;
    # each final binary-by-binary table pays 8 multiplies and2ldexp.
    assert lower['primary_lower_counts'] == dict(
        mul=eliminations + 8*n, reduction_add=eliminations, div=0,
        ldexp=eliminations + 2*n)
    assert lower['guaranteed_replay_eliminations'] == eliminations
    assert lower['declared_primary_lower_bound'] == 3*eliminations + 10*n


def test_duplicate_snapshot_occurrences_do_not_inflate_guaranteed_eliminations():
    plain = scope_fixture((2, 3, 5), [(0, 1), (1, 2)], (0, 1), boundary=(2,))
    duplicate = scope_fixture((2, 3, 5), [(0, 1), (1, 2)], (0, 1), boundary=(2,),
                              duplicate_occurrence=True)
    assert lower_record(plain)['primary_lower_counts'] == lower_record(duplicate)['primary_lower_counts']
    assert lower_record(plain)['guaranteed_replay_eliminations'] == 1


def test_cardinality_one_and_multiple_scalar_roots_still_obey_the_bound():
    args = scope_fixture((1, 2, 3), [(), (0,), (0, 1), (), (2,), ()], (0, 2, 1))
    exact, lower = reference_legacy_work(*args), lower_record(args)
    assert lower['declared_primary_lower_bound'] <= exact['declared_primary_cost']
    assert lower['primary_lower_counts']['reduction_add'] >= 0


def test_empty_demand_bound_does_not_claim_global_mass_or_complete_cost():
    lower = W.LegacyLowerBound((2,), (), (), (), {}, ()).finish()
    assert lower['declared_primary_lower_bound'] == 0
    assert lower['primary_lower_counts'] == {key: 0 for key in W.PRIMARY_CATEGORIES}
    assert lower['guaranteed_replay_eliminations'] == lower['requested_variables'] == 0
    assert lower['complete_model'] is False


def test_last_singleton_only_claims_its_final_row_lower_bound():
    args = list(chain_scope_fixture(16))
    args[1] = (15,)
    lower = lower_record(args)
    assert lower['guaranteed_replay_eliminations'] == 0
    assert lower['primary_lower_counts'] == dict(mul=8, reduction_add=0, div=0, ldexp=2)
    assert lower['declared_primary_lower_bound'] == 10
    assert reference_legacy_work(*args)['declared_primary_cost'] == 14


@pytest.mark.parametrize('union', [(), (0, 1), (1, 3), (0, 2, 3, 4), (False, 1, 3)])
def test_incompatible_snapshot_union_refuses_instead_of_skipping_exact_shape_checks(union):
    lower = W.LegacyLowerBound((2, 3, 5, 7, 2), (3,), (0, 1, 2), (0,),
                               {0: 0, 1: 1, 2: 2}, (0, 1, 2))
    with pytest.raises(W.WorkRefused):
        lower.observe(0, union)


def test_surviving_earlier_variable_cannot_be_priced_as_a_valid_legacy_replay():
    lower = W.LegacyLowerBound((2, 3, 5, 7), (3,), (0, 1, 2), (1,),
                               {0: 0, 1: 1, 2: 2}, (0, 1, 2))
    with pytest.raises(W.WorkRefused):
        lower.observe(1, {0, 1, 2, 3})


@pytest.mark.parametrize('violation', ['missing', 'duplicate', 'unrequested'])
def test_observer_covers_each_requested_target_exactly_once(violation):
    lower = W.LegacyLowerBound((2, 2, 2), (2,), (0, 1), (0,), {0: 0, 1: 1}, (0, 1))
    with pytest.raises(W.WorkRefused):
        if violation == 'missing':
            lower.finish()
        elif violation == 'unrequested':
            lower.observe(1, {1, 2})
        else:
            lower.observe(0, {0, 1, 2})
            lower.observe(0, {0, 1, 2})


@pytest.mark.parametrize('step_of,trace_var', [
    ({0: 1, 1: 0}, (1, 0)), ({0: 0, 1: 0}, (0, 1)),
    ({0: 0, 1: 1}, (1, 0)), ({0: 0, 1: 5}, (0, 1)),
])
def test_bound_trace_ranks_must_be_ordered_unique_and_match_the_actual_variable(step_of, trace_var):
    with pytest.raises(W.WorkRefused):
        W.LegacyLowerBound((2, 2, 2), (2,), (0, 1), (0,), step_of, trace_var)


def test_lower_bound_preserves_the_existing_63_bit_count_domain():
    with pytest.raises(W.WorkRefused):
        lower = W.LegacyLowerBound((1 << 62,), (), (0,), (0,), {0: 0}, (0,))
        lower.observe(0, {0})
        lower.finish()


def test_lower_bound_rejects_total_overflow_even_when_each_component_fits():
    lower = W.LegacyLowerBound((1, (1 << 62) - 1, (1 << 61) - 1),
                               (2,), (0, 1), (0,), {0: 0, 1: 1}, (0, 1))
    # mul=2**62-1, reduction=2**62-2, ldexp=3, div=0: each fits,
    # but their required aggregate is2**63 and cannot be a valid score.
    with pytest.raises(W.WorkRefused, match='count domain'):
        lower.observe(0, {0, 1, 2})


@pytest.mark.parametrize('field', ['cards', 'boundary', 'order', 'targets', 'step_of', 'trace_var', 'union'])
def test_lower_bound_admits_bounded_sequences_before_copying(field):
    names = ['cards', 'boundary', 'order', 'targets', 'step_of', 'trace_var']
    args = [(2, 3, 5), (2,), (0, 1), (0,), {0: 0, 1: 1}, (0, 1)]
    if field != 'union':
        args[names.index(field)] = OversizedBeforeIteration([0])
    with pytest.raises(W.WorkRefused):
        lower = W.LegacyLowerBound(*args)
        lower.observe(0, OversizedBeforeIteration([0]) if field == 'union' else {0, 1, 2})


def test_observer_uses_the_same_owner_poll_and_does_not_restart_a_deadline():
    expired = {'value': False}

    class Expired(Exception):
        pass

    def poll():
        if expired['value']:
            raise Expired('owner cutoff')

    lower = W.LegacyLowerBound((2, 2), (1,), (0,), (0,), {0: 0}, (0,), poll=poll)
    expired['value'] = True
    with pytest.raises(Expired, match='owner cutoff'):
        lower.observe(0, {0, 1})


def test_failed_observation_does_not_commit_partial_counts_or_target_coverage():
    args = ((2, 3, 5, 7, 2), (3,), (0, 1, 2), (0,), {0: 0, 1: 1, 2: 2}, (0, 1, 2))
    lower = W.LegacyLowerBound(*args)
    with pytest.raises(W.WorkRefused):
        lower.observe(0, (0, 1, 2, 3, 4))
    with pytest.raises(W.WorkRefused, match='coverage'):
        lower.finish()
    lower.observe(0, (0, 1, 2, 3))
    fresh = W.LegacyLowerBound(*args)
    fresh.observe(0, (0, 1, 2, 3))
    assert lower.finish() == fresh.finish()


@pytest.mark.parametrize('difference,proposed', [(-1, R.CONDITIONAL), (0, R.ALIGNED), (1, R.ALIGNED)])
def test_only_a_strict_shared_score_below_the_bound_settles_the_choice(difference, proposed):
    lower = lower_record(chain_scope_fixture(16))
    lower['input_fingerprint'] = 'a' * 64
    score = lower['declared_primary_lower_bound'] + difference
    shared = dict(primary_counts=dict(mul=score, reduction_add=0, div=0, ldexp=0))
    plan = SimpleNamespace(demand=SimpleNamespace(targets=tuple(range(16)), input_fingerprint='a' * 64), shared=object(),
        comparison=dict(operation_counts_admissible=True, legacy=None, shared=shared,
                        legacy_lower_bound=lower,
                        exact_legacy_inspection='SKIPPED_STRICT_BOUND' if difference < 0 else 'REFUSED'))
    decision = R.common_core_decision(plan)
    assert decision['proposed'] == proposed
    assert decision['legacy_score'] is None
    assert decision['legacy_score_lower_bound'] == lower['declared_primary_lower_bound']
    assert decision['shared_score'] == score
    assert decision['complete_model'] is False
    assert decision['elapsed_time_guarantee'] is False
    assert decision['componentwise_dominance_claim'] is False
    assert decision['missing_costs']


def test_inadmissible_positive_path_never_promotes_a_lower_bound_to_a_choice():
    lower = lower_record(chain_scope_fixture(16))
    lower['input_fingerprint'] = 'a' * 64
    plan = SimpleNamespace(demand=SimpleNamespace(targets=tuple(range(16)), input_fingerprint='a' * 64), shared=object(),
        comparison=dict(operation_counts_admissible=False, legacy=None,
                        shared=dict(primary_counts=dict(mul=1, reduction_add=0, div=0, ldexp=0)),
                        legacy_lower_bound=lower))
    assert R.common_core_decision(plan)['proposed'] == R.ALIGNED


@pytest.mark.parametrize('mutation', ['binding', 'kind', 'sum', 'boolean_count', 'overflow'])
def test_decision_rejects_malformed_or_unbound_lower_counts(mutation):
    lower = lower_record(chain_scope_fixture(16))
    lower['input_fingerprint'] = 'a' * 64
    if mutation == 'binding':
        lower['input_fingerprint'] = 'b' * 64
    elif mutation == 'kind':
        lower['kind'] = 'EXACT'
    elif mutation == 'sum':
        lower['declared_primary_lower_bound'] += 1
    elif mutation == 'boolean_count':
        lower['primary_lower_counts']['mul'] = True
    else:
        lower['primary_lower_counts']['mul'] = 1 << 63
    plan = SimpleNamespace(demand=SimpleNamespace(targets=tuple(range(16)), input_fingerprint='a' * 64),
        shared=object(), comparison=dict(operation_counts_admissible=True, legacy=None,
            shared=dict(primary_counts=dict(mul=1, reduction_add=0, div=0, ldexp=0)),
            legacy_lower_bound=lower))
    with pytest.raises(R.RecoveryRefused) as refused:
        R.common_core_decision(plan)
    assert refused.value.kind == 'BINDING'


def test_default_direct_preparation_preserves_exact_pricing_and_automatic_aligned_materialization():
    plan, budget = prepare(fixture(3))
    try:
        assert plan.comparison['legacy'] is not None
        assert plan.comparison.get('exact_legacy_inspection', 'COMPLETED') == 'COMPLETED'
        assert type(plan.comparison['legacy']['auxiliary_counts']['replay_array_reserve_bytes']) is int
        with materialize(plan, 'automatic') as artifact:
            assert artifact.representation == R.ALIGNED
            assert artifact.record['completed'] is True
    finally:
        plan.close()
    assert budget.live == 0


def test_bound_first_chain128_skips_exact_pricing_but_never_reuses_the_bound_as_replay_memory(monkeypatch):
    data = fixture(128)
    budget = RecordingBudget(128 << 20)
    budget.charge(4096, 'already owned caller state')
    monkeypatch.setattr(W, 'legacy_work', lambda *a, **k: pytest.fail('strict bound still ran quadratic pricing'))
    # The 128-chain's retained trace descriptors exceed the small helper's
    # default 8MiB artifact allowance. Admit the full declared fixture metadata.
    plan, _ = prepare(data, budget=budget, retained_byte_cap=32 << 20, bound_first=True)
    try:
        assert plan.comparison['legacy'] is None
        assert plan.comparison['exact_legacy_inspection'] == 'SKIPPED_STRICT_BOUND'
        lower = plan.comparison['legacy_lower_bound']
        shared = plan.comparison['shared']
        assert shared['declared_primary_cost'] < lower['declared_primary_lower_bound']
        assert R.common_core_decision(plan)['proposed'] == R.CONDITIONAL
        assert not any('workspace' in key or 'reserve' in key for key in lower)
        before = budget.live
        truth = chain_oracle(128)
        with materialize(plan, R.CONDITIONAL, chunk_rows=2) as artifact:
            assert artifact.record['completed'] is True
            counts = artifact.record['execution_counts']
            assert counts['calls'] == 1 and counts['rows'] == 2
            assert counts['forward_steps'] == counts['reverse_steps'] == counts['numerators'] == 128
            assert counts['symbolic_rebuilds'] == 0
            assert artifact.record['table_entries_written'] == 512
            allowance = F(artifact.record['response_error_bound'])
            for row in range(2):
                for col, coordinate in enumerate(plan.demand.columns):
                    actual = F(float(values(artifact)[row, col]))
                    assert abs(actual - truth[row][coordinate]) <= allowance
        assert budget.live == before
        monkeypatch.setattr(I, 'recover_query_table_float', lambda *a, **k: pytest.fail('unbounded replay started'))
        monkeypatch.setattr(R.np, 'empty', lambda *a, **k: pytest.fail('unbounded replay array allocated'))
        for lowering in ('automatic', R.ALIGNED):
            with pytest.raises(R.RecoveryRefused) as refused:
                materialize(plan, lowering)
            assert refused.value.kind == 'INCOMPARABLE'
            assert budget.live == before
    finally:
        plan.close()
    assert budget.live == 4096


def test_unsettled_last_singleton_still_gets_exact_pricing_and_incumbent_memory(monkeypatch):
    data = fixture(16)
    original = W.legacy_work
    calls = []

    def counted(*args, **kwargs):
        calls.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(W, 'legacy_work', counted)
    plan, budget = prepare(data, [18], bound_first=True)
    try:
        assert calls == [True]
        assert plan.comparison['exact_legacy_inspection'] == 'COMPLETED'
        assert plan.comparison['legacy_lower_bound']['declared_primary_lower_bound'] == 10
        assert plan.comparison['legacy']['declared_primary_cost'] == 14
        assert R.common_core_decision(plan)['proposed'] == R.ALIGNED
        with materialize(plan, R.ALIGNED) as artifact:
            assert artifact.record['completed'] is True
    finally:
        plan.close()
    assert budget.live == 0


def test_inconclusive_all_query_bound_still_prices_exactly_and_can_select_shared(monkeypatch):
    original = W.legacy_work
    calls = []

    def counted(*args, **kwargs):
        calls.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(W, 'legacy_work', counted)
    plan, budget = prepare(fixture(16), bound_first=True)
    try:
        assert calls == [True]
        assert plan.comparison['exact_legacy_inspection'] == 'COMPLETED'
        decision = R.common_core_decision(plan)
        assert decision['legacy_score_lower_bound'] == 520
        assert decision['legacy_score'] == 2264
        assert decision['shared_score'] == 1174
        assert decision['proposed'] == R.CONDITIONAL
    finally:
        plan.close()
    assert budget.live == 0


def test_zero_source_retains_incomparable_counts_and_cannot_skip_to_lower_bound_selection():
    plan, budget = prepare(fixture(3, zero=True), bound_first=True)
    try:
        assert plan.comparison['strictly_positive_inputs'] is False
        assert plan.comparison['operation_counts_admissible'] is False
        assert plan.comparison['exact_legacy_inspection'] != 'SKIPPED_STRICT_BOUND'
        assert R.common_core_decision(plan)['proposed'] == R.ALIGNED
    finally:
        plan.close()
    assert budget.live == 0


def test_unavailable_cheap_bound_falls_back_to_exact_pricing_without_changing_source_hash(monkeypatch):
    data = fixture(3)
    baseline, budget0 = prepare(data)
    expected_hash, expected_work = baseline.demand.input_fingerprint, deepcopy(baseline.comparison['legacy'])
    baseline.close()
    assert budget0.live == 0

    def unavailable(*args, **kwargs):
        raise W.WorkRefused('controlled cheap-bound admission')

    monkeypatch.setattr(W, 'LegacyLowerBound', unavailable)
    plan, budget = prepare(data, bound_first=True)
    try:
        assert plan.demand.input_fingerprint == expected_hash
        assert plan.comparison['legacy_lower_bound'] is None
        assert plan.comparison['legacy_lower_bound_refusal'] == 'controlled cheap-bound admission'
        assert plan.comparison['exact_legacy_inspection'] == 'COMPLETED'
        assert plan.comparison['legacy'] == expected_work
    finally:
        plan.close()
    assert budget.live == 0


def test_successful_observer_preserves_the_original_source_and_demand_fingerprints():
    data = fixture(3)
    baseline, budget0 = prepare(data)
    candidate = None
    try:
        candidate, budget1 = prepare(data, bound_first=True)
        assert candidate.demand.input_fingerprint == baseline.demand.input_fingerprint
        assert candidate.demand.fingerprint == baseline.demand.fingerprint
        lower = candidate.comparison['legacy_lower_bound']
        assert lower['input_fingerprint'] == baseline.demand.input_fingerprint
    finally:
        baseline.close()
        if candidate is not None:
            candidate.close()
    assert budget0.live == budget1.live == 0


def test_bound_accumulator_memory_is_admitted_before_constructor_and_released_on_refusal(monkeypatch):
    data = fixture(3)

    class RefuseBoundBudget(RecordingBudget):
        def charge(self, n, what):
            if 'lower-bound accumulator' in what:
                raise CE.Refused('MEMORY', 'controlled lower-bound scratch admission')
            return super().charge(n, what)

    budget = RefuseBoundBudget(64 << 20)
    budget.charge(4096, 'already owned caller state')
    monkeypatch.setattr(W, 'LegacyLowerBound', lambda *a, **k: pytest.fail('unadmitted lower-bound constructor'))
    with pytest.raises(CE.Refused) as refused:
        prepare(data, budget=budget, bound_first=True)
    assert refused.value.kind == 'MEMORY'
    assert budget.live == 4096


def test_deadline_during_same_pass_observation_releases_all_new_metadata(monkeypatch):
    data = fixture(3)
    clock = {'now': 100.0}
    budget = RecordingBudget(64 << 20)
    budget.charge(4096, 'already owned caller state')
    original = W.LegacyLowerBound.observe
    hits = []

    def expire(self, *args, **kwargs):
        hits.append(budget.live)
        assert budget.live > 4096
        clock['now'] = 101.0
        return original(self, *args, **kwargs)

    monkeypatch.setattr(I, 'tnow', lambda: clock['now'])
    monkeypatch.setattr(W.LegacyLowerBound, 'observe', expire)
    monkeypatch.setattr(W, 'legacy_work', lambda *a, **k: pytest.fail('expired owner priced another route'))
    with pytest.raises(R.RecoveryRefused) as refused:
        prepare(data, budget=budget, deadline=101.0, bound_first=True)
    assert refused.value.kind == 'DEADLINE'
    assert len(hits) == 1
    assert budget.live == 4096
