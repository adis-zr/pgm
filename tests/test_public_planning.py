"""Tiny correctness and refusal tests, not performance benchmark inputs."""
import hashlib
from pathlib import Path
import sys
import time

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pgm.planning import PlanningRefused, inspect_model


def model(tmp_path, text, evidence=None):
    path = tmp_path / "tiny.uai"
    path.write_text(text)
    if evidence is not None:
        Path(str(path)+".evid").write_text(evidence)
    return path


def test_pairwise_forest_inventory_binding(tmp_path):
    p = model(tmp_path, "MARKOV\n3\n2 2 2\n2\n2 0 1\n2 1 2\n4\n1 2 3 4\n4\n1 1 1 1\n", "1 0 1\n")
    r = inspect_model(p)
    assert r["pairwise_forest"] and r["forest_factor_graph"]
    assert r["binary_pairwise_bipartite"] and r["bipartition_sizes"] == [[1, 1]]
    assert len(r["inventory"]) == 6 and len(r["unobserved_inventory"]) == 4
    assert r["binding"]["model_sha256"] == hashlib.sha256(p.read_bytes()).hexdigest()
    assert r["binding"]["evidence_sha256"] == hashlib.sha256(b"1 0 1\n").hexdigest()


def test_cycle_and_duplicate_pair_factors(tmp_path):
    p = model(tmp_path, "MARKOV 3 2 2 2 3 2 0 1 2 1 2 2 2 0 4 1 1 1 1 4 1 1 1 1 4 1 1 1 1")
    r = inspect_model(p)
    assert not r["pairwise_forest"] and not r["binary_pairwise_bipartite"]
    p = model(tmp_path, "MARKOV 2 2 2 2 2 0 1 2 1 0 4 1 1 1 1 4 1 1 1 1")
    r = inspect_model(p)
    assert r["pairwise_forest"] and not r["forest_factor_graph"]
    assert r["binary_pairwise_bipartite"]


def test_tiny_positive_is_not_zero(tmp_path):
    p = model(tmp_path, "MARKOV 1 2 1 1 0 2 1e-100000 -0.000e-30")
    r = inspect_model(p)
    assert r["hard_zero_entries"] == 1 and r["zero_fraction"] == 0.5
    assert r["binding"]["evidence_sha256"] == hashlib.sha256(b"0").hexdigest()


@pytest.mark.parametrize("values", ["-1 1", "1/0 1", "NaN 1", "1e999999999999999 1"])
def test_invalid_numeric_tokens(tmp_path, values):
    p = model(tmp_path, "MARKOV 1 2 1 1 0 2 " + values)
    with pytest.raises(PlanningRefused) as error:
        inspect_model(p)
    assert error.value.kind in ("INVALID_TASK", "BITS")
    assert error.value.inventory == [(0, 0), (0, 1)]


def test_deadline_and_memory_refuse_before_inventory(tmp_path):
    p = model(tmp_path, "MARKOV 1 2 0")
    with pytest.raises(PlanningRefused) as error:
        inspect_model(p, deadline=time.monotonic()-1)
    assert error.value.kind == "DEADLINE"
    with pytest.raises(PlanningRefused) as error:
        inspect_model(p, memory_bytes=1000)
    assert error.value.kind == "MEMORY"


def test_higher_arity_forest_is_not_legacy_forest(tmp_path):
    p = model(tmp_path, "MARKOV 3 2 2 2 1 3 0 1 2 8 " + "1 "*8)
    r = inspect_model(p)
    assert r["forest_factor_graph"] and not r["pairwise_forest"]
    assert not r["binary_pairwise_bipartite"]


def test_optional_forecast_refusal_keeps_valid_metadata(tmp_path, monkeypatch):
    import pgm.planning as planning
    p = model(tmp_path, "MARKOV 1 2 0")
    def refuse(*args):
        raise PlanningRefused("MEMORY", "injected optional graph refusal")
    monkeypatch.setattr(planning.features, "_forecast", refuse)   # the inspector lives in pgm.planning.features (consolidation step 1)
    r = planning.inspect_model(p)
    assert r["cards"] == [2] and r["physical_volume"] is None
    assert r["forecast_refusal"]["kind"] == "MEMORY"


def test_table_shape_and_trailing_tokens(tmp_path):
    for source in ["MARKOV 1 2 1 1 0 1 1", "MARKOV 1 2 0 garbage"]:
        with pytest.raises(PlanningRefused) as error:
            inspect_model(model(tmp_path, source))
        assert error.value.kind == "INVALID_TASK"


@pytest.mark.parametrize("hub", [0, 35])
def test_unaddressable_hub_does_not_hide_leaf_first_forecast(tmp_path, hub):
    # The hub's initial bag has 2**70 states; every leaf bag has four.
    # Inspection must price the feasible elimination order without attempting
    # to construct either an inference model or the hub's initial dense table.
    n = 70
    leaves = [v for v in range(n) if v != hub]
    source = (f"MARKOV\n{n}\n" + "2 " * n + f"\n{len(leaves)}\n"
              + "\n".join(f"2 {hub} {v}" for v in leaves)
              + "\n" + "4\n1 1 1 1\n" * len(leaves))
    result = inspect_model(model(tmp_path, source))
    forecast = result["physical_volume"]
    assert result["forecast_refusal"] is None
    assert sorted(forecast["order"]) == list(range(n))
    assert forecast["order"][0] != hub
    assert forecast["max_product"] == 4
    assert forecast["sum_product"] == 4 * (n - 1) + 2


