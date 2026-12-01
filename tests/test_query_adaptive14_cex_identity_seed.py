"""Native identity-seed differential controls against the frozen H kernel.

Compilation/inference occur only when this test file is run. The reference is
an authenticated Git blob, never a candidate with its optimization disabled.
Test-only observers count the old initial nonzero products without changing
its floating operations, labels, allocations or poll work.
"""
import ctypes as C
from fractions import Fraction as F
import hashlib
from itertools import product
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess

import pytest

from pgm.algorithms.structural import cex_executor as cex


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'src/pgm/algorithms/structural/cex_kernel.cpp'
FROZEN_COMMIT = '5ec7559dca795783af41a8435f7f396ec2b34b6f'
FROZEN_SHA256 = '3d8858e9b4cb7e665f73512872444e216f5ca7df7014fdbe2be5d2aa14147f73'


def frozen_source():
    data = subprocess.run(['git', '-C', str(ROOT), 'show',
        FROZEN_COMMIT + ':src/pgm/algorithms/structural/cex_kernel.cpp'],
        check=True, capture_output=True, timeout=10).stdout
    assert hashlib.sha256(data).hexdigest() == FROZEN_SHA256
    return data.decode()


def configure(path, *, hooks=False):
    lib = C.CDLL(str(path))
    i, d = C.POINTER(C.c_int64), C.POINTER(C.c_double)
    lib.cex_run.restype = C.c_int
    lib.cex_run.argtypes = [i, C.c_int64, d, C.c_int64, C.c_int64,
        C.c_double, C.c_double, d, i, i, d, i, C.POINTER(C.c_uint64),
        C.c_int64, C.c_char_p, C.c_int64]
    lib.cex_schedule_id.restype = C.c_char_p
    lib._identity_seed_hooks = hooks
    if hooks:
        lib.seed_test_reset.argtypes = [C.c_int, C.c_uint64, C.c_int]
        lib.seed_test_count.argtypes = [C.c_int]
        lib.seed_test_count.restype = C.c_uint64
        lib.seed_test_cursor.argtypes = [C.c_int]
        lib.seed_test_cursor.restype = C.c_uint64
        lib.seed_test_primitive.argtypes = [C.c_double, d, C.POINTER(C.c_uint64)]
        lib.seed_test_primitive.restype = C.c_int
        lib.seed_test_rounding.argtypes = [C.c_int]
        lib.seed_test_rounding.restype = C.c_int
    return lib


