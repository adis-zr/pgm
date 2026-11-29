#!/usr/bin/env python3
"""Nonpublishing core-import crossover; diagnostic profiling, not a benchmark.

All instrumentation imports precede the designated core import.  The only
cross-checkout substitution is structural/core.py; no source is transformed.
An independent supervisor must enforce the outer deadline and memory ceiling.
"""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager
from fractions import Fraction
import gc
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

import numpy as np


SCHEMA = "core-import-crossover7/1"
CORE_NAME = "pgm.algorithms.structural.core"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_file(name, path):
    spec = importlib.util.spec_from_file_location(name, Path(path).resolve())
    if spec is None or spec.loader is None:
        raise ValueError("module has no file loader")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def install_core(package_root, core_root):
    """Install exactly one selected core before any consumer can retain it."""
    forbidden = (CORE_NAME, "pgm.algorithms.block.integrated", "pgm.algorithms.block.blockres")
    if any(name in sys.modules for name in forbidden):
        raise RuntimeError("core crossover requires a fresh process before core/block imports")
    package_root, core_root = Path(package_root).resolve(), Path(core_root).resolve()
    pgm = importlib.import_module("pgm")
    if not Path(pgm.__file__).resolve().is_relative_to(package_root / "src/pgm"):
        raise RuntimeError("package origin does not match declared package root")
    parent = importlib.import_module("pgm.algorithms.structural")
    if not Path(parent.__file__).resolve().is_relative_to(package_root / "src/pgm"):
        raise RuntimeError("structural package origin differs from package root")
    core_path = core_root / "src/pgm/algorithms/structural/core.py"
    core = load_file(CORE_NAME, core_path)
    parent.core = core
    if Path(core.__file__).resolve() != core_path:
        raise RuntimeError("loaded core origin mismatch")
    return core


class Profiler:
    def __init__(self):
        self.phase = "other"
        self.calls = Counter()
        self.wall_ns = Counter()
        self.cpu_ns = Counter()
        self.alignments = {"X": Counter(), "f": Counter()}
        self.gc_counts = Counter()
        self.gc_wall_ns = Counter()
        self.gc_cpu_ns = Counter()
        self.gc_pending = []

    def gc_event(self, event, info):
        generation = int(info.get("generation", -1))
        if event == "start":
            self.gc_pending.append((self.phase, generation, time.perf_counter_ns(), time.process_time_ns()))
        elif event == "stop" and self.gc_pending:
            phase, original_generation, wall, cpu = self.gc_pending.pop()
            key = phase + ":g" + str(original_generation)
            self.gc_counts[key] += 1
            self.gc_wall_ns[key] += time.perf_counter_ns() - wall
            self.gc_cpu_ns[key] += time.process_time_ns() - cpu

    def alignment(self, label, value):
        address = int(value.__array_interface__["data"][0])
        record = {"mod64": address % 64, "mod4096": address % 4096,
                  "shape": list(value.shape), "strides": list(value.strides),
                  "dtype": value.dtype.str, "c_contiguous": bool(value.flags.c_contiguous)}
        self.alignments[label][json.dumps(record, sort_keys=True, separators=(",", ":"))] += 1

    def invoke(self, phase, function, *args):
        previous = self.phase
        self.phase = phase
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            return function(*args)
        finally:
            elapsed_cpu = time.process_time_ns() - cpu
            elapsed_wall = time.perf_counter_ns() - wall
            self.phase = previous
            self.calls[phase] += 1
            self.cpu_ns[phase] += elapsed_cpu
            self.wall_ns[phase] += elapsed_wall

    @contextmanager
    def hooks(self, integrated, fixed):
        sample = integrated.MBFloat.sample_batch
        update = integrated.Certificate.update_batch
        def sampled(sampler, rng, count, positions):
            return self.invoke("sample_batch", sample, sampler, rng, count, positions)
        def updated(certificate, X, f):
            self.alignment("X", X)
            self.alignment("f", f)
            return self.invoke("certificate_update", update, certificate, X, f)
        callback = self.gc_event
        gc.callbacks.append(callback)
        try:
            with fixed.replacements([(integrated.MBFloat, "sample_batch", sampled),
                                     (integrated.Certificate, "update_batch", updated)]):
                yield
        finally:
            gc.callbacks.remove(callback)

    def result(self):
        return {"calls": dict(self.calls), "wall_ns": dict(self.wall_ns), "cpu_ns": dict(self.cpu_ns),
                "primary_function_cpu_ns": sum(self.cpu_ns.values()),
                "primary_function_wall_ns": sum(self.wall_ns.values()),
                "array_alignment_histograms": {label: [{**json.loads(key), "batches": count}
                    for key, count in sorted(counter.items())] for label, counter in self.alignments.items()},
                "gc_event_counts": dict(self.gc_counts), "gc_wall_ns": dict(self.gc_wall_ns),
                "gc_cpu_ns": dict(self.gc_cpu_ns), "unfinished_gc_events": len(self.gc_pending),
                "timing_scope": "Only original sample_batch and Certificate.update_batch bodies; fixed-work hashing, alignment recording and snapshots excluded. GC during bodies included."}


