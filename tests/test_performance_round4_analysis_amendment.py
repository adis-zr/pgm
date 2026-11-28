"""Analysis-only boundary controls; no inference, native builds, or benchmarks."""
import copy
import hashlib
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmarks/external"))
import analyze_performance4 as analysis


def commitment(coordinates=None):
    coordinates = [[0, 0]] if coordinates is None else coordinates
    return dict(retained_checkpoint_coordinates=coordinates,
                retained_checkpoint_count=len(coordinates),
                retained_checkpoint_coordinates_sha256=hashlib.sha256(
                    json.dumps(coordinates, separators=(",", ":")).encode()).hexdigest())


def raw_result(route="layered_contraction", *, backend="block", label="DETERMINISTIC", selected=True):
    mechanism = dict(route=route)
    if backend == "block":
        mechanism["anytime_return"] = dict(compute_deadline_monotonic=99.0, return_deadline_monotonic=100.0)
    else:
        mechanism["stats"] = dict(components=[dict(route="support", certificate={})])
    row = dict(var=0, state=0, guarantee=label, source=dict(backend=backend, attempt=0))
    return dict(backend=backend if selected else None, last_attempted_backend=backend,
                attempts=[dict(backend=backend, published=int(selected), mechanism=mechanism)],
                answers=[row] if selected else [],
                publication_sources=[dict(backend=backend, attempt=0, published=1)] if selected else [])


def inspect(raw, arm="PGM_ACCEPTED", repeat=1):
    key = ("fixture", arm, repeat)
    delivered = {key: {"0:0": {}} if raw["answers"] else {}}
    issues = []
    result = analysis.publication_provenance({key: raw}, delivered, issues)
    return result[analysis._cell_key(key)], issues


@pytest.mark.parametrize("route", ["signed_evidence_expansion", "layered_contraction", "ancestral_response"])
def test_direct_exact_finalizer_may_omit_optional_checkpoint(route):
    record, issues = inspect(raw_result(route))
    assert not issues
    assert record["algorithm_class"] == "EXACT_ALGORITHM_ENCLOSURE"
    assert record["checkpoints"][0]["commitment_status"] == "NOT_SUPPLIED"


@pytest.mark.parametrize("route", [None, "pac"])
def test_nonpublishing_early_return_may_omit_optional_checkpoint(route):
    record, issues = inspect(raw_result(route, selected=False))
    assert not issues and record["algorithm_class"] == "NO_PUBLICATION"


def test_positive_pac_production_requires_retained_commitment():
    raw = raw_result("pac", label="PAC")
    record, issues = inspect(raw)
    assert issues and "lacks retained-coordinate commitment" in issues[0]
    raw["attempts"][0]["mechanism"]["anytime_return"].update(commitment())
    record, issues = inspect(raw)
    assert not issues and record["checkpoints"][0]["commitment_status"] == "VALID"


@pytest.mark.parametrize("mutation", ["only_count", "bad_hash", "unsorted", "duplicate", "outside"])
def test_supplied_commitment_is_strictly_validated_even_on_direct_finalizer(mutation):
    raw = raw_result()
    info = raw["attempts"][0]["mechanism"]["anytime_return"]
    if mutation == "only_count":
        info["retained_checkpoint_count"] = 1
    else:
        coords = [[0, 0]]
        if mutation == "unsorted": coords = [[1, 0], [0, 0]]
        if mutation == "duplicate": coords = [[0, 0], [0, 0]]
        if mutation == "outside": coords = [[1, 0]]
        info.update(commitment(coords))
        if mutation == "bad_hash": info["retained_checkpoint_coordinates_sha256"] = "bad"
    record, issues = inspect(raw)
    assert issues and record["checkpoints"][0]["commitment_status"] == "INVALID"


def paired_rows():
    return [dict(task="fixture", arm=arm, replicate=repeat, complete_within_contract=True,
                 wall_s=1.0 if arm == "LIBDAI_JT" else 2.0)
            for arm in ("PGM_AUTOMATIC", "LIBDAI_JT") for repeat in (1, 2)]


