"""Query projection through support reduction, components and the public adapter."""
from fractions import Fraction as F
from pathlib import Path
import time

import pytest

from pgm.algorithms.structural import core, stream_float
from pgm.backends import structural
from pgm.backends.base import AdapterContext
from pgm.model.uai import BoundModel, original_inventory


def cycle():
    return dict(cards=[2] * 4, evidence={}, factors=[
        dict(scope=scope, values=[F(1), F(2), F(3), F(5)])
        for scope in ((0, 1), (1, 2), (2, 3), (3, 0))])


def truth_result(model):
    points = core.brute_force(model)
    return dict(intervals=[[(x, x) for x in row] for row in points], points=points,
                stats={}, certificate={})


def check_selected(result, model, selected):
    expected = core.brute_force(model)
    for v, (row, point) in enumerate(zip(result['intervals'], result['points'])):
        if v not in selected:
            assert row is None and point is None
        else:
            assert len(row) == len(point) == model['cards'][v]
            assert all(lo <= value <= hi for (lo, hi), value in zip(row, expected[v]))
    core._verify_query_output(result['intervals'], result['points'], model['cards'], tuple(selected))


def test_projected_core_contains_independent_truth_and_retains_normalizer():
    model = cycle()
    result = core.solve(model, route='stream', query_variables=(2,), deadline=time.monotonic() + 20)
    check_selected(result, model, (2,))
    assert result['stats']['query_projection']['original_variables'] == [2]
    assert result['stats']['query_projection']['component_mass_checks'] == 'all components retained'
    assert result['stats']['components'][0]['stats']['query_projection'] is True
    assert result['necessity']['explicit_output_fields'] == 2


def test_alias_decoder_maps_only_selected_originals():
    model = cycle()
    model['cards'].append(2)
    model['factors'].append(dict(scope=(0, 4), values=[F(0), F(1), F(1), F(0)]))
    result = core.solve(model, route='stream', query_variables=(4,), deadline=time.monotonic() + 20)
    check_selected(result, model, (4,))
    assert result['stats']['reduction']['aliases'] >= 1
    assert len(result['stats']['query_projection']['reduced_variables']) == 1
    assert result['decoder'][4]['kind'] == 'alias'


def test_evidence_and_reduction_fixed_rows_need_no_selected_numerator():
    model = cycle()
    model['evidence'] = {0: 1}
    result = core.solve(model, route='stream', query_variables=(0,), deadline=time.monotonic() + 20)
    check_selected(result, model, (0,))
    assert result['stats']['query_projection']['reduced_variables'] == []
    assert result['points'][0] == [F(0), F(1)]


def test_unqueried_components_still_execute_mass_check(monkeypatch):
    model = dict(cards=[2] * 4, evidence={}, factors=[
        dict(scope=(0, 1), values=[F(1), F(2), F(3), F(5)]),
        dict(scope=(2, 3), values=[F(1), F(4), F(2), F(7)])])
    calls = []
    execute = core._execute_component
    def guarded(plan, deadline, query_variables=None):
        calls.append(query_variables)
        if query_variables == ():
            raise ValueError('ZERO_EVIDENCE')
        return execute(plan, deadline, query_variables=query_variables)
    monkeypatch.setattr(core, '_execute_component', guarded)
    with pytest.raises(ValueError, match='ZERO_EVIDENCE'):
        core.solve(model, route='stream', query_variables=(0,), deadline=time.monotonic() + 20)
    assert calls == [(0,), ()]


def test_disconnected_zero_component_never_publishes():
    model = dict(cards=[2] * 6, evidence={}, factors=[
        dict(scope=(0, 1), values=[F(1), F(2), F(3), F(5)]),
        *[dict(scope=scope, values=list(map(F, values))) for scope, values in [
            ((2, 3), [1, 0, 0, 1]), ((3, 4), [1, 0, 0, 1]),
            ((4, 5), [1, 0, 0, 1]), ((5, 2), [0, 1, 1, 0])]]])
    with pytest.raises(ValueError, match='ZERO_EVIDENCE'):
        core.solve(model, route='stream', query_variables=(0,), deadline=time.monotonic() + 20)


def test_empty_selection_still_checks_model():
    model = cycle()
    result = core.solve(model, route='stream', query_variables=(), deadline=time.monotonic() + 20)
    assert result['intervals'] == result['points'] == [None] * 4
    assert len(result['stats']['components']) == 1
    assert result['stats']['components'][0]['stats']['configurations'] > 0


def test_exact_range_fallback_reports_full_compute_but_projects_output(monkeypatch):
    def refuse(*args, **kwargs):
        raise stream_float.RangeError('forced range refusal')
    monkeypatch.setattr(stream_float, 'solve', refuse)
    model = cycle()
    result = core.solve(model, route='stream', query_variables=(1,), deadline=time.monotonic() + 20)
    check_selected(result, model, (1,))
    assert result['stats']['components'][0]['stats']['query_projection_fallback'].startswith('all-numerator')


@pytest.mark.parametrize('bad_rows,bad_points', [
    ([None, None], [None, None]),
    ([[(F(0), F(0)), (F(1), F(1))], None], [None, None]),
    ([[(F(0), F(0)), (F(1), F(1))]] * 2, [[F(0), F(1)]] * 2),
])
def test_missing_or_extra_rows_fail_inventory(bad_rows, bad_points):
    with pytest.raises(AssertionError):
        core._verify_query_output(bad_rows, bad_points, [2, 2], (0,))


def test_all_variables_retain_legacy_result_inventory():
    model = cycle()
    result = core.solve(model, route='stream', query_variables=(0, 1, 2, 3), deadline=time.monotonic() + 20)
    assert 'query_projection' not in result['stats']
    assert 'query_projection' not in result['stats']['components'][0]['stats']
    check_selected(result, model, (0, 1, 2, 3))


@pytest.mark.parametrize('policy,mode,enabled,projected', [
    ('automatic', 'auto', True, True),
    ('automatic', 'deterministic', True, True),
    ('automatic', 'exact', True, False),
    ('automatic', 'auto', False, False),
    ('accepted', 'auto', True, False),
    ('experimental', 'auto', True, False),
])
def test_adapter_projection_scope(monkeypatch, policy, mode, enabled, projected):
    model = cycle()
    bound = BoundModel(Path('unused.uai'), model,
                       {'model_sha256': 'a' * 64, 'evidence_sha256': 'b' * 64},
                       original_inventory(model), original_inventory(model, observed=True))
    calls = []
    def fake(actual, **kwargs):
        calls.append(kwargs)
        result = truth_result(actual)
        if 'query_variables' in kwargs:
            result['intervals'] = [row if v == 1 else None for v, row in enumerate(result['intervals'])]
            result['points'] = [row if v == 1 else None for v, row in enumerate(result['points'])]
        return result
    monkeypatch.setattr(core, 'solve', fake)
    context = AdapterContext(deadline=time.monotonic()+10, epsilon=F(1, 200), delta=F(0), request_delta=F(1, 10**6), seed=0,
                             memory_bytes=512 << 20, mode=mode, policy=policy, structural_route='stream',
                             configuration={'query_stream_projection': enabled}, queries=((1, 1),))
    result = structural.run(bound, context)
    assert ('query_variables' in calls[0]) == projected
    if projected:
        assert calls[0]['query_variables'] == (1,)
        assert {(row['var'], row['state']) for row in result['answers']} == {(1, 0), (1, 1)}
    assert result['positive_mass_witness'] is True