def instrument(source, *, legacy):
    """Observe only known old seed calls; give both sides the same clock hook."""
    clock = re.search(r'static double now_mono\(\) \{[^\n]*\}', source)
    assert clock is not None
    replacement = clock.group().replace('now_mono()', 'seed_test_real_now()') + r'''
static int seed_test_phase = 0, seed_test_expire_phase = -1;
static uint64_t seed_test_after = 0, seed_test_polls = 0;
static uint64_t seed_test_observed[3] = {0,0,0};
static double now_mono() {
    if (!seed_test_after) return seed_test_real_now();
    if (seed_test_phase == seed_test_expire_phase && ++seed_test_polls >= seed_test_after) return 2.0;
    return 0.0;
}
'''
    source = source[:clock.start()] + replacement + source[clock.end():]
    for original, changed in (
        ('bool forward() {', 'bool forward() { seed_test_phase = 1;'),
        ('bool reverse() {', 'bool reverse() { seed_test_phase = 2;'),
    ):
        assert source.count(original) == 1
        source = source.replace(original, changed)
    if legacy:
        old = 'if (!mul(w, f, w)) return false;'
        assert source.count(old) == 2
        source = source.replace(old, 'if (j == 0) ++seed_test_observed[0]; ' + old)
        for old, new in (
            ('for (int j = 0; j < k; ++j) if (!mul(pre_[j], fv[j], pre_[j + 1])) return false;',
             'for (int j = 0; j < k; ++j) { if (j == 0 && fv[j] != 0.0) ++seed_test_observed[1]; if (!mul(pre_[j], fv[j], pre_[j + 1])) return false; }'),
            ('for (int j = k - 1; j >= 0; --j) if (!mul(suf_[j + 1], fv[j], suf_[j])) return false;',
             'for (int j = k - 1; j >= 0; --j) { if (j == k - 1 && fv[j] != 0.0) ++seed_test_observed[2]; if (!mul(suf_[j + 1], fv[j], suf_[j])) return false; }'),
        ):
            assert source.count(old) == 1
            source = source.replace(old, new)
    call = 'e.mul(1.0, value, *out)' if legacy else 'e.checked_seed(value, *out)'
    return '#define CEX_DENSE_CURSOR_TEST 1\n' + source + r'''
extern "C" void seed_test_reset(int phase, uint64_t after, int cursor_fail) {
    seed_test_phase=0; seed_test_expire_phase=phase; seed_test_after=after; seed_test_polls=0;
    for(int i=0;i<3;++i)seed_test_observed[i]=0;
    test_dense_cursor_enabled=test_dense_cursor_fallback=0;
    test_dense_cursor_bad_alloc=cursor_fail!=0;
}
extern "C" uint64_t seed_test_count(int index) { return seed_test_observed[index]; }
extern "C" uint64_t seed_test_cursor(int fallback) { return fallback ? test_dense_cursor_fallback : test_dense_cursor_enabled; }
extern "C" int seed_test_rounding(int previous) {
    int old=std::fegetround();std::fesetround(previous<0?FE_DOWNWARD:previous);return old;
}
extern "C" int seed_test_primitive(double value,double* out,uint64_t* mults) {
    Exec e; bool ok=''' + call + r'''; *mults=e.C.mults; return ok?OK:e.stop;
}
'''


def build_library(folder, source, name, *, hooks=False):
    compiler = os.environ.get('CXX') or shutil.which('clang++')
    if not compiler:
        pytest.skip('strict-FP clang++ compiler required')
    path = folder / (name + '.cpp')
    binary = folder / (name + '.so')
    path.write_text(source)
    subprocess.run([compiler, *cex.FLAGS, str(path), '-o', str(binary)],
                   check=True, capture_output=True, text=True, timeout=60)
    lib = configure(binary, hooks=hooks)
    lib._identity_seed_source = path
    return lib


@pytest.fixture(scope='module')
def seed_kernels(tmp_path_factory):
    folder = tmp_path_factory.mktemp('cex_identity_seeds')
    old, new = frozen_source(), SOURCE.read_text()
    return dict(old=build_library(folder, old, 'frozen_h'),
                new=build_library(folder, new, 'candidate_i'),
                old_hooks=build_library(folder, instrument(old, legacy=True), 'observed_h', hooks=True),
                new_hooks=build_library(folder, instrument(new, legacy=False), 'controlled_i', hooks=True))


def raw(lib, words, values, cards, *, cap=128 << 20, deadline=float('inf'),
        output_size=None, expire_phase=-1, expire_after=0, cursor_fail=False):
    hooks = lib._identity_seed_hooks
    if hooks:
        lib.seed_test_reset(expire_phase, expire_after, int(cursor_fail))
    if expire_after:
        assert hooks
        deadline = 1.0
    W = (C.c_int64 * len(words))(*words)
    V = (C.c_double * max(1, len(values)))(*values)
    N = (C.c_double * (sum(cards) if output_size is None else output_size))()
    NE, NL = (C.c_int64 * len(cards))(), (C.c_int64 * len(cards))()
    Z, ZM = (C.c_double * 1)(), (C.c_int64 * 2)()
    counts = (C.c_uint64 * len(cex.COUNTERS))()
    reason = C.create_string_buffer(256)
    status = lib.cex_run(W, len(words), V, len(values), cap, deadline, .25,
                        N, NE, NL, Z, ZM, counts, len(cex.COUNTERS), reason, 256)
    result = dict(rc=status, N=bytes(N), NE=tuple(NE), NL=tuple(NL), Z=bytes(Z),
                  ZM=tuple(ZM), counters=dict(zip(cex.COUNTERS, map(int, counts))),
                  reason=reason.value.decode())
    if hooks:
        result['seed_counts'] = tuple(int(lib.seed_test_count(i)) for i in range(3))
        result['cursor_counts'] = tuple(int(lib.seed_test_cursor(i)) for i in range(2))
    return result


