"""Raw-ABI differential controls: addressing may change; certified arithmetic may not.

This development test builds strict-FP libraries only when executed. A prebuilt
pinned reference may be supplied as PGM_CURSOR_BASELINE_LIBRARY. The original
counter ABI remains a prefix; later demand counters are checked separately.
The third library enables test-only path hooks. Original v1.4-versus-frozen-H
controls stay intact. Every H raw call also executes I on that identical plan
and reconciles its multiplier decrement with independently observed H seed
calls; all other counters and every output bit/label must remain identical.
"""
import ctypes as C
from fractions import Fraction as F
import hashlib
from itertools import product
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

import test_query_adaptive14_cex_identity_seed as seed_controls

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'src/pgm/algorithms/structural/cex_kernel.cpp'
BASELINE = 'a862f8e25ce214f5dbbe66b457e15a349c9004c1'
BASELINE_SHA = '612239cd982332d60f35ab7ed677d63ce0aca4fcf2aeb3152105dcde960bc104'
LEGACY_COUNTERS = ('forward_rows', 'reverse_rows', 'multiplications', 'additions',
    'join_index_rows', 'join_probes', 'join_rows_generated', 'dense_rows', 'sparse_rows',
    'rescale_entries', 'polls', 'messages_entries', 'contexts_entries', 'max_label',
    'buckets_dense', 'buckets_sparse', 'source_values_converted', 'peak_logical_bytes',
    'logical_bytes_at_exit', 'peak_join_rows', 'max_live_message_entries', 'allocations')


def configure(path):
    lib = C.CDLL(str(path))
    i = C.POINTER(C.c_int64); d = C.POINTER(C.c_double)
    lib.cex_run.restype = C.c_int
    lib.cex_run.argtypes = [i, C.c_int64, d, C.c_int64, C.c_int64,
        C.c_double, C.c_double, d, i, i, d, i, C.POINTER(C.c_uint64),
        C.c_int64, C.c_char_p, C.c_int64]
    lib.cex_schedule_id.restype = C.c_char_p
    return lib


