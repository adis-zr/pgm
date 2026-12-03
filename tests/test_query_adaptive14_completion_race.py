"""On-time owned completion may be observed late; late work remains refused."""
from copy import deepcopy
from fractions import Fraction as F
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from pgm.backends import worker
from pgm.contracts import InferenceRequest
from pgm.model.uai import load_bound
from pgm.planning.problem import QueryProblem
from pgm.runtime import attempts, completion
from pgm.runtime.envelope import AttemptEnvelope


SUPERVISOR_PID = 123456789
SUPERVISOR_BIRTH = 1000.


def _source(tmp_path):
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path/'model.uai'
    path.write_text('MARKOV\n2\n2 2\n2\n1 0\n1 1\n2\n1 2\n2\n1 1\n')
    Path(str(path)+'.evid').write_text('1\n1 1\n')
    return load_bound(path, memory_bytes=3072 << 20)


def _run(tmp_path, monkeypatch, *, race=True, queries=((0, 0),), failure=None):
    """Real worker validation/commit; only process scheduling is synthetic.

    The first poll can observe running immediately before the parent does
    other work across W. The immutable ledger describes earlier natural work
    completion; it does not depend on that later parent observation.
    """
    bound = _source(tmp_path)
    clock = [100.]
    envelope = AttemptEnvelope.create(100., 101., structural=True)
    W, A = envelope.worker_return, envelope.attempt_return
    request = InferenceRequest(bound.path, budget=1., queries=queries, seed=37)
    cleanup_calls, commands, payloads, ledgers = [], [], [], []
    actual_process = attempts.psutil.Process
    original_read = attempts._read_staged_output

    def backend(source, context):
        clock[0] = W+.001 if failure == 'late_publication' else W-.02
        if failure == 'incomplete_proof':
            raise TimeoutError('inflight native proof is incomplete')
        # An independent rational fixture for the exact unary source above.
        return dict(outcome='COMPLETE', binding=source.binding, positive_mass_witness=True,
            answers=[dict(var=0, state=a, lo=str(p), hi=str(p), point=str(p), guarantee='EXACT')
                     for a, p in enumerate((F(1, 3), F(2, 3)))],
            worker_commit=dict(schema='forged backend claim', publication_monotonic=0.,
                               attempt_nonce='backend must not choose the launch token'))

    def process(pid=None):
        if pid == SUPERVISOR_PID:
            return SimpleNamespace(create_time=lambda: SUPERVISOR_BIRTH,
                memory_info=lambda: SimpleNamespace(rss=(4 << 30) if failure == 'memory' else 0),
                children=lambda **kwargs: [])
        return actual_process() if pid is None else actual_process(pid)

    def cleanup(*args, **kwargs):
        cleanup_calls.append(1)
        if failure == 'final_cleanup_late' and len(cleanup_calls) >= 2: clock[0] = A+.001
        bad = failure == 'unresolved' and len(cleanup_calls) >= 2
        return dict(supervisor_alive_at_entry=False, receipt_established=True, groups=[],
                    killed=[42] if failure == 'parent_killed' else [],
                    unresolved=[dict(pgid=42)] if bad else [],
                    identity_refused=[dict(pgid=42)] if failure == 'unverified' else [])

    class Supervised:
        pid = SUPERVISOR_PID
        returncode = None

        def __init__(self, command, **kwargs):
            commands.append(command)
            split = command.index('--')
            parent, child = command[:split], command[split+1:]
            nonce = parent[parent.index('--attempt-nonce')+1]
            assert child[child.index('--attempt-nonce')+1] == nonce
            assert float(parent[parent.index('--deadline-monotonic')+1]) == W
            assert float(child[child.index('--deadline')+1]) == W
            clock[0] = 100.05
            worker.main(child[3:])
            output = Path(child[child.index('--output')+1])
            staged = json.loads(output.read_text())
            commit = staged['worker_commit']
            payloads.append(deepcopy(staged))
            jid = '0-structural|completion-test|'+str(self.pid)
            common = dict(jid=jid, job='0-structural', scope='public-api', attempt_nonce=nonce,
                          start_monotonic=100.02, supervisor_pid=self.pid,
                          supervisor_create_time=SUPERVISOR_BIRTH, parent_jid=None,
                          owner_dir=str(tmp_path/'owned'), mem_cap_gib=request.memory_mib/1024)
            records = [dict(common, kind='START', cmd=child, deadline_monotonic=W),
                dict(common, kind='SPAWNED', pid=commit['worker_pid'], pgid=commit['worker_pid'],
                     leader_create_time=commit['worker_create_time']),
                dict(common, kind='RECEIPT', pid=commit['worker_pid'], pgid=commit['worker_pid'],
                     leader_create_time=commit['worker_create_time'], deadline_monotonic=W,
                     outcome='COMPLETED', outcome_before_cleanup='COMPLETED', returncode=0,
                     owned_work_closed_monotonic=W-.01, natural_completion=True, signals_sent=0,
                     group_empty_at_receipt=True, cleanup_unresolved=False,
                     descendants_after_leader_exit=0, nested_groups_registered=0,
                     nested_groups_killed=0, nested_groups_live_at_receipt=0,
                     nested_receipts_written_by_parent=0, nested_live=[], pending_signal=None,
                     mem_overshoot_bytes=0, error=None, launch_error=None)]
            receipt = records[-1]
            if failure == 'missing_commit': staged.pop('worker_commit')
            elif failure == 'wrong_nonce': commit['attempt_nonce'] = '0'*32
            elif failure == 'wrong_binding': commit['binding'] = {'model_sha256': 'f'*64}
            elif failure == 'wrong_problem': commit['query_problem'] = 'f'*64
            elif failure == 'wrong_backend': commit['backend'] = 'block'
            elif failure == 'wrong_policy': commit['policy'] = 'accepted'
            elif failure == 'wrong_mode': commit['mode'] = 'exact'
            elif failure == 'wrong_epsilon': commit['epsilon'] = '1/10'
            elif failure == 'wrong_delta': commit['delta'] = '1/1000000'
            elif failure == 'wrong_seed': commit['seed'] = 38
            elif failure == 'wrong_memory': commit['memory_mib'] = 6144
            elif failure == 'wrong_W': commit['worker_return_monotonic'] = W+.001
            elif failure == 'wrong_request_delta': commit['request_delta'] = '1/2'
            elif failure == 'wrong_route': commit['structural_route'] = 'forest'
            elif failure == 'wrong_compute': commit['compute_deadline_monotonic'] = W
            elif failure == 'wrong_worker_pid': commit['worker_pid'] += 1
            elif failure == 'wrong_worker_birth': commit['worker_create_time'] += 1.
            elif failure == 'stamp_before_worker': commit['publication_monotonic'] = 100.
            elif failure == 'worker_before_attempt': commit['worker_started_monotonic'] = 99.
            elif failure == 'stamp_after_close': commit['publication_monotonic'] = W-.005
            elif failure == 'stamp_boolean': commit['publication_monotonic'] = True
            elif failure == 'stamp_string': commit['publication_monotonic'] = str(W-.02)
            elif failure == 'stamp_nan': commit['publication_monotonic'] = float('nan')
            elif failure == 'stamp_infinite': commit['publication_monotonic'] = float('inf')
            elif failure == 'missing_stamp': commit.pop('publication_monotonic')
            elif failure == 'close_after_W': receipt['owned_work_closed_monotonic'] = W+.001
            elif failure == 'close_missing': receipt.pop('owned_work_closed_monotonic')
            elif failure == 'close_boolean': receipt['owned_work_closed_monotonic'] = True
            elif failure == 'close_nan': receipt['owned_work_closed_monotonic'] = float('nan')
            elif failure == 'close_infinite': receipt['owned_work_closed_monotonic'] = float('inf')
            elif failure == 'wrong_receipt_nonce': receipt['attempt_nonce'] = 'f'*32
            elif failure == 'wrong_receipt_job': receipt['jid'] = 'unrelated-job'
            elif failure == 'wrong_supervisor_birth': records[0]['supervisor_create_time'] += 1.
            elif failure == 'wrong_command': records[0]['cmd'] = child+['--invented-flag']
            elif failure == 'wrong_owner': receipt['owner_dir'] = str(tmp_path/'unrelated')
            elif failure == 'wrong_memory_contract': receipt['mem_cap_gib'] = 6.
            elif failure == 'missing_start': records.pop(0)
            elif failure == 'missing_spawn': records.pop(1)
            elif failure == 'duplicate_receipt': records.append(deepcopy(receipt))
            elif failure == 'signal': receipt.update(pending_signal=15, signals_sent=1, natural_completion=False)
            elif failure == 'killed': receipt.update(outcome='TIMEOUT_KILL', outcome_before_cleanup='TIMEOUT_KILL', natural_completion=False)
            elif failure == 'nonzero': receipt['returncode'] = 1
            elif failure == 'descendant': receipt.update(descendants_after_leader_exit=1, natural_completion=False)
            elif failure == 'nested_killed': receipt.update(nested_groups_killed=1, natural_completion=False)
            elif failure == 'nested_missing_receipt': receipt.update(nested_receipts_written_by_parent=1, natural_completion=False)
            elif failure == 'receipt_memory': receipt['mem_overshoot_bytes'] = 1
            elif failure == 'missing_mass': staged['positive_mass_witness'] = None
            elif failure == 'invalid_exact': staged['answers'][0].update(lo='0', hi='1')
            elif failure == 'outside_inventory': staged['answers'][0]['state'] = 19
            elif failure == 'wrong_published_count': staged['published'] += 1
            elif failure == 'wrong_K': staged['K'] += 1
            elif failure == 'wrong_result_binding': staged['binding'] = {'model_sha256': 'f'*64}
            elif failure == 'wrong_result_problem': staged['query_problem']['fingerprint'] = 'f'*64
            if failure not in (None, 'late_publication', 'incomplete_proof'):
                output.write_text(json.dumps(staged))
            if failure == 'missing_output': output.unlink()
            elif failure == 'partial_output': output.write_text('{"worker_commit":')
            ledger = Path(parent[parent.index('--ledger')+1])
            ledger.write_text(''.join(json.dumps(row)+'\n' for row in records)
                              + ('{"kind":' if failure == 'partial_ledger' else ''))
            ledgers.append(deepcopy(records))
            clock[0] = max(clock[0], W-.005)
            self.polls = 0

        def poll(self):
            self.polls += 1
            if failure == 'receipt_transport_late':
                return None  # Receipt transport/supervisor exit never completes before A.
            if race and self.polls == 1:
                clock[0] = W+.001
                return None
            self.returncode = 0
            return 0

        def terminate(self): self.returncode = 1
        def kill(self): self.returncode = 1
        def wait(self, **kwargs): return self.returncode

    def read(*args, **kwargs):
        value = original_read(*args, **kwargs)
        if failure == 'read_late':
            clock[0] = A+.001
        return value

    with monkeypatch.context() as patch:
        patch.delenv('GBIDI_OWNER_DIR', raising=False)
        patch.delenv('GBIDI_PARENT_JID', raising=False)
        patch.setattr(attempts.time, 'monotonic', lambda: clock[0])
        patch.setattr(attempts.time, 'sleep', lambda seconds: clock.__setitem__(0, clock[0]+seconds))
        patch.setattr(attempts.psutil, 'Process', process)
        patch.setattr(attempts.subprocess, 'Popen', Supervised)
        patch.setattr(attempts, 'kill_owned', cleanup)
        patch.setattr(attempts, '_read_staged_output', read)
        patch.setitem(worker.BACKENDS, 'structural', backend)
        if failure == 'validation_late':
            validate = completion.validate_completion
            def slow_validation(*args, **kwargs):
                result = validate(*args, **kwargs)
                clock[0] = A+.001
                return result
            patch.setattr(attempts, 'validate_completion', slow_validation)
        problem = QueryProblem.from_bound(bound, queries=request.queries, epsilon=request.epsilon,
            request_delta=request.delta, mode=request.mode, seed=request.seed,
            memory_bytes=request.memory_mib << 20, deadline=101.)
        choice = dict(backend='structural', allowance_fraction=1., structural_route='auto',
            expected_binding=bound.binding, expected_problem=problem.fingerprint,
            execution_window=envelope.packet(), _query_problem=problem)
        if failure == 'missing_parent_problem': choice.pop('_query_problem')
        result, record = attempts.run_attempt(choice, request, A, tmp_path, 0)
    return result, record, payloads, ledgers, commands, envelope


