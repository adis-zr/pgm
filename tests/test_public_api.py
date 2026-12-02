"""Independent API contract tests; these are not performance benchmarks."""
from fractions import Fraction as F
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import psutil
import pytest

from pgm import infer, InferenceRequest
from pgm._policy_api import infer as reference_infer, InferenceRequest as ReferenceRequest
from pgm import switchboard
from pgm.backends.worker import normalize_result
from pgm.planning import PlanningRefused, inspect_model
from pgm.runtime import attempts as attempt_runtime


def tiny(tmp_path, evidence=None, zero=False):
    path = tmp_path / "asymmetric.uai"
    path.write_text("MARKOV\n2\n2 2\n3\n1 0\n1 1\n2 0 1\n2\n2 1\n2\n1 3\n4\n"
                    + ("0 0 0 0\n" if zero else "5 2 1 8\n"))
    if evidence is not None:
        Path(str(path) + ".evid").write_text(evidence)
    return path


def enumerated_truth(evidence=None):
    """Independent exact sum of four asymmetric, non-dyadic state weights."""
    evidence = evidence or {}
    weights = {}
    for x in product(range(2), repeat=2):
        if any(x[v] != a for v, a in evidence.items()):
            continue
        weights[x] = F((2, 1)[x[0]] * (1, 3)[x[1]] * ((5, 2), (1, 8))[x[0]][x[1]])
    z = sum(weights.values(), F(0))
    return {(v, a): sum((w for x, w in weights.items() if x[v] == a), F(0)) / z
            for v in range(2) for a in range(2)}


def assert_geometry(result, truth, epsilon=F(1, 200)):
    for row in result.answers:
        if row["guarantee"] == "NOT_PUBLISHED":
            continue
        lo, hi, point = (F(row[k]) for k in ("lo", "hi", "point"))
        target = truth[row["variable"], row["state"]]
        assert 0 <= lo <= target <= hi <= 1
        assert lo <= point <= hi
        assert max(point-lo, hi-point) <= epsilon
        assert abs(point-target) <= epsilon
        if row["guarantee"] == "EXACT":
            assert lo == point == hi == target


def test_actual_asymmetric_forest_against_independent_exact_reference(tmp_path):
    actual = infer(tiny(tmp_path), budget=3, memory_mib=256)
    assert actual.complete, actual.to_dict()
    assert actual.data["published"] == actual.data["K"] == 4
    assert_geometry(actual, enumerated_truth())
    receipt = actual.data["attempts"][0]["supervisor_receipt"]
    assert receipt["outcome"] == "COMPLETED"
    assert receipt["group_empty_at_receipt"] and not receipt["cleanup_unresolved"]


def test_actual_explicit_observed_and_nonobserved_queries(tmp_path):
    queries = [(0, 0), (0, 1), (1, 0)]
    actual = infer(tiny(tmp_path, "1 0 1\n"), queries=queries, budget=3, memory_mib=256)
    assert actual.complete, actual.to_dict()
    assert [(r["variable"], r["state"]) for r in actual.answers] == queries
    assert_geometry(actual, enumerated_truth({0: 1}))
    assert actual.probability(0, 0) == 0 and actual.probability(0, 1) == 1


def test_zero_mass_does_not_publish_observed_coordinates(tmp_path):
    actual = infer(tiny(tmp_path, "1 0 1\n", zero=True), queries=[(0, 1)],
                   budget=3, memory_mib=256)
    assert not actual.complete and actual.data["published"] == 0
    assert actual.data["positive_mass_witness"] is False
    assert actual.answers[0]["guarantee"] == "NOT_PUBLISHED"


