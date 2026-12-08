"""Positive cyclic binary pairwise selection. No qualification fixtures."""
from copy import deepcopy
from fractions import Fraction as F
from itertools import product
import math
import time

import pytest

from pgm import InferenceRequest, infer, switchboard
from pgm.planning import pairwise as P
from pgm.planning.decisions import validate_plan
from pgm.planning.execution import PlannedAttempt
from pgm.planning.features import inspect_model, PlanningRefused
from pgm.planning.problem import QueryProblem
from pgm.planning.stream_cost import arithmetic_counts
from pgm.policies import automatic

QUERY = [(3, 1), (0, 0), (0, 1)]


def source(tmp_path, sides=2, forest=False, zero=False):
    path = tmp_path / "anonymous.uai"
    edges = [(a, b) for a in range(sides) for b in range(sides, 2*sides)]
    if forest:
        edges.pop()
    table = "0 2 3 5" if zero else "1 2 3 5"
    lines = ["MARKOV", str(2*sides), " ".join(["2"]*(2*sides)), str(len(edges))]
    lines += [f"2 {a} {b}" for a, b in edges]
    lines += ["4", table]*len(edges)
    path.write_text("\n".join(lines)+"\n")
    return path


def setup(path, query=QUERY, mode="deterministic"):
    request = InferenceRequest(path, budget=10, memory_mib=256, mode=mode, queries=query)
    mask = None if query is None else tuple(sorted({v for v, _ in query}))
    m = inspect_model(path, query_variables=mask, memory_bytes=256 << 20)
    m["query_contract"] = dict(requested_coordinates=len(query) if query is not None else len(m["inventory"]))
    return m, request


def check_truth(d):
    assert d["outcome"] == "COMPLETE" and d["positive_mass_witness"]
    weights = {}
    for x in product((0, 1), repeat=4):
        weights[x] = math.prod((1, 2, 3, 5)[2*x[i]+x[j]] for i in (0, 1) for j in (2, 3))
    assert [(r["variable"], r["state"]) for r in d["answers"]] == QUERY
    for row, (v, s) in zip(d["answers"], QUERY, strict=True):
        truth = F(sum(w for x, w in weights.items() if x[v] == s), sum(weights.values()))
        lo, hi, point = map(F, (row["lo"], row["hi"], row["point"]))
        assert lo <= truth <= hi and lo <= point <= hi and abs(point-truth) <= F(1, 200)
        assert max(hi-point, point-lo) <= F(1, 200)
        assert row["guarantee"] in ("DETERMINISTIC", "EXACT")
    assert d["hard_deadline_respected"]


@pytest.mark.parametrize("query", [None, QUERY, [(2, 1)], [(i, 0) for i in range(4)]])
def test_component_and_demand_units_and_no_double_charge(tmp_path, query):
    m, req = setup(source(tmp_path), query)
    choices = automatic.candidates(m, req, 9)
    info = m["method_choice"]
    assert info["status"] == "PRICED" and info["construction_s"] <= .005
    assert {c["structural_route"] for c in choices[:2]} == {"stream", "support"}
    assert [c["backend"] for c in choices[2:]] == ["block", "quotient"]
    quotes = info["quotes"]
    assert P.winner(quotes) == choices[0]["structural_route"] == info["selected"]
    for route, cost in quotes.items():
        assert cost["remaining_seconds"] == pytest.approx(sum(cost["phases_seconds"].values()))
        assert info["total_api_s"][route] == pytest.approx(
            info["paid_controller_s"] + info["api_shell_estimate_s"] + cost["remaining_seconds"])
        assert cost["calibration"] == P.CALIBRATION
        assert cost["phases_seconds"]["global_kernel"] > 0
        assert cost["phases_seconds"]["recovery_kernel"] > 0
    s, c = quotes["stream"], quotes["support"]
    assert s["unit_kind"] != c["unit_kind"]
    assert c["global_units"] == m["native_forecast"].get("forward_volume", m["native_forecast"]["sum_product"])
    assert c["recovery_units"] == m["native_forecast"].get("selected_reverse_volume", c["global_units"])
    mask = {v for v, _ in query} if query else set(range(4))
    a = arithmetic_counts(2, 2, sorted(mask & {0, 1}), sorted(v-2 for v in mask if v >= 2))
    assert s["global_units"]+s["recovery_units"] == a["retained_arithmetic"]
    assert s["global_units"] == arithmetic_counts(2, 2, [], [])["retained_arithmetic"]