def assert_nonseed_counters(old, new, packed_mask_bytes=0):
    """Exact counters except the separately specified packed-mask storage delta."""
    excluded = {'multiplications'}
    if packed_mask_bytes:
        # Parsed format-3 cases use one original n-int mask rather than two.
        # A pre-mask peak can dominate, hence the closed peak-drop interval.
        assert old['allocations'] - new['allocations'] == 1
        assert 0 <= old['peak_logical_bytes'] - new['peak_logical_bytes'] <= packed_mask_bytes
        excluded.update(('allocations', 'peak_logical_bytes'))
    assert {k: v for k, v in old.items() if k not in excluded} == {
        k: v for k, v in new.items() if k not in excluded}


def assert_seed_delta(old, new, observed, packed_mask_bytes=0):
    """Independently observed seed work plus the exact declared mask saving."""
    assert old['rc'] == new['rc'] == observed['rc']
    for key in ('N', 'NE', 'NL', 'Z', 'ZM', 'reason'):
        assert old[key] == new[key] == observed[key], key
    assert old['counters'] == observed['counters']
    removed = sum(observed['seed_counts'])
    assert old['counters']['multiplications'] - new['counters']['multiplications'] == removed
    assert_nonseed_counters(old['counters'], new['counters'], packed_mask_bytes)
    assert new['counters']['logical_bytes_at_exit'] == 0
    return removed


def compare(kernels, words, values, cards, **kwargs):
    old = raw(kernels['old'], words, values, cards, **kwargs)
    new = raw(kernels['new'], words, values, cards, **kwargs)
    observed = raw(kernels['old_hooks'], words, values, cards, **kwargs)
    packed_mask_bytes = len(cards) * C.sizeof(C.c_int) if words[0] == 3 else 0
    if packed_mask_bytes:
        # These existing format-3 controls complete parsing; malformed and
        # entry-refusal controls below use format 2 and retain exact storage.
        assert old['rc'] in (0, 7)
    assert_seed_delta(old, new, observed, packed_mask_bytes)
    return old, new, observed


def truth(model):
    total = F(0)
    sums = [[F(0)] * d for d in model['cards']]
    for assignment in product(*(range(d) for d in model['cards'])):
        if any(assignment[v] != a for v, a in model['evidence'].items()):
            continue
        weight = F(1)
        for factor in model['factors']:
            index = 0
            for v in factor['scope']:
                index = index * model['cards'][v] + assignment[v]
            weight *= factor['values'][index]
        total += weight
        for v, a in enumerate(assignment):
            sums[v][a] += weight
    return total, None if total == 0 else [[x / total for x in row] for row in sums]


def enclose(result, meta):
    nums = tuple((C.c_double * sum(meta['cards'])).from_buffer_copy(result['N']))
    z = (C.c_double * 1).from_buffer_copy(result['Z'])[0]
    return cex.enclose(nums, result['NE'], result['NL'], z, *result['ZM'],
                       meta['cards'], meta['evidence'], {},
                       query_variables=meta.get('query_variables'))


