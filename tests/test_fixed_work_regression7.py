"""Diagnostic harness controls; no benchmark inference or timing assertions."""
from copy import deepcopy
from fractions import Fraction as F
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
import pytest

from pgm.model.uai import load_bound


PATH = Path(__file__).resolve().parents[1] / "benchmarks/external/fixed_work_regression7.py"
SPEC = importlib.util.spec_from_file_location("fixed_work_regression7", PATH)
fw = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fw)
sys.path.insert(0, str(PATH.parent))
import run_fixed_work_regression7 as runner


@pytest.fixture
def triangle(tmp_path):
    path = tmp_path / "triangle.uai"
    path.write_text("MARKOV\n3\n2 2 2\n3\n2 0 1\n2 1 2\n2 0 2\n"
                    "4\n1 2 3 4\n4\n2 3 4 1\n4\n3 1 2 4\n")
    Path(str(path) + ".evid").write_text("0\n")
    return load_bound(path)


def fixture_pac(bound, seed=1):
    return fw.run_pac(bound, [64, 128], seed=seed, seconds=10,
                      solve_options=dict(table_cap=1, enum_cap=1, mb_cap=4,
                          support_closure=False, evidence_expansion=False,
                          layered_contraction=False, ancestral_response=False,
                          crosscheck=False, force_approx=True, batch=64))


def bound_record(result, bound):
    return dict(result, binding=bound.binding, runtime={})


def test_typed_fingerprints_are_order_independent_and_exact():
    assert fw.digest({1: F(1, 3), "x": -0.0}) == fw.digest({"x": -0.0, 1: F(1, 3)})
    assert fw.digest(-0.0) != fw.digest(0.0)
    assert fw.digest(F(1, 3)) != fw.digest(float(F(1, 3)))
    assert fw.digest([1, 2]) != fw.digest([2, 1])


def test_array_hash_binds_shape_dtype_and_values():
    array = np.arange(6, dtype=np.float64).reshape(2, 3)
    assert fw.digest(array) == fw.digest(array.copy())
    assert fw.digest(array) != fw.digest(array.reshape(3, 2))
    assert fw.digest(array) != fw.digest(array.astype(np.float32))
    changed = array.copy(); changed[0, 0] = np.nextafter(0.0, 1.0)
    assert fw.digest(array) != fw.digest(changed)
    with pytest.raises(TypeError):
        fw.array_record(np.array([F(1, 2)], dtype=object))


@pytest.mark.parametrize("prefixes", [[], [0], [2, 1], [1, 1], [True], [1.5]])
def test_prefix_validation(prefixes):
    with pytest.raises(ValueError):
        fw.validate_prefixes(prefixes)


def test_replacements_restore_after_exception():
    class Example:
        value = 1
    with pytest.raises(RuntimeError):
        with fw.replacements([(Example, "value", 2)]):
            assert Example.value == 2
            raise RuntimeError()
    assert Example.value == 1


def test_binding_includes_adjacent_evidence_and_original_inventory(triangle):
    original = triangle.binding
    Path(str(triangle.path) + ".evid").write_text("1 0 1\n")
    changed = load_bound(triangle.path)
    assert changed.binding["model_sha256"] == original["model_sha256"]
    assert changed.binding["evidence_sha256"] != original["evidence_sha256"]
    assert changed.evidence == {0: 1}
    assert changed.inventory == [(1, 0), (1, 1), (2, 0), (2, 1)]


