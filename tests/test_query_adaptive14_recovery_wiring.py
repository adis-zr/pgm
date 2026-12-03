"""Actual query-driven PAC recovery, column binding and transactional fallback."""
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
import hashlib
import json
import math
from types import SimpleNamespace

import numpy as np
import pytest

from pgm.algorithms.block import integrated as I
from pgm.algorithms.block import recovery_plan as R
from pgm.algorithms.quotient import coarse_envelope as CE
from pgm.planning.problem import QueryProblem

from test_query_adaptive14_recovery_plan import (
    fixture, prepare, materialize, values, conditional_oracle, chain_oracle, digest,
)


# The integrated lifecycle control keeps both complete batches live. The
# separate fixed-work control uses 1/25 and continues eight batches explicitly.
EPS = F(1, 200)
DELTA = F(1, 100)
SEED = 1701


def problem(source, queries):
    binding = dict(model_sha256=digest(source), evidence_sha256=hashlib.sha256(b'').hexdigest())
    meta = dict(cards=source['cards'], evidence=source.get('evidence', {}),
                scopes=[f['scope'] for f in source['factors']], n_factors=len(source['factors']),
                binding=binding, inspection_memory_estimate_bytes=0)
    request = SimpleNamespace(queries=queries, epsilon=EPS, delta=DELTA, mode='auto', seed=SEED)
    return QueryProblem.from_metadata(meta, request, deadline=math.inf, memory_bytes=3 << 30), binding


def run(monkeypatch, demand='all', *, policy='common-core-1', fault=None, bound=True, zero=False, recovery_cap=None):
    data = fixture(16, zero=zero)
    queries = (tuple((v, a) for v in range(3, 19) for a in range(2)) if demand == 'all' else
               ((18, 0), (18, 1)) if demand == 'last' else ((0, 0), (0, 1)))
    contract, binding = problem(data['source'], queries)
    clock = {'now': 100.}
    samples, batches, replays, responses, attempts, checks, ledgers = [], [], [], [], [], [], []
    old_sample, old_update = I.MBFloat.sample_batch, I.Certificate.update_batch
    old_replay, old_responses = I.recover_query_table_float, I.SharedBlock.responses
    old_prepare, old_attempt, old_materialize = R.prepare_recovery, R.attempt_conditional, R.RecoveryPlan.materialize
    old_sets = I.Certificate.sets

    def sample(self, rng, *args, **kwargs):
        result = old_sample(self, rng, *args, **kwargs)
        samples.append((tuple(a.copy() for a in result), deepcopy(rng.bit_generator.state)))
        if len(samples) == 3:
            clock['now'] = 109.
            raise I.Deadline('controlled unfinished third batch')
        clock['now'] += .1
        return result

    def update(self, X, f):
        result = old_update(self, X, f)
        batches.append(dict(X=X.copy(), f=f.copy(), t=self.t, SB=self.SB, SXX=self.SXX,
                            K=self.K, alpha=self.alpha, eps=self.eps))
        return result

    def replay(block, target, *args, **kwargs):
        replays.append(target)
        return old_replay(block, target, *args, **kwargs)

    def response(self, boundary, deadline):
        responses.append((tuple(self.cols), boundary.copy()))
        if fault in ('chunk', 'global') and len(responses) == 2:
            clock['now'] = 105. if fault == 'chunk' else 109.
            raise I.Deadline('controlled materialization interruption')
        return old_responses(self, boundary, deadline)

    def preparation(**kwargs):
        ledgers.append(kwargs['budget'])
        if fault == 'memory': raise CE.Refused('MEMORY', 'controlled optional plan memory')
        if fault == 'binding': raise R.RecoveryRefused('BINDING', 'controlled source mismatch')
        if fault == 'planning': clock['now'] = kwargs['deadline']
        result = old_prepare(**kwargs)
        if fault == 'margin': result.shared.rho_f = F(1, 10)
        return result

    def attempt(**kwargs):
        result = old_attempt(**kwargs)
        attempts.append(result)
        return result

    def build(self, **kwargs):
        if fault in ('chunk', 'global'): kwargs['chunk_rows'] = 1
        return old_materialize(self, **kwargs)

    def sets(self, **kwargs):
        result = old_sets(self, **kwargs)
        checks.append((self.t, tuple(a.copy() for a in result)))
        return result

    with monkeypatch.context() as patch:
        patch.setattr(I, 'tnow', lambda: clock['now'])
        patch.setattr(I.BR, 'tnow', lambda: clock['now'])
        patch.setattr(I.MBFloat, 'sample_batch', sample)
        patch.setattr(I.Certificate, 'update_batch', update)
        patch.setattr(I.Certificate, 'sets', sets)
        patch.setattr(I, 'recover_query_table_float', replay)
        patch.setattr(I.SharedBlock, 'responses', response)
        patch.setattr(R, 'prepare_recovery', preparation)
        patch.setattr(R, 'attempt_conditional', attempt)
        patch.setattr(R.RecoveryPlan, 'materialize', build)
        if recovery_cap is not None: patch.setattr(I, 'RECOVERY_BYTE_BUDGET', recovery_cap)
        if fault == 'rss': patch.setattr(I.SE, 'rss_bytes_now', lambda: I.USABLE_BYTES)
        result = I.solve('<bound-recovery>', 10., model=data['source'], binding=binding,
            requested_queries=queries, query_problem=contract if bound else None,
            recovery_policy=policy, seed=SEED, eps=EPS, delta=DELTA,
            table_cap=2, enum_cap=0, mb_cap=4, route='pac', batch=1024,
            check_s=.01, schedule='targeted', compute_deadline=109., return_deadline=110.,
            support_closure=False, evidence_expansion=False, layered_contraction=False,
            ancestral_response=False, crosscheck=False)
    assert all(ledger.live == 0 for ledger in ledgers)
    assert all(attempt._owner.closed and attempt.artifact is None for attempt in attempts)
    json.dumps(result, default=str, allow_nan=False)
    return dict(result=result, samples=samples, batches=batches, replays=replays,
                responses=responses, attempts=attempts, checks=checks, contract=contract)