@pytest.mark.parametrize('queries', [None, ((0, 0),), ((0, 0), (0, 1)), ((1, 1),), ()])
def test_late_parent_observation_preserves_same_checked_rows_and_mass_as_ordinary_completion(tmp_path, monkeypatch, queries):
    ordinary = _run(tmp_path/'ordinary', monkeypatch, race=False, queries=queries)
    raced = _run(tmp_path/'race', monkeypatch, queries=queries)
    left, right = ordinary[0], raced[0]
    assert left is not None and right is not None
    assert ordinary[1]['accepted'] and raced[1]['accepted']
    assert left['answers'] == right['answers']
    assert left['published'] == right['published']
    assert left['positive_mass_witness'] is right['positive_mass_witness'] is True
    assert right['delta'] == '0' and right['epsilon'] == '1/200'
    assert raced[1]['hard_deadline_respected']
    assert raced[1]['parent_work_deadline_observation']['observed_monotonic'] > raced[-1].worker_return
    commit = raced[2][0]['worker_commit']; receipt = raced[3][0][-1]
    assert 100. <= commit['worker_started_monotonic'] <= commit['publication_monotonic']
    assert commit['publication_monotonic'] <= receipt['owned_work_closed_monotonic'] <= raced[-1].worker_return
    assert commit['schema'] == 'pgm.worker-commit/1'
    assert commit['attempt_nonce'] != 'backend must not choose the launch token'
    assert commit['publication_monotonic'] != 0.
    assert raced[1]['wall_s']+100. <= raced[-1].attempt_return
    for value in (right, raced[1]): json.dumps(value, allow_nan=False)


