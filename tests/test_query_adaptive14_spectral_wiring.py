"""Explicit constructor selection, real proof, preflight fallback and worker route."""
from fractions import Fraction as F
import json
from types import SimpleNamespace

import pytest

from pgm.algorithms.quotient import coarse_envelope as CE
from pgm.algorithms.response import spectral_interaction_exact as SI
from pgm.algorithms.response import spectral_witness as SW
from pgm.algorithms.response import spectral_heatbath_run as RUN
from pgm.backends import worker


class Clock:
    def __init__(self): self.polls = []
    def poll(self, where): self.polls.append(where)


def model(n=2, repeats=1):
    values = [F(1), F(1), F(1), F(1001, 1000)]
    return SimpleNamespace(cards=[2]*n, psi=[[F(1), F(1)] for _ in range(n)],
        factors=[((i, i+1), list(values)) for i in range(n-1) for _ in range(repeats)],
        scalar=F(1), zero_mass=False)


def arithmetic(witness):
    keys = ('eligible', 'refusal', 'l', 'u', 'width', 'width_exact', 'm_exact',
            'g_exact', 'gap_g', 'proposal', 'cache', 'log_width_max', 'matrix_width_max')
    result = {key: witness.get(key) for key in keys}
    result['proof'] = {side: {key: value for key, value in witness['proof'][side].items()
                              if key != 'seconds'} for side in ('lower', 'upper')}
    result['attempts'] = [{key: value for key, value in attempt.items() if key != 'seconds'}
                          for attempt in witness['attempts']]
    return result


def checked(M, cap, selection):
    budget, clock = CE.Budget(cap+37), Clock()
    budget.charge(37, 'caller incumbent')
    result = SW.certify(M, budget, clock, policy=SW.POLICY_REVISED,
                        interaction_builder=selection)
    assert result['eligible']
    assert budget.live == 37+result['retained_bytes']
    record = SW.witness_record(result)
    SW.release_retained(result, budget)
    assert budget.live == 37
    return record, clock


def test_explicit_and_adaptive_constructors_feed_identical_real_proof():
    legacy, _ = checked(model(), 64 << 20, 'legacy')
    integer, _ = checked(model(), 64 << 20, 'integer')
    adaptive, _ = checked(model(), 64 << 20, 'adaptive')
    assert arithmetic(legacy) == arithmetic(integer) == arithmetic(adaptive)
    assert legacy['construction']['method'] == SW.LEGACY_INTERACTION_METHOD
    assert integer['construction']['method'] == adaptive['construction']['method'] == SI.METHOD
    assert adaptive['construction']['requested_builder'] == 'adaptive'
    assert adaptive['construction']['admission']['integer_started'] is True
    assert adaptive['construction']['admission']['source_values_scanned'] == 8


def test_direct_default_keeps_legacy_and_existing_test_injection_seam(monkeypatch):
    seen = []; original = SW.build_interaction
    def observe(*args, **kwargs):
        seen.append(True)
        return original(*args, **kwargs)
    monkeypatch.setattr(SW, 'build_interaction', observe)
    monkeypatch.setattr(SI, 'build_interaction', lambda *a, **k: pytest.fail('default changed'))
    budget = CE.Budget(64 << 20)
    result = SW.certify(model(), budget, Clock(), policy=SW.POLICY_REVISED)
    assert seen == [True] and result['construction']['method'] == SW.LEGACY_INTERACTION_METHOD
    assert result['construction']['requested_builder'] == 'legacy'
    SW.release_retained(result, budget)
    assert budget.live == 0


@pytest.mark.parametrize('token', ['unknown', None, True, {}, []])
def test_invalid_selection_refuses_before_allocation_or_poll(token):
    budget, clock = CE.Budget(1000), Clock()
    budget.charge(37, 'caller incumbent')
    with pytest.raises(SW.RefusedSpectral) as error:
        SW.certify(model(), budget, clock, interaction_builder=token)
    assert error.value.kind == 'BUILDER' and budget.live == 37 and clock.polls == []