def test_tiny_pac_fixed_prefixes_reproduce_bitwise_and_publish_nothing(triangle):
    from pgm.algorithms.block import integrated as ig
    original = (ig.Certificate.__init__, ig.Certificate.update_batch,
                ig.MBFloat.sample_batch, ig.USABLE_BYTES)
    first = fixture_pac(triangle)
    second = fixture_pac(triangle)
    assert first["status"] == "FIXED_PREFIXES_CAPTURED"
    assert first["published"] == second["published"] == 0
    assert first["all_prefixes_captured"] and second["all_prefixes_captured"]
    assert [s["draws"] for s in first["snapshots"]] == [64, 128]
    assert [s["batches"] for s in first["snapshots"]] == [1, 2]
    assert set(first["snapshots"][0]["certificate_fields"]) == set(fw.CERTIFICATE_FIELDS)
    assert first["snapshots"][0]["weight_moment_state"] is not None
    assert set(first["snapshots"][0]["sticky_eligible_columns"]) <= set(first["snapshots"][1]["sticky_eligible_columns"])
    assert fw.compare(bound_record(first, triangle), bound_record(second, triangle))["status"] == "IDENTICAL"
    assert original == (ig.Certificate.__init__, ig.Certificate.update_batch,
                        ig.MBFloat.sample_batch, ig.USABLE_BYTES)


def test_tiny_pac_preserves_real_evidence(triangle):
    # Condition a fourth variable, retaining the unresolved triangle.  Observing
    # one of the triangle's own vertices would legitimately select an exact path.
    triangle.path.write_text("MARKOV\n4\n2 2 2 2\n4\n2 0 1\n2 1 2\n2 0 2\n1 3\n"
                             "4\n1 2 3 4\n4\n2 3 4 1\n4\n3 1 2 4\n2\n3 5\n")
    Path(str(triangle.path) + ".evid").write_text("1 3 1\n")
    bound = load_bound(triangle.path)
    result = fixture_pac(bound)
    assert result["all_prefixes_captured"]
    assert result["published"] == 0
    assert all(v != 3 for v, _ in result["construction"]["columns"])


def test_pac_snapshot_sets_do_not_mutate_live_state():
    from pgm.algorithms.block import integrated as ig
    capture = fw.PACCapture(ig, [4], F(1, 200))
    cert = ig.Certificate(2, 1e-6, 1e-12, .005, "targeted")
    cert.update_batch(np.array([.1, .3, .6, .2]), np.array([[1., 0.], [0., 1.], [1., 0.], [.5, .5]]))
    before = fw.digest(vars(cert))
    capture.snapshot(cert)
    assert fw.digest(vars(cert)) == before
    assert capture.snapshots[0]["draws"] == 4


def test_comparison_cannot_call_a_different_cap_or_prefix_identical():
    record = {"mode": "pac", "binding": {"model": "a", "evidence": "b"},
              "configuration": {}, "requested_prefixes": [8], "all_prefixes_captured": True,
              "construction": {"cap": "a", "columns": [[0, 0]]}, "runtime": {},
              "snapshots": [{"draws": 8, "certificate_sha256": "x"}]}
    for mutate in (lambda r: r["construction"].update(cap="b"),
                   lambda r: r["construction"].update(columns=[[0, 1]]),
                   lambda r: r.update(all_prefixes_captured=False),
                   lambda r: r["binding"].update(evidence="changed"),
                   lambda r: r["configuration"].update(seed=2),
                   lambda r: r["runtime"].update(numpy="changed")):
        changed = deepcopy(record); mutate(changed)
        assert fw.compare(record, changed)["status"] == "INCOMPARABLE"
    changed = deepcopy(record); changed["snapshots"][0]["certificate_sha256"] = "y"
    assert fw.compare(record, changed)["status"] == "DIFFERENT"


def test_conditional_rational_prefix_is_exact_and_repeatable(triangle):
    first = fw.run_conditional(triangle, [10, 30], seconds=10)
    second = fw.run_conditional(triangle, [10, 30], seconds=10)
    assert first["published"] == 0
    assert [x["operations"] for x in first["snapshots"]] == [10, 30]
    assert all(x["cutoff_reached"] for x in first["snapshots"])
    assert fw.compare(bound_record(first, triangle), bound_record(second, triangle))["status"] == "IDENTICAL"
    second["snapshots"][0]["stats"]["seconds"] = 12345.0
    second["elapsed_instrumented_s"] = 100000.0
    assert fw.compare(bound_record(first, triangle), bound_record(second, triangle))["status"] == "IDENTICAL"
    second["snapshots"][0]["bounds_sha256"] = "changed"
    assert fw.compare(bound_record(first, triangle), bound_record(second, triangle))["status"] == "DIFFERENT"


