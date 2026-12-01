"""Automatic physical admission executes the admitted kind of work."""
from fractions import Fraction as F
from pathlib import Path
import time

import pytest

from pgm.algorithms.structural import closure_scout, core, native_exact
from pgm.backends import structural
from pgm.backends.base import AdapterContext
from pgm.model.uai import BoundModel, original_inventory


def model():
    return dict(cards=[2, 2], evidence={}, factors=[
        dict(scope=(0, 1), values=[F(1, 3), F(2, 5), F(7, 11), F(1, 17)])])


def forecast(m, work=1000, memory=1 << 20):
    return dict(order=[v for v in range(len(m["cards"])) if v not in m["evidence"]],
                sum_product=work, native_bytes_estimate=memory)


def exact_reference(m):
    points = core.brute_force(m)
    return dict(status="CERTIFIED", intervals=[[(p, p) for p in row] for row in points],
                points=points, stats={"reference": True}, certificate={"test_reference": True})


def forbidden(*args, **kwargs):
    raise AssertionError("this route must not execute")


@pytest.fixture(autouse=True)
def fixed_order_for_dispatch_tests(monkeypatch):
    # These are dispatch/recovery controls; symbolic order competition has its
    # own controls and must not change this fixture's admitted order.
    monkeypatch.setattr(native_exact, "refine_native_order", lambda model, incumbent, **kwargs: incumbent)


def test_native_packet_executes_its_order_without_legacy_discovery(monkeypatch):
    m = model()
    admitted = forecast(m)
    admitted["order"] = [1, 0]
    calls = []
    monkeypatch.setattr(core, "solve", forbidden)
    monkeypatch.setattr(closure_scout, "reduce", forbidden)
    def execute(actual, order, **kwargs):
        calls.append((actual, order, kwargs))
        return exact_reference(actual)
    monkeypatch.setattr(native_exact.cex_executor, "execute", execute)
    out = native_exact.solve(m, deadline=time.monotonic()+10, cap_bytes=256 << 20,
                             configuration={"identity": admitted})
    assert calls[0][0] is m and calls[0][1] == [1, 0]
    assert out["stats"]["native_exact"]["selected"] == "identity_native"
    assert out["points"] == core.brute_force(m)


def test_refused_optional_scout_retains_admitted_identity(monkeypatch):
    m = model()
    monkeypatch.setattr(core, "rss_bytes", lambda: 0)
    def expire(*args, **kwargs):
        raise TimeoutError("injected optional scout expiry")
    monkeypatch.setattr(closure_scout, "reduce", expire)
    monkeypatch.setattr(native_exact.cex_executor, "execute", lambda m, order, **kw: exact_reference(m))
    out = native_exact.solve(m, deadline=time.monotonic()+10, cap_bytes=256 << 20,
                             configuration={"identity": forecast(m), "support_scout": True, "scout_seconds": .5})
    trace = out["stats"]["native_exact"]
    assert trace["selected"] == "identity_native"
    assert trace["scout"]["kind"] == "DEADLINE"


def test_unaffordable_reduced_plan_does_not_start_inference(monkeypatch):
    m = model()
    monkeypatch.setattr(core, "rss_bytes", lambda: 0)
    monkeypatch.setattr(native_exact, "forecast_model", lambda m, **kw: forecast(m, work=10**30))
    monkeypatch.setattr(native_exact.cex_executor, "execute", forbidden)
    out = native_exact.solve(m, deadline=time.monotonic()+10, cap_bytes=256 << 20,
                             configuration={"identity": None, "support_scout": True, "scout_seconds": .5})
    assert out["status"] == native_exact.NO_ADMITTED_NATIVE_PLAN and out["refusal"] == "FORECAST"
    assert out["stats"]["native_exact"]["scout"]["status"] == "NOT_ADMITTED"


def test_scout_lifts_weighted_alias_and_fixed_states(monkeypatch):
    m = dict(cards=[2, 2, 2], evidence={}, factors=[
        dict(scope=(0, 1), values=[F(2), F(0), F(0), F(3)]),
        dict(scope=(0,), values=[F(1), F(2)]),
        dict(scope=(2,), values=[F(0), F(1)])])
    calls = []
    monkeypatch.setattr(core, "rss_bytes", lambda: 0)
    def execute(actual, order, **kwargs):
        calls.append(actual)
        return exact_reference(actual)
    monkeypatch.setattr(native_exact.cex_executor, "execute", execute)
    out = native_exact.solve(m, deadline=time.monotonic()+10, cap_bytes=256 << 20,
                             configuration={"identity": forecast(m), "support_scout": True, "scout_seconds": .5})
    assert calls[0]["cards"] == [2]
    assert out["stats"]["native_exact"]["selected"] == "reduced_native"
    assert out["points"] == core.brute_force(m) == [[F(1, 4), F(3, 4)], [F(1, 4), F(3, 4)], [F(0), F(1)]]


