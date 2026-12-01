"""Declared lifecycle edits never waive arithmetic or source identity checks."""
from copy import deepcopy

import pytest

from benchmarks.external import return_arithmetic13 as h


def frozen_config():
    baseline = {path: "a" * 64 for path in h.SOURCE_CHANGE_CONTRACT}
    baseline.update({
        "src/pgm/policies/experimental.py": "c" * 64,
        "src/pgm/algorithms/response/response_certificate.py": "d" * 64,
        "src/pgm/runtime/attempts.py": "e" * 64,
    })
    candidate = dict(baseline)
    candidate.update({path: "b" * 64 for path in h.SOURCE_CHANGE_CONTRACT})
    candidate["src/pgm/runtime/attempts.py"] = "f" * 64
    config = {"roots": {
        "baseline": {"source_manifest": baseline},
        "candidate": {"source_manifest": candidate},
    }}
    config["source_change_contract"] = dict(h.SOURCE_CHANGE_CONTRACT)
    config["inference_source_review"] = h.inference_source_review(config)
    return config


def test_exact_declared_source_delta_preserves_all_other_inference_sources():
    config = frozen_config()
    review = h.inference_source_review(config)
    assert review["status"] == "DECLARED_CHANGES"
    assert len(review["differences"]) == 5
    assert review["unchanged_files"] == 2
    assert not h.source_review_faults(config)
    assert all(row["baseline_sha256"] == "a" * 64
               and row["candidate_sha256"] == "b" * 64
               and row["reason"] for row in review["differences"])


@pytest.mark.parametrize("path", [
    "src/pgm/policies/experimental.py",
    "src/pgm/algorithms/response/response_certificate.py",
])
def test_recomputed_record_cannot_authorize_an_undeclared_algorithm_change(path):
    config = frozen_config()
    config["roots"]["candidate"]["source_manifest"][path] = "0" * 64
    config["inference_source_review"] = h.inference_source_review(config)
    assert config["inference_source_review"]["unexpected_changes"] == [path]
    assert "undeclared, omitted, added or deleted inference source" in h.source_review_faults(config)


@pytest.mark.parametrize("path", list(h.SOURCE_CHANGE_CONTRACT))
def test_each_declared_change_must_actually_exist(path):
    config = frozen_config()
    config["roots"]["candidate"]["source_manifest"][path] = "a" * 64
    config["inference_source_review"] = h.inference_source_review(config)
    assert config["inference_source_review"]["missing_declared_changes"] == [path]
    assert h.source_review_faults(config)


def test_deleting_declared_file_is_not_a_permitted_edit():
    config = frozen_config()
    path = next(iter(h.SOURCE_CHANGE_CONTRACT))
    del config["roots"]["candidate"]["source_manifest"][path]
    config["inference_source_review"] = h.inference_source_review(config)
    assert config["inference_source_review"]["additions_or_deletions"] == [path]
    assert h.source_review_faults(config)


def test_permitted_source_hash_changed_after_freeze_is_rejected():
    config = frozen_config()
    path = next(iter(h.SOURCE_CHANGE_CONTRACT))
    config["roots"]["candidate"]["source_manifest"][path] = "0" * 64
    assert h.inference_source_review(config)["status"] == "DECLARED_CHANGES"
    assert "frozen inference source delta differs" in h.source_review_faults(config)


def test_frozen_declaration_cannot_expand_or_omit_review_scope():
    config = frozen_config()
    config["source_change_contract"]["src/pgm/policies/experimental.py"] = "unapproved"
    assert "source change declaration differs" in h.source_review_faults(config)
    config = frozen_config()
    del config["source_change_contract"][next(iter(h.SOURCE_CHANGE_CONTRACT))]
    assert "source change declaration differs" in h.source_review_faults(config)
    config = frozen_config()
    config["inference_source_review"]["differences"].pop()
    assert "frozen inference source delta differs" in h.source_review_faults(config)


def record():
    numerical = {"value": "0x1.0000000000000p-1", "empty": []}
    return dict(schema=h.mechanism.SCHEMA, case="fixture", mode="shared", seed=17,
                fixture={"bound": True},
                reference_program={"forward_steps": 3, "reverse_steps": 1},
                runtime={key: "same" for key in (
                    "python", "numpy", "machine", "byteorder", "thread_environment",
                    "native_modules", "mapped_numerical_libraries")},
                truth_faults=[], numerical=numerical,
                numerical_sha256=h.mechanism.fixed.digest(numerical),
                instrumented_counts={"shared_forward": 9, "shared_backward": 3,
                                     "shared_rescale": 12})


def test_declared_edits_do_not_relax_numerical_bit_identity(monkeypatch):
    monkeypatch.setattr(h.mechanism, "plan_faults", lambda record: [])
    left = record()
    assert h.compare(left, deepcopy(left))["status"] == "IDENTICAL"
    right = deepcopy(left)
    right["numerical"]["value"] = "0x1.0000000000001p-1"
    right["numerical_sha256"] = h.mechanism.fixed.digest(right["numerical"])
    assert h.compare(left, right)["status"] == "DIFFERENT"


def test_declared_edits_do_not_relax_truth_or_counter_checks(monkeypatch):
    monkeypatch.setattr(h.mechanism, "plan_faults", lambda record: [])
    left = record()
    right = deepcopy(left)
    right["truth_faults"] = ["normalizer mismatch"]
    assert h.compare(left, right)["status"] == "INVALID"
    right = deepcopy(left)
    right["instrumented_counts"]["shared_rescale"] += 1
    result = h.compare(left, right)
    assert result["status"] == "IDENTICAL" and result["counter_gate"] == "FAIL"
    left["instrumented_counts"]["shared_backward"] = 9
    assert h.compare(left, deepcopy(left))["status"] == "INVALID"
