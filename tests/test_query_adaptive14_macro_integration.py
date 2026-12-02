"""The public block route uses one demand for macro adjoints and its crosscheck."""
from copy import deepcopy
from fractions import Fraction as F
import hashlib
import json
import math
import time
from types import SimpleNamespace

import numpy as np
import pytest

from pgm.algorithms.block import integrated as I
from pgm.algorithms.block import macro_adjoint as M
from pgm.algorithms.structural import cex_executor as CEX
from pgm.planning.problem import QueryProblem

from test_query_adaptive14_macro_adjoint import star, source_truth, ft_bits, frozen_backward


def run(monkeypatch, queries, *, source=None, crosscheck_failure=None, pac=False, reference=False, interior=False):
    source = star() if source is None else source
    clock = [100.]; calls, constructors, sampler_entries, sample_calls, reverse_calls = [], [], [], [], []
    binding = dict(model_sha256=hashlib.sha256(json.dumps(source, default=str, sort_keys=True).encode()).hexdigest(),
                   evidence_sha256=hashlib.sha256(b'').hexdigest())
    request = SimpleNamespace(queries=queries, epsilon=F(1, 200), delta=F(1, 10**6), mode='auto', seed=17)
    metadata = dict(cards=source['cards'], evidence=source['evidence'],
                    scopes=[f['scope'] for f in source['factors']], n_factors=len(source['factors']),
                    binding=binding, inspection_memory_estimate_bytes=0)
    contract = QueryProblem.from_metadata(metadata, request, deadline=math.inf, memory_bytes=3 << 30)
    init, prepare_sampler, sample_batch = I.MBFloat.__init__, I.MBFloat.prepare_sampler, I.MBFloat.sample_batch
    backward = I.backward_derivatives

    def retain_pairs(fns, cards, table_cap, deadline, stats, trace, order):
        if interior:
            trace.append((5, list(fns))); order.append(5)
            message = I.BR._eliminate([fns[-1]], 5, cards)
            stats['elim_work'] += cards[0]*cards[5]; stats['eliminations'] += 1
            return list(fns[:-1])+[message]
        return list(fns)  # A controlled partition; the macro construction and all arithmetic remain real.

    def construct(self, *args, **kwargs):
        init(self, *args, **kwargs)
        constructors.append((self, tuple(ft_bits(output) for _, _, output in self.fwd)))

    def sampler(self, *args, **kwargs):
        sampler_entries.append((self, all(output.M is not None for _, _, output in self.fwd)))
        return prepare_sampler(self, *args, **kwargs)

    def sample(self, *args, **kwargs):
        answer = sample_batch(self, *args, **kwargs)
        sample_calls.append((self, deepcopy(answer)))
        clock[0] = 109.
        raise I.Deadline('controlled first PAC sample cutoff')

    def reverse(self, cards, deadline, *args, **kwargs):
        reverse_calls.append(dict(target_inputs=kwargs.get('target_inputs'), tape=self))
        if reference:
            # The old implementation ignores demand but leaves all other
            # exact-route construction, publication and crosscheck unchanged.
            return frozen_backward(self, cards, deadline, *args,
                **{k: v for k, v in kwargs.items() if k in ('release', 'tile_budget')})
        return backward(self, cards, deadline, *args, **kwargs)

    def native(model, order, **kwargs):
        mass, truth, _ = source_truth(model)
        demanded = kwargs.get('query_variables')
        calls.append(dict(model=deepcopy(model), order=tuple(order), demand=demanded, mass=mass, kwargs=kwargs))
        if crosscheck_failure == 'stop': raise CEX.Stop('DEADLINE', 'controlled independent stop', {})
        if not mass: return dict(status='ZERO_EVIDENCE', intervals=None, stats={})
        rows = [[(p, p) for p in row] if demanded is None or v in demanded else None for v, row in enumerate(truth)]
        if crosscheck_failure == 'missing':
            wanted = range(len(rows)) if demanded is None else demanded
            rows[next(iter(wanted))] = None
        return dict(status='CERTIFIED', intervals=rows, stats=dict(max_width_float=0., kernel_s=0.))

    with monkeypatch.context() as patch:
        patch.setattr(I, 'tnow', lambda: clock[0]); patch.setattr(I.BR, 'tnow', lambda: clock[0])
        patch.setattr(I.BR, 'contract', retain_pairs)
        patch.setattr(I.MBFloat, '__init__', construct)
        patch.setattr(I.MBFloat, 'prepare_sampler', sampler)
        patch.setattr(I.MBFloat, 'sample_batch', sample)
        patch.setattr(I, 'backward_derivatives', reverse)
        patch.setattr(CEX, 'execute', native); patch.setattr(CEX, 'rss_bytes', lambda: 0)
        result = I.solve('<macro-query>', 10., model=source, binding=binding, query_problem=contract,
            requested_queries=queries, route='auto' if pac else 'exact', table_cap=0, enum_cap=0,
            mb_cap=1 << 16, batch=16, seed=17, eps=request.epsilon, delta=request.delta,
            compute_deadline=109., return_deadline=110., crosscheck=True,
            support_closure=False, evidence_expansion=False, layered_contraction=False,
            ancestral_response=False)
    # New demand diagnostics always remain strict, including failed exact routes.
    json.dumps(result['mechanism'].get('macro_adjoint', {}), allow_nan=False)
    if pac and crosscheck_failure == 'stop':
        # The controlled sampler raises before returning its first batch. The
        # unchanged stream loop therefore retains the legacy maxlogX=-inf
        # sentinel (also exercised below with the frozen backward reference).
        mechanism = result['mechanism']
        assert mechanism['route'] == 'pac' and mechanism['draws'] == 0
        assert mechanism['sum_X'] == mechanism['sum_X2'] == mechanism['max_X'] == 0
        assert mechanism['abandoned_batches'] == 1 and mechanism['cert_evals'] == 0
        assert result['published'] == 0 and result['positive_mass_witness'] is False
        assert mechanism['max_log2_X_observed'] == -math.inf
        json_view = dict(result, mechanism=dict(mechanism, max_log2_X_observed=None))
        json.dumps(json_view, default=str, allow_nan=False)
    # The unchanged direct zero-evidence path separately retains mb_logU=-inf.
    elif result['outcome'] != 'ZERO_EVIDENCE':
        json.dumps(result, default=str, allow_nan=False)
    return dict(result=result, native=calls, constructors=constructors, sampler=sampler_entries,
                samples=sample_calls, reverse=reverse_calls, source=source, contract=contract)


