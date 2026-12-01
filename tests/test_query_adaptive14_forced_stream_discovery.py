"""Forced stream discovery uses only its method, with original proof work intact.

The frozen discovery reference below is copied from 3ac9c70. Numerical controls
use the real executors and an independent flat joint oracle; planner spies test
actual work exclusion, not elapsed-time improvement.
"""
from collections import deque
from fractions import Fraction as F
from itertools import product
import copy
import math
import time
from types import SimpleNamespace

import pytest

from pgm.algorithms.structural import core, dag, geometry, planning, stream, stream_float, support


def _legacy_discover(m, deadline, route='auto', inherited_dag=None):
    from pgm.algorithms.structural import dag, planning, geometry
    from collections import deque
    t=core.time.monotonic();discovery=[];candidates=[];dp=inherited_dag
    allowance=lambda: min(deadline if deadline is not None else float('inf'),core.time.monotonic()+2)
    try:order,ostats=planning.order_and_price(m,deadline=allowance())
    except TimeoutError:
        # A cheap complete valid order remains available after an optional search.
        order=list(range(len(m['cards'])));vol=math.prod(m['cards'])
        ostats=dict(scalar_forecast=5*(len(m['factors'])+len(order)+1)*max(1,len(order))*vol,
                    order_capped=True,forecast_kind='coarse full-product upper forecast after planning timeout')
    geo=geometry.discover(m,deadline=allowance())
    if geo:
        try:
            gp=planning.price(m,geo['order'],deadline=allowance())
            if gp['scalar_forecast']<ostats['scalar_forecast']:order=geo['order'];ostats.update(gp)
            discovery.append(dict(kind='geometry',stats=geo['stats']))
        except TimeoutError:discovery.append(dict(kind='geometry',declined='pricing deadline'))
    candidates.append((ostats['scalar_forecast'],'support'))
    discovery.append(dict(kind='support',stats=ostats))
    if route in ('auto','dag'):
        try:
            if dp is None:dp=dag.plan(m,deadline=allowance())
            ds=dp['stats'];cost=core._dag_forecast(ds)
            candidates.append((cost,'dag'));discovery.append(dict(kind='dag',stats=ds,reused=inherited_dag is not None))
        except (ValueError,TimeoutError) as e:discovery.append(dict(kind='dag',declined=str(e)))
    g={v:set() for v in range(len(m['cards']))};valid=all(d==2 for d in m['cards'])
    for f in m['factors']:
        if len(f['scope'])>2:valid=False;break
        if len(f['scope'])==2:a,b=f['scope'];g[a].add(b);g[b].add(a)
    color={}
    if valid:
        for a in g:
            if a in color:continue
            color[a]=0;q=deque([a])
            while q:
                v=q.popleft()
                for w in g[v]:
                    if w not in color:color[w]=1-color[v];q.append(w)
                    elif color[w]==color[v]:valid=False
    if valid:
        size=min(sum(c==0 for c in color.values()),sum(c==1 for c in color.values()))
        cost=(1<<size)*(8*len(g)+4)+sum(len(f['values']) for f in m['factors'])
        candidates.append((cost,'stream'));discovery.append(dict(kind='stream',conditioned_variables=size,scalar_forecast=cost))
    chosen=min(candidates)[1] if route=='auto' else route
    if chosen=='dag' and dp is None:raise ValueError('requested DAG route unavailable')
    cost=next((c for c,k in candidates if k==chosen),float('inf'))
    discovery.append(dict(candidate_selection='minimum scalar forecast; not a bit-work or global optimum',candidates=candidates,planning_wall_s=core.time.monotonic()-t))
    return dict(model=m,kind=chosen,forecast=cost,dag=dp,order=order,discovery=discovery)


def _cycle():
    return dict(cards=[2] * 4, evidence={}, factors=[
        dict(scope=scope, values=list(map(F, (1, 2, 3, 5))))
        for scope in ((0, 1), (1, 2), (2, 3), (3, 0))])


