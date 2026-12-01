"""Source-only fallback is a distinct pre-execution admission transition."""
from fractions import Fraction as F
from pathlib import Path
import time

import pytest

from pgm.algorithms.structural import core, dag, native_exact
from pgm.backends import structural
from pgm.backends.base import AdapterContext
from pgm.contracts import InferenceRequest
from pgm.model.uai import BoundModel, original_inventory
from pgm.policies import automatic


def source_model(normalization_error=False):
    tail = F(8001, 10000) if normalization_error else F(4, 5)
    return dict(cards=[2, 2], evidence={}, factors=[
        dict(scope=(0,), values=[F(1, 2), F(1, 2)]),
        dict(scope=(0, 1), values=[F(7, 10), F(3, 10), F(1, 5), tail])])


def declined():
    return dict(status=native_exact.NO_ADMITTED_NATIVE_PLAN, refusal="FORECAST",
                stats={"native_exact": {"executor_started": False, "selected": None}, "total_s": 0.0})


def bound(model):
    return BoundModel(Path("unread.uai"), model,
                      {"model_sha256": "a" * 64, "evidence_sha256": "b" * 64},
                      original_inventory(model), original_inventory(model, observed=True))


def context(fallback=True):
    deadline = time.monotonic()+10
    return AdapterContext(deadline=deadline, compute_deadline=deadline-.15, epsilon=F(1, 200), delta=F(0), request_delta=F(1, 10**6), seed=1,
        memory_bytes=256 << 20, mode="auto", policy="automatic", structural_route="support",
        configuration={"native_exact": {"identity": None, "source_dag_fallback": fallback}})


def forbidden(*args, **kwargs):
    raise AssertionError("forbidden fallback or execution")


@pytest.mark.parametrize("normalization_error", [False, True])
def test_source_dag_is_bound_to_original_model_and_reports_normalization(monkeypatch, normalization_error):
    m = source_model(normalization_error)
    b, ctx = bound(m), context()
    monkeypatch.setattr(core, "rss_bytes", lambda: 0)
    monkeypatch.setattr(core, "solve", forbidden)
    monkeypatch.setattr(native_exact.cex_executor, "execute", forbidden)
    calls = []
    original_plan, original_execute = dag.plan, dag.execute_plan
    def plan(actual, **kwargs):
        calls.append(("plan", actual, kwargs))
        return original_plan(actual, **kwargs)
    def execute(actual, **kwargs):
        calls.append(("execute", actual, kwargs))
        return original_execute(actual, **kwargs)
    monkeypatch.setattr(dag, "plan", plan)
    monkeypatch.setattr(dag, "execute_plan", execute)
    out = structural.run(b, ctx)
    assert calls[0][1] is m
    assert calls[0][2]["deadline"] <= ctx.compute_deadline < ctx.deadline
    assert calls[1][2]["deadline"] == ctx.compute_deadline
    assert out["mechanism"]["structural_route"] == "source_dag_fallback"
    info = out["mechanism"]["stats"]["source_dag_fallback"]
    assert info["exact_original_model"] is not normalization_error
    expected_kind = "normalized_source_dag_with_checked_model_error" if normalization_error else "exact_source_dag"
    assert out["mechanism"]["inference_kind"] == expected_kind
    truth = core.brute_force(m)
    assert all(F(r["lo"]) <= truth[r["var"]][r["state"]] <= F(r["hi"]) for r in out["answers"])
    assert {r["guarantee"] for r in out["answers"]} == {"DETERMINISTIC" if normalization_error else "EXACT"}


def test_newly_inserted_support_scout_does_not_enable_source_dag():
    meta = dict(cards=[2, 2], evidence={}, max_effective_arity=3,
                native_forecast=None, support_reduction_hint=True,
                pairwise_forest=False, binary_pairwise_bipartite=False)
    choices = automatic.candidates(meta, InferenceRequest("fixture.uai"), 10)
    packet = choices[0]["configuration"]["native_exact"]
    assert packet["support_scout"] is True and packet["source_dag_fallback"] is False


def test_preexisting_early_structural_retains_bounded_source_fallback():
    meta = dict(cards=[2, 2], evidence={}, max_effective_arity=3,
        native_forecast=dict(order=[0, 1], sum_product=100_000_000, native_bytes_estimate=1 << 20),
        support_reduction_hint=False, pairwise_forest=False, binary_pairwise_bipartite=False)
    choices = automatic.candidates(meta, InferenceRequest("fixture.uai"), 10)
    assert choices[0]["backend"] == "structural" and choices[0]["allowance_fraction"] == .25
    packet = choices[0]["configuration"]["native_exact"]
    assert packet["identity"] is None and packet["support_scout"] is False and packet["source_dag_fallback"] is True