def model_case(case):
    if case == 'mixed_axes':
        return dict(cards=[2, 3, 2], evidence={}, factors=[
            dict(scope=(2, 0, 1), values=[F(3 + i % 7, 11) for i in range(12)]),
            dict(scope=(1, 0), values=[F(2 + i, 13) for i in range(6)])]), [1, 0, 2]
    if case == 'sparse_duplicates':
        repeated = dict(scope=(0,), values=list(map(F, (1, 2, 4))))
        return dict(cards=[3, 3, 2, 2], evidence={3: 1}, factors=[
            dict(scope=(1, 0), values=list(map(F, (2, 0, 0, 0, 0, 0, 0, 0, 7)))),
            repeated, dict(scope=repeated['scope'], values=list(repeated['values'])),
            dict(scope=(2,), values=[F(3), F(5)]), dict(scope=(3,), values=[F(2), F(7)]),
            dict(scope=(), values=[F(17)])]), [0, 1, 2]
    if case == 'one_input':
        return dict(cards=[3], evidence={}, factors=[dict(scope=(0,), values=[F(1), F(2), F(3)])]), [0]
    if case == 'empty_bucket':
        return dict(cards=[2, 3], evidence={}, factors=[]), [1, 0]
    raise AssertionError(case)


@pytest.mark.parametrize('case', ['mixed_axes', 'sparse_duplicates', 'one_input', 'empty_bucket'])
@pytest.mark.parametrize('selection', ['all', 'explicit_all', 'single', 'multiple', 'empty'])
def test_real_lowered_plans_match_h_bits_labels_and_independent_truth(seed_kernels, case, selection):
    model, order = model_case(case)
    n = len(model['cards'])
    queries = {'all': None, 'explicit_all': tuple(reversed(range(n))), 'single': (0,),
               'multiple': tuple(range(0, n, 2)), 'empty': ()}[selection]
    words, values, meta = cex.lower(model, order, query_variables=queries)
    old, new, observed = compare(seed_kernels, words, values, model['cards'])
    assert new['rc'] == 0, new['reason']
    assert enclose(old, meta) == enclose(new, meta)
    intervals, points, _, _ = enclose(new, meta)
    mass, expected = truth(model)
    assert mass > 0
    if not model['evidence'] and all(factor['scope'] for factor in model['factors']):
        # These cases cancel no positive scalar: check the global normalizer,
        # including the empty-query path, against the independent exact sum.
        z = F((C.c_double * 1).from_buffer_copy(new['Z'])[0]) * F(2) ** new['ZM'][0]
        envelope = (1 - F(1, 2**53)) ** new['ZM'][1]
        assert z * envelope <= mass <= z / envelope
    selected = meta.get('query_variables')
    for v, row in enumerate(intervals):
        if selected is not None and v not in selected:
            assert row is points[v] is None
        else:
            assert sum(points[v]) == 1
            assert all(lo <= q <= hi for (lo, hi), q in zip(row, expected[v]))
    if case == 'sparse_duplicates':
        assert meta['sources_sparse'] == 1
        assert new['counters']['buckets_sparse'] > 0
    elif case == 'empty_bucket':
        assert observed['seed_counts'] == (0, 0, 0)
        assert new['counters']['multiplications'] > 0  # root products remain
    else:
        counts = new['counters']
        assert sum(observed['seed_counts']) == counts['forward_rows'] + 2 * counts['reverse_rows']
    if selection == 'empty':
        assert new['counters']['reverse_rows'] == 0
        assert observed['seed_counts'][1:] == (0, 0)


@pytest.mark.parametrize('zero_position,saved', [(0, 4), (1, 6), (2, 5)])
def test_zero_first_middle_last_keeps_short_circuit_and_exact_work_count(seed_kernels, zero_position, saved):
    factors = [dict(scope=(0,), values=[F(1), F(2)]) for _ in range(3)]
    factors[zero_position]['values'][0] = F(0)
    model = dict(cards=[2], evidence={}, factors=factors)
    words, values, meta = cex.lower(model, [0])
    old, new, observed = compare(seed_kernels, words, values, [2])
    assert old['rc'] == new['rc'] == 0
    assert sum(observed['seed_counts']) == saved
    assert new['N'][:8] == b'\x00' * 8
    assert enclose(new, meta)[0][0][0] == (F(0), F(0))


def _unary_words(card=2, factors=1):
    return [2, 1, card, 1, 0, factors] + [1, 0, 0, card, 0, 0] * factors