@pytest.mark.parametrize('failure', [
    'missing_commit', 'wrong_nonce', 'wrong_binding', 'wrong_problem', 'wrong_backend',
    'wrong_policy', 'wrong_mode', 'wrong_epsilon', 'wrong_delta', 'wrong_seed', 'wrong_memory',
    'wrong_W', 'wrong_request_delta', 'wrong_route', 'wrong_compute',
    'wrong_worker_pid', 'wrong_worker_birth', 'stamp_before_worker',
    'worker_before_attempt', 'stamp_after_close', 'stamp_boolean', 'stamp_string',
    'stamp_nan', 'stamp_infinite', 'missing_stamp', 'close_after_W', 'close_missing',
    'close_boolean', 'close_nan', 'close_infinite', 'wrong_receipt_nonce',
    'wrong_receipt_job', 'wrong_supervisor_birth', 'wrong_command', 'wrong_owner', 'wrong_memory_contract',
    'missing_start', 'missing_spawn', 'duplicate_receipt', 'signal', 'nonzero',
    'descendant', 'nested_killed', 'nested_missing_receipt', 'receipt_memory',
    'missing_mass', 'invalid_exact', 'outside_inventory',
    'wrong_published_count', 'wrong_K', 'wrong_result_binding', 'wrong_result_problem',
    'missing_parent_problem', 'unresolved', 'unverified', 'parent_killed', 'memory',
    'missing_output', 'partial_output', 'partial_ledger',
])
def test_race_reconciliation_requires_the_whole_authenticated_on_time_contract(tmp_path, monkeypatch, failure):
    result, record, payloads, ledgers, commands, envelope = _run(tmp_path, monkeypatch, failure=failure)
    assert result is None and record['accepted'] is False
    assert payloads[0]['published'] == 1  # genuine rows existed before the controlled corruption
    assert len(commands) == 1
    # Invalid attestation values must not leak non-JSON NaN/Infinity into the
    # serialized public diagnostic when rejecting the candidate.
    json.dumps(record, allow_nan=False)


