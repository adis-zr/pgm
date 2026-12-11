"""Diagnostic streams never enter production. The five UAI controls, evidence
and NATIVE_SEEDED.json are from the accepted field archive's controls/ tree.
The frozen oracle includes trajectory hashes and both reciprocal sums from
the independent, precomputed-exterior replay_small.cpp implementation.
"""
import ctypes as ct
from fractions import Fraction as F
import hashlib
import itertools
import json
import os
from pathlib import Path
import subprocess
import time

import numpy as np
import pytest

from pgm.algorithms.fields import native
from pgm.model import read_uai


DATA = Path(__file__).with_name("test_fields_native_data")


@pytest.fixture(scope="module")
def diagnostic(tmp_path_factory):
    lib = tmp_path_factory.mktemp("diagnostic") / "trace.so"
    subprocess.run([os.environ.get("CXX", "clang++"), *native.FLAGS,
                    "-I", str(native.SOURCE.parent), str(DATA / "diagnostics.cpp"),
                    "-o", str(lib)], check=True, timeout=60)
    d = ct.CDLL(str(lib))
    V, I = ct.c_void_p, ct.c_int
    d.select_stream.argtypes = [ct.c_char_p, I]
    d.select_stream.restype = None
    d.trace.argtypes = [V, I, I, I, V]
    d.wrong_rounding.argtypes = [V]
    d.pgm_field_create.argtypes = [I, I] + [V]*5
    d.pgm_field_create.restype = V
    d.pgm_field_run.argtypes = [V, I, I, I]
    d.pgm_field_words.argtypes = [V]
    d.pgm_field_words.restype = ct.c_uint64
    d.pgm_field_sums.argtypes = [V, V]
    d.pgm_field_delete.argtypes = [V]
    d.pgm_field_delete.restype = None
    return d


def _fold(model):
    evidence = model["evidence"]
    free = [v for v in range(len(model["cards"])) if v not in evidence]
    tabs = {}
    for factor in model["factors"]:
        scope = factor["scope"]
        axes = tuple(sorted(set(scope).difference(evidence)))
        if not axes:
            continue
        table = tabs.setdefault(axes, np.full((4,) * len(axes), F(1), object))
        for key in np.ndindex(table.shape):
            assignment = evidence | dict(zip(axes, key))
            idx = 0
            for i in scope:
                idx = 4*idx + assignment[i]
            table[key] *= factor["values"][idx]
    return free, tabs


def _buffers(model, free, tabs, case):
    n = len(free)
    sites = case["sites"]
    if case["source"] == "fitted_by_native_input_entry":
        u, pairs, c, h, _ = native.arrays(model["cards"], free, tabs, sites)
    else:
        # Four deliberately extreme diagnostic streams exercise arithmetic
        # alone. Actual requests must refuse them before the kernel starts.
        with pytest.raises(ValueError, match="factor_dynamic_range"):
            native.arrays(model["cards"], free, tabs, sites)
        u, pairs = np.ones((n, 4)), np.ones((n, n, 4, 4))
        for axes, table in tabs.items():
            t = np.asarray(table / table.max(), dtype=float)
            i = free.index(axes[0])
            if len(axes) == 1:
                u[i] = t
            else:
                j = free.index(axes[1])
                pairs[j, i], pairs[i, j] = t, t.T
        c = np.empty((len(sites), 4, n, 4), np.int32)
        for i, a, j, b in np.ndindex(c.shape):
            c[i, a, j, b] = ((i + 2*a + 5*j + 7*b) % 11 - 5) * 2**14
        h = np.ptp(c, axis=-1).sum(axis=-1)
    ids = np.array([free.index(v) for v in sites], np.int32)
    return u, pairs, c/native.COEF, h/native.COEF, ids


def test_all_accepted_seeded_transitions_and_harmonic_statistics(diagnostic):
    d = diagnostic
    steps = 0
    for entry in json.loads((DATA / "NATIVE_SEEDED.json").read_text()):
        model, binding = read_uai(DATA / (entry["name"] + ".uai"))
        assert all(entry[key] == value for key, value in binding.items())
        free, tabs = _fold(model)
        for case in entry["seeded_checks"]:
            burn, stride, count = case["burn"], case["stride"], case["observations"]
            trace = np.empty(burn + count*stride, np.uint32)
            steps += trace.size
            k = len(case["sites"])
            arrays = _buffers(model, free, tabs, case)
            for traced in (False, True):
                d.select_stream(bytes.fromhex(case["seed_hex"]), 0)
                ctx = d.pgm_field_create(len(free), k, *(a.ctypes.data for a in arrays))
                assert ctx
                try:
                    if traced:
                        assert d.trace(ctx, burn, stride, count, trace.ctypes.data) == 0
                        assert hashlib.sha256(trace.tobytes()).hexdigest() == case["state_sequence_sha256"]
                    else:
                        assert d.pgm_field_run(ctx, burn, 0, 1) == 0
                        assert d.pgm_field_run(ctx, stride, 1, count) == 0
                    assert d.pgm_field_words(ctx) == case["word_count"]
                    sums = np.empty(k*8, np.uint64)
                    assert d.pgm_field_sums(ctx, sums.ctypes.data) == 0
                    assert sums.tolist() == case["reciprocal_sum_ticks"]
                finally:
                    d.pgm_field_delete(ctx)
    assert steps == 444938


