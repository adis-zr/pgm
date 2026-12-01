"""The common planning boundary binds capabilities and forecasts to a query.

These controls exercise admission without invoking a solver, a native kernel,
or a wall-clock benchmark. Scheduling choices remain the existing policies'.
"""
from copy import deepcopy
from fractions import Fraction
import json
from types import SimpleNamespace

import pytest

from pgm._policy_api import InferenceRequest
from pgm import policies
from pgm.planning.decisions import validate_plan
from pgm.planning.features import PlanningRefused


def problem(queries=((0, 1),), **changes):
    fields = dict(fingerprint="a" * 64, queries=queries,
                  query_variables=None if queries is None else tuple(sorted({v for v, _ in queries})),
                  descriptor_charge_bytes=8192)
    fields.update(changes)
    return SimpleNamespace(**fields)


def request(**changes):
    fields = dict(policy="automatic", budget=20, memory_mib=256,
                  queries=((0, 1),))
    fields.update(changes)
    return InferenceRequest("unused.uai", **fields)


def metadata(**changes):
    fields = dict(cards=[2, 2, 2], evidence={}, n_factors=3, source_entries=12,
                  max_effective_arity=2, hard_zero_entries=0,
                  pairwise_forest=False, forest_factor_graph=False,
                  effective_pairwise=True, binary_pairwise=True,
                  binary_pairwise_bipartite=False, stream_native_admissible=False,
                  native_forecast=None, native_forecast_memory_bytes=None,
                  inspection_memory_estimate_bytes=4096)
    fields.update(changes)
    return fields


def choice(name="block", **changes):
    fields = dict(backend=name, reason="existing fixed rule",
                  allowance_fraction=1.0, structural_route="auto")
    fields.update(changes)
    return fields


def validate(choices, *, meta=None, query_problem=None, contract=None, **kwargs):
    return validate_plan(metadata() if meta is None else meta,
                         problem() if query_problem is None else query_problem,
                         request() if contract is None else contract, choices,
                         remaining=kwargs.get("remaining", 10), deadline=kwargs.get("deadline", float("inf")))


@pytest.mark.parametrize("policy", policies.names())
@pytest.mark.parametrize("mode", ("auto", "deterministic", "exact"))
@pytest.mark.parametrize("kind", ("forest", "stream", "native", "refused", "scout"))
def test_existing_policy_order_configuration_and_allowances_are_preserved(policy, mode, kind):
    req = request(policy=policy, mode=mode)
    meta = metadata()
    if kind == "forest":
        meta.update(pairwise_forest=True, forest_factor_graph=True)
    elif kind == "stream":
        meta.update(binary_pairwise_bipartite=True, stream_native_admissible=True,
                    bipartition_sizes=[[1, 2]], stream_work=100,
                    stream_native_memory_bytes=4096)
    elif kind == "native":
        meta["native_forecast"] = dict(sum_product=50, native_bytes_estimate=4096, order=[0, 1, 2])
    elif kind == "refused":
        meta["physical_volume_refusal"] = "MEMORY: optional construction unavailable"
    else:
        meta.update(support_reduction_hint=True, hard_zero_entries=3)
    originals = policies.get(policy).candidates(meta, req, 10)
    before = deepcopy(originals)
    result = validate(originals, meta=meta, contract=req)
    assert originals == before
    assert [{k: v for k, v in c.items() if k != "planning_evidence"} for c in result] == before
    assert [c["backend"] for c in result] == [c["backend"] for c in originals]
    assert all(c["planning_evidence"]["order"] == i for i, c in enumerate(result))
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("fraction", (0, -1, 1.01, True, None, float("nan"), float("inf")))
def test_invalid_allowance_cannot_reach_dispatch(fraction):
    with pytest.raises(PlanningRefused, match="allowance fraction") as caught:
        validate([choice(allowance_fraction=fraction)])
    assert caught.value.kind == "INVALID_PLAN"


@pytest.mark.parametrize("name", ("cqr", "h4", "not-a-backend", None))
def test_specialists_and_unregistered_backends_are_not_generic_candidates(name):
    with pytest.raises(PlanningRefused, match="selectable"):
        validate([choice(name)])


def test_accepted_reference_cannot_silently_acquire_another_backend():
    with pytest.raises(PlanningRefused, match="selectable"):
        validate([choice("structural")], contract=request(policy="accepted"))


def test_backend_cannot_respend_its_prospective_failure_budget():
    with pytest.raises(PlanningRefused, match="twice"):
        validate([choice(), choice()])


@pytest.mark.parametrize("mode,delta", (("exact", "1/100"), ("deterministic", "1/100"), ("auto", "0")))
def test_pac_only_backend_cannot_relax_a_contract(mode, delta):
    with pytest.raises(PlanningRefused, match="PAC-permitted"):
        validate([choice("response")], contract=request(mode=mode, delta=delta))


def test_prescribed_risk_is_reported_without_redistribution():
    result = validate([choice("block"), choice("quotient")], contract=request(delta="1/100"))
    assert [c["planning_evidence"]["prospective_delta"] for c in result] == ["1/200", "1/400"]
    # The unused response allocation is not moved to either executed method.
    assert sum(Fraction(c["planning_evidence"]["prospective_delta"]) for c in result) == Fraction(3, 400)


