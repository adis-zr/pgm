"""Native query projection omits recovery work, never normalization or support."""
from fractions import Fraction as F
from itertools import product
import time

import pytest

from pgm.algorithms.structural import stream, stream_float


def bipartite_model():
    # Unequal sides make A=(0,1), B=(2,3,4) deterministic. Reversed axes and
    # asymmetric, non-dyadic factors expose transpose and rounding mistakes.
    return dict(cards=[2] * 5, evidence={}, factors=[
        dict(scope=(b, a), values=[F(1 + (7 * j + a + 3 * b) % 13, 17)
                                  for j in range(4)])
        for a in (0, 1) for b in (2, 3, 4)
    ])


def enumerate_truth(model):
    rows = [[F(0) for _ in range(k)] for k in model['cards']]
    z = F(0)
    for x in product(*(range(k) for k in model['cards'])):
        if any(x[v] != a for v, a in model.get('evidence', {}).items()):
            continue
        w = F(1)
        for factor in model['factors']:
            j = 0
            for v in factor['scope']:
                j = j * model['cards'][v] + x[v]
            w *= factor['values'][j]
        z += w
        for v, a in enumerate(x):
            rows[v][a] += w
    return None if not z else [[x / z for x in row] for row in rows]


def execute(model, queries=None):
    return stream_float.solve(model, deadline=time.monotonic() + 30,
                              query_variables=queries)


@pytest.mark.parametrize('queries', [(0,), (1,), (2,), (3,), (4,), (0, 3), (1, 2, 4), ()])
def test_projected_rows_keep_identical_arithmetic_and_full_normalizer(queries):
    model = bipartite_model()
    full, projected = execute(model), execute(model, queries)
    truth = enumerate_truth(model)
    for v in range(5):
        if v not in queries:
            assert projected['intervals'][v] is None
            assert projected['points'][v] is None
        else:
            assert projected['intervals'][v] == full['intervals'][v]
            assert projected['points'][v] == full['points'][v]
            assert all(lo <= p <= hi for (lo, hi), p in
                       zip(projected['intervals'][v], truth[v]))
    fc, pc = full['certificate']['components'][0], projected['certificate']['components'][0]
    assert fc['conditioned'] == pc['conditioned'] == [0, 1]
    assert fc['independent'] == pc['independent'] == [2, 3, 4]
    for key in ('normalizer_float', 'normalizer_exponent', 'configurations'):
        assert fc[key] == pc[key]
    for v in queries:
        assert fc['numerator_exponents'][v] == pc['numerator_exponents'][v]
    for key in ('configurations', 'tree_updates', 'source_entries_validated',
                'source_conversions_checked', 'sliced_entries'):
        assert full['stats'][key] == projected['stats'][key]

    # Count arithmetic events, not elapsed-time proxies or cropped outputs.
    s = projected['stats']
    a = sum(v < 2 for v in queries)
    bs = [v - 2 for v in queries if v >= 2]
    assert s['recovery_adds'] == 2 * a + 4 * len(bs)
    assert s['numerator_mults'] == 8 * len(bs)
    assert s['suffix_mults'] == (4 * (2 - min(bs)) if bs else 0)
    assert s['full_recovery_adds'] == 16
    assert s['full_recovery_mults'] == 36
    assert full['stats']['adds'] - s['adds'] == s['omitted_recovery_adds']
    assert full['stats']['mults'] - s['mults'] == s['omitted_recovery_mults']
    assert s['omitted_recovery_adds'] > 0
    assert s['omitted_recovery_mults'] > 0
    assert s['recovered_variables'] == sorted(queries)


def test_explicit_full_query_retains_legacy_path_and_counters():
    model = bipartite_model()
    full, explicit = execute(model), execute(model, (4, 3, 2, 1, 0))
    assert full['intervals'] == explicit['intervals']
    assert full['points'] == explicit['points']
    assert full['certificate'] == explicit['certificate']
    assert 'query_projection' not in explicit['stats']
    for key in ('configurations', 'adds', 'mults', 'tree_updates',
                'native_allocation_bound_bytes', 'native_event_counter_bound'):
        assert full['stats'][key] == explicit['stats'][key]


