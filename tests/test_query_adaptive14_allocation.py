"""Compute-share scheduling, frozen owners and explicit downstream tradeoffs.

No elapsed-time speed assertion: numerical truth comes from a real tiny forest,
while controlled clocks model setup, work and return charges independently.
"""
from copy import deepcopy
from fractions import Fraction as F
import json
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

from pgm import switchboard
from pgm._policy_api import InferenceRequest as ReferenceRequest
from pgm.backends import structural, worker
from pgm.contracts import InferenceRequest
from pgm.model.uai import load_bound
from pgm.policies import automatic, experimental
from pgm.runtime import attempts
from pgm.runtime.deadlines import publication_reserve
from pgm.runtime.envelope import (AttemptEnvelope, StructuralAllocation,
                                  structural_attempt_allowance, structural_compute_allowance)


def _g(x):
    """Independent rational owner accounting, not production branches."""
    reserve = lambda t: min(F(3, 20), t/10)
    worker = x-reserve(x)
    return worker-reserve(worker)


def _h(q):
    if q <= F(243, 200): return 100*q/81
    if q <= F(27, 20): return 10*q/9+F(3, 20)
    return q+F(3, 10)


@pytest.mark.parametrize('q', [F(0), F(1, 10**12), F(1, 4), F(243, 200),
                              F(5, 4), F(27, 20), F(2), F(1000)])
def test_inverse_matches_independent_rational_reserves(q):
    actual = structural_attempt_allowance(float(q))
    expected = _h(q)
    assert actual == pytest.approx(float(expected), rel=2e-15, abs=0.)
    assert _g(expected) == q
    if q:
        # Strict monotonicity of the exact inverse, including both joins.
        assert _g(expected-F(1, 10**15)*expected) < q


@pytest.mark.parametrize('boundary', [243/200, 27/20])
def test_inverse_representable_neighbors_are_monotone_and_continuous(boundary):
    values = [math.nextafter(boundary, 0.), boundary, math.nextafter(boundary, math.inf)]
    allowances = [structural_attempt_allowance(q) for q in values]
    assert allowances == sorted(allowances)
    for q, allowance in zip(values, allowances):
        assert allowance == pytest.approx(float(_h(F(q))), rel=2e-15, abs=0.)
        assert structural_compute_allowance(allowance) == pytest.approx(q, rel=2e-15, abs=0.)


@pytest.mark.parametrize('remaining', [0., math.ulp(0.), 1e-12, .25, 1.5, 1.65, 2., 20., 1000.])
@pytest.mark.parametrize('fraction', [0., .25, .8, .9, 1.])
def test_allocation_cap_extra_wall_and_downstream_accounting(remaining, fraction):
    allocated = StructuralAllocation.create(0., remaining, fraction)
    record, window = allocated.record(), allocated.envelope
    expected = min(F(remaining), _h(F(remaining)*F(fraction)))
    assert window.attempt_return == pytest.approx(float(expected), rel=3e-15, abs=math.ulp(remaining))
    assert 0 <= window.compute_deadline <= window.worker_return <= window.attempt_return <= remaining
    assert record['effective_compute_s'] == allocated.compute_allowance == window.compute_deadline
    assert record['additional_wall_s'] <= .3+4*math.ulp(remaining)
    assert record['allocated_wall_s']+record['downstream_remaining_if_exhausted_s'] == pytest.approx(remaining)
    assert record['requested_compute_shortfall_s'] == max(0., remaining*fraction-window.compute_deadline)
    if fraction == 1:
        assert window == AttemptEnvelope.create(0., remaining, structural=True)
        assert record['additional_wall_s'] == 0.
    if fraction == .25 and remaining >= 1e-12:
        assert record['downstream_remaining_if_exhausted_s'] >= 56*remaining/81-4*math.ulp(remaining)
    json.dumps(record, allow_nan=False)


