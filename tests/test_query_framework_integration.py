"""The common query problem preserves semantics across planning and execution.

These fixtures deliberately include factors outside the requested variables.
They prohibit treating a query-aware computation as the query-induced graph.
"""
from fractions import Fraction as F
from itertools import product
import math
from types import SimpleNamespace
import time

import pytest

from pgm import InferenceRequest, switchboard
from pgm.backends import worker
from pgm.backends.base import AdapterContext
from pgm.model.uai import load_bound
from pgm.planning.problem import QueryProblem
from pgm.validation.publication import AdapterRefused


def _model(tmp_path, cards, factors, *, evidence=None, header="MARKOV", name="model"):
    path = tmp_path / (name + ".uai")
    lines = [header, str(len(cards)), " ".join(map(str, cards)), str(len(factors))]
    lines.extend(" ".join(map(str, [len(scope), *scope])) for scope, _ in factors)
    for scope, values in factors:
        assert len(values) == math.prod(cards[v] for v in scope)
        lines.extend([str(len(values)), " ".join(map(str, values))])
    path.write_text("\n".join(lines) + "\n")
    if evidence is not None:
        tokens = [len(evidence)]
        for variable, state in sorted(evidence.items()):
            tokens.extend([variable, state])
        path.with_suffix(".uai.evid").write_text(" ".join(map(str, tokens)) + "\n")
    return path


def _exact_mass(cards, factors, query, evidence=None):
    """Independent small-state reference, using declared UAI table order."""
    numerator = denominator = F(0)
    for assignment in product(*(range(card) for card in cards)):
        if any(assignment[v] != a for v, a in (evidence or {}).items()):
            continue
        weight = F(1)
        for scope, values in factors:
            index = 0
            for variable in scope:
                index = index * cards[variable] + assignment[variable]
            weight *= F(values[index])
        denominator += weight
        if assignment[query[0]] == query[1]:
            numerator += weight
    return numerator, denominator


def _assert_exact_answer(result, variable, state, truth):
    assert result["outcome"] == "COMPLETE", result
    assert result["positive_mass_witness"] is True
    row = next(r for r in result["answers"]
               if (r["variable"], r["state"]) == (variable, state))
    assert row["guarantee"] == "EXACT"
    assert F(row["lo"]) == F(row["hi"]) == F(row["point"]) == truth


def test_distant_factor_remains_in_a_single_variable_query(tmp_path):
    cards = [2, 2, 2]
    answers = []
    for index, remote in enumerate(([1, 9], [9, 1])):
        factors = [((0, 1), [3, 1, 1, 3]), ((1, 2), [5, 1, 1, 5]),
                   ((2,), remote)]
        path = _model(tmp_path, cards, factors, name=f"chain{index}")
        numerator, denominator = _exact_mass(cards, factors, (0, 0))
        result = switchboard.solve(InferenceRequest(
            path, queries=((0, 0),), mode="exact", budget=15, memory_mib=512)).data
        _assert_exact_answer(result, 0, 0, numerator / denominator)
        answers.append(F(result["answers"][0]["point"]))
    assert answers == [F(11, 30), F(19, 30)]


def test_bayes_header_does_not_prove_descendant_cpt_normalization(tmp_path):
    cards = [2, 2, 2]
    # An unnormalized child table carries information about variable 0 even
    # without observing the child. Removing it would return the wrong 1/2.
    factors = [((0,), [1, 1]), ((1,), [1, 1]),
               ((0, 1, 2), [1, 1, 1, 1, 9, 9, 9, 9])]
    path = _model(tmp_path, cards, factors, header="BAYES")
    numerator, denominator = _exact_mass(cards, factors, (0, 0))
    assert numerator / denominator == F(1, 10)
    result = switchboard.solve(InferenceRequest(
        path, queries=((0, 0),), mode="exact", budget=15, memory_mib=512)).data
    _assert_exact_answer(result, 0, 0, F(1, 10))


@pytest.mark.parametrize("queries,evidence", [
    (((0, 0),), None),
    (((0, 0), (0, 1)), {0: 0}),
    ((), {0: 0}),
])
def test_disconnected_zero_mass_is_required_even_for_empty_or_observed_query(
        tmp_path, queries, evidence):
    path = _model(tmp_path, [2, 2], [((0,), [1, 1]), ((1,), [0, 0])],
                  evidence=evidence)
    result = switchboard.solve(InferenceRequest(
        path, queries=queries, mode="exact", budget=15, memory_mib=512)).data
    assert result["outcome"] == "ZERO_EVIDENCE", result
    assert result["positive_mass_witness"] is False
    assert result["published"] == 0
    assert result["K"] == len(queries)
    assert all(row["guarantee"] == "NOT_PUBLISHED" for row in result["answers"])