def test_tight_cap_preselects_legacy_before_any_integer_log_or_matrix(monkeypatch):
    M, cap = model(), 145000
    legacy, _ = checked(M, cap, 'legacy')
    budget = CE.Budget(cap+37); budget.charge(37, 'caller incumbent')
    with pytest.raises(CE.Refused) as error:
        SW.certify(M, budget, Clock(), interaction_builder='integer')
    assert error.value.kind == 'MEMORY' and budget.live == 37
    entered = []; original_build, original_log = SW.build_interaction, SW.log_enclosure
    def legacy_build(*args, **kwargs):
        entered.append(True)
        return original_build(*args, **kwargs)
    def log(*args, **kwargs):
        assert entered == [True], 'integer log work occurred before memory fallback'
        return original_log(*args, **kwargs)
    monkeypatch.setattr(SW, 'build_interaction', legacy_build)
    monkeypatch.setattr(SW, 'log_enclosure', log)
    monkeypatch.setattr(SI, '_grid_integer', lambda *a: pytest.fail('integer lowering started'))
    adaptive, clock = checked(M, cap, 'adaptive')
    assert arithmetic(adaptive) == arithmetic(legacy)
    construction = adaptive['construction']
    assert construction['method'] == SW.LEGACY_INTERACTION_METHOD
    assert construction['admission']['integer_started'] is False
    assert construction['admission']['integer_peak_upper_bytes'] > construction['admission']['available_bytes']
    assert not any('integer spectral witness: factor' in item for item in clock.polls)


def test_metadata_does_not_fit_preselects_legacy_without_new_value_scan(monkeypatch):
    M = model(repeats=1000)
    legacy, _ = checked(M, 220000, 'legacy')
    monkeypatch.setattr(SI, 'F', lambda *a: pytest.fail('unadmitted metadata scan'))
    adaptive, _ = checked(M, 220000, 'adaptive')
    # Repeated weak interactions may fail spectral width; this fixture uses
    # an interaction small enough that its repeated centered block still fits.
    assert arithmetic(adaptive) == arithmetic(legacy)
    admission = adaptive['construction']['admission']
    assert admission['integer_peak_upper_bytes'] is None
    assert admission['metadata_bytes'] > admission['available_bytes']


def test_cache_occurrence_upper_bound_can_conservatively_choose_legacy():
    M = model(repeats=100)
    integer, _ = checked(M, 200000, 'integer')
    adaptive, _ = checked(M, 200000, 'adaptive')
    assert arithmetic(integer) == arithmetic(adaptive)
    assert adaptive['construction']['method'] == SW.LEGACY_INTERACTION_METHOD
    admission = adaptive['construction']['admission']
    assert admission['new_cache_upper_bytes'] == 2*SW.CACHE_CHUNK*SW.CACHE_ENTRY_BYTES
    assert admission['matrix_bytes']+admission['scratch_bytes']+admission['metadata_bytes'] < admission['available_bytes']
    assert admission['integer_peak_upper_bytes'] > admission['available_bytes']


def test_follow_on_proof_charge_is_included_in_preselection():
    M = model(n=64)
    legacy, _ = checked(M, 940000+SW.CONSTRUCTION_RECORD_BYTES, 'legacy')
    adaptive, _ = checked(M, 940000+SW.CONSTRUCTION_RECORD_BYTES, 'adaptive')
    assert arithmetic(legacy) == arithmetic(adaptive)
    admission = adaptive['construction']['admission']
    construct = (admission['metadata_bytes']+admission['matrix_bytes']
                 +admission['scratch_bytes']+admission['new_cache_upper_bytes'])
    assert construct < admission['available_bytes']
    assert admission['matrix_bytes']+admission['follow_on_bytes'] > admission['available_bytes']
    assert adaptive['construction']['method'] == SW.LEGACY_INTERACTION_METHOD


def test_construction_record_is_charged_transferred_and_copied_before_release():
    budget = CE.Budget(64 << 20)
    witness = SW.certify(model(), budget, Clock(), interaction_builder='adaptive')
    record = SW.witness_record(witness)
    assert witness['retained_bytes'] == 8*4+40*(2*2+1)+1024+SW.CONSTRUCTION_RECORD_BYTES
    assert record['construction'] is not witness['construction']
    assert record['construction']['admission'] is not witness['construction']['admission']
    SW.release_retained(witness, budget)
    assert witness['construction'] is None and budget.live == 0
    assert record['construction']['completed'] and record['construction']['admission']['integer_started']