@pytest.mark.parametrize('start,remaining', [(100., .001), (2.**32, .0001),
                                           (2.**48, .125), (2.**52, 4.)])
@pytest.mark.parametrize('fraction', [.25, 1.])
def test_late_absolute_clocks_price_achieved_window_without_target_refusal(start, remaining, fraction):
    deadline = start+remaining
    allocated = StructuralAllocation.create(start, deadline, fraction)
    window, record = allocated.envelope, allocated.record()
    assert start <= window.compute_deadline <= window.worker_return <= window.attempt_return <= deadline
    assert record['effective_compute_s'] == window.compute_deadline-start
    assert record['represented_target_shortfall_s'] == max(0., record['represented_target_s']-record['effective_compute_s'])
    assert AttemptEnvelope.from_packet(window.packet(), deadline=window.attempt_return,
                                       now=start, structural=True) == window
    if fraction == 1: assert window == AttemptEnvelope.create(start, deadline, structural=True)


@pytest.mark.parametrize('invalid', [-1., float('inf'), float('-inf'), float('nan'), True, None, '1', 10**400])
def test_inverse_domain_refuses_invalid_desired_compute(invalid):
    with pytest.raises(ValueError): structural_attempt_allowance(invalid)


@pytest.mark.parametrize('start,deadline,fraction', [(0., -1., .25), (0., float('inf'), .25),
    (float('nan'), 1., .25), (True, 2., .25), (-1e308, 1e308, .25),
    (0., 1., -.1), (0., 1., 1.1), (0., 1., float('nan')), (0., 1., True), (0., 10**400, .25)])
def test_allocation_domain_refuses_invalid_times_and_fraction(start, deadline, fraction):
    with pytest.raises(ValueError): StructuralAllocation.create(start, deadline, fraction)


def _choices(fraction):
    return [dict(backend='structural', allowance_fraction=fraction, structural_route='support'),
            dict(backend='block', allowance_fraction=1., structural_route='auto')]


def _forecast(units=0):
    return dict(order=[0], sum_product=units, native_bytes_estimate=1 << 20,
                query_variables=None)


@pytest.mark.parametrize('remaining,fraction', [(1., .25), (5., .25), (10., .25), (1., 1.), (10., 1.)])
def test_policy_native_price_uses_shared_achieved_compute_and_keeps_scout_risk_order(monkeypatch, remaining, fraction):
    req = InferenceRequest('unused', budget=20., memory_mib=256)
    original = _choices(fraction)
    monkeypatch.setattr(automatic, '_incumbent_first', lambda *a: deepcopy(original))
    allocation = StructuralAllocation.create(0., remaining, fraction)
    units = math.floor(automatic.NATIVE_ROWS_PER_SECOND*allocation.compute_allowance)
    meta = dict(native_forecast=_forecast(units), support_reduction_hint=True)
    choices = automatic.candidates(meta, req, remaining)
    config = choices[0]['configuration']['native_exact']
    assert config['identity'] == meta['native_forecast']
    assert config['scout_seconds'] == min(.5, remaining/20, remaining*fraction)
    assert choices[1:] == original[1:]
    assert automatic.risk_allocation(req) == experimental.risk_allocation(req)
    meta['native_forecast']['sum_product'] = units+1
    refused = automatic.candidates(meta, req, remaining)[0]['configuration']['native_exact']
    assert refused['identity'] is None and refused['support_scout'] and refused['source_dag_fallback']