def _worker_case(tmp_path, queries=((1, 0),)):
    path = _model(tmp_path, [2, 3], [((0,), [1, 1]), ((1,), [1, 1, 1])],
                  evidence={0: 1})
    bound = load_bound(path, memory_bytes=512 << 20)
    deadline = time.monotonic() + 15
    problem = QueryProblem.from_bound(
        bound, queries=queries, epsilon=F(1, 200), request_delta=F(1, 10**6),
        mode="auto", seed=1, memory_bytes=512 << 20, deadline=deadline)
    args = SimpleNamespace(
        input=path, output=tmp_path / "worker.json", backend="block",
        deadline=deadline, epsilon=F(1, 200), delta=F(1, 2 * 10**6),
        request_delta=F(1, 10**6), seed=1, memory_bytes=512 << 20,
        memory_mib=512, mode="auto", structural_route="auto", configuration=None,
        policy="automatic", expected_binding=bound.binding, queries=queries,
        expected_problem=problem.fingerprint)
    return args, bound, problem


@pytest.mark.parametrize("change", [
    {"expected_problem": "0" * 64},
    {"queries": ((1, 1),)},
    {"epsilon": F(1, 100)},
    {"seed": 2},
    {"mode": "exact"},
    {"memory_bytes": 511 << 20, "memory_mib": 511},
    {"request_delta": F(1, 2 * 10**6), "delta": F(1, 4 * 10**6)},
])
def test_worker_reconstructs_problem_and_refuses_changed_contract_before_adapter(
        tmp_path, monkeypatch, change):
    args, bound, _ = _worker_case(tmp_path)
    calls = []
    monkeypatch.setitem(worker.BACKENDS, "block", lambda *a: calls.append(a))
    for key, value in change.items():
        setattr(args, key, value)
    result = worker.run(args)
    assert calls == []
    assert result["outcome"] == "BINDING", result
    assert result["published"] == 0
    assert [(row["variable"], row["state"]) for row in result["answers"]] == bound.inventory


@pytest.mark.parametrize("allocated_delta", [F(0), F(1, 4 * 10**6), F(1, 10**6)])
def test_worker_requires_exact_prospective_policy_risk_share(
        tmp_path, monkeypatch, allocated_delta):
    args, bound, _ = _worker_case(tmp_path)
    args.delta = allocated_delta
    calls = []
    monkeypatch.setitem(worker.BACKENDS, "block", lambda *a: calls.append(a))
    result = worker.run(args)
    assert calls == []
    assert result["outcome"] == "BINDING", result
    assert result["published"] == 0 and result["K"] == len(bound.inventory)


def test_worker_delivers_shared_problem_but_normalizes_full_original_inventory(
        tmp_path, monkeypatch):
    args, bound, problem = _worker_case(tmp_path)
    seen = []

    def backend(actual_bound, context):
        shared = context.bound_problem(actual_bound)
        seen.append((shared.fingerprint, shared.queries, shared.query_variables))
        assert context.problem is shared
        return dict(outcome="COMPLETE", binding=actual_bound.binding,
                    positive_mass_witness=True, mechanism={}, answers=[dict(
                        variable=1, state=0, guarantee="EXACT",
                        lo="1/3", hi="1/3", point="1/3")])

    monkeypatch.setitem(worker.BACKENDS, "block", backend)
    result = worker.run(args)
    assert seen == [(problem.fingerprint, ((1, 0),), (1,))]
    assert result["query_problem"]["fingerprint"] == problem.fingerprint
    assert result["outcome"] == "COMPLETE" and result["published"] == 1
    assert result["K"] == 1
    assert result["publication_projection"]["validated_inventory_count"] == len(bound.inventory) == 3
    assert [(row["variable"], row["state"]) for row in result["answers"]] == [(1, 0)]


