"""First physical admission after a complete reduction is not optional refinement.

Controlled clocks exercise actual closure and physical-forecast polls. The native
call is replaced with a tiny exact oracle or a checked refusal; no compiler is
needed to distinguish the scheduling and ownership boundaries tested here.
"""
from fractions import Fraction as F
from types import SimpleNamespace
import weakref

import pytest

from pgm.algorithms.block import support_closure
from pgm.algorithms.structural import closure_scout, core, native_exact as N
from pgm.planning import features


# The real physical forecast includes a 64 MiB base plus payload/state charges.
# Successful-admission fixtures need headroom above that unchanged base.
CAP = 128 << 20
DEADLINE = 110.


def _model():
    # A weighted alias and an independent fixed variable. Exact closure leaves
    # one nontrivial variable; its complete decoder must still lift both rows.
    return dict(cards=[2, 2, 2], evidence={}, factors=[
        dict(scope=(0, 1), values=list(map(F, [2, 0, 0, 3]))),
        dict(scope=(0,), values=list(map(F, [1, 2]))),
        dict(scope=(2,), values=list(map(F, [0, 1])))])


def _identity(model, work=1000):
    return dict(order=list(range(len(model['cards']))),
                sum_product=work, native_bytes_estimate=1 << 20)


def _oracle(model):
    points = core.brute_force(model)
    return dict(status='CERTIFIED', points=points,
                intervals=[[(p, p) for p in row] for row in points],
                stats={'test_exact_oracle': True}, certificate={'test_exact_oracle': True})


def _forbidden(*args, **kwargs):
    pytest.fail('an inadmissible or incomplete plan reached this operation')


@pytest.fixture
def clock(monkeypatch):
    state = {'now': 100., 'rss': 1 << 20}
    timer = SimpleNamespace(monotonic=lambda: state['now'])
    # Replace module bindings, not the process-global time module used by pytest.
    for module in (N, closure_scout, features):
        monkeypatch.setattr(module, 'time', timer)
    monkeypatch.setattr(support_closure, 'tnow', timer.monotonic)
    monkeypatch.setattr(core, 'rss_bytes', lambda: state['rss'])
    monkeypatch.setattr(N, 'refine_native_order', lambda model, incumbent, **kw: incumbent)
    return state


def _complete_reduction(monkeypatch, clock, *, at=100.4, rss=3 << 20):
    original = closure_scout.reduce
    calls = []

    def reduce(model, **kwargs):
        calls.append(dict(kwargs))
        clock['now'] = at
        result = original(model, **kwargs)
        assert result['status'] == 'REDUCED' and result['model']['cards'] == [2]
        clock['rss'] = rss
        return result

    monkeypatch.setattr(closure_scout, 'reduce', reduce)
    return calls


def _physical_forecast(monkeypatch, clock, *, at=100.6, alter=None):
    original = features.forecast_model
    calls = []

    def forecast(model, **kwargs):
        calls.append(dict(kwargs, cards=list(model['cards'])))
        clock['now'] = at
        result = original(model, **kwargs)
        assert result['order'] == [0], 'the actual complete physical order is required'
        assert N._admitted(result, model, DEADLINE, CAP), (
            'the unmodified real forecast must fit before testing later refusal boundaries')
        if alter is not None:
            alter(result)
        return result

    monkeypatch.setattr(N, 'forecast_model', forecast)
    return calls


def _execute_oracle(monkeypatch):
    calls = []

    def execute(model, order, **kwargs):
        calls.append(dict(kwargs, model=model, order=list(order)))
        return _oracle(model)

    monkeypatch.setattr(N.cex_executor, 'execute', execute)
    return calls


def _solve(model, *, identity=None, scout_seconds=.5, query_variables=None):
    return N.solve(model, deadline=DEADLINE, cap_bytes=CAP,
                   configuration=dict(identity=identity, support_scout=True,
                                      scout_seconds=scout_seconds),
                   query_variables=query_variables)