def published(result):
    return {(row.get('variable', row.get('var')), row['state']): row
            for row in result['answers'] if row['guarantee'] != 'NOT_PUBLISHED'}


@pytest.mark.parametrize('queries', [None, ((0, 0),), ((4, 0),), ((0, 0), (2, 1)), tuple((v, 0) for v in range(5))])
def test_actual_solve_selects_the_same_checked_coordinates_with_complete_global_mass(monkeypatch, queries):
    old, new = run(monkeypatch, queries, reference=True), run(monkeypatch, queries)
    assert published(new['result']) == published(old['result'])
    assert new['result']['positive_mass_witness'] is True
    assert len(new['native']) == len(new['reverse']) == 1
    native = new['native'][0]; variables = None if queries is None else {v for v, _ in queries}
    if variables == set(range(len(new['source']['cards']))): variables = None
    if variables is None: assert native['demand'] is None
    else: assert set(native['demand']) == variables
    assert native['model'] == old['native'][0]['model'] and native['mass'] == old['native'][0]['mass']
    assert native['order'] == (0, 1, 2, 3, 4)
    rows = published(new['result']); mass, truth, _ = source_truth(new['source'])
    assert mass == native['mass']
    for (v, state), row in rows.items(): assert F(row['lo']) <= truth[v][state] <= F(row['hi'])
    xc = new['result']['mechanism']['exact_route']['crosscheck']
    assert xc['required'] == xc['compared'] == len(rows) and xc['missing'] == xc['disjoint'] == 0
    if queries in (((0, 0),), ((4, 0),)):
        assert tuple(new['reverse'][0]['target_inputs']) == (0,), 'equal table-size ties keep the first source occurrence'
        assert set(rows) == {(queries[0][0], 0), (queries[0][0], 1)}