def test_projected_stream_preliminary_price_excludes_the_same_full_share_return_owners(monkeypatch):
    req = InferenceRequest('unused', queries=[(0, 0)], budget=2., memory_mib=256)
    downstream = [dict(backend='block', allowance_fraction=1., structural_route='auto')]
    monkeypatch.setattr(automatic, '_incumbent_first', lambda *a: deepcopy(downstream))
    compute = StructuralAllocation.create(0., 1., 1.).compute_allowance
    units = math.floor(automatic.NATIVE_ROWS_PER_SECOND*compute)
    projection = dict(native_admissible=True, projected_scheduling_units=units, query_variables=[0])
    meta = dict(stream_query_forecast=projection, binary_pairwise_bipartite=True,
                stream_native_admissible=True)
    admitted = automatic.candidates(meta, req, 1.)
    assert admitted[0]['structural_route'] == 'stream' and admitted[0]['allowance_fraction'] == 1.
    projection['projected_scheduling_units'] = units+1
    assert projection['projected_scheduling_units'] < automatic.NATIVE_ROWS_PER_SECOND
    assert automatic.candidates(meta, req, 1.) == downstream


def _tiny_bound(tmp_path):
    path = tmp_path/'tiny.uai'
    path.write_text('MARKOV\n1\n2\n1\n1 0\n2\n1 1\n')
    return load_bound(path, memory_bytes=256 << 20)