@pytest.mark.parametrize("queries", [None, (), ((0, 0), (0, 1))])
def test_worker_does_not_shortcut_global_mass_for_any_query_shape(
        tmp_path, monkeypatch, queries):
    args, bound, problem = _worker_case(tmp_path, queries=queries)
    seen = []

    def backend(actual_bound, context):
        shared = context.bound_problem(actual_bound)
        seen.append(shared.queries)
        return dict(outcome="ZERO_EVIDENCE", binding=actual_bound.binding,
                    positive_mass_witness=False, answers=[])

    monkeypatch.setitem(worker.BACKENDS, "block", backend)
    result = worker.run(args)
    assert seen == [queries]
    assert result["query_problem"]["fingerprint"] == problem.fingerprint
    assert result["outcome"] == "ZERO_EVIDENCE"
    assert result["published"] == 0 and result["K"] == (len(bound.inventory) if queries is None else 0)


def test_adapter_context_rejects_a_second_query_interpretation(tmp_path):
    args, bound, problem = _worker_case(tmp_path)
    context = AdapterContext(
        deadline=args.deadline, epsilon=args.epsilon, delta=args.delta,
        request_delta=args.request_delta, seed=args.seed, memory_bytes=args.memory_bytes,
        mode=args.mode, policy=args.policy, queries=((1, 2),), problem=problem)
    with pytest.raises(AdapterRefused) as error:
        context.bound_problem(bound)
    assert error.value.kind == "BINDING"


@pytest.mark.parametrize("ack", ["correct", "missing", "wrong"])
def test_controller_accepts_only_the_acknowledged_query_problem(tmp_path, monkeypatch, ack):
    path = _model(tmp_path, [2], [((0,), [1, 1])])
    choice = dict(backend="block", reason="bounded test fallback",
                  allowance_fraction=1.0, structural_route="auto")
    monkeypatch.setattr(switchboard, "candidate_plan", lambda *a: [choice])
    calls = []

    def attempt(planned, request, deadline, directory, number):
        calls.append(planned)
        result = dict(outcome="COMPLETE", binding=planned["expected_binding"],
                      delta=str(request.delta / 2), positive_mass_witness=True,
                      answers=[dict(variable=0, state=state, guarantee="EXACT",
                                    lo="1/2", hi="1/2", point="1/2") for state in range(2)])
        if ack != "missing":
            result["query_problem"] = dict(fingerprint=(planned["expected_problem"]
                                                       if ack == "correct" else "f" * 64))
        return result, dict(backend="block", outcome="COMPLETE", accepted=True)

    monkeypatch.setattr(switchboard, "run_attempt", attempt)
    result = switchboard.solve(InferenceRequest(path, budget=15, memory_mib=512)).data
    assert len(calls) == 1
    assert len(calls[0]["expected_problem"]) == 64
    if ack == "correct":
        assert result["outcome"] == "COMPLETE" and result["published"] == 2
    else:
        assert result["outcome"] == "CERTIFICATE_DEFECT" and result["published"] == 0
        assert all(row["guarantee"] == "NOT_PUBLISHED" for row in result["answers"])


def test_preconstruction_refusal_keeps_next_admitted_option(tmp_path, monkeypatch):
    path = _model(tmp_path, [2], [((0,), [1, 1])])
    choices = [dict(backend=name, reason="boundary fixture", allowance_fraction=.5,
                    structural_route="auto") for name in ("block", "structural")]
    monkeypatch.setattr(switchboard, "candidate_plan", lambda *a: choices)

    def attempt(planned, request, deadline, directory, number):
        result = dict(binding=planned["expected_binding"], published=0,
                      positive_mass_witness=False, answers=[], query_problem=None)
        if number == 0:
            result["outcome"] = "BITS"
        else:
            result.update(outcome="COMPLETE", published=2, positive_mass_witness=True,
                          query_problem=dict(fingerprint=planned["expected_problem"]),
                          answers=[dict(variable=0, state=a, guarantee="EXACT",
                                        lo="1/2", hi="1/2", point="1/2") for a in range(2)])
        return result, dict(backend=planned["backend"], outcome=result["outcome"], accepted=True)

    monkeypatch.setattr(switchboard, "run_attempt", attempt)
    result = switchboard.solve(InferenceRequest(path, budget=15, memory_mib=512)).data
    assert result["outcome"] == "COMPLETE" and result["published"] == 2
    assert result["attempts"][0]["query_problem_not_constructed"] is True
    assert result["backend"] == "structural"