def bits(a, b):
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    assert a.shape == b.shape
    np.testing.assert_array_equal(a.view(np.uint64), b.view(np.uint64))


@pytest.mark.parametrize('demand, selected', [('all', R.CONDITIONAL), ('last', R.ALIGNED), ('separator', R.NONE)])
def test_real_default_selects_query_work_and_keeps_full_global_stream(monkeypatch, demand, selected):
    old = run(monkeypatch, demand, policy='legacy')
    new = run(monkeypatch, demand)
    m = new['result']['mechanism']
    assert m['route'] == 'pac'
    assert m['recovery_lowering']['bound_query_fingerprint'] == new['contract'].fingerprint
    assert m['recovery_lowering']['planning_window_restarts'] == 0
    assert len(new['batches']) == len(old['batches']) == 2
    assert len(new['samples']) == len(old['samples']) == 3
    for (a, ra), (b, rb) in zip(new['samples'], old['samples']):
        assert ra == rb
        for x, y in zip(a, b): bits(x, y)
    for current, previous in zip(new['batches'], old['batches']):
        for key in ('X', 'SB', 'SXX'): bits(current[key], previous[key])
        for key in ('K', 'alpha', 'eps', 't'): assert current[key] == previous[key]
    for key in ('batch_used', 'rho_X', 'rho_cap', 'sum_X', 'sum_X2', 'draws', 'Kq'):
        assert m[key] == old['result']['mechanism'][key]
    records = m['recovery_lowering']['blocks']
    if selected == R.NONE:
        assert records == [] and not new['responses'] and not new['replays']
        assert m['interior_query_cols'] == m['conditional_dense_blocks'] == 0
        return
    assert len(records) == 1 and records[0]['executed'] == selected
    decision = records[0]['decision']
    assert not decision['elapsed_time_guarantee'] and not decision['complete_model']
    if selected == R.CONDITIONAL:
        assert decision['legacy_score'] == 2264 and decision['shared_score'] == 1174
        assert not new['replays'] and len(old['replays']) == 16
        assert new['responses'] and not old['responses']
        construction = records[0]['construction']
        assert construction['completed_boundary_rows'] == 2
        assert construction['execution_counts']['rows'] == 2
        assert construction['execution_counts']['symbolic_rebuilds'] == 0
        assert not construction['experimental_explicit']
        assert construction['selection_origin'] == R.HEURISTIC
        assert m['conditional_dense_blocks'] == m['dense_blocks'] == 1
        # Incumbent recovery is latest-eliminated first; the shared kernel's
        # own columns are the reverse. Check the actual stream after copying.
        exact = chain_oracle(16)
        columns = [(v, a) for v in reversed(range(3, 19)) for a in range(2)]
        for sample, batch in zip(new['samples'], new['batches']):
            boundary = sample[0][0][:, 0]
            for row in (0, 1, 17, 1023):
                for j, coordinate in enumerate(columns):
                    assert abs(F(float(batch['f'][row, j])) - exact[int(boundary[row])][coordinate]) <= F(construction['response_error_bound'])
    else:
        # The source-bound shared minimum settles this last-target choice.
        # No exact shared forecast or kernel is needed; absence is not zero.
        comparison = records[0]['comparison']
        lower = comparison['shared_lower_bound']
        assert decision['legacy_score'] == comparison['legacy']['declared_primary_cost'] == 14
        assert decision['shared_score'] is None and comparison['shared'] is None
        assert decision['shared_score_lower_bound'] == lower['declared_primary_lower_bound'] == 64
        assert lower['schema'] == 'shared-recovery-lower-bound-1' and lower['kind'] == 'LOWER_BOUND'
        assert lower['input_fingerprint'] == comparison['legacy_lower_bound']['input_fingerprint']
        assert lower['demand_fingerprint'] == records[0]['demand_fingerprint']
        assert lower['boundary_rows'] == 2
        assert comparison['legacy_lower_bound']['guaranteed_replay_eliminations'] == 0
        assert comparison['exact_legacy_inspection'] == 'COMPLETED'
        assert comparison['exact_shared_inspection'] == 'SKIPPED_INCUMBENT_BOUND'
        assert records[0]['status'] == 'INCUMBENT' and decision['proposed'] == R.ALIGNED
        assert new['replays'] == old['replays'] == [18]
        assert not new['responses'] and m['conditional_dense_blocks'] == 0
        assert records[0]['incumbent_completed'] is True
        assert records[0]['incumbent_completed_targets'] == m['interior_queries_recovered'] == 1
        assert records[0]['incumbent_query_work'] == m['query_work'] == 0
        assert m['dense_blocks'] == 1 and m['interior_query_cols'] == 2
        for a, b in zip(new['batches'], old['batches']): bits(a['f'], b['f'])