def test_raw_negative_zero_is_canonical_positive_zero(seed_kernels):
    old, new, observed = compare(seed_kernels, _unary_words(), [-0.0, 1.0], [2])
    assert new['rc'] == 0 and new['N'][:8] == b'\x00' * 8
    assert observed['seed_counts'] == (1, 1, 1)


@pytest.mark.parametrize('queries', [None, (0,), ()])
def test_real_executor_return_retains_intervals_labels_and_binds_changed_kernel(seed_kernels, monkeypatch, queries):
    model, order = model_case('mixed_axes')
    results = []
    for key in ('old', 'new'):
        lib = seed_kernels[key]
        provenance = dict(source_sha256=hashlib.sha256(lib._identity_seed_source.read_bytes()).hexdigest(),
                          binary_sha256=hashlib.sha256(Path(lib._name).read_bytes()).hexdigest(),
                          flags=list(cex.FLAGS), schedule_id=lib.cex_schedule_id().decode(),
                          plan_format=2, supported_plan_formats=[2, 3])
        with monkeypatch.context() as scope:
            scope.setattr(cex, 'SRC', lib._identity_seed_source)
            scope.setattr(cex, 'build', lambda deadline=None: dict(provenance))
            scope.setattr(cex, 'load', lambda record: lib)
            results.append(cex.execute(model, order, cap_bytes=128 << 20, query_variables=queries))
    old, new = results
    assert old['status'] == new['status'] == 'CERTIFIED'
    assert old['intervals'] == new['intervals'] and old['points'] == new['points']
    assert old['certificate']['semantic_plan_sha256'] == new['certificate']['semantic_plan_sha256']
    assert old['certificate']['physical_schedule_sha256'] != new['certificate']['physical_schedule_sha256']
    assert old['certificate']['kernel']['source_sha256'] == FROZEN_SHA256
    assert new['certificate']['kernel']['source_sha256'] == hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    assert old['certificate']['max_label_K'] == new['certificate']['max_label_K']
    words, values, _ = cex.lower(model, order, query_variables=queries)
    observed = raw(seed_kernels['old_hooks'], words, values, model['cards'])
    assert old['stats']['counters'] == observed['counters']
    assert old['stats']['counters']['multiplications'] - new['stats']['counters']['multiplications'] == sum(observed['seed_counts'])
    assert_nonseed_counters(old['stats']['counters'], new['stats']['counters'],
        len(model['cards']) * C.sizeof(C.c_int) if words[0] == 3 else 0)


@pytest.mark.parametrize('value', [0.0, -0.0, 1.0, math.ldexp(1.0, -1022),
                                  math.nextafter(1.0, 2.0), float.fromhex('0x1.fffffffffffffp+1023')])
def test_checked_copy_is_original_identity_product_bits(seed_kernels, value):
    results = []
    for key in ('old_hooks', 'new_hooks'):
        result, count = C.c_double(-17), C.c_uint64(99)
        status = seed_kernels[key].seed_test_primitive(value, C.byref(result), C.byref(count))
        results.append((status, struct.pack('d', result.value), count.value))
    assert results[0][:2] == results[1][:2]
    assert results[1][0] == 0 and results[1][2] == 0
    assert results[0][2] == int(value != 0)
    if value == 0:
        assert results[1][1] == b'\x00' * 8


@pytest.mark.parametrize('value', [-1.0, math.ldexp(1.0, -1074), math.inf, math.nan])
def test_invalid_seed_primitive_and_real_source_gate_both_refuse(seed_kernels, value):
    for key in ('old_hooks', 'new_hooks'):
        result, count = C.c_double(), C.c_uint64()
        assert seed_kernels[key].seed_test_primitive(value, C.byref(result), C.byref(count)) == 3
    old, new, observed = compare(seed_kernels, _unary_words(), [value, 1.0], [2])
    assert old['rc'] == new['rc'] == 3
    assert new['counters']['forward_rows'] == 0
    assert observed['seed_counts'] == (0, 0, 0)


