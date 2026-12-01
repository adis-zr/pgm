"""Full mathematical validation followed by query-sized worker publication."""
from copy import deepcopy
from fractions import Fraction as F
import json
from types import SimpleNamespace

import pytest

from pgm.validation import publication as p


BINDING = dict(model_sha256="a" * 64, evidence_sha256="b" * 64)
INVENTORY = [(0, 0), (0, 1), (0, 2), (1, 0), (1, 1)]


def row(v, a, value):
    return dict(variable=v, state=a, guarantee="EXACT", lo=value, hi=value, point=value)


def raw_result():
    return dict(binding=BINDING, outcome="COMPLETE", positive_mass_witness=True,
                answers=[row(0, a, "1/3") for a in range(3)]
                        + [row(1, a, "1/2") for a in range(2)])


@pytest.mark.parametrize("demand", [None, (), ((0, 1),), ((1, 1), (0, 0)), tuple(INVENTORY)])
def test_projection_is_an_exact_subsequence_after_full_validation(demand):
    raw = raw_result()
    before = deepcopy(raw)
    full = p.normalize_result(raw, INVENTORY, BINDING, F(1, 200))
    projected = p.normalize_result(raw, INVENTORY, BINDING, F(1, 200), publication_inventory=demand)
    wanted = INVENTORY if demand is None else demand
    lookup = {(r["variable"], r["state"]): r for r in full["answers"]}
    assert projected["answers"] == [lookup[q] for q in wanted]
    assert projected["K"] == projected["published"] == len(wanted)
    assert projected["outcome"] == "COMPLETE"
    assert projected["positive_mass_witness"] is True
    assert projected["binding"] == full["binding"]
    assert raw == before
    if demand is not None:
        assert projected["publication_projection"]["validated_published"] == 5
        assert projected["publication_projection"]["validated_inventory_count"] == 5


@pytest.mark.parametrize("defect", ["duplicate", "outside", "label", "malformed", "type", "interval", "exact_width", "simplex"])
@pytest.mark.parametrize("demand", [(), ((0, 0),)])
def test_projection_cannot_hide_a_defective_unrequested_row(defect, demand):
    raw = raw_result()
    if defect == "duplicate":
        raw["answers"].append(deepcopy(raw["answers"][-1]))
    elif defect == "outside":
        raw["answers"][-1]["state"] = 2
    elif defect == "label":
        raw["answers"][-1]["guarantee"] = "UNPROVED"
    elif defect == "malformed":
        raw["answers"][-1]["point"] = "bad rational"
    elif defect == "type":
        raw["answers"][-1]["point"] = []
    elif defect == "interval":
        raw["answers"][-1]["lo"] = "3/4"
    elif defect == "exact_width":
        raw["answers"][-1]["lo"] = "499/1000"
    else:
        raw["answers"][-2:] = [row(1, a, "3/4") for a in range(2)]
    with pytest.raises(p.AdapterRefused) as error:
        p.normalize_result(raw, INVENTORY, BINDING, F(1, 200), publication_inventory=demand)
    assert error.value.kind == "CERTIFICATE_DEFECT"


@pytest.mark.parametrize("witness", [None, False])
@pytest.mark.parametrize("demand", [(), ((0, 0),)])
def test_projection_does_not_hide_published_rows_without_global_mass(witness, demand):
    raw = raw_result()
    raw["positive_mass_witness"] = witness
    with pytest.raises(p.AdapterRefused, match="positive-mass witness"):
        p.normalize_result(raw, INVENTORY, BINDING, F(1, 200), publication_inventory=demand)


def test_missing_unrequested_states_are_unknown_in_full_simplex():
    raw = raw_result()
    raw["answers"] = [row(0, 0, "1/3")]
    result = p.normalize_result(raw, INVENTORY, BINDING, F(1, 200), publication_inventory=((0, 0),))
    assert result["outcome"] == "COMPLETE"
    assert result["answers"][0]["point"] == "1/3"
    assert result["publication_projection"]["validated_published"] == 1


@pytest.mark.parametrize("demand", [((0, 0), (0, 0)), ((9, 0),)])
def test_projection_must_be_a_distinct_original_subinventory(demand):
    with pytest.raises(p.AdapterRefused):
        p.normalize_result(raw_result(), INVENTORY, BINDING, F(1, 200), publication_inventory=demand)