@pytest.mark.parametrize('fault', ['memory', 'planning', 'margin'])
def test_local_optional_refusal_executes_actual_unchanged_dense_incumbent(monkeypatch, fault):
    old, new = run(monkeypatch, policy='legacy'), run(monkeypatch, fault=fault)
    record = new['result']['mechanism']['recovery_lowering']['blocks'][0]
    assert record['executed'] == R.ALIGNED and record['incumbent_completed']
    assert record['status'] == ('NUMERICAL_MARGIN_DECLINED' if fault == 'margin' else 'LOCAL_REFUSAL')
    assert new['replays'] == old['replays'] and len(new['replays']) == 16
    assert not new['responses']
    for a, b in zip(new['batches'], old['batches']):
        bits(a['X'], b['X']); bits(a['f'], b['f'])


def test_incomplete_materialization_releases_table_and_uses_existing_shared_boundary(monkeypatch):
    new = run(monkeypatch, fault='chunk')
    m = new['result']['mechanism']
    record = m['recovery_lowering']['blocks'][0]
    assert record['status'] == 'LOCAL_REFUSAL' and record['executed'] == 'on_demand_shared'
    assert not record['incumbent_completed'] and record['on_demand_prepared']
    assert m['conditional_dense_blocks'] == 0 and m['shared_blocks'] == 1
    assert m['blocks_window_to_shared'] == 1 and len(new['batches']) == 2
    assert len(new['responses']) > 2 and not new['replays']


def test_global_expiry_does_not_start_fallback_or_publish_partial_table(monkeypatch):
    new = run(monkeypatch, fault='global')
    assert new['result']['outcome'] == 'DEADLINE'
    assert new['result']['published'] == 0
    assert len(new['responses']) == 2 and not new['samples'] and not new['replays']


