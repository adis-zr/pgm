"""Optional timing evidence never enters the inference authorization boundary."""
import json
import os
from pathlib import Path
import subprocess
import sys

from pgm.runtime import observations as O


def test_disabled_observer_reads_no_clocks_or_resources(monkeypatch):
    monkeypatch.setattr(O, 'DIRECTORY', None)
    monkeypatch.setattr(O, 'snapshot', lambda: (_ for _ in ()).throw(AssertionError('read')))
    O.emit('disabled')


def test_observation_does_not_read_authoritative_deadline_clock(tmp_path, monkeypatch):
    monkeypatch.setattr(O, 'DIRECTORY', str(tmp_path))
    monkeypatch.setattr(O.time, 'monotonic', lambda: (_ for _ in ()).throw(AssertionError('deadline clock')))
    O.emit('sample', phase='output')
    row = json.loads((tmp_path / ('%d.jsonl' % os.getpid())).read_text())
    assert row['event'] == 'sample' and row['fields'] == {'phase': 'output'}
    assert row['process_cpu_s'] >= 0
    assert 'scheduler' in row and 'children' in row


def test_failed_trace_write_is_not_a_refusal(tmp_path, monkeypatch):
    target = tmp_path / 'ordinary-file'; target.write_text('not a directory')
    monkeypatch.setattr(O, 'DIRECTORY', str(target))
    O.emit('cannot-write')
    assert target.read_text() == 'not a directory'


def test_absent_scheduler_data_is_explicit(tmp_path, monkeypatch):
    import builtins
    real = builtins.open
    def opening(path, *args, **kw):
        if path == '/proc/self/schedstat': raise OSError('not supported')
        return real(path, *args, **kw)
    monkeypatch.setattr(builtins, 'open', opening)
    assert O.snapshot()['scheduler'] is None


def test_exit_and_receipt_observations_are_outside_completion_authority(tmp_path):
    source = Path(__file__).resolve().parents[1] / 'src'
    env = dict(os.environ, PYTHONPATH=str(source), PGM_RUNTIME_TRACE_DIR=str(tmp_path/'trace'))
    env.pop('GBIDI_OWNER_DIR', None); env.pop('GBIDI_PARENT_JID', None)
    ledger = tmp_path/'ledger.jsonl'
    subprocess.run([sys.executable, '-m', 'pgm.supervision', '--ledger', str(ledger),
        '--scope', 'control', '--job', 'exit', '--interval', '.005', '--timeout', '3', '--',
        sys.executable, '-c', "from pgm.runtime import observations as o; import time; "
        "o.emit('child.ready'); time.sleep(.03); o.emit('child.return')"],
        env=env, check=True, capture_output=True)
    rows = [json.loads(line) for p in (tmp_path/'trace').glob('*.jsonl') for line in p.read_text().splitlines()]
    exited = next(r for r in rows if r['event'] == 'supervisor.exit_observed')
    closed = next(r for r in rows if r['event'] == 'supervisor.cleanup.end')
    durable = next(r for r in rows if r['event'] == 'supervisor.journal.end' and r['fields']['kind'] == 'RECEIPT')
    atexit = next(r for r in rows if r['event'] == 'process.atexit' and r['pid'] == exited['fields']['child_pid'])
    assert atexit['perf_counter_s'] <= exited['perf_counter_s'] <= closed['perf_counter_s'] <= durable['perf_counter_s']
    receipt = json.loads(ledger.read_text().splitlines()[-1])
    assert receipt['natural_completion'] and receipt['group_empty_at_receipt']
    # The completion protocol retains its own independently sampled timestamp.
    assert 'perf_counter_s' not in receipt and 'scheduler' not in receipt
