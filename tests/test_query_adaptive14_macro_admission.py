"""Optional macro planning requires the checked shared query contract."""
from dataclasses import replace
from fractions import Fraction as F
import hashlib
import json
import math
from types import SimpleNamespace

import pytest

from pgm.algorithms.block import integrated as I
from pgm.algorithms.block import macro_adjoint as M
from pgm.algorithms.block import recovery_plan as RP
from pgm.planning.problem import QueryProblem

from test_query_adaptive14_macro_adjoint import frozen_backward, source_truth, star


def _context():
    model = star()
    binding = dict(model_sha256=hashlib.sha256(json.dumps(model, default=str, sort_keys=True).encode()).hexdigest(),
                   evidence_sha256=hashlib.sha256(b'').hexdigest())
    request = SimpleNamespace(queries=((0, 0),), epsilon=F(1, 200), delta=F(1, 10**6), mode='auto', seed=17)
    metadata = dict(cards=model['cards'], evidence=model['evidence'],
                    scopes=[f['scope'] for f in model['factors']], n_factors=len(model['factors']),
                    binding=binding, inspection_memory_estimate_bytes=0)
    problem = QueryProblem.from_metadata(metadata, request, deadline=math.inf, memory_bytes=3 << 30)
    return model, binding, request, problem


def _solve(monkeypatch, model, binding, request, problem, *, reference=False):
    backward = I.backward_derivatives
    calls = []

    def observe(tape, cards, deadline, *args, **kwargs):
        calls.append(dict(target_inputs=kwargs.get('target_inputs'),
                          source_binding=kwargs.get('source_binding'),
                          plan_record=kwargs.get('plan_record')))
        if reference:
            return frozen_backward(tape, cards, deadline, *args,
                                   **{k: v for k, v in kwargs.items() if k in ('release', 'tile_budget')})
        return backward(tape, cards, deadline, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(I, 'tnow', lambda: 0.)
        patch.setattr(I.BR, 'tnow', lambda: 0.)
        # Retain the four actual pair factors so the unsplit macro reverse route
        # executes; no contraction or numerical reverse implementation is faked.
        patch.setattr(I.BR, 'contract', lambda factors, *a, **k: list(factors))
        patch.setattr(I, 'backward_derivatives', observe)
        result = I.solve('<macro-admission>', 10., model=model, binding=binding,
            query_problem=problem, requested_queries=request.queries,
            eps=request.epsilon, delta=request.delta, seed=request.seed,
            route='exact', table_cap=0, enum_cap=0, mb_cap=1 << 16,
            support_closure=False, evidence_expansion=False,
            layered_contraction=False, ancestral_response=False, crosscheck=False)
    json.dumps(result, default=str, allow_nan=False)
    return result, calls


@pytest.mark.parametrize('binding_kind', ['diagnostic', 'canonical'])
def test_unbound_direct_subset_retains_full_reverse_without_macro_admission(monkeypatch, binding_kind):
    model, canonical, request, _ = _context()
    binding = {'test': 'legacy direct call'} if binding_kind == 'diagnostic' else canonical

    def forbidden(*args, **kwargs):
        pytest.fail('a direct call without QueryProblem attempted optional macro planning')

    monkeypatch.setattr(I, '_macro_backward_for_queries', forbidden)
    monkeypatch.setattr(M, 'compile_demand', forbidden)
    old, old_calls = _solve(monkeypatch, model, binding, request, None, reference=True)
    new, new_calls = _solve(monkeypatch, model, binding, request, None)
    assert old_calls == new_calls == [dict(target_inputs=None, source_binding=None, plan_record=None)]
    assert new['answers'] == old['answers']
    assert new['binding'] == binding and new['positive_mass_witness'] is True
    assert new['mechanism']['response_representation'] == 'shared_block_backward'
    assert new['mechanism']['exact_route']['Z_log2'] == old['mechanism']['exact_route']['Z_log2']
    assert not any(key.startswith('macro_adjoint') for key in new['mechanism'])
    assert 'exact_recovery_retained_record_bytes' not in new['mechanism']
    mass, truth, _ = source_truth(model)
    assert mass > 0 and new['published'] == 2
    rows = {(r['var'], r['state']): r for r in new['answers']}
    for state in range(2):
        row = rows[0, state]
        assert row['guarantee'] == 'DETERMINISTIC'
        assert F(row['lo']) <= truth[0][state] <= F(row['hi'])
    assert all(row['guarantee'] == 'NOT_PUBLISHED' for (variable, _), row in rows.items() if variable != 0)


def test_checked_shared_query_still_executes_the_demanded_macro_plan(monkeypatch):
    model, binding, request, problem = _context()
    result, calls = _solve(monkeypatch, model, binding, request, problem)
    record = result['mechanism']['macro_adjoint']
    assert record['status'] == 'READY'
    assert len(calls) == 1 and calls[0]['target_inputs'] == {0}
    assert calls[0]['source_binding'] == dict(binding, query_problem_sha256=problem.fingerprint)
    counts = record['execution_counts']
    assert counts['completed'] and counts['reverse_steps'] == 2 and counts['member_adjoints'] == 2
    assert counts['skipped_steps'] == 3 and counts['skipped_member_adjoints'] == 6
    assert record['full_forward_retained'] and record['global_root_mass_retained']
    assert result['positive_mass_witness'] is True and result['published'] == 2
    mass, truth, _ = source_truth(model)
    assert mass > 0
    for row in result['answers']:
        if row['guarantee'] != 'NOT_PUBLISHED':
            assert F(row['lo']) <= truth[row['var']][row['state']] <= F(row['hi'])
    json.dumps(record, allow_nan=False)


@pytest.mark.parametrize('defect', ['type', 'binding', 'query'])
def test_supplied_mismatched_query_contract_is_not_a_legacy_fallback(monkeypatch, defect):
    model, binding, request, problem = _context()
    if defect == 'type': problem = SimpleNamespace(fingerprint=problem.fingerprint)
    elif defect == 'binding': problem = replace(problem, binding=(('model_sha256', '0'*64), ('evidence_sha256', '1'*64)))
    else: problem = replace(problem, queries=((1, 0),))
    monkeypatch.setattr(I.MBFloat, '__init__', lambda *a, **k: pytest.fail('mismatched contract reached construction'))
    with pytest.raises(RP.RecoveryRefused) as error:
        _solve(monkeypatch, model, binding, request, problem)
    assert error.value.kind == 'BINDING'


def test_malformed_explicit_plan_fingerprint_still_refuses_before_reverse_release(monkeypatch):
    model, binding, request, problem = _context()
    problem = replace(problem, fingerprint='not-a-sha256')
    tapes = []
    original = I.MBFloat.__init__

    def capture(self, *args, **kwargs):
        original(self, *args, **kwargs)
        tapes.append(self)

    monkeypatch.setattr(I.MBFloat, '__init__', capture)
    with pytest.raises(ValueError, match='invalid macro owner source binding'):
        _solve(monkeypatch, model, binding, request, problem)
    assert len(tapes) == 1
    assert all(output.M is not None for _, _, output in tapes[0].fwd)
