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


def forecast_refusal():
    return dict(outcome="CONSTRUCTION_FORECAST_REFUSED", published=0, answers=[],
                positive_mass_witness=None, mechanism=dict(memory_policy=dict(
                    cap_used=None, ladder_tried=[dict(fits_memory=True, fits_time=False, fits=False)])))


def exact_unavailable():
    return dict(outcome="EXACT_ROUTE_UNAVAILABLE", published=0, answers=[],
                positive_mass_witness=None, mechanism={})


@pytest.mark.parametrize('make_refusal', [local_refusal, forecast_refusal, exact_unavailable])
def test_typed_local_limit_reaches_original_model_certificate_via_block_adapter(monkeypatch, make_refusal):
    bound, context = fixture(queries=((0, 1),))
    primary = make_refusal()
    monkeypatch.setattr(block, "module", lambda: SimpleNamespace(solve=lambda *a, **k: primary))
    output = block.run(bound, context)
    checked = normalize_result(output, bound.inventory, bound.binding, context.epsilon)
    assert checked["positive_mass_witness"] is True
    selected = [r for r in checked["answers"] if r["guarantee"] != "NOT_PUBLISHED"]
    assert {r["var"] for r in selected} == {0}
    assert all(F(r["lo"]) <= F(1, 2) <= F(r["hi"]) for r in selected)
    assert output["mechanism"]["conditional_bounds"]["primary_outcome"] == primary['outcome']
    assert primary == make_refusal()


@pytest.mark.parametrize("changes,primary", [
    ({"mode": "exact"}, local_refusal()),
    ({"policy": "accepted"}, local_refusal()),
    ({}, dict(outcome="DEADLINE", published=0, answers=[])),
    ({}, dict(outcome="LOCAL_CONSTRUCTION_LIMIT", published=0, answers=[])),
    ({}, dict(local_refusal(), published=1)),
    ({"mode": "exact"}, forecast_refusal()),
    ({"policy": "accepted"}, forecast_refusal()),
    ({}, dict(outcome="CONSTRUCTION_FORECAST_REFUSED", published=0, answers=[])),
    ({}, dict(forecast_refusal(), published=1)),
    ({"mode": "exact"}, exact_unavailable()),
    ({"policy": "accepted"}, exact_unavailable()),
    ({}, dict(exact_unavailable(), published=1)),
])
def test_global_or_untyped_refusal_and_existing_answers_do_not_start_optional_work(monkeypatch, changes, primary):
    bound, context = fixture(**changes)
    monkeypatch.setattr(conditional_bounds, "solve", lambda *a, **k: pytest.fail("fallback started"))
    assert conditional.after_block_refusal(primary, bound, context, context.deadline - 1) is primary


@pytest.mark.parametrize('make_refusal', [local_refusal, forecast_refusal, exact_unavailable])
def test_stale_local_remaining_time_cannot_extend_actual_compute_deadline(monkeypatch, make_refusal):
    monkeypatch.setattr(time, "monotonic", lambda: 100.0)
    bound, context = fixture(deadline=110.0)
    monkeypatch.setattr(conditional_bounds, "solve", lambda *a, **k: pytest.fail("expired fallback started"))
    output = conditional.after_block_refusal(make_refusal(), bound, context, 99.0)
    assert output["published"] == 0
    assert output["mechanism"]["conditional_bounds"]["status"] == "NOT_STARTED"


@pytest.mark.parametrize('make_refusal', [local_refusal, forecast_refusal, exact_unavailable])
def test_local_refusal_does_not_bypass_disconnected_zero_mass(make_refusal):
    bound, context = fixture(queries=((0, 0),))
    model = dict(bound.model, factors=bound.model["factors"] + [dict(scope=(), values=[F(0)])])
    bound = BoundModel(bound.path, model, bound.binding, bound.inventory, bound.all_inventory)
    output = conditional.after_block_refusal(make_refusal(), bound, context, context.deadline - 1)
    assert output["published"] == 0 and not output["answers"]
    assert output.get("positive_mass_witness") is not True


def test_legacy_range_helper_does_not_change_its_scope(monkeypatch):
    bound, context = fixture()
    primary = local_refusal()
    monkeypatch.setattr(conditional_bounds, "solve", lambda *a, **k: pytest.fail("legacy scope changed"))
    assert conditional.after_range_refusal(primary, bound, context, context.deadline - 1) is primary


@pytest.mark.parametrize('mutation', ['memory', 'admitted', 'missing', 'malformed'])
def test_forecast_fallback_requires_a_real_time_refusal(monkeypatch, mutation):
    bound, context = fixture()
    primary = forecast_refusal(); policy = primary['mechanism']['memory_policy']
    if mutation == 'memory': policy['ladder_tried'][0]['fits_memory'] = False
    elif mutation == 'admitted': policy['cap_used'] = 1024
    elif mutation == 'missing': policy['ladder_tried'] = []
    else: policy['ladder_tried'].append(None)
    monkeypatch.setattr(conditional_bounds, "solve", lambda *a, **k: pytest.fail("fallback started"))
    assert conditional.after_block_refusal(primary, bound, context, context.deadline-1) is primary


def test_real_unsplit_refusal_retains_affordable_conditional_beneficiary():
    n=12;bias=2**100
    model=dict(cards=[2]*n,evidence={},factors=[
        dict(scope=(i,j),values=list(map(F,[2,1,1,2]))) for i in range(n) for j in range(i+1,n)]
        +[dict(scope=(0,),values=[F(bias),F(1)])])
    inventory=[(v,a) for v in range(n) for a in (0,1)]
    binding=dict(model_sha256='a'*64,evidence_sha256='b'*64)
    bound=BoundModel(Path('in-memory.uai'),model,binding,inventory,inventory)
    context=AdapterContext(deadline=time.monotonic()+5,epsilon=F(1,200),delta=F(0),
        seed=21,memory_bytes=3<<30,mode='deterministic',policy='automatic',queries=((0,0),(0,1)),
        configuration=dict(table_cap=1,enum_cap=0,mb_cap=1024,crosscheck=False))
    output=block.run(bound,context)
    assert output['mechanism']['conditional_bounds']['primary_outcome']=='EXACT_ROUTE_UNAVAILABLE'
    plan=output['mechanism']['primary_mechanism']['table_adaptation']
    assert plan['stages']==[] and plan['sampling_permitted'] is False
    checked=normalize_result(output,bound.inventory,bound.binding,context.epsilon)
    assert checked['published']==2
    for row in checked['answers']:
        if row['guarantee']=='NOT_PUBLISHED':continue
        truth=F(bias if row['state']==0 else 1,bias+1)
        assert row['var']==0 and F(row['lo'])<=truth<=F(row['hi'])