def test_support_closure_exact_transform_repeats_and_refusal_is_incomparable(triangle):
    first = fw.run_closure(triangle, seconds=10)
    second = fw.run_closure(triangle, seconds=10)
    assert first["status"] == "COMPLETE_CLOSURE"
    assert first["published"] == 0
    assert fw.compare(bound_record(first, triangle), bound_record(second, triangle))["status"] == "IDENTICAL"
    refused = bound_record(fw.run_closure(triangle, seconds=10, memory_bytes=1), triangle)
    assert refused["status"] == "ClosureRefused"
    assert fw.compare(bound_record(first, triangle), refused)["status"] == "INCOMPARABLE"


def runner_config():
    plan = json.loads((PATH.parents[2] / "documentation/query-adaptive-round7-investigation/PLAN.json").read_text())
    return {"plan": plan, "runtime_python": "/frozen/python", "harness_root": "/harness",
            "tasks": [{"name": name} for name in ("BN_13", "ObjectDetection_24", "1jer", "1qt9")],
            "roots": {arm: {"path": "/immutable/" + arm, "commit": "sha-" + arm} for arm in ("A", "C")},
            "harness_files": {runner.REQUIRED_HARNESS[0]: "harness-hash"}}


def test_orchestrator_uses_frozen_jobs_and_archived_risk(tmp_path):
    config = runner_config()
    jobs = runner.fixed_inventory(config)
    assert len(jobs) == 16
    assert [j["id"] for j in jobs] == [j["id"] for j in config["plan"]["fixed_work"]["pac_jobs"] + config["plan"]["fixed_work"]["constructor_jobs"]]
    command = runner.command(config, {"model": "/canonical/model.uai"}, jobs[0], tmp_path)
    assert command[command.index("--delta") + 1] == "1/2000000"
    assert command[command.index("--memory-bytes") + 1] == str(3072 << 20)
    assert command[command.index("--seconds") + 1] == "55"
    assert command[command.index("--source-root") + 1] == config["roots"][jobs[0]["arm"]]["path"]
    changed = deepcopy(config)
    changed["plan"]["fixed_work"]["pac_jobs"][0]["sequence"] = 99
    with pytest.raises(ValueError):
        runner.fixed_inventory(changed)


def test_orchestrator_missing_receipt_cannot_pass(tmp_path):
    config = runner_config()
    job = runner.fixed_inventory(config)[0]
    row = runner.read_result(config, {"model_sha256": "m", "evidence_sha256": "e"}, job, tmp_path, None, True)
    assert row["status"] == "INCOMPLETE"
    assert "missing_terminal_receipt" in row["issues"]
    assert row["receipt_jid"] is None


def test_orchestrator_timeout_cannot_pass_even_with_valid_json(tmp_path):
    config = runner_config()
    job = runner.fixed_inventory(config)[0]
    result = {"mode": "pac", "binding": {"model_sha256": "m", "evidence_sha256": "e"},
              "source": {"head": config["roots"][job["arm"]]["commit"], "root": config["roots"][job["arm"]]["path"]},
              "diagnostic_only": True, "published": 0, "harness_sha256": "harness-hash",
              "all_prefixes_captured": True, "requested_prefixes": job["draw_prefixes"]}
    (tmp_path / "result.json").write_text(json.dumps(result))
    receipt = {"jid": "jid", "outcome": "TIMEOUT_KILL", "wall_s": 60.0, "returncode": -9}
    row = runner.read_result(config, result["binding"], job, tmp_path, receipt, True)
    assert row["status"] == "INCOMPLETE"
    assert "supervisor_contract" in row["issues"]