def test_planning_refusal_preserves_explicit_inventory(tmp_path, monkeypatch):
    path = tiny(tmp_path)
    def refuse(*args, **kwargs):
        raise PlanningRefused("MEMORY", "injected", [(0, 0), (0, 1), (1, 0), (1, 1)])
    monkeypatch.setattr(switchboard, "inspect_model", refuse)
    actual = infer(path, queries=[(1, 0)], budget=1)
    assert actual.outcome == "MEMORY" and actual.data["K"] == 1
    assert [(r["variable"], r["state"]) for r in actual.answers] == [(1, 0)]


@pytest.mark.parametrize("work,memory", [(None, None), (None, 100), (100, None)])
def test_optional_null_forecast_keeps_fallback_available(tmp_path, work, memory):
    path = tiny(tmp_path)
    meta = inspect_model(path)
    meta.update(pairwise_forest=False, binary_pairwise_bipartite=False,
                hard_zero_entries=1,
                native_forecast={"sum_product": work, "native_bytes_estimate": memory})
    choices = switchboard.candidate_plan(meta, ReferenceRequest(path, policy="experimental"), 1.0)      # the null-estimate regression belongs to the frozen experimental portfolio
    assert choices[0]["backend"] == "block"
    assert any(choice["backend"] == "structural" for choice in choices)


def test_optional_estimator_refusal_does_not_end_request(tmp_path, monkeypatch):
    path = tiny(tmp_path)
    meta = inspect_model(path)
    meta["native_forecast"] = {"sum_product": None, "native_bytes_estimate": None}
    monkeypatch.setattr(switchboard, "inspect_model", lambda *args, **kwargs: meta)
    actual = infer(path, budget=3, memory_mib=256)
    assert actual.complete, actual.to_dict()
    assert_geometry(actual, enumerated_truth())


def test_expired_parse_retains_known_explicit_queries(tmp_path):
    actual = infer(tiny(tmp_path), queries=[(1, 1)], budget=1e-12)
    assert actual.outcome == "DEADLINE" and actual.data["published"] == 0
    assert actual.data["K"] == 1 and actual.answers[0]["state"] == 1


def test_invalid_query_is_a_request_error_not_certificate_defect(tmp_path):
    actual = infer(tiny(tmp_path), queries=[(2, 0)], budget=1)
    assert actual.outcome == "INVALID_TASK" and actual.data["published"] == 0
    assert not actual.data["attempts"]


def test_insufficient_total_memory_returns_typed_inventory(tmp_path):
    actual = infer(tiny(tmp_path), memory_mib=1, budget=1)
    assert actual.outcome == "MEMORY" and actual.data["published"] == 0
    assert actual.data["K"] == 4
    assert not actual.complete


def mocked_choices(monkeypatch, meta, results):
    choices = [dict(backend=name, reason="fixture", allowance_fraction=1, structural_route="auto")
               for name in ("block", "quotient")[:len(results)]]
    monkeypatch.setattr(switchboard, "inspect_model", lambda *a, **k: meta)
    monkeypatch.setattr(switchboard, "candidate_plan", lambda *a: choices)
    def attempt(choice, request, deadline, directory, number):
        candidate = dict(results[number], query_problem={"fingerprint": choice["expected_problem"]},
                         execution_plan_fingerprint=choice['execution_plan_fingerprint'])
        return candidate, dict(choice, outcome=candidate["outcome"], wall_s=0)
    monkeypatch.setattr(switchboard, "run_attempt", attempt)


def test_separate_valid_partial_boxes_cannot_combine_outside_simplex(tmp_path, monkeypatch):
    path = tiny(tmp_path)
    meta = inspect_model(path)
    inventory = [(0, 0), (0, 1), (1, 0), (1, 1)]
    results = []
    for state in (0, 1):
        raw = dict(outcome="PARTIAL", positive_mass_witness=True, binding=meta["binding"],
                   answers=[dict(var=0, state=state, lo="4/5", hi="4/5", point="4/5", guarantee="PAC")])
        # Each input is independently accepted by the real backend boundary.
        results.append(normalize_result(raw, inventory, meta["binding"], F(1, 200)))
    mocked_choices(monkeypatch, meta, results)
    actual = infer(path, queries=[(0, 0), (0, 1)], budget=1)
    assert actual.outcome == "CERTIFICATE_DEFECT" and actual.data["published"] == 0
    assert "simplex" in actual.data["error"]


