"""Original query demand reaches AR without changing fallback PAC contracts."""
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
import hashlib
import json
import math
from pathlib import Path
import time
from types import SimpleNamespace

import numpy as np
import pytest

from pgm.algorithms.block import ancestral_response as AR
from pgm.algorithms.block import integrated as I
from pgm.algorithms.block import layered_contraction as LC
from pgm.algorithms.quotient import pac_actions as PA
from pgm.algorithms.quotient import unified_pac_planner as U
from pgm.backends import block as BLOCK, quotient as QUOTIENT
from pgm.backends.base import AdapterContext
from pgm.model.uai import BoundModel
from pgm.planning.problem import QueryProblem
from pgm.validation.publication import AdapterRefused, normalize_result


def source(*, evidence=False, zero=False, alias=False):
    cards = [3, 3, 3, 3, 2, 2, 2]
    factors = []
    for child, selector, scope in ((2, 4, (4, 1, 2, 0)), (3, 5, (1, 5, 0, 3))):
        values = []
        for values_in_scope in product(*(range(cards[v]) for v in scope)):
            row = dict(zip(scope, values_in_scope))
            values.append(F(int(row[child] == row[0 if row[selector] == 0 else 1])))
        factors.append(dict(scope=scope, values=values))
    factors.extend([dict(scope=(0,), values=list(map(F, [2, 3, 5]))),
                    dict(scope=(1,), values=list(map(F, [7, 11, 13]))),
                    dict(scope=(4,), values=[F(1, 2), F(1, 2)]),
                    dict(scope=(5,), values=[F(1, 3), F(2, 3)]),
                    dict(scope=(6, 0), values=list(map(F, [2, 3, 5, 7, 11, 13]))),
                    dict(scope=(), values=[F(3, 2)])])
    if zero: factors.append(dict(scope=(6,), values=[F(0), F(0)]))
    ev = {6: 1} if evidence else {}
    if alias:
        # A real support closure removes original1 before the requested
        # original4; the ancestral constructor must still use original IDs.
        cards = [2, 2] + cards
        factors = [dict(scope=tuple(v + 2 for v in f['scope']), values=f['values']) for f in factors]
        factors.extend([dict(scope=(0, 1), values=list(map(F, [1, 0, 0, 1]))),
                        dict(scope=(1, 8), values=list(map(F, [1, 2, 3, 5])))])
        ev = {v + 2: a for v, a in ev.items()}
    return dict(cards=cards, evidence=ev, factors=factors)


def enumerate_source(model):
    """Independent rational oracle over the exact supplied source axes."""
    mass = F(0); numerators = [[F(0)] * card for card in model['cards']]
    for row in product(*(range(card) for card in model['cards'])):
        if any(row[v] != a for v, a in model['evidence'].items()): continue
        weight = F(1)
        for factor in model['factors']:
            index = 0
            for v in factor['scope']: index = index * model['cards'][v] + row[v]
            weight *= factor['values'][index]
        mass += weight
        for v, a in enumerate(row): numerators[v][a] += weight
    return mass, ([[p / mass for p in values] for values in numerators] if mass else None)


def oracle_execute(plan, model, *args):
    assert model is plan.aug
    mass, probabilities = enumerate_source(model)
    if not mass: raise LC.ZeroEvidence('independent complete augmented-source zero mass')
    return SimpleNamespace(intervals=[[(p, p) for p in row] for row in probabilities],
        points=probabilities, Z_lo=mass, Z_hi=mass, Z_point=mass, Z_label=0,
        stats=dict(max_width_float=0., counters={}), certificate=dict(test_oracle='exact augmented enumeration'))


def bound_context(model, queries):
    binding = dict(model_sha256=hashlib.sha256(json.dumps(model, default=str, sort_keys=True).encode()).hexdigest(),
                   evidence_sha256=hashlib.sha256(json.dumps(model['evidence'], sort_keys=True).encode()).hexdigest())
    inventory = [(v, a) for v, card in enumerate(model['cards']) if v not in model['evidence'] for a in range(card)]
    bound = BoundModel(Path('/ancestral-query-fixture.uai'), model, binding, inventory,
                       [(v, a) for v, card in enumerate(model['cards']) for a in range(card)])
    request = SimpleNamespace(queries=queries, epsilon=F(1, 200), delta=F(1, 10**6), mode='auto', seed=17)
    metadata = dict(cards=model['cards'], evidence=model['evidence'], binding=binding,
                    scopes=[f['scope'] for f in model['factors']], n_factors=len(model['factors']),
                    inspection_memory_estimate_bytes=0)
    problem = QueryProblem.from_metadata(metadata, request, deadline=math.inf, memory_bytes=3 << 30)
    context = AdapterContext(deadline=130., epsilon=request.epsilon, delta=request.delta,
        seed=request.seed, memory_bytes=3 << 30, mode=request.mode, queries=queries,
        problem=problem, policy='automatic')
    return bound, context


