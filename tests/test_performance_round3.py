"""Prospective round-3 gates: policy identity, exact partial losses and attribution."""
import copy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmarks/external"))
import analyze_performance as a
import run_performance as runner


def test_round3_matrix_contract_and_frozen_closure():
    plan = json.loads(runner.PROTOCOL_PATH.read_text())
    assert plan["schema"] == "PGM_UNTUNED_PERFORMANCE_PLAN_3"
    assert plan["arms"] == list(runner.ARMS)
    assert len(runner.task_inventory()) * len(runner.ARMS) * len(plan["replicates"]) == 732
    assert runner.BASELINE_COMMIT == plan["baseline_commit"] == "a862f8e25ce214f5dbbe66b457e15a349c9004c1"
    assert runner.contract("BASE_AUTOMATIC") == runner.contract("PGM_AUTOMATIC")
    assert runner.contract("BASE_AUTOMATIC")["policy"] == "automatic"
    assert "BASE_AUTOMATIC" in a.PUBLIC_ARMS
    assert "replay_performance3.py" in runner.HARNESS_NAMES
    assert all((ROOT / "benchmarks/external" / name).is_file() for name in runner.HARNESS_NAMES)
    assert plan["budget"]["total_ceiling_seconds"] == sum(plan["budget"][key] for key in ("development_ceiling_seconds", "qualification_ceiling_seconds", "scored_ceiling_seconds", "contingency_seconds"))


def _partial():
    rows = [dict(task="t", arm=arm, replicate=repeat, complete_within_contract=False)
            for arm in ("BASE_ACCEPTED", "PGM_ACCEPTED", "BASE_AUTOMATIC", "PGM_AUTOMATIC") for repeat in (1, 2)]
    delivered = {(r["task"], r["arm"], r["replicate"]): {} for r in rows}
    for repeat in (1, 2): delivered["t", "BASE_AUTOMATIC", repeat] = {"0:0": {}, "0:1": {}}
    return rows, delivered


def test_partial_gate_requires_same_original_coordinate_both_repeats():
    rows, delivered = _partial()
    delivered["t", "PGM_AUTOMATIC", 1] = {"0:1": {}}
    delivered["t", "PGM_AUTOMATIC", 2] = {"0:0": {}}
    result = a.confirmed_partial_losses(rows, delivered, ["t"], [1, 2])
    assert result["decision"] == "PASS"
    assert len(result["pairs"]["automatic_vs_automatic"]["all_per_replicate_losses"]) == 2
    delivered["t", "PGM_AUTOMATIC", 2] = {"0:1": {}}
    result = a.confirmed_partial_losses(rows, delivered, ["t"], [1, 2])
    assert result["decision"] == "FAIL"
    assert result["pairs"]["automatic_vs_automatic"]["confirmed_losses"] == [dict(task="t", coordinates=["0:0"], replicates=[1, 2])]
    next(r for r in rows if r["arm"] == "BASE_AUTOMATIC" and r["replicate"] == 2)["complete_within_contract"] = True
    assert a.confirmed_partial_losses(rows, delivered, ["t"], [1, 2])["decision"] == "PASS"
    assert a.confirmed_partial_losses(rows, delivered, ["t"], [1, 2], ["missing"])["decision"] == "INCOMPLETE"


def _release():
    return dict(schema="UNTUNED_RUNTIME_ANALYSIS_V3", validity="PASS", completeness="PASS", expected_cells=732,
                recorded_cells=732, terminal_receipts=732,
                same_host_preservation={"accepted": {"decision": "PASS"}, "automatic": {"decision": "PASS"}},
                previous_candidate_preservation={"decision": "PASS"}, partial_preservation={"decision": "PASS"},
                material_gain={"decision": "PASS"},
                pairs={"accepted_preservation": {"cost_flags": []}, "automatic_vs_automatic": {"cost_flags": []}})


def test_round3_release_requires_preservation_partial_and_real_gain():
    result = _release()
    assert a.release_decision(result)["decision"] == "ELIGIBLE"
    assert "previous_automatic52" in a.release_decision(result)["gates"]
    for field in ("previous_candidate_preservation", "partial_preservation", "material_gain"):
        changed = copy.deepcopy(result); changed[field]["decision"] = "FAIL"
        assert a.release_decision(changed)["decision"] == "HOLD", field
    result["pairs"]["automatic_vs_automatic"]["cost_flags"] = ["slower"]
    assert a.release_decision(result)["decision"] == "HOLD"
    sets = dict(PGM_ACCEPTED=["a"], BASE_ACCEPTED=["a"], BASE_AUTOMATIC=["b"], PGM_AUTOMATIC=["a"])
    assert a.preservation_decisions(sets)["automatic"]["losses"] == ["b"]


def test_material_gain_requires_both_criteria_in_both_repeats():
    pairs = {"automatic_vs_automatic": {"per_task": [dict(task="t", ratios_per_repeat=[0.8, 0.79], differences_s=[-0.1, -0.11])]}}
    tasks = {"t": {"family": "family"}}
    assert a.material_end_to_end_gains(pairs, tasks)["decision"] == "PASS"
    for field, values in (("ratios_per_repeat", [0.8, 0.81]), ("differences_s", [-0.1, -0.09])):
        changed = copy.deepcopy(pairs); changed["automatic_vs_automatic"]["per_task"][0][field] = values
        assert a.material_end_to_end_gains(changed, tasks)["decision"] == "FAIL"


