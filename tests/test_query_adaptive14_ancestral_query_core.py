"""Ancestral demand changes response leaves, never the original probability law."""
import ast
from copy import deepcopy
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
import inspect
import math
from pathlib import Path
import subprocess
import time
from types import ModuleType, SimpleNamespace

import pytest

from pgm.algorithms.block import ancestral_response as AR
from pgm.algorithms.block import layered_contraction as LC


FROZEN = '5665ddb5ad103d4716338e9f9dfd254b1fac537a'
FROZEN_SHA = '97701f28e5f6d8b885d187e498aab726224d6ed32e2eb642f1811458d8f91d4e'
COEFFICIENT_FROZEN = '76586a585bacab4c8362fc61971b073deffe2af8'
COEFFICIENT_FROZEN_SHA = '190efef7ae47b4497d02b5a66ac28f51ca7b8a7e08a2ad0a6c2fd23f980728ae'
QUERY = 'e' * 64


def factor(cards, scope, fn):
    return dict(scope=tuple(scope), values=[F(fn(dict(zip(scope, a))))
        for a in product(*(range(cards[v]) for v in scope))])


def fixture(k=3, nested=False, shared_selector=False, evidence=None, zero=False):
    """A0/B1/C2/D3/S4/T5/E6; A is retained and B,C,D are erased."""
    cards = [k, k, k, k, 2, 2, 2]
    selector = 4 if shared_selector else 5
    parent = 2 if nested else 0
    fs = [dict(scope=(0,), values=[F(a+1, 3) for a in range(k)]),
          dict(scope=(1,), values=[F(a+2, 5) for a in range(k)]),
          dict(scope=(4,), values=[F(1, 2)] * 2),
          dict(scope=(5,), values=[F(1, 2)] * 2),
          factor(cards, (2, 0, 1, 4), lambda a: a[2] == a[0 if a[4] == 0 else 1]),
          factor(cards, (3, parent, 1, selector), lambda a: a[3] == a[parent if a[selector] == 0 else 1]),
          factor(cards, (0, 6), lambda a: F(2+a[0]+3*a[6], 11)),
          dict(scope=(), values=[F(5, 7)])]
    if zero: fs[-2]['values'] = [F(0)] * len(fs[-2]['values'])
    return dict(cards=cards, factors=fs, evidence=dict(evidence or {}))


def path_fixture(k=2, rhos=(F(-3, 5), F(0)), evidence=None):
    """A0/B1/C2/S03/S14/S25; S0,S1 erase to retained boundary S2."""
    cards = [k, k, k, 2, 2, 2, k, k]
    fs = [dict(scope=(0,), values=[F(a+1, 3) for a in range(k)]),
          dict(scope=(1,), values=[F(a+2, 5) for a in range(k)]),
          dict(scope=(3,), values=[F(1, 2)] * 2),
          factor(cards, (2, 0, 1, 3), lambda a: a[2] == a[0 if a[3] == 0 else 1]),
          factor(cards, (6, 0, 1, 4), lambda a: a[6] == a[0 if a[4] == 0 else 1]),
          factor(cards, (7, 0, 1, 5), lambda a: a[7] == a[0 if a[5] == 0 else 1]),
          factor(cards, (0, 5), lambda a: F(2+a[0]+3*a[5], 11)),
          dict(scope=(), values=[F(5, 7)])]
    for i, rho in enumerate(rhos):
        fs.append(factor(cards, (3+i, 4+i),
            lambda a, i=i, rho=rho: (1+rho)/2 if a[3+i] == a[4+i] else (1-rho)/2))
    return dict(cards=cards, factors=fs, evidence=dict(evidence or {}))


def binding(model):
    return dict(source_sha256=sha256(repr(model).encode()).hexdigest())


def original_truth(model):
    """Independent full assignment enumeration; returns exact Z and all marginals."""
    if math.prod(model['cards']) > 1 << 16: raise AssertionError('oversized exact test oracle')
    mass = F(0)
    sums = {(v, a): F(0) for v, k in enumerate(model['cards']) for a in range(k)}
    for states in product(*(range(k) for k in model['cards'])):
        if any(states[v] != a for v, a in model.get('evidence', {}).items()): continue
        weight = F(1)
        for f in model['factors']:
            index = 0
            for v in f['scope']: index = index * model['cards'][v] + states[v]
            weight *= f['values'][index]
        mass += weight
        for v, a in enumerate(states): sums[v, a] += weight
    return mass, ({key: value/mass for key, value in sums.items()} if mass else None)


