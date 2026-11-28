"""Query cost is a bounded scheduling estimate, independent of inference truth."""
import math
import time

import pytest

from pgm.planning.features import _Context, _forecast, PlanningRefused


CARDS = [2, 3, 2, 4, 2, 3]
SCOPES = [(0, 1), (1, 2), (1, 3), (3, 4), (4, 5)]


def reference(order, selected):
    # Independent bucket simulation: route symbolic factors to the first
    # remaining variable. The outgoing message's owner is the reverse parent.
    pending = list(SCOPES)
    records = []
    for i, v in enumerate(order):
        bucket = [scope for scope in pending if v in scope]
        pending = [scope for scope in pending if v not in scope]
        bag = set().union({v}, *map(set, bucket))
        separator = bag - {v}
        parent = next((w for w in order[i + 1:] if w in separator), None)
        records.append((v, parent, math.prod(CARDS[w] for w in bag)))
        if separator:
            pending.append(tuple(separator))
    needed = set(selected)
    volume = 0
    count = 0
    for v, parent, work in records:
        if v in needed:
            volume += work
            count += 1
            if parent is not None:
                needed.add(parent)
    return volume, count


@pytest.mark.parametrize('selected', [(), (0,), (5,), (1, 3), (0, 5)])
def test_query_forecast_preserves_forward_and_counts_reverse_ancestor_union(selected):
    full = _forecast(CARDS, {}, SCOPES, 80, _Context(math.inf, 1 << 20), math.inf)
    subset = _forecast(CARDS, {}, SCOPES, 80, _Context(math.inf, 1 << 20), math.inf, selected)
    assert subset['order'] == full['order']
    assert subset['native_bytes_estimate'] == full['native_bytes_estimate']
    reverse, count = reference(full['order'], selected)
    assert subset['forward_volume'] == subset['full_sum_product'] == full['sum_product']
    assert subset['selected_reverse_volume'] == reverse
    assert subset['query_reverse_buckets'] == count
    assert subset['sum_product'] == (full['sum_product'] + reverse + 1) // 2
    assert (full['sum_product'] + 1) // 2 <= subset['sum_product'] <= full['sum_product']


def test_explicit_all_variables_keeps_original_forecast():
    a = _forecast(CARDS, {}, SCOPES, 80, _Context(math.inf, 1 << 20), math.inf)
    b = _forecast(CARDS, {}, SCOPES, 80, _Context(math.inf, 1 << 20), math.inf, tuple(range(6)))
    assert a == b


def test_query_forecast_refusal_releases_optional_temporaries():
    context = _Context(math.inf, 3000)
    with pytest.raises(PlanningRefused) as error:
        _forecast(CARDS, {}, SCOPES, 80, context, context.deadline, (5,))
    assert error.value.kind == 'MEMORY'
    assert context.used == 0
    context = _Context(time.monotonic() - 1, 1 << 20)
    with pytest.raises(PlanningRefused) as error:
        _forecast(CARDS, {}, SCOPES, 80, context, context.deadline, (5,))
    assert error.value.kind == 'DEADLINE'
    assert context.used == 0