def test_projected_evidence_and_isolated_variables():
    model = dict(cards=[2, 2, 3, 2], evidence={2: 1}, factors=[
        dict(scope=(0,), values=[F(1, 3), F(2, 3)]),
        dict(scope=(1,), values=[F(3, 5), F(2, 5)]),
        dict(scope=(2,), values=[1, 4, 2]),
    ])
    out = execute(model, (1, 2))
    assert out['intervals'][0] is None and out['intervals'][3] is None
    assert out['points'][2] == [0, 1, 0]
    truth = enumerate_truth(model)
    for v in (1, 2):
        assert all(lo <= p <= hi for (lo, hi), p in zip(out['intervals'][v], truth[v]))
    assert len(out['certificate']['components']) == 3
    assert all(c['normalizer_float'] > 0 for c in out['certificate']['components'])
    assert out['stats']['configurations'] == 3
    assert out['stats']['recovery_adds'] == 1
    assert out['stats']['numerator_mults'] == 2
    assert out['stats']['suffix_mults'] == 0


@pytest.mark.parametrize('queries', [(0,), ()])
def test_unqueried_component_still_needs_positive_global_mass(queries):
    model = dict(cards=[2, 2, 2], evidence={}, factors=[
        dict(scope=(1,), values=[1, 0]),
        dict(scope=(2,), values=[1, 0]),
        dict(scope=(1, 2), values=[0, 1, 1, 0]),
    ])
    assert enumerate_truth(model) is None
    with pytest.raises(ValueError, match='zero mass'):
        execute(model, queries)


def test_exact_zeros_in_selected_numerator_remain_exact():
    model = dict(cards=[2, 2, 2], evidence={}, factors=[
        dict(scope=(0, 1), values=[1, 0, 0, 1]),
        dict(scope=(0, 2), values=[1, 1, 0, 0]),
    ])
    out = execute(model, (1,))
    assert out['intervals'][1][1] == (F(0), F(0))
    assert out['points'][1] == [1, 0]


@pytest.mark.parametrize('queries', [(-1,), (5,), (True,), (1.0,), (1, 1)])
def test_query_mask_validation_precedes_native_build(queries, monkeypatch):
    def unexpected_build(*args, **kwargs):
        pytest.fail('invalid query reached native build')
    monkeypatch.setattr(stream_float, 'build', unexpected_build)
    with pytest.raises(ValueError, match='query variable'):
        execute(bipartite_model(), queries)


def test_projection_preserves_expired_entry_refusal():
    with pytest.raises(stream.DeadlineExceeded):
        stream_float.solve(bipartite_model(), deadline=time.monotonic() - 1,
                           query_variables=(0,))


def test_unrequested_source_conversion_is_not_skipped():
    model = dict(cards=[2, 2], evidence={}, factors=[
        dict(scope=(1,), values=[1, F(1, 2 ** 2000)]),
    ])
    with pytest.raises(stream_float.RangeError, match='source conversion range'):
        execute(model, (0,))


