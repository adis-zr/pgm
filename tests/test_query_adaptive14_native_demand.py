"""Requested numerators and required reverse contexts are different work.

These controls execute the real kernel. The leaf-query fixture deliberately
needs every reverse bucket, so old ancestor pruning alone cannot pass the work
reduction assertions. No elapsed-time improvement is asserted.
"""
import ctypes as C
from fractions import Fraction as F
from itertools import product
import time

import pytest

from pgm.algorithms.structural import cex_executor as cex


def _chain():
    cards = [2, 3, 2, 2, 3]
    return dict(cards=cards, evidence={}, factors=[
        dict(scope=(v + 1, v),
             values=[F(1 + (j * 7 + v) % 13, 17)
                     for j in range(cards[v] * cards[v + 1])])
        for v in range(4)])


def _truth(model):
    """Independent rational flat-assignment oracle; no production elimination."""
    cards = model['cards']
    mass = F(0)
    nums = [[F(0) for _ in range(c)] for c in cards]
    for assignment in product(*(range(c) for c in cards)):
        if any(assignment[v] != a for v, a in model['evidence'].items()):
            continue
        weight = F(1)
        for factor in model['factors']:
            index = 0
            for v in factor['scope']:
                index = index * cards[v] + assignment[v]
            weight *= factor['values'][index]
        mass += weight
        for v, a in enumerate(assignment):
            nums[v][a] += weight
    return mass, None if not mass else [[x / mass for x in row] for row in nums]


def _raw(model, queries=None, *, cap=128 << 20, expired=False, query_trailer=None):
    """Capture actual doubles/labels/counters, including unpublished slots."""
    order = [v for v in range(len(model['cards'])) if v not in model['evidence']]
    deadline = time.monotonic() + 30
    words, values, meta = cex.lower(model, order, deadline=deadline,
                                    query_variables=queries)
    assert not meta.get('zero_evidence')
    if query_trailer is not None:
        assert words[0] == cex.QUERY_PLAN_FORMAT
        words = words[:-(1 + len(meta['query_variables']))] + list(query_trailer)
    lib = cex.load(cex.build(deadline=deadline))
    n, total = len(model['cards']), sum(model['cards'])
    W = (C.c_int64 * len(words))(*words)
    V = (C.c_double * max(1, len(values)))(*values)
    N, NE, NL = (C.c_double * total)(), (C.c_int64 * n)(), (C.c_int64 * n)()
    Z, ZM = (C.c_double * 1)(), (C.c_int64 * 2)()
    CT = (C.c_uint64 * len(cex.COUNTERS))()
    reason = C.create_string_buffer(256)
    rc = lib.cex_run(W, len(words), V, len(values), cap,
                    time.monotonic() - 1 if expired else deadline,
                    .25, N, NE, NL, Z, ZM, CT, len(cex.COUNTERS), reason, 256)
    return dict(rc=rc, reason=reason.value.decode(), meta=meta, words=words,
                N=tuple(N), NE=tuple(NE), NL=tuple(NL),
                Z=(Z[0], int(ZM[0]), int(ZM[1])),
                counters=dict(zip(cex.COUNTERS, map(int, CT))))


def _enclose(raw):
    assert raw['rc'] == 0, raw['reason']
    meta = raw['meta']
    return cex.enclose(raw['N'], raw['NE'], raw['NL'], *raw['Z'],
                       meta['cards'], meta['evidence'], {},
                       query_variables=meta.get('query_variables'))[:2]


def _assert_truth(model, raw):
    mass, truth = _truth(model)
    assert mass > 0
    intervals, points = _enclose(raw)
    selected = raw['meta'].get('query_variables')
    for v, expected in enumerate(truth):
        if selected is not None and v not in selected:
            assert intervals[v] is None and points[v] is None
            continue
        assert sum(points[v]) == 1
        for (lo, hi), point, exact in zip(intervals[v], points[v], expected):
            assert lo <= exact <= hi
            assert lo <= point <= hi
    return intervals, points


