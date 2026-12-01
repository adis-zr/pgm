"""The supervisor produces a conservative owned-closure observation, not an exit guess."""
from copy import deepcopy
from types import SimpleNamespace
import os
import signal
import sys

import pytest

from pgm.runtime import supervise as S


@pytest.mark.parametrize('failure', [None, 'nonzero', 'survivor', 'late_observation', 'timeout'])
def test_supervisor_attests_only_natural_owned_empty_completion(tmp_path, monkeypatch, failure):
    clock = [100.]; records = []; group_checks = []; kills = []; primary_signals = []
    leader = 123456789
    class Child:
        pid = leader
        returncode = None
        def __init__(self, *args, **kwargs):
            assert kwargs['start_new_session'] is True
        def poll(self):
            if self.returncode is None:
                clock[0] = max(clock[0], 100.2)
                if failure == 'timeout': return None
                self.returncode = 7 if failure == 'nonzero' else 0
            return self.returncode
        def wait(self, *args, **kwargs):
            if failure == 'timeout': self.returncode = -signal.SIGKILL
            return self.poll()

    def process(pid=None):
        return SimpleNamespace(create_time=lambda: 2000. if pid == leader else 1000.,
                               memory_info=lambda: SimpleNamespace(rss=0),
                               children=lambda **kwargs: [], is_running=lambda: True)

    def members(pgid, exclude_pid=None):
        assert pgid == leader
        group_checks.append(pgid)
        clock[0] = max(clock[0], 101.01 if failure == 'late_observation' else 100.4)
        return [leader+1] if failure == 'survivor' and len(group_checks) == 1 else []

    append = S.append
    def record(path, value):
        records.append(deepcopy(value))
        append(path, value)

    monkeypatch.delenv('GBIDI_OWNER_DIR', raising=False)
    monkeypatch.delenv('GBIDI_PARENT_JID', raising=False)
    monkeypatch.setattr(sys, 'argv', ['supervise', '--ledger', str(tmp_path/'ledger.jsonl'),
        '--scope', 'public-api', '--job', '0-structural', '--deadline-monotonic', '101',
        '--timeout', '1', '--mem-gib', '.25', '--attempt-nonce', 'a'*32, '--', 'fake-worker'])
    monkeypatch.setattr(S.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(S.time, 'sleep', lambda seconds: clock.__setitem__(0, clock[0]+seconds))
    monkeypatch.setattr(S.signal, 'signal', lambda *a: None)
    monkeypatch.setattr(S.subprocess, 'Popen', Child)
    monkeypatch.setattr(S.psutil, 'Process', process)
    monkeypatch.setattr(S, 'group_members', members)
    monkeypatch.setattr(S, 'describe_members', lambda pids, **kwargs: [dict(pid=p) for p in pids])
    monkeypatch.setattr(S, 'kill_group_and_wait', lambda pgid: kills.append(pgid) or [])
    def primary_signal(*args):
        assert failure == 'timeout'
        primary_signals.append(args)
    monkeypatch.setattr(S.os, 'killpg', primary_signal)
    monkeypatch.setattr(S, 'append', record)
    with pytest.raises(SystemExit) as exit_:
        S.main()
    start = next(r for r in records if r.get('kind') == 'START')
    spawn = next(r for r in records if r.get('kind') == 'SPAWNED')
    receipt = next(r for r in records if r.get('kind') == 'RECEIPT')
    assert len(group_checks) >= 2
    for rec in (start, spawn, receipt):
        assert rec['attempt_nonce'] == 'a'*32
        assert rec['start_monotonic'] == 100.
        assert rec['supervisor_pid'] == os.getpid() and rec['supervisor_create_time'] == 1000.
    assert spawn['leader_create_time'] == receipt['leader_create_time'] == 2000.
    if failure in ('nonzero', 'survivor', 'timeout'):
        assert exit_.value.code == 1 and receipt['natural_completion'] is False
        assert receipt['owned_work_closed_monotonic'] is None
    else:
        assert exit_.value.code == 0 and receipt['natural_completion'] is True
        assert receipt['owned_work_closed_monotonic'] == clock[0]
        assert (receipt['owned_work_closed_monotonic'] > 101.) is (failure == 'late_observation')
        assert receipt['signals_sent'] == 0
    assert kills == ([leader] if failure == 'survivor' else [])
    assert primary_signals == ([(leader, signal.SIGKILL)] if failure == 'timeout' else [])
    if failure == 'timeout':
        assert receipt['outcome'] == 'TIMEOUT_KILL' and receipt['signals_sent'] > 0
        assert clock[0] >= 101.