@pytest.mark.parametrize('failure', ['late_publication', 'incomplete_proof'])
def test_no_complete_checked_worker_incumbent_cannot_be_recovered_from_a_clean_receipt(tmp_path, monkeypatch, failure):
    result, record, payloads, *_ = _run(tmp_path, monkeypatch, failure=failure)
    assert result is None and record['accepted'] is False
    assert payloads[0]['published'] == 0
    assert all(row['guarantee'] == 'NOT_PUBLISHED' for row in payloads[0]['answers'])
    json.dumps(record, allow_nan=False)


@pytest.mark.parametrize('failure', ['read_late', 'validation_late', 'final_cleanup_late'])
def test_on_time_child_does_not_reserve_parent_time_beyond_A(tmp_path, monkeypatch, failure):
    result, record, payloads, ledgers, _, envelope = _run(tmp_path, monkeypatch, failure=failure)
    assert payloads[0]['published'] == 1
    assert payloads[0]['worker_commit']['publication_monotonic'] <= ledgers[0][-1]['owned_work_closed_monotonic'] <= envelope.worker_return
    assert result is None and not record['accepted']
    assert record['wall_s']+100. > envelope.attempt_return
    json.dumps(record, allow_nan=False)


def test_unfinished_receipt_transport_stops_at_existing_parent_bound(tmp_path, monkeypatch):
    result, record, payloads, ledgers, _, envelope = _run(tmp_path, monkeypatch, failure='receipt_transport_late')
    assert payloads[0]['published'] == 1
    assert ledgers[0][-1]['owned_work_closed_monotonic'] <= envelope.worker_return
    assert result is None and not record['accepted'] and record['outcome'] == 'DEADLINE'
    assert record['parent_work_deadline_observation']['observed_monotonic'] >= envelope.worker_return
    assert 'cleanup_interrupt' in record
    assert record['wall_s']+100. == envelope.attempt_return
    json.dumps(record, allow_nan=False)