def tiny_model(folder):
    path = Path(folder) / "tiny.uai"
    path.write_text("MARKOV\n3\n2 2 2\n3\n2 0 1\n2 1 2\n2 0 2\n"
                    "4\n1 2 3 4\n4\n2 3 4 1\n4\n3 1 2 4\n")
    Path(str(path) + ".evid").write_text("0\n")
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-root", type=Path, required=True)
    parser.add_argument("--core-root", type=Path, required=True)
    parser.add_argument("--fixed-harness", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--prefix", type=int, default=262144)
    parser.add_argument("--seconds", type=float, default=35.0)
    parser.add_argument("--tiny-fixture", action="store_true", help="Tiny diagnostic qualification only")
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error("refusing to overwrite a diagnostic result")
    if not args.tiny_fixture and args.model is None:
        parser.error("--model is required outside tiny qualification")
    if args.prefix <= 0 or not np.isfinite(args.seconds) or args.seconds <= 0:
        parser.error("invalid work/deadline bound")
    total_start = time.monotonic()
    # All instrumentation imports, including fixed-work helpers, precede core.
    fixed = load_file("fixed_work_crossover_dependency", args.fixed_harness)
    profiler = Profiler()
    gc_before = {"enabled": gc.isenabled(), "threshold": list(gc.get_threshold()), "count": list(gc.get_count())}
    import_wall, import_cpu = time.perf_counter_ns(), time.process_time_ns()
    core = install_core(args.package_root, args.core_root)
    core_import = {"wall_ns": time.perf_counter_ns()-import_wall, "cpu_ns": time.process_time_ns()-import_cpu}
    from pgm.algorithms.block import integrated
    from pgm.model.uai import load_bound
    import pgm
    if integrated.BR.core is not core:
        raise RuntimeError("blockres retained a different structural core")
    if Path(integrated.__file__).resolve().is_relative_to(args.package_root.resolve() / "src/pgm") is False:
        raise RuntimeError("integrated engine package origin mismatch")
    with tempfile.TemporaryDirectory(prefix="pgm-crossover-tiny-") as temporary:
        model = tiny_model(temporary) if args.tiny_fixture else args.model
        bound = load_bound(model, memory_bytes=3072 << 20)
        solve_options = None
        prefixes = [args.prefix]
        if args.tiny_fixture:
            prefixes = [64, 128]
            solve_options = dict(table_cap=1, enum_cap=1, mb_cap=4, support_closure=False,
                evidence_expansion=False, layered_contraction=False, ancestral_response=False,
                crosscheck=False, force_approx=True, batch=64)
        with profiler.hooks(integrated, fixed):
            result = fixed.run_pac(bound, prefixes, seed=args.seed, seconds=args.seconds,
                epsilon=Fraction(1, 200), delta=Fraction(1, 2000000), memory_bytes=3072 << 20,
                solve_options=solve_options)
    source = fixed.source_identity(args.package_root)
    core_root = args.core_root.resolve()
    core_head = subprocess.check_output(["git", "-C", str(core_root), "rev-parse", "HEAD"], text=True).strip()
    identity = {"package": source, "package_version": pgm.__version__,
                "core_root": str(core_root), "core_commit": core_head,
                "core_origin": str(Path(core.__file__).resolve()), "core_sha256": sha(core.__file__),
                "core_declared_version": getattr(core, "VERSION", None),
                "integrated_origin": str(Path(integrated.__file__).resolve()),
                "integrated_sha256": sha(integrated.__file__), "integrated_version": integrated.VERSION,
                "blockres_core_is_designated": integrated.BR.core is core,
                "mixed_package_and_core": source["head"] != core_head,
                "fixed_harness_sha256": sha(args.fixed_harness), "crossover_harness_sha256": sha(__file__)}
    result.update(schema=SCHEMA, binding=bound.binding, runtime=fixed.runtime_identity(),
                  crossover_identity=identity, profiling=profiler.result(), core_import=core_import,
                  gc_before_core_import=gc_before,
                  gc_after={"enabled": gc.isenabled(), "threshold": list(gc.get_threshold()), "count": list(gc.get_count())},
                  tiny_qualification=args.tiny_fixture, seed=args.seed,
                  total_instrumented_wall_s=time.monotonic()-total_start,
                  warning="DIAGNOSTIC ONLY: mixed imports are not production builds; no gate clearing, equivalence or performance claim")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    return 0 if result["all_prefixes_captured"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