@pytest.mark.parametrize('include_center', [False, True])
def test_actual_solve_full_input_coverage_never_compiles_a_macro_graph(monkeypatch, include_center):
    monkeypatch.setattr(M, 'compile_demand', lambda *a, **k: pytest.fail('all needed inputs compiled a graph'))
    variables = range(5 if include_center else 4)
    actual = run(monkeypatch, tuple((v, 0) for v in variables))
    assert actual['result']['positive_mass_witness'] is True
    assert len(actual['result']['answers']) == 10
    assert set(published(actual['result'])) == {(v, a) for v in variables for a in range(2)}
    if include_center:
        assert actual['reverse'][0]['target_inputs'] is None
        assert actual['native'][0]['demand'] is None
    else:
        assert set(actual['reverse'][0]['target_inputs']) == set(range(4))
        assert set(actual['native'][0]['demand']) == set(range(4))


@pytest.mark.parametrize('separator', [False, True])
def test_interior_recovery_requires_its_own_macro_input_adjoint_and_keeps_native_global_mass(monkeypatch, separator):
    source = star(); source['cards'].append(3)
    source['factors'].append(dict(scope=(0, 5), values=list(map(F, [1, 3, 5, 2, 7, 11]))))
    queries = ((5, 0), (2, 0)) if separator else ((5, 0),)
    old = run(monkeypatch, queries, source=source, interior=True, reference=True)
    new = run(monkeypatch, queries, source=source, interior=True)
    assert published(new['result']) == published(old['result'])
    assert set(new['reverse'][0]['target_inputs']) == ({2, 4} if separator else {4})
    assert set(new['native'][0]['demand']) == ({2} if separator else set())
    assert new['result']['positive_mass_witness'] is True
    mass, truth, _ = source_truth(source)
    assert mass == new['native'][0]['mass']
    rows = published(new['result'])
    assert set(rows) == ({(5, a) for a in range(3)} | ({(2, 0), (2, 1)} if separator else set()))
    for (v, a), row in rows.items(): assert F(row['lo']) <= truth[v][a] <= F(row['hi'])
    xc = new['result']['mechanism']['exact_route']['crosscheck']
    assert xc['required'] == xc['compared'] == (2 if separator else 0)
    assert xc['missing'] == xc['disjoint'] == 0


@pytest.mark.parametrize('factorless', [False, True])
def test_empty_or_factorless_effective_demand_keeps_existing_global_recovery_fallback(monkeypatch, factorless):
    source = star()
    if factorless: source['cards'].append(2)
    result = run(monkeypatch, ((5, 0),) if factorless else (), source=source)
    assert result['result']['positive_mass_witness'] is True
    assert result['result']['mechanism']['query_scope']['fallback'].startswith('global recovery retained')
    assert result['reverse'][0]['target_inputs'] is None
    assert result['native'][0]['demand'] is None
    if factorless:
        row = published(result['result'])[5, 0]
        assert F(row['lo']) == F(row['hi']) == F(1, 2)


@pytest.mark.parametrize('failure', ['missing', 'stop'])
def test_independent_native_crosscheck_must_cover_every_would_be_published_separator_row(monkeypatch, failure):
    actual = run(monkeypatch, ((0, 0),), crosscheck_failure=failure)
    assert actual['result']['published'] == 0 and not actual['result']['positive_mass_witness']
    assert actual['result']['outcome'] == 'EXACT_ROUTE_CROSSCHECK_FAILED'
    xc = actual['result']['mechanism']['exact_route']['crosscheck']
    assert xc['required'] == 2 and xc['missing'] == 2 and xc['compared'] == 0
    assert tuple(actual['native'][0]['demand']) == (0,)


