"""Strict binary64 sampler for the signed, joint-field response.

The only setup command is pgm.build. Requests recheck the packaged source
and host build, and reconstruct all model-specific arrays from exact inputs.
"""
from __future__ import annotations

import ctypes as ct
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import numpy as np

from ...runtime.resources import native_cache_dir, writable_home

COEF = 1 << 22
Q = 1 << 30
SOURCE = Path(__file__).with_name("native.cpp")
ABI = 1
FLAGS = ["-std=c++17", "-O3", "-ffp-model=strict", "-ffp-contract=off",
         "-fno-fast-math", "-fno-unsafe-math-optimizations", "-fno-reciprocal-math",
         "-fno-associative-math", "-fPIC", "-dynamiclib" if sys.platform == "darwin" else "-shared"]


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _paths():
    source = {"linux": "getrandom(GRND_NONBLOCK)", "darwin": "getentropy"}.get(sys.platform)
    _require(source is not None, "field_entropy_platform")
    spec = dict(source_sha256=_sha(SOURCE), platform=sys.platform, machine=platform.machine(),
                byte_order=sys.byteorder, abi=ABI, flags=FLAGS, compiler=os.environ.get("CXX", "clang++"),
                random_source=source, independent_uniform_bits_assumed=True, uses_request_seed=False)
    key = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:24]
    stem = Path(native_cache_dir(SOURCE.parent)) / ("joint_fields_" + key)
    binary = stem.with_suffix(".dylib" if sys.platform == "darwin" else ".so")
    return spec, binary, stem.with_suffix(".json")


def _checked_record(spec, binary, record):
    metadata = json.loads(record.read_text())
    _require(isinstance(metadata, dict) and all(metadata.get(k) == v for k, v in spec.items())
             and metadata.get("binary_sha256") == _sha(binary)
             and metadata.get("library") == binary.name, "field_native_build_identity")
    return metadata


def build():
    """Prepare a host kernel outside inference, recording its strict build."""
    start = time.monotonic()
    spec, binary, record = _paths()
    compiler = spec["compiler"]
    version = subprocess.check_output([compiler, "--version"], text=True, timeout=30).splitlines()[0]
    _require("clang" in version.lower(), "fields require Clang")
    spec["compiler_version"] = version
    try:
        return _checked_record(spec, binary, record)
    except (ValueError, OSError):
        pass
    with TemporaryDirectory(dir=writable_home(SOURCE.parent)) as tmp:
        lib = Path(tmp) / binary.name
        receipt = Path(tmp) / record.name
        subprocess.run([compiler, *FLAGS, str(SOURCE), "-o", str(lib)], check=True, timeout=300)
        metadata = dict(spec, library=binary.name, binary_sha256=_sha(lib),
                        build_wall_s=time.monotonic() - start)
        receipt.write_text(json.dumps(metadata, indent=2) + "\n")
        lib.replace(binary)
        receipt.replace(record)
    return _checked_record(spec, binary, record)


def _library():
    try:
        spec, binary, record = _paths()
        metadata = _checked_record(spec, binary, record)
        lib = ct.CDLL(str(binary))
        V, I = ct.c_void_p, ct.c_int
        lib.pgm_field_abi.argtypes = []
        _require(lib.pgm_field_abi() == ABI, "field_native_abi")
        lib.pgm_field_create.argtypes = [I, I] + [V] * 5
        lib.pgm_field_create.restype = V
        lib.pgm_field_run.argtypes = [V, I, I, I]
        lib.pgm_field_sums.argtypes = [V, V]
        lib.pgm_field_words.argtypes = [V]
        lib.pgm_field_words.restype = ct.c_uint64
        lib.pgm_field_delete.argtypes = [V]
        lib.pgm_field_delete.restype = None
    except (OSError, AttributeError, ValueError) as exc:
        raise ValueError("field_native_unavailable: run python -m pgm.build") from exc
    return lib, metadata


def _targets(free, sites):
    index = {v: i for i, v in enumerate(free)}
    _require(1 <= len(sites) <= len(free) <= 128 and len(index) == len(free)
             and len(set(sites)) == len(sites) and set(sites) <= index.keys(), "field_sites")
    return index, np.asarray([index[v] for v in sites], dtype=np.int32)


def _support(c):
    # Check signed entries before computing absolute values or int32 ranges.
    _require(c.dtype == np.int32 and c.min() >= -COEF and c.max() <= COEF
             and np.abs(c).max(axis=-1).sum(axis=-1).max() <= 24*COEF, "coefficient_range")
    h = np.ptp(c, axis=-1).sum(axis=-1)
    _require(h.max() <= 32*COEF, "control_support")
    return h