def test_missing_candidate_source_is_not_inferred_or_admitted_to_jt_cohort():
    raw = raw_result("structural", backend="structural")
    raw["answers"][0].pop("source")
    provenance = {}
    for repeat in (1, 2):
        record, issues = inspect(raw, "PGM_AUTOMATIC", repeat)
        assert issues and record["algorithm_class"] == "UNKNOWN"
        assert record["original_model_algorithm_class"] == "UNKNOWN"
        provenance[analysis._cell_key(("fixture", "PGM_AUTOMATIC", repeat))] = record
    result = analysis.jt_algorithm_comparison(paired_rows(), {"fixture": {}}, [1, 2], provenance)["PGM_AUTOMATIC"]
    assert result["exact_algorithm"]["tasks"] == []
    assert result["original_model_exact"]["exact_algorithm"]["tasks"] == []
    assert result["typical_same_order"] == "INCONCLUSIVE"
    baseline, issues = inspect(raw, "BASE_AUTOMATIC")
    assert not issues and baseline["algorithm_class"] == "EXACT_ALGORITHM_ENCLOSURE"


def test_other_candidate_provenance_fault_excludes_timing_cohort():
    raw = raw_result()
    raw["publication_sources"][0]["published"] = 2
    provenance = {}
    for repeat in (1, 2):
        record, issues = inspect(raw, "PGM_AUTOMATIC", repeat)
        assert issues
        provenance[analysis._cell_key(("fixture", "PGM_AUTOMATIC", repeat))] = record
    result = analysis.jt_algorithm_comparison(paired_rows(), {"fixture": {}}, [1, 2], provenance)["PGM_AUTOMATIC"]
    assert result["typical_same_order"] == "INCONCLUSIVE"


def test_partial_simplex_rejects_excess_lower_mass_without_inventing_missing_mass():
    invalid = {"0:0": {"lo": "3/5", "hi": "3/5"}, "0:1": {"lo": "3/5", "hi": "3/5"}}
    faults = analysis.partial_simplex_faults(invalid, [3])
    assert faults == [dict(variable=0, published_states=2, cardinality=3,
                           lower_sum="6/5", upper_sum_with_missing="11/5")]
    valid = {"0:0": {"lo": "1/5", "hi": "1/5"}}
    assert not analysis.partial_simplex_faults(valid, [3])
    assert not analysis.partial_simplex_faults({}, [3])
    assert analysis.partial_simplex_faults({"0:0": {"lo": "1/5", "hi": "1/5"}}, [1])


@pytest.mark.parametrize("delta,expected", [("0", "EXACT_ALGORITHM_ENCLOSURE"),
    ("1/1999", "DETERMINISTIC_APPROXIMATION"), (None, "UNKNOWN"), ("bad", "UNKNOWN"), (True, "UNKNOWN")])
def test_dag_normalization_bound_separates_declared_and_original_model_classes(delta, expected):
    raw = raw_result("structural", backend="structural")
    certificate = {} if delta is None else dict(delta=delta)
    raw["attempts"][0]["mechanism"]["stats"]["components"] = [dict(route="dag", certificate=certificate)]
    record, issues = inspect(raw)
    assert not issues  # classification uncertainty does not rewrite a valid row
    assert record["algorithm_class"] == "EXACT_ALGORITHM_ENCLOSURE"
    assert record["original_model_algorithm_class"] == expected


def test_positive_normalization_changes_scientific_cohort_not_declared_cohort():
    raw = raw_result("structural", backend="structural")
    raw["attempts"][0]["mechanism"]["stats"]["components"] = [dict(route="dag", certificate=dict(delta="1/1999"))]
    provenance = {}
    for repeat in (1, 2):
        record, issues = inspect(raw, "PGM_AUTOMATIC", repeat)
        assert not issues
        provenance[analysis._cell_key(("fixture", "PGM_AUTOMATIC", repeat))] = record
    result = analysis.jt_algorithm_comparison(paired_rows(), {"fixture": {}}, [1, 2], provenance)["PGM_AUTOMATIC"]
    assert result["typical_same_order"] == "SUPPORTED" and result["exact_algorithm"]["tasks"] == ["fixture"]
    scientific = result["original_model_exact"]
    assert scientific["typical_same_order"] == "INCONCLUSIVE" and scientific["exact_algorithm"]["tasks"] == []
    assert scientific["classification_changes"] == [dict(task="fixture",
        declared_classes=["EXACT_ALGORITHM_ENCLOSURE"] * 2,
        original_model_classes=["DETERMINISTIC_APPROXIMATION"] * 2)]