@pytest.mark.parametrize("mode,label", [("exact", "DETERMINISTIC"), ("exact", "PAC"), ("deterministic", "PAC")])
def test_requested_guarantee_is_not_weakened(tmp_path, monkeypatch, mode, label):
    path = tiny(tmp_path)
    meta = inspect_model(path)
    raw = dict(outcome="COMPLETE", positive_mass_witness=True, binding=meta["binding"],
               answers=[dict(variable=0, state=a, lo="49/100", hi="51/100", point="1/2", guarantee=label)
                        for a in (0, 1)])
    mocked_choices(monkeypatch, meta, [raw])
    actual = infer(path, queries=[(0, 0), (0, 1)], mode=mode, epsilon="1/50", budget=1)
    assert not actual.complete and actual.data["published"] == 0


def test_risk_allocations_total_no_more_than_request(tmp_path):
    actual = infer(tiny(tmp_path), budget=3, memory_mib=256, delta="1/1234567")
    assert sum(map(F, actual.data["risk_allocations"].values())) == F(1, 1234567)
    for attempt in actual.data["attempts"]:
        assert F(attempt["delta"]) == F(actual.data["risk_allocations"][attempt["backend"]])


def test_final_timestamp_suppresses_assembled_answers(tmp_path, monkeypatch):
    path = tiny(tmp_path)
    meta = inspect_model(path)
    raw = dict(outcome="COMPLETE", positive_mass_witness=True, binding=meta["binding"],
               answers=[dict(variable=0, state=a, lo="1/2", hi="1/2", point="1/2", guarantee="EXACT")
                        for a in (0, 1)])
    mocked_choices(monkeypatch, meta, [raw])
    expired = [False]
    original_empty = switchboard._empty
    def prepare_late_inventory(inventory):
        rows = original_empty(inventory)
        expired[0] = True
        return rows
    monkeypatch.setattr(switchboard, "_empty", prepare_late_inventory)
    monkeypatch.setattr(switchboard.time, "monotonic", lambda: 102.0 if expired[0] else 100.0)
    actual = infer(path, queries=[(0, 0), (0, 1)], budget=1)
    assert actual.outcome == "DEADLINE" and actual.data["published"] == 0
    assert actual.data["max_published_radius"] is None
    assert actual.data["K"] == 2 and all(r["guarantee"] == "NOT_PUBLISHED" for r in actual.answers)


@pytest.mark.parametrize("kwargs", [dict(delta="1"), dict(epsilon="0"), dict(budget=float("inf")),
                                     dict(queries=[(0, 0), (0, 0)]), dict(memory_mib=True)])
def test_invalid_request_contract_rejected_before_work(tmp_path, kwargs):
    with pytest.raises(ValueError):
        InferenceRequest(tiny(tmp_path), **kwargs)


def alive(pid):
    try:
        return psutil.Process(pid).status() != psutil.STATUS_ZOMBIE
    except psutil.Error:
        return False