def run_adapter(monkeypatch, engine, queries, *, model=None, defect=None, closure=False):
    model = source() if model is None else model
    clock = [100.]; plans = []; executions = []; planners = []; closures = []; forecasts = []
    recognize, decode, forecast = AR.recognize, AR.decode, AR.forecast
    construct = U.UPlanner.__init__; compile_closure = I.SC.compile_closure

    def recognized(original, *args, **kwargs):
        assert original is model
        plan = recognize(original, *args, **kwargs)
        plans.append(dict(plan=plan, kwargs=dict(kwargs)))
        if defect == 'source': plan.binding = dict(plan.binding, model_sha256='0' * 64)
        elif defect == 'query': plan.query_fingerprint = '0' * 64
        elif defect == 'target': plan.requested_variables = (3,)
        return plan

    def priced(plan, *args):
        result = forecast(plan, *args); forecasts.append((args, deepcopy(result))); return result

    def execute(plan, augmented, *args):
        executions.append((plan, augmented))
        if defect == 'native_deadline':
            clock[0] = 131.; raise LC.ExecutorRefused('DEADLINE', 'controlled native cutoff', {})
        return oracle_execute(plan, augmented, *args)

    def decoded(plan, result, *args):
        answers, policies = decode(plan, result, *args)
        if defect == 'missing_variable': answers.pop(next(iter(answers)))
        elif defect == 'missing_state': answers[next(iter(answers))].pop()
        elif defect == 'wrong_variable': answers[3] = answers.pop(2)
        elif defect == 'decode_deadline': clock[0] = 131.; raise AR.DeadlineRefused('controlled decoder cutoff')
        return answers, policies

    def planner(self, *args, **kwargs):
        construct(self, *args, **kwargs); planners.append(self)

    def closed(original, *args):
        result = compile_closure(original, *args); closures.append(result); return result

    def no_signed(*args, **kwargs): raise I.SE.NotApplicable('controlled precedence decline')
    def no_layered(*args, **kwargs): raise LC.NotApplicable('controlled precedence decline')

    with monkeypatch.context() as patch:
        patch.setattr(time, 'monotonic', lambda: clock[0])
        patch.setattr(I.SE, 'recognize', no_signed); patch.setattr(LC, 'recognize', no_layered)
        patch.setattr(I, 'SUPPORT_CLOSURE_DEFAULT', closure)
        patch.setattr(I.SE, 'rss_bytes_now', lambda: 0)
        patch.setattr(AR, 'recognize', recognized); patch.setattr(AR, 'forecast', priced)
        patch.setattr(AR, 'decode', decoded); patch.setattr(LC, 'execute', execute)
        patch.setattr(U.UPlanner, '__init__', planner); patch.setattr(I.SC, 'compile_closure', closed)
        bound, context = bound_context(model, queries)
        actual = (BLOCK if engine == 'block' else QUOTIENT).run(bound, context)
    json.dumps(actual, default=str, allow_nan=False)
    return dict(result=actual, bound=bound, context=context, plans=plans, executions=executions,
                planners=planners, closures=closures, forecasts=forecasts)