def test_bad_risk_policy_is_refused_before_dispatch(monkeypatch):
    monkeypatch.setattr(policies.automatic, "risk_allocation", lambda req: {"block": req.delta * 2})
    with pytest.raises(PlanningRefused, match="risk allocations exceed"):
        validate([choice()])


@pytest.mark.parametrize("route", ("unknown", [], None))
def test_bad_routes_have_typed_refusals(route):
    with pytest.raises(PlanningRefused, match="route"):
        validate([choice("structural", structural_route=route)])


def test_nonstructural_backend_cannot_claim_projected_route():
    with pytest.raises(PlanningRefused, match="route"):
        validate([choice("block", structural_route="stream")])


def projected(mask):
    forecast = dict(query_variables=mask, projected_scheduling_units=30,
                    native_memory_bytes=1024, native_admissible=True)
    return choice("structural", structural_route="stream", configuration=dict(
        query_stream_projection=True, query_stream_forecast=forecast))


def native(mask):
    return choice("structural", structural_route="support", configuration=dict(
        native_exact=dict(identity=dict(query_variables=mask, sum_product=30,
                                       native_bytes_estimate=1024, order=[0, 1, 2]),
                          support_scout=False, scout_seconds=0,
                          rows_per_second=20_000_000, source_dag_fallback=False)))


@pytest.mark.parametrize("constructor", (projected, native))
def test_query_discount_cannot_be_borrowed_from_another_query(constructor):
    with pytest.raises(PlanningRefused, match="different query"):
        validate([constructor([1])])
    admitted = validate([constructor([0])])
    assert admitted[0]["planning_evidence"]["problem_fingerprint"] == "a" * 64


@pytest.mark.parametrize("queries", (None, (), ((0, 1),)))
def test_full_work_native_estimate_remains_available_for_every_query(queries):
    assert validate([native(None)], query_problem=problem(queries), contract=request(queries=queries))


def test_empty_query_discount_is_not_confused_with_all_marginals():
    assert validate([projected([])], query_problem=problem(()), contract=request(queries=()))
    with pytest.raises(PlanningRefused, match="different query"):
        validate([projected([])])


def test_projection_requires_explicit_mask_and_nonexact_contract():
    with pytest.raises(PlanningRefused, match="must name"):
        validate([projected(None)])
    with pytest.raises(PlanningRefused, match="incompatible"):
        validate([projected([0])], contract=request(mode="exact"))


def test_optional_forecast_refusal_retains_unpriced_fallbacks():
    meta = metadata(physical_volume_refusal="DEADLINE", native_forecast=None)
    result = validate([choice("block"), choice("quotient"), choice("structural")], meta=meta)
    assert len(result) == 3
    assert all(c["planning_evidence"]["forecasts"]["total_seconds"] is None for c in result)
    assert all(c["planning_evidence"]["forecasts"]["solve_units"] is None for c in result)


def test_facts_and_estimates_never_become_a_numerical_certificate():
    info = validate([native([0])], meta=metadata(hard_zero_entries=9))[0]["planning_evidence"]
    assert info["observed_facts"]["source_zeros_imply_sparse_intermediates"] is False
    assert info["minimum_treewidth"] is None
    assert info["guarantees_require_execution_certificate"] is True
    assert info["forecasts"]["total_seconds"] is None
    assert info["forecasts"]["work_only_seconds"] == 30 / 20_000_000
    assert "global positive mass and normalization" in info["execution_checks"]
    assert info["publication_guarantees"] == ["EXACT", "DETERMINISTIC"]


def test_quotient_distinguishes_exact_query_work_from_full_statistical_inventory():
    info = validate([choice("quotient")])[0]["planning_evidence"]
    assert info["query_work"].startswith("requested ancestral response construction and recovery")
    assert "statistical quotient/PAC work retains the full response inventory" in info["query_work"]
    assert "global model obligations retained" in info["query_work"]
    assert info["forecasts"]["solve_units"] is None
    assert info["forecasts"]["total_seconds"] is None


def test_decision_memory_is_additional_to_retained_inspection_and_problem():
    req = request(memory_mib=1)
    meta = metadata(inspection_memory_estimate_bytes=(1 << 20) - 8192)
    with pytest.raises(PlanningRefused, match="headroom") as caught:
        validate([choice()], meta=meta, contract=req)
    assert caught.value.kind == "MEMORY"
    assert caught.value.metadata is meta


def test_expired_plan_fails_before_allocating_evidence(monkeypatch):
    monkeypatch.setattr("pgm.planning.decisions.time.monotonic", lambda: 10)
    with pytest.raises(PlanningRefused) as caught:
        validate([choice()], deadline=9)
    assert caught.value.kind == "DEADLINE"


def test_expiry_during_validation_suppresses_the_whole_plan(monkeypatch):
    times = iter([0, 0, 11])
    monkeypatch.setattr("pgm.planning.decisions.time.monotonic", lambda: next(times))
    with pytest.raises(PlanningRefused) as caught:
        validate([choice()], deadline=10)
    assert caught.value.kind == "DEADLINE"


def test_nonfinite_estimates_are_unknown_and_json_safe():
    candidate = native([0])
    candidate["configuration"]["native_exact"]["identity"]["sum_product"] = float("inf")
    evidence = validate([candidate])[0]["planning_evidence"]
    assert evidence["forecasts"]["solve_units"] is None
    json.dumps(evidence, allow_nan=False)