def test_leaf_demand_omits_real_numerators_without_omitting_any_reverse_bucket():
    model = _chain()
    full, selected = _raw(model), _raw(model, (0,))
    a, b = full['counters'], selected['counters']
    assert full['rc'] == selected['rc'] == 0
    # Actual bag volumes [6,6,4,6,3]; every row has positive operands.
    assert a['forward_rows'] == b['forward_rows'] == 25
    assert a['reverse_rows'] == b['reverse_rows'] == 25
    assert a['numerator_buckets'] == 5 and a['context_only_buckets'] == 0
    assert b['numerator_buckets'] == 1 and b['context_only_buckets'] == 4
    assert a['numerator_rows'] == 25 and a['context_only_rows'] == 0
    assert b['numerator_rows'] == 6 and b['context_only_rows'] == 19
    assert a['numerator_multiplications'] == a['numerator_additions'] == 25
    assert b['numerator_multiplications'] == b['numerator_additions'] == 6
    assert a['omitted_numerator_multiplications'] == 0
    assert b['omitted_numerator_multiplications'] == 19
    assert a['multiplications'] - b['multiplications'] == 19
    assert a['additions'] - b['additions'] == 19
    for key in ('contexts_entries', 'messages_entries', 'rescale_entries',
                'join_index_rows', 'join_probes', 'join_rows_generated',
                'max_label', 'source_values_converted'):
        assert a[key] == b[key], key
    assert b['logical_bytes_at_exit'] == 0
    assert tuple(x.hex() for x in full['N'][:2]) == tuple(x.hex() for x in selected['N'][:2])
    assert full['NE'][0] == selected['NE'][0]
    assert full['NL'][0] == selected['NL'][0]
    assert full['Z'] == selected['Z']
    # Zero-filled omitted storage is unavailable, not an exact-zero answer.
    assert all(x == 0 for x in selected['N'][2:])
    full_intervals, full_points = _assert_truth(model, full)
    intervals, points = _assert_truth(model, selected)
    assert intervals[0] == full_intervals[0] and points[0] == full_points[0]
    assert intervals[1:] == [None] * 4 and points[1:] == [None] * 4


@pytest.mark.parametrize('queries', [None, (), (4,), (1, 3), (0, 4), (4, 3, 2, 1, 0)])
def test_all_empty_single_and_multiple_demands_keep_global_mass_and_true_rows(queries):
    model = _chain()
    full, out = _raw(model), _raw(model, queries)
    intervals, points = _assert_truth(model, out)
    full_intervals, full_points = _assert_truth(model, full)
    a, b = full['counters'], out['counters']
    assert out['Z'] == full['Z']
    assert b['forward_rows'] == a['forward_rows']
    assert b['numerator_rows'] + b['context_only_rows'] == b['reverse_rows']
    assert b['numerator_multiplications'] <= b['numerator_rows']
    assert b['numerator_additions'] <= b['numerator_rows']
    assert b['logical_bytes_at_exit'] == 0
    for v, row in enumerate(intervals):
        if row is not None:
            assert row == full_intervals[v] and points[v] == full_points[v]
    if queries == ():
        assert b['forward_rows'] > 0 and b['reverse_rows'] == 0
        assert b['numerator_buckets'] == b['context_only_buckets'] == 0
        assert b['omitted_numerator_multiplications'] == 0
    if queries is None or len(queries) == len(model['cards']):
        assert out['words'] == full['words'] and out['words'][0] == 2
        assert out['N'] == full['N'] and out['NE'] == full['NE'] and out['NL'] == full['NL']
        for key in ('forward_rows', 'reverse_rows', 'multiplications', 'additions',
                    'numerator_multiplications', 'numerator_additions', 'max_label'):
            assert a[key] == b[key]
        assert b['context_only_rows'] == b['omitted_numerator_multiplications'] == 0


def test_zero_products_are_not_reported_as_floating_numerator_operations():
    # Density 1/2 uses the dense representation: two visited rows have exact
    # zero products, so row demand and actual floating operations differ.
    model = dict(cards=[2, 2], evidence={}, factors=[
        dict(scope=(1, 0), values=[F(1), F(0), F(0), F(2)])])
    full, out = _raw(model), _raw(model, (0,))
    _assert_truth(model, out)
    a, b = full['counters'], out['counters']
    assert out['meta']['sources_dense'] == 1
    assert b['numerator_rows'] == 4
    assert b['numerator_multiplications'] == b['numerator_additions'] == 2
    assert b['context_only_rows'] == b['omitted_numerator_multiplications'] == 2
    assert a['multiplications'] - b['multiplications'] == 2
    assert a['additions'] - b['additions'] == 2
    assert out['Z'] == full['Z']
    assert out['N'][:2] == full['N'][:2]