def test_incumbent_tie_and_incomparable_phases(tmp_path):
    m, req = setup(source(tmp_path))
    automatic.candidates(m, req, 9)
    q = deepcopy(m["method_choice"]["quotes"])
    q["stream"]["remaining_seconds"] = q["support"]["remaining_seconds"]
    assert P.winner(q) == "stream"
    q["support"]["calibration"] = "different"
    with pytest.raises(ValueError):
        P.winner(q)


def test_real_forecasts_can_prefer_stream_on_high_width(tmp_path):
    m, req = setup(source(tmp_path, sides=18), query=None)
    decisions = automatic.candidates(m, req, 9)
    assert m["method_choice"]["status"] == "PRICED"
    assert decisions[0]["structural_route"] == "stream"
    assert decisions[1]["structural_route"] == "support"


@pytest.mark.parametrize("change", ["rate", "order", "units", "volume", "memory", "mask", "deadline", "overhead", "no_native"])
def test_failed_optional_work_retains_incumbent_and_charges_time(tmp_path, monkeypatch, change):
    m, req = setup(source(tmp_path))
    if change == "rate":
        monkeypatch.setitem(P.RATES, "support_kernel", [math.nan])
    elif change == "order":
        m["native_forecast"]["order"] = [2, 1, 0, 2]
    elif change == "units":
        m["native_forecast"]["sum_product"] += 1
    elif change == "volume":
        del m["native_forecast"]["forward_volume"]
    elif change == "mask":
        m["native_forecast"]["query_variables"] = [1]
    elif change == "memory":
        m["inspection_memory_estimate_bytes"] = (256 << 20)-64
    elif change == "deadline":
        monkeypatch.setattr(P, "MAX_SECONDS", 0.)
    elif change == "overhead":
        m["bipartition_sizes"] = [[1, 2]]*256
    else:
        m["native_forecast"] = None
    legacy = automatic._legacy_candidates(m, req, 9)
    assert automatic.candidates(m, req, 9) == legacy
    assert m["method_choice"]["status"] == "RETAINED"
    assert m["method_choice"]["reason"] and m["method_choice"]["construction_s"] >= 0


@pytest.mark.parametrize("kind", ["exact", "auto", "forest", "zero", "higher", "nonbinary"])
def test_noninterference(tmp_path, kind):
    m, req = setup(source(tmp_path, forest=kind=="forest", zero=kind=="zero"),
                   mode=kind if kind in ("exact", "auto") else "deterministic")
    if kind == "higher":
        m["max_arity"] = 3
    if kind == "nonbinary":
        m["cards"][1] = 3
        m["max_cardinality"] = 3
    assert automatic.candidates(m, req, 9) == automatic._legacy_candidates(m, req, 9)
    assert "method_choice" not in m


def test_problem_packet_consumption_and_only_distinct_zero_risk_alternatives(tmp_path):
    m, req = setup(source(tmp_path))
    problem = QueryProblem.from_metadata(m, req, deadline=math.inf, memory_bytes=256 << 20)
    choices = automatic.candidates(m, req, 9)
    checked = validate_plan(m, problem, req, choices, remaining=9, deadline=math.inf)
    for choice in checked[:2]:
        attempt = PlannedAttempt.create(problem, req.policy, choice)
        packet = PlannedAttempt.from_packet(attempt.packet())
        kwargs = dict(backend="structural", route=choice["structural_route"], policy="automatic")
        config = packet.consume(problem, **kwargs)
        assert config["choice_id"] == m["method_choice"]["id"]
        with pytest.raises(ValueError):
            packet.consume(problem, configuration=dict(config, choice_id="another"), **kwargs)
    for mutation in ("repeat", "id", "order"):
        forged = deepcopy(choices)
        if mutation == "repeat":
            forged[1] = forged[0]
        elif mutation == "id":
            forged[1]["configuration"]["choice_id"] = "another"
        else:
            a = next(x for x in forged if x["structural_route"] == "support")
            a["configuration"]["native_exact"]["identity"]["order"].reverse()
        with pytest.raises(PlanningRefused):
            validate_plan(m, problem, req, forged, remaining=9, deadline=math.inf)


