"""General compute/return separation and forbidden-PAC boundary controls.

The deadline controls use a simulated clock and tiny actual inference tables;
they do not depend on a benchmark name, host speed or a real-clock race.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from pgm.algorithms.block import integrated as ig
from pgm.backends import block
from pgm.backends.base import AdapterContext
from pgm.model.uai import BoundModel, original_inventory
from pgm.runtime.deadlines import publication_reserve
from pgm.validation.publication import normalize_result, write_result


class Clock:
    def __init__(self, now=100.0):
        self.now = now

    def __call__(self):
        return self.now


def model(fixed=False):
    factors = [dict(scope=[0, 1], values=[F(1)] * 4),
               dict(scope=[1, 2], values=[F(1)] * 4),
               dict(scope=[0, 2], values=[F(1)] * 4)]
    if fixed:
        factors.insert(0, dict(scope=[0], values=[F(1), F(0)]))
    return dict(cards=[2, 2, 2], factors=factors, evidence={})


def solve_tiny(**kwargs):
    options = dict(table_cap=1, enum_cap=1, mb_cap=4, support_closure=False,
                   evidence_expansion=False, layered_contraction=False,
                   ancestral_response=False, crosscheck=False,
                   model=model(), binding={"model_sha256": "tiny-control", "evidence_sha256": "none"})
    options.update(kwargs)
    return ig.solve("unused-bound-model.uai", 1.0, **options)


@pytest.mark.parametrize("delta", [F(0), F(1, 10**6)])
@pytest.mark.parametrize("proposal", ["mb", "wmb"])
def test_exact_split_refuses_before_any_sampler_or_certificate(monkeypatch, delta, proposal):
    def forbidden(*args, **kwargs):
        raise AssertionError("exact-only split route reached forbidden PAC work")
    monkeypatch.setattr(ig.MBFloat, "prepare_sampler", forbidden)
    monkeypatch.setattr(ig.Certificate, "__init__", forbidden)
    monkeypatch.setattr(ig, "WMBFloat", forbidden)
    actual = solve_tiny(route="exact", delta=delta, proposal=proposal)
    assert actual["mechanism"]["mb_splits"] > 0
    assert actual["outcome"] == "EXACT_ROUTE_UNAVAILABLE"
    assert actual["published"] == 0
    assert actual["K"] == 6


@pytest.mark.parametrize("proposal", ["mb", "wmb"])
def test_zero_risk_auto_refuses_before_pac_preparation(monkeypatch, proposal):
    def forbidden(*args, **kwargs):
        raise AssertionError("zero-risk request entered PAC preparation")
    monkeypatch.setattr(ig.MBFloat, "prepare_sampler", forbidden)
    monkeypatch.setattr(ig, "WMBFloat", forbidden)
    actual = solve_tiny(route="auto", delta=F(0), proposal=proposal)
    assert actual["outcome"] == "PAC_NOT_PERMITTED"
    assert actual["published"] == 0


@pytest.mark.parametrize("mode", ["exact", "deterministic"])
def test_adapter_cannot_override_stronger_mode_to_pac(monkeypatch, mode):
    seen = {}
    def fake_solve(path, budget, **kwargs):
        seen.update(path=path, budget=budget, **kwargs)
        return seen
    monkeypatch.setattr(block, "module", lambda: SimpleNamespace(solve=fake_solve))
    monkeypatch.setattr(block, "remaining", lambda deadline: 10.0)
    fixture = dict(cards=[2], factors=[], evidence={})
    bound = BoundModel(Path("model.uai"), fixture,
                       {"model_sha256": "a" * 64, "evidence_sha256": "b" * 64},
                       original_inventory(fixture), original_inventory(fixture, observed=True))
    monkeypatch.setattr("time.monotonic", lambda: 100.0)
    context = AdapterContext(deadline=110.0, epsilon=F(1, 200), delta=F(0), seed=9,
                             memory_bytes=256 << 20, mode=mode,
                             configuration={"route_by_mode": {mode: "pac"}})
    actual = block.run(bound, context)
    assert actual["route"] == "exact"
    assert actual["budget"] == 10.0
    assert actual["return_deadline"] == 110.0
    assert actual["compute_deadline"] == 110.0-publication_reserve(10.0)


def test_compute_reserve_does_not_reanchor_construction_share(monkeypatch):
    clock = Clock()
    monkeypatch.setattr(ig, "tnow", clock)
    monkeypatch.setattr(ig.BR, "tnow", clock)
    original = ig.BR.contract
    observed = []
    def contract(fns, cards, cap, deadline, *args):
        observed.append(deadline)
        return original(fns, cards, cap, deadline, *args)
    monkeypatch.setattr(ig.BR, "contract", contract)
    actual = solve_tiny(route="exact", compute_deadline=100.8, return_deadline=101.0)
    assert observed == [100.5]  # original 1s budget, not the 0.8s compute allowance
    policy = actual["mechanism"]["anytime_return"]
    assert policy["construction_anchor_budget_s"] == 1.0
    assert policy["compute_deadline_monotonic"] == 100.8
    assert policy["return_deadline_monotonic"] == 101.0


def test_completed_certificate_prefix_returns_before_hard_cutoff(monkeypatch, tmp_path):
    clock = Clock()
    monkeypatch.setattr(ig, "tnow", clock)
    monkeypatch.setattr(ig.BR, "tnow", clock)
    original_sample, original_sets = ig.MBFloat.sample_batch, ig.Certificate.sets
    samples, checks = [], []
    def sample(self, *args, **kwargs):
        result = original_sample(self, *args, **kwargs)
        samples.append(result[0].copy())
        clock.now += 0.1
        return result
    def sets(self):
        result = original_sets(self)
        checks.append(self.t)
        clock.now += 0.01
        return result
    monkeypatch.setattr(ig.MBFloat, "sample_batch", sample)
    monkeypatch.setattr(ig.Certificate, "sets", sets)
    actual = solve_tiny(model=model(fixed=True), batch=2048, seed=1,
                        eps=F(1, 25), check_s=0.01, schedule="targeted",
                        compute_deadline=100.13, return_deadline=100.5)
    assert len(samples) == 1 and checks == [2048]
    assert 0 < actual["published"] < actual["K"]
    assert clock.now < 100.5
    for row in actual["answers"]:
        if row["guarantee"] == "NOT_PUBLISHED":
            continue
        truth = F(int(row["state"] == 0)) if row["var"] == 0 else F(1, 2)
        assert F(row["lo"]) <= truth <= F(row["hi"])
        assert max(F(row["point"])-F(row["lo"]), F(row["hi"])-F(row["point"])) <= F(1, 25)
    info = actual["mechanism"]["anytime_return"]
    assert info["redundant_final_check_skipped"] is True
    assert info["completed_draws"] == info["last_checked_draws"] == 2048
    assert info["completed_checkpoint_count"] == 1
    assert info["stop_reason"] == "next batch and certificate do not fit measured compute window"
    coordinates = sorted([[row["var"], row["state"]] for row in actual["answers"]
                          if row["guarantee"] != "NOT_PUBLISHED"])
    assert info["retained_checkpoint_coordinates"] == coordinates
    assert info["retained_checkpoint_count"] == len(coordinates)
    assert info["retained_checkpoint_coordinates_sha256"] == hashlib.sha256(json.dumps(coordinates, separators=(",", ":")).encode()).hexdigest()
    inventory = [(v, a) for v in range(3) for a in range(2)]
    normalized = normalize_result(actual, inventory, actual["binding"], F(1, 25))
    assert normalized["published"] == actual["published"]
    # The earlier compute cutoff never weakens the authoritative return guard.
    monkeypatch.setattr("pgm.validation.publication.time.monotonic", clock)
    clock.now = 100.6
    late = write_result(tmp_path / "late.json", normalized, inventory, 100.5, 100.0)
    assert late["outcome"] == "DEADLINE" and late["published"] == 0
    assert len(late["answers"]) == 6


def test_previously_sealed_rows_survive_a_subsequent_incomplete_batch(monkeypatch):
    clock = Clock()
    monkeypatch.setattr(ig, "tnow", clock)
    monkeypatch.setattr(ig.BR, "tnow", clock)
    original_sample = ig.MBFloat.sample_batch
    original_update = ig.Certificate.update_batch
    original_sets = ig.Certificate.sets
    batches, updates, checkpoints = [], [], []

    def sample(self, *args, **kwargs):
        result = original_sample(self, *args, **kwargs)
        batches.append(result[0].copy())
        if len(batches) == 2:
            # Draws were made but never admitted to the certificate. This is a
            # cooperative interruption, not a fabricated certificate result.
            clock.now = 100.51
            raise ig.Deadline("injected incomplete batch after a sealed checkpoint")
        clock.now += .1
        return result

    def update(self, *args):
        result = original_update(self, *args)
        updates.append(self.t)
        return result

    def sets(self):
        result = original_sets(self)
        checkpoints.append((self.t, result[0].copy(), result[1].copy()))
        clock.now += .01
        return result

    monkeypatch.setattr(ig.MBFloat, "sample_batch", sample)
    monkeypatch.setattr(ig.Certificate, "update_batch", update)
    monkeypatch.setattr(ig.Certificate, "sets", sets)
    epsilon = F(1, 25)
    actual = solve_tiny(model=model(fixed=True), batch=2048, seed=1, eps=epsilon,
                        check_s=.01, schedule="targeted", compute_deadline=100.5,
                        return_deadline=101.0)
    assert len(batches) == 2 and updates == [2048]
    assert len(checkpoints) == 1 and checkpoints[0][0] == 2048
    _, lo, hi = checkpoints[0]
    inventory = [(v, a) for v in range(3) for a in range(2)]
    sealed = {key: (F(float(lo[j])), F(float(hi[j]))) for j, key in enumerate(inventory)
              if np.isfinite(lo[j]) and np.isfinite(hi[j])
              and ig.valid_publication(F(float(lo[j])), F(float(hi[j])), epsilon)}
    returned = {(row["var"], row["state"]): (F(row["lo"]), F(row["hi"]))
                for row in actual["answers"] if row["guarantee"] != "NOT_PUBLISHED"}
    assert 0 < len(sealed) < 6
    assert returned == sealed
    assert actual["positive_mass_witness"] is True
    assert actual["mechanism"]["abandoned_batches"] == 1
    info = actual["mechanism"]["anytime_return"]
    assert info["last_checked_draws"] == info["completed_draws"] == 2048
    assert info["completed_checkpoint_count"] == 1
    assert info["retained_checkpoint_coordinates"] == [list(key) for key in sorted(sealed)]
