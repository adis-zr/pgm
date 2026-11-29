"""Admission changes with the question; numerical validity stays independent."""
import math

import pytest

from pgm.contracts import InferenceRequest
from pgm.planning.features import _Context, _structure
from pgm.planning.stream_cost import arithmetic_counts
from pgm.policies import automatic


def metadata(m, n, query=None, cap=1 << 30):
    cards = [2]*(m+n)
    scopes = [(a, m+b) for a in range(m) for b in range(n)]
    context = _Context(math.inf, cap)
    meta = _structure(cards, {}, scopes, len(scopes)*4, context, query)
    meta.update(cards=cards, evidence={}, max_effective_arity=2,
                hard_zero_entries=0, native_forecast=None)
    return meta, context


@pytest.mark.parametrize('query', [(0,), (21,), (22,), (43,), (0, 43), ()])
def test_physical_projection_retains_global_work_and_never_increases_units(query):
    meta, _ = metadata(22, 22, query)
    p = meta['stream_query_forecast']
    assert 0 < p['retained_arithmetic'] <= p['full_arithmetic']
    assert 0 < p['projected_scheduling_units'] <= p['full_scheduling_units'] == (1 << 22)*44
    assert p['native_memory_bytes'] == meta['stream_native_memory_bytes'] + 44 + 24
    assert p['components'][0]['requested_a'] == sum(v < 22 for v in query)
    assert p['components'][0]['requested_b'] == sum(v >= 22 for v in query)


def test_question_changes_dispatch_without_model_identity_or_rate_fitting():
    full, _ = metadata(22, 22)
    single, _ = metadata(22, 22, (0,))
    req = InferenceRequest('arbitrary.uai', budget=8)
    assert automatic.candidates(full, req, 7.3)[0]['backend'] != 'structural'
    choice = automatic.candidates(single, req, 7.3)[0]
    assert choice['structural_route'] == 'stream'
    assert choice['configuration']['query_stream_projection'] is True
    assert automatic.candidates(single, req, 7.3, project_stream=False) == automatic.candidates(full, req, 7.3)
    renamed = dict(single, task='unseen.uai', binding={'model_sha256':'different'})
    assert automatic.candidates(renamed, req, 7.3) == automatic.candidates(single, req, 7.3)
    assert automatic.NATIVE_ROWS_PER_SECOND == 20_000_000


def test_full_query_and_exact_mode_keep_legacy_admission():
    full, _ = metadata(4, 5)
    explicit, _ = metadata(4, 5, tuple(range(9)))
    assert 'stream_query_forecast' not in explicit
    req = InferenceRequest('unused', mode='exact')
    subset, _ = metadata(4, 5, (0,))
    assert automatic.candidates(full, req, 10) == automatic.candidates(explicit, req, 10) == automatic.candidates(subset, req, 10)


def test_optional_projection_memory_refusal_retains_ordinary_metadata():
    base, ctx = metadata(3, 4)
    limited, _ = metadata(3, 4, (0,), cap=ctx.used)
    assert 'stream_query_forecast' not in limited
    assert limited['stream_query_forecast_refusal'].startswith('MEMORY')
    assert limited['bipartition_sizes'] == base['bipartition_sizes']
    assert limited['stream_native_admissible'] == base['stream_native_admissible']


def test_projection_cannot_override_memory_admission():
    meta, _ = metadata(22, 22, (0,))
    meta['stream_query_forecast']['native_admissible'] = False
    req = InferenceRequest('unused', budget=8)
    assert automatic.candidates(meta, req, 7.3) == automatic.candidates(meta, req, 7.3, project_stream=False)


@pytest.mark.parametrize('m,n', [(0,1),(1,1),(2,3),(3,4),(4,5)])
def test_full_mask_is_exactly_original_work(m,n):
    counts = arithmetic_counts(m,n)
    assert counts['full_arithmetic'] == counts['retained_arithmetic']
    assert counts['full_scheduling_units'] == counts['projected_scheduling_units']