def test_first_complete_reduced_forecast_uses_attempt_deadline_and_checked_decoder(monkeypatch, clock):
    model = _model()
    reductions = _complete_reduction(monkeypatch, clock)
    forecasts = _physical_forecast(monkeypatch, clock)
    executions = _execute_oracle(monkeypatch)
    result = _solve(model, query_variables=(1, 2))
    trace = result['stats']['native_exact']
    scout = trace['scout']
    assert reductions == [dict(deadline=100.5, byte_ceiling=CAP-(1 << 20))]
    assert len(forecasts) == len(executions) == 1
    assert forecasts[0]['deadline'] == DEADLINE > 100.6 > reductions[0]['deadline']
    assert forecasts[0]['memory_bytes'] == CAP-(3 << 20)
    assert forecasts[0]['query_variables'] == (0,)
    assert trace['identity_admitted'] is False and trace['executor_started'] is True
    assert scout['incumbent_admitted_at_forecast'] is False
    assert scout['physical_forecast_mode'] == 'first_usable_plan'
    assert scout['physical_forecast_deadline_monotonic'] == DEADLINE
    assert scout['physical_forecast_rss_headroom_bytes'] == CAP-(3 << 20)
    call = executions[0]
    assert call['model']['cards'] == [2] and call['order'] == [0]
    assert call['deadline'] == DEADLINE and call['cap_bytes'] == CAP
    assert call['host_reserved_bytes'] == 3 << 20
    assert call['query_variables'] == (0,)
    assert result['points'] == [None, [F(1, 4), F(3, 4)], [F(0), F(1)]]
    truth = core.brute_force(model)
    assert result['points'][1:] == truth[1:]
    assert result['reduction_certificate']['positive_mass'] == 'not established by a nonempty support closure'


def test_admitted_incumbent_keeps_local_cutoff_and_survives_expired_improvement(monkeypatch, clock):
    model = _model()
    reductions = _complete_reduction(monkeypatch, clock)
    forecasts = _physical_forecast(monkeypatch, clock)
    executions = _execute_oracle(monkeypatch)
    result = _solve(model, identity=_identity(model))
    trace = result['stats']['native_exact']
    assert reductions[0]['deadline'] == forecasts[0]['deadline'] == 100.5
    assert len(forecasts) == 1, 'an expired partial forecast must never be retried'
    assert trace['identity_admitted'] is True
    assert trace['scout']['incumbent_admitted_at_forecast'] is True
    assert trace['scout']['physical_forecast_mode'] == 'optional_improvement'
    assert trace['scout']['kind'] == 'DEADLINE'
    assert trace['selected'] == 'identity_native'
    assert executions[0]['model'] is model
    assert result['points'] == core.brute_force(model)


def test_incumbent_is_readmitted_after_reduction_not_from_stale_entry_flag(monkeypatch, clock):
    model = _model()
    _complete_reduction(monkeypatch, clock, at=102.)
    forecasts = _physical_forecast(monkeypatch, clock, at=104.)
    executions = _execute_oracle(monkeypatch)
    # Nine forecast seconds fit at entry; only eight remain after reduction.
    incumbent = _identity(model, work=9 * N.NATIVE_ROWS_PER_SECOND)
    result = _solve(model, identity=incumbent, scout_seconds=3.)
    trace = result['stats']['native_exact']
    assert trace['identity_admitted'] is True
    assert trace['scout']['incumbent_admitted_at_forecast'] is False
    assert trace['scout']['physical_forecast_mode'] == 'first_usable_plan'
    assert forecasts[0]['deadline'] == DEADLINE > 104. > 103.
    assert trace['selected'] == 'reduced_native'
    assert len(executions) == 1 and executions[0]['model']['cards'] == [2]


def test_incomplete_reduction_is_not_extended_or_retried(monkeypatch, clock):
    original = closure_scout.reduce
    calls = []

    def expired(model, **kwargs):
        calls.append(kwargs['deadline'])
        clock['now'] = kwargs['deadline']
        return original(model, **kwargs)

    monkeypatch.setattr(closure_scout, 'reduce', expired)
    monkeypatch.setattr(N, 'forecast_model', _forbidden)
    monkeypatch.setattr(N.cex_executor, 'execute', _forbidden)
    result = _solve(_model())
    trace = result['stats']['native_exact']
    assert calls == [100.5]
    assert result['status'] == N.NO_ADMITTED_NATIVE_PLAN and result['intervals'] is None
    assert trace['scout']['kind'] == 'DEADLINE' and trace['executor_started'] is False
    assert 'reduction' not in trace['scout']
    assert 'physical_forecast_mode' not in trace['scout']


def test_first_forecast_still_obeys_global_expiry_without_retry(monkeypatch, clock):
    _complete_reduction(monkeypatch, clock)
    forecasts = _physical_forecast(monkeypatch, clock, at=DEADLINE)
    monkeypatch.setattr(N.cex_executor, 'execute', _forbidden)
    result = _solve(_model())
    trace = result['stats']['native_exact']
    assert len(forecasts) == 1 and forecasts[0]['deadline'] == DEADLINE
    assert trace['scout']['kind'] == 'DEADLINE'
    assert trace['executor_started'] is False and result['intervals'] is None


