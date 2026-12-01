"""Reported engine clocks survive parent transport without affecting proofs."""
from copy import deepcopy
from fractions import Fraction as F
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from pgm.backends import worker
from pgm.contracts import InferenceRequest
from pgm.model.uai import load_bound
from pgm.planning.problem import QueryProblem
from pgm.runtime import attempts


MISSING = object()
SUPERVISOR_PID = 123456789


def run(tmp_path, monkeypatch, phases=MISSING, *, queries=None, final_late=False):
    """Use the real worker parse/normalization/commit and parent file reader.

    Only backend inference and process scheduling are replaced. The positive
    exact unary answer is independently known and remains subject to the real
    worker publication boundary and parent terminal acceptance checks.
    """
    tmp_path.mkdir(parents=True, exist_ok=True)
    source = tmp_path/'source.uai'
    source.write_text('MARKOV\n1\n2\n1\n1 0\n2\n1 2\n')
    bound = load_bound(source, memory_bytes=256 << 20)
    request = InferenceRequest(source, budget=10., memory_mib=256, seed=37, queries=queries)
    clock = [100.]; payloads = []; cleanup_calls = []
    actual_process = attempts.psutil.Process

    def backend(bound, context):
        result = dict(outcome='COMPLETE', binding=bound.binding, positive_mass_witness=True,
            answers=[dict(var=0, state=a, lo=str(p), hi=str(p), point=str(p), guarantee='EXACT')
                     for a, p in enumerate((F(1, 3), F(2, 3)))])
        if phases is not MISSING: result['phases_s'] = deepcopy(phases)
        return result

    class Finished:
        pid = SUPERVISOR_PID
        returncode = 0

        def __init__(self, command, **kwargs):
            split = command.index('--'); parent, child = command[:split], command[split+1:]
            worker.main(child[3:])
            output = Path(child[child.index('--output')+1])
            payloads.append(json.loads(output.read_text()))
            ledger = Path(parent[parent.index('--ledger')+1])
            receipt = dict(kind='RECEIPT', outcome='COMPLETED', group_empty_at_receipt=True,
                           nested_groups_live_at_receipt=0, cleanup_unresolved=False)
            ledger.write_text(json.dumps(receipt)+'\n')

        def poll(self): return 0

    def process(pid=None):
        if pid == SUPERVISOR_PID: return SimpleNamespace(create_time=lambda: 1000.)
        return actual_process() if pid is None else actual_process(pid)

    def cleanup(*args, **kwargs):
        cleanup_calls.append(True)
        if final_late and len(cleanup_calls) == 2: clock[0] = 111.
        return dict(supervisor_alive_at_entry=False, receipt_established=True, groups=[],
                    killed=[], unresolved=[], identity_refused=[])

    with monkeypatch.context() as patch:
        patch.delenv('GBIDI_OWNER_DIR', raising=False)
        patch.delenv('GBIDI_PARENT_JID', raising=False)
        patch.setattr(attempts.time, 'monotonic', lambda: clock[0])
        patch.setattr(attempts.psutil, 'Process', process)
        patch.setattr(attempts.subprocess, 'Popen', Finished)
        patch.setattr(attempts, 'kill_owned', cleanup)
        patch.setitem(worker.BACKENDS, 'block', backend)
        problem = QueryProblem.from_bound(bound, queries=request.queries, epsilon=request.epsilon,
            request_delta=request.delta, mode=request.mode, seed=request.seed,
            memory_bytes=request.memory_mib << 20, deadline=110.)
        result, record = attempts.run_attempt(dict(backend='block', structural_route='auto',
            expected_binding=bound.binding, expected_problem=problem.fingerprint,
            _query_problem=problem), request, 110., tmp_path, 0)
    assert len(payloads) == 1 and len(cleanup_calls) == 2
    json.dumps(record, allow_nan=False)
    return result, record, payloads[0]


def certificate(result):
    fields = ('answers', 'outcome', 'guarantee', 'positive_mass_witness', 'published',
              'K', 'binding', 'epsilon', 'delta', 'seed', 'publication_projection')
    return {key: result.get(key) for key in fields}


