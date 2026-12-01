"""Return-budget regressions exercise real boundaries with deterministic clocks."""
import importlib.util
from pathlib import Path

import pytest


PROBE = Path(__file__).resolve().parents[1] / "research" / "controls" / "return_boundaries12_probe.py"
SPEC = importlib.util.spec_from_file_location("pgm_return_boundaries12_probe", PROBE)
probe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe)


def test_partial_incumbent_survives_unpayable_optional_tail(tmp_path):
    result = probe.controller_case(tmp_path)
    assert result["outcome"] == "PARTIAL" and result["published"] == 1
    assert len(result["calls"]) == 1
    assert result["hard_deadline_respected"] and result["wall_s"] < 2
    assert len(result["answers"]) == 2
    assert result["dispatch"][1]["attempted"] is False
    assert result["dispatch"][1]["skip_reason"] == "insufficient_optional_work_window"
    admission = result["return_boundaries"]["optional_admissions"][1]
    assert admission["retained_incumbent"] is True and admission["admitted"] is False
    assert admission["useful_window_s"] < admission["incumbent_floor_s"]


def test_optional_alternative_runs_when_useful_window_exists(tmp_path):
    result = probe.controller_case(tmp_path, ample=True)
    assert result["outcome"] == "COMPLETE" and result["published"] == 2
    assert len(result["calls"]) == 2
    assert result["hard_deadline_respected"]


def test_middle_skip_preserves_later_dispatch_and_actual_attempt_indices(tmp_path):
    result = probe.controller_case(tmp_path, skip_middle=True)
    assert result["outcome"] == "COMPLETE" and result["published"] == 2
    assert [x["backend"] for x in result["calls"]] == ["block", "structural"]
    assert [x["attempt_index"] for x in result["calls"]] == [0, 1]
    assert [x["attempted"] for x in result["dispatch"]] == [True, False, True]
    assert result["answers"][1]["source"] == {"backend": "structural", "attempt": 1}


@pytest.mark.parametrize("kwargs", [dict(incumbent=False), dict(witness=False)])
def test_tail_guard_requires_both_an_incumbent_and_mass_witness(tmp_path, kwargs):
    result = probe.controller_case(tmp_path, **kwargs)
    assert len(result["calls"]) == 2
    assert result["outcome"] == "DEADLINE" and result["published"] == 0


def test_genuine_api_publication_expiry_still_suppresses(tmp_path):
    result = probe.controller_case(tmp_path, ample=True, final_expiry=True)
    assert result["outcome"] == "DEADLINE" and result["published"] == 0
    assert len(result["answers"]) == 2
    assert all(row["guarantee"] == "NOT_PUBLISHED" for row in result["answers"])
    assert result["max_published_radius"] is None and result["publication_sources"] == []
    assert not result["hard_deadline_respected"]


def test_cli_reserves_own_encoding_and_commit_tail(tmp_path):
    result = probe.cli_case(tmp_path)
    assert result["api_budgets"] == pytest.approx([1.85])
    assert result["encodes"] == 2
    assert result["result"]["outcome"] == "COMPLETE"
    assert result["result"]["published"] == 2
    assert result["result"]["wall_s"] < 2


def test_cli_snapshot_does_not_mutate_result_or_change_public_copy_semantics(tmp_path):
    result = probe.cli_case(tmp_path)
    assert result["to_dict_calls"] == 0
    assert result["source_unchanged"] and result["public_copy_isolated"]
    assert result["result"]["api_wall_s"] == 0.5
    assert result["result"]["api_hard_deadline_respected"] is True


def test_cli_write_crossing_outer_deadline_still_suppresses(tmp_path):
    result = probe.cli_case(tmp_path, late_write=True)["result"]
    assert result["outcome"] == "DEADLINE" and result["published"] == 0
    assert all(row["guarantee"] == "NOT_PUBLISHED" for row in result["answers"])
    assert result["max_published_radius"] is None and result["publication_sources"] == []
    assert result["api_hard_deadline_respected"] is True
    assert result["hard_deadline_respected"] is False and result["wall_s"] > 2


def test_attempt_work_deadline_leaves_terminal_return_allowance(tmp_path):
    result = probe.attempt_case(tmp_path)
    record = result["record"]
    assert result["worker_deadline"] == pytest.approx(101.85)
    assert result["supervisor_deadline"] == result["worker_deadline"]
    assert record["work_deadline_s"] == result["worker_deadline"]
    assert record["return_deadline_s"] == 102
    assert record["return_reserve_s"] == pytest.approx(0.15)
    assert result["candidate_returned"] and result["candidate_published"] == 2
    assert record["accepted"] is True and record["wall_s"] == pytest.approx(0.5)


@pytest.mark.parametrize("phase", ["parse", "cleanup"])
def test_attempt_terminal_timestamp_rejects_tail_expiry(tmp_path, phase):
    result = probe.attempt_case(tmp_path, late_phase=phase)
    record = result["record"]
    assert result["candidate_returned"] is False
    assert record["accepted"] is False and record["outcome"] == "DEADLINE"
    assert record["wall_s"] == pytest.approx(2.1)
    assert record["staged_candidate_rejected"]["published"] == 2
    assert result["cleanup_calls"] == 2
    assert result["events"][-1] == ["sample", 102.1]


def test_cleanup_ownership_refusal_still_prevents_acceptance(tmp_path):
    result = probe.attempt_case(tmp_path, unresolved=True)
    assert result["candidate_returned"] is False
    assert result["record"]["outcome"] == "CLEANUP_UNRESOLVED"
    assert result["record"]["accepted"] is False
    assert result["cleanup_calls"] == 2


def test_preparation_crossing_work_deadline_never_launches_process(tmp_path):
    result = probe.attempt_case(tmp_path, late_phase="preparation")
    assert result["process_launches"] == 0 and result["cleanup_calls"] == 0
    assert result["candidate_returned"] is False
    assert result["record"]["outcome"] == "DEADLINE"