def test_forecast_refuses_when_every_candidate_is_unaddressable():
    from pgm.planning.features import _Context, _forecast

    context = _Context(float("inf"), 8 << 20)
    with pytest.raises(PlanningRefused, match="every remaining elimination bag") as error:
        _forecast([2] * 64, {}, [tuple(range(64))], 0, context, float("inf"))
    assert error.value.kind == "FORECAST"


def test_support_hint_is_bound_to_evidence_compatible_positive_rows(tmp_path):
    source = "MARKOV 3 2 2 2 1 3 0 1 2 8 1 1 1 1 1 0 1 0"
    unrestricted = inspect_model(model(tmp_path, source, "0"))
    restricted = inspect_model(model(tmp_path, source, "1 2 1"))
    assert not unrestricted["support_reduction_hint"]
    assert restricted["support_reduction_hint"]
    assert restricted["support_restricted_factors"] == 1
    assert restricted["support_bijective_factors"] == 0


def test_support_hint_invariant_to_variable_and_file_renaming(tmp_path):
    original = model(tmp_path, "MARKOV 3 2 2 2 1 3 0 1 2 8 1 1 1 1 1 0 1 0", "1 2 1")
    first = inspect_model(original)
    renamed = tmp_path / "unseen_different_name.uai"
    renamed.write_text("MARKOV 3 2 2 2 1 3 2 0 1 8 1 1 1 1 1 0 1 0")
    Path(str(renamed) + ".evid").write_text("1 1 1")
    second = inspect_model(renamed)
    for key in ("support_reduction_hint", "support_restricted_factors", "support_bijective_factors"):
        assert first[key] == second[key]
    assert first["binding"] != second["binding"]


def test_support_hint_recognizes_bijection_without_dropping_positive_weights(tmp_path):
    result = inspect_model(model(tmp_path, "MARKOV 2 2 2 1 2 0 1 4 2 0 0 3"))
    assert result["support_reduction_hint"]
    assert result["support_bijective_factors"] == 1
    assert result["support_restricted_factors"] == 0


def test_tiny_positive_support_never_creates_a_reduction_hint(tmp_path):
    source = "MARKOV 3 2 2 2 3 2 0 1 2 1 2 2 2 0 " + "4 1e-200 1e-200 1e-200 1e-200 " * 3
    result = inspect_model(model(tmp_path, source))
    assert result["hard_zero_entries"] == 0
    assert not result["support_reduction_hint"]


def test_support_hint_skipped_with_optional_inspection_disabled(tmp_path):
    result = inspect_model(model(tmp_path, "MARKOV 2 2 2 1 2 0 1 4 1 0 0 1"), forecast=False)
    assert not result["support_hint_evaluated"]
    assert not result["support_reduction_hint"]


def test_in_memory_forecast_matches_evidence_sliced_file_forecast(tmp_path):
    from pgm.planning import forecast_model

    p = model(tmp_path, "MARKOV 3 2 2 2 2 2 0 1 2 1 2 4 1 2 3 4 4 1 1 1 1", "1 0 1")
    bound = dict(cards=[2, 2, 2], evidence={0: 1}, factors=[
        dict(scope=(0, 1), values=[1, 2, 3, 4]), dict(scope=(1, 2), values=[1] * 4)])
    actual = forecast_model(bound, deadline=float("inf"), memory_bytes=8 << 20)
    expected = inspect_model(p)["physical_volume"]
    # Optional-search timing is an observation, not a physical plan field.
    assert {k:v for k,v in actual.items() if k != "order_refinement"} == {
        k:v for k,v in expected.items() if k != "order_refinement"}


def test_optional_support_mask_refusal_does_not_refuse_valid_source(tmp_path, monkeypatch):
    from pgm.planning import features

    p = model(tmp_path, "MARKOV 2 2 2 1 2 0 1 4 1 0 0 1")
    baseline = inspect_model(p, forecast=False)
    def refused_mask(scope, cards, evidence, context):
        context.charge(context.cap + 1, "injected optional mask refusal")
    monkeypatch.setattr(features, "_SupportHint", refused_mask)
    actual = inspect_model(p)
    assert actual["binding"] == baseline["binding"]
    assert actual["inventory"] == baseline["inventory"]
    assert actual["support_hint_refusal"]["kind"] == "MEMORY"
    assert actual["physical_volume"] is not None


def test_optional_masks_evict_before_mandatory_payload_admission(tmp_path, monkeypatch):
    from pgm.planning import features

    p = model(tmp_path, "MARKOV 1 2 1 1 0 2 1e-200 1")
    baseline = inspect_model(p, forecast=False)
    original = features._SupportHint
    class LargeAdmittedMask(original):
        def __init__(self, scope, cards, evidence, context):
            super().__init__(scope, cards, evidence, context)
            extra = context.cap - context.used - 16
            context.charge(extra, "injected admitted optional workspace")
            self.charge += extra
    monkeypatch.setattr(features, "_SupportHint", LargeAdmittedMask)
    actual = inspect_model(p)
    assert actual["binding"] == baseline["binding"]
    assert actual["inventory"] == baseline["inventory"]
    assert "released before mandatory" in actual["support_hint_refusal"]["reason"]
    assert actual["physical_volume"] is not None