@pytest.mark.parametrize('engine', ['block', 'quotient'])
@pytest.mark.parametrize('queries', [None, ((2, 1),), ((0, 0),), (), tuple((v, 0) for v in range(7))])
def test_public_adapters_compile_original_demand_and_preserve_raw_inventory(monkeypatch, engine, queries):
    run = run_adapter(monkeypatch, engine, queries)
    raw, bound, context = run['result'], run['bound'], run['context']
    assert len(run['plans']) == len(run['executions']) == 1
    plan = run['plans'][0]['plan']; wanted = None if queries is None else {v for v, _ in queries}
    if wanted == set(range(7)): wanted = None
    expected_vars = set(range(7)) if wanted is None else wanted
    assert getattr(plan, 'requested_variables', None) == (None if wanted is None else tuple(sorted(wanted)))
    assert plan.binding == bound.binding
    if wanted is None:
        assert 'query_variables' not in run['plans'][0]['kwargs']
        assert run['forecasts'][0][0][1:] == (len(bound.inventory),)
    else:
        assert plan.query_fingerprint == context.problem.fingerprint
        assert len(run['forecasts'][0][0]) == 1
    assert len(plan.qvar) == (6 if wanted is None else 3 if wanted == {2} else 0)
    assert raw['K'] == len(raw['answers']) == len(bound.inventory)
    assert [(r['var'], r['state']) for r in raw['answers']] == bound.inventory
    assert raw.get('positive_mass_witness', raw['mechanism'].get('positive_mass_witness')) is True
    mass, probabilities = enumerate_source(bound.model)
    assert F(raw['Z_enclosure']['lo']) == F(raw['Z_enclosure']['hi']) == mass > 0
    for row in raw['answers']:
        if row['var'] in expected_vars:
            assert row['guarantee'] != 'NOT_PUBLISHED'
            assert F(row['lo']) <= probabilities[row['var']][row['state']] <= F(row['hi'])
        else: assert row == dict(var=row['var'], state=row['state'], guarantee='NOT_PUBLISHED')
    if wanted is not None:
        assert raw['outcome'] == 'PARTIAL' and raw['guarantee'] == 'PARTIAL'
    else: assert raw['outcome'] == 'COMPLETE' and raw['guarantee'] in {'EXACT', 'DETERMINISTIC'}
    published = bound.inventory if queries is None else queries
    normalized = normalize_result(raw, bound.inventory, bound.binding, context.epsilon, publication_inventory=published)
    assert normalized['outcome'] == 'COMPLETE' and normalized['published'] == len(published)
    assert normalized['publication_projection']['validated_inventory_count'] == len(bound.inventory)
    if engine == 'quotient':
        planner = run['planners'][0]
        assert planner.req.queries_orig == planner.req.queries == planner.inventory == bound.inventory
        assert planner.req.K_orig == planner.req.K == len(bound.inventory)
        assert planner.out['risk_ledger'] == [] and planner.streams == []


@pytest.mark.parametrize('engine', ['block', 'quotient'])
def test_real_support_closure_does_not_renumber_ancestral_query_ids(monkeypatch, engine):
    run = run_adapter(monkeypatch, engine, ((4, 1),), model=source(alias=True), closure=True)
    assert run['closures'] and not run['closures'][0]['identity']
    cl = run['closures'][0]; representative = cl['decoders'][4][0]
    assert cl['rid'][representative] != 4
    plan = run['plans'][0]['plan']
    assert plan.requested_variables == (4,) and plan.cards_orig == run['bound'].cards
    mass, probabilities = enumerate_source(run['bound'].model)
    assert F(run['result']['Z_enclosure']['lo']) == mass
    rows = [r for r in run['result']['answers'] if r['guarantee'] != 'NOT_PUBLISHED']
    assert {(r['var'], r['state']) for r in rows} == {(4, a) for a in range(3)}
    for row in rows: assert F(row['lo']) <= probabilities[4][row['state']] <= F(row['hi'])


@pytest.mark.parametrize('engine', ['block', 'quotient'])
@pytest.mark.parametrize('queries', [(), ((2, 1),)])
def test_unrequested_zero_source_is_not_erased_by_query_projection(monkeypatch, engine, queries):
    run = run_adapter(monkeypatch, engine, queries, model=source(zero=True))
    assert len(run['executions']) == 1
    raw = run['result']
    assert raw['outcome'] == 'ZERO_EVIDENCE' and raw['published'] == 0
    normalized = normalize_result(raw, run['bound'].inventory, run['bound'].binding,
        run['context'].epsilon, publication_inventory=queries)
    assert normalized['outcome'] == 'ZERO_EVIDENCE' and normalized['positive_mass_witness'] is False


@pytest.mark.parametrize('engine', ['block', 'quotient'])
def test_evidence_only_demand_runs_global_core_without_decoded_rows(monkeypatch, engine):
    run = run_adapter(monkeypatch, engine, ((6, 1),), model=source(evidence=True))
    assert run['plans'][0]['plan'].requested_variables == () and len(run['executions']) == 1
    assert not run['plans'][0]['plan'].qvar and run['result']['published'] == 0
    mass, _ = enumerate_source(run['bound'].model)
    assert F(run['result']['Z_enclosure']['lo']) == mass > 0
    # The controller owns observed-state rows. The nonobserved empty projection
    # itself becomes complete only after this genuine global witness.
    public = normalize_result(run['result'], run['bound'].inventory, run['bound'].binding,
        run['context'].epsilon, publication_inventory=())
    assert public['outcome'] == 'COMPLETE' and public['positive_mass_witness'] is True