def test_fast_worker_exit_cannot_leave_an_unobserved_orphan(tmp_path, monkeypatch):
    path = tiny(tmp_path)
    child_file = tmp_path / "child.pid"
    probe = tmp_path / "worker.py"
    probe.write_text("import subprocess,sys,json\n"
                     "from pathlib import Path\n"
                     "child=subprocess.Popen([sys.executable,'-c','import time;time.sleep(5)'])\n"
                     f"Path({str(child_file)!r}).write_text(str(child.pid))\n"
                     "output=Path(sys.argv[sys.argv.index('--output')+1])\n"
                     "output.write_text(json.dumps({'outcome':'COMPLETE','published':1}))\n")
    popen = subprocess.Popen
    def replace_worker(cmd, **kwargs):
        marker = cmd.index("--")
        worker_args = cmd[marker+4:]
        return popen(cmd[:marker+1] + [sys.executable, str(probe)] + worker_args, **kwargs)
    monkeypatch.setattr(switchboard.subprocess, "Popen", replace_worker)
    choice = dict(backend="structural", structural_route="auto", reason="fixture", allowance_fraction=1)
    pid = None
    try:
        result, record = switchboard.run_attempt(choice, InferenceRequest(path, memory_mib=256),
                                                 time.monotonic()+2, tmp_path, 0)
        pid = int(child_file.read_text())
        assert result is None and record["outcome"] == "BACKEND_EXIT"
        receipt = record["supervisor_receipt"]
        assert receipt["outcome"] == "COMPLETED_LEADER_EXIT_SURVIVORS_KILLED"
        assert receipt["group_empty_at_receipt"] and not alive(pid)
    finally:
        if pid is None and child_file.exists():
            pid = int(child_file.read_text())
        if pid and alive(pid):
            psutil.Process(pid).kill()


def _lifecycle_clock(monkeypatch):
    # Replace this module reference, not time.monotonic globally: subprocess
    # waits and the fixture's startup watchdog must keep using real time.
    clock = SimpleNamespace(offset=0.0, sleep=time.sleep)
    clock.monotonic = lambda: time.monotonic() + clock.offset
    clock.expire = lambda deadline: setattr(clock, "offset", deadline-time.monotonic()+1.0)
    monkeypatch.setattr(attempt_runtime, "time", clock)
    return clock


def _wait_for_lifecycle_state(process, ready, seconds=5.0):
    stop = time.monotonic() + seconds
    while time.monotonic() < stop:
        if ready():
            return
        assert process.poll() is None, "fixture exited before the required lifecycle state"
        time.sleep(0.01)
    pytest.fail("fixture did not reach the required lifecycle state before the startup watchdog")


def test_expired_attempt_never_starts_a_supervisor(tmp_path, monkeypatch):
    path = tiny(tmp_path)
    clock = _lifecycle_clock(monkeypatch)
    def forbidden_launch(*args, **kwargs):
        pytest.fail("an expired attempt must not launch a supervisor")
    monkeypatch.setattr(attempt_runtime.subprocess, "Popen", forbidden_launch)
    choice = dict(backend="structural", structural_route="auto", reason="fixture", allowance_fraction=1)
    deadline = time.monotonic()
    clock.expire(deadline)
    result, record = switchboard.run_attempt(choice, InferenceRequest(path, memory_mib=256),
                                             deadline, tmp_path, 0)
    assert result is None and record["outcome"] == "DEADLINE"
    assert record.get("published", 0) == 0 and not record.get("accepted", False)
    assert record["allowance_s"] == 0
    assert not list(tmp_path.glob("api-*.jsonl"))


def test_timeout_before_supervisor_initialization_needs_no_receipt(tmp_path, monkeypatch):
    path = tiny(tmp_path)
    clock = _lifecycle_clock(monkeypatch)
    ready_file = tmp_path / "before-supervisor-init"
    popen = subprocess.Popen
    launched = {}
    deadline = time.monotonic() + 10.0  # startup watchdog, not the tested deadline transition
    def paused_before_initialization(cmd, **kwargs):
        ledger = Path(cmd[cmd.index("--ledger")+1])
        # Stand in for the supervisor before it installs handlers, writes START,
        # or launches a worker. It creates no descendant and no ownership claim.
        script = ("import time\nfrom pathlib import Path\n"
                  f"Path({str(ready_file)!r}).write_text('ready')\n"
                  "time.sleep(60)\n")
        process = popen([sys.executable, "-c", script], **kwargs)
        launched.update(process=process, ledger=ledger)
        _wait_for_lifecycle_state(process, ready_file.exists)
        clock.expire(deadline)
        return process
    monkeypatch.setattr(attempt_runtime.subprocess, "Popen", paused_before_initialization)
    choice = dict(backend="structural", structural_route="auto", reason="fixture", allowance_fraction=1)
    try:
        result, record = switchboard.run_attempt(choice, InferenceRequest(path, memory_mib=256),
                                                 deadline, tmp_path, 0)
        assert result is None and record["outcome"] == "DEADLINE"
        assert record.get("published", 0) == 0 and record["accepted"] is False
        assert record["supervisor_receipt"] is None
        assert record["cleanup"]["unresolved"] == record["cleanup_final"]["unresolved"] == []
        assert record["cleanup"]["groups"] == record["cleanup_final"]["groups"] == []
        assert not launched["ledger"].exists()
        assert launched["process"].poll() is not None
        assert not alive(launched["process"].pid)
    finally:
        if launched:
            attempt_runtime.kill_owned(launched["process"], launched["ledger"])


