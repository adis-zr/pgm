"""Diagnostic-only durable observations of the unchanged block PAC certificate.

Install in a dedicated worker before calling its normal entry point. This module
does not change a proposal, draw, certificate update, certificate inversion,
publication decision or deadline. Its I/O costs do consume the worker allowance;
instrumented timings are therefore diagnostics, never benchmark replacements.
No inference code imports this module unless the diagnostic launcher asks it to.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import os
from pathlib import Path
import time

import numpy as np


def _payload(cert):
    """All certificate state, copied by np.savez only at declared checkpoints."""
    result = {name: np.asarray(value) for name, value in sorted(vars(cert).items())}
    if any(value.dtype.hasobject for value in result.values()):
        raise TypeError("diagnostic certificate state contains an object array")
    return result


def _hash_arrays(arrays):
    h = hashlib.sha256()
    for name, value in sorted(arrays.items()):
        value = np.asarray(value)
        h.update(name.encode("utf8") + b"\0")
        h.update(value.dtype.str.encode("ascii") + b"\0")
        h.update(json.dumps(value.shape).encode("ascii") + b"\0")
        h.update(value.tobytes(order="C"))
    return h.hexdigest()


def _solve_context(solve_code):
    frame = inspect.currentframe()
    try:
        frame = frame.f_back
        for _ in range(16):
            if frame is None:
                break
            if frame.f_code is solve_code:
                loc = frame.f_locals
                out = loc.get("out", {})
                now = time.monotonic()
                # Copy only small diagnostics, never proposals or response arrays.
                return {
                    "solve_elapsed_s": now - loc["t_start"],
                    "solve_remaining_s": loc["deadline"] - now,
                    "construction_remaining_s": loc.get("cdead", now) - now,
                    "seed": loc.get("seed"),
                    "requested_budget_s": loc.get("budget"),
                    "epsilon": str(loc.get("eps")),
                    "delta": str(loc.get("delta")),
                    "phases_s": dict(loc.get("ph", {})),
                    "mechanism": out.get("mechanism", {}),
                    "completed_draws_before_check": loc.get("draws"),
                    "zero_draws": loc.get("zero_draws"),
                    "published_before_check": len(loc.get("pub", {})),
                    "stream_s": loc.get("t_loop"),
                    "certificate_s_before_check": loc.get("t_cert"),
                    "positive_mass_witness": bool(loc.get("witness", False)),
                }
            frame = frame.f_back
    finally:
        del frame
    return None


class Observation:
    def __init__(self, path, integrated, snapshot_every):
        self.path = Path(path)
        self.path.mkdir(parents=True, exist_ok=True)
        self.events = (self.path / "events.jsonl").open("x", buffering=1)
        self.integrated = integrated
        self.snapshot_every = snapshot_every
        self.original_update = integrated.Certificate.update_batch
        self.original_sets = integrated.Certificate.sets
        self.solve_code = integrated.solve.__code__
        self.installed_wall = time.monotonic()
        self.installed_cpu = time.process_time()
        self.observer_s = 0.0
        self.natural_sets_calls = 0
        self.snapshot_calls = 0
        self.last_bucket = {}
        self.closed = False
        self._log({"event": "installed", "snapshot_every_draws": snapshot_every,
                   "pid": os.getpid(), "schema": "BN13_OBSERVER_V1",
                   "meaning": "diagnostic only; no published rows or new certificate evaluations"})

    def _log(self, record):
        write_started = time.perf_counter()
        record = dict(record, observer_elapsed_s=time.monotonic() - self.installed_wall,
                      process_cpu_since_install_s=time.process_time() - self.installed_cpu,
                      monotonic_s=time.monotonic(), process_cpu_s=time.process_time(),
                      overhead_accounting="snapshot/sets observation and earlier log writes; excludes this log write and per-batch wrapper branch")
        self.events.write(json.dumps(record, sort_keys=True, default=str, allow_nan=False) + "\n")
        self.events.flush()
        self.observer_s += time.perf_counter() - write_started

    def snapshot(self, cert):
        started = time.perf_counter()
        values = _payload(cert)
        state_hash = _hash_arrays(values)
        name = "certificate_%012d.npz" % cert.t
        target = self.path / name
        temp = self.path / (name + ".tmp")
        if target.exists():
            raise FileExistsError("duplicate diagnostic checkpoint: " + str(target))
        with temp.open("xb") as stream:
            np.savez(stream, **values)
            stream.flush()
        os.replace(temp, target)
        self.snapshot_calls += 1
        elapsed = time.perf_counter() - started
        self.observer_s += elapsed
        self._log({"event": "state_checkpoint", "draws": int(cert.t),
                   "file": name, "state_sha256": state_hash,
                   "snapshot_s": elapsed, "observer_measured_s": self.observer_s,
                   "snapshot_calls": self.snapshot_calls})

    def uninstall(self):
        if self.closed:
            return
        self.integrated.Certificate.update_batch = self.original_update
        self.integrated.Certificate.sets = self.original_sets
        self._log({"event": "uninstalled", "natural_sets_calls": self.natural_sets_calls,
                   "snapshot_calls": self.snapshot_calls, "observer_measured_s": self.observer_s})
        self.events.close()
        self.closed = True


def install(path):
    """Install once per diagnostic worker; return a handle with uninstall().

    PGM_BN13_SNAPSHOT_EVERY defaults to 16384. Set it to 0 to disable binary
    checkpoints while retaining observations of natural certificate inversions.
    A fresh output directory/events file is required; prior evidence is never
    overwritten. I/O failures are surfaced rather than silently losing evidence.
    """
    from pgm.algorithms.block import integrated

    every = int(os.environ.get("PGM_BN13_SNAPSHOT_EVERY", "16384"))
    if every < 0:
        raise ValueError("PGM_BN13_SNAPSHOT_EVERY must be nonnegative")
    observer = Observation(path, integrated, every)

    def update(cert, X, f):
        result = observer.original_update(cert, X, f)
        if every:
            bucket = cert.t // every
            key = id(cert)
            if bucket > observer.last_bucket.get(key, 0):
                observer.last_bucket[key] = bucket
                observer.snapshot(cert)
        return result

    def sets(cert):
        started = time.perf_counter()
        result = observer.original_sets(cert)
        inversion_s = time.perf_counter() - started
        observed_started = time.perf_counter()
        observer.natural_sets_calls += 1
        lo, hi = result
        widths = hi - lo
        finite = np.isfinite(widths)
        width_eligible = finite & (widths <= 2 * cert.eps)
        context = _solve_context(observer.solve_code)
        record = {"event": "natural_sets", "draws": int(cert.t), "K": int(cert.K),
                  "natural_sets_calls": observer.natural_sets_calls,
                  "original_inversion_s": inversion_s,
                  "lo_hi_sha256": _hash_arrays({"lo": lo, "hi": hi}),
                  "state_sha256": _hash_arrays(_payload(cert)),
                  "finite_widths": int(finite.sum()),
                  "width_eligible_count_DIAGNOSTIC": int(width_eligible.sum()),
                  "max_finite_width": float(widths[finite].max()) if finite.any() else None,
                  "median_finite_width": float(np.median(widths[finite])) if finite.any() else None,
                  "sum_weights": float(cert.SB),
                  "mean_weight": float(cert.SB / max(1, cert.t)),
                  "context": context,
                  "publication_claim": False}
        observer.observer_s += time.perf_counter() - observed_started
        record["observer_measured_s"] = observer.observer_s
        observer._log(record)
        return result

    integrated.Certificate.update_batch = update
    integrated.Certificate.sets = sets
    return observer
