"""Automatic dispatch preserves incumbent allowance and prospective guarantee rules."""
from fractions import Fraction

import pytest

from pgm import policies
from pgm.contracts import InferenceRequest
from pgm._policy_api import InferenceRequest as ReferenceRequest
from pgm.policies import automatic, experimental


def metadata(*, cardinality=2, arity=3, work=100, memory=1 << 20):
    return dict(cards=[cardinality] * 4, evidence={}, max_effective_arity=arity,
                native_forecast=dict(order=list(range(4)), sum_product=work, native_bytes_estimate=memory),
                pairwise_forest=False, binary_pairwise_bipartite=False,
                hard_zero_entries=0)


def request(mode="auto"):
    return ReferenceRequest("unused.uai", budget=20, memory_mib=256,
                            mode=mode, policy="experimental")


@pytest.mark.parametrize("mode", ["auto", "deterministic", "exact"])
def test_affordable_binary_higher_arity_gets_bounded_structural_attempt(mode):
    meta, req = metadata(), request(mode)
    old = experimental.candidates(meta, req, 10)
    new = automatic.candidates(meta, req, 10)
    assert [c["backend"] for c in old] == ["block", "quotient", "structural"]
    assert [c["backend"] for c in new] == ["structural", "block", "quotient"]
    assert new[0]["allowance_fraction"] == Fraction(1, 4)
    assert new[0]["structural_route"] == ("auto" if mode == "exact" else "support")
    assert new[1:] == old[:2]
    if mode != "exact":
        assert new[0]["configuration"]["native_exact"]["identity"] == meta["native_forecast"]
    else:
        assert "configuration" not in new[0]


@pytest.mark.parametrize("work,memory", [
    (200_000_001, 1 << 20), (100, (256 << 20) + 1),
    (None, 1 << 20), (100, None), (None, None),
])
def test_unavailable_forecasts_preserve_the_prior_fallbacks(work, memory):
    meta, req = metadata(work=work, memory=memory), request()
    assert automatic.candidates(meta, req, 10) == experimental.candidates(meta, req, 10)


@pytest.mark.parametrize("cardinality,arity,forest,stream", [
    (3, 3, False, False), (3, 2, False, False),
    (2, 2, False, False), (2, 2, True, False),
    (2, 2, False, True), (3, 2, True, False),
])
def test_existing_early_routes_keep_their_order_and_allowances(cardinality, arity, forest, stream):
    meta, req = metadata(cardinality=cardinality, arity=arity), request()
    meta.update(pairwise_forest=forest, binary_pairwise_bipartite=stream,
                bipartition_sizes=[[2, 2]] if stream else [])
    actual, prior = automatic.candidates(meta, req, 10), experimental.candidates(meta, req, 10)
    if forest or stream:
        assert actual == prior
    else:
        assert actual[0]["backend"] == prior[0]["backend"] == "structural"
        assert actual[0]["allowance_fraction"] == prior[0]["allowance_fraction"]
        assert actual[0]["structural_route"] == "support"
        assert actual[0]["configuration"]["native_exact"]["identity"] == meta["native_forecast"]
        assert actual[1:] == prior[1:]


def test_work_and_memory_boundaries_use_the_actual_attempt_allowance():
    # The compiled-native price owns structural computation, after parent and
    # worker return allowances; the forecast uses integer physical work units.
    # The quarter share now targets compute time; two explicit return owners
    # enlarge its wall allowance, bounded by the original remaining deadline.
    net = automatic._compute_share(10, .25)
    meta = metadata(work=int(automatic.NATIVE_ROWS_PER_SECOND * net), memory=256 << 20)
    first = automatic.candidates(meta, request(), 10)[0]
    assert first["backend"] == "structural" and first["allowance_fraction"] == 0.25
    assert first["configuration"]["native_exact"]["identity"] == meta["native_forecast"]
    meta["native_forecast"]["sum_product"] += 1
    choices = automatic.candidates(meta, request(), 10)
    assert choices[0]["backend"] == "structural"
    packet = choices[0]["configuration"]["native_exact"]
    assert packet["identity"] is None and packet["source_dag_fallback"] is True
    assert choices[0]["allowance_fraction"] == 0.25


def test_automatic_default_keeps_the_measured_risk_allocation():
    assert policies.DEFAULT_POLICY == "automatic"
    assert policies.get("automatic") is automatic
    assert automatic.VERSION != experimental.VERSION
    assert automatic.NATIVE_ROWS_PER_SECOND == experimental.NATIVE_ROWS_PER_SECOND
    assert automatic.risk_allocation(request()) == experimental.risk_allocation(request())
    assert sum(automatic.risk_allocation(request()).values()) == request().delta
    assert automatic.record()["policy"] == "automatic"


