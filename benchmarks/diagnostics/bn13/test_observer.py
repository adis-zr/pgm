"""Tiny deterministic observer qualification. No model inference is executed."""
from pathlib import Path
import importlib.util
import json

import numpy as np

from pgm.algorithms.block import integrated


spec = importlib.util.spec_from_file_location("bn13_observer", Path(__file__).with_name("observer.py"))
observer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(observer)


def test_observer_preserves_every_state_and_sets_without_extra_inversions(tmp_path, monkeypatch):
    original_sets = integrated.Certificate.sets
    calls = []

    def counted(cert):
        calls.append(cert.t)
        return original_sets(cert)

    monkeypatch.setattr(integrated.Certificate, "sets", counted)
    monkeypatch.setenv("PGM_BN13_SNAPSHOT_EVERY", "8")
    # Deterministic input arrays; no pseudorandom generator is used here.
    batches = [(np.array([0.2, 0.8, 0.0, 0.6]),
                np.array([[0., 1., .5], [1., 0., .2], [.3, .7, 1.], [.1, .9, 0.]])) for _ in range(5)]
    reference = integrated.Certificate(3, 1e-6 / 3, 1e-10, .005, "targeted")
    states, intervals = [], []
    for X, f in batches:
        reference.update_batch(X, f)
        states.append(observer._hash_arrays(observer._payload(reference)))
        intervals.append(observer._hash_arrays(dict(zip(("lo", "hi"), reference.sets()))))
    assert calls == [4, 8, 12, 16, 20]
    calls.clear()
    handle = observer.install(tmp_path / "observed")
    try:
        actual = integrated.Certificate(3, 1e-6 / 3, 1e-10, .005, "targeted")
        for i, (X, f) in enumerate(batches):
            actual.update_batch(X, f)
            assert observer._hash_arrays(observer._payload(actual)) == states[i]
            result = actual.sets()
            assert observer._hash_arrays(dict(zip(("lo", "hi"), result))) == intervals[i]
        assert calls == [4, 8, 12, 16, 20]
        assert handle.natural_sets_calls == 5 and handle.snapshot_calls == 2
    finally:
        handle.uninstall()
    rows = [json.loads(line) for line in (tmp_path / "observed/events.jsonl").read_text().splitlines()]
    checks = [row for row in rows if row["event"] == "natural_sets"]
    assert [row["state_sha256"] for row in checks] == states
    assert [row["lo_hi_sha256"] for row in checks] == intervals
    assert all(row["publication_claim"] is False and row["context"] is None for row in checks)
    for t, index in [(8, 1), (16, 3)]:
        with np.load(tmp_path / "observed" / ("certificate_%012d.npz" % t), allow_pickle=False) as packet:
            values = {key: packet[key] for key in packet.files}
        assert observer._hash_arrays(values) == states[index]
    assert not list((tmp_path / "observed").glob("*.tmp"))


def test_snapshot_disabled_keeps_natural_sets_only(tmp_path, monkeypatch):
    monkeypatch.setenv("PGM_BN13_SNAPSHOT_EVERY", "0")
    handle = observer.install(tmp_path / "no-binary")
    try:
        cert = integrated.Certificate(2, 1e-6, 1e-10, .005, "targeted")
        cert.update_batch(np.array([.5, .7]), np.array([[0., 1.], [1., 0.]]))
        assert handle.natural_sets_calls == 0
        cert.sets()
        assert handle.natural_sets_calls == 1 and handle.snapshot_calls == 0
    finally:
        handle.uninstall()
    assert not list((tmp_path / "no-binary").glob("*.npz"))


def test_hook_targets_interpreter_module_not_supervised_child(monkeypatch):
    monkeypatch.delenv('PGM_BN13_TRACE', raising=False)
    spec = importlib.util.spec_from_file_location('bn13_hook', Path(__file__).with_name('sitecustomize.py'))
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    assert hook.is_worker(['python', '-m', 'pgm.backends.worker', '--help'])
    assert not hook.is_worker(['python', '-m', 'benchmarks.external.strict_supervisor', '--', 'python', '-m', 'pgm.backends.worker'])
    assert not hook.is_worker(['python', 'strict_supervisor.py', '--', 'python', '-m', 'pgm.backends.worker'])
    assert not hook.is_worker(['python', '-m', 'pgm', '--input', 'model.uai'])
