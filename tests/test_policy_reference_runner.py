"""Benchmark entrypoints follow each arm's source interface, not model identity."""
import importlib
from pathlib import Path
import sys

import pytest


HERE = Path(__file__).resolve().parents[1] / "benchmarks/external"
sys.path.insert(0, str(HERE))
import run_suite


def roots(tmp_path):
    baseline = tmp_path / "old"
    candidate = tmp_path / "new"
    baseline.mkdir()
    marker = candidate / "src/pgm/_policy_cli.py"
    marker.parent.mkdir(parents=True)
    marker.write_text("# source interface marker\n")
    return dict(baseline=dict(path=str(baseline)), candidate=dict(path=str(candidate)))


@pytest.mark.parametrize("module", ["run_performance", "run_performance4", "run_performance5"])
def test_each_arm_uses_its_own_checkout_interface(tmp_path, module):
    runner = importlib.import_module(module)
    config = dict(runtime_python="python", roots=roots(tmp_path), libdai_binary="libdai")
    task = dict(model="any-model.uai", evidence="any-model.uai.evid")
    commands = {arm: runner.command(config, task, arm, 2, tmp_path / arm)
                for arm in ("BASE_ACCEPTED", "BASE_AUTOMATIC", "PGM_ACCEPTED", "PGM_AUTOMATIC")}
    for arm, policy in (("BASE_ACCEPTED", "accepted"), ("BASE_AUTOMATIC", "automatic")):
        assert commands[arm][:3] == ["python", "-m", "pgm"]
        assert commands[arm][commands[arm].index("--policy") + 1] == policy
    assert commands["PGM_ACCEPTED"][:3] == ["python", "-m", "pgm._policy_cli"]
    assert commands["PGM_ACCEPTED"][commands["PGM_ACCEPTED"].index("--policy") + 1] == "accepted"
    assert commands["PGM_AUTOMATIC"][:3] == ["python", "-m", "pgm"]
    assert "--policy" not in commands["PGM_AUTOMATIC"]
    for command in commands.values():
        assert command[command.index("--budget") + 1] == "19.5"
        assert command[command.index("--seed") + 1] == "2"


def test_forced_query_runs_keep_observers_contract_and_own_cli(tmp_path):
    runner = importlib.import_module("run_performance5")
    config = dict(runtime_python="python", roots=roots(tmp_path))
    task = dict(model="query.uai", outer_seconds=8, epsilon="1/20", delta="0",
                mode="deterministic", queries=[[3, 1]])
    command = runner.command(config, task, "FORCE_STRUCTURAL", 1, tmp_path / "cell")
    assert command[1] == str(Path(config["roots"]["candidate"]["path"]) / "benchmarks/external/force_backend5.py")
    assert command[command.index("--force-backend") + 1] == "structural"
    assert "--policy" not in command
    for flag, value in (("--query", "3:1"), ("--budget", "7.5"), ("--mode", "deterministic"),
                        ("--delta", "0"), ("--epsilon", "1/20")):
        assert command[command.index(flag) + 1] == value
    # A pinned old candidate keeps its historical public selector and script.
    config["roots"]["candidate"] = config["roots"]["baseline"]
    old = runner.command(config, task, "FORCE_STRUCTURAL", 1, tmp_path / "oldcell")
    assert old[old.index("--policy") + 1] == "automatic"


@pytest.mark.parametrize("policy", ["accepted", "experimental"])
def test_step2_reference_arms_use_private_selector_only_on_new_source(tmp_path, monkeypatch, policy):
    source = roots(tmp_path)
    arm = "PGM_" + policy.upper()
    task = dict(model="task.uai")
    frozen = dict(budget_s=20, pgm_policies={arm: policy})
    for root, module in ((source["candidate"]["path"], "pgm._policy_cli"),
                         (source["baseline"]["path"], "pgm")):
        monkeypatch.setattr(run_suite, "REPO", Path(root))
        command = run_suite.arm_command(arm, task, tmp_path / "cell", 1, frozen)
        assert command[1:3] == ["-m", module]
        assert command[command.index("--policy") + 1] == policy


def test_comparator_commands_and_legacy_fixture_form_stay_unchanged(tmp_path):
    runner = importlib.import_module("run_performance5")
    config = dict(runtime_python="python", libdai_binary="libdai", roots=roots(tmp_path))
    task = dict(model="model", evidence="evidence")
    command = runner.command(config, task, "LIBDAI_JT", 1, tmp_path)
    assert command[:3] == ["libdai", "model", "evidence"]
    assert not any("policy" in item for item in command)
    assert run_suite.policy_cli(None, "automatic") == (["-m", "pgm"], ["--policy", "automatic"])