def test_direct_runner_rejects_invalid_selection_before_canonicalization(monkeypatch):
    monkeypatch.setattr(CE, 'canonicalize', lambda *a: pytest.fail('invalid selector allocated a model'))
    with pytest.raises(SW.RefusedSpectral) as error:
        RUN.solve_response(dict(cards=[], evidence={}, factors=[]), {}, 10., 9., 1,
                           F(1, 200), F(1, 10**6), interaction_builder='unknown')
    assert error.value.kind == 'BUILDER'


@pytest.mark.parametrize('selection', ['legacy', 'integer', 'adaptive'])
@pytest.mark.parametrize('bad', ['arity', 'zero'])
def test_selection_does_not_relax_class_or_support(selection, bad):
    M = model(3)
    if bad == 'arity': M.factors.append(((0, 1, 2), [F(1)]*8))
    else: M.factors[0][1][0] = F(0)
    budget = CE.Budget(64 << 20); budget.charge(37, 'caller incumbent')
    with pytest.raises(SW.RefusedSpectral) as error:
        SW.certify(M, budget, Clock(), interaction_builder=selection)
    assert error.value.kind == ('ARITY' if bad == 'arity' else 'HARD_ZERO')
    assert budget.live == 37


@pytest.mark.parametrize('policy,method', [('automatic', SI.METHOD), ('experimental', SW.LEGACY_INTERACTION_METHOD)])
def test_real_worker_response_adapter_records_actual_selected_constructor(tmp_path, monkeypatch, policy, method):
    from pgm.algorithms.block import integrated
    # Production workers isolate lowered ceilings. Restore them in this
    # in-process control so later tests keep their own memory policies.
    for module in (CE, integrated):
        for name in ('USABLE_BYTES', 'CEX_CAP_BYTES', 'CONSTRUCTOR_BYTES'):
            if hasattr(module, name): monkeypatch.setattr(module, name, getattr(module, name))
    path, output = tmp_path/'positive.uai', tmp_path/'result.json'
    path.write_text('MARKOV\n2\n2 2\n1\n2 0 1\n4\n1 1 1 1.001\n')
    def stop(*args, **kwargs):
        raise CE.Refused('CONTROL_STOP', 'after actual global witness, before sampling')
    monkeypatch.setattr(RUN.HN, 'NativeChain', stop)
    import time
    now = time.monotonic()
    worker.main(['--backend', 'response', '--input', str(path), '--output', str(output),
                 '--deadline', str(now+10.), '--epsilon', '1/200', '--delta', '1/1000000',
                 '--seed', '1', '--memory-mib', '256', '--mode', 'auto',
                 '--structural-route', 'auto', '--policy', policy])
    result = json.loads(output.read_text())
    mechanism = result['mechanism']
    assert mechanism['refusal']['kind'] == 'CONTROL_STOP'
    assert mechanism['witness']['construction']['method'] == method
    assert mechanism['witness']['construction']['completed'] is True
    assert mechanism['interaction_builder_requested'] == ('adaptive' if policy == 'automatic' else 'legacy')
    assert mechanism['constructor_live_ledger_identity'] is True
    # Witness construction does not fabricate any PAC answer when sampling was stopped.
    assert result['published'] == 0


def test_direct_runner_explicit_legacy_preserves_global_mass_and_query_scope(monkeypatch):
    captured = []
    def stop(*args, **kwargs):
        captured.append(True)
        raise CE.Refused('CONTROL_STOP', 'after actual global witness, before sampling')
    monkeypatch.setattr(RUN.HN, 'NativeChain', stop)
    source = dict(cards=[2, 2], evidence={}, factors=[dict(scope=(0, 1), values=[F(1), F(1), F(1), F(1001, 1000)])])
    result = RUN.solve_response(source, {'test': 'explicit legacy'}, 10., 9., 1, F(1, 200), F(1, 10**6),
                                requested_queries=[(1, 1)], interaction_builder='legacy')
    assert captured == [True] and result['positive_mass_witness'] is True
    assert result['mechanism']['witness']['construction']['method'] == SW.LEGACY_INTERACTION_METHOD
    assert result['mechanism']['query_scope']['observer_sites'] == [1]
    assert result['mechanism']['query_scope']['raw_certificate_coordinates'] == 4