def test_query_sized_normal_and_suppression_encoding_preserve_a_valid_answer(tmp_path, monkeypatch):
    inventory = [(v, a) for v in range(60) for a in range(2)]
    raw = dict(binding=BINDING, outcome="COMPLETE", positive_mass_witness=True,
               answers=[row(v, a, "1/2") for v, a in inventory])
    full = p.normalize_result(raw, inventory, BINDING, F(1, 200))
    query = p.normalize_result(raw, inventory, BINDING, F(1, 200), publication_inventory=((0, 0),))
    clock = [0.0]
    original_encoder = json.dumps
    encoded_rows = []

    def charged_encoder(value, *args, **kwargs):
        count = len(value.get("answers", ()))
        encoded_rows.append(count)
        clock[0] += count / 1000
        return original_encoder(value, *args, **kwargs)

    monkeypatch.setattr(p.json, "dumps", charged_encoder)
    monkeypatch.setattr(p.time, "monotonic", lambda: clock[0])
    full_path, query_path = tmp_path / "full.json", tmp_path / "query.json"
    p.write_result(full_path, full, inventory, deadline=.1, started=0)
    assert json.loads(full_path.read_text())["published"] == 0
    assert encoded_rows == [120, 120]
    clock[0] = 0
    encoded_rows.clear()
    p.write_result(query_path, query, ((0, 0),), deadline=.1, started=0)
    delivered = json.loads(query_path.read_text())
    assert delivered["published"] == 1 and delivered["hard_deadline_respected"]
    assert delivered["answers"] == query["answers"]
    assert encoded_rows == [1, 1]
    clock[0] = 1
    p.write_result(tmp_path / "expired.json", query, ((0, 0),), deadline=.1, started=0)
    expired = json.loads((tmp_path / "expired.json").read_text())
    assert expired["published"] == 0 and expired["K"] == 1
    assert expired["hard_deadline_respected"] is False
    assert expired["positive_mass_witness"] is None
    assert expired["publication_projection"]["emitted_published"] == 0
    assert expired["publication_projection"]["staged_emitted_published"] == 1


@pytest.mark.parametrize("outcome", ["ZERO_EVIDENCE", "CERTIFICATE_DEFECT", "INVALID_TASK", "BINDING"])
def test_empty_projection_cannot_upgrade_a_fatal_result_with_stale_mass(outcome):
    raw = raw_result()
    raw.update(outcome=outcome, answers=[])
    with pytest.raises(p.AdapterRefused):
        p.normalize_result(raw, INVENTORY, BINDING, F(1, 200), publication_inventory=())


@pytest.mark.parametrize("queries", [(), ((0, 0), (0, 1))])
@pytest.mark.parametrize("defect", ["bad_row", "type", "bad_container", "simplex", "fatal"])
def test_worker_validation_failure_cannot_supply_controller_mass(tmp_path, monkeypatch, queries, defect):
    from pgm import InferenceRequest, switchboard
    from pgm.backends import worker
    model = tmp_path / "model.uai"
    model.write_text("MARKOV\n2\n2 2\n2\n1 0\n1 1\n2\n1 1\n2\n1 1\n")
    model.with_suffix(".uai.evid").write_text("1 0 1\n")

    def invalid_backend(bound, context):
        out = dict(binding=bound.binding, positive_mass_witness=True,
                   mechanism=dict(positive_mass_witness=True), outcome="COMPLETE",
                   answers=[row(1, a, "1/2") for a in range(2)])
        if defect == "bad_row": out["answers"][-1]["lo"] = "9/10"
        elif defect == "type": out["answers"][-1]["point"] = []
        elif defect == "bad_container": out["answers"][-1] = []
        elif defect == "simplex": out["answers"] = [row(1, a, "3/4") for a in range(2)]
        else: out.update(outcome="ZERO_EVIDENCE", answers=[])
        return out

    choice = dict(backend="block", reason="full-validation control", allowance_fraction=1.0,
                  structural_route="auto")
    monkeypatch.setattr(switchboard, "candidate_plan", lambda *args: [choice])
    monkeypatch.setitem(worker.BACKENDS, "block", invalid_backend)
    observed = []

    def attempt(planned, request, deadline, directory, number):
        args = SimpleNamespace(input=request.model, output=directory / "worker.json", backend="block",
            deadline=deadline, epsilon=request.epsilon, delta=request.delta / 2,
            request_delta=request.delta, seed=request.seed, memory_bytes=request.memory_mib << 20,
            memory_mib=request.memory_mib, mode=request.mode, structural_route="auto", configuration=None,
            policy="automatic", expected_binding=planned["expected_binding"], queries=request.queries,
            expected_problem=planned["expected_problem"])
        result = worker.run(args)
        observed.append(result)
        return result, dict(backend="block", outcome=result["outcome"], accepted=True)

    monkeypatch.setattr(switchboard, "run_attempt", attempt)
    result = switchboard.solve(InferenceRequest(model, queries=queries, budget=15, memory_mib=512)).data
    assert len(observed) == 1
    assert observed[0]["positive_mass_witness"] is None
    assert observed[0]["mechanism"]["positive_mass_witness"] is None
    assert observed[0]["published"] == 0
    assert result["positive_mass_witness"] is False
    assert result["outcome"] != "COMPLETE"
    assert result["published"] == 0
    assert all(r["guarantee"] == "NOT_PUBLISHED" for r in result["answers"])