def test_all_fixed_scout_is_a_positive_exact_witness(monkeypatch):
    m = dict(cards=[2], evidence={}, factors=[dict(scope=(0,), values=[F(0), F(3)])])
    monkeypatch.setattr(core, "rss_bytes", lambda: 0)
    monkeypatch.setattr(native_exact.cex_executor, "execute", forbidden)
    out = native_exact.solve(m, deadline=time.monotonic()+10, cap_bytes=256 << 20,
                             configuration={"identity": None, "support_scout": True, "scout_seconds": .5})
    assert out["points"] == [[F(0), F(1)]]
    assert out["stats"]["native_exact"]["selected"] == "support_reduction_exact"


@pytest.mark.parametrize("bad_order", [[0, 0], [0], [1, 2], [False, 1]])
def test_invalid_admitted_order_fails_closed_without_executor(monkeypatch, bad_order):
    m = model()
    f = forecast(m)
    f["order"] = bad_order
    monkeypatch.setattr(native_exact.cex_executor, "execute", forbidden)
    out = native_exact.solve(m, deadline=time.monotonic()+10, cap_bytes=256 << 20,
                             configuration={"identity": f})
    assert out["status"] == native_exact.NO_ADMITTED_NATIVE_PLAN and out["intervals"] is None


def test_native_numerical_refusal_does_not_start_rational_fallback(monkeypatch):
    m = model()
    def refuse(*args, **kwargs):
        raise native_exact.cex_executor.Stop("WIDTH", "injected checked width refusal", {})
    monkeypatch.setattr(native_exact.cex_executor, "execute", refuse)
    monkeypatch.setattr(core, "solve", forbidden)
    out = native_exact.solve(m, deadline=time.monotonic()+10, cap_bytes=256 << 20,
                             configuration={"identity": forecast(m)})
    assert out["status"] == "REFUSED" and out["refusal"] == "WIDTH"


@pytest.mark.parametrize("failure,kind", [
    (native_exact.PlanningRefused("MEMORY", "injected graph admission"), "MEMORY"),
    (TimeoutError("injected order expiry"), "DEADLINE"),
    (MemoryError("injected order allocation"), "MEMORY"),
])
def test_optional_order_refinement_refusal_retains_admitted_plan(monkeypatch, failure, kind):
    m = model()
    def refuse(*args, **kwargs):
        raise failure
    monkeypatch.setattr(native_exact, "refine_native_order", refuse)
    monkeypatch.setattr(native_exact.cex_executor, "execute", lambda m, order, **kwargs: exact_reference(m))
    out = native_exact.solve(m, deadline=time.monotonic()+10, cap_bytes=256 << 20,
                             configuration={"identity": forecast(m)})
    assert out["points"] == core.brute_force(m)
    trace = out["stats"]["native_exact"]
    assert trace["selected"] == "identity_native" and trace["executor_started"] is True
    assert trace["order_refinement"]["kind"] == kind


def test_exact_mode_retains_legacy_route(monkeypatch):
    m = model()
    b = BoundModel(Path("unused.uai"), m,
                   {"model_sha256": "a" * 64, "evidence_sha256": "b" * 64},
                   original_inventory(m), original_inventory(m, observed=True))
    monkeypatch.setattr(native_exact, "solve", forbidden)
    calls = []
    def legacy(actual, **kwargs):
        calls.append(kwargs)
        return exact_reference(actual)
    monkeypatch.setattr(core, "solve", legacy)
    deadline = time.monotonic()+10
    context = AdapterContext(deadline=deadline, compute_deadline=deadline-.15, epsilon=F(1, 200), delta=F(0), seed=1,
                             memory_bytes=256 << 20, mode="exact", policy="automatic",
                             configuration={"native_exact": {"identity": forecast(m)}})
    out = structural.run(b, context)
    assert calls == [{"deadline": context.compute_deadline, "publication_deadline": context.deadline, "route": "auto"}]
    assert context.compute_deadline < context.deadline
    assert all(r["guarantee"] == "EXACT" for r in out["answers"])


def test_native_exact_contains_independent_tiny_truth():
    m = model()
    out = native_exact.solve(m, deadline=time.monotonic()+20, cap_bytes=512 << 20,
                             configuration={"identity": forecast(m)})
    assert out["status"] == "CERTIFIED"
    for bounds, truth in zip(out["intervals"], core.brute_force(m)):
        assert all(lo <= p <= hi for (lo, hi), p in zip(bounds, truth))
    assert out["certificate"]["method"] == "compiled_nonnegative_bucket_contraction_all_singleton_reverse"