def exact_result(plan):
    """LC-shaped exact augmented oracle, only for controlled adapter/decode tests."""
    mass, truth = original_truth(plan.aug)
    if not mass: raise LC.ZeroEvidence('independent exact augmented oracle has zero mass')
    intervals = [[(truth[v, a], truth[v, a]) for a in range(k)] for v, k in enumerate(plan.aug['cards'])]
    points = [[truth[v, a] for a in range(k)] for v, k in enumerate(plan.aug['cards'])]
    return SimpleNamespace(intervals=intervals, points=points, Z_lo=mass, Z_hi=mass,
        Z_point=mass, Z_label=0, stats=dict(counters={}, max_width_float=0.),
        certificate=dict(method='independent exact enumeration test oracle'))


@pytest.fixture(autouse=True)
def controlled_clocks(monkeypatch):
    monkeypatch.setattr(AR, 'tnow', lambda: 1.)
    monkeypatch.setattr(LC, 'tnow', lambda: 1.)


@pytest.fixture
def legacy(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    source = subprocess.check_output(['git', 'show', FROZEN + ':src/pgm/algorithms/block/ancestral_response.py'], cwd=root)
    assert sha256(source).hexdigest() == FROZEN_SHA
    module = ModuleType('frozen_ancestral_query_reference')
    module.__file__ = AR.__file__
    exec(compile(source, '<frozen-J-ancestral>', 'exec'), module.__dict__)
    monkeypatch.setattr(module, 'tnow', lambda: 1.)
    return module


@pytest.fixture
def coefficient_legacy(monkeypatch):
    """K keeps all coefficient work even when it selects auxiliary demand."""
    root = Path(__file__).resolve().parents[1]
    source = subprocess.check_output(['git', 'show', COEFFICIENT_FROZEN + ':src/pgm/algorithms/block/ancestral_response.py'], cwd=root)
    assert sha256(source).hexdigest() == COEFFICIENT_FROZEN_SHA
    module = ModuleType('frozen_ancestral_coefficient_reference')
    module.__file__ = AR.__file__
    exec(compile(source, '<frozen-K-ancestral>', 'exec'), module.__dict__)
    monkeypatch.setattr(module, 'tnow', lambda: 1.)
    return module


def recognize(model, targets=None, **kwargs):
    options = dict(deadline=100., construction_s=50., binding=binding(model),
        query_variables=targets, query_fingerprint=QUERY if targets is not None else None)
    options.update(kwargs)
    return AR.recognize(model, **options)


def query_count(model):
    return sum(k for v, k in enumerate(model['cards']) if v not in model.get('evidence', {}))


def expected_variables(model, targets):
    return sorted(v for v in range(len(model['cards'])) if v not in model.get('evidence', {})
                  and (targets is None or v in targets))


def assert_decoded(model, plan, result, targets):
    z, exact = original_truth(model)
    assert z > 0 and result.Z_lo <= z <= result.Z_hi
    answers, policies = AR.decode(plan, result, F(1, 200), deadline=100.)
    assert sorted(answers) == expected_variables(model, targets)
    for v, rows in answers.items():
        assert len(rows) == model['cards'][v]
        assert sum(lo for lo, hi, p in rows) <= 1 <= sum(hi for lo, hi, p in rows)
        assert sum(p for lo, hi, p in rows) == 1
        for a, (lo, hi, point) in enumerate(rows):
            assert 0 <= lo <= exact[v, a] <= hi <= 1
            assert lo <= point <= hi and max(point-lo, hi-point) <= F(1, 200)
    assert sum(policies.values()) == len(answers)
    return answers


def state(plan):
    return {name: deepcopy(getattr(plan, name)) for name in AR.Plan.__slots__
            if name not in ('forecast', 'recognition_s')}


def recording_clock(log, stop=None):
    def clock():
        caller = inspect.currentframe().f_back
        where = caller.f_locals.get('where', caller.f_code.co_name)
        log.append(where)
        return 100. if stop is not None and stop(caller, where) else 1.
    return clock


def test_none_keeps_frozen_k_closure_cells_and_filter_has_no_closure(coefficient_legacy):
    assert AR.recognize.__code__.co_cellvars == coefficient_legacy.recognize.__code__.co_cellvars
    assert AR.recognize.__code__.co_freevars == coefficient_legacy.recognize.__code__.co_freevars
    assert AR._demanded_coefficients.__closure__ is None
    assert AR._demanded_coefficients.__code__.co_freevars == ()


@pytest.mark.parametrize('model', [fixture(), fixture(nested=True, k=2), path_fixture(), fixture(evidence={6: 1})])
def test_none_preserves_frozen_plan_bytes_clock_forecast_and_decode(monkeypatch, legacy, model):
    old_calls, new_calls = [], []
    monkeypatch.setattr(legacy, 'tnow', recording_clock(old_calls))
    monkeypatch.setattr(AR, 'tnow', recording_clock(new_calls))
    old = legacy.recognize(model, deadline=100., construction_s=50., binding=binding(model))
    new = recognize(model)
    assert type(new) is AR.Plan and AR.Plan.__slots__ == legacy.Plan.__slots__
    assert not hasattr(new, 'requested_variables')
    assert old_calls == new_calls
    assert state(old) == state(new)
    assert AR.forecast(new, 20., query_count(model)) == legacy.forecast(old, 20., query_count(model))
    old_calls.clear(); new_calls.clear()
    result = exact_result(new)
    assert AR.decode(new, result, F(1, 200), 100.) == legacy.decode(old, result, F(1, 200), 100.)
    assert old_calls == new_calls
    assert_decoded(model, new, result, None)


@pytest.mark.parametrize('evidence', [{}, {6: 1}])
def test_explicit_all_canonicalizes_with_only_declared_validation_cost(evidence):
    model = fixture(evidence=evidence)
    full = recognize(model)
    targets = tuple(reversed(range(len(model['cards']))))
    explicit = recognize(model, targets)
    assert type(explicit) is AR.Plan and not hasattr(explicit, 'requested_variables')
    a, b = state(full), state(explicit)
    extra = 1536 + 192 * len(targets)
    assert b.pop('bytes_charged') - a.pop('bytes_charged') == extra
    assert b['structure'].pop('construction_bytes_charged') - a['structure'].pop('construction_bytes_charged') == extra
    assert a == b
    assert AR.forecast(full, 3., query_count(model)) == AR.forecast(explicit, 3., query_count(model))
    assert_decoded(model, explicit, exact_result(explicit), None)


def test_selected_child_removes_actual_sources_and_native_variables():
    model = fixture(); saved = deepcopy(model)
    full, selected = recognize(model), recognize(model, (2,))
    assert selected.requested_variables == (2,)
    assert selected.query_fingerprint == QUERY and selected.binding == binding(model)
    assert selected.mapping == full.mapping and selected.retained == full.retained
    assert selected.selector_transport == full.selector_transport and selected.scalar == full.scalar
    assert selected.structure['erased_factors'] == full.structure['erased_factors']
    assert selected.structure['predicate_checks'] == full.structure['predicate_checks']
    assert set(selected.decoder) == {2} and set(full.decoder) == {1, 2, 3}
    assert len(full.qvar) == 6 and len(selected.qvar) == 3
    assert len(full.aug['cards']) - len(selected.aug['cards']) == 3
    assert len(full.aug['factors']) - len(selected.aug['factors']) == 3
    assert full.volume['native_coordinates'] - selected.volume['native_coordinates'] == 6
    assert full.volume['source_entries'] - selected.volume['source_entries'] == 36
    assert full.volume['retained_sources'] - selected.volume['retained_sources'] == 3
    assert original_truth(full.aug)[0] == original_truth(selected.aug)[0] == original_truth(model)[0]
    assert model == saved
    fc = AR.forecast(selected, 4.)
    native = LC.forecast(SimpleNamespace(volume=selected.volume, cards=selected.aug['cards']), 4.)
    terms = sum(len(poly) for rows in selected.decoder.values() for poly in rows)
    assert fc['forecast_bytes'] == native['forecast_bytes'] + 320 * terms + 1200 * query_count(model)
    assert fc['decode_coordinates'] == 3
    assert fc['decode_rows_bytes'] == 3600
    assert fc['unknown_placeholder_rows_bytes'] == 1200 * (query_count(model)-3)
    assert fc['decode_terms'] < AR.forecast(full, 4., query_count(model))['decode_terms']
    assert selected.structure['query_demand']['compiled_auxiliary_entries'] == 36
    json.dumps(selected.structure, allow_nan=False)
    assert_decoded(model, selected, exact_result(selected), (2,))


@pytest.mark.parametrize('targets', [(0,), (1,), (2,), (2, 3), (0, 1, 3), (4,), (), (6,)])
@pytest.mark.parametrize('evidence', [{}, {6: 1}])
def test_original_full_state_demand_matches_independent_rational_model(targets, evidence):
    model = fixture(evidence=evidence)
    plan = recognize(model, targets)
    assert plan.requested_variables == tuple(expected_variables(model, targets))
    assert plan.requested_coordinates_count == sum(model['cards'][v] for v in plan.requested_variables)
    assert plan.original_coordinates_count == query_count(model)
    assert_decoded(model, plan, exact_result(plan), targets)
    if not plan.requested_variables:
        assert plan.decoder == {} and plan.qvar == {}
        assert original_truth(plan.aug)[0] > 0


def test_every_selected_auxiliary_is_a_normalized_independent_leaf():
    model = fixture(k=2, nested=True)
    plan = recognize(model, (3,))
    assert any(key[0] < 0 and len(key[2]) > 1 for key in plan.qvar)
    assert any(key[0] >= 0 for key in plan.qvar)
    auxiliaries = set(plan.qvar.values())
    for y in auxiliaries:
        occurrences = [f for f in plan.aug['factors'] if y in f['scope']]
        assert len(occurrences) == 1 and y not in plan.aug['evidence']
        f = occurrences[0]
        assert f['scope'][-1] == y and set(f['scope']) & auxiliaries == {y}
        assert plan.aug['cards'][y] == 2
        # Last axis is Boolean: consecutive source entries form every
        # retained assignment's complete y sum, independently of AR.decode.
        assert all(a+b == 1 for a, b in zip(f['values'][::2], f['values'][1::2]))
    assert original_truth(model)[0] == original_truth(plan.aug)[0]
    assert_decoded(model, plan, exact_result(plan), (3,))


def test_shared_query_keys_are_deduplicated_without_losing_requested_children():
    model = fixture(shared_selector=True)
    one, both = recognize(model, (2,)), recognize(model, (2, 3))
    assert one.qvar == both.qvar and len(one.qvar) == 3
    assert one.aug == both.aug
    assert set(both.decoder) == {2, 3}
    assert_decoded(model, both, exact_result(both), (2, 3))


@pytest.mark.parametrize('rhos', [(F(-3, 5), F(2, 7)), (F(-3, 5), F(0))])
@pytest.mark.parametrize('targets', [(3,), (4,), (2,), (2, 3, 4), ()])
def test_removed_selector_paths_include_negative_and_zero_transport(rhos, targets):
    model = path_fixture(rhos=rhos)
    plan = recognize(model, targets)
    assert plan.removed_selectors == [3, 4]
    assert plan.selector_transport == {4: (5, rhos[1]), 3: (5, rhos[0]*rhos[1])}
    assert plan.structure['cut_paths'] == 1
    if targets in ((3,), (4,), ()):
        assert not plan.qvar and not plan.decoder
    assert_decoded(model, plan, exact_result(plan), targets)


def test_duplicate_founder_weights_scalars_and_unrequested_likelihood_remain():
    model = fixture()
    model['factors'].append(dict(scope=(1,), values=[F(3, 2), F(2, 7), F(5, 3)]))
    model['factors'].append(dict(scope=(), values=[F(11, 13)]))
    full, selected = recognize(model), recognize(model, (2,))
    assert full.scalar == selected.scalar == sum(x*y for x, y in zip(model['factors'][1]['values'], model['factors'][-2]['values']))
    assert full.structure['erased_factors'] == selected.structure['erased_factors']
    assert_decoded(model, selected, exact_result(selected), (2,))
    # A likelihood on an unrequested child still retains that child and all
    # its ancestors. Demand never authorizes erasing probability-law sources.
    model['factors'].append(dict(scope=(3,), values=[F(1), F(2), F(0)]))
    full, selected = recognize(model), recognize(model, (2,))
    assert 3 in selected.retained and 1 in selected.retained
    assert full.retained == selected.retained and full.scalar == selected.scalar
    assert_decoded(model, selected, exact_result(selected), (2,))


@pytest.mark.parametrize('targets', [(), (0,), (2,)])
def test_zero_founder_still_refuses_before_any_decoder(targets):
    model = fixture(); model['factors'][1]['values'] = [F(0)] * 3
    with pytest.raises(AR.ZeroMass, match='zero total weight'):
        recognize(model, targets)


@pytest.mark.parametrize('bad', [True, iter([2]), '2', (True,), (2.,), (-1,), (7,), (2, 2)])
def test_invalid_original_masks_never_construct_a_plan(bad):
    with pytest.raises(ValueError): recognize(fixture(), bad)


def test_observed_duplicates_do_not_disappear_during_normalization():
    with pytest.raises(ValueError, match='duplicate'):
        recognize(fixture(evidence={6: 1}), (6, 6))


@pytest.mark.parametrize('fingerprint', ['', 'f'*63, 'F'*64, 'g'*64, True])
def test_selected_query_fingerprint_is_strict(fingerprint):
    with pytest.raises(ValueError, match='fingerprint'):
        recognize(fixture(), (2,), query_fingerprint=fingerprint)


def test_stored_demand_is_immutable_and_forecast_cannot_underprice_it():
    query = [3, 2]
    plan = recognize(fixture(), query)
    query.clear()
    assert plan.requested_variables == (2, 3)
    assert AR.forecast(plan, 5.) == AR.forecast(plan, 5., 6)
    for invalid in (0, 3, 21, True, 6.):
        with pytest.raises(ValueError, match='bound original query'):
            AR.forecast(plan, 5., invalid)


def test_selected_descriptor_is_admitted_before_any_role_or_auxiliary_work(monkeypatch):
    def forbidden(*args, **kwargs): raise AssertionError('role work ran without descriptor admission')
    monkeypatch.setattr(AR, '_mux_roles', forbidden)
    with pytest.raises(AR.ResourceRefused, match='query descriptor'):
        recognize(fixture(), (), byte_limit=1535)


def test_empty_demand_skips_coefficients_but_full_demand_keeps_its_cap(coefficient_legacy):
    # K's old empty-demand refusal is retained as a reference. The successor
    # removes that unused symbolic work, without changing the full-query path.
    with pytest.raises(AR.ResourceRefused, match='live sparse response terms'):
        recognize(fixture(), max_live_terms=0)
    with pytest.raises(coefficient_legacy.ResourceRefused, match='live sparse response terms'):
        coefficient_legacy.recognize(fixture(), deadline=100., construction_s=50.,
                                    query_variables=(), max_live_terms=0)
    empty = recognize(fixture(), (), max_live_terms=0)
    assert empty.decoder == {} and empty.qvar == {}
    assert_decoded(fixture(), empty, exact_result(empty), ())
    with pytest.raises(AR.ResourceRefused, match='appended query entries'):
        recognize(fixture(), (2,), max_query_entries=35)
    assert recognize(fixture(), (), max_query_entries=0).qvar == {}
    assert recognize(fixture(), (2,), max_query_entries=36).structure['query_demand']['compiled_auxiliary_entries'] == 36


@pytest.mark.parametrize('where', ['inside the original query normalization', 'inside the original query evidence removal',
                                  'inside the original query inventory', 'before the coefficient demand closure',
                                  'inside the coefficient demand seeds', 'inside the coefficient demand order',
                                  'inside the transport', 'before the plan is returned'])
def test_selected_recognition_cutoffs_remain_atomic_even_through_skipped_transport(monkeypatch, where):
    calls = []
    model = fixture(evidence={6: 1})
    # Retained-only demand skips all coefficient arithmetic. Its new dependency
    # and order-filter cutoffs replace K's unused per-allele recurrence poll.
    monkeypatch.setattr(AR, 'tnow', recording_clock(calls, lambda frame, label: label == where))
    with pytest.raises(AR.RecognitionRefused, match='construction allowance'):
        recognize(model, (0,))
    assert where in calls


@pytest.mark.parametrize('where', ['inside the coefficient demand closure', 'inside the response recursion'])
def test_requested_response_dependency_and_recursion_cutoffs_are_atomic(monkeypatch, where):
    calls = []
    monkeypatch.setattr(AR, 'tnow', recording_clock(calls, lambda frame, label: label == where))
    with pytest.raises(AR.RecognitionRefused, match='construction allowance'):
        recognize(fixture(), (2,))
    assert where in calls


def coefficient_observer(monkeypatch, module):
    """Observe actual coefficient execution under controlled clocks, not output counts."""
    captured, visited = [], []
    def clock():
        caller = inspect.currentframe().f_back
        where = caller.f_locals.get('where')
        if where == 'inside the response recursion':
            visited.append(caller.f_back.f_locals['v'])
        if where == 'inside the transport' and not captured:
            captured.append(caller.f_back.f_locals['coeff'])
        return 1.
    monkeypatch.setattr(module, 'tnow', clock)
    return captured, visited


@pytest.mark.parametrize('model,targets', [
    (fixture(), (2,)), (fixture(), (1,)), (fixture(), ()),
    (fixture(nested=True, k=2), (3,)),
    (fixture(nested=True, k=2), (2, 3)),
    (fixture(shared_selector=True), (2, 3)),
    (fixture(evidence={6: 1}), (0,)),
    (path_fixture(), (3,)), (path_fixture(), (2, 3, 4)),
])
def test_dependency_coefficients_and_selected_physical_plan_equal_frozen_k(monkeypatch, coefficient_legacy, model, targets):
    old_coeff, old_visits = coefficient_observer(monkeypatch, coefficient_legacy)
    new_coeff, new_visits = coefficient_observer(monkeypatch, AR)
    old = coefficient_legacy.recognize(model, deadline=100., construction_s=50., binding=binding(model),
                                      query_variables=targets, query_fingerprint=QUERY)
    new = recognize(model, targets)
    assert old_coeff and new_coeff
    assert len(new_visits) == len(set(new_visits))
    assert set(new_visits) == set(new_coeff[0])
    assert new_coeff[0] == {v: old_coeff[0][v] for v in new_coeff[0]}
    assert len(new_visits) <= len(old_visits)
    before, after = state(old), state(new)
    before.pop('bytes_charged'); after.pop('bytes_charged')
    for value in (before, after):
        value['structure'].pop('construction_bytes_charged')
        demand = value['structure']['query_demand']
        for key in list(demand):
            if key.startswith('coefficient_'): demand.pop(key)
    assert before == after
    assert AR.forecast(new, 10.) == coefficient_legacy.forecast(old, 10.)
    assert_decoded(model, new, exact_result(new), targets)


@pytest.mark.parametrize('targets', [(), (0,), (4,), (6,)])
def test_nonallele_response_demands_execute_no_coefficient_arithmetic(monkeypatch, targets):
    captured, visited = coefficient_observer(monkeypatch, AR)
    model = fixture()
    plan = recognize(model, targets)
    assert captured == [{}] and visited == []
    assert_decoded(model, plan, exact_result(plan), targets)


def test_coefficient_closure_stops_at_retained_child_and_shares_ancestors(monkeypatch):
    model = fixture(k=2, nested=True)
    model['factors'].append(dict(scope=(2,), values=[F(2), F(3)]))
    # The opaque likelihood retains C2 and both parents. Query D3 needs the
    # retained C2/B1 indicators, but no A0 coefficient despite its source role.
    captured, visited = coefficient_observer(monkeypatch, AR)
    plan = recognize(model, (3,))
    assert set(visited) == {1, 2, 3} and len(visited) == 3
    assert set(captured[0]) == {1, 2, 3}
    assert 0 in plan.retained and 2 in plan.retained
    assert_decoded(model, plan, exact_result(plan), (3,))

    captured.clear(); visited.clear()
    model = fixture(k=2, nested=True)
    both = recognize(model, (2, 3))
    assert set(visited) == {0, 1, 2, 3} and len(visited) == 4
    assert_decoded(model, both, exact_result(both), (2, 3))


def test_unrequested_branch_no_longer_spends_selected_term_cap(monkeypatch, coefficient_legacy):
    model = fixture(k=2)
    # Two root rows and the two selected-child rows fit twelve live terms;
    # K/full recursion additionally constructs the unrequested sibling.
    with pytest.raises(coefficient_legacy.ResourceRefused, match='live sparse response terms'):
        coefficient_legacy.recognize(model, deadline=100., construction_s=50.,
                                    query_variables=(2,), max_live_terms=12)
    with pytest.raises(AR.ResourceRefused, match='live sparse response terms'):
        recognize(model, max_live_terms=12)
    captured, visited = coefficient_observer(monkeypatch, AR)
    plan = recognize(model, (2,), max_live_terms=12)
    assert set(plan.decoder) == {2}
    assert set(visited) == {0, 1, 2} and len(visited) == 3
    assert set(captured[0]) == {0, 1, 2}
    assert_decoded(model, plan, exact_result(plan), (2,))


@pytest.mark.parametrize('targets', [(), (0,), (2,), (2, 3)])
def test_dependency_marks_reuse_only_existing_dead_topology_slots(monkeypatch, targets):
    before, after = {}, {}
    def clock():
        caller = inspect.currentframe().f_back
        where = caller.f_locals.get('where')
        if where == 'before the coefficient demand closure':
            frame = caller.f_back.f_locals
            assert all(value == 0 for value in frame['indeg'].values())
            before.update(marks=frame['indeg'], keys=frozenset(frame['indeg']), order=tuple(frame['order']))
        elif where == 'inside the transport' and not after:
            frame = caller.f_back.f_locals
            after.update(marks=frame['indeg'], keys=frozenset(frame['indeg']), order=tuple(frame['order']),
                         coefficients=frozenset(frame['coeff']))
        return 1.
    monkeypatch.setattr(AR, 'tnow', clock)
    recognize(fixture(k=2, nested=True), targets)
    assert before and after
    assert after['marks'] is before['marks']
    assert after['keys'] == before['keys'] == frozenset((0, 1, 2, 3))
    assert after['order'] == before['order']
    assert set(after['marks'].values()) <= {0, 1}
    assert {v for v, mark in after['marks'].items() if mark} == after['coefficients']


@pytest.mark.parametrize('model,targets,all_coefficients', [
    (fixture(), (), False), (fixture(), (0,), False), (fixture(), (2,), False),
    (fixture(k=2, nested=True), (3,), True),
    (fixture(k=2, nested=True), (2, 3), True),
])
def test_selected_construction_preserves_frozen_k_byte_admission(monkeypatch, coefficient_legacy, model, targets, all_coefficients):
    old_charges, new_charges = [], []
    for module, records in ((coefficient_legacy, old_charges), (AR, new_charges)):
        charge = module.Budget.charge
        def observed(self, amount, what, charge=charge, records=records):
            records.append((amount, what))
            return charge(self, amount, what)
        monkeypatch.setattr(module.Budget, 'charge', observed)
    old = coefficient_legacy.recognize(model, deadline=100., construction_s=50., binding=binding(model),
                                      query_variables=targets, query_fingerprint=QUERY)
    new = recognize(model, targets, byte_limit=old.bytes_charged)
    # No new charge category or amount is inserted: selected-node charges and
    # the unchanged transport/graph tail form a subsequence of K's charges.
    remaining = iter(old_charges)
    assert all(any(candidate == charge for candidate in remaining) for charge in new_charges)
    assert new.bytes_charged <= old.bytes_charged
    if all_coefficients:
        assert new_charges == old_charges
        assert new.bytes_charged == old.bytes_charged
        # A proper query can still need all allele coefficients. Its exact
        # historical byte boundary must remain unchanged, not acquire overhead.
        with pytest.raises(AR.ResourceRefused):
            recognize(model, targets, byte_limit=old.bytes_charged - 1)
        with pytest.raises(coefficient_legacy.ResourceRefused):
            coefficient_legacy.recognize(model, deadline=100., construction_s=50.,
                                        query_variables=targets, byte_limit=old.bytes_charged - 1)
    else:
        assert new.bytes_charged < old.bytes_charged
    assert_decoded(model, new, exact_result(new), targets)


@pytest.mark.parametrize('targets', [(), (0,)])
@pytest.mark.parametrize('defect', ['duplicate_mux', 'cycle', 'negative_founder', 'zero_founder'])
def test_unrequested_source_grammar_and_mass_checks_precede_coefficient_pruning(targets, defect):
    model = fixture()
    if defect == 'duplicate_mux':
        model['factors'].append(deepcopy(model['factors'][4]))
        kind, reason = AR.NotApplicable, 'multiplexer factors define child'
    elif defect == 'cycle':
        model['factors'][4] = factor(model['cards'], (2, 3, 1, 4), lambda a: a[2] == a[3 if a[4] == 0 else 1])
        model['factors'][5] = factor(model['cards'], (3, 2, 1, 5), lambda a: a[3] == a[2 if a[5] == 0 else 1])
        kind, reason = AR.NotApplicable, 'cyclic allele graph'
    elif defect == 'negative_founder':
        model['factors'][1]['values'][0] = F(-1)
        kind, reason = AR.NotApplicable, 'negative founder weight'
    else:
        model['factors'][1]['values'] = [F(0)] * 3
        kind, reason = AR.ZeroMass, 'zero total weight'
    with pytest.raises(kind, match=reason): recognize(model, targets)


@pytest.mark.parametrize('where', ['before the selected original decode', 'before the decoded answers are returned'])
def test_empty_decode_keeps_entry_and_final_cutoffs(monkeypatch, where):
    plan = recognize(fixture(), ())
    result = exact_result(plan)
    calls = []
    monkeypatch.setattr(AR, 'tnow', recording_clock(calls, lambda frame, label: label == where))
    with pytest.raises(AR.DeadlineRefused): AR.decode(plan, result, F(1, 200), 100.)
    assert where in calls


@pytest.mark.parametrize('defect', ['auxiliary', 'mapping', 'native_row', 'state_count'])
def test_missing_required_atom_or_state_is_a_certificate_defect(defect):
    plan = recognize(fixture(), (2,)); result = exact_result(plan)
    if defect == 'auxiliary': plan.qvar.pop(next(iter(plan.qvar)))
    elif defect == 'mapping': plan.mapping.pop(0)
    elif defect == 'native_row': result.intervals[next(iter(plan.qvar.values()))] = []
    else: plan.decoder[2].pop()
    with pytest.raises(AssertionError): AR.decode(plan, result, F(1, 200), 100.)


def native_execute(plan):
    return LC.execute(plan, plan.aug, time.monotonic()+60., 512 << 20, 0)


@pytest.mark.parametrize('targets', [None, (2,), (2, 3), ()])
def test_actual_unchanged_native_executor_encloses_original_truth(targets):
    model = fixture(k=2)
    plan = recognize(model, targets)
    result = native_execute(plan)
    assert result.stats['phase'] == 'complete' and result.stats['kernel_status'] == 'OK'
    assert result.Z_lo > 0
    assert_decoded(model, plan, result, targets)


def test_default_native_bits_labels_counters_and_plan_binding_match_frozen(legacy):
    model = fixture(k=2)
    old = legacy.recognize(model, deadline=100., construction_s=50., binding=binding(model))
    new = recognize(model)
    a, b = native_execute(old), native_execute(new)
    for key in ('intervals', 'points', 'Z_lo', 'Z_hi', 'Z_point', 'Z_label', 'certificate'):
        assert getattr(a, key) == getattr(b, key)
    assert a.stats['counters'] == b.stats['counters']
    assert AR.decode(new, b, F(1, 200), 100.) == legacy.decode(old, a, F(1, 200), 100.)


def test_selected_native_bits_labels_and_binding_match_frozen_k(coefficient_legacy):
    model = fixture(k=2)
    old = coefficient_legacy.recognize(model, deadline=100., construction_s=50., binding=binding(model),
                                      query_variables=(2,), query_fingerprint=QUERY)
    new = recognize(model, (2,))
    a, b = native_execute(old), native_execute(new)
    for key in ('intervals', 'points', 'Z_lo', 'Z_hi', 'Z_point', 'Z_label', 'certificate'):
        assert getattr(a, key) == getattr(b, key)
    assert a.stats['counters'] == b.stats['counters']
    assert AR.decode(new, b, F(1, 200), 100.) == coefficient_legacy.decode(old, a, F(1, 200), 100.)
    assert_decoded(model, new, b, (2,))


@pytest.mark.parametrize('targets', [(), (2,)])
@pytest.mark.parametrize('zero_kind', ['opaque', 'disconnected'])
def test_real_native_empty_or_selected_query_still_requires_full_positive_mass(targets, zero_kind):
    model = fixture(k=2, zero=zero_kind == 'opaque')
    if zero_kind == 'disconnected':
        v = len(model['cards']); model['cards'].append(2)
        # Two individually nonzero disconnected factors have zero product;
        # their variable is not a query and its mass cannot be discarded.
        model['factors'].extend([dict(scope=(v,), values=[F(1), F(0)]),
                                 dict(scope=(v,), values=[F(0), F(1)])])
        # Unary-only founders correctly prove this zero before execution.
        with pytest.raises(AR.ZeroMass): recognize(model, targets)
        return
    plan = recognize(model, targets)
    assert original_truth(model)[0] == original_truth(plan.aug)[0] == 0
    with pytest.raises(LC.ZeroEvidence): native_execute(plan)


def test_unrequested_retained_invalid_source_still_reaches_native_validation():
    model = fixture(k=2)
    model['factors'].append(dict(scope=(6,), values=[F(1), F(-1)]))
    plan = recognize(model, ())
    assert 6 in plan.retained and not plan.qvar
    with pytest.raises(ValueError, match='negative factor entry'):
        native_execute(plan)
