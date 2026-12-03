"""Independent tiny-model truth and refusal tests for local conditional bounds."""
from fractions import Fraction as F
from itertools import product
import json

import pytest

from pgm.algorithms.structural import conditional_bounds as cb


def factor(scope, values):
    return {"scope": tuple(scope), "values": [F(x) for x in values]}


def model(cards, *factors, evidence=None):
    return {"cards": cards, "factors": list(factors), "evidence": evidence or {}}


def enumerate_truth(m):
    """Flat joint enumeration, independent of the conditional solver."""
    rows = [[F(0)] * k for k in m["cards"]]
    total = F(0)
    for x in product(*(range(k) for k in m["cards"])):
        if any(x[v] != a for v, a in m["evidence"].items()):
            continue
        weight = F(1)
        for f in m["factors"]:
            index = 0
            for v in f["scope"]:
                index = index * m["cards"][v] + x[v]
            weight *= f["values"][index]
        total += weight
        for v, a in enumerate(x):
            rows[v][a] += weight
    assert total > 0
    return [[x / total for x in row] for row in rows]


def check_result(m, out, variables=None):
    truth = enumerate_truth(m)
    assert out["positive_mass_witness"]
    assert out["stats"]["ledger_identity"]
    assert out["stats"]["workspace_live_bytes"] == 0
    assert out["stats"]["ledger_live_bytes"] == out["stats"]["retained_output_bytes"]
    assert out["stats"]["retained_output_bytes"] <= out["stats"]["workspace_peak_bytes"]
    if variables is not None:
        assert set(out["bounds"]) == set(variables)
    for v, row in out["bounds"].items():
        assert len(row) == m["cards"][v]
        for a, (lo, hi) in enumerate(row):
            assert F(0) <= lo <= truth[v][a] <= hi <= F(1)
        assert sum(x[0] for x in row) <= 1 <= sum(x[1] for x in row)
    json.dumps({key: value for key, value in out.items() if key != "bounds"})


def asymmetric_cycle():
    return model([2, 3, 2],
                 factor((1, 0), [1, 7, 3, 2, 11, 5]),
                 factor((0, 1), [2, 5, 3, 7, 1, 4]),
                 factor((1, 2), [3, 8, 2, 9, 4, 1]),
                 factor((2, 0), [9, 2, 1, 6]),
                 factor((1,), [F(1, 3), 5, 2]))


@pytest.mark.parametrize("passes", [0, 1, 2, 3])
def test_asymmetric_cycle_parallel_transposed_factors_contain_exact_truth(passes):
    m = asymmetric_cycle()
    out = cb.solve(m, max_passes=passes, epsilon=F(1, 10**8))
    assert out["status"] == "BOUNDS"
    check_result(m, out, {0, 1, 2})
    if passes:
        initial = cb.solve(m, max_passes=0, epsilon=F(1, 10**8))
        for v, row in out["bounds"].items():
            for (lo, hi), (l0, h0) in zip(row, initial["bounds"][v]):
                assert l0 <= lo <= hi <= h0


def test_neighbor_box_propagation_yields_a_material_certified_improvement():
    m = model([2, 2], factor((0, 1), [9, 1, 1, 9]), factor((1,), [1, 1000]))
    initial = cb.solve(m, [(0, 0)], max_passes=0)
    propagated = cb.solve(m, [(0, 0)], max_passes=1)
    check_result(m, initial, {0})
    check_result(m, propagated, {0})
    assert initial["bounds"][0][0] == (F(1, 10), F(9, 10))
    assert max(h-l for l, h in propagated["bounds"][0]) < F(1, 100)
    assert propagated["stats"]["conditional_neighbor_updates"] > 0
    assert enumerate_truth(m)[0][0] == F(1009, 10010)


def test_evidence_unary_zero_mapping_and_observed_queries():
    m = model([3, 2, 2], factor((0,), [2, 0, 5]),
              factor((2, 1, 0), range(1, 13)), evidence={2: 1})
    out = cb.solve(m, [(0, 0), (0, 1), (2, 0)], epsilon=F(1, 10**8))
    check_result(m, out, {0, 2})
    assert out["bounds"][0][1] == (F(0), F(0))
    assert out["bounds"][2] == [(F(0), F(0)), (F(1), F(1))]


def test_factorless_uniform_rows_are_exact_and_default_excludes_evidence():
    m = model([2, 3, 4], evidence={1: 2})
    out = cb.solve(m)
    check_result(m, out, {0, 2})
    assert out["bounds"][0] == [(F(1, 2), F(1, 2))] * 2
    assert out["bounds"][2] == [(F(1, 4), F(1, 4))] * 4


def test_tiny_positive_factors_and_scalar_do_not_underflow_or_delete_states():
    small = F(1, 2**1500)
    m = model([2, 2], factor((), [small**2]), factor((0,), [small, 1]),
              factor((0, 1), [small, small, small, small]))
    out = cb.solve(m)
    check_result(m, out, {0, 1})
    assert out["stats"]["removed_unary_states"] == 0
    assert out["bounds"][0][0] == (small/(1+small), small/(1+small))
    assert out["bounds"][0][0][0] > 0


def test_integer_factor_sources_are_supported_without_borrowed_fraction_assumption():
    m = {"cards": [2, 2], "evidence": {}, "factors": [
        {"scope": (1, 0), "values": [1, 4, 3, 2]}]}
    out = cb.solve(m)
    check_result(m, out, {0, 1})


def test_pair_zero_is_admitted_only_when_removed_by_unary_support():
    unsafe = model([2, 2], factor((0, 1), [1, 0, 2, 3]))
    refused = cb.solve(unsafe)
    assert refused["status"] == "INELIGIBLE"
    assert not refused["bounds"] and not refused["positive_mass_witness"]
    assert refused["stats"]["ledger_identity"]
    safe = model([2, 2], factor((0, 1), [1, 0, 2, 3]), factor((0,), [0, 1]))
    check_result(safe, cb.solve(safe), {0, 1})


