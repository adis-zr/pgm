"""Independent full-scan order/volume controls; no inference benchmarks."""
from itertools import combinations
from math import prod
import random

import pytest

from pgm.planning.features import (_Context, _forecast_order, forecast_model,
                                   refine_native_order)


def reference(cards, scopes, heuristic):
    """Slow reference: rescore every live vertex from its current graph."""
    graph = {v: set() for v in range(len(cards))}
    for scope in scopes:
        for v in scope:
            graph[v].update(set(scope) - {v})
    order = []
    products = []
    outputs = []
    while graph:
        def score(v):
            volume = cards[v] * prod(cards[u] for u in graph[v])
            if heuristic == "min_product":
                return volume, v
            fill = sum(cards[u] * cards[w] for u, w in combinations(graph[v], 2)
                       if w not in graph[u])
            return fill, volume, v
        v = min(graph, key=score)
        volume = cards[v] * prod(cards[u] for u in graph[v])
        products.append(volume)
        outputs.append(volume // cards[v])
        neighbors = graph[v]
        for u in neighbors:
            graph[u].update(neighbors - {u})
            graph[u].discard(v)
        del graph[v]
        order.append(v)
    entries = sum(prod(cards[v] for v in scope) for scope in scopes)
    return dict(order=order, sum_product=sum(products), max_product=max(products, default=0),
                sum_output=sum(outputs), max_output=max(outputs, default=0),
                native_bytes_estimate=10 * (sum(outputs) + entries + 2 * max(outputs, default=0)
                                            + 2 * max(products, default=0))
                                      + (64 << 20) + 1200 * sum(cards))


@pytest.mark.parametrize("heuristic", ["min_product", "weighted_min_fill"])
def test_incremental_heap_matches_independent_full_rescoring(heuristic):
    rng = random.Random(132)
    for _ in range(40):
        cards = [rng.randrange(1, 5) for _ in range(9)]
        scopes = [edge for edge in combinations(range(9), 2) if rng.random() < 0.35]
        # Include an ordinary higher-arity source and disconnected vertices.
        scopes.append(tuple(rng.sample(range(9), 3)))
        entries = sum(prod(cards[v] for v in scope) for scope in scopes)
        context = _Context(float("inf"), 64 << 20)
        actual = _forecast_order(cards, {}, scopes, entries, context, float("inf"), heuristic)
        expected = reference(cards, scopes, heuristic)
        assert {k: actual[k] for k in expected} == expected
        assert actual["order_search"]["peak_heap_entries"] <= actual["order_search"]["heap_capacity"]
        assert context.used == len(cards) * 64 + 2048


def test_sparse_min_product_scores_are_updated_locally():
    n = 80
    scopes = [(v, v + 1) for v in range(n - 1)]
    result = _forecast_order([2] * n, {}, scopes, 4 * (n - 1),
                             _Context(float("inf"), 8 << 20), float("inf"), "min_product")
    assert result["order"] == reference([2] * n, scopes, "min_product")["order"]
    assert result["order_search"]["score_evaluations"] < 3 * n
    assert result["order_search"]["score_evaluations"] < n * (n + 1) // 2


def test_stale_heap_storage_remains_bounded_on_dense_updates():
    cards = [2] * 20
    scopes = list(combinations(range(20), 2))
    result = _forecast_order(cards, {}, scopes, 4 * len(scopes),
                             _Context(float("inf"), 8 << 20), float("inf"), "min_product")
    assert result["order"] == list(range(20))
    assert result["order_search"]["heap_rebuilds"] > 0
    assert result["order_search"]["peak_heap_entries"] <= 2 * len(cards) + 1


def refinement_model():
    cards = [2, 2, 2, 2, 1000, 1000]
    scopes = [(0, 1), (0, 3), (1, 3), (2, 3), (0, 4), (1, 4), (2, 5)]
    return dict(cards=cards, evidence={}, factors=[
        dict(scope=scope, values=[1] * prod(cards[v] for v in scope)) for scope in scopes])


def test_refinement_compares_orders_using_identical_native_price():
    model = refinement_model()
    scopes = [f["scope"] for f in model["factors"]]
    incumbent = _forecast_order(model["cards"], {}, scopes,
        sum(len(f["values"]) for f in model["factors"]), _Context(float("inf"), 256 << 20),
        float("inf"), "min_product")
    prior_order = list(incumbent["order"])
    result = refine_native_order(model, incumbent, deadline=float("inf"), memory_bytes=256 << 20)
    expected = reference(model["cards"], [f["scope"] for f in model["factors"]], "weighted_min_fill")
    assert result["order_refinement"]["status"] == "SELECTED"
    assert {k: result[k] for k in expected} == expected
    assert result["sum_product"] < incumbent["sum_product"]
    assert incumbent["order"] == prior_order
    assert "order_refinement" not in incumbent


def test_optional_refinement_low_memory_keeps_complete_incumbent():
    model = refinement_model()
    incumbent = forecast_model(model, deadline=float("inf"), memory_bytes=256 << 20)
    assert refine_native_order(model, incumbent, deadline=float("inf"), memory_bytes=1) is incumbent


def test_optional_refinement_expired_entry_keeps_complete_incumbent():
    model = refinement_model()
    incumbent = forecast_model(model, deadline=float("inf"), memory_bytes=256 << 20)
    result = refine_native_order(model, incumbent, deadline=0.0, memory_bytes=256 << 20)
    assert result["order"] == incumbent["order"]
    assert result["sum_product"] == incumbent["sum_product"]
    assert result["order_refinement"]["status"] == "REFUSED"
    assert result["order_refinement"]["kind"] == "DEADLINE"


def test_optional_refinement_graph_refusal_keeps_complete_incumbent():
    model = refinement_model()
    incumbent = forecast_model(model, deadline=float("inf"), memory_bytes=256 << 20)
    result = refine_native_order(model, incumbent, deadline=float("inf"), memory_bytes=4096)
    assert result["order"] == incumbent["order"]
    assert result["order_refinement"]["kind"] == "MEMORY"
