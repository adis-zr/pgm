"""A completed physical forecast survives optional query-pricing refusal.

Faults are placed at semantic boundaries, independently of machine speed.
These tests do not relax the executor's request deadline or validate its math.
"""
import math

import pytest

from pgm.planning import computation, features
from pgm.planning.features import PlanningRefused, _Context, _forecast


CARDS = [2, 3, 2, 4, 2, 3]
SCOPES = [(0, 1), (1, 2), (1, 3), (3, 4), (4, 5)]
BASE_CHARGE = 97
RETAINED_CHARGE = 160 * len(CARDS) + 2048


def forecast(context=None, selected=(5,), deadline=math.inf):
    if context is None:
        context = _Context(math.inf, 1 << 20)
    return _forecast(CARDS, {}, SCOPES, 80, context, deadline, selected)


class RefuseAtStage(_Context):
    def __init__(self, stage, kind, occurrence=1):
        super().__init__(math.inf, 1 << 20)
        self.used = BASE_CHARGE
        self.stage = stage
        self.kind = kind
        self.occurrence = occurrence
        self.hits = 0

    def inject(self, stage):
        if stage == self.stage:
            self.hits += 1
            if self.hits == self.occurrence:
                self.fail(self.kind, "injected " + stage)

    def poll(self, stage, deadline=None):
        self.inject(stage)
        super().poll(stage, deadline)

    def charge(self, amount, stage):
        self.inject(stage)
        super().charge(amount, stage)


@pytest.mark.parametrize("stage,kind,occurrence", [
    ("query forecast rank, consumer map and reverse closure", "MEMORY", 1),
    ("query forecast consumer links", "DEADLINE", 3),
    ("query forecast shared reverse closure", "DEADLINE", 3),
    ("query forecast reverse ancestor closure", "DEADLINE", 3),
])
def test_post_order_resource_refusal_retains_full_price(stage, kind, occurrence):
    full = forecast(selected=None)
    context = RefuseAtStage(stage, kind, occurrence)
    retained = forecast(context)
    refusal = retained.pop("query_discount_refusal")
    # Equality checks the physical order, memory and full cost, and excludes
    # every partial query mask, reverse volume and dependency-plan field.
    assert retained == full
    assert refusal == dict(kind=kind, reason="injected " + stage,
                           retained="full_work_forecast")
    assert context.hits == occurrence
    assert context.used == BASE_CHARGE + RETAINED_CHARGE


def test_actual_discount_memory_admission_keeps_completed_forecast():
    class ExhaustDiscountMemory(_Context):
        def charge(self, amount, stage):
            if stage == "query forecast rank, consumer map and reverse closure":
                self.cap = self.used
            super().charge(amount, stage)

    context = ExhaustDiscountMemory(math.inf, 1 << 20)
    retained = forecast(context)
    assert retained.pop("query_discount_refusal")["kind"] == "MEMORY"
    assert retained == forecast(selected=None)
    assert context.used == RETAINED_CHARGE
    assert context.used <= context.cap


@pytest.mark.parametrize("stage,kind,occurrence", [
    ("optional heap elimination", "DEADLINE", 1),
    ("optional primal graph vertices", "MEMORY", 1),
    # Even the final bucket's refusal precedes a complete physical order.
    ("query forecast bucket and separator pointers", "MEMORY", len(CARDS)),
])
def test_incomplete_order_cannot_be_retained(stage, kind, occurrence):
    context = RefuseAtStage(stage, kind, occurrence)
    with pytest.raises(PlanningRefused) as error:
        forecast(context)
    assert error.value.kind == kind
    assert context.hits == occurrence
    assert context.used == BASE_CHARGE


@pytest.mark.parametrize("kind", ["INVALID_TASK", "FORECAST"])
def test_post_order_nonresource_refusal_propagates(kind):
    context = RefuseAtStage("query forecast consumer links", kind)
    with pytest.raises(PlanningRefused) as error:
        forecast(context)
    assert error.value.kind == kind
    assert context.used == BASE_CHARGE


def test_invalid_dependency_plan_is_not_hidden(monkeypatch):
    def invalid_closure(*args, **kwargs):
        raise ValueError("cyclic consumer links")

    monkeypatch.setattr(computation, "ancestor_closure", invalid_closure)
    context = _Context(math.inf, 1 << 20)
    with pytest.raises(ValueError, match="cyclic consumer links"):
        forecast(context)
    assert context.used == 0


@pytest.mark.parametrize("selected,reverse,count", [
    ((), 0, 0), ((0,), 22, 3), ((5,), 18, 3), ((0, 5), 36, 5),
])
def test_complete_discount_preserves_both_branches(selected, reverse, count):
    # The six elimination bags have volumes 6,6,6,8,12,4. Reverse parents
    # are 0->1->3, 2->1 and 5->4->3; the shared root is counted once.
    full = forecast(selected=None)
    result = forecast(selected=selected)
    assert result["order"] == full["order"] == [0, 2, 5, 4, 1, 3]
    assert result["full_sum_product"] == result["forward_volume"] == 42
    assert result["selected_reverse_volume"] == reverse
    assert result["query_reverse_buckets"] == count
    assert result["sum_product"] == (42 + reverse + 1) // 2
    assert result["query_variables"] == list(selected)
    assert result["native_bytes_estimate"] == full["native_bytes_estimate"]
    assert result["query_dependency_plan"]["all_forward_retained"] is True
    assert result["query_dependency_plan"]["global_mass_required"] is True
    assert "query_discount_refusal" not in result


def test_local_expiry_preserves_plan_but_request_expiry_still_stops_execution(monkeypatch):
    from pgm.algorithms.structural import native_exact

    clock = [0.0]
    monkeypatch.setattr(features.time, "monotonic", lambda: clock[0])

    class ExpireDuringDiscount(_Context):
        def poll(self, stage, deadline=None):
            if stage == "query forecast shared reverse closure":
                clock[0] = 1.0
            super().poll(stage, deadline)

    context = ExpireDuringDiscount(1.0, 1 << 20)
    retained = forecast(context, deadline=1.0)
    assert retained["query_discount_refusal"]["kind"] == "DEADLINE"
    assert retained["sum_product"] == 42
    model = {"cards": CARDS, "evidence": {}}
    cap_bytes = 1 << 30
    assert native_exact._admitted(retained, model, 2.0, cap_bytes)

    def forbidden_execution(*args, **kwargs):
        pytest.fail("expired request reached the numerical executor")

    monkeypatch.setattr(native_exact.cex_executor, "execute", forbidden_execution)
    clock[0] = 2.0
    assert not native_exact._admitted(retained, model, 2.0, cap_bytes)
    with pytest.raises(TimeoutError, match="native exact entry"):
        native_exact.solve(model, deadline=2.0, cap_bytes=cap_bytes,
                           configuration={"identity": retained}, query_variables=(5,))


def test_expired_before_order_still_refuses(monkeypatch):
    monkeypatch.setattr(features.time, "monotonic", lambda: 1.0)
    context = _Context(1.0, 1 << 20)
    with pytest.raises(PlanningRefused) as error:
        forecast(context, deadline=1.0)
    assert error.value.kind == "DEADLINE"
    assert error.value.reason == "before optional physical forecast"
    assert context.used == 0
