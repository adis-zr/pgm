"""Semantic and admission controls for the common query representation."""
from dataclasses import FrozenInstanceError
from fractions import Fraction as F
from pathlib import Path
from types import SimpleNamespace
import time

import pytest

from pgm.model.uai import BoundModel, load_bound, original_inventory
from pgm.planning.features import PlanningRefused, inspect_model
from pgm.planning.problem import QueryProblem


CAP = 64 << 20
BINDING = dict(model_sha256="1" * 64, evidence_sha256="2" * 64)


def metadata():
    return dict(cards=[2, 3, 2], evidence={1: 2},
                scopes=[(0, 1), (1, 2), (2,), ()], n_factors=4,
                binding=dict(BINDING), inspection_memory_estimate_bytes=1024,
                unobserved_inventory=[(0, 0), (0, 1), (2, 0), (2, 1)])


def request(**changes):
    values = dict(queries=((0, 1),), epsilon=F(1, 200), delta=F(1, 1000000),
                  mode="auto", seed=17)
    values.update(changes)
    return SimpleNamespace(**values)


def compile_problem(meta=None, req=None, **changes):
    return QueryProblem.from_metadata(metadata() if meta is None else meta,
                                      request() if req is None else req,
                                      deadline=changes.get("deadline", time.monotonic() + 30),
                                      memory_bytes=changes.get("memory_bytes", CAP))


def bound_from_meta(meta, tmp_path):
    import math
    model = dict(cards=meta["cards"], evidence=meta["evidence"],
                 factors=[dict(scope=scope, values=[F(1)] * math.prod(meta["cards"][v] for v in scope))
                          for scope in meta["scopes"]])
    return BoundModel(tmp_path / "in_memory.uai", model, meta["binding"],
                      original_inventory(model), original_inventory(model, observed=True))


def test_descriptor_retains_distant_disconnected_and_scalar_factors():
    problem = compile_problem()
    assert problem.queries == ((0, 1),)
    assert problem.query_variables == (0,)
    assert problem.scopes == ((0, 1), (1, 2), (2,), ())
    assert problem.conditioned_scopes == ((0,), (2,), (2,), ())
    record = problem.compact_record()
    assert record["retained_factor_count"] == 4
    assert record["reduction"] == "identity"
    assert record["global_positive_mass_required"] is True
    assert record["normalization_scope"] == "entire_evidence_conditioned_model"


@pytest.mark.parametrize("queries, expected, variables", [
    (None, ((0, 0), (0, 1), (2, 0), (2, 1)), None),
    ((), (), ()),
    (((1, 2), (1, 0)), ((1, 2), (1, 0)), ()),
    (((2, 1), (0, 0), (2, 0)), ((2, 1), (0, 0), (2, 0)), (0, 2)),
])
def test_original_query_contract_and_target_mask(queries, expected, variables):
    problem = compile_problem(req=request(queries=queries))
    assert problem.queries == queries
    assert problem.requested_coordinates == expected
    assert problem.query_variables == variables
    assert problem.compact_record()["global_positive_mass_required"]


def test_none_and_explicit_full_inventory_have_different_fingerprints():
    all_problem = compile_problem(req=request(queries=None))
    explicit = compile_problem(req=request(queries=all_problem.requested_coordinates))
    assert all_problem.requested_coordinates == explicit.requested_coordinates
    assert all_problem.fingerprint != explicit.fingerprint
    assert all_problem.fingerprint != compile_problem(req=request(queries=())).fingerprint


@pytest.mark.parametrize("change", [
    dict(queries=((0, 0),)), dict(epsilon=F(1, 100)), dict(delta=F(1, 10000)),
    dict(mode="exact"), dict(seed=18),
])
def test_semantic_contract_changes_are_bound(change):
    assert compile_problem().fingerprint != compile_problem(req=request(**change)).fingerprint


def test_query_order_memory_and_source_identity_are_bound():
    forward = compile_problem(req=request(queries=((0, 0), (2, 0))))
    reverse = compile_problem(req=request(queries=((2, 0), (0, 0))))
    assert forward.fingerprint != reverse.fingerprint
    assert compile_problem().fingerprint != compile_problem(memory_bytes=CAP * 2).fingerprint
    changed = metadata()
    changed["binding"]["evidence_sha256"] = "3" * 64
    assert compile_problem().fingerprint != compile_problem(meta=changed).fingerprint
    assert compile_problem().fingerprint == compile_problem(deadline=time.monotonic() + 60).fingerprint


@pytest.mark.parametrize("field,value", [
    ("cards", [2, 4, 2]), ("evidence", {1: 1}),
    ("scopes", [(0, 1), (0, 2), (2,), ()]),
])
def test_graph_semantics_are_bound_even_if_source_hash_is_reused(field, value):
    meta = metadata()
    meta[field] = value
    assert compile_problem(meta).fingerprint != compile_problem().fingerprint


def test_internal_zero_risk_auto_context_retains_exact_contract():
    problem = compile_problem(req=request(delta=F(0)))
    assert problem.mode == "auto"
    assert problem.request_delta == 0
    assert problem.compact_record()["request_delta"] == "0"


def test_nested_descriptor_is_immutable_and_detached_from_metadata():
    meta = metadata()
    problem = compile_problem(meta)
    with pytest.raises(FrozenInstanceError):
        problem.mode = "exact"
    meta["cards"][0] = 4
    meta["evidence"][1] = 0
    meta["scopes"].append((0, 2))
    meta["binding"]["model_sha256"] = "9" * 64
    assert problem.cards == (2, 3, 2)
    assert problem.evidence == ((1, 2),)
    assert len(problem.scopes) == 4
    assert dict(problem.binding) == BINDING
    assert problem.fingerprint == compile_problem().fingerprint