def test_later_nonzero_underflow_is_still_range_not_zero_mass(seed_kernels):
    small = math.ldexp(1.0, -1022)
    old, new, observed = compare(seed_kernels, _unary_words(factors=2), [small, 1.0] * 2, [2])
    assert new['rc'] == old['rc'] == 3
    assert 'non-normal product' in new['reason']
    assert sum(observed['seed_counts']) == 1


@pytest.mark.parametrize('queries', [None, (), (0,)])
def test_disconnected_unqueried_zero_mass_is_not_a_publication(seed_kernels, queries):
    model = dict(cards=[2, 2], evidence={}, factors=[
        dict(scope=(0,), values=[F(2), F(3)]),
        dict(scope=(1,), values=[F(1), F(0)]),
        dict(scope=(1,), values=[F(0), F(1)])])
    assert truth(model)[0] == 0
    words, values, _ = cex.lower(model, [0, 1], query_variables=queries)
    old, new, _ = compare(seed_kernels, words, values, [2, 2])
    assert old['rc'] == new['rc'] == 7
    assert new['counters']['reverse_rows'] == 0


@pytest.mark.parametrize('phase', [1, 2])
def test_incomplete_native_prefix_has_same_polls_rows_and_release(seed_kernels, phase):
    model = dict(cards=[64, 128], evidence={}, factors=[
        dict(scope=(1, 0), values=[F(1)] * (64 * 128))])
    words, values, _ = cex.lower(model, [0, 1])
    completed = raw(seed_kernels['old_hooks'], words, values, model['cards'])
    old = raw(seed_kernels['old_hooks'], words, values, model['cards'], expire_phase=phase, expire_after=1)
    new = raw(seed_kernels['new_hooks'], words, values, model['cards'], expire_phase=phase, expire_after=1)
    assert_seed_delta(old, new, old)
    assert old['rc'] == new['rc'] == 1
    key = 'forward_rows' if phase == 1 else 'reverse_rows'
    assert 0 < new['counters'][key] < completed['counters'][key]
    assert new['N'] == b'\x00' * len(new['N'])


def test_cursor_admission_and_bad_alloc_fallback_preserve_seed_work(seed_kernels):
    model, order = model_case('mixed_axes')
    words, values, meta = cex.lower(model, order)
    retained = None
    for fallback in (False, True):
        old = raw(seed_kernels['old_hooks'], words, values, model['cards'], cursor_fail=fallback)
        new = raw(seed_kernels['new_hooks'], words, values, model['cards'], cursor_fail=fallback)
        assert_seed_delta(old, new, old)
        assert old['cursor_counts'] == new['cursor_counts']
        assert new['cursor_counts'][int(fallback)] > 0
        result = enclose(new, meta)
        assert retained is None or result == retained
        retained = result


def test_entry_deadline_memory_and_malformed_plan_still_refuse(seed_kernels):
    words, values = _unary_words(), [1.0, 2.0]
    for options, status in ((dict(deadline=-1.0), 1), (dict(cap=1), 2)):
        old, new, _ = compare(seed_kernels, words, values, [2], **options)
        assert old['rc'] == new['rc'] == status
    bad = list(words); bad[0] = 99
    assert compare(seed_kernels, bad, values, [2])[1]['rc'] == 4
    old, new, _ = compare(seed_kernels, [2, 2, 1 << 40, 1 << 30, 2, 0, 1, 1, 2, 0, 1, 1, 0, 0, 0],
                          [], [1 << 40, 1 << 30], output_size=4)
    assert old['rc'] == new['rc'] == 8


def test_changed_rounding_environment_remains_terminal(seed_kernels):
    old_hook = seed_kernels['old_hooks']
    previous = old_hook.seed_test_rounding(-1)
    try:
        old = raw(old_hook, _unary_words(), [1.0, 2.0], [2])
        new = raw(seed_kernels['new_hooks'], _unary_words(), [1.0, 2.0], [2])
    finally:
        old_hook.seed_test_rounding(previous)
    assert_seed_delta(old, new, old)
    assert old['rc'] == new['rc'] == 5