@pytest.mark.parametrize('rss', [CAP, CAP + 1])
def test_retained_reduction_and_decoder_are_in_forecast_rss_headroom(monkeypatch, clock, rss):
    _complete_reduction(monkeypatch, clock, rss=rss)
    forecasts = _physical_forecast(monkeypatch, clock)
    monkeypatch.setattr(N.cex_executor, 'execute', _forbidden)
    result = _solve(_model())
    trace = result['stats']['native_exact']
    assert len(forecasts) == 1
    assert forecasts[0]['memory_bytes'] == 1  # existing minimum; real charge must refuse
    assert trace['scout']['physical_forecast_rss_headroom_bytes'] == CAP-rss
    assert trace['scout']['kind'] == 'MEMORY'
    assert trace['executor_started'] is False and result['intervals'] is None


@pytest.mark.parametrize('field,value', [
    ('sum_product', 20 * N.NATIVE_ROWS_PER_SECOND),
    ('native_bytes_estimate', CAP + 1),
])
def test_complete_forecast_requires_real_execution_admission(monkeypatch, clock, field, value):
    _complete_reduction(monkeypatch, clock)
    forecasts = _physical_forecast(monkeypatch, clock, alter=lambda result: result.update({field: value}))
    monkeypatch.setattr(N.cex_executor, 'execute', _forbidden)
    result = _solve(_model())
    trace = result['stats']['native_exact']
    assert len(forecasts) == 1 and trace['scout']['physical_forecast']['order'] == [0]
    assert trace['scout']['status'] == 'NOT_ADMITTED'
    assert result['status'] == N.NO_ADMITTED_NATIVE_PLAN
    assert trace['executor_started'] is False and result['intervals'] is None


def test_selected_forecast_is_readmitted_after_optional_refinement(monkeypatch, clock):
    _complete_reduction(monkeypatch, clock)
    _physical_forecast(monkeypatch, clock)
    refinements = []

    def expire(model, incumbent, **kwargs):
        refinements.append(kwargs)
        clock['now'] = DEADLINE
        return incumbent

    monkeypatch.setattr(N, 'refine_native_order', expire)
    monkeypatch.setattr(N.cex_executor, 'execute', _forbidden)
    result = _solve(_model())
    assert len(refinements) == 1 and refinements[0]['deadline'] <= DEADLINE
    assert result['status'] == N.NO_ADMITTED_NATIVE_PLAN
    assert result['stats']['native_exact']['executor_started'] is False


def test_native_host_admission_refusal_still_withholds_every_row(monkeypatch, clock):
    _complete_reduction(monkeypatch, clock)
    _physical_forecast(monkeypatch, clock)
    calls = []

    def refuse(model, order, **kwargs):
        calls.append(kwargs)
        assert kwargs['host_reserved_bytes'] == clock['rss']
        assert kwargs['cap_bytes'] == CAP and kwargs['deadline'] == DEADLINE
        raise N.cex_executor.Stop('MEMORY', 'controlled native host admission refusal', {})

    monkeypatch.setattr(N.cex_executor, 'execute', refuse)
    result = _solve(_model())
    assert len(calls) == 1
    assert result['status'] == 'REFUSED' and result['refusal'] == 'MEMORY'
    assert result['intervals'] is None and result['points'] is None
    assert result['stats']['native_exact']['executor_started'] is True


def test_rejected_optional_reduction_is_released_before_identity_execution(monkeypatch, clock):
    class Tracked(dict):
        pass

    original = closure_scout.reduce
    references = []

    def reduce(model, **kwargs):
        result = original(model, **kwargs)
        result['model'] = Tracked(result['model'])
        result = Tracked(result)
        references.extend([weakref.ref(result), weakref.ref(result['model'])])
        return result

    def refuse(*args, **kwargs):
        raise features.PlanningRefused('MEMORY', 'controlled optional forecast refusal')

    model = _model()
    calls = []

    def execute(actual, order, **kwargs):
        calls.append(True)
        assert actual is model
        assert references and all(reference() is None for reference in references)
        return _oracle(actual)

    monkeypatch.setattr(closure_scout, 'reduce', reduce)
    monkeypatch.setattr(N, 'forecast_model', refuse)
    monkeypatch.setattr(N.cex_executor, 'execute', execute)
    result = _solve(model, identity=_identity(model))
    assert calls == [True]
    assert result['stats']['native_exact']['selected'] == 'identity_native'

