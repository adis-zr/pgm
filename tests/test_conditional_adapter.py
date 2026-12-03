"""The optional local certificate must respect the existing public boundary."""
from fractions import Fraction as F
from pathlib import Path
from types import SimpleNamespace
import time

import pytest

from pgm.backends import conditional
from pgm.backends.base import AdapterContext
from pgm.algorithms.structural import conditional_bounds
from pgm.model.uai import BoundModel
from pgm.validation.publication import AdapterRefused, normalize_result


def inputs(**changes):
    model = dict(cards=[2], factors=[], evidence={})
    binding = dict(model_sha256="a" * 64, evidence_sha256="b" * 64)
    bound = BoundModel(Path("unused.uai"), model, binding, [(0, 0), (0, 1)], [(0, 0), (0, 1)])
    args = dict(deadline=time.monotonic()+10, epsilon=F(1, 200), delta=F(1, 1000000),
                seed=0, memory_bytes=3 << 30, mode="auto", policy="automatic")
    args.update(changes)
    return bound, AdapterContext(**args)


def refused():
    return dict(outcome="NUMERIC_RANGE_REFUSED", published=0, answers=[],
                refusal="test range", mechanism=dict(route="mb", anytime_return={"old": True}))


@pytest.mark.parametrize("changes,primary", [
    ({"policy": "accepted"}, refused()), ({"mode": "exact"}, refused()),
    ({}, dict(outcome="COMPLETE", published=2)),
    ({}, dict(outcome="NUMERIC_RANGE_REFUSED", published=1)),
    ({}, dict(outcome="DEADLINE", published=0)),
])
def test_ineligible_primary_is_untouched(monkeypatch, changes, primary):
    monkeypatch.setattr(conditional_bounds, "solve", lambda *a, **k: pytest.fail("optional solver called"))
    bound, context = inputs(**changes)
    assert conditional.after_range_refusal(primary, bound, context, context.deadline-1) is primary


def test_admitted_exact_solver_crosses_existing_publication_boundary():
    bound, context = inputs()
    primary = refused()
    result = conditional.after_range_refusal(primary, bound, context, context.deadline-1)
    checked = normalize_result(result, bound.inventory, bound.binding, context.epsilon)
    assert checked["published"] == 2
    assert all(F(r["point"]) == F(1, 2) for r in checked["answers"])
    assert result["mechanism"]["route"] == "conditional_bounds"
    assert "anytime_return" not in result["mechanism"]
    assert result["mechanism"]["primary_mechanism"] == primary["mechanism"]
    assert result["mechanism"]["conditional_bounds"]["stats"]["ledger_identity"] is True
    assert primary == refused()


def test_allowance_memory_and_frozen_ablation(monkeypatch):
    seen = {}
    def capture(model, **kw):
        seen.update(kw)
        return dict(bounds={}, positive_mass_witness=False, status="MEMORY", stats={"ledger_identity": True})
    monkeypatch.setattr(conditional_bounds, "solve", capture)
    monkeypatch.setattr(conditional.time, "monotonic", lambda: 100.)
    import psutil
    monkeypatch.setattr(psutil, "Process", lambda: SimpleNamespace(memory_info=lambda: SimpleNamespace(rss=32 << 20)))
    bound, context = inputs(deadline=110., memory_bytes=56 << 20,
                            configuration={"conditional_bounds": {"max_passes": 0}})
    result = conditional.after_range_refusal(refused(), bound, context, 104.)
    assert seen["deadline"] == 103.85
    assert result["mechanism"]["conditional_bounds"]["execution_window"]["output_cleanup_allowance_s"] == .15
    assert seen["memory_bytes"] == 8 << 20
    assert seen["max_passes"] == 0
    assert result["outcome"] == "NUMERIC_RANGE_REFUSED"
    assert result["answers"] == []


def test_no_positive_witness_never_publishes(monkeypatch):
    monkeypatch.setattr(conditional_bounds, "solve", lambda *a, **k: dict(
        bounds={0: [(F(1, 2), F(1, 2))]*2}, positive_mass_witness=False, status="INELIGIBLE"))
    bound, context = inputs()
    result = conditional.after_range_refusal(refused(), bound, context, context.deadline-1)
    assert result["published"] == 0 and result["answers"] == []


def test_observed_rows_remain_owned_by_controller(monkeypatch):
    model = dict(cards=[2, 2], factors=[], evidence={1: 1})
    bound, context = inputs(queries=((0, 0), (1, 1)))
    bound = BoundModel(bound.path, model, bound.binding, [(0, 0), (0, 1)],
                       [(0, 0), (0, 1), (1, 0), (1, 1)])
    monkeypatch.setattr(conditional_bounds, "solve", lambda *a, **k: dict(
        bounds={0: [(F(1, 2), F(1, 2))]*2, 1: [(F(0), F(0)), (F(1), F(1))]},
        positive_mass_witness=True, status="BOUNDS"))
    result = conditional.after_range_refusal(refused(), bound, context, context.deadline-1)
    assert result["positive_mass_witness"] is True
    assert {r["var"] for r in result["answers"]} == {0}


def test_invalid_enclosure_is_not_silently_promoted(monkeypatch):
    monkeypatch.setattr(conditional_bounds, "solve", lambda *a, **k: dict(
        bounds={0: [(F(3, 4), F(3, 4))]*2}, positive_mass_witness=True, status="BOUNDS"))
    bound, context = inputs()
    with pytest.raises(AdapterRefused, match="simplex"):
        conditional.after_range_refusal(refused(), bound, context, context.deadline-1)


def test_outward_compaction_and_epsilon_publication(monkeypatch):
    pairs = [(F(1, 3), F(1, 3)+F(1, 1000)), (F(2, 3)-F(1, 1000), F(2, 3))]
    monkeypatch.setattr(conditional_bounds, "solve", lambda *a, **k: dict(
        bounds={0: pairs}, positive_mass_witness=True, status="DEADLINE"))
    bound, context = inputs()
    result = conditional.after_range_refusal(refused(), bound, context, context.deadline-1)
    checked = normalize_result(result, bound.inventory, bound.binding, context.epsilon)
    assert checked["published"] == 2
    for row, (lo, hi) in zip(checked["answers"], pairs):
        l, h, p = map(F, (row["lo"], row["hi"], row["point"]))
        assert l <= lo <= hi <= h
        assert max(h-p, p-l) <= context.epsilon
        assert row["guarantee"] == "DETERMINISTIC"


def test_optional_assembly_stops_at_compute_deadline(monkeypatch):
    clock = [100.]
    monkeypatch.setattr(conditional.time, "monotonic", lambda: clock[0])
    def expires(*a, **k):
        clock[0] = 105.
        return dict(bounds={0: [(F(1, 2), F(1, 2))]*2}, positive_mass_witness=True, status="BOUNDS")
    monkeypatch.setattr(conditional_bounds, "solve", expires)
    bound, context = inputs(deadline=110.)
    result = conditional.after_range_refusal(refused(), bound, context, 105.)
    assert not result["answers"]
    assert result["mechanism"]["conditional_bounds"]["produced_coordinates"] == 0