@pytest.fixture(scope='module')
def kernels(tmp_path_factory):
    from pgm.algorithms.structural.cex_executor import FLAGS
    folder = tmp_path_factory.mktemp('dense_cursor_kernels')
    compiler = os.environ.get('CXX') or shutil.which('clang++')
    if not compiler:
        pytest.skip('strict-FP clang++ compiler required')

    def build(source, name):
        destination = folder / (name + '.so')
        subprocess.run([compiler, *FLAGS, '-o', str(destination), str(source)],
                       check=True, capture_output=True, text=True, timeout=60)
        return configure(destination)

    supplied = os.environ.get('PGM_CURSOR_BASELINE_LIBRARY')
    if supplied:
        reference = configure(Path(supplied).resolve())
    else:
        original = subprocess.run(['git', '-C', str(ROOT), 'show',
            BASELINE + ':src/pgm/algorithms/structural/cex_kernel.cpp'],
            check=True, capture_output=True, timeout=10).stdout
        assert hashlib.sha256(original).hexdigest() == BASELINE_SHA
        reference_source = folder / 'reference.cpp'; reference_source.write_bytes(original)
        reference = build(reference_source, 'reference')
    # Keep the original addressing proof against a pre-seed kernel, then check
    # the new arithmetic schedule separately on every one of these plans.
    frozen_h = folder / 'frozen_h.cpp'
    frozen_h.write_text(seed_controls.frozen_source())
    candidate = build(frozen_h, 'candidate_h')
    current = build(SOURCE, 'candidate_i')
    wrapper = folder / 'instrumented.cpp'
    wrapper_body = r'''
extern "C" uint64_t cursor_enabled() { return test_dense_cursor_enabled; }
extern "C" uint64_t cursor_fallback() { return test_dense_cursor_fallback; }
extern "C" void cursor_fail_allocation(int active) { test_dense_cursor_bad_alloc = active != 0; }
extern "C" int cursor_allocation_failed() { return test_dense_cursor_bad_alloc ? 1 : 0; }
extern "C" int cursor_expire_during_setup() {
    Ledger ledger; ledger.cap = 1 << 20; g_ledger = &ledger; int outcome = 0;
    {
        Exec e; e.deadline = -1; Exec::Bag bag;
        bag.vars.resize(62); bag.card.assign(62, 2);
        for (int a = 0; a < 62; ++a) bag.vars[a] = a;
        Rel input; input.scope.assign(1, 0); input.stride.assign(1, 1);
        vec<Rel*> inputs(70, &input); vec<int64_t> digits_(64);
        Exec::DenseCursor cursor;
        bool completed = e.dense_cursor(inputs, bag, digits_.data(), cursor);
        outcome = completed ? 99 : e.stop;
    }
    if (ledger.live != 0) outcome = 98;
    g_ledger = nullptr; return outcome;
}
'''
    wrapper.write_text('#define CEX_DENSE_CURSOR_TEST 1\n#include ' + json.dumps(str(frozen_h)) + wrapper_body)
    instrumented = build(wrapper, 'instrumented')
    current_wrapper = folder / 'instrumented_i.cpp'
    current_wrapper.write_text('#define CEX_DENSE_CURSOR_TEST 1\n#include ' + json.dumps(str(SOURCE)) + wrapper_body)
    current_instrumented = build(current_wrapper, 'instrumented_i')
    for lib in (instrumented, current_instrumented):
        lib.cursor_enabled.restype = C.c_uint64
        lib.cursor_fallback.restype = C.c_uint64
        lib.cursor_fail_allocation.argtypes = [C.c_int]
        lib.cursor_allocation_failed.restype = C.c_int
    observed_h = seed_controls.build_library(folder,
        seed_controls.instrument(frozen_h.read_text(), legacy=True), 'observed_h', hooks=True)
    for old, new in ((candidate, current), (instrumented, current_instrumented)):
        old._seed_candidate = new
        old._seed_observer = observed_h
    assert b'v1.4-' in reference.cex_schedule_id()
    assert b'v1.6-dense-incremental-addressing' in candidate.cex_schedule_id()
    assert b'checked-identity-seeds-14i' in current.cex_schedule_id()
    return reference, candidate, instrumented


def raw(lib, words, values, cards, cap=1 << 26, deadline=float('inf'), output_size=None):
    from pgm.algorithms.structural.cex_executor import COUNTERS
    assert COUNTERS[:len(LEGACY_COUNTERS)] == LEGACY_COUNTERS
    w = (C.c_int64 * len(words))(*words)
    v = (C.c_double * max(1, len(values)))(*values)
    n = (C.c_double * (sum(cards) if output_size is None else output_size))()
    ne = (C.c_int64 * len(cards))(); nl = (C.c_int64 * len(cards))()
    z = (C.c_double * 1)(); zm = (C.c_int64 * 2)()
    counters = (C.c_uint64 * len(COUNTERS))(); reason = C.create_string_buffer(256)
    rc = lib.cex_run(w, len(words), v, len(values), cap, deadline, 0.25,
        n, ne, nl, z, zm, counters, len(COUNTERS), reason, 256)
    result = dict(rc=rc, N=bytes(n), NE=tuple(ne), NL=tuple(nl), Z=bytes(z),
                  ZM=tuple(zm), counters=dict(zip(COUNTERS, counters)),
                  reason=reason.value.decode())
    if hasattr(lib, '_seed_candidate'):
        current = lib._seed_candidate
        failing = bool(lib.cursor_allocation_failed()) if hasattr(lib, 'cursor_allocation_failed') else False
        if hasattr(current, 'cursor_fail_allocation'):
            current.cursor_fail_allocation(int(failing))
        try:
            seeded = raw(current, words, values, cards, cap, deadline, output_size)
        finally:
            if hasattr(current, 'cursor_fail_allocation'):
                current.cursor_fail_allocation(0)
        observed = seed_controls.raw(lib._seed_observer, words, values, cards,
            cap=cap, deadline=deadline, output_size=output_size, cursor_fail=failing)
        seed_controls.assert_seed_delta(result, seeded, observed)
    return result