def test_sparse_repeated_sources_evidence_and_disconnected_positive_roots():
    repeated = dict(scope=(0,), values=[F(1), F(2), F(4)])
    model = dict(cards=[3, 3, 2, 2], evidence={3: 1}, factors=[
        dict(scope=(1, 0), values=[F(2), F(0), F(0), F(0), F(0), F(0), F(0), F(0), F(7)]),
        repeated, dict(scope=repeated['scope'], values=list(repeated['values'])),
        dict(scope=(2,), values=[F(3), F(5)]),
        dict(scope=(3,), values=[F(2), F(7)])])
    full, out = _raw(model), _raw(model, (0, 3))
    intervals, points = _assert_truth(model, out)
    full_intervals, full_points = _assert_truth(model, full)
    assert out['meta']['sources_sparse'] > 0
    assert out['Z'] == full['Z']
    assert out['counters']['forward_rows'] == full['counters']['forward_rows']
    assert out['counters']['context_only_buckets'] > 0
    for v in (0, 3):
        assert intervals[v] == full_intervals[v] and points[v] == full_points[v]
    assert intervals[0][1] == (F(0), F(0))
    assert points[3] == [F(0), F(1)]


@pytest.mark.parametrize('queries', [None, (), (0,), (2,), (0, 2)])
def test_unqueried_inconsistency_still_stops_before_any_reverse_output(queries):
    model = dict(cards=[2, 2, 2], evidence={2: 1}, factors=[
        dict(scope=(0,), values=[F(2), F(3)]),
        dict(scope=(1,), values=[F(1), F(0)]),
        dict(scope=(1,), values=[F(0), F(1)])])
    assert _truth(model)[0] == 0
    out = cex.execute(model, [0, 1], query_variables=queries,
                      deadline=time.monotonic() + 30, cap_bytes=128 << 20)
    assert out['status'] == 'ZERO_EVIDENCE' and out['intervals'] is None
    counters = out['stats']['counters']
    assert counters['forward_rows'] > 0
    for key in ('reverse_rows', 'numerator_buckets', 'context_only_buckets',
                'numerator_multiplications', 'numerator_additions',
                'omitted_numerator_multiplications'):
        assert counters[key] == 0
    assert counters['logical_bytes_at_exit'] == 0


@pytest.mark.parametrize('queries', [None, (), (0,)])
def test_factorless_roots_keep_mass_and_uniform_outputs_without_fake_arithmetic(queries):
    model = dict(cards=[2, 3], evidence={}, factors=[])
    out = _raw(model, queries)
    _assert_truth(model, out)
    assert F(out['Z'][0]) * F(2) ** out['Z'][1] == 6
    counters = out['counters']
    assert counters['reverse_rows'] == 0  # isolated outputs are copies, not bag rows
    assert counters['numerator_multiplications'] == counters['numerator_additions'] == 0
    assert counters['omitted_numerator_multiplications'] == 0
    assert counters['context_only_buckets'] == 0
    assert counters['numerator_buckets'] == (2 if queries is None else len(queries))


def test_native_mask_owners_unwind_on_badplan_memory_and_deadline():
    model = _chain()
    successful = _raw(model, (0,))
    assert successful['rc'] == 0
    assert successful['counters']['peak_logical_bytes'] > 0
    # The first mandatory int64 cardinality array already exceeds one byte.
    # A prior observed peak is not a minimum: optional cursor fallback could
    # legitimately reduce it under a smaller allowance.
    refused = _raw(model, (0,), cap=1)
    assert refused['rc'] == 2, refused['reason']
    assert refused['counters']['logical_bytes_at_exit'] == 0
    assert refused['counters']['peak_logical_bytes'] <= 1
    # Both demand masks have been allocated before the duplicate query is read.
    malformed = _raw(model, (0,), query_trailer=[2, 0, 0])
    assert malformed['rc'] == 4, malformed['reason']
    assert malformed['counters']['peak_logical_bytes'] > 0
    assert malformed['counters']['logical_bytes_at_exit'] == 0
    assert malformed['counters']['forward_rows'] == malformed['counters']['reverse_rows'] == 0
    expired = _raw(model, (0,), expired=True)
    assert expired['rc'] == 1, expired['reason']
    assert expired['counters']['logical_bytes_at_exit'] == 0
    assert expired['counters']['forward_rows'] == expired['counters']['reverse_rows'] == 0


def test_selective_demand_binds_semantic_query_without_changing_calibrated_plan():
    model = _chain()
    a, b = _raw(model, (0,)), _raw(model, (1,))
    assert a['meta']['semantic_plan_sha256'] != b['meta']['semantic_plan_sha256']
    assert a['meta']['query_variables'] == [0] and b['meta']['query_variables'] == [1]
    assert a['counters']['forward_rows'] == b['counters']['forward_rows']
    assert a['counters']['numerator_rows'] == b['counters']['numerator_rows'] == 6
    assert a['counters']['reverse_rows'] > b['counters']['reverse_rows']
    _assert_truth(model, a)
    _assert_truth(model, b)