def arrays(cards, free, tabs, sites, *, deadline=float("inf")):
    """Folded rational tables -> oriented weights, dyadic slopes and start bound.

    The softmax expansion proposes *fixed* functions of neighbor labels.
    Rounding those functions cannot affect the zero conditional-mean identity.
    """
    index, _ = _targets(free, sites)
    _require(all(x == 4 for x in cards) and all(0 <= v < len(cards) for v in free),
             "four_state_limit")
    n = len(free)
    u = np.ones((n, 4))
    pairs = np.ones((n, n, 4, 4))
    B = 2*n
    for scope, table in tabs.items():
        if time.monotonic() >= deadline:
            raise TimeoutError("field factor normalization")
        _require(len(scope) in (1, 2) and all(v in index for v in scope)
                 and (len(scope) == 1 or scope[0] < scope[1])
                 and table.shape == (4,) * len(scope), "field_table_shape")
        # Divide exactly, then round each entry once. At most 128 factors
        # contribute to any product, so even the worst product stays normal.
        high = max(table.flat)
        _require(high > 0 and min(table.flat) * 16 >= high, "factor_dynamic_range")
        ratio = Fraction(high, table.flat[0])
        a, b = ratio.as_integer_ratio()
        power = a.bit_length() - b.bit_length()
        B += power + int(a > (b << power))
        normalized = np.array([float(Fraction(x, high)) for x in table.flat]).reshape(table.shape)
        i = index[scope[0]]
        if len(scope) == 1:
            u[i] = normalized
        else:
            j = index[scope[1]]
            pairs[i, j] = normalized.T
            pairs[j, i] = normalized
    c = np.empty((len(sites), 4, n, 4), dtype=np.int32)
    for r, site in enumerate(sites):
        if time.monotonic() >= deadline:
            raise TimeoutError("field coefficient construction")
        i = index[site]
        logs = np.log(pairs[i].transpose(0, 2, 1))
        mean = logs.mean(axis=2)
        anchor = np.log(u[i]) + mean.sum(axis=0)
        p = np.exp(anchor - anchor.max())
        p /= p.sum()
        diff = logs - mean[:, :, None]
        slope = (diff - (diff*p[None, :, None]).sum(axis=1)[:, None, :])*p[None, :, None]
        ticks = np.rint(COEF*slope.transpose(1, 0, 2))
        _require(np.abs(ticks).max() <= COEF, "coefficient_range")
        c[r] = ticks
    return u, pairs, c, _support(c), B


class Chain:
    """A single OS-entropy trajectory. A failed batch poisons the handle."""

    def __init__(self, u, pairs, c, h, sites, free):
        _, ids = _targets(free, sites)
        n, k = len(free), len(sites)
        _require(u.shape == (n, 4) and pairs.shape == (n, n, 4, 4)
                 and c.shape == (k, 4, n, 4) and h.shape == (k, 4)
                 and np.array_equal(_support(c), h), "field_support_or_shape")
        for a in (u, pairs):
            _require(a.dtype == np.float64 and a.flags.c_contiguous and a.flags.aligned
                     and a.min() >= 1/16 and a.max() <= 1, "field_weights")
        self.refs = [u, pairs, np.ascontiguousarray(c/COEF), np.ascontiguousarray(h/COEF), ids]
        self.stats = np.empty((k, 4, 2), dtype=np.uint64)
        self.lib, self.metadata = _library()
        self.handle = self.lib.pgm_field_create(n, k, *(x.ctypes.data for x in self.refs))
        _require(self.handle, "field_native_setup_or_rounding_mode")

    def run(self, steps, observe, rep=1):
        _require(self.handle and type(steps) is int and type(rep) is int
                 and 0 < rep <= 128 and 0 < steps*rep <= 131072
                 and type(observe) is bool, "field_batch_layout")
        code = self.lib.pgm_field_run(self.handle, steps, observe, rep)
        if code:
            raise ValueError({1: "field_rounding_or_failed_batch", 2: "field_entropy_failure",
                              3: "ambiguous_field_transition", 4: "field_denominator_refusal",
                              5: "field_site_rejection_limit", 6: "field_observation_limit"}
                             .get(code, "field_native_failure"))

    def sums(self):
        _require(self.handle and self.lib.pgm_field_sums(self.handle, self.stats.ctypes.data) == 0,
                 "invalid_field_statistics")
        return self.stats.copy()

    def words_used(self):
        _require(self.handle, "closed_field_chain")
        return self.lib.pgm_field_words(self.handle)

    def close(self):
        if self.handle:
            self.lib.pgm_field_delete(self.handle)
            self.handle = None