@pytest.mark.parametrize('queries', [None, ((0, 0),)])
def test_real_worker_and_attempt_transport_engine_phases_without_changing_publication(tmp_path, monkeypatch, queries):
    baseline, plain, _ = run(tmp_path/'baseline', monkeypatch, queries=queries)
    phases = {'contract': .125, 'exact_backward': .25, 'stream': 3, 'certificate': 0.}
    actual, record, staged = run(tmp_path/'phases', monkeypatch, phases, queries=queries)
    assert actual is not None and baseline is not None and record['accepted'] and plain['accepted']
    assert certificate(actual) == certificate(baseline)
    assert actual['published'] == (2 if queries is None else 1)
    assert actual['phases_s'] == staged['phases_s'] == phases
    assert record['worker_engine_phases_s'] == phases
    assert record['worker_engine_phases_s'] is not actual['phases_s']
    assert record['worker_timings'] == staged['runtime_timings']
    assert {'source_parse_s', 'query_problem_s', 'adapter_s', 'normalization_s'} <= set(record['worker_timings'])
    assert record['worker_wall_s'] == staged['wall_s']
    assert 'may overlap' in record['worker_engine_phases_scope']
    assert 'not an exhaustive' in record['worker_engine_phases_scope']
    assert 'worker_engine_phases_s' not in plain and 'worker_engine_phases_scope' not in plain
    for row in actual['answers']:
        truth = (F(1, 3), F(2, 3))[row['state']]
        assert F(row['lo']) == F(row['hi']) == F(row['point']) == truth


@pytest.mark.parametrize('phases,expected', [
    (None, None), ({}, None), ('untrusted scalar', None), ([1, 2], None),
    ({'valid': .01, 'boolean': True, 'negative': -1, 'nan': float('nan'),
      'infinite': float('inf'), 'negative_infinite': -float('inf'), 'text': '1.2',
      'nested': {'inside': .2}, 'array': [.3], 'null': None, 'huge_integer': 10**400,
      '': .4, 'x'*65: .5}, {'valid': .01}),
    ({'phase_%02d' % i: .5 for i in range(64)}, {'phase_%02d' % i: .5 for i in range(64)}),
    ({'phase_%02d' % i: .5 for i in range(65)}, None),
    ({'p'*64: 1.}, {'p'*64: 1.}),
])
def test_malformed_or_oversized_phase_diagnostics_cannot_suppress_valid_rows(tmp_path, monkeypatch, phases, expected):
    baseline, _, _ = run(tmp_path/'baseline', monkeypatch)
    actual, record, staged = run(tmp_path/'diagnostic', monkeypatch, phases)
    assert actual is not None and record['accepted'] and record['outcome'] == 'COMPLETE'
    assert certificate(actual) == certificate(baseline)
    assert record['worker_timings'] == staged['runtime_timings']
    if expected is None:
        assert 'worker_engine_phases_s' not in record and 'worker_engine_phases_scope' not in record
    else:
        assert record['worker_engine_phases_s'] == expected


def test_wide_unicode_phase_names_have_a_retained_heap_bound_and_do_not_change_answers(tmp_path, monkeypatch):
    phases = {'\U0001f642'*60+('%04d' % i): 1. for i in range(64)}
    actual, record, _ = run(tmp_path, monkeypatch, phases)
    assert actual is not None and record['accepted'] and actual['published'] == 2
    copied = record['worker_engine_phases_s']
    assert 0 < len(copied) < len(phases) and all(len(key) == 64 for key in copied)
    assert list(copied) == list(phases)[:len(copied)]
    # Count the real retained map and scalar/key objects, conservatively
    # counting equal scalar aliases more than once. No recursive payloads exist.
    retained = sys.getsizeof(copied)+sum(sys.getsizeof(k)+sys.getsizeof(v) for k, v in copied.items())
    assert retained < 16384
    assert actual['phases_s'] == phases, 'transport must not mutate the validated worker result'


def test_valid_diagnostics_do_not_bypass_existing_terminal_deadline_or_cleanup(tmp_path, monkeypatch):
    actual, record, staged = run(tmp_path, monkeypatch, {'stream': 1.}, final_late=True)
    assert staged['published'] == 2 and staged['outcome'] == 'COMPLETE'
    assert actual is None and record['accepted'] is False and record['outcome'] == 'DEADLINE'
    assert record['worker_engine_phases_s'] == {'stream': 1.}
    assert record['staged_candidate_rejected']['published'] == 2