@pytest.mark.parametrize("mode", ["auto", "deterministic", "exact"])
@pytest.mark.parametrize("work,memory", [
    (200_000_001, 1 << 20), (100, (256 << 20) + 1),
    (None, 1 << 20), (100, None), (None, None),
])
def test_unknown_compression_quality_does_not_preempt_incumbent(mode, work, memory):
    meta, req = metadata(cardinality=4, work=work, memory=memory), request(mode)
    prior = experimental.candidates(meta, req, 10)
    actual = automatic.candidates(meta, req, 10)
    assert [choice["backend"] for choice in prior] == ["quotient", "block", "structural"]
    assert [choice["backend"] for choice in actual] == ["block", "quotient", "structural"]
    # The incumbent keeps its whole available allowance; a completed result
    # stops dispatch.  An early refusal leaves the ordinary quotient fallback.
    assert actual[0] == prior[1]
    assert actual[0]["allowance_fraction"] == 1.0
    assert actual[1]["allowance_fraction"] == 1.0
    assert actual[2] == prior[2]


@pytest.mark.parametrize("early", ["forest", "stream", "response"])
def test_deferral_keeps_existing_structural_and_response_precedence(early):
    meta, req = metadata(cardinality=4, arity=2, work=None, memory=None), request()
    if early == "forest":
        meta["pairwise_forest"] = True
    elif early == "stream":
        meta.update(cards=[2] * 4, binary_pairwise_bipartite=True,
                    bipartition_sizes=[[2, 2]])
    prior = experimental.candidates(meta, req, 10)
    actual = automatic.candidates(meta, req, 10)
    assert actual[0] == prior[0]
    assert actual[0]["backend"] == ("response" if early == "response" else "structural")
    names = [choice["backend"] for choice in actual]
    assert names.index("block") < names.index("quotient")
    assert len(names) == len(set(names))
    assert actual[names.index("quotient")]["allowance_fraction"] == 1.0


def test_dispatch_uses_features_not_model_identity_or_exposure():
    meta = metadata(cardinality=4, work=None, memory=None)
    observed = InferenceRequest("exposed/development_seen.uai")
    unseen = InferenceRequest("holdout/new_task.uai")
    assert automatic.candidates(meta, observed, 10) == automatic.candidates(meta, unseen, 10)
    changed_metadata = dict(meta, task="a_different_name", exposure_status="unseen",
                            binding=dict(model_sha256="changed", evidence_sha256="changed"))
    assert automatic.candidates(meta, observed, 10) == automatic.candidates(changed_metadata, unseen, 10)


@pytest.mark.parametrize("remaining,expected", [(20, 0.5), (4, 0.2), (0.1, 0.005)])
def test_proved_support_hint_admits_only_a_bounded_scout(remaining, expected):
    meta = metadata(work=None, memory=None)
    meta["support_reduction_hint"] = True
    choices = automatic.candidates(meta, request(), remaining)
    assert [c["backend"] for c in choices] == ["structural", "block", "quotient"]
    packet = choices[0]["configuration"]["native_exact"]
    assert packet["identity"] is None
    assert packet["support_scout"] is True
    assert packet["scout_seconds"] == pytest.approx(expected)
    assert packet["scout_seconds"] <= remaining * choices[0]["allowance_fraction"]
    assert choices[1]["allowance_fraction"] == 1.0


def test_hard_zeros_alone_do_not_preempt_the_incumbent():
    meta = metadata(work=None, memory=None)
    meta.update(hard_zero_entries=100, zero_fraction=0.99, support_reduction_hint=False)
    first = automatic.candidates(meta, request(), 20)[0]
    assert first["backend"] == "block"


def test_native_plan_requires_an_explicit_order_and_exact_mode_keeps_rational_path():
    meta = metadata()
    meta["native_forecast"].pop("order")
    first = automatic.candidates(meta, request(), 20)[0]
    assert first["backend"] == "structural"
    assert first["configuration"]["native_exact"]["identity"] is None
    assert first["configuration"]["native_exact"]["source_dag_fallback"] is True
    meta["support_reduction_hint"] = True
    exact = automatic.candidates(meta, request("exact"), 20)
    assert all("native_exact" not in choice.get("configuration", {}) for choice in exact)


def test_native_dispatch_is_independent_of_names_and_source_bindings():
    meta = metadata()
    meta["support_reduction_hint"] = True
    renamed = dict(meta, task="different", exposure_status="unseen", binding={"model_sha256": "foreign"})
    original_request = InferenceRequest("exposed/original.uai")
    renamed_request = InferenceRequest("unseen/renamed.uai")
    assert automatic.candidates(meta, original_request, 20) == automatic.candidates(renamed, renamed_request, 20)