def assert_same(reference, candidate):
    assert candidate['rc'] == reference['rc'], (reference['reason'], candidate['reason'])
    if reference['rc'] == 0:
        for field in ('N', 'NE', 'NL', 'Z', 'ZM'):
            assert candidate[field] == reference[field], field
    # Polls and capacity/allocation counts may change; all arithmetic, labels,
    # row counts, source conversions and support-join work must stay identical.
    excluded = {'polls', 'peak_logical_bytes', 'allocations'}
    # v1.4 exports exactly these 22 counters. Keep every original comparison;
    # zero-filled trailing slots are absent data, not baseline demand counts.
    # All appended counters have independent real-kernel controls in
    # test_query_adaptive14_native_demand.py.
    assert {k:candidate['counters'][k] for k in LEGACY_COUNTERS if k not in excluded} == {
        k:reference['counters'][k] for k in LEGACY_COUNTERS if k not in excluded}
    assert candidate['counters']['logical_bytes_at_exit'] == 0


def fixture_model(kind):
    if kind == 'mixed_permuted':
        cards = [2, 3, 4, 1]
        factors = [dict(scope=(2, 0, 1), values=[F(4 + i % 7, 8) for i in range(24)]),
                   dict(scope=(1, 2), values=[F(0) if i % 5 == 0 else F(3 + i % 4, 4) for i in range(12)]),
                   dict(scope=(3,), values=[F(1)])]
        return dict(cards=cards, factors=factors, evidence={}), [1, 0, 2, 3]
    if kind == 'disconnected_roots':
        return dict(cards=[2, 3, 2, 1, 4], factors=[
            dict(scope=(1, 0), values=[F(i + 1, 8) for i in range(6)]),
            dict(scope=(2,), values=[F(0), F(3, 2)])], evidence={}), [2, 1, 0, 4, 3]
    if kind == 'evidence_and_scalar':
        return dict(cards=[2, 3, 2], factors=[
            dict(scope=(2, 0, 1), values=[F(i + 1, 16) for i in range(12)]),
            dict(scope=(0,), values=[F(5, 4), F(3, 2)]),
            dict(scope=(), values=[F(7, 2)])], evidence={0: 1}), [2, 1]
    if kind == 'sparse_zero_context':
        return dict(cards=[3, 2, 2], factors=[
            dict(scope=(2, 0, 1), values=[F(1) if i in (0, 7) else F(0) for i in range(12)]),
            dict(scope=(1,), values=[F(1), F(1)])], evidence={}), [0, 2, 1]
    raise AssertionError(kind)


@pytest.mark.parametrize('kind', ['mixed_permuted', 'disconnected_roots',
                                  'evidence_and_scalar', 'sparse_zero_context'])
def test_raw_outputs_and_arithmetic_are_identical(kernels, kind):
    from pgm.algorithms.structural.cex_executor import lower, enclose
    model, order = fixture_model(kind)
    words, values, _ = lower(model, order)
    outputs = [raw(lib, words, values, model['cards']) for lib in kernels]
    assert outputs[0]['rc'] == 0, outputs[0]['reason']
    for candidate in outputs[1:]:
        assert_same(outputs[0], candidate)
    # The existing enclosure checker against independent exact enumeration on
    # these tiny original models (including source scaling and evidence).
    result = outputs[1]
    N = list((C.c_double * sum(model['cards'])).from_buffer_copy(result['N']))
    Z = (C.c_double * 1).from_buffer_copy(result['Z'])[0]
    intervals, points, _, _ = enclose(N, result['NE'], result['NL'], Z,
        *result['ZM'], model['cards'], model['evidence'], {})
    total = F(0); sums = [[F(0) for _ in range(c)] for c in model['cards']]
    for assignment in product(*(range(c) for c in model['cards'])):
        if any(assignment[v] != a for v,a in model['evidence'].items()):
            continue
        weight = F(1)
        for factor in model['factors']:
            index = 0
            for v in factor['scope']:
                index = index * model['cards'][v] + assignment[v]
            weight *= factor['values'][index]
        total += weight
        for v,a in enumerate(assignment):
            sums[v][a] += weight
    for v, row in enumerate(intervals):
        for a, (lo, hi) in enumerate(row):
            assert lo <= sums[v][a] / total <= hi