def test_diagnostic_retention_cannot_overfill_a_previous_dense_allowance(monkeypatch):
    new = run(monkeypatch, recovery_cap=65536)
    m = new['result']['mechanism']
    # The tape cannot fit, so the common resource plan now reserves dense
    # recovery before optional diagnostics can consume its allowance.
    decision = m['recovery_resource_plan']['decisions'][0]
    assert decision['dense_required'] and not decision['shared_admitted']
    assert 'MEMORY' in decision['shared_refusal']
    assert not m['recovery_lowering']['blocks']
    assert new['result']['outcome'] == 'DEADLINE_PARTIAL'
    assert m['recovery_bytes_retained'] <= m['recovery_byte_budget'] == 65536
    assert m['conditional_dense_blocks'] == 0 and m['dense_blocks'] == 1
    assert m['shared_blocks'] == 0 and len(new['batches']) == 2


def test_exhausted_process_memory_is_terminal_not_an_optional_plan_miss(monkeypatch):
    new = run(monkeypatch, fault='rss')
    assert new['result']['outcome'] == 'MEMORY_POLICY_REFUSED'
    assert new['result']['published'] == 0
    assert not new['samples'] and not new['replays'] and not new['responses']


def test_binding_defect_is_never_a_local_heuristic_miss(monkeypatch):
    with pytest.raises(R.RecoveryRefused, match='controlled source mismatch'):
        run(monkeypatch, fault='binding')
    data = fixture(3); contract, binding = problem(data['source'], ((3, 0),))
    with pytest.raises(R.RecoveryRefused, match='BINDING'):
        R.check_query_contract(replace(contract, epsilon=F(1, 2)), data['source'], binding,
                               ((3, 0),), EPS, SEED)


def test_unbound_compatibility_and_zero_cost_precondition_keep_incumbent(monkeypatch):
    unbound = run(monkeypatch, bound=False)
    assert 'recovery_lowering' not in unbound['result']['mechanism']
    assert len(unbound['replays']) == 16 and not unbound['responses']
    zero = run(monkeypatch, zero=True)
    record = zero['result']['mechanism']['recovery_lowering']['blocks'][0]
    assert not record['comparison']['operation_counts_admissible']
    assert record['executed'] == R.ALIGNED and not zero['responses']


def test_bound_column_permutation_and_separate_execution_deadline(monkeypatch):
    data = fixture(4, permuted=True)
    exact = conditional_oracle(data)
    output = [(v, a) for v in reversed(data['order']) for a in (1, 0)]
    with monkeypatch.context() as patch:
        now = {'value': 10.}
        patch.setattr(I, 'tnow', lambda: now['value'])
        plan, budget = prepare(data, deadline=11., execution_deadline=20., output_columns=output)
        now['value'] = 12.  # planning ended; already admitted execution remains valid
        try:
            assert plan.demand.columns == tuple(output)
            assert plan.demand.kernel_columns != plan.demand.columns
            with materialize(plan, R.CONDITIONAL) as artifact:
                for row, state in enumerate(sorted(exact)):
                    for j, coordinate in enumerate(output):
                        assert abs(F(float(values(artifact)[row, j])) - exact[state][1][coordinate]) <= F(artifact.record['response_error_bound'])
        finally:
            plan.close()
    assert budget.live == 0
    for columns in (output[:-1], output[:-1] + output[:1]):
        with pytest.raises(R.RecoveryRefused, match='BINDING'):
            prepare(data, output_columns=columns)


def test_large_integer_trace_and_rational_limbs_are_counted_and_inventory_polls(monkeypatch):
    data = fixture(3)
    fns, *_ = I.BR.integerize(data['source'])
    trace, order, stats = [], [], dict(elim_work=0, eliminations=0)
    live = I.BR.contract(fns, data['cards'], 2, math.inf, stats, trace, order)
    args = dict(source_models=[data['source']], integer_factors=fns+live,
                integer_trace=trace, float_cache={id(f): f for f in data['factors']}, forward=[], deadline=20.)
    monkeypatch.setattr(I, 'tnow', lambda: 10.)
    first = R.construction_live_bytes(**args)
    data['source']['factors'][0]['values'][0] = F(1 << 10000, 3)
    fns[0].bits += 10000
    second = R.construction_live_bytes(**args)
    assert second['source_bytes'] > first['source_bytes']
    assert second['integer_trace_bytes'] > first['integer_trace_bytes']
    assert second['total'] == sum(second[key] for key in ('source_bytes', 'integer_trace_bytes', 'float_input_bytes', 'forward_bytes'))
    monkeypatch.setattr(I, 'tnow', lambda: 20.)
    with pytest.raises(R.RecoveryRefused, match='DEADLINE'):
        R.construction_live_bytes(**args)


