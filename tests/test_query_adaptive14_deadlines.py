"""Controlled-clock integration of admission, launch, proof and return owners."""
from copy import deepcopy
from fractions import Fraction as F
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from pgm import switchboard
from pgm.backends import structural, worker
from pgm.backends.base import AdapterContext
from pgm.contracts import InferenceRequest
from pgm.model.uai import load_bound
from pgm.policies import automatic
from pgm.runtime import attempts
from pgm.runtime.envelope import AttemptEnvelope, structural_compute_allowance
from pgm.validation import publication


def _model(tmp_path):
    path = tmp_path/'tiny.uai'
    path.write_text('MARKOV\n1\n2\n1\n1 0\n2\n1 1\n')
    return load_bound(path, memory_bytes=256 << 20)


def _forecast(seconds=0.):
    return dict(order=[0], sum_product=int(automatic.NATIVE_ROWS_PER_SECOND*seconds),
                native_bytes_estimate=1 << 20, query_variables=None)


def _choice(*, fraction=1., seconds=0., scout=False, dag=False):
    return dict(backend='structural', structural_route='support', allowance_fraction=fraction,
                configuration={'native_exact': dict(identity=_forecast(seconds), support_scout=scout,
                    scout_seconds=.02 if scout else 0., rows_per_second=automatic.NATIVE_ROWS_PER_SECOND,
                    source_dag_fallback=dag)})


@pytest.mark.parametrize('fraction', [1., .25])
def test_preliminary_native_price_uses_same_net_compute_formula(fraction):
    req = InferenceRequest('unused', budget=10, memory_mib=256)
    allowance = 10*fraction
    envelope = AttemptEnvelope.create(0., allowance, structural=True)
    assert structural_compute_allowance(allowance) == envelope.compute_deadline < envelope.worker_return < allowance
    exact_units = int(automatic.NATIVE_ROWS_PER_SECOND*envelope.compute_deadline)
    meta = dict(native_forecast=dict(_forecast(), sum_product=exact_units))
    assert automatic._admitted_identity(meta, req, allowance) == meta['native_forecast']
    meta['native_forecast']['sum_product'] = exact_units+1
    assert meta['native_forecast']['sum_product'] < automatic.NATIVE_ROWS_PER_SECOND*allowance
    assert automatic._admitted_identity(meta, req, allowance) is None


@pytest.mark.parametrize('field,value', [('selected_at', 101.), ('worker_return', 101.),
    ('attempt_return', 102.), ('compute_deadline', 101.), ('compute_deadline', float('nan')),
    ('worker_return', float('inf')), ('compute_deadline', True)])
def test_transported_envelope_rejects_rebase_inversion_and_nonfinite_fields(field, value):
    envelope = AttemptEnvelope.create(100., 101., structural=True)
    packet = envelope.packet(); packet[field] = value
    with pytest.raises(ValueError):
        AttemptEnvelope.from_packet(packet, deadline=101., now=100.1, structural=True)
    assert AttemptEnvelope.from_packet(envelope.packet(), deadline=101., now=100.4,
                                       structural=True) == envelope