def _uniform():
    return native.arrays([4]*3, [0, 1, 2], {}, [1])


@pytest.mark.parametrize(("mode", "reason"), [(1, "rounding"), (2, "entropy"), (3, "ambiguous"),
                                             (5, "rejection_limit"), (6, "entropy")])
def test_ambiguous_entropy_failure_and_bounded_rejection(diagnostic, monkeypatch, mode, reason):
    d = diagnostic
    d.select_stream(bytes(32), mode)
    monkeypatch.setattr(native, "_library", lambda: (d, {}))
    chain = native.Chain(*_uniform()[:4], [1], [0, 1, 2])
    try:
        if mode == 1:
            assert d.wrong_rounding(chain.handle) == 1
        with pytest.raises(ValueError, match=reason):
            chain.run(1, True)
        assert chain.words_used() <= 64
        with pytest.raises(ValueError, match="statistics"):
            chain.sums()
        with pytest.raises(ValueError, match="failed_batch"):
            chain.run(1, True)
    finally:
        chain.close()


def test_build_cache_and_entropy_only_api(tmp_path, monkeypatch):
    monkeypatch.setenv("PGM_NATIVE_CACHE", str(tmp_path))
    with pytest.raises(ValueError, match="native_unavailable"):
        native._library()
    meta = native.build()
    assert meta["source_sha256"] == hashlib.sha256(native.SOURCE.read_bytes()).hexdigest()
    assert meta["uses_request_seed"] is False and meta["independent_uniform_bits_assumed"]
    assert meta["flags"] == native.FLAGS and meta["abi"] == native.ABI
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("runtime built native code"))
    u, pairs, c, h, _ = _uniform()
    with pytest.raises(TypeError):
        native.Chain(u, pairs, c, h, [1], [0, 1, 2], seed=1)
    chain = native.Chain(u, pairs, c, h, [1], [0, 1, 2])
    try:
        assert chain.metadata == meta and chain.words_used() == 0
        assert not chain.sums().any()
    finally:
        chain.close()
    _, binary, record = native._paths()
    assert binary.is_relative_to(tmp_path)
    record.write_text(json.dumps(dict(meta, binary_sha256="0"*64)))
    with pytest.raises(ValueError, match="native_unavailable"):
        native._library()


def test_support_and_domain_checks():
    u, pairs, c, h, B = _uniform()
    assert B == 6
    with pytest.raises(ValueError, match="field_support"):
        native.Chain(u, pairs, c, h + 1, [1], [0, 1, 2])
    c[0, 0, 0, 0] = np.iinfo(np.int32).min
    with pytest.raises(ValueError, match="coefficient_range"):
        native.Chain(u, pairs, c, h, [1], [0, 1, 2])
    with pytest.raises(TimeoutError):
        native.arrays([4]*3, [0, 1, 2], {}, [1], deadline=time.monotonic()-1)


def test_signed_conditional_identity_and_padding_in_rationals():
    # Deliberately choose dyadic controls with signed responses outside [0, 1].
    # Correctness is independent of the particular proposal for the slopes.
    worlds = list(itertools.product(range(4), repeat=2))
    w = {(a, b): 1 + (17*a + 7*b) % 13 for a, b in worlds}
    c = np.zeros((2, 4, 2, 4), np.int32)
    c[0, :, 1] = c[1, :, 0] = [native.COEF, -native.COEF, 0, 1]
    h = native._support(c)
    observed = []
    for i, a in itertools.product(range(2), range(4)):
        j = 1-i
        total, mass = 0, 0
        support = F(int(h[i, a]), native.COEF)
        for x in worlds:
            def conditional(v, label):
                ws = [w[x[:v] + (b,) + x[v+1:]] for b in range(4)]
                return F(ws[label], sum(ws))
            coef = [F(int(b), native.COEF) for b in c[i, a, j]]
            y = conditional(i, a) - coef[x[j]] + sum(coef[b]*conditional(j, b) for b in range(4))
            assert -support <= y <= 1 + support
            observed.append(y)
            total += w[x]*y
            mass += w[x]*(x[i] == a)
        assert total == mass
    assert min(observed) < 0 and max(observed) > 1