def test_dense_cursor_executes_and_exact_baseline_cap_falls_back(kernels):
    from pgm.algorithms.structural.cex_executor import lower
    reference, candidate, instrumented = kernels
    model = dict(cards=[2], evidence={}, factors=[
        dict(scope=(0,), values=[F(1), F(1)]) for _ in range(128)])
    words, values, _ = lower(model, [0])
    baseline = raw(reference, words, values, model['cards'])
    assert baseline['rc'] == 0
    before = instrumented.cursor_enabled()
    normal = raw(instrumented, words, values, model['cards'])
    assert instrumented.cursor_enabled() > before
    assert_same(baseline, normal)
    cap = baseline['counters']['peak_logical_bytes']
    before = instrumented.cursor_fallback()
    tight = raw(instrumented, words, values, model['cards'], cap=cap)
    assert instrumented.cursor_fallback() > before
    assert_same(baseline, tight)
    assert tight['counters']['peak_logical_bytes'] <= cap
    assert_same(raw(reference, words, values, model['cards'], cap=cap),
                raw(candidate, words, values, model['cards'], cap=cap))


def test_optional_bad_alloc_preserves_old_path_and_ledger(kernels):
    from pgm.algorithms.structural.cex_executor import lower
    model, order = fixture_model('mixed_permuted')
    words, values, _ = lower(model, order)
    reference, _, instrumented = kernels
    baseline = raw(reference, words, values, model['cards'])
    before = instrumented.cursor_fallback()
    instrumented.cursor_fail_allocation(1)
    try:
        candidate = raw(instrumented, words, values, model['cards'])
    finally:
        instrumented.cursor_fail_allocation(0)
    assert instrumented.cursor_fallback() > before
    assert_same(baseline, candidate)
    assert candidate['counters']['peak_logical_bytes'] == baseline['counters']['peak_logical_bytes']


def test_expired_and_small_memory_are_typed_and_release_everything(kernels):
    from pgm.algorithms.structural.cex_executor import lower
    model, order = fixture_model('mixed_permuted')
    words, values, _ = lower(model, order)
    for kwargs, expected in ((dict(deadline=-1.0), 1), (dict(cap=1), 2)):
        outputs = [raw(lib, words, values, model['cards'], **kwargs) for lib in kernels]
        assert all(o['rc'] == expected for o in outputs)
        assert all(o['counters']['logical_bytes_at_exit'] == 0 for o in outputs)
    assert kernels[2].cursor_expire_during_setup() == 1
    assert kernels[2]._seed_candidate.cursor_expire_during_setup() == 1


def test_raw_volume_overflow_and_zero_evidence_keep_typed_outcomes(kernels):
    # Source volume >2^62 is refused before output arrays are indexed.
    cards = [1 << 40, 1 << 30]
    overflow = [2, 2, *cards, 2, 0, 1, 1, 2, 0, 1, 1, 0, 0, 0]
    for lib in kernels:
        result = raw(lib, overflow, [], cards, output_size=4)
        assert result['rc'] == 8
        assert result['counters']['logical_bytes_at_exit'] == 0
    zero = [2, 1, 2, 1, 0, 1, 1, 0, 0, 2, 0, 0]
    outputs = [raw(lib, zero, [0.0, 0.0], [2]) for lib in kernels]
    assert all(o['rc'] == 7 for o in outputs)
    assert_same(outputs[0], outputs[1]); assert_same(outputs[0], outputs[2])