@pytest.mark.parametrize('failure', ['oversized', 'partial', 'changed'])
def test_staged_output_must_be_complete_bounded_and_stable_after_owned_close(tmp_path, monkeypatch, failure):
    path = tmp_path/'staged.json'
    path.write_text('{"published":1}')
    limit = 1024
    if failure == 'oversized': limit = 3
    elif failure == 'partial': path.write_text('{"published":')
    else:
        fstat = attempts.os.fstat
        calls = []
        def changed(fd):
            record = fstat(fd); calls.append(1)
            return SimpleNamespace(st_dev=record.st_dev, st_ino=record.st_ino,
                st_size=record.st_size, st_mode=record.st_mode,
                st_mtime_ns=record.st_mtime_ns+int(len(calls) > 1))
        monkeypatch.setattr(attempts.os, 'fstat', changed)
    with pytest.raises(ValueError):
        attempts._read_staged_output(path, limit)


@pytest.mark.parametrize('kind', ['fifo', 'symlink', 'directory'])
def test_staged_output_refuses_nonregular_or_redirected_path_without_blocking(tmp_path, monkeypatch, kind):
    path = tmp_path/'staged.json'
    if kind == 'fifo': attempts.os.mkfifo(path)
    elif kind == 'symlink':
        target = tmp_path/'other.json'
        target.write_text('{"published":1}')
        path.symlink_to(target)
    else: path.mkdir()
    # A regression to Path.open must fail the test instead of hanging on a FIFO.
    def unsafe_open(*args, **kwargs):
        raise AssertionError('regular-file admission must precede any buffered read')
    monkeypatch.setattr(Path, 'open', unsafe_open)
    raw_open = attempts.os.open
    def guarded_open(filename, flags, *args, **kwargs):
        assert flags & attempts.os.O_NONBLOCK
        assert flags & attempts.os.O_NOFOLLOW
        return raw_open(filename, flags, *args, **kwargs)
    monkeypatch.setattr(attempts.os, 'open', guarded_open)
    with pytest.raises((OSError, ValueError)):
        attempts._read_staged_output(path, 1024)


def test_deadline_kill_preserves_previously_checked_checkpoint(tmp_path,monkeypatch):
    result,record,*_= _run(tmp_path,monkeypatch,failure='killed')
    assert result is not None and record['accepted']
    assert record['checkpoint_recovery']['validated']
    assert result['published']==1 and result['answers'][0]['lo']=='1/3'
