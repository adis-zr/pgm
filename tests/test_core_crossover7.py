"""Fresh-process qualification of the diagnostic intervention, not performance."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


REPO = Path(__file__).resolve().parents[1]
TASK = REPO.parent
SCRIPT = REPO / "benchmarks/external/core_import_crossover7.py"
FIXED = REPO / "benchmarks/external/fixed_work_regression7.py"
PLAN = REPO / "documentation/query-adaptive-round7-investigation/CORE_CROSSOVER_PLAN.json"
ROOTS = {"A": Path(os.environ.get("PGM_CROSSOVER_ROOT_A", TASK / "baseline_a")),
         "C": Path(os.environ.get("PGM_CROSSOVER_ROOT_C", TASK / "candidate"))}

def require_roots():
    missing = [str(p) for p in ROOTS.values() if not (p / "src/pgm/algorithms/structural/core.py").is_file()]
    if missing:
        pytest.skip("BLOCKED: crossover historical checkouts absent; set PGM_CROSSOVER_ROOT_A/C: " + ", ".join(missing))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_frozen_matrix_and_reservation():
    plan = json.loads(PLAN.read_text())
    assert [j["arm"] for j in plan["jobs"]] == ["AA", "AC", "CA", "CC", "CC", "CA", "AC", "AA"]
    assert [j["seed"] for j in plan["jobs"]] == [1]*4 + [2]*4
    assert len(plan["jobs"])*plan["outer_seconds"] == 320
    assert plan["production_changes"] is False


@pytest.fixture(scope="module")
def tiny_runs(tmp_path_factory):
    require_roots()
    folder = tmp_path_factory.mktemp("core-crossover")
    results = {}
    for arm in ("AA", "AC", "CA", "CC"):
        output = folder / (arm + ".json")
        env = dict(os.environ, PYTHONPATH=str(ROOTS[arm[0]] / "src"))
        command = [sys.executable, str(SCRIPT), "--package-root", str(ROOTS[arm[0]]),
                   "--core-root", str(ROOTS[arm[1]]), "--fixed-harness", str(FIXED),
                   "--tiny-fixture", "--seconds", "9", "--output", str(output)]
        process = subprocess.run(command, env=env, text=True, capture_output=True, timeout=15)
        assert process.returncode == 0, process.stderr
        results[arm] = json.loads(output.read_text())
    return results


def test_designated_core_origin_and_consumer_identity(tiny_runs):
    for arm, result in tiny_runs.items():
        identity = result["crossover_identity"]
        assert identity["core_origin"] == str(ROOTS[arm[1]] / "src/pgm/algorithms/structural/core.py")
        assert identity["package"]["root"] == str(ROOTS[arm[0]])
        assert identity["blockres_core_is_designated"] is True
        assert identity["mixed_package_and_core"] is (arm[0] != arm[1])
        assert result["published"] == 0 and result["all_prefixes_captured"]
        assert result["profiling"]["calls"] == {"sample_batch": 2, "certificate_update": 2}
        assert sum(row["batches"] for row in result["profiling"]["array_alignment_histograms"]["f"]) == 2


def test_tiny_construction_and_arithmetic_identical_across_all_four(tiny_runs):
    first = tiny_runs["AA"]
    for result in tiny_runs.values():
        assert result["binding"] == first["binding"]
        assert result["construction"] == first["construction"]
        assert result["snapshots"] == first["snapshots"]


def test_instrumentation_preserves_plain_fixed_work_tiny_state(tmp_path, tiny_runs):
    code = """import importlib.util,json,sys,tempfile
from pathlib import Path
s=importlib.util.spec_from_file_location('cross',sys.argv[1]);cross=importlib.util.module_from_spec(s);s.loader.exec_module(cross)
s=importlib.util.spec_from_file_location('fixed',sys.argv[2]);fixed=importlib.util.module_from_spec(s);s.loader.exec_module(fixed)
from pgm.model.uai import load_bound
with tempfile.TemporaryDirectory() as d:
 b=load_bound(cross.tiny_model(d))
 r=fixed.run_pac(b,[64,128],seed=1,seconds=9,solve_options=dict(table_cap=1,enum_cap=1,mb_cap=4,support_closure=False,evidence_expansion=False,layered_contraction=False,ancestral_response=False,crosscheck=False,force_approx=True,batch=64))
 Path(sys.argv[3]).write_text(json.dumps(r))
"""
    output = tmp_path / "plain.json"
    env = dict(os.environ, PYTHONPATH=str(ROOTS["A"] / "src"))
    process = subprocess.run([sys.executable, "-c", code, str(SCRIPT), str(FIXED), str(output)],
                             env=env, text=True, capture_output=True, timeout=15)
    assert process.returncode == 0, process.stderr
    result = json.loads(output.read_text())
    assert result["construction"] == tiny_runs["AA"]["construction"]
    assert result["snapshots"] == tiny_runs["AA"]["snapshots"]


def test_preimported_core_is_refused():
    require_roots()
    code = """import importlib.util,sys
from pgm.algorithms.structural import core
s=importlib.util.spec_from_file_location('cross',sys.argv[1]);cross=importlib.util.module_from_spec(s);s.loader.exec_module(cross)
try: cross.install_core(sys.argv[2],sys.argv[2])
except RuntimeError as e:
 assert 'fresh process' in str(e)
else: raise AssertionError('pre-import accepted')
"""
    process = subprocess.run([sys.executable, "-c", code, str(SCRIPT), str(ROOTS["A"])],
        env=dict(os.environ, PYTHONPATH=str(ROOTS["A"] / "src")), text=True, capture_output=True, timeout=15)
    assert process.returncode == 0, process.stderr
