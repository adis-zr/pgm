#!/usr/bin/env python3
"""Non-publishing, fixed-work diagnostics for the round-7 regression review.

Run this harness separately with each immutable checkout on PYTHONPATH.  It
wraps existing Python methods in that process only; it never rewrites source,
changes the sampler/certificate arithmetic, or fabricates a clock.  Its rows
are diagnostic snapshots, never public inference answers or benchmark times.
An external supervisor must enforce the declared wall/memory contract.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

import numpy as np


VERSION = "fixed-work-regression7/1"
CERTIFICATE_FIELDS = (
    "K", "alpha", "log_term", "eps_num", "eps", "schedule", "t", "lam_max",
    "SA", "SB", "SXX", "SXXf", "SXXff", "A", "B", "Lam", "Psi", "P", "Q",
    "Qabs", "R",
)
THREAD_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
              "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS", "PYTHONHASHSEED")


class FixedWorkStop(Exception):
    """Diagnostic termination before another batch; never an inference result."""


def file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def array_record(value, *, values=False):
    a = np.asarray(value)
    if a.dtype.hasobject:
        raise TypeError("object arrays cannot identify binary arithmetic")
    contiguous = np.ascontiguousarray(a)
    record = {"dtype": a.dtype.str, "shape": list(a.shape),
              "sha256": hashlib.sha256(memoryview(contiguous).cast("B")).hexdigest()}
    if values:
        record["values"] = canonical(a.tolist())
    return record


def canonical(value):
    """Typed, order-independent containers; exact fractions and float bits."""
    if value is None or isinstance(value, (str, bool)):
        return value
    if isinstance(value, np.ndarray):
        return {"array": array_record(value)}
    if isinstance(value, np.generic):
        return canonical(value.item())
    if isinstance(value, Fraction):
        return {"fraction": [str(value.numerator), str(value.denominator)]}
    if isinstance(value, int):
        return {"integer": str(value)}
    if isinstance(value, float):
        return {"float": value.hex()}
    if isinstance(value, dict):
        entries = [(canonical(k), canonical(v)) for k, v in value.items()]
        entries.sort(key=lambda item: json.dumps(item[0], sort_keys=True))
        return {"mapping": entries}
    if isinstance(value, (list, tuple)):
        return {"sequence": [canonical(x) for x in value]}
    if isinstance(value, (set, frozenset)):
        entries = [canonical(x) for x in value]
        entries.sort(key=lambda x: json.dumps(x, sort_keys=True))
        return {"set": entries}
    if hasattr(value, "__dict__"):
        return {"class": type(value).__qualname__, "fields": canonical(vars(value))}
    slots = getattr(type(value), "__slots__", ())
    if slots:
        if isinstance(slots, str):
            slots = (slots,)
        return {"class": type(value).__qualname__,
                "fields": canonical({key: getattr(value, key) for key in slots if hasattr(value, key)})}
    raise TypeError("unsupported fingerprint value: " + type(value).__qualname__)


def digest(value):
    return hashlib.sha256(json.dumps(canonical(value), sort_keys=True,
                                    separators=(",", ":")).encode()).hexdigest()


def update_chain(chain, *values):
    # Fixed-width digest framing prevents concatenation ambiguity.
    for value in values:
        chain.update(bytes.fromhex(digest(value)))


@contextmanager
def replacements(changes):
    originals = [(obj, name, getattr(obj, name)) for obj, name, _ in changes]
    try:
        for obj, name, replacement in changes:
            setattr(obj, name, replacement)
        yield
    finally:
        for obj, name, original in reversed(originals):
            setattr(obj, name, original)


def validate_prefixes(prefixes):
    if not prefixes or any(type(n) is not int or n <= 0 for n in prefixes):
        raise ValueError("positive integer work prefixes are required")
    if list(prefixes) != sorted(set(prefixes)):
        raise ValueError("work prefixes must be strictly increasing")


def source_identity(source_root):
    import pgm
    root = Path(source_root).resolve()
    module = Path(pgm.__file__).resolve()
    if not module.is_relative_to(root / "src" / "pgm"):
        raise ValueError("foreign pgm import: " + str(module))
    head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    return {"root": str(root), "head": head, "pgm_module": str(module)}


def runtime_identity():
    native = {}
    libraries = {}
    python_sources = {}
    for name, module in sorted(sys.modules.items()):
        filename = getattr(module, "__file__", None)
        if not filename or not Path(filename).is_file():
            continue
        if name.startswith("pgm.") and filename.endswith(".py"):
            python_sources[name] = file_sha(filename)
        if name.startswith(("numpy.", "gmpy2")) and filename.endswith((".so", ".dylib", ".pyd")):
            native[name] = file_sha(filename)
    maps = Path("/proc/self/maps")
    if maps.is_file():
        paths = {line.split()[-1] for line in maps.read_text().splitlines() if "/" in line}
        for filename in sorted(paths):
            if Path(filename).is_file() and any(token in filename.lower() for token in
                    ("numpy", "openblas", "libgmp", "libmpfr", "libmpc")):
                libraries[Path(filename).name] = file_sha(filename)
    return {"python": platform.python_version(), "numpy": np.__version__,
            "machine": platform.machine(), "byteorder": sys.byteorder,
            "thread_environment": {key: os.environ.get(key) for key in THREAD_ENV},
            "native_modules": native, "mapped_numerical_libraries": libraries,
            "process_id": os.getpid(), "imported_pgm_sources": python_sources}


def construction_record(local):
    """Called at Certificate construction, before the first sample is drawn."""
    names = ("cards", "S", "pos", "blocks", "blockQ", "sq", "qmap", "qrhos",
             "wid", "logU_capf", "cap_tol", "E_tot", "batch_used", "chunk")
    values = {name: local[name] for name in names}
    mbp = local["mbp"]
    values["sampler"] = {name: getattr(mbp, name) for name in
                         ("prep", "order", "rhoU", "logU_f", "E_U", "splits", "group_record")}
    values["closure"] = local.get("closure")
    # Closure statistics contain elapsed time. Identity is its exact transform.
    if values["closure"] is not None:
        values["closure"] = {k: v for k, v in values["closure"].items() if k != "stats"}
    return {"sha256": digest(values),
            "components": {k: digest(v) for k, v in values.items()},
            "columns": [list(q) for q in local["sq"]],
            "original_query_indices": [local["qmap"][q] for q in local["sq"]],
            "batch_used": local["batch_used"], "shared_chunk": local["chunk"],
            "cap": canonical({"logU_capf": local["logU_capf"], "E_tot": local["E_tot"],
                              "cap_tol": local["cap_tol"]})}


class PACCapture:
    def __init__(self, integrated, prefixes, epsilon):
        validate_prefixes(prefixes)
        self.ig, self.prefixes, self.epsilon = integrated, list(prefixes), epsilon
        self.certificate = None
        self.construction = None
        self.snapshots = []
        self.sticky = set()
        self.sample_chain = hashlib.sha256()
        self.response_chain = hashlib.sha256()
        self.batches = 0
        self.rng_state = None
        self.original_init = integrated.Certificate.__init__
        self.original_sample = integrated.MBFloat.sample_batch
        self.original_update = integrated.Certificate.update_batch
        self.original_zupdate = integrated.ZCertificate.update_batch

    def hooks(self):
        capture = self
        def initialize(certificate, *args, **kwargs):
            capture.original_init(certificate, *args, **kwargs)
            if capture.certificate is not None:
                raise RuntimeError("more than one PAC certificate in direct solve")
            capture.certificate = certificate
            capture.construction = construction_record(sys._getframe(1).f_locals)
            batch = capture.construction["batch_used"]
            if any(n % batch for n in capture.prefixes):
                raise ValueError("prefix not aligned to actual certificate batch size")
        def sample(sampler, rng, batch, pos, **kwargs):
            if capture.certificate.t >= capture.prefixes[-1]:
                raise FixedWorkStop("all fixed prefixes recorded")
            result = capture.original_sample(sampler, rng, batch, pos, **kwargs)
            capture.rng_state = canonical(rng.bit_generator.state)
            update_chain(capture.sample_chain, batch, result, rng.bit_generator.state)
            return result
        def update(certificate, X, f):
            capture.original_update(certificate, X, f)
            update_chain(capture.response_chain, X, f)
            capture.batches += 1
        def update_z(zcertificate, X):
            capture.original_zupdate(zcertificate, X)
            if capture.certificate.t in capture.prefixes:
                if zcertificate.t != capture.certificate.t:
                    raise RuntimeError("weight and response certificates have different prefixes")
                capture.snapshot(capture.certificate, zcertificate)
        return [(self.ig.Certificate, "__init__", initialize),
                (self.ig.MBFloat, "sample_batch", sample),
                (self.ig.Certificate, "update_batch", update),
                (self.ig.ZCertificate, "update_batch", update_z)]

    def snapshot(self, certificate, zcertificate=None):
        # sets() is read-only; a copy makes the diagnostic boundary explicit.
        state = {key: (getattr(certificate, key).copy()
                       if isinstance(getattr(certificate, key), np.ndarray)
                       else getattr(certificate, key)) for key in CERTIFICATE_FIELDS}
        clone = object.__new__(type(certificate))
        clone.__dict__.update(state)
        lo, hi = clone.sets()
        eligible = [j for j, (left, right) in enumerate(zip(lo, hi))
                    if math.isfinite(float(left)) and math.isfinite(float(right))
                    and self.ig.valid_publication(Fraction(float(left)), Fraction(float(right)), self.epsilon)]
        self.sticky.update(eligible)
        fields = {key: (array_record(value, values=True) if isinstance(value, np.ndarray)
                        else canonical(value)) for key, value in state.items()}
        self.snapshots.append({"draws": certificate.t, "batches": self.batches,
            "sample_chain_sha256": self.sample_chain.hexdigest(),
            "response_chain_sha256": self.response_chain.hexdigest(),
            "rng_state": self.rng_state, "certificate_sha256": digest(state),
            "certificate_fields": fields, "sets_sha256": digest((lo, hi)),
            "weight_moment_state": None if zcertificate is None else canonical(vars(zcertificate)),
            "weight_interval": None if zcertificate is None else canonical(zcertificate.interval()),
            "lo": array_record(lo, values=True), "hi": array_record(hi, values=True),
            "eligible_columns": eligible, "sticky_eligible_columns": sorted(self.sticky)})


def run_pac(bound, prefixes, *, seed=1, seconds=55.0, memory_bytes=3072 << 20,
            epsilon=Fraction(1, 200), delta=Fraction(1, 2000000), solve_options=None):
    from pgm.algorithms.block import integrated as ig
    from pgm.backends.base import memory_policy
    validate_prefixes(prefixes)
    capture = PACCapture(ig, prefixes, epsilon)
    options = dict(seed=seed, eps=epsilon, delta=delta, schedule="targeted", route="auto",
                   proposal="mb", table_cap=1 << 18, enum_cap=1 << 16,
                   mb_cap=1 << 24, batch=1024, crosscheck=True)
    options.update(solve_options or {})
    if any(k in options for k in ("model", "binding", "check_s", "compute_deadline", "return_deadline")):
        raise ValueError("diagnostic-bound fields may not be overridden")
    memory_names = ("USABLE_BYTES", "CEX_CAP_BYTES", "CONSTRUCTOR_BYTES")
    preserved = [(ig, name, getattr(ig, name)) for name in memory_names if hasattr(ig, name)]
    started = time.monotonic()
    outcome, result = "RETURNED_BEFORE_TARGET", None
    try:
        with replacements(preserved + capture.hooks()):
            memory_policy(ig, memory_bytes)
            hard = started + seconds
            try:
                result = ig.solve(str(bound.path), seconds, **options, check_s=math.inf,
                                  model=bound.model, binding=bound.binding,
                                  compute_deadline=hard, return_deadline=hard)
            except FixedWorkStop:
                outcome = "FIXED_PREFIXES_CAPTURED"
    finally:
        elapsed = time.monotonic() - started
    captured = [s["draws"] for s in capture.snapshots]
    return {"mode": "pac", "diagnostic_only": True, "published": 0,
            "status": outcome, "comparable_prefixes": captured,
            "requested_prefixes": list(prefixes), "all_prefixes_captured": captured == list(prefixes),
            "configuration": canonical({**options, "seconds": seconds, "memory_bytes": memory_bytes,
                                         "check_s": math.inf}),
            "construction": capture.construction, "snapshots": capture.snapshots,
            "elapsed_instrumented_s": elapsed,
            "early_result": None if result is None else {"outcome": result.get("outcome"),
                                                         "published_suppressed": result.get("published", 0),
                                                         "mechanism": result.get("mechanism", {})}}


def run_conditional(bound, prefixes, *, seconds=9.0, memory_bytes=3072 << 20,
                    epsilon=Fraction(1, 200)):
    from pgm.algorithms.structural import conditional_bounds as cb
    validate_prefixes(prefixes)
    original_poll = cb._Budget.poll
    started = time.monotonic()
    hard = started + seconds
    snapshots = []
    for limit in prefixes:
        def poll(budget):
            original_poll(budget)
            if budget.operations >= limit:
                raise cb.Refused("DIAGNOSTIC_WORK_LIMIT", "fixed rational-operation prefix")
        with replacements([(cb._Budget, "poll", poll)]):
            result = cb.solve(bound.model, deadline=hard, memory_bytes=memory_bytes, epsilon=epsilon)
        exact = {"bounds": result["bounds"], "positive_mass_witness": result["positive_mass_witness"]}
        snapshots.append({"work_limit": limit, "status": result["status"],
                          "operations": result["stats"]["rational_operations"],
                          "stats": result["stats"], "bounds": canonical(exact),
                          "bounds_sha256": digest(exact),
                          "cutoff_reached": result["status"] == "DIAGNOSTIC_WORK_LIMIT"})
    return {"mode": "conditional", "diagnostic_only": True, "published": 0,
            "requested_prefixes": list(prefixes), "snapshots": snapshots,
            "configuration": canonical({"seconds": seconds, "memory_bytes": memory_bytes, "epsilon": epsilon}),
            "elapsed_instrumented_s": time.monotonic() - started}


def run_closure(bound, *, seconds=9.0, memory_bytes=3072 << 20):
    from pgm.algorithms.block import support_closure as sc
    started = time.monotonic()
    try:
        result = sc.compile_closure(bound.model, started + seconds, memory_bytes)
        exact = {k: v for k, v in result.items() if k != "stats"}
        stats = {k: v for k, v in result["stats"].items() if k != "seconds"}
        payload = {"status": "COMPLETE_CLOSURE", "closure_sha256": digest(exact),
                   "closure": canonical(exact), "stats": stats}
    except (sc.ClosureRefused, sc.ZeroEvidence) as error:
        payload = {"status": type(error).__name__, "reason": str(error)}
    return {"mode": "closure", "diagnostic_only": True, "published": 0, **payload,
            "configuration": canonical({"seconds": seconds, "memory_bytes": memory_bytes}),
            "elapsed_instrumented_s": time.monotonic() - started}


def compare(left, right):
    """A mismatch in setup/work is INCOMPARABLE, never evidence of parity."""
    reasons = []
    for key in ("mode", "binding", "configuration", "requested_prefixes"):
        if left.get(key) != right.get(key):
            reasons.append(key)
    for key in ("python", "numpy", "machine", "byteorder", "thread_environment", "native_modules", "mapped_numerical_libraries"):
        if left.get("runtime", {}).get(key) != right.get("runtime", {}).get(key):
            reasons.append("runtime." + key)
    if left["mode"] == "pac":
        for side, record in (("left", left), ("right", right)):
            if not record.get("all_prefixes_captured"):
                reasons.append(side + ".incomplete_prefixes")
        if left.get("construction") != right.get("construction"):
            reasons.append("construction/cap/column_order")
    elif left["mode"] == "conditional":
        for side, record in (("left", left), ("right", right)):
            for snap in record["snapshots"]:
                if snap["status"] not in ("DIAGNOSTIC_WORK_LIMIT", "BOUNDS"):
                    reasons.append(side + ".refusal")
        if [(s["operations"], s["status"]) for s in left["snapshots"]] != [(s["operations"], s["status"]) for s in right["snapshots"]]:
            reasons.append("conditional_work")
    elif left["mode"] == "closure":
        if left.get("status") != "COMPLETE_CLOSURE" or right.get("status") != "COMPLETE_CLOSURE":
            reasons.append("incomplete_closure")
    if reasons:
        return {"status": "INCOMPARABLE", "reasons": reasons, "diagnostic_only": True}
    key = "closure_sha256" if left["mode"] == "closure" else "snapshots"
    if left["mode"] == "conditional":
        # Poll/work statistics and wall time remain diagnostics; the tested
        # mathematical result is the exact committed box at the same work.
        project = lambda record: [(s["work_limit"], s["operations"], s["status"],
                                   s["bounds_sha256"]) for s in record["snapshots"]]
        same = project(left) == project(right)
    else:
        same = left[key] == right[key]
    return {"status": "IDENTICAL" if same else "DIFFERENT", "compared": key,
            "diagnostic_only": True, "performance_claim": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("pac", "conditional", "closure", "compare"))
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--prefixes", type=int, nargs="+")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--seconds", type=float)
    parser.add_argument("--memory-bytes", type=int, default=3072 << 20)
    parser.add_argument("--epsilon", default="1/200")
    parser.add_argument("--delta", default="1/2000000")
    parser.add_argument("--left", type=Path)
    parser.add_argument("--right", type=Path)
    args = parser.parse_args(argv)
    started = time.monotonic()
    if args.mode == "compare":
        if not args.left or not args.right:
            parser.error("compare requires --left and --right")
        result = compare(json.loads(args.left.read_text()), json.loads(args.right.read_text()))
    else:
        if not args.source_root or not args.model:
            parser.error("diagnostics require --source-root and --model")
        if args.seconds is not None and (not math.isfinite(args.seconds) or args.seconds <= 0):
            parser.error("seconds must be finite and positive")
        identity = source_identity(args.source_root)
        from pgm.model.uai import load_bound
        bound = load_bound(args.model, memory_bytes=args.memory_bytes)
        common = {"seconds": args.seconds or (55.0 if args.mode == "pac" else 9.0),
                  "memory_bytes": args.memory_bytes}
        if args.mode == "pac":
            if not args.prefixes:
                parser.error("PAC requires frozen --prefixes")
            result = run_pac(bound, args.prefixes, seed=args.seed, epsilon=Fraction(args.epsilon),
                             delta=Fraction(args.delta), **common)
        elif args.mode == "conditional":
            result = run_conditional(bound, args.prefixes or [20000, 50000], epsilon=Fraction(args.epsilon), **common)
        else:
            result = run_closure(bound, **common)
        result.update(binding=bound.binding, original_inventory_sha256=digest(bound.all_inventory),
                      evidence=canonical(bound.evidence), source=identity, runtime=runtime_identity())
    result.update(harness_version=VERSION, harness_sha256=file_sha(__file__),
                  total_instrumented_wall_s=time.monotonic()-started,
                  warning="DIAGNOSTIC ONLY: no public result, no equal-time performance claim; external supervision required")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    return 2 if result.get("status") in ("INCOMPARABLE", "DIFFERENT") else 0


if __name__ == "__main__":
    raise SystemExit(main())