@pytest.mark.parametrize('engine', ['block', 'quotient'])
@pytest.mark.parametrize('defect', ['source', 'query', 'target', 'missing_variable', 'missing_state', 'wrong_variable'])
def test_mismatched_plan_or_missing_original_coverage_fails_closed(monkeypatch, engine, defect):
    run = run_adapter(monkeypatch, engine, ((2, 1),), defect=defect)
    assert run['result']['outcome'] == 'CERTIFICATE_DEFECT' and run['result']['published'] == 0
    if defect in {'source', 'query', 'target'}: assert not run['executions']
    else: assert len(run['executions']) == 1


@pytest.mark.parametrize('engine', ['block', 'quotient'])
@pytest.mark.parametrize('defect', ['native_deadline', 'decode_deadline'])
def test_native_or_decode_cutoff_never_publishes_partial_selected_rows(monkeypatch, engine, defect):
    run = run_adapter(monkeypatch, engine, ((2, 1),), defect=defect)
    assert run['result']['outcome'] == 'DEADLINE' and run['result']['published'] == 0
    assert all(row['guarantee'] == 'NOT_PUBLISHED' for row in run['result']['answers'])


@pytest.mark.parametrize('engine', ['block', 'quotient'])
def test_public_query_problem_mismatch_precedes_all_ancestral_work(monkeypatch, engine):
    with monkeypatch.context() as patch:
        patch.setattr(time, 'monotonic', lambda: 100.)
        bound, context = bound_context(source(), ((2, 1),))
        context = replace(context, problem=replace(context.problem, seed=99))
        patch.setattr(AR, 'recognize', lambda *a, **k: pytest.fail('mismatched common query context reached AR'))
        with pytest.raises(AdapterRefused) as error:
            (BLOCK if engine == 'block' else QUOTIENT).run(bound, context)
        assert error.value.kind == 'BINDING'


def array_state_equal(a, b):
    assert a.keys() == b.keys()
    for key in a:
        if isinstance(a[key], np.ndarray):
            assert a[key].shape == b[key].shape and a[key].dtype == b[key].dtype and a[key].tobytes() == b[key].tobytes(), key
        else: assert a[key] == b[key], key


def test_ancestral_decline_preserves_actual_quotient_stream_inventory_risk_and_rng(monkeypatch):
    def decline(*args, **kwargs): raise AR.NotApplicable('controlled AR decline')
    with monkeypatch.context() as patch:
        patch.setattr(time, 'monotonic', lambda: 100.)
        patch.setattr(AR, 'recognize', decline)
        model = source(); bound, context = bound_context(model, ((2, 1),))
        planners = [U.UPlanner(model, bound.binding, 30., t_start=100., admission_stop_s=29.,
            seed=17, eps=context.epsilon, delta=context.delta,
            structural_query_variables=target, structural_query_fingerprint=fingerprint)
            for target, fingerprint in ((None, None), ((2,), context.problem.fingerprint))]
        streams = []
        for planner in planners:
            status, rows, _ = PA.structural_routes(planner.req, 129.,
                flags=dict(evidence_expansion=False, layered_contraction=False, support_closure=False, ancestral_response=True))
            assert status == 'CONTINUE' and rows is None
            stream = planner.make_primary()
            stream.opts = dict(stream.opts, table_cap=0, enum_cap=0, mb_cap=4, batch=32, exact_route=False, crosscheck=False)
            assert stream.prepare(129., cdead=128.) == 'READY'
            assert stream.batch(129.) == 'COMMITTED'
            streams.append(stream)
        a, b = streams
        assert a.queries == b.queries == bound.inventory and a.K == b.K == len(bound.inventory)
        assert a.Kq == b.Kq == len(bound.inventory)
        assert a.semantic_key == b.semantic_key and a.seed == b.seed
        assert a.delta_s == b.delta_s == context.delta / 2
        assert planners[0].out['risk_ledger'] == planners[1].out['risk_ledger']
        assert a.rng.bit_generator.state == b.rng.bit_generator.state
        assert a.draws == b.draws == 32 and a.batches == b.batches == 1
        array_state_equal(vars(a.cert), vars(b.cert)); array_state_equal(vars(a.zcert), vars(b.zcert))
        assert a.proposal_fingerprint() == b.proposal_fingerprint()