def _kernel(seconds):
    stats = dict(kernel_s=seconds, kernel_status="OK", semantic_plan_sha256="plan",
                 counters=dict(forward_rows=7, reverse_rows=7, multiplications=20, additions=10))
    component = dict(route="support", stats=stats, discovery=[dict(stats=copy.deepcopy(stats))])
    return dict(attempts=[dict(backend="structural", outcome="COMPLETE", structural_route="auto",
                              mechanism=dict(route="structural", stats=dict(components=[component])))])


def test_kernel_attribution_deduplicates_and_never_selects_supported_subset():
    plan = json.loads(runner.PROTOCOL_PATH.read_text())
    rows = []; raw = {}
    for task in plan["mechanism"]["cohort"]:
        for repeat in (1, 2):
            for arm in ("BASE_ACCEPTED", "PGM_ACCEPTED", "BASE_AUTOMATIC", "PGM_AUTOMATIC"):
                rows.append(dict(task=task, arm=arm, replicate=repeat, complete_within_contract=True))
                raw[task, arm, repeat] = _kernel(0.75 if arm.startswith("PGM_") else 1.0)
    assert a.selected_kernel_work(_kernel(1.0))["seconds"] == 1.0
    frozen = dict(protocol=plan, replicates=[1, 2])
    assert a.kernel_mechanism(frozen, rows, raw)["verdict"] == "SUPPORTED"
    task = plan["mechanism"]["cohort"][0]
    raw[task, "PGM_AUTOMATIC", 2]["attempts"][0]["mechanism"]["stats"]["components"][0]["stats"]["counters"]["additions"] += 1
    result = a.kernel_mechanism(frozen, rows, raw)
    assert result["verdict"] == "INCONCLUSIVE"
    assert len(result["pairs"]["automatic_vs_automatic"]["unmatched"]) == 1
    raw[task, "PGM_AUTOMATIC", 2] = _kernel(0.75)
    for task in plan["mechanism"]["cohort"]: raw[task, "PGM_AUTOMATIC", 2] = _kernel(0.81)
    assert a.kernel_mechanism(frozen, rows, raw)["verdict"] == "NOT_SUPPORTED"


def test_prior_round2_target_binds_exact_fifty_two_inputs_and_source():
    directory = ROOT / "documentation/performance/round2/results"
    analysis_path, freeze_path = directory / "ANALYSIS.json", directory / "FREEZE.json"
    old = json.loads(freeze_path.read_text()); analysis = json.loads(analysis_path.read_text())
    ref = dict(analysis_path=str(analysis_path), analysis_sha256=a.h.sha(analysis_path), freeze_path=str(freeze_path),
               freeze_sha256=a.h.sha(freeze_path), arm="PGM_AUTOMATIC", engine_commit=old["roots"]["candidate"]["commit"])
    frozen = dict(protocol={"schema": "PGM_UNTUNED_PERFORMANCE_PLAN_3"}, tasks=old["tasks"], previous_candidate_reference=ref)
    sets = dict(PGM_AUTOMATIC=analysis["complete_both"]["PGM_AUTOMATIC"])
    result = a.previous_candidate_target(frozen, sets, [], [])
    assert result["decision"] == "PASS" and result["previous_count"] == 52
    for field in ("analysis_sha256", "freeze_sha256", "engine_commit"):
        changed = copy.deepcopy(frozen); changed["previous_candidate_reference"][field] = "changed"
        assert a.previous_candidate_target(changed, sets, [], [])["decision"] == "FAIL"
    changed = copy.deepcopy(frozen); changed["tasks"][0]["evidence_sha256"] = "changed"
    assert a.previous_candidate_target(changed, sets, [], [])["decision"] == "FAIL"


def test_development_schedule_is_the_declared_32_not_primary_matrix():
    import run_development3 as development
    plan = json.loads(development.PLAN.read_text())
    cells = development.scheduled_cells(plan)
    assert len(cells) == 32
    assert {cell["arm"] for cell in cells} == {"BASE_ACCEPTED", "PGM_ACCEPTED", "BASE_AUTOMATIC", "PGM_AUTOMATIC"}
    for policy, tasks in plan["development_external_probes"]["policy_tasks"].items():
        for name in tasks:
            first = [cell["arm"] for cell in cells if cell["task"] == name and cell["replicate"] == 1]
            second = [cell["arm"] for cell in cells if cell["task"] == name and cell["replicate"] == 2]
            assert first == list(reversed(second))
            assert all(runner.POLICIES[arm] == policy for arm in first)
    changed = copy.deepcopy(plan); changed["development_external_probes"]["policy_tasks"]["accepted"].append("ASIA")
    import pytest
    with pytest.raises(ValueError): development.scheduled_cells(changed)


def test_shared_artifact_archive_keeps_correct_packet_relative_paths(tmp_path):
    binary = tmp_path / "binary"; binary.write_bytes(b"native")
    qualification = tmp_path / "qualified.json"; qualification.write_text("{}")
    packet = tmp_path / "packet"; packet.mkdir()
    config = dict(libdai_binary=str(binary), libdai_qualification_path=str(qualification), roots={"candidate": {"natives": {}}})
    runner.archive_native_artifacts(config, packet)
    for source, record in config["archived_artifacts"].items():
        restored = packet / record["path"]
        assert restored.is_file() and restored.parent == packet / "artifacts"
        assert restored.read_bytes() == Path(source).read_bytes()
        assert runner.sha(restored) == record["sha256"]