def _real_controller_pipeline(tmp_path, monkeypatch, *, fraction, setup=.02, proof_at=.42):
    """Real policy/controller/runtime/worker and exact forest; fake process/clock."""
    from pgm.algorithms.structural import core, native_exact
    bound = _tiny_bound(tmp_path)
    clock = [0.]; commands = []; windows = []; staged = []; calls = []; prices = []
    request = InferenceRequest(bound.path, budget=2., memory_mib=256)
    meta = dict(binding=bound.binding, cards=[2], evidence={}, scopes=[(0,)], n_factors=1,
                native_forecast=_forecast())
    encode, real_candidates = json.dumps, automatic.candidates
    real_attempt, real_normalize = attempts.run_attempt, worker.normalize_result
    receipt = dict(kind='RECEIPT', outcome='COMPLETED', group_empty_at_receipt=True,
                   nested_groups_live_at_receipt=0, cleanup_unresolved=False)

    def plan(*args, **kwargs):
        prices.append(automatic._compute_share(args[2], fraction))
        return real_candidates(*args, **kwargs)[:1]

    def dispatch(choice, req, deadline, directory, number):
        windows.append(AttemptEnvelope.from_packet(choice['execution_window'], deadline=deadline,
                                                   now=clock[0], structural=True))
        return real_attempt(choice, req, deadline, directory, number)

    def encode_setup(value, *args, **kwargs):
        # Configuration now belongs to the already frozen plan. Source-binding
        # serialization remains launch preparation inside the selected envelope.
        if isinstance(value, dict) and set(value) == {'model_sha256', 'evidence_sha256'}:
            clock[0] += setup
        return encode(value, *args, **kwargs)

    def numerical(model, *, deadline, publication_deadline, **kwargs):
        calls.append((clock[0], deadline, publication_deadline))
        clock[0] = proof_at
        # Actual exact arithmetic and verification; only the charged time is
        # synthetic. A passed compute deadline really raises in core.solve.
        return core.solve(model, deadline=deadline, publication_deadline=publication_deadline)

    def normalize(*args, **kwargs):
        result = real_normalize(*args, **kwargs)
        clock[0] += .01
        return result

    class Process:
        pid = 123456789
        returncode = 0
        def __init__(self, command, **kwargs):
            commands.append(command)
            child = command[command.index('--')+1:]
            assert float(child[child.index('--compute-deadline')+1]) == windows[-1].compute_deadline
            assert float(child[child.index('--deadline')+1]) == windows[-1].worker_return
            worker.main(child[3:])
            staged.append(json.loads(Path(child[child.index('--output')+1]).read_text()))
        def poll(self): return self.returncode

    def cleanup(*args, **kwargs):
        clock[0] += .001
        return dict(unresolved=[])

    monkeypatch.setattr(switchboard.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(switchboard, 'inspect_model', lambda *a, **k: deepcopy(meta))
    monkeypatch.setattr(automatic, '_incumbent_first', lambda *a: deepcopy(_choices(fraction)))
    monkeypatch.setattr(switchboard, 'candidate_plan', plan)
    monkeypatch.setattr(switchboard, 'run_attempt', dispatch)
    monkeypatch.setattr(attempts.json, 'dumps', encode_setup)
    monkeypatch.setattr(attempts.subprocess, 'Popen', Process)
    monkeypatch.setattr(attempts, 'kill_owned', cleanup)
    monkeypatch.setattr(attempts, 'ledger_records', lambda *a, **k: [deepcopy(receipt)])
    monkeypatch.setattr(structural, 'modules', lambda: SimpleNamespace(CEX_CAP_BYTES=256 << 20))
    monkeypatch.setattr(native_exact, 'solve', numerical)
    monkeypatch.setitem(worker.BACKENDS, 'structural', structural.run)
    monkeypatch.setattr(worker, 'normalize_result', normalize)
    monkeypatch.setattr(core, 'rss_bytes', lambda: 0)
    result = switchboard.solve(request).to_dict()
    return result, prices, commands, windows, staged, calls


@pytest.mark.parametrize('fraction', [.25, 1.])
def test_policy_controller_runtime_worker_match_and_setup_consumes_frozen_envelope(tmp_path, monkeypatch, fraction):
    result, prices, commands, windows, staged, calls = _real_controller_pipeline(
        tmp_path, monkeypatch, fraction=fraction)
    assert result['outcome'] == 'COMPLETE' and result['published'] == 2
    assert result['positive_mass_witness'] and result['hard_deadline_respected']
    assert len(prices) == len(commands) == len(windows) == len(staged) == len(calls) == 1
    window, record = windows[0], result['attempts'][0]
    stage = record['compute_stage']
    assert prices[0] == stage['planned_compute_s']
    assert record['execution_window'] == window.packet()
    assert calls == [(.02, min(.02+prices[0], window.compute_deadline), window.worker_return)]
    assert stage['paid_setup_s'] == .02
    assert record['native_launch_admission']['remaining_compute_s'] == min(prices[0],window.compute_deadline-.02)
    assert record['native_launch_admission']['hard_compute_remaining_s'] == window.compute_deadline-.02
    assert record['accepted'] and record['delta'] == '0'
    assert staged[0]['compute_deadline_monotonic'] == window.compute_deadline
    assert staged[0]['deadline_monotonic'] == window.worker_return
    assert all(F(row['point']) == F(1, 2) and row['guarantee'] == 'EXACT' for row in result['answers'])
    if fraction == .25:
        previous = AttemptEnvelope.create(0., (2.-publication_reserve(2.))*.25, structural=True)
        assert previous.compute_deadline < calls[0][0]+.40 < window.compute_deadline
        from pgm.algorithms.structural import core
        with pytest.raises(TimeoutError):
            core.solve(dict(cards=[2], evidence={}, factors=[dict(scope=(0,), values=[F(1), F(1)])]),
                       deadline=previous.compute_deadline, publication_deadline=previous.worker_return)
    json.dumps(result, allow_nan=False)


def test_expired_preparation_launches_nothing_and_does_not_rebase(tmp_path, monkeypatch):
    result, prices, commands, windows, staged, calls = _real_controller_pipeline(
        tmp_path, monkeypatch, fraction=.25, setup=2.)
    assert len(windows) == len(prices) == 1 and commands == staged == calls == []
    assert result['published'] == 0 and result['attempts'][0]['outcome'] == 'DEADLINE'
    assert result['attempts'][0]['execution_window'] == windows[0].packet()


def _portfolio(tmp_path, monkeypatch, *, policy='automatic', consume=False, structural_first=True):
    bound = _tiny_bound(tmp_path); clock = [0.]; windows = []
    choices = _choices(.25)
    if not structural_first: choices = [choices[1]]
    req = (InferenceRequest(bound.path, budget=2., memory_mib=256) if policy == 'automatic' else
           ReferenceRequest(bound.path, budget=2., memory_mib=256, policy=policy))
    meta = dict(binding=bound.binding, cards=[2], evidence={}, scopes=[(0,)], n_factors=1)
    def run(choice, request, deadline, directory, number):
        window = AttemptEnvelope.from_packet(choice['execution_window'], deadline=deadline,
            now=clock[0], structural=choice['backend'] == 'structural')
        windows.append(window)
        if choice['backend'] == 'structural':
            clock[0] = deadline if consume else clock[0]+.05
            return None, dict(backend='structural', outcome='FORECAST', accepted=False, delta='0')
        # A fixed synthetic downstream requirement fits the old gross-share
        # remainder but not the enlarged compute-share remainder. The valid
        # certificate itself is computed by the real tiny forest.
        from pgm.algorithms.structural import core
        clock[0] += 1.23
        try:
            exact = core.solve(bound.model, deadline=window.worker_return)
        except TimeoutError:
            return None, dict(backend='block', outcome='DEADLINE', accepted=False, delta=str(request.delta/2))
        rows = [dict(variable=0, var=0, state=a, lo=str(lo), hi=str(hi),
                     point=str(exact['points'][0][a]), guarantee='EXACT')
                for a, (lo, hi) in enumerate(exact['intervals'][0])]
        return dict(outcome='COMPLETE', binding=bound.binding, positive_mass_witness=True,
                    query_problem={'fingerprint': choice['expected_problem']}, answers=rows), dict(
                    backend='block', outcome='COMPLETE', accepted=True, delta=str(request.delta/2))
    monkeypatch.setattr(switchboard.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(switchboard, 'inspect_model', lambda *a, **k: deepcopy(meta))
    monkeypatch.setattr(switchboard, 'candidate_plan', lambda *a, **k: deepcopy(choices))
    monkeypatch.setattr(switchboard, 'run_attempt', run)
    return switchboard.solve(req).to_dict(), windows


def test_early_refusal_leaves_immediate_downstream_work_without_waiting_out_extra_allowance(tmp_path, monkeypatch):
    result, windows = _portfolio(tmp_path, monkeypatch)
    assert result['outcome'] == 'COMPLETE' and result['published'] == 2
    assert windows[1].selected_at == .05 < windows[0].attempt_return
    assert windows[1].attempt_return == pytest.approx(1.85)
    assert windows[1].compute_deadline is None
    assert F(result['attempts'][1]['delta']) == F(result['delta'])/2


def test_consumed_extra_wall_has_a_visible_downstream_cost_not_a_coverage_promise(tmp_path, monkeypatch):
    current, windows = _portfolio(tmp_path, monkeypatch, consume=True)
    old, legacy = _portfolio(tmp_path, monkeypatch, policy='experimental', consume=True)
    assert current['published'] == 0 and old['published'] == 2
    allocation = current['return_boundaries']['optional_admissions'][0]['compute_share_allocation']
    # A pathological setup consuming the full request now has explicit worst
    # case cost: no downstream attempt. No completion-preservation claim is
    # inferred from this scheduling rule.
    assert len(windows) == 1 and windows[0].attempt_return > legacy[1].selected_at
    assert legacy[1].worker_return-legacy[1].selected_at > 1.23
    assert allocation['additional_wall_s'] == pytest.approx(windows[0].attempt_return-legacy[0].attempt_return)
    assert allocation['downstream_remaining_if_exhausted_s'] == 0
    assert old['return_boundaries']['optional_admissions'][0]['compute_share_allocation'] is None


def test_nonstructural_automatic_allocation_is_unchanged(tmp_path, monkeypatch):
    current, windows = _portfolio(tmp_path, monkeypatch, structural_first=False)
    old, legacy = _portfolio(tmp_path, monkeypatch, policy='experimental', structural_first=False)
    assert current['published'] == old['published'] == 2
    assert windows == legacy and windows[0] == AttemptEnvelope.create(0., 1.85)
    assert current['return_boundaries']['optional_admissions'][0]['compute_share_allocation'] is None
