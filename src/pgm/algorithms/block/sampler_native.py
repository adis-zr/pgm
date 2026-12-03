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
        _library.pgm_sample_tape.argtypes = [C.c_int64] * 3 + [ip] * 3 + [C.POINTER(dp)] + [ip] * 5 + [dp, C.c_double] + [C.POINTER(dp)] * 2 + [ip] * 4 + [dp, C.POINTER(C.c_uint8)]
        _library.pgm_sample_tape.restype = C.c_int
        _library.pgm_compile_rows.argtypes = [C.c_int64] * 4 + [C.POINTER(dp)] + [ip] * 5 + [C.c_int64, ip, ip, C.c_double, dp, dp]
        _library.pgm_compile_rows.restype = C.c_int
        _library.pgm_batch_moments.argtypes = [C.c_int64, C.c_int64, dp, dp, dp, C.c_double, dp]
        _library.pgm_batch_moments.restype = C.c_int
        _library.pgm_excluded.argtypes = [C.c_double] * 5 + [dp]
        _library.pgm_excluded.restype = C.c_int
        _library.pgm_certificate_sets.argtypes = [C.c_int64, C.POINTER(dp)] + [C.c_double]*3 + [C.POINTER(C.c_uint8), dp, dp, ip]
        _library.pgm_certificate_sets.restype = C.c_int
        _library.pgm_dense_responses.argtypes = [C.c_int64]*4 + [ip, dp, C.POINTER(C.c_uint8)] + [ip]*3 + [C.POINTER(dp)]*3 + [ip]*3 + [C.c_int64, ip, ip, C.POINTER(C.c_uint8)] + [C.c_double]*4 + [dp, dp, C.POINTER(C.c_uint8), dp]
        _library.pgm_dense_responses.restype = C.c_int
    return _library


def excluded(a, b, c, lo, hi):
    result = (C.c_double * 2)()
    code = library(float('inf')).pgm_excluded(a, b, c, lo, hi, result)
    if code < 0: raise ArithmeticError('certificate inversion rounding environment refusal')
    return (result[0], result[1]) if code else None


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
    def __init__(self, prep, cards, pos, deadline, clock=time.monotonic, program=None):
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
        self.row_cdfs = [None] * len(prep); self.row_logq = [None] * len(prep)
        offsets = [0]; cpositions = []; cstrides = []
        ip = lambda a: a.ctypes.data_as(C.POINTER(C.c_int64))
        dp = lambda a: a.ctypes.data_as(C.POINTER(C.c_double))
        from ...planning.elimination import plan_sampler_materialization
        materialization = plan_sampler_materialization(program, clock(), deadline)
        self.materialization = dict(requested_steps=sorted(materialization.steps), compiled_steps=[],
                                    continuation=materialization.fallback, optional_refusal=None)
        building_rows = True
        for si, (v, tabs) in enumerate(prep):
            if clock() >= deadline: raise TimeoutError('sampling tape construction')
            if building_rows and si in materialization.steps:
                if clock() >= materialization.until:
                    building_rows = False
                    self.materialization['optional_refusal'] = 'CONSTRUCTION_ALLOWANCE'
            if building_rows and si in materialization.steps:
                op = program.steps[si]
                if op.variable != v: raise ValueError('conditional row plan order changed')
                context = tuple(u for u in op.groups[0].union if u != v)
                cp = np.array([pos[u] for u in context], dtype=np.int64)
                cc = np.array([cards[u] for u in context], dtype=np.int64)
                stride = 1; cs = []
                for u in reversed(context): cs.append(stride); stride *= cards[u]
                n = cards[v]; rows = op.groups[0].volume // n
                cdf = np.empty((rows, n + 1)); lq = np.empty((rows, n))
                start, stop = steps[si:si + 2]
                ptrs = (C.POINTER(C.c_double) * (stop - start))(*self.pointers[start:stop])
                code = self.lib.pgm_compile_rows(n, rows, len(pos), stop - start, ptrs,
                    ip(self.arrays[3][start:stop]), ip(self.arrays[4][start:stop]),
                    ip(self.arrays[5][start:stop + 1]), ip(self.arrays[6]), ip(self.arrays[7]),
                    len(context), ip(cp), ip(cc), max(0., materialization.until - clock()), dp(cdf), dp(lq))
                if clock() >= deadline: raise TimeoutError('conditional row construction')
                if code == 1:
                    # This is the continuation recorded by the shared planner,
                    # not a different proposal or an executor-selected order.
                    cdf = lq = None; building_rows = False
                    self.materialization['optional_refusal'] = 'CONSTRUCTION_ALLOWANCE'
                elif code:
                    raise ArithmeticError('conditional row construction refused: %s' % code)
                else:
                    cpositions.extend(cp.tolist()); cstrides.extend(reversed(cs))
                    self.row_cdfs[si] = cdf; self.row_logq[si] = lq
                    self.materialization['compiled_steps'].append(si)
            offsets.append(len(cpositions))
        self.row_context = [np.asarray(a, dtype=np.int64) for a in (offsets, cpositions, cstrides)]
        self.row_pointers = [(C.POINTER(C.c_double) * len(prep))(*(dp(t) if t is not None else C.POINTER(C.c_double)() for t in tables))
                             for tables in (self.row_cdfs, self.row_logq)]
        self.row_bytes = sum(t.nbytes for ts in (self.row_cdfs, self.row_logq) for t in ts if t is not None)
        if program is not None and self.row_bytes > program.memory['sampler_row_bytes']:
            raise ValueError('conditional row allocation exceeds admitted plan')

    def sample(self, rng, batch, pos, deadline):
        if tuple(sorted(pos.items())) != self.pos: raise ValueError('sampling tape coordinate binding changed')
        if self.clock() >= deadline: raise TimeoutError('sampling tape entry')
        remaining = max(0., deadline - self.clock())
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
            self.pointers, *(ip(x) for x in a[3:]), dp(uniforms), remaining,
            *self.row_pointers, *(ip(x) for x in self.row_context), ip(states), dp(logq), zeros.ctypes.data_as(C.POINTER(C.c_uint8)))
        if code == 1 or self.clock() >= deadline: raise TimeoutError('sampling tape execution')
        if code: raise ArithmeticError('sampling tape numerical or layout refusal: %s' % code)
        return states, logq, zeros.astype(bool)