@pytest.mark.parametrize("status", ["REFUSED", "ZERO_EVIDENCE"])
def test_adapter_never_falls_back_after_native_refusal_or_zero(monkeypatch, status):
    result = dict(status=status, refusal="WIDTH", stats={"native_exact": {"executor_started": True}})
    monkeypatch.setattr(native_exact, "solve", lambda *args, **kwargs: result)
    monkeypatch.setattr(native_exact, "source_dag_fallback", forbidden)
    out = structural.run(bound(source_model()), context())
    assert out["answers"] == []
    assert out["outcome"] == ("ZERO_EVIDENCE" if status == "ZERO_EVIDENCE" else "WIDTH")


def test_adapter_respects_disabled_source_fallback(monkeypatch):
    monkeypatch.setattr(native_exact, "solve", lambda *args, **kwargs: declined())
    monkeypatch.setattr(native_exact, "source_dag_fallback", forbidden)
    out = structural.run(bound(source_model()), context(False))
    assert out["outcome"] == "FORECAST" and out["answers"] == []


@pytest.mark.parametrize("started", [True, None])
def test_wrapper_requires_positive_evidence_that_native_never_started(started):
    result = declined()
    result["stats"]["native_exact"]["executor_started"] = started
    with pytest.raises(ValueError, match="pre-execution"):
        native_exact.source_dag_fallback(source_model(), deadline=time.monotonic()+10,
            cap_bytes=256 << 20, epsilon=F(1, 200), native_result=result)


def test_source_fallback_refuses_before_planning_without_rss_headroom(monkeypatch):
    monkeypatch.setattr(core, "rss_bytes", lambda: 256 << 20)
    monkeypatch.setattr(dag, "plan", forbidden)
    out = native_exact.source_dag_fallback(source_model(), deadline=time.monotonic()+10,
        cap_bytes=256 << 20, epsilon=F(1, 200), native_result=declined())
    assert out["status"] == "REFUSED" and out["refusal"] == "MEMORY"


def test_source_planning_expiry_is_typed_and_never_executes(monkeypatch):
    monkeypatch.setattr(core, "rss_bytes", lambda: 0)
    def expire(*args, **kwargs):
        raise dag.Deadline("injected source planning expiry")
    monkeypatch.setattr(dag, "plan", expire)
    monkeypatch.setattr(dag, "execute_plan", forbidden)
    out = native_exact.source_dag_fallback(source_model(), deadline=time.monotonic()+10,
        cap_bytes=256 << 20, epsilon=F(1, 200), native_result=declined())
    assert out["status"] == "REFUSED" and out["refusal"] == "DEADLINE"


def test_valid_normalized_dag_enclosure_wider_than_request_is_typed(monkeypatch):
    monkeypatch.setattr(core, "rss_bytes", lambda: 0)
    original_plan = dag.plan
    # Exercise the publication boundary independently: emulate a retained
    # constructor with its own looser planning tolerance, using a real tiny DAG.
    def fixed_tolerance_plan(model, *, deadline, epsilon):
        return original_plan(model, deadline=deadline, epsilon=F(1, 200))
    monkeypatch.setattr(dag, "plan", fixed_tolerance_plan)
    out = native_exact.source_dag_fallback(source_model(True), deadline=time.monotonic()+10,
        cap_bytes=256 << 20, epsilon=F(1, 1_000_000), native_result=declined())
    assert out["status"] == "REFUSED" and out["refusal"] == "WIDTH"
    assert out["intervals"] is None


def test_invalid_dag_certificate_geometry_remains_an_assertion(monkeypatch):
    monkeypatch.setattr(core, "rss_bytes", lambda: 0)
    original_execute = dag.execute_plan
    def invalid(plan, *, deadline):
        result = original_execute(plan, deadline=deadline)
        point = result["points"][0][0]
        result["intervals"][0][0] = (point+F(1, 100), point)
        return result
    monkeypatch.setattr(dag, "execute_plan", invalid)
    with pytest.raises(AssertionError):
        native_exact.source_dag_fallback(source_model(), deadline=time.monotonic()+10,
            cap_bytes=256 << 20, epsilon=F(1, 200), native_result=declined())