def test_timed_out_worker_is_reaped_and_never_published(tmp_path, monkeypatch):
    path = tiny(tmp_path)
    clock = _lifecycle_clock(monkeypatch)
    child_file = tmp_path / "timed-out-worker.pid"
    popen = subprocess.Popen
    launched = {}
    deadline = time.monotonic() + 10.0  # startup watchdog; expiry is injected after SPAWNED
    def replace_worker(cmd, **kwargs):
        marker = cmd.index("--")
        output = Path(cmd[cmd.index("--output")+1])
        ledger = Path(cmd[cmd.index("--ledger")+1])
        script = ("import os,time,json\nfrom pathlib import Path\n"
                  f"Path({str(output)!r}).write_text(json.dumps({{'outcome':'COMPLETE','published':4}}))\n"
                  f"Path({str(child_file)!r}).write_text(str(os.getpid()))\n"
                  "time.sleep(60)\n")
        process = popen(cmd[:marker+1] + [sys.executable, "-c", script], **kwargs)
        launched.update(process=process, ledger=ledger, output=output)
        def worker_registered():
            if not child_file.exists():
                return False
            try:
                pid = int(child_file.read_text())
            except (OSError, ValueError):
                return False  # the child may still be writing its small handshake
            return any(row.get("kind") == "SPAWNED" and row.get("pid") == pid
                       for row in attempt_runtime.ledger_records(ledger, tolerate_partial=True))
        _wait_for_lifecycle_state(process, worker_registered)
        launched["worker_pid"] = int(child_file.read_text())
        assert alive(launched["worker_pid"])
        # A deterministic deadline crossing after child launch, independent of
        # interpreter/import startup speed. Real cleanup and supervision remain.
        clock.expire(deadline)
        return process
    monkeypatch.setattr(attempt_runtime.subprocess, "Popen", replace_worker)
    choice = dict(backend="structural", structural_route="auto", reason="fixture", allowance_fraction=1)
    try:
        result, record = switchboard.run_attempt(choice, InferenceRequest(path, memory_mib=256),
                                                 deadline, tmp_path, 0)
        assert result is None and record["outcome"] == "DEADLINE"
        assert record.get("published", 0) == 0 and record["accepted"] is False
        assert json.loads(launched["output"].read_text())["published"] == 4
        assert record["cleanup"]["unresolved"] == record["cleanup_final"]["unresolved"] == []
        receipt = record["supervisor_receipt"]
        assert receipt is not None, "a started worker must have a terminal cleanup receipt"
        assert receipt["pid"] == launched["worker_pid"]
        assert receipt["group_empty_at_receipt"] and not receipt["cleanup_unresolved"]
        assert receipt["nested_groups_live_at_receipt"] == 0
        assert not alive(launched["worker_pid"])
        assert launched["process"].poll() is not None
    finally:
        if launched:
            attempt_runtime.kill_owned(launched["process"], launched["ledger"])