def test_second_failed_materialization_preserves_the_first_owned_artifact(monkeypatch):
    data = fixture(16); ledger = CE.Budget(64 << 20); now = {'value': 100.}
    monkeypatch.setattr(I, 'tnow', lambda: now['value'])
    kwargs = {key: value for key, value in data.items() if key != 'source'}
    kwargs.update(targets=None, query_fingerprint=digest('two constructions'), budget=ledger,
                  deadline=101., execution_deadline=110., outer_deadline=120.,
                  retained_byte_cap=8 << 20, max_response_error=F(1, 1000),
                  numerical_base=F(1, 10**8), previous_rho=F(0), epsilon=EPS)
    first = R.attempt_conditional(**kwargs)
    assert first.artifact is not None
    before = values(first.artifact).copy(); retained = ledger.live
    responses, original, build = [], I.SharedBlock.responses, R.RecoveryPlan.materialize

    def one_row(self, **options):
        return build(self, chunk_rows=1, **options)

    def interrupted(self, boundary, deadline):
        responses.append(len(boundary))
        if len(responses) == 2:
            now['value'] = deadline
            raise I.Deadline('second owned construction interrupted')
        return original(self, boundary, deadline)

    monkeypatch.setattr(R.RecoveryPlan, 'materialize', one_row)
    monkeypatch.setattr(I.SharedBlock, 'responses', interrupted)
    second = R.attempt_conditional(**kwargs)
    try:
        assert responses == [1, 1] and second.artifact is None
        assert second.record['status'] == 'LOCAL_REFUSAL'
        assert ledger.live == retained + second.retained_bytes
        bits(values(first.artifact), before)
        assert not values(first.artifact).flags.writeable
        second.close()
        assert ledger.live == retained
        bits(values(first.artifact), before)
    finally:
        second.close(); first.close()
    assert ledger.live == 0


def test_multivalued_axes_have_independent_fraction_truth_under_output_permutation():
    cards = [2, 2, 2, 3, 2, 3, 2]
    scopes = [(0, 1), (1, 2), (0, 2), (3,), (4, 3), (4, 5), (6, 5), (0, 6)]
    source = dict(cards=cards, evidence={}, factors=[])
    for scope in scopes:
        entries = [F(2 + a) for a in range(cards[scope[0]])] if len(scope) == 1 else [
            F(1 + 2*a + 3*b + a*b) for a in range(cards[scope[0]]) for b in range(cards[scope[1]])]
        source['factors'].append(dict(scope=scope, values=entries))
    fns, *_ = I.BR.integerize(source)
    trace, order, stats = [], [], dict(elim_work=0, eliminations=0)
    live = I.BR.contract(fns, cards, 3, math.inf, stats, trace, order)
    selected = next(fn for fn in live if fn.interior)
    assert set(selected.interior) == {3, 4, 5, 6}
    cache = {}
    def conv(fn):
        if id(fn) not in cache: cache[id(fn)] = I.ft_from_int(fn, cards)
        return cache[id(fn)]
    trace_var = {j: v for j, (v, _) in enumerate(trace)}
    step_of = {v: j for j, v in trace_var.items()}
    data = dict(source=source, block=conv(selected), factors=[conv(fn) for fn in fns if fn.facs <= selected.facs],
                order=sorted(selected.interior, key=step_of.get), cards=cards,
                trace_ft=[[conv(fn) for fn in snapshot] for _, snapshot in trace],
                trace_var=trace_var, step_of=step_of,
                source_binding={'source_sha256': digest(source)}, reduction_fingerprint=digest(order))
    exact = conditional_oracle(data)
    output = [(v, state) for v in reversed(data['order']) for state in reversed(range(cards[v]))]
    plan, ledger = prepare(data, output_columns=output)
    try:
        with materialize(plan, R.CONDITIONAL) as artifact:
            for row, boundary in enumerate(sorted(exact)):
                for j, coordinate in enumerate(output):
                    assert abs(F(float(values(artifact)[row, j])) - exact[boundary][1][coordinate]) <= F(artifact.record['response_error_bound'])
    finally:
        plan.close()
    assert ledger.live == 0