@pytest.mark.parametrize("first,refusals", [("support", 0), ("support", 1), ("stream", 1), ("support", 2)])
def test_paid_refusal_continuation_real_worker(tmp_path, monkeypatch, first, refusals):
    path = source(tmp_path)
    real = switchboard.run_attempt
    launched = []
    if first == "stream":
        # Only inject the order of the two already admitted test alternatives.
        monkeypatch.setattr(P, "winner", lambda quotes: "stream")

    def run(choice, request, deadline, directory, number):
        launched.append((choice["backend"], choice["structural_route"], deadline, choice["execution_window"]))
        if number < refusals:
            time.sleep(.002)
            return None, dict(backend="structural", outcome="MEMORY", accepted=False, delta="0")
        return real(choice, request, deadline, directory, number)

    monkeypatch.setattr(switchboard, "run_attempt", run)
    d = infer(path, budget=8, memory_mib=256, queries=QUERY, mode="deterministic", delta="1/100").to_dict()
    check_truth(d)
    assert launched[0][1] == first
    assert len(launched) == refusals+1
    if refusals:
        assert {a[1] for a in launched[:2]} == {"stream", "support"}
        assert launched[0][3]["selected_at"] < launched[1][3]["selected_at"]
    assert len({a[2] for a in launched}) == 1
    a = d["attempts"][-1]
    assert a["accepted"] and a["worker_problem"] == d["query_problem"]["fingerprint"]
    assert a["query_transport"]["kind"] == "owned-file" and a["query_transport"]["coordinates"] == 3
    assert a["worker_publication_projection"]["validated_inventory_count"] == 8
    assert all(x["prospective_delta"] == "0" for x in [c["planning_evidence"] for c in d["dispatch"][:2]])
    assert sum(map(F, d["risk_allocations"].values())) == F(1, 100)
    if refusals == 2:
        assert a["backend"] == "block" and F(a["delta"]) == F(1, 200)
    else:
        assert a["configuration"]["choice_id"] == d["planning"]["method_choice"]["id"]
        assert a["execution_plan_fingerprint"] and a["worker_commit"]["structural_route"] == a["structural_route"]
        if a["structural_route"] == "support":
            assert a["mechanism"]["certificate"]["order"] == a["configuration"]["native_exact"]["identity"]["order"]
            assert a["mechanism"]["certificate"]["query_variables"] == [0, 3]
        else:
            assert a["mechanism"]["stats"]["query_projection"]["original_variables"] == [0, 3]


@pytest.mark.parametrize("decline", [False, True])
def test_file_transport_timing_and_inventory_on_worker_return(tmp_path, monkeypatch, decline):
    """Exercise the transport clock alongside the pre-transport startup checks."""
    from types import SimpleNamespace
    import json
    from pgm.backends import worker
    from pgm.validation.publication import AdapterRefused

    model = tmp_path / "uniform.uai"
    model.write_text("MARKOV\n1\n2\n1\n1 0\n2\n1 1\n")
    args = SimpleNamespace(input=model, output=tmp_path / "answer.json", backend="block",
        deadline=time.monotonic()+5, epsilon=F(1,200), delta=F(1,1000000), seed=1,
        memory_bytes=256 << 20, memory_mib=256, mode="auto", structural_route="auto",
        configuration=None, policy="accepted", expected_binding=None)

    def adapter(bound, context):
        if decline:
            raise AdapterRefused("MEMORY", "injected admission refusal")
        return dict(outcome="COMPLETE", positive_mass_witness=True, binding=bound.binding,
                    mechanism={}, answers=[dict(var=0, state=a, lo="1/2", hi="1/2",
                    point="1/2", guarantee="EXACT") for a in range(2)])

    monkeypatch.setitem(worker.BACKENDS, "block", adapter)
    worker.run(args)
    d = json.loads(args.output.read_text())
    phases = {"source_parse_s", "query_transport_s", "query_problem_s", "adapter_s"}
    if not decline:
        phases.update(("checkpoint_s", "normalization_s"))
    assert set(d["runtime_timings"]) == phases
    assert all(t >= 0 for t in d["runtime_timings"].values())
    assert d["K"] == 2 and d["published"] == (0 if decline else 2)
    assert d["outcome"] == ("MEMORY" if decline else "COMPLETE")