@pytest.mark.parametrize("extra", [factor((), [0]), factor((1,), [0, 0])])
def test_unqueried_zero_mass_component_blocks_all_publication(extra):
    m = model([2, 2], factor((0,), [1, 1]), extra)
    out = cb.solve(m, [(0, 0)])
    assert out["status"] == "ZERO_EVIDENCE"
    assert not out["bounds"] and not out["positive_mass_witness"]
    assert out["stats"]["ledger_live_bytes"] == 0
    assert out["stats"]["ledger_identity"]


def test_unconditioned_higher_arity_refuses_but_evidence_restricted_pair_is_valid():
    m = model([2, 2, 2], factor((2, 0, 1), range(1, 9)))
    out = cb.solve(m, [(0, 0)])
    assert out["status"] == "INELIGIBLE" and not out["bounds"]
    m["evidence"] = {2: 1}
    check_result(m, cb.solve(m), {0, 1})


def test_query_masks_compute_full_selected_rows_and_empty_mask_is_valid():
    m = asymmetric_cycle()
    check_result(m, cb.solve(m, [(1, 2)]), {1})
    check_result(m, cb.solve(m, []), set())


@pytest.mark.parametrize("queries", [[(0, 0), (0, 0)], [(4, 0)], [(0, 4)], [(True, 0)]])
def test_invalid_queries_are_typed_and_keep_the_ledger(queries):
    out = cb.solve(asymmetric_cycle(), queries)
    assert out["status"] == "INVALID_MODEL" and not out["bounds"]
    assert out["stats"]["ledger_identity"]


@pytest.mark.parametrize("kwargs,status", [
    ({"deadline": 0}, "DEADLINE"), ({"memory_bytes": 1}, "MEMORY"),
    ({"max_entries": 1}, "MEMORY"), ({"max_bits": 3}, "BITS"),
])
def test_resource_refusal_is_total_and_accounted(kwargs, status):
    out = cb.solve(asymmetric_cycle(), **kwargs)
    assert out["status"] == status
    assert out["stats"]["ledger_identity"]
    assert not out["bounds"]


def test_local_expiry_keeps_previously_completed_requested_boxes(monkeypatch):
    m = asymmetric_cycle()
    initial = cb.solve(m, [(0, 0)], max_passes=0, epsilon=F(1, 10**8))
    def expire(*args, **kwargs):
        raise cb.Refused("DEADLINE", "injected local expiry")
    monkeypatch.setattr(cb, "_conditional_update", expire)
    out = cb.solve(m, [(0, 0)], epsilon=F(1, 10**8))
    assert out["status"] == "DEADLINE"
    assert out["bounds"] == initial["bounds"]
    check_result(m, out, {0})
    assert out["stats"]["retained_output_bytes"] > 0


def test_refusal_after_neighbor_commit_preserves_its_reserved_output(monkeypatch):
    m = asymmetric_cycle()
    initial = cb.solve(m, [(0, 0)], max_passes=0, epsilon=F(1, 10**8))
    original_commit = cb._commit
    committed = []
    def commit_then_expire(m, v, box, state, budget):
        original_commit(m, v, box, state, budget)
        committed.append(v)
        if len(committed) == 2:
            raise cb.Refused("MEMORY", "injected after durable neighbor commit")
    monkeypatch.setattr(cb, "_commit", commit_then_expire)
    out = cb.solve(m, [(0, 0)], epsilon=F(1, 10**8))
    assert out["status"] == "MEMORY" and committed == [0, 0]
    check_result(m, out, {0})
    assert out["bounds"] != initial["bounds"]


def test_refusal_during_helper_update_never_returns_helper_rows(monkeypatch):
    m = asymmetric_cycle()
    original_update = cb._conditional_update
    seen = []
    def update_then_refuse_helper(m, v, previous, current, budget, epsilon, state):
        box = original_update(m, v, previous, current, budget, epsilon, state)
        seen.append(v)
        if v != 0:
            raise cb.Refused("BITS", "injected helper update refusal")
        return box
    monkeypatch.setattr(cb, "_conditional_update", update_then_refuse_helper)
    # A helper refinement is needed with two passes. The final query-only
    # pass deliberately omits helpers whose updates cannot reach the output.
    out = cb.solve(m, [(0, 0)], max_passes=2, epsilon=F(1, 10**12))
    assert out["status"] == "BITS" and any(v != 0 for v in seen)
    check_result(m, out, {0})


def test_rejected_replacement_does_not_destroy_previous_durable_row(monkeypatch):
    m = asymmetric_cycle()
    initial = cb.solve(m, [(0, 0)], max_passes=0, epsilon=F(1, 10**8))
    original_commit = cb._commit
    commits = 0
    def refuse_second(m, v, box, state, budget):
        nonlocal commits
        commits += 1
        if commits == 2:
            # No bytes remain for the prospective durable replacement.
            budget.cap = budget.live
        return original_commit(m, v, box, state, budget)
    monkeypatch.setattr(cb, "_commit", refuse_second)
    out = cb.solve(m, [(0, 0)], epsilon=F(1, 10**8))
    assert out["status"] == "MEMORY" and commits == 2
    assert out["bounds"] == initial["bounds"]
    check_result(m, out, {0})


def test_bit_growth_is_admitted_before_rational_multiplication():
    budget = cb._Budget(None, 1 << 20, 64, 100)
    with pytest.raises(cb.Refused, match="prospective rational"):
        budget.mul(F(2**40), F(2**40))
    assert budget.operations == 0 and budget.live == 0
