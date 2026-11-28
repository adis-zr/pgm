"""Query pruning changes reverse work, never the global mass witness."""
import ctypes as C
from fractions import Fraction as F
from itertools import product
import time

import pytest

from pgm.algorithms.structural import cex_executor as cex, native_exact


def chain():
    cards = [2, 3, 2, 2, 3]
    factors = []
    # Reversed factor axes make an accidental transpose observable.
    for v in range(4):
        scope = (v + 1, v)
        factors.append(dict(scope=scope, values=[F(1 + (j * 7 + v) % 13, 17)
                       for j in range(cards[v] * cards[v + 1])]))
    return dict(cards=cards, evidence={}, factors=factors)


def enumerate_truth(m):
    """Independent flat assignment reference; no production elimination."""
    z = F(0)
    rows = [[F(0) for _ in range(c)] for c in m["cards"]]
    for x in product(*(range(c) for c in m["cards"])):
        if any(x[v] != a for v, a in m.get("evidence", {}).items()):
            continue
        w = F(1)
        for f in m["factors"]:
            idx = 0
            for v in f["scope"]:
                idx = idx * m["cards"][v] + x[v]
            w *= f["values"][idx]
        z += w
        for v, a in enumerate(x):
            rows[v][a] += w
    return None if z == 0 else [[x / z for x in row] for row in rows]


def execute(m, queries=None):
    order = [v for v in range(len(m["cards"])) if v not in m.get("evidence", {})]
    return cex.execute(m, order, deadline=time.monotonic() + 30,
                       cap_bytes=512 << 20, query_variables=queries)


def test_selected_root_keeps_full_forward_and_identical_checked_row():
    m = chain()
    full, subset = execute(m), execute(m, (4,))
    assert subset["intervals"][:4] == [None] * 4
    assert subset["points"][:4] == [None] * 4
    assert subset["intervals"][4] == full["intervals"][4]
    assert subset["points"][4] == full["points"][4]
    a, b = full["stats"]["counters"], subset["stats"]["counters"]
    assert a["forward_rows"] == b["forward_rows"]
    assert 0 < b["reverse_rows"] < a["reverse_rows"]
    assert b["contexts_entries"] < a["contexts_entries"]
    assert b["logical_bytes_at_exit"] == 0
    assert subset["certificate"]["query_variables"] == [4]
    assert subset["certificate"]["semantic_plan_sha256"] != full["certificate"]["semantic_plan_sha256"]
    truth = enumerate_truth(m)
    assert all(lo <= p <= hi for (lo, hi), p in zip(subset["intervals"][4], truth[4]))


@pytest.mark.parametrize("queries", [(0,), (1, 3), (0, 4), ()])
def test_ancestor_union_matches_independent_enumeration(queries):
    m = chain()
    out = execute(m, queries)
    truth = enumerate_truth(m)
    for v in range(len(m["cards"])):
        if v not in queries:
            assert out["intervals"][v] is None and out["points"][v] is None
        else:
            assert sum(out["points"][v]) == 1
            assert all(lo <= p <= hi for (lo, hi), p in zip(out["intervals"][v], truth[v]))
    if not queries:
        assert out["stats"]["counters"]["forward_rows"] > 0
        assert out["stats"]["counters"]["reverse_rows"] == 0


def test_full_variable_mask_is_the_legacy_plan_and_arithmetic():
    m = chain()
    order = list(range(5))
    plain = cex.lower(m, order)
    explicit = cex.lower(m, order, query_variables=(4, 3, 2, 1, 0))
    assert plain[0] == explicit[0] and plain[0][0] == 2
    assert plain[1] == explicit[1]
    assert plain[2]["semantic_plan_sha256"] == explicit[2]["semantic_plan_sha256"]
    full, explicit_out = execute(m), execute(m, (4, 3, 2, 1, 0))
    assert full["intervals"] == explicit_out["intervals"]
    assert full["points"] == explicit_out["points"]
    # Exclude allocator/timer counters: the evaluated arithmetic is identical.
    for key in ("forward_rows", "reverse_rows", "multiplications", "additions", "max_label"):
        assert full["stats"]["counters"][key] == explicit_out["stats"]["counters"][key]


@pytest.mark.parametrize("queries", [(0,), (2,), ()])
def test_unrelated_zero_mass_component_cannot_be_dropped(queries):
    m = dict(cards=[2, 2, 2], evidence={2: 1}, factors=[
        dict(scope=(0,), values=[F(1), F(2)]),
        dict(scope=(1,), values=[F(0), F(0)])])
    assert enumerate_truth(m) is None
    out = execute(m, queries)
    assert out["status"] == "ZERO_EVIDENCE" and out["intervals"] is None


def test_evidence_only_query_still_contracts_unobserved_components():
    m = chain()
    m["evidence"] = {4: 2}
    out = execute(m, (4,))
    assert out["status"] == "CERTIFIED"
    assert out["intervals"][:4] == [None] * 4
    assert out["points"][4] == [F(0), F(0), F(1)]
    assert out["stats"]["counters"]["forward_rows"] > 0


