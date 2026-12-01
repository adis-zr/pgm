"""A local construction limit leaves time for an independent checked method."""
from fractions import Fraction as F
from pathlib import Path
from types import SimpleNamespace
import time

import pytest

from pgm.backends import block, conditional
from pgm.backends.base import AdapterContext
from pgm.algorithms.structural import conditional_bounds
from pgm.model.uai import BoundModel
from pgm.validation.publication import normalize_result


def fixture(**changes):
    model = dict(cards=[2, 2], factors=[dict(scope=(0, 1), values=[F(1)] * 4)], evidence={})
    inventory = [(v, a) for v in range(2) for a in range(2)]
    binding = dict(model_sha256="a" * 64, evidence_sha256="b" * 64)
    bound = BoundModel(Path("unused.uai"), model, binding, inventory, inventory)
    args = dict(deadline=time.monotonic() + 10, epsilon=F(1, 200), delta=F(1, 1000000),
                seed=0, memory_bytes=3 << 30, mode="auto", policy="automatic")
    args.update(changes)
    return bound, AdapterContext(**args)


def local_refusal():
    return dict(outcome="LOCAL_CONSTRUCTION_LIMIT", published=0, answers=[],
                positive_mass_witness=None, mechanism=dict(local_construction_limit=dict(
                    phase="contract", source_phase="contract", remaining_outer_s=2.0)))


def test_typed_local_limit_reaches_original_model_certificate_via_block_adapter(monkeypatch):
    bound, context = fixture(queries=((0, 1),))
    primary = local_refusal()
    monkeypatch.setattr(block, "module", lambda: SimpleNamespace(solve=lambda *a, **k: primary))
    output = block.run(bound, context)
    checked = normalize_result(output, bound.inventory, bound.binding, context.epsilon)
    assert checked["positive_mass_witness"] is True
    selected = [r for r in checked["answers"] if r["guarantee"] != "NOT_PUBLISHED"]
    assert {r["var"] for r in selected} == {0}
    assert all(F(r["lo"]) <= F(1, 2) <= F(r["hi"]) for r in selected)
    assert output["mechanism"]["conditional_bounds"]["primary_outcome"] == "LOCAL_CONSTRUCTION_LIMIT"
    assert primary == local_refusal()


@pytest.mark.parametrize("changes,primary", [
    ({"mode": "exact"}, local_refusal()),
    ({"policy": "accepted"}, local_refusal()),
    ({}, dict(outcome="DEADLINE", published=0, answers=[])),
    ({}, dict(outcome="LOCAL_CONSTRUCTION_LIMIT", published=0, answers=[])),
    ({}, dict(local_refusal(), published=1)),
])
def test_global_or_untyped_refusal_and_existing_answers_do_not_start_optional_work(monkeypatch, changes, primary):
    bound, context = fixture(**changes)
    monkeypatch.setattr(conditional_bounds, "solve", lambda *a, **k: pytest.fail("fallback started"))
    assert conditional.after_block_refusal(primary, bound, context, context.deadline - 1) is primary


def test_stale_local_remaining_time_cannot_extend_actual_compute_deadline(monkeypatch):
    monkeypatch.setattr(time, "monotonic", lambda: 100.0)
    bound, context = fixture(deadline=110.0)
    monkeypatch.setattr(conditional_bounds, "solve", lambda *a, **k: pytest.fail("expired fallback started"))
    output = conditional.after_block_refusal(local_refusal(), bound, context, 99.0)
    assert output["published"] == 0
    assert output["mechanism"]["conditional_bounds"]["status"] == "NOT_STARTED"


def test_local_refusal_does_not_bypass_disconnected_zero_mass():
    bound, context = fixture(queries=((0, 0),))
    model = dict(bound.model, factors=bound.model["factors"] + [dict(scope=(), values=[F(0)])])
    bound = BoundModel(bound.path, model, bound.binding, bound.inventory, bound.all_inventory)
    output = conditional.after_block_refusal(local_refusal(), bound, context, context.deadline - 1)
    assert output["published"] == 0 and not output["answers"]
    assert output.get("positive_mass_witness") is not True


def test_legacy_range_helper_does_not_change_its_scope(monkeypatch):
    bound, context = fixture()
    primary = local_refusal()
    monkeypatch.setattr(conditional_bounds, "solve", lambda *a, **k: pytest.fail("legacy scope changed"))
    assert conditional.after_range_refusal(primary, bound, context, context.deadline - 1) is primary