@pytest.mark.parametrize('shapes,queries', [
    (((2, 3), (1, 2), (0, 1)), (0, 3, 5, 6, 7)),
    (((2, 3), (1, 2), (0, 1)), (0, 1, 2, 3, 4)),
    (((2, 3), (1, 2), (0, 1)), ()),
    (((2, 2), (1, 3)), (0, 2, 4, 6)),
    (((3, 3), (0, 1)), (1, 4, 6)),
    (((0, 1), (0, 1), (0, 1)), (1,)),
])
def test_switchboard_physical_forecast_matches_core_component_masks(shapes, queries, monkeypatch):
    from pgm.algorithms.structural import core
    from pgm.planning import features, stream_cost

    factors, total = [], 0
    for m, n in shapes:
        for a in range(total, total + m):
            for b in range(total + m, total + m + n):
                factors.append(dict(scope=(b, a), values=[F(2, 7), F(3, 7), F(5, 7), F(6, 7)]))
        total += m + n
    model = dict(cards=[2] * total, evidence={}, factors=factors)
    out = core.solve(model, route='stream', query_variables=queries,
                     deadline=time.monotonic() + 30)
    original_solve = stream_float.solve
    def legacy_updates(*args, **kwargs):
        return original_solve(*args, **kwargs, invariant_updates=False)
    with monkeypatch.context() as patch:
        patch.setattr(stream_float, 'solve', legacy_updates)
        legacy = core.solve(model, route='stream', query_variables=queries,
                            deadline=time.monotonic() + 30)
    assert out['intervals'] == legacy['intervals'] and out['points'] == legacy['points']
    truth = enumerate_truth(model)
    for v in range(total):
        if v in queries:
            assert all(lo <= p <= hi for (lo, hi), p in zip(out['intervals'][v], truth[v]))
        else:
            assert out['intervals'][v] is None and out['points'][v] is None
    context = features._Context(time.monotonic() + 30, 128 << 20)
    prediction = features._structure(model['cards'], {},
        [f['scope'] for f in factors], sum(len(f['values']) for f in factors),
        context, query_variables=queries)['stream_query_forecast']
    actual = []
    adaptive_records, legacy_records = out['stats']['components'], legacy['stats']['components']
    assert len(adaptive_records) == len(legacy_records) == len(shapes)
    for record, reference in zip(adaptive_records, legacy_records):
        assert record['variables'] == reference['variables']
        assert record['route'] == reference['route'] == 'stream'
        # Complete normalizers, requested numerator labels and component masks
        # remain identical; only execution statistics can lose tree operations.
        assert record['certificate'] == reference['certificate']
        cert = record['certificate']['components'][0]
        aa, bb = cert['conditioned'], cert['independent']
        local_queries = {i for i, v in enumerate(record['variables']) if v in queries}
        counts = stream_cost.arithmetic_counts(len(aa), len(bb),
            [i for i, v in enumerate(aa) if v in local_queries],
            [i for i, v in enumerate(bb) if v in local_queries])
        current, previous = record['stats'], reference['stats']
        assert previous['invariant_updates_requested'] is False
        assert counts['retained_arithmetic'] == previous['adds'] + previous['mults']
        assert 'exact legacy' in counts['arithmetic_scope']
        assert 'recognition' in counts['excluded_work'] and 'not a whole-work' in counts['excluded_work']
        # Independent fixture derivation: every unary is [1,1], every present
        # pair has four distinct converted leaves and this component is complete
        # bipartite. Only unary sets are invariant. Each noninitial Gray state
        # skips one unary set and its fixed complete-tree height in multiplies.
        m, n = len(aa), len(bb)
        skipped_sets = (1 << m) - 1
        skipped_mults = skipped_sets * (max(1, m) - 1).bit_length()
        assert current['leaf_schedule_comparisons'] == m * (1 + 2*n)
        assert current['leaf_schedule_invariant'] == m
        assert current['leaf_schedule_varying'] == 2*m*n
        assert current['leaf_schedule_complete'] == 1
        assert current['omitted_tree_updates'] == skipped_sets
        assert current['omitted_tree_mults'] == skipped_mults
        assert current['tree_updates'] + skipped_sets == previous['tree_updates']
        assert current['adds'] == previous['adds']
        assert current['mults'] + skipped_mults == previous['mults']
        assert counts['retained_arithmetic'] == current['adds'] + current['mults'] + skipped_mults
        for key in ('configurations', 'source_entries_validated', 'source_conversions_checked', 'sliced_entries'):
            assert current[key] == previous[key]
        if counts['full_component']:
            # A wholly selected local component uses all-numerator arithmetic
            # in either update implementation, even in a partial global request.
            assert 'query_projection' not in current and 'query_projection' not in previous
        else:
            for key in ('recovery_adds', 'numerator_mults', 'suffix_mults', 'full_recovery_adds',
                        'full_recovery_mults', 'omitted_recovery_adds', 'omitted_recovery_mults', 'recovered_variables'):
                assert current[key] == previous[key]
        actual.append(counts)
    assert prediction['components'] == actual
    assert 'arithmetic-only upper bound' in prediction['role']
    assert 'excluded' in prediction['source_preparation']
    assert 'legacy fallback' in prediction['memory']
    assert prediction['retained_arithmetic'] == sum(
        r['stats']['adds'] + r['stats']['mults'] for r in legacy_records)
    assert prediction['retained_arithmetic'] == sum(
        r['stats']['adds'] + r['stats']['mults'] + r['stats']['omitted_tree_mults'] for r in adaptive_records)