@pytest.mark.parametrize("queries", [(0,), ()])
def test_unqueried_inconsistent_component_requires_global_forward(queries):
    # Neither source is zero: only their contraction reveals zero mass in the
    # component that the query does not mention.
    m = dict(cards=[2, 2], evidence={}, factors=[
        dict(scope=(0,), values=[F(1), F(2)]),
        dict(scope=(1,), values=[F(1), F(0)]),
        dict(scope=(1,), values=[F(0), F(1)])])
    out = execute(m, queries)
    assert out["status"] == "ZERO_EVIDENCE" and out["intervals"] is None
    assert out["stats"]["counters"]["forward_rows"] > 0


def test_sparse_support_and_disconnected_positive_mass():
    m = dict(cards=[3, 3, 2], evidence={}, factors=[
        dict(scope=(1, 0), values=[F(2), F(0), F(0), F(0), F(0), F(0), F(0), F(0), F(7)]),
        dict(scope=(2,), values=[F(3), F(5)])])
    full, out = execute(m), execute(m, (1,))
    truth = enumerate_truth(m)
    assert out["intervals"][1] == full["intervals"][1]
    assert out["intervals"][1][1] == (F(0), F(0))
    assert all(lo <= p <= hi for (lo, hi), p in zip(out["intervals"][1], truth[1]))


@pytest.mark.parametrize("queries", [(False,), (-1,), (5,), (2, 2)])
def test_query_mask_validation_rejects_invalid_ids(queries):
    with pytest.raises(ValueError):
        cex.lower(chain(), list(range(5)), query_variables=queries)


@pytest.mark.parametrize("tail", [[2, 4, 4], [1, 5], [-1], [1], [0, 9]])
def test_kernel_rejects_malformed_query_trailer(tail):
    m = chain()
    words, vals, _ = cex.lower(m, list(range(5)), query_variables=())
    words = words[:-1] + tail
    lib = cex.load(cex.build(deadline=time.monotonic() + 30))
    W, V = (C.c_int64 * len(words))(*words), (C.c_double * len(vals))(*vals)
    N, NE, NL = (C.c_double * sum(m["cards"]))(), (C.c_int64 * 5)(), (C.c_int64 * 5)()
    Z, ZM = (C.c_double * 1)(), (C.c_int64 * 2)()
    CT, reason = (C.c_uint64 * len(cex.COUNTERS))(), C.create_string_buffer(256)
    rc = lib.cex_run(W, len(words), V, len(vals), 64 << 20, time.monotonic() + 10,
                     .25, N, NE, NL, Z, ZM, CT, len(cex.COUNTERS), reason, 256)
    assert rc == 4, reason.value
    assert CT[cex.COUNTERS.index("logical_bytes_at_exit")] == 0


def test_selective_support_decoder_maps_alias_and_fixed_original_rows(monkeypatch):
    m = dict(cards=[2, 2, 2, 2], evidence={}, factors=[
        dict(scope=(0, 1), values=[F(2), F(0), F(0), F(3)]),
        dict(scope=(0,), values=[F(1), F(2)]),
        dict(scope=(2,), values=[F(0), F(1)]),
        dict(scope=(3,), values=[F(4), F(5)])])
    monkeypatch.setattr(native_exact.core, "rss_bytes", lambda: 0)
    monkeypatch.setattr(native_exact, "refine_native_order", lambda m, f, **kw: f)
    seen = []
    original = cex.execute
    def capture(m, order, **kwargs):
        seen.append(kwargs["query_variables"])
        return original(m, order, **kwargs)
    monkeypatch.setattr(cex, "execute", capture)
    out = native_exact.solve(m, deadline=time.monotonic() + 30, cap_bytes=512 << 20,
             configuration={"identity": None, "support_scout": True, "scout_seconds": 2},
             query_variables=(1, 2))
    assert seen == [(0,)]
    assert out["points"][0] is None and out["points"][3] is None
    assert out["points"][2] == [F(0), F(1)]
    truth = enumerate_truth(m)
    assert all(lo <= p <= hi for (lo, hi), p in zip(out["intervals"][1], truth[1]))


def test_fixed_only_decoder_query_keeps_global_forward_without_reverse(monkeypatch):
    m = dict(cards=[2, 2], evidence={}, factors=[
        dict(scope=(0,), values=[F(0), F(3)]),
        dict(scope=(1,), values=[F(4), F(5)])])
    monkeypatch.setattr(native_exact.core, "rss_bytes", lambda: 0)
    monkeypatch.setattr(native_exact, "refine_native_order", lambda m, f, **kw: f)
    out = native_exact.solve(m, deadline=time.monotonic() + 30, cap_bytes=512 << 20,
             configuration={"identity": None, "support_scout": True, "scout_seconds": 2},
             query_variables=(0,))
    assert out["points"] == [[F(0), F(1)], None]
    counter = out["stats"]["components"][0]["stats"]["counters"]
    assert counter["forward_rows"] > 0 and counter["reverse_rows"] == 0