def certificate_sets(arrays, acc, eps, log_term, omit):
    width = arrays[0].size
    if len(arrays) != 8 or any(a.shape != (width,) or a.dtype != np.float64 or not a.flags.c_contiguous for a in arrays):
        raise ValueError('invalid certificate state layout')
    if omit.shape != (width,) or omit.dtype != np.uint8 or not omit.flags.c_contiguous:
        raise ValueError('invalid certificate omission layout')
    dp = lambda a: a.ctypes.data_as(C.POINTER(C.c_double))
    pointers = (C.POINTER(C.c_double) * 8)(*(dp(a) for a in arrays))
    lo = np.empty(width); hi = np.empty(width); calls = C.c_int64()
    code = library(float('inf')).pgm_certificate_sets(width, pointers, acc, eps, log_term,
        omit.ctypes.data_as(C.POINTER(C.c_uint8)), dp(lo), dp(hi), C.byref(calls))
    if code: raise ArithmeticError('certificate inversion rounding environment refusal')
    return lo, hi, calls.value


class DenseResponseTape:
    """Lower fixed source lookups and response columns without choosing work."""
    def __init__(self, logs, masses, scopes, strides, positions, blockQ, indicators, width, *, program=None):
        from ...planning.responses import compile_dense_responses
        # Standalone compatibility calls enter the same planner. Production
        # callers pass the admitted plan before allocating this native tape.
        if program is None:
            program = compile_dense_responses(masses, scopes, strides, positions, blockQ, indicators, width)
        program.bind(masses, scopes, strides, positions, blockQ)
        if width != program.width or indicators != program.indicators or len(logs) != len(masses):
            raise ValueError('dense response instruction changed')
        self.program = program
        if any(sb is not None for _, _, _, sb in blockQ):
            raise ValueError('dense response tape cannot contain shared execution')
        self.width = width; self.nv = len(positions)
        self.logs = logs; self.masses = masses
        self.responses = [None] * len(logs)
        for i, Q, _, _ in blockQ:
            if Q is not None:
                self.responses[i] = Q
        self.arrays = [np.asarray(x, dtype=np.int64) for x in program.arrays]
        self.indicators = len(indicators.groups)
        dp = lambda a: a.ctypes.data_as(C.POINTER(C.c_double)) if a is not None else C.POINTER(C.c_double)()
        self.pointers = []
        for arrays in (logs, masses, self.responses):
            if any(a is not None and (a.dtype != np.float64 or not a.flags.c_contiguous) for a in arrays):
                raise ValueError('dense response tape requires contiguous binary64 sources')
            self.pointers.append((C.POINTER(C.c_double) * len(arrays))(*(dp(a) for a in arrays)))
        self.metadata_bytes = program.metadata_bytes
        self.live_blocks = np.ones(len(logs), dtype=np.uint8)

    def execute(self, states, logq, dead, logcap, exponent, tolerance, *, remaining=float('inf'), has_live=None):
        B = states.shape[0]
        if (states.dtype != np.int64 or states.shape != (B, self.nv) or not states.flags.c_contiguous
                or logq.dtype != np.float64 or logq.shape != (B,) or not logq.flags.c_contiguous
                or dead.shape != (B,) or dead.dtype != np.bool_):
            raise ValueError('dense response tape input layout mismatch')
        X = np.empty(B); f = np.empty((B, self.width)); zeros = np.empty(B, dtype=np.uint8); mx = C.c_double()
        ip = lambda a: a.ctypes.data_as(C.POINTER(C.c_int64))
        dp = lambda a: a.ctypes.data_as(C.POINTER(C.c_double))
        bp = lambda a: a.ctypes.data_as(C.POINTER(C.c_uint8))
        if has_live is not None:
            for i,(start,count) in enumerate(zip(self.program.arrays[4],self.program.arrays[5])):
                self.live_blocks[i] = not count or has_live(start,count)
        else:
            self.live_blocks.fill(1)
        code = library(float('inf')).pgm_dense_responses(B, self.nv, self.width, len(self.logs),
            ip(states), dp(logq), bp(dead), *(ip(a) for a in self.arrays[:3]), *self.pointers,
            *(ip(a) for a in self.arrays[3:6]), self.indicators, ip(self.arrays[6]),
            ip(self.arrays[7]), bp(self.live_blocks),
            logcap, float(exponent), tolerance, remaining, dp(X), dp(f), bp(zeros), C.byref(mx))
        if code == 1: raise TimeoutError('dense response tape execution')
        if code == 4: raise AssertionError('importance weight exceeds the mini-bucket cap: %r > %r' % (mx.value, tolerance))
        if code: raise ArithmeticError('dense response tape numerical or layout refusal: %s' % code)
        return X, f, zeros.astype(bool), mx.value