def _truth(model):
    """Flat mixed-radix source indexing, independent of all solver helpers."""
    cards = model['cards']
    numerators = [[F(0)] * d for d in cards]
    total = F(0)
    for assignment in product(*(range(d) for d in cards)):
        if any(assignment[v] != a for v, a in model.get('evidence', {}).items()):
            continue
        weight = F(1)
        for factor in model['factors']:
            offset = 0
            for variable in factor['scope']:
                offset = offset * cards[variable] + assignment[variable]
            weight *= factor['values'][offset]
        total += weight
        for v, state in enumerate(assignment):
            numerators[v][state] += weight
    assert total > 0
    return [[value / total for value in row] for row in numerators]


def _forbid_planners(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('a fixed stream method must not price other methods')
    monkeypatch.setattr(planning, 'order_and_price', forbidden)
    monkeypatch.setattr(planning, 'price', forbidden)
    monkeypatch.setattr(geometry, 'discover', forbidden)
    monkeypatch.setattr(dag, 'plan', forbidden)


def _fake_planners(monkeypatch, *, capped=False, geometry_timeout=False):
    calls = []
    def order(m, deadline):
        calls.append(('order', deadline))
        if capped:
            raise TimeoutError('controlled optional order cutoff')
        return list(range(len(m['cards']))), dict(scalar_forecast=100, order_capped=False)
    def geo(m, deadline):
        calls.append(('geometry', deadline))
        return dict(order=list(reversed(range(len(m['cards'])))), stats={'recognized': True})
    def price(m, order, deadline):
        calls.append(('price', deadline))
        if geometry_timeout:
            raise TimeoutError('controlled optional geometry cutoff')
        return dict(scalar_forecast=80, peak_bag=4)
    def dag_plan(m, deadline):
        calls.append(('dag', deadline))
        return dict(stats={'scalar_ops_predicted': 30}, marker='same supplied plan')
    monkeypatch.setattr(planning, 'order_and_price', order)
    monkeypatch.setattr(planning, 'price', price)
    monkeypatch.setattr(geometry, 'discover', geo)
    monkeypatch.setattr(dag, 'plan', dag_plan)
    return calls


@pytest.mark.parametrize('route', ['auto', 'dag', 'support'])
@pytest.mark.parametrize('capped,geometry_timeout', [(False, False), (True, True)])
@pytest.mark.parametrize('inherited', [False, True])
def test_other_route_discovery_is_frozen_reference_identical(monkeypatch, route, capped, geometry_timeout, inherited):
    monkeypatch.setattr(core, 'time', SimpleNamespace(monotonic=lambda: 10.0))
    calls = _fake_planners(monkeypatch, capped=capped, geometry_timeout=geometry_timeout)
    model = _cycle()
    dp = dict(stats={'scalar_ops_predicted': 19}) if inherited else None
    expected = _legacy_discover(model, 30.0, route, dp)
    expected_calls = list(calls)
    calls.clear()
    actual = core._discover_component(model, 30.0, route, dp)
    assert actual == expected
    assert calls == expected_calls
    assert actual['order'] is not None


@pytest.mark.parametrize('case', ['cycle', 'isolated', 'disconnected', 'nonbinary', 'odd_cycle', 'arity_three'])
def test_forced_forecast_and_eligibility_match_frozen_discovery(monkeypatch, case):
    model = _cycle()
    if case == 'isolated':
        model = dict(cards=[2, 2, 2], factors=[], evidence={})
    elif case == 'disconnected':
        model['cards'].append(2)
        model['factors'].append(dict(scope=(4,), values=[F(2), F(7)]))
    elif case == 'nonbinary':
        model = dict(cards=[3], factors=[dict(scope=(0,), values=[F(1)] * 3)], evidence={})
    elif case == 'odd_cycle':
        model = dict(cards=[2] * 3, factors=[dict(scope=s, values=[F(1)] * 4)
                     for s in ((0, 1), (1, 2), (2, 0))], evidence={})
    elif case == 'arity_three':
        model = dict(cards=[2] * 3, factors=[dict(scope=(0, 1, 2), values=[F(1)] * 8)], evidence={})
    _fake_planners(monkeypatch)
    expected = _legacy_discover(model, None, 'stream')
    _forbid_planners(monkeypatch)
    actual = core._discover_component(model, None, 'stream')
    assert actual['model'] is model and actual['order'] is None
    assert actual['kind'] == expected['kind'] == 'stream'
    assert actual['forecast'] == expected['forecast']
    assert [d for d in actual['discovery'] if d.get('kind') == 'stream'] == [
        d for d in expected['discovery'] if d.get('kind') == 'stream']
    assert actual['discovery'][0]['not_priced'].startswith('explicit stream route')
    assert 'minimum' not in actual['discovery'][-1]['candidate_selection']
    assert all(kind == 'stream' for _, kind in actual['discovery'][-1]['candidates'])


@pytest.mark.parametrize('case,selection', [
    ('cycle', None), ('cycle', (0, 1, 2, 3)), ('cycle', (2,)), ('cycle', ()),
    ('alias', (4,)), ('evidence', (0,)), ('disconnected', (0,)),
])
def test_real_execution_original_queries_mass_and_decoder_unchanged(monkeypatch, case, selection):
    model = _cycle()
    if case == 'alias':
        model['cards'].append(2)
        model['factors'].append(dict(scope=(4, 0), values=list(map(F, (0, 3, 5, 0)))))
    elif case == 'evidence':
        model['evidence'] = {0: 1}
    elif case == 'disconnected':
        model['cards'].append(2)
        model['factors'].extend([dict(scope=(4,), values=[F(2), F(7)]),
                                 dict(scope=(), values=[F(11)])])
    deadline = time.monotonic() + 30
    with monkeypatch.context() as before:
        before.setattr(core, '_discover_component', _legacy_discover)
        expected = core.solve(model, deadline, 'stream', selection)
    _forbid_planners(monkeypatch)
    actual = core.solve(model, deadline, 'stream', selection)
    for key in ('intervals', 'points', 'decoder', 'reduction_certificate', 'necessity', 'status'):
        assert actual[key] == expected[key]
    assert {k: v for k, v in actual['stats']['reduction'].items() if k != 'elapsed_s'} == {
        k: v for k, v in expected['stats']['reduction'].items() if k != 'elapsed_s'}
    assert [(c['variables'], c['route']) for c in actual['stats']['components']] == [
        (c['variables'], c['route']) for c in expected['stats']['components']]
    for got, old in zip(actual['stats']['components'], expected['stats']['components']):
        # This includes native normalizer bits, exponents and source gauge facts.
        assert got['certificate'] == old['certificate']
        for key in ('configurations', 'adds', 'mults', 'tree_updates', 'source_conversions_checked'):
            assert got['stats'].get(key) == old['stats'].get(key)
        assert got['discovery'][0]['not_priced'].startswith('explicit stream route')
    selected = set(range(len(model['cards']))) if selection is None else set(selection)
    truth = _truth(model)
    for v, (row, point) in enumerate(zip(actual['intervals'], actual['points'])):
        if v not in selected:
            assert row is point is None
        else:
            assert all(lo <= q <= hi for (lo, hi), q in zip(row, truth[v]))
            assert sum(point) == 1
    if case == 'alias':
        assert actual['decoder'][4]['kind'] == 'alias'
    if case == 'disconnected':
        assert len(actual['stats']['components']) == 2
        assert actual['stats']['components'][1]['certificate']['components'][0]['normalizer_float'] > 0
        assert not actual['stats']['components'][1]['stats']['query_variables']


def test_real_exact_range_fallback_still_uses_same_method_and_selected_rows(monkeypatch):
    def numerical_refusal(*args, **kwargs):
        raise stream_float.RangeError('controlled native range refusal')
    monkeypatch.setattr(stream_float, 'solve', numerical_refusal)
    model = _cycle()
    deadline = time.monotonic() + 30
    with monkeypatch.context() as before:
        before.setattr(core, '_discover_component', _legacy_discover)
        expected = core.solve(model, deadline, 'stream', (1,))
    _forbid_planners(monkeypatch)
    actual = core.solve(model, deadline, 'stream', (1,))
    assert actual['intervals'] == expected['intervals']
    assert actual['points'] == expected['points']
    assert actual['intervals'][1] == [(q, q) for q in _truth(model)[1]]
    assert all(actual['intervals'][v] is None for v in (0, 2, 3))
    stats = actual['stats']['components'][0]['stats']
    assert stats['query_projection_fallback'].startswith('all-numerator exact reference')
    assert stats['configurations'] == expected['stats']['components'][0]['stats']['configurations']


@pytest.mark.parametrize('case', ['nonbinary', 'odd_cycle', 'arity_three'])
def test_ineligible_forced_graph_remains_typed_refusal(monkeypatch, case):
    if case == 'nonbinary':
        model = dict(cards=[3], factors=[dict(scope=(0,), values=[F(1)] * 3)], evidence={})
    elif case == 'odd_cycle':
        model = dict(cards=[2] * 3, factors=[dict(scope=s, values=[F(1)] * 4)
                     for s in ((0, 1), (1, 2), (2, 0))], evidence={})
    else:
        model = dict(cards=[2] * 3, factors=[dict(scope=(0, 1, 2), values=[F(1)] * 8)], evidence={})
    _forbid_planners(monkeypatch)
    plan = core._discover_component(model, None, 'stream')
    assert math.isinf(plan['forecast'])
    with pytest.raises(support.ResourceStop) as stopped:
        core._execute_component(plan, time.monotonic() + 30)
    assert stopped.value.reason == 'REPRESENTATION'


@pytest.mark.parametrize('corruption', ['card', 'scope', 'negative', 'length', 'evidence'])
def test_source_validation_is_not_replaced_by_scopes_forecast(monkeypatch, corruption):
    model = _cycle()
    if corruption == 'card':
        model['cards'][0] = 0
    elif corruption == 'scope':
        model['factors'][0]['scope'] = (0, 0)
    elif corruption == 'negative':
        model['factors'][0]['values'][0] = F(-1)
    elif corruption == 'length':
        model['factors'][0]['values'].pop()
    else:
        model['evidence'] = {0: 2}
    _forbid_planners(monkeypatch)
    with pytest.raises(ValueError, match='invalid'):
        core.solve(model, time.monotonic() + 30, 'stream', ())


def test_unqueried_disconnected_zero_mass_still_refuses(monkeypatch):
    _forbid_planners(monkeypatch)
    model = _cycle()
    model['cards'].extend([2] * 4)
    for scope, values in [((4, 5), (1, 0, 0, 1)), ((5, 6), (1, 0, 0, 1)),
                          ((6, 7), (1, 0, 0, 1)), ((7, 4), (0, 1, 1, 0))]:
        model['factors'].append(dict(scope=scope, values=list(map(F, values))))
    with pytest.raises(ValueError, match='ZERO_EVIDENCE'):
        core.solve(model, time.monotonic() + 30, 'stream', (0,))


def test_executor_deadline_never_starts_exact_retry(monkeypatch):
    _forbid_planners(monkeypatch)
    plan = core._discover_component(_cycle(), None, 'stream')
    def deadline(*args, **kwargs):
        raise stream.DeadlineExceeded({'configurations': 3})
    def no_retry(*args, **kwargs):
        raise AssertionError('deadline cannot start exact fallback')
    monkeypatch.setattr(stream_float, 'solve', deadline)
    monkeypatch.setattr(stream, 'solve', no_retry)
    with pytest.raises(support.ResourceStop) as stopped:
        core._execute_component(plan, 123.0)
    assert stopped.value.reason == 'DEADLINE'
    assert stopped.value.stats == {'route': 'stream', 'stats': {'configurations': 3}}


def test_expired_discovery_does_not_read_model_or_run_planners(monkeypatch):
    _forbid_planners(monkeypatch)
    monkeypatch.setattr(core, 'time', SimpleNamespace(monotonic=lambda: 10.0))
    class Unreadable:
        def __getitem__(self, key):
            raise AssertionError('expired discovery read source')
    with pytest.raises(TimeoutError, match='stream discovery deadline'):
        core._discover_component(Unreadable(), 10.0, 'stream')


@pytest.mark.parametrize('stage', ['cards', 'factors', 'bfs', 'forecast'])
def test_recognition_polls_inside_each_unbounded_scan(monkeypatch, stage):
    _forbid_planners(monkeypatch)
    clock = SimpleNamespace(now=0.0, touched=0)
    monkeypatch.setattr(core, 'time', SimpleNamespace(monotonic=lambda: clock.now))
    class ExpiringList(list):
        def __iter__(self):
            for item in super().__iter__():
                clock.now = 2.0
                clock.touched += 1
                yield item
    model = dict(cards=[2] * 600, evidence={}, factors=[
        dict(scope=(v, v + 1), values=[F(1)] * 4) for v in range(599)])
    if stage == 'cards':
        model['cards'] = ExpiringList(model['cards'])
    elif stage == 'factors':
        model['factors'] = ExpiringList(model['factors'])
    elif stage == 'bfs':
        class ExpiringDeque(deque):
            def popleft(self):
                clock.now = 2.0
                clock.touched += 1
                return super().popleft()
        import collections
        monkeypatch.setattr(collections, 'deque', ExpiringDeque)
    else:
        class Entries:
            def __len__(self):
                clock.now = 2.0
                clock.touched += 1
                return 4
        for factor in model['factors']:
            factor['values'] = Entries()
    with pytest.raises(TimeoutError, match='stream discovery deadline'):
        core._discover_component(model, 1.0, 'stream')
    assert 0 < clock.touched <= 256


def test_recorded_cqr_stream_replay_skips_unused_planners(monkeypatch):
    from pgm.algorithms.cqr import structural as cqr
    model = _cycle()
    deadline = time.monotonic() + 30
    plan = _legacy_discover(model, deadline, 'stream')
    discovery = dict(components=[dict(variables=list(range(4)), kind='stream', plan=plan)],
                     candidates=[], declines=[], discovery_s=0.0)
    produced = cqr.execute(model, discovery, deadline, 'components')
    assert produced['record']['counters']['native_calls'] == 1
    _forbid_planners(monkeypatch)
    rows, facts, failure = cqr.verify(model, produced['record'], deadline)
    assert failure is None
    assert rows == produced['rows']
    assert facts['components'] == [dict(kind='stream', variables=list(range(4)))]
    assert facts['native_calls'] == 1 and facts['native_kinds'] == ['stream']
    corrupted = copy.deepcopy(produced['record'])
    corrupted['rows'][0][0] = ('0', '0')
    assert cqr.verify(model, corrupted, deadline)[2] is not None


def test_initial_cqr_discovery_still_compares_methods(monkeypatch):
    from pgm.algorithms.cqr import structural as cqr
    calls = _fake_planners(monkeypatch)
    discovery = cqr.discover(_cycle(), time.monotonic() + 30, 10, whole_model=False)
    assert discovery['components_complete'] is True
    assert [name for name, _ in calls] == ['order', 'geometry', 'price', 'dag']
    assert discovery['components'][0]['plan']['order'] is not None