def test_non_dag_certificates_with_unrelated_delta_do_not_change_class():
    raw = raw_result("structural", backend="structural")
    raw["attempts"][0]["mechanism"]["stats"]["components"][0]["certificate"] = dict(delta="1/5")
    record, issues = inspect(raw)
    assert not issues and record["original_model_algorithm_class"] == "EXACT_ALGORITHM_ENCLOSURE"


def test_separate_output_directory_preserves_original_reports(tmp_path, monkeypatch):
    original, amended = tmp_path / "original", tmp_path / "amended"
    original.mkdir()
    names = ("ANALYSIS.json", "PAIRS.csv", "REPORT.md")
    for name in names: (original / name).write_text("frozen " + name)
    result = dict(validity="PASS", completeness="PASS", recorded_cells=732,
                  release={"decision": "HOLD"})
    seen = []
    monkeypatch.setattr(analysis, "analyze", lambda path: (None, None, copy.deepcopy(result)))
    def write(path, actual):
        seen.append(path)
        for name in names: (path / name).write_text("amended " + name)
    monkeypatch.setattr(analysis, "write_report", write)
    assert analysis.main([str(original), "--output-dir", str(amended)]) == 1
    assert seen == [amended]
    assert all((original / name).read_text() == "frozen " + name for name in names)
    with pytest.raises(SystemExit):
        analysis.main([str(original), "--output-dir", str(amended)])
    with pytest.raises(SystemExit):
        analysis.main([str(original), "--output-dir", str(original)])


def test_default_output_location_remains_compatible(tmp_path, monkeypatch):
    result = dict(validity="PASS", release={"decision": "ELIGIBLE"})
    seen = []
    monkeypatch.setattr(analysis, "analyze", lambda path: (None, None, result))
    monkeypatch.setattr(analysis, "write_report", lambda path, actual: seen.append(path))
    assert analysis.main([str(tmp_path)]) == 0
    assert seen == [tmp_path]


def prior_primary_fixture(tmp_path):
    prior = tmp_path / "prior_primary"
    prior.mkdir()
    old_freeze, receipts = prior / "FREEZE.json", prior / "RECEIPTS.jsonl"
    old_freeze.write_text(json.dumps(dict(roots={"candidate": {"commit": "old"}})))
    receipts.write_text(json.dumps(dict(kind="RECEIPT", job="prior", wall_s=2.0)) + "\n")
    return dict(scored_ceiling_s=8.0, primary_total_ceiling_s=10.0, primary_charge_before_s=2.0,
                prior_primary_reference=dict(freeze_path="/unavailable/old/FREEZE.json",
                    receipts_path="/unavailable/old/RECEIPTS.jsonl",
                    freeze_packet_relative="prior_primary/FREEZE.json",
                    receipts_packet_relative="prior_primary/RECEIPTS.jsonl",
                    freeze_sha256=analysis.h.sha(old_freeze), receipts_sha256=analysis.h.sha(receipts),
                    candidate_commit="old", recorded_cells=1, charge_s=2.0))


def test_shared_primary_accounting_uses_hash_bound_relocated_receipts(tmp_path):
    frozen = prior_primary_fixture(tmp_path); issues = []
    record = analysis.shared_primary_accounting(frozen, 3.0, issues, tmp_path)
    assert not issues and record["status"] == "PASS"
    assert record["prior_charge_s"] == 2 and record["combined_charge_s"] == 5


@pytest.mark.parametrize("mutation", ["hash", "charge", "allowance", "escape", "total"])
def test_shared_primary_accounting_rejects_lost_or_reassigned_charge(tmp_path, mutation):
    frozen = prior_primary_fixture(tmp_path); charge = 3.0
    if mutation == "hash": frozen["prior_primary_reference"]["receipts_sha256"] = "bad"
    if mutation == "charge": frozen["primary_charge_before_s"] = 0
    if mutation == "allowance": frozen["scored_ceiling_s"] = 10
    if mutation == "escape": frozen["prior_primary_reference"]["receipts_packet_relative"] = "../outside.jsonl"
    if mutation == "total": charge = 9
    issues = []
    assert analysis.shared_primary_accounting(frozen, charge, issues, tmp_path)["status"] == "FAIL"
    assert issues
