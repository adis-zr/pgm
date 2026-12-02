"""Lower the planner's fixed sampling operations to an owned native tape.

The log tables are shared references. This adapter selects no order or group.
Sampling uses the existing exp2 truncation, zero-row rule and binary64 error
envelopes. It is a numerical executor, not a second inference method.
"""
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

import numpy as np

from pgm.runtime.resources import writable_home

SOURCE = Path(__file__).with_name('sampler_kernel.cpp')
BUILD_DIR = Path(writable_home(SOURCE.parent))
LIB = BUILD_DIR / 'libsampler_kernel.so'
RECORD = BUILD_DIR / 'sampler_build.json'
FLAGS = ['-std=c++17', '-O2', '-ffp-model=strict', '-ffp-contract=off',
         '-fno-fast-math', '-fno-unsafe-math-optimizations', '-fno-reciprocal-math',
         '-fno-associative-math', '-fPIC', '-shared']


def build(deadline=None):
    compiler = os.environ.get('CXX', 'clang++')
    source = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    previous = json.loads(RECORD.read_text()) if RECORD.exists() else {}
    binary = hashlib.sha256(LIB.read_bytes()).hexdigest() if LIB.exists() else None
    if (previous.get('source_sha256') != source or previous.get('compiler') != compiler
            or previous.get('flags') != FLAGS or previous.get('binary_sha256') != binary or binary is None):
        temporary = LIB.with_name(LIB.name + '.tmp_%d' % os.getpid())
        started = time.monotonic()
        try:
            remaining = None if deadline is None else max(.001, deadline - started)
            result = subprocess.run([compiler, *FLAGS, str(SOURCE), '-o', str(temporary)],
                                    capture_output=True, text=True, timeout=remaining)
            if result.returncode: raise RuntimeError(result.stderr[-2000:])
            temporary.replace(LIB)
        finally:
            temporary.unlink(missing_ok=True)
        previous = dict(source_sha256=source, compiler=compiler, flags=FLAGS,
            binary_sha256=hashlib.sha256(LIB.read_bytes()).hexdigest(),
            build_wall_s=time.monotonic() - started,
            compiler_version=subprocess.check_output([compiler, '--version'], text=True).splitlines()[0])
        RECORD.write_text(json.dumps(previous, indent=2) + '\n')
    return previous


_library = None


def library(deadline):
    global _library
    if _library is None:
        build(None if deadline == float('inf') else deadline)
        _library = C.CDLL(str(LIB))
        ip = C.POINTER(C.c_int64); dp = C.POINTER(C.c_double)
        _library.pgm_sample_tape.argtypes = [C.c_int64] * 3 + [ip] * 3 + [C.POINTER(dp)] + [ip] * 5 + [dp, C.c_double, ip, dp, C.POINTER(C.c_uint8)]
        _library.pgm_sample_tape.restype = C.c_int
        _library.pgm_batch_moments.argtypes = [C.c_int64, C.c_int64, dp, dp, dp, C.c_double, dp]
        _library.pgm_batch_moments.restype = C.c_int
    return _library


def batch_moments(X, f, centers, center_X):
    if (X.dtype != np.float64 or f.dtype != np.float64 or centers.dtype != np.float64
            or X.ndim != 1 or f.shape != (X.size, centers.size)
            or not all(a.flags.c_contiguous for a in (X, f, centers))):
        raise ValueError('certificate tape requires the original contiguous binary64 layout')
    sums = np.zeros((6, centers.size), dtype=np.float64)
    ptr = lambda a: a.ctypes.data_as(C.POINTER(C.c_double))
    code = library(float('inf')).pgm_batch_moments(X.size, centers.size,
        ptr(X), ptr(f), ptr(centers), center_X, ptr(sums))
    if code: raise ArithmeticError('certificate tape rounding environment refusal')
    return sums


class SamplerTape:
    def __init__(self, prep, cards, pos, deadline, clock=time.monotonic):
        self.clock = clock
        self.pos = tuple(sorted(pos.items()))
        self.tables = []; variables = []; cardinalities = []; steps = [0]
        sizes = []; vs = []; terms = [0]; positions = []; strides = []
        for v, tabs in prep:
            if clock() >= deadline: raise TimeoutError('sampling tape construction')
            if tabs is None: raise ValueError('factorless variables belong to exact recovery')
            variables.append(pos[v]); cardinalities.append(cards[v])
            for table, st, scope in tabs:
                if table.dtype != np.float64 or not table.flags.c_contiguous:
                    raise ValueError('sampling tape needs contiguous binary64 log tables')
                self.tables.append(table); sizes.append(table.size); vs.append(st[v])
                for u in scope:
                    if u != v: positions.append(pos[u]); strides.append(st[u])
                terms.append(len(positions))
            steps.append(len(self.tables))
        self.arrays = [np.asarray(a, dtype=np.int64) for a in
            (variables, cardinalities, steps, sizes, vs, terms, positions, strides)]
        self.pointers = (C.POINTER(C.c_double) * len(self.tables))(
            *(t.ctypes.data_as(C.POINTER(C.c_double)) for t in self.tables))
        self.lib = library(time.monotonic() + max(0., deadline - clock()))
        self.metadata_bytes = sum(a.nbytes for a in self.arrays) + 256 * (len(self.tables) + len(prep) + 1)
        self.max_card = max(cardinalities, default=1)

    def sample(self, rng, batch, pos, deadline):
        if tuple(sorted(pos.items())) != self.pos: raise ValueError('sampling tape coordinate binding changed')
        if self.clock() >= deadline: raise TimeoutError('sampling tape entry')
        physical_deadline = time.monotonic() + max(0., deadline - self.clock())
        ns = len(self.arrays[0]); nv = len(pos)
        # Match the old generator's call order exactly. These uniforms are
        # prospective; no certificate or law can depend on them.
        uniforms = np.empty((ns, batch), dtype=np.float64)
        for s in range(ns - 1, -1, -1): uniforms[s] = rng.random(batch)
        states = np.zeros((batch, nv), dtype=np.int64); logq = np.zeros(batch); zeros = np.zeros(batch, dtype=np.uint8)
        ip = lambda a: a.ctypes.data_as(C.POINTER(C.c_int64))
        dp = lambda a: a.ctypes.data_as(C.POINTER(C.c_double))
        a = self.arrays
        code = self.lib.pgm_sample_tape(ns, nv, batch, ip(a[0]), ip(a[1]), ip(a[2]),
            self.pointers, *(ip(x) for x in a[3:]), dp(uniforms), physical_deadline,
            ip(states), dp(logq), zeros.ctypes.data_as(C.POINTER(C.c_uint8)))
        if code == 1 or self.clock() >= deadline: raise TimeoutError('sampling tape execution')
        if code: raise ArithmeticError('sampling tape numerical or layout refusal: %s' % code)
        return states, logq, zeros.astype(bool)