def test_controller_and_exact_worker_compile_identical_semantics(tmp_path):
    path = tmp_path / "chain.uai"
    path.write_text("BAYES\n3\n2 2 2\n3\n2 0 1\n2 1 2\n1 2\n4\n1 2 3 4\n4\n5 6 7 8\n2\n9 10\n")
    Path(str(path) + ".evid").write_text("1 1 0\n")
    deadline = time.monotonic() + 30
    meta = inspect_model(path, forecast=False, deadline=deadline, memory_bytes=CAP)
    req = request(queries=((0, 1), (1, 0)))
    controller = QueryProblem.from_metadata(meta, req, deadline=deadline, memory_bytes=CAP)
    bound = load_bound(path, memory_bytes=CAP)
    worker = QueryProblem.from_bound(bound, queries=req.queries, epsilon=req.epsilon,
                                    request_delta=req.delta, mode=req.mode, seed=req.seed,
                                    memory_bytes=CAP, deadline=deadline)
    assert worker.fingerprint == controller.fingerprint
    assert worker.scopes == controller.scopes == ((0, 1), (1, 2), (2,))
    assert worker.requested_coordinates == controller.requested_coordinates
    # The BAYES header is deliberately unnormalized: it licenses no pruning.
    assert worker.compact_record()["reduction"] == "identity"
    assert worker.compact_record()["retained_factor_count"] == 3


def test_bound_compilation_does_not_visit_or_copy_factor_values(tmp_path):
    class Table:
        def __len__(self): return 4096
        def __iter__(self): raise AssertionError("descriptor must not visit rational tables")
        def __getitem__(self, key): raise AssertionError("descriptor must not copy rational tables")
    meta = metadata()
    bound = bound_from_meta(meta, tmp_path)
    table = Table()
    bound.model["factors"][0]["values"] = table
    req = request()
    problem = QueryProblem.from_bound(bound, queries=req.queries, epsilon=req.epsilon,
                                     request_delta=req.delta, mode=req.mode, seed=req.seed,
                                     memory_bytes=CAP, deadline=time.monotonic() + 30)
    assert bound.model["factors"][0]["values"] is table
    assert problem.fingerprint == compile_problem().fingerprint


def test_expired_descriptor_preserves_original_inventory():
    meta = metadata()
    with pytest.raises(PlanningRefused) as failure:
        compile_problem(meta, deadline=time.monotonic() - 1)
    assert failure.value.kind == "DEADLINE"
    assert failure.value.inventory == meta["unobserved_inventory"]


def test_deadline_is_polled_inside_large_cardinality_pass(monkeypatch):
    from pgm.planning import problem as module
    ticks = iter((0.0, 2.0))
    monkeypatch.setattr(module.time, "monotonic", lambda: next(ticks))
    meta = dict(cards=[2] * 300, evidence={}, scopes=[], n_factors=0,
                binding=BINDING, inspection_memory_estimate_bytes=0)
    with pytest.raises(PlanningRefused) as failure:
        compile_problem(meta, req=request(queries=()), deadline=1.0)
    assert failure.value.kind == "DEADLINE"


def test_descriptor_admission_uses_remaining_headroom():
    meta = metadata()
    problem = compile_problem(meta)
    cap = meta["inspection_memory_estimate_bytes"] + problem.descriptor_charge_bytes - 1
    with pytest.raises(PlanningRefused) as failure:
        compile_problem(meta, memory_bytes=cap)
    assert failure.value.kind == "MEMORY"
    assert failure.value.inventory == meta["unobserved_inventory"]


def test_large_implicit_inventory_is_refused_before_materialization():
    meta = dict(cards=[10**12], evidence={}, scopes=[], n_factors=0,
                binding=BINDING, inspection_memory_estimate_bytes=0)
    with pytest.raises(PlanningRefused) as failure:
        compile_problem(meta, req=request(queries=None), memory_bytes=1 << 20)
    assert failure.value.kind == "MEMORY"


@pytest.mark.parametrize("change", [
    dict(queries=((3, 0),)), dict(queries=((0, 2),)),
    dict(queries=((0, 0), (0, 0))), dict(queries=((False, 0),)),
    dict(queries=((0,),)), dict(delta=F(1)), dict(epsilon=F(0)),
])
def test_invalid_query_contract_refused(change):
    with pytest.raises(PlanningRefused) as failure:
        compile_problem(req=request(**change))
    assert failure.value.kind == "INVALID_TASK"


@pytest.mark.parametrize("field,value", [
    ("cards", [2, True, 2]), ("evidence", {1: 3}),
    ("scopes", [(0, 0), (1, 2), (2,), ()]),
    ("scopes", [(0, 9), (1, 2), (2,), ()]), ("n_factors", 5),
])
def test_malformed_structure_refused(field, value):
    meta = metadata()
    meta[field] = value
    with pytest.raises(PlanningRefused) as failure:
        compile_problem(meta)
    assert failure.value.kind == "INVALID_TASK"


def test_missing_scopes_only_permitted_for_explicit_factorless_model():
    meta = metadata()
    del meta["scopes"]
    with pytest.raises(PlanningRefused):
        compile_problem(meta)
    meta["n_factors"] = 0
    assert compile_problem(meta).scopes == ()


@pytest.mark.parametrize("binding", [{}, {"test": "fixture"},
                                      dict(model_sha256="X" * 64, evidence_sha256="2" * 64)])
def test_noncanonical_source_binding_refused(binding):
    meta = metadata()
    meta["binding"] = binding
    with pytest.raises(PlanningRefused) as failure:
        compile_problem(meta)
    assert failure.value.kind == "BINDING"