@pytest.mark.parametrize('reuse', [True, False])
def test_failed_exact_crosscheck_hands_real_forward_values_to_pac_sampler(monkeypatch, reuse):
    from pgm.planning import elimination as E
    if not reuse:
        original = E.plan_reverse_lifetime
        monkeypatch.setattr(E, 'plan_reverse_lifetime', lambda peak, forward, cap, **kw:
                            original(peak, forward, cap, fallback_possible=False))
    reference = run(monkeypatch, ((0, 0),), crosscheck_failure='stop', pac=True, reference=True)
    actual = run(monkeypatch, ((0, 0),), crosscheck_failure='stop', pac=True)
    for result in (reference['result'], actual['result']):
        assert result['outcome'] == 'DEADLINE_PARTIAL'
        assert result['mechanism']['max_log2_X_observed'] == -math.inf
    assert actual['result']['answers'] == reference['result']['answers']
    mechanism = actual['result']['mechanism']
    assert mechanism['mb_forward_reused_for_pac'] is reuse
    if reuse:
        assert not mechanism.get('mb_rebuilt_for_pac', False)
        assert len(actual['constructors']) == 1
        selected, _ = actual['constructors'][0]
    else:
        assert mechanism['mb_rebuilt_for_pac'] is True
        assert len(actual['constructors']) == 2
        (first, first_values), (selected, second_values) = actual['constructors']
        assert first is not selected and first_values == second_values
        assert any(output.M is None for _, _, output in first.fwd)
    assert actual['sampler'] and all(tape is selected and intact for tape, intact in actual['sampler'])
    assert len(actual['samples']) == 1 and actual['samples'][0][0] is selected
    assert actual['result']['mechanism']['route'] == 'pac'


def test_disconnected_zero_mass_cannot_be_hidden_by_a_single_leaf_request(monkeypatch):
    actual = run(monkeypatch, ((0, 0),), source=star(zero_component=True))
    assert actual['result']['outcome'] == 'ZERO_EVIDENCE'
    assert actual['result']['published'] == 0 and not actual['result']['positive_mass_witness']
    assert not actual['reverse'] and not actual['native']
    assert 'macro_adjoint' not in actual['result']['mechanism']
    json.dumps(actual['result']['answers'], allow_nan=False)


@pytest.mark.parametrize('selected', [None, (10,), (10, 30), ()])
def test_real_native_crosscheck_demand_renumbering_keeps_global_Z_and_requested_rows(monkeypatch, selected):
    # Noncontiguous original IDs exercise the adapter's renumbering. Native
    # execution is real when root runs this control; only observation is added.
    model = star(); S = [10, 20, 30, 40, 50]
    cards = [2]*51
    factors = [SimpleNamespace(scope=tuple(S[v] for v in f['scope']),
                arr=np.array([int(q) for q in f['values']], dtype=object).reshape(2, 2)) for f in model['factors']]
    monkeypatch.setattr(I, 'BLOCK_CARDS', cards)
    execute, enclose = CEX.execute, CEX.enclose; runs = []; z = []
    def observed_enclosure(N, NE, NL, Z, ZE, ZL, *args, **kwargs):
        z.append((float(Z).hex(), ZE, ZL)); return enclose(N, NE, NL, Z, ZE, ZL, *args, **kwargs)
    def observed_execute(*args, **kwargs):
        result = execute(*args, **kwargs); runs.append(result); return result
    monkeypatch.setattr(CEX, 'execute', observed_execute); monkeypatch.setattr(CEX, 'enclose', observed_enclosure)
    monkeypatch.setattr(CEX, 'rss_bytes', lambda: 0)
    deadline = time.monotonic()+30.
    full = I.executor_crosscheck(factors, S, S, deadline, 256 << 20)
    actual = I.executor_crosscheck(factors, S, S, deadline, 256 << 20, query_variables=selected)
    assert full['status'] == actual['status'] == 'CERTIFIED' and z[0] == z[1]
    expected = set(S if selected is None else selected)
    _, truth, _ = source_truth(model)
    for i, original in enumerate(S):
        if original in expected:
            assert actual['rows'][i] == full['rows'][i]
            assert all(lo <= p <= hi for (lo, hi), p in zip(actual['rows'][i], truth[i]))
        else: assert actual['rows'][i] is None
    a, b = (run['stats']['counters'] for run in runs)
    assert a['forward_rows'] == b['forward_rows'] > 0
    if selected is not None: assert b['numerator_buckets'] == len(selected) < a['numerator_buckets']