def test_nested_supervisor_receipt_survives_request_directory_cleanup(tmp_path):
    path = tiny(tmp_path)
    ledger = tmp_path / "outer.jsonl"
    source = str(Path(switchboard.__file__).resolve().parents[1])
    env = os.environ.copy()
    env["PYTHONPATH"] = source + os.pathsep + env.get("PYTHONPATH", "")
    script = ("from pgm import infer; "
              f"r=infer({str(path)!r}, budget=3, memory_mib=256); "
              "assert r.complete, r.to_dict()")
    result = subprocess.run([sys.executable, "-m", "pgm.supervision", "--ledger", str(ledger),
                             "--scope", "api-test", "--job", "outer", "--timeout", "5", "--interval", "0.01",
                             "--", sys.executable, "-c", script], env=env, capture_output=True, text=True, timeout=6)
    assert result.returncode == 0, result.stderr
    receipt = [json.loads(line) for line in ledger.read_text().splitlines()
               if json.loads(line)["kind"] == "RECEIPT"][-1]
    assert receipt["outcome"] == "COMPLETED" and receipt["nested_groups_registered"] == 1
    assert receipt["nested_receipts_written_by_parent"] == 0
    registrations = switchboard._ledger_records(Path(receipt["owner_dir"]) / "groups.jsonl")
    # The test may itself run under a charging supervisor. That enclosing
    # owner directory also contains sibling tests and the charging root;
    # this assertion concerns only the API worker owned by this receipt.
    nested = [r for r in registrations if r.get("parent_jid") == receipt["jid"]]
    assert len(nested) == 1 and Path(nested[0]["ledger"]).is_file()
    assert switchboard._ledger_records(Path(nested[0]["ledger"]))[-1]["outcome"] == "COMPLETED"


def test_private_accepted_reference_keeps_its_benchmarked_configuration(tmp_path):
    actual = reference_infer(tiny(tmp_path), budget=3, memory_mib=256, policy="accepted")
    assert actual.complete, actual.to_dict()
    assert actual.data["policy"] == "accepted" and actual.data["policy_version"].startswith("accepted-engine-v2.13.2-targeted")
    assert [a["backend"] for a in actual.data["attempts"]] == ["block"]
    cfg = actual.data["attempts"][0]["configuration"]
    assert cfg["schedule"] == "targeted" and cfg["proposal"] == "mb" and cfg["batch"] == 1024
    assert actual.data["risk_allocations"] == {"block": str(F(1, 10**6))}
    assert actual.data["planning"]["forecast_refusal"]["kind"] == "NOT_REQUESTED"
    assert_geometry(actual, enumerated_truth())


def test_experimental_policy_is_the_frozen_portfolio(tmp_path):
    actual = reference_infer(tiny(tmp_path), budget=3, memory_mib=256, policy="experimental")
    assert actual.complete, actual.to_dict()
    assert actual.data["policy"] == "experimental" and actual.data["policy_version"] == "structural-portfolio-1"
    assert actual.data["attempts"][0]["backend"] == "structural"
    assert sum(map(F, actual.data["risk_allocations"].values())) == F(1, 10**6)
    assert set(actual.data["risk_allocations"]) == {"structural", "block", "quotient", "response"}


def test_policy_is_validated_and_separate_from_mode(tmp_path):
    with pytest.raises(ValueError):
        ReferenceRequest(tiny(tmp_path), policy="fastest")
    request = ReferenceRequest(tiny(tmp_path), mode="exact", policy="experimental")
    assert request.mode == "exact" and request.policy == "experimental"


def test_private_reference_cli_records_the_selected_policy(tmp_path):
    out = tmp_path / "r.json"
    source = str(Path(switchboard.__file__).resolve().parents[1])
    env = os.environ.copy(); env["PYTHONPATH"] = source + os.pathsep + env.get("PYTHONPATH", "")
    for policy in ("accepted", "experimental"):
        subprocess.run([sys.executable, "-m", "pgm._policy_cli", "--input", str(tiny(tmp_path)), "--output", str(out), "--budget", "3", "--memory-mib", "256", "--policy", policy], check=True, env=env, timeout=30)
        data = json.loads(out.read_text())
        assert data["policy"] == policy and data["outcome"] == "COMPLETE", data