def _attempt_with_preparation(tmp_path, monkeypatch, *, setup, scout=False, dag=False, expire_on_open=False):
    clock = [100.]; commands = []; encoder = json.dumps
    envelope = AttemptEnvelope.create(100., 101., structural=True)
    choice = dict(_choice(seconds=.6, scout=scout, dag=dag), execution_window=envelope.packet())
    request = InferenceRequest(tmp_path/'unused', budget=1., memory_mib=256)

    def encode(value, *args, **kwargs):
        if isinstance(value, dict) and 'native_exact' in value: clock[0] += setup
        return encoder(value, *args, **kwargs)

    class Finished:
        returncode = 1
        pid = 123456789
        def __init__(self, command, **kwargs): commands.append(command)
        def poll(self): return self.returncode

    opened = Path.open
    def open_file(path, *args, **kwargs):
        if expire_on_open and path.suffix == '.stderr': clock[0] = envelope.compute_deadline+.001
        return opened(path, *args, **kwargs)

    monkeypatch.setattr(attempts.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(attempts.json, 'dumps', encode)
    monkeypatch.setattr(attempts.subprocess, 'Popen', Finished)
    monkeypatch.setattr(attempts, 'kill_owned', lambda *a, **k: dict(unresolved=[]))
    monkeypatch.setattr(Path, 'open', open_file)
    result, record = attempts.run_attempt(choice, request, 101., tmp_path, 0)
    return result, record, commands, envelope


@pytest.mark.parametrize('setup,expected', [(.3, 'FORECAST'), (.9, 'DEADLINE')])
def test_late_preparation_cannot_launch_using_gross_or_rebased_time(tmp_path, monkeypatch, setup, expected):
    result, record, commands, envelope = _attempt_with_preparation(tmp_path, monkeypatch, setup=setup)
    assert commands == [] and result is None and record['accepted'] is False
    assert record['outcome'] == expected
    assert record['execution_window'] == envelope.packet()
    assert record['cleanup_final']['unresolved'] == []
    if expected == 'FORECAST':
        assert record['native_launch_admission']['identity_admitted'] is False
        assert record['native_launch_admission']['remaining_compute_s'] == pytest.approx(envelope.compute_deadline-100.3)


@pytest.mark.parametrize('alternative', ['scout', 'dag'])
def test_unaffordable_identity_preserves_independently_eligible_bounded_alternative(tmp_path, monkeypatch, alternative):
    result, record, commands, envelope = _attempt_with_preparation(
        tmp_path, monkeypatch, setup=.3, scout=alternative == 'scout', dag=alternative == 'dag')
    assert len(commands) == 1 and result is None
    assert record['native_launch_admission']['identity_admitted'] is False
    command = commands[0]; split = command.index('--')
    parent, child = command[:split], command[split+1:]
    assert float(parent[parent.index('--deadline-monotonic')+1]) == envelope.worker_return
    assert float(child[child.index('--deadline')+1]) == envelope.worker_return
    assert float(child[child.index('--compute-deadline')+1]) == envelope.compute_deadline
    assert record['return_deadline_s'] == envelope.attempt_return
    packet = json.loads(child[child.index('--configuration')+1])['native_exact']
    assert packet['support_scout'] is (alternative == 'scout')
    assert packet['source_dag_fallback'] is (alternative == 'dag')


def test_final_launch_check_charges_stderr_and_command_preparation(tmp_path, monkeypatch):
    result, record, commands, _ = _attempt_with_preparation(tmp_path, monkeypatch, setup=0., expire_on_open=True)
    assert commands == [] and result is None and record['outcome'] == 'DEADLINE'


def _controller_worker(tmp_path, monkeypatch, *, fraction=1., failure=None):
    bound = _model(tmp_path); clock = [100.]; calls = []; staged = []; commands = []; windows = []
    choice = _choice(fraction=fraction)
    meta = dict(binding=bound.binding, cards=[2], evidence={}, scopes=[(0,)], n_factors=1)
    request = InferenceRequest(bound.path, budget=2., memory_mib=256)
    real_normalize, encode = worker.normalize_result, json.dumps
    receipt = dict(kind='RECEIPT', outcome='COMPLETED', group_empty_at_receipt=True,
                   nested_groups_live_at_receipt=0, cleanup_unresolved=False)
    cleanup_calls = [0]

    def numerical(model, *, deadline, **kwargs):
        calls.append(deadline)
        from pgm.planning.setup import SetupAllocation
        selected=SetupAllocation.create(windows[-1].selected_at,windows[-1].attempt_return,fraction)
        assert deadline == selected.begin_compute(clock[0])['compute_deadline_monotonic']
        assert kwargs['publication_deadline'] == windows[-1].worker_return
        clock[0] = deadline + (.001 if failure in ('proof', 'completed_after_compute') else -.02)
        if failure == 'proof':
            raise TimeoutError('controlled incomplete certificate construction at cooperative cutoff')
        return dict(intervals=[[(F(1, 2), F(1, 2))]*2], points=[[F(1, 2)]*2],
                    stats={}, status='CERTIFIED')

    def normalize(*args, **kwargs):
        result = real_normalize(*args, **kwargs)
        clock[0] += .02
        if failure == 'worker': clock[0] = windows[-1].worker_return+.01
        return result

    def encoder(value, *args, **kwargs):
        if isinstance(value, dict) and 'answers' in value: clock[0] += .005
        return encode(value, *args, **kwargs)

    class WorkerProcess:
        pid = 123456789
        returncode = 0
        def __init__(self, command, **kwargs):
            commands.append(command)
            worker_argv = command[command.index('--')+1:]
            C = float(worker_argv[worker_argv.index('--compute-deadline')+1])
            W = float(worker_argv[worker_argv.index('--deadline')+1])
            # The real controller froze this packet before runtime setup.
            assert windows[-1].compute_deadline == C and windows[-1].worker_return == W
            worker.main(worker_argv[3:])
            output = Path(worker_argv[worker_argv.index('--output')+1])
            staged.append(json.loads(output.read_text()))
            if failure == 'exit': clock[0] = W+.001
            if clock[0] > W:
                self.returncode = 1; receipt['outcome'] = 'TIMEOUT_KILL'
        def poll(self): return self.returncode

    original_attempt = attempts.run_attempt
    def dispatch(planned, req, deadline, directory, number):
        envelope = AttemptEnvelope.from_packet(planned['execution_window'], deadline=deadline,
            now=clock[0], structural=True)
        windows.append(envelope)
        return original_attempt(planned, req, deadline, directory, number)

    def cleanup(*args, **kwargs):
        cleanup_calls[0] += 1
        clock[0] += .001
        if failure == 'parent' and cleanup_calls[0] == 1: clock[0] = windows[-1].attempt_return+.001
        unresolved = [dict(pgid=1)] if failure == 'ownership' and cleanup_calls[0] == 2 else []
        return dict(unresolved=unresolved)

    from pgm.algorithms.structural import native_exact
    monkeypatch.setattr(switchboard.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(switchboard, 'inspect_model', lambda *a, **k: deepcopy(meta))
    monkeypatch.setattr(switchboard, 'candidate_plan', lambda *a, **k: [deepcopy(choice)])
    monkeypatch.setattr(switchboard, 'run_attempt', dispatch)
    monkeypatch.setattr(structural, 'modules', lambda: SimpleNamespace(CEX_CAP_BYTES=256 << 20))
    monkeypatch.setattr(native_exact, 'solve', numerical)
    monkeypatch.setitem(worker.BACKENDS, 'structural', structural.run)
    monkeypatch.setattr(worker, 'normalize_result', normalize)
    # A final owned checkpoint can supply the worker's already checked value.
    # Delay the actual validation owner too; this control must not depend on
    # an otherwise redundant second worker validation call occurring.
    from pgm.runtime import progress
    monkeypatch.setattr(progress, 'normalize_result', normalize)
    monkeypatch.setattr(publication.json, 'dumps', encoder)
    monkeypatch.setattr(attempts.subprocess, 'Popen', WorkerProcess)
    monkeypatch.setattr(attempts, 'kill_owned', cleanup)
    monkeypatch.setattr(attempts, 'ledger_records', lambda *a, **k: [deepcopy(receipt)])
    result = switchboard.solve(request).to_dict()
    return result, calls, staged, commands, windows


@pytest.mark.parametrize('fraction', [1., .25])
@pytest.mark.parametrize('completed_after_compute', [False, True])
def test_real_controller_runtime_worker_structural_return_uses_frozen_distinct_bounds(tmp_path, monkeypatch, fraction, completed_after_compute):
    result, calls, staged, commands, windows = _controller_worker(tmp_path, monkeypatch, fraction=fraction,
        failure='completed_after_compute' if completed_after_compute else None)
    assert result['outcome'] == 'COMPLETE' and result['published'] == result['K'] == 2
    assert result['positive_mass_witness'] and result['hard_deadline_respected']
    assert len(commands) == len(calls) == len(windows) == len(staged) == 1
    window = windows[0]; record = result['attempts'][0]
    assert record['accepted'] is True
    assert record['native_launch_admission']['identity_admitted'] is True
    assert record['execution_window'] == window.packet()
    assert calls == [record['compute_stage']['compute_deadline_monotonic']]
    assert staged[0]['compute_deadline_monotonic'] == window.compute_deadline
    assert staged[0]['deadline_monotonic'] == window.worker_return
    assert staged[0]['wall_s']+100. > calls[0]
    assert staged[0]['wall_s']+100. < window.worker_return < window.attempt_return
    assert all(F(row['point']) == F(1, 2) for row in result['answers'])
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize('failure', ['proof', 'worker', 'exit', 'parent', 'ownership'])
def test_later_return_space_never_bypasses_proof_exit_cleanup_or_owner_deadline(tmp_path, monkeypatch, failure):
    result, calls, staged, commands, windows = _controller_worker(tmp_path, monkeypatch, failure=failure)
    assert len(commands) == len(calls) == 1
    assert result['published'] == 0 and all(r['guarantee'] == 'NOT_PUBLISHED' for r in result['answers'])
    record = result['attempts'][0]
    assert record['accepted'] is False
    if failure in ('exit', 'parent', 'ownership'):
        assert staged[0]['published'] == 2  # staged valid rows still do not authorize acceptance
    else:
        assert staged[0]['published'] == 0
    if failure == 'ownership': assert record['outcome'] == 'CLEANUP_UNRESOLVED'
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize('route', ['auto', 'stream', 'dag', 'support'])
def test_all_legacy_structural_routes_compute_under_C_not_worker_return(tmp_path, monkeypatch, route):
    bound = _model(tmp_path); seen = []
    def core_solve(model, *, deadline, **kwargs):
        seen.append((deadline, kwargs['route']))
        assert kwargs['publication_deadline'] == 101.
        return dict(intervals=[[(F(1, 2), F(1, 2))]*2], points=[[F(1, 2)]*2], stats={})
    monkeypatch.setattr(structural.time, 'monotonic', lambda: 100.)
    monkeypatch.setattr(structural, 'modules', lambda: SimpleNamespace(solve=core_solve))
    context = AdapterContext(deadline=101., compute_deadline=100.8, epsilon=F(1, 200), delta=F(0),
        seed=1, memory_bytes=256 << 20, mode='exact', structural_route=route)
    result = structural.run(bound, context)
    assert seen == [(100.8, route)] and result['positive_mass_witness'] is True


def test_source_dag_after_unadmitted_native_keeps_same_compute_deadline(tmp_path, monkeypatch):
    from pgm.algorithms.structural import native_exact
    bound = _model(tmp_path); calls = []
    def native(model, *, deadline, **kwargs):
        calls.append(('native', deadline)); return dict(status=native_exact.NO_ADMITTED_NATIVE_PLAN,
            refusal='FORECAST', stats={'native_exact': {'executor_started': False}})
    def fallback(model, *, deadline, native_result, **kwargs):
        calls.append(('source_dag', deadline))
        assert kwargs['publication_deadline'] == 101.
        assert native_result['status'] == native_exact.NO_ADMITTED_NATIVE_PLAN
        assert not native_result['stats']['native_exact']['executor_started']
        return dict(intervals=[[(F(1, 2), F(1, 2))]*2], points=[[F(1, 2)]*2], stats={}, status='CERTIFIED')
    monkeypatch.setattr(structural.time, 'monotonic', lambda: 100.)
    monkeypatch.setattr(structural, 'modules', lambda: SimpleNamespace(CEX_CAP_BYTES=256 << 20))
    monkeypatch.setattr(native_exact, 'solve', native)
    monkeypatch.setattr(native_exact, 'source_dag_fallback', fallback)
    context = AdapterContext(deadline=101., compute_deadline=100.8, epsilon=F(1, 200), delta=F(0),
        seed=1, memory_bytes=256 << 20, mode='auto', policy='automatic', structural_route='support',
        configuration=_choice(dag=True)['configuration'])
    result = structural.run(bound, context)
    assert calls == [('native', 100.8), ('source_dag', 100.8)]
    assert result['positive_mass_witness'] is True


def _worker_args(bound, tmp_path):
    return SimpleNamespace(input=bound.path, output=tmp_path/'out.json', backend='structural', deadline=101.,
        compute_deadline=100.8, epsilon=F(1, 200), delta=F(0), seed=1, memory_bytes=256 << 20,
        memory_mib=256, mode='auto', structural_route='support', configuration=None, policy='automatic',
        expected_binding=bound.binding, queries=None)


@pytest.mark.parametrize('invalid', [float('nan'), float('inf'), 102., True])
def test_worker_invalid_compute_boundary_refuses_before_backend_and_serializes_strictly(tmp_path, monkeypatch, invalid):
    bound = _model(tmp_path)
    monkeypatch.setattr(worker.time, 'monotonic', lambda: 100.)
    monkeypatch.setitem(worker.BACKENDS, 'structural', lambda *a: pytest.fail('invalid envelope reached adapter'))
    args = _worker_args(bound, tmp_path); args.compute_deadline = invalid
    worker.run(args)
    result = json.loads(args.output.read_text())
    assert result['outcome'] == 'INVALID_TASK' and result['published'] == 0
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize('invalid', [float('nan'), float('inf'), True])
def test_invalid_worker_return_boundary_never_leaks_nonjson_metadata(tmp_path, monkeypatch, invalid):
    bound = _model(tmp_path); args = _worker_args(bound, tmp_path); args.deadline = invalid
    monkeypatch.setattr(worker.time, 'monotonic', lambda: 100.)
    monkeypatch.setitem(worker.BACKENDS, 'structural', lambda *a: pytest.fail('invalid return bound reached backend'))
    worker.run(args); result = json.loads(args.output.read_text())
    assert result['outcome'] == 'INVALID_TASK' and result['published'] == 0
    assert result['deadline_monotonic'] is None
    json.dumps(result, allow_nan=False)


def test_worker_parsing_consumes_frozen_compute_allowance_without_rebasing(tmp_path, monkeypatch):
    bound = _model(tmp_path); args = _worker_args(bound, tmp_path); clock = [100.]
    def parse(*args, **kwargs):
        clock[0] = 100.81; return bound
    monkeypatch.setattr(worker.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(worker, 'load_bound', parse)
    monkeypatch.setitem(worker.BACKENDS, 'structural', lambda *a: pytest.fail('expired compute reached backend'))
    worker.run(args); result = json.loads(args.output.read_text())
    assert result['outcome'] == 'DEADLINE' and result['published'] == 0
    assert result['compute_deadline_monotonic'] == 100.8
    assert result['deadline_monotonic'] == 101.


def test_early_empty_native_refusal_leaves_downstream_fraction_risk_and_absolute_deadline(tmp_path, monkeypatch):
    bound = _model(tmp_path); clock = [100.]; seen = []
    choices = [_choice(fraction=.25), dict(backend='block', structural_route='auto', allowance_fraction=1.)]
    meta = dict(binding=bound.binding, cards=[2], evidence={}, scopes=[(0,)], n_factors=1)
    monkeypatch.setattr(switchboard.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(switchboard, 'inspect_model', lambda *a, **k: meta)
    monkeypatch.setattr(switchboard, 'candidate_plan', lambda *a, **k: deepcopy(choices))
    def run(planned, request, deadline, directory, number):
        seen.append((planned, deadline))
        if number == 0:
            clock[0] += .05
            return None, dict(backend='structural', outcome='FORECAST', accepted=False, delta='0')
        return dict(outcome='COMPLETE', binding=bound.binding, positive_mass_witness=True,
            query_problem={'fingerprint': planned['expected_problem']},
            answers=[dict(variable=0, var=0, state=a, lo='1/2', hi='1/2', point='1/2', guarantee='EXACT') for a in range(2)]), dict(
            backend='block', outcome='COMPLETE', accepted=True, delta=str(request.delta/2))
    monkeypatch.setattr(switchboard, 'run_attempt', run)
    result = switchboard.solve(InferenceRequest(bound.path, budget=2., memory_mib=256)).to_dict()
    assert result['published'] == 2 and len(seen) == 2
    assert seen[0][1] == seen[1][1] == pytest.approx(101.85)
    assert seen[1][0]['allowance_fraction'] == 1.
    assert seen[1][0]['execution_window']['compute_deadline'] is None
    assert F(result['attempts'][1]['delta']) == F(result['delta'])/2


def _tiny_source(*, fixed=False):
    return dict(cards=[2], evidence={}, factors=[dict(scope=(0,), values=[F(1), F(0)] if fixed else [F(1, 2), F(1, 2)])])


def _assert_exact_truth(result, model):
    from pgm.algorithms.structural import core
    truth = core.brute_force(model)
    assert result['intervals'] is not None
    for intervals, points, target in zip(result['intervals'], result['points'], truth):
        assert sum(points) == 1
        for (lo, hi), point, exact in zip(intervals, points, target):
            assert lo <= exact <= hi and lo <= point <= hi


@pytest.mark.parametrize('route', ['auto', 'dag', 'support'])
@pytest.mark.parametrize('return_mode', ['default', 'separate', 'expired'])
def test_real_core_preserves_only_completed_verified_incumbent_across_local_cutoff(monkeypatch, route, return_mode):
    from pgm.algorithms.structural import core
    model = _tiny_source(fixed=route == 'support'); clock = [100.]; completed = []
    verify = core.verify_output
    def verified(intervals, points, *args, **kwargs):
        result = verify(intervals, points, *args, **kwargs)
        if len(intervals) == len(model['cards']):
            completed.append(deepcopy(intervals))
            # All actual output assertions have succeeded before this boundary.
            clock[0] = 102.01 if return_mode == 'expired' else 101.01
        return result
    monkeypatch.setattr(core.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(core, 'verify_output', verified)
    options = {} if return_mode == 'default' else dict(publication_deadline=102.)
    if return_mode == 'separate':
        result = core.solve(model, deadline=101., route=route, **options)
        _assert_exact_truth(result, model)
    else:
        with pytest.raises(TimeoutError, match='publication'):
            core.solve(model, deadline=101., route=route, **options)
    assert len(completed) == 1


@pytest.mark.parametrize('kind', ['fixed_support', 'native'])
@pytest.mark.parametrize('return_mode', ['default', 'separate', 'expired'])
def test_real_native_top_level_proof_finishes_before_later_publication_gate(monkeypatch, kind, return_mode):
    from pgm.algorithms.structural import core, native_exact as N
    from pgm.planning.features import forecast_model
    import time
    model = _tiny_source(fixed=kind == 'fixed_support')
    # The native kernel reads the system clock independently. Give that real
    # tiny computation a fixed future cutoff; only Python's post-proof sample
    # crosses it. No sleep or wall-clock rate assertion is involved.
    started = time.monotonic(); C, W = started+60., started+61.
    clock = [started]; gates = []; poll = N._poll
    expected_gate = 'fixed support publication' if kind == 'fixed_support' else 'native exact publication'
    def at_gate(deadline, where):
        if where == expected_gate:
            gates.append(deadline); clock[0] = W+.01 if return_mode == 'expired' else C+.01
        return poll(deadline, where)
    monkeypatch.setattr(N.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(core, 'rss_bytes', lambda: 0)
    monkeypatch.setattr(N, '_poll', at_gate)
    forecast = None if kind == 'fixed_support' else forecast_model(model, deadline=C, memory_bytes=128 << 20)
    configuration = dict(identity=forecast, support_scout=kind == 'fixed_support', scout_seconds=.5)
    options = {} if return_mode == 'default' else dict(publication_deadline=W)
    if return_mode != 'separate' and kind == 'native':
        with pytest.raises(TimeoutError, match='publication'):
            N.solve(model, deadline=C, cap_bytes=128 << 20, configuration=configuration, **options)
    else:
        result = N.solve(model, deadline=C, cap_bytes=128 << 20, configuration=configuration, **options)
        if return_mode == 'separate': _assert_exact_truth(result, model)
        else:
            # Fixed support lives within the optional scout boundary; an
            # actual publication refusal remains a refusal, never checked rows.
            assert result['status'] == N.NO_ADMITTED_NATIVE_PLAN and result['intervals'] is None
    assert gates == [C if return_mode == 'default' else W]


@pytest.mark.parametrize('return_mode', ['default', 'separate', 'expired'])
def test_real_source_dag_keeps_accuracy_checks_under_compute_and_completed_return_under_W(monkeypatch, return_mode):
    from pgm.algorithms.structural import core, native_exact as N
    model = _tiny_source(); clock = [100.]; stages = []; poll = N._poll
    def at_gate(deadline, where):
        stages.append((where, deadline))
        if where == 'source DAG fallback publication':
            clock[0] = 102.01 if return_mode == 'expired' else 101.01
        return poll(deadline, where)
    monkeypatch.setattr(N.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(core, 'rss_bytes', lambda: 0)
    monkeypatch.setattr(N, '_poll', at_gate)
    options = {} if return_mode == 'default' else dict(publication_deadline=102.)
    result = N.source_dag_fallback(model, deadline=101., cap_bytes=128 << 20, epsilon=F(1, 200),
        native_result=dict(status=N.NO_ADMITTED_NATIVE_PLAN, stats={'native_exact': {'executor_started': False}}), **options)
    assert ('source DAG fallback accuracy admission', 101.) in stages
    assert stages[-1] == ('source DAG fallback publication', 101. if return_mode == 'default' else 102.)
    if return_mode == 'separate': _assert_exact_truth(result, model)
    else: assert result['status'] == 'REFUSED' and result['refusal'] == 'DEADLINE' and result['intervals'] is None


@pytest.mark.parametrize('publication_deadline', [100., float('nan'), float('inf'), True])
def test_structural_publication_bound_must_be_finite_ordered_and_explicit(monkeypatch, publication_deadline):
    from pgm.algorithms.structural import core, native_exact as N
    with pytest.raises(ValueError, match='publication deadline'):
        core.solve(_tiny_source(), deadline=101., publication_deadline=publication_deadline)
    with pytest.raises(ValueError, match='publication deadline'):
        N.solve(_tiny_source(), deadline=101., cap_bytes=128 << 20, configuration={},
                publication_deadline=publication_deadline)