@pytest.mark.parametrize("as_request", [False, True])
def test_public_entrypoint_always_uses_automatic_switchboard(tmp_path, as_request):
    from pgm.policies import automatic
    path = tiny(tmp_path)
    kwargs = dict(budget=3, memory_mib=256, queries=[(1, 0)])
    actual = (infer(request=InferenceRequest(path, **kwargs)) if as_request
              else infer(path, **kwargs))
    assert actual.complete, actual.to_dict()
    assert actual.policy == "automatic"
    assert actual.data["policy_version"] == automatic.VERSION
    assert actual.data["policy_record"] == automatic.record()
    assert actual.data["attempts"][0]["backend"] == "structural"
    assert [(row["variable"], row["state"]) for row in actual.answers] == [(1, 0)]
    assert_geometry(actual, enumerated_truth())


@pytest.mark.parametrize("policy", ["accepted", "experimental", "automatic"])
def test_public_policy_override_is_removed_not_ignored(tmp_path, policy):
    path = tiny(tmp_path)
    with pytest.raises(TypeError, match="policy"):
        infer(path, policy=policy)
    with pytest.raises(TypeError, match="policy"):
        InferenceRequest(path, policy=policy)


def test_public_request_cannot_override_automatic_selection(tmp_path):
    from dataclasses import FrozenInstanceError
    request = InferenceRequest(tiny(tmp_path))
    assert request.policy == "automatic"
    with pytest.raises((FrozenInstanceError, AttributeError)):
        request.policy = "accepted"
    with pytest.raises(TypeError):
        infer(request=ReferenceRequest(request.model, policy="accepted"))


def test_public_request_transports_the_question_and_guarantees(monkeypatch, tmp_path):
    seen = []
    sentinel = object()
    monkeypatch.setattr(switchboard, "solve", lambda req: seen.append(req) or sentinel)
    result = infer(tiny(tmp_path), budget=7, memory_mib=192, epsilon="1/50",
                   delta="0", seed=17, queries=[(1, 1), (0, 0)])
    assert result is sentinel
    request, = seen
    assert type(request) is InferenceRequest and request.policy == "automatic"
    assert request.budget == 7 and request.memory_mib == 192 and request.seed == 17
    assert request.epsilon == F(1, 50) and request.delta == 0
    assert request.mode == "deterministic" and request.queries == ((1, 1), (0, 0))


def test_public_cli_is_automatic_without_a_policy_flag(tmp_path):
    out = tmp_path / "public.json"
    source = str(Path(switchboard.__file__).resolve().parents[1])
    env = dict(os.environ, PYTHONPATH=source)
    command = [sys.executable, "-m", "pgm"]
    help_result = subprocess.run(command + ["--help"], env=env, capture_output=True,
                                 text=True, timeout=30, check=True)
    assert "--policy" not in help_result.stdout
    completed = subprocess.run(command + ["--input", str(tiny(tmp_path)), "--output", str(out),
                                          "--budget", "3", "--memory-mib", "256", "--query", "1:0"],
                               env=env, capture_output=True, text=True, timeout=30)
    assert completed.returncode == 0, completed.stderr
    data = json.loads(out.read_text())
    assert data["outcome"] == "COMPLETE" and data["policy"] == "automatic"
    assert data["published"] == data["K"] == 1
    assert [(row["variable"], row["state"]) for row in data["answers"]] == [(1, 0)]
    for policy in ("accepted", "automatic"):
        rejected = subprocess.run(command + ["--policy", policy], env=env,
                                  capture_output=True, text=True, timeout=30)
        assert rejected.returncode == 2 and "unrecognized arguments: --policy" in rejected.stderr
