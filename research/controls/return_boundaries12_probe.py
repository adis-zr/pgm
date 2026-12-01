"""Deterministic return-boundary probes, usable against either source tree.

These probes replace clocks, process launch and inference. They perform no
solver work and start no child processes. The same file is the before/after
oracle: --source-root selects the pgm tree; --expect records the expected side
without changing a probe or accepting a different numerical answer.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import importlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch


class Clock:
    def __init__(self):
        self.now = 100.0
        self.events = []

    def __call__(self):
        self.events.append(["sample", self.now])
        return self.now

    def advance_to(self, value, event):
        self.now = value
        self.events.append([event, value])


def exact_rows(states=(0, 1)):
    return [dict(var=0, variable=0, state=a, lo="1/2", hi="1/2",
                 point="1/2", guarantee="EXACT") for a in states]


def controller_case(root: Path, *, ample=False, witness=True, incumbent=True,
                    final_expiry=False, skip_middle=False):
    from pgm import switchboard
    from pgm.contracts import InferenceRequest

    clock = Clock()
    binding = dict(model_sha256="a" * 64, evidence_sha256="b" * 64)
    metadata = dict(binding=binding, cards=[2], evidence={}, scopes=[], n_factors=0)
    choices = [dict(backend=name, reason="return-boundary fixture",
                    allowance_fraction=1, structural_route="auto")
               for name in (("block", "quotient", "structural") if skip_middle else ("block", "quotient"))]
    if skip_middle:
        choices[1]["allowance_fraction"] = 0.1
    calls = []

    def attempt(choice, request, deadline, directory, number):
        calls.append(dict(backend=choice["backend"], deadline=deadline, attempt_index=number))
        if number == 0:
            clock.advance_to(101.20 if ample or skip_middle else 101.75, "first_attempt_return")
            value = dict(outcome="PARTIAL", binding=binding,
                         positive_mass_witness=witness,
                         answers=exact_rows((0,)) if incumbent else [],
                         query_problem={"fingerprint": choice["expected_problem"]})
            return value, dict(backend=choice["backend"], outcome="PARTIAL",
                               wall_s=clock.now - 100.0, accepted=True)
        if ample or skip_middle:
            clock.advance_to(101.70, "second_attempt_return")
            value = dict(outcome="PARTIAL", binding=binding,
                         positive_mass_witness=True, answers=exact_rows((1,)),
                         query_problem={"fingerprint": choice["expected_problem"]})
            return value, dict(backend=choice["backend"], outcome="PARTIAL",
                               wall_s=0.50, accepted=True)
        clock.advance_to(102.10, "unpayable_second_attempt_return")
        return None, dict(backend=choice["backend"], outcome="DEADLINE",
                          wall_s=0.35, accepted=False)

    original_empty = switchboard._empty

    def expire_in_final_inventory(inventory):
        rows = original_empty(inventory)
        clock.advance_to(102.10, "late_inventory_prepared")
        return rows

    with ExitStack() as stack:
        stack.enter_context(patch("time.monotonic", clock))
        stack.enter_context(patch.object(switchboard, "inspect_model", lambda *a, **k: metadata))
        stack.enter_context(patch.object(switchboard, "candidate_plan", lambda *a, **k: choices))
        stack.enter_context(patch.object(switchboard, "run_attempt", attempt))
        if final_expiry:
            stack.enter_context(patch.object(switchboard, "_empty", expire_in_final_inventory))
        result = switchboard.solve(InferenceRequest(root / "unused.uai", budget=2)).to_dict()
    return dict(outcome=result["outcome"], published=result["published"],
                wall_s=result["wall_s"], hard_deadline_respected=result["hard_deadline_respected"],
                answers=result["answers"], max_published_radius=result["max_published_radius"],
                publication_sources=result["publication_sources"], calls=calls,
                dispatch=result["dispatch"], attempts=result["attempts"], events=clock.events,
                return_boundaries=result.get("return_boundaries"))


def cli_case(root: Path, *, late_write=False):
    from pgm import __main__ as cli
    from pgm.contracts import InferenceResult

    clock = Clock()
    original = dict(outcome="COMPLETE", guarantee="EXACT", published=2,
                    wall_s=0.5, hard_deadline_respected=True,
                    max_published_radius=0, backend="fixture", publication_sources=[],
                    answers=exact_rows(), nested={"values": [1, 2]})
    original_bytes = json.dumps(original, sort_keys=True)
    observed = dict(api_budgets=[], to_dict_calls=0, encodes=0)
    public_to_dict = InferenceResult.to_dict
    encode = json.dumps

    def infer(*args, **kwargs):
        budget = kwargs["budget"]
        observed["api_budgets"].append(budget)
        clock.advance_to(100.0 + budget - 0.01, "api_return")
        return InferenceResult(original)

    def to_dict(result):
        observed["to_dict_calls"] += 1
        return public_to_dict(result)

    def dumps(value, *args, **kwargs):
        observed["encodes"] += 1
        clock.advance_to(clock.now + 0.03, "encode")
        return encode(value, *args, **kwargs)

    fdopen = cli.os.fdopen

    class SlowFile:
        def __init__(self, raw):
            self.raw = raw

        def __enter__(self):
            self.raw.__enter__()
            return self

        def write(self, text):
            result = self.raw.write(text)
            clock.advance_to(102.10, "file_write_crosses_outer_deadline")
            return result

        def __exit__(self, *args):
            return self.raw.__exit__(*args)

    output = root / "cli-result.json"
    with ExitStack() as stack:
        stack.enter_context(patch("time.monotonic", clock))
        stack.enter_context(patch.object(cli, "infer", infer))
        stack.enter_context(patch.object(InferenceResult, "to_dict", to_dict))
        stack.enter_context(patch.object(cli, "json", SimpleNamespace(dumps=dumps)))
        if late_write:
            stack.enter_context(patch.object(cli.os, "fdopen", lambda *a, **k: SlowFile(fdopen(*a, **k))))
        cli.main(["--input", str(root / "unused.uai"), "--output", str(output), "--budget", "2"])
    actual = json.loads(output.read_text())
    public_copy = InferenceResult(original).to_dict()
    public_copy["answers"][0]["point"] = "0"
    public_copy["nested"]["values"].append(3)
    observed.update(result=actual, source_unchanged=json.dumps(original, sort_keys=True) == original_bytes,
                    public_copy_isolated=original["answers"][0]["point"] == "1/2"
                    and original["nested"]["values"] == [1, 2], events=clock.events)
    return observed


def attempt_case(root: Path, *, late_phase=None, unresolved=False):
    from pgm.contracts import InferenceRequest
    from pgm.runtime import attempts

    clock = Clock()
    commands = []
    cleanup_calls = []
    staged = dict(outcome="COMPLETE", published=2, guarantee="EXACT", answers=exact_rows(),
                  wall_s=0.4, delta="1/2000000", query_problem={"fingerprint": "fixture"})
    encoded = json.dumps(staged)
    loads = json.loads

    class FinishedProcess:
        returncode = 0
        pid = 123456789

        def __init__(self, command, **kwargs):
            commands.append(command)
            worker = command[command.index("--") + 1:]
            Path(worker[worker.index("--output") + 1]).write_text(encoded)
            clock.advance_to(max(clock.now, 100.5), "worker_exit")

        def poll(self):
            return self.returncode

    def cleanup(*args, **kwargs):
        cleanup_calls.append(len(cleanup_calls) + 1)
        clock.events.append(["cleanup", clock.now])
        if len(cleanup_calls) == 2 and late_phase == "cleanup":
            clock.advance_to(102.1, "final_cleanup_crosses_return_deadline")
        return dict(unresolved=["fixture"] if unresolved else [])

    def parse(text):
        clock.events.append(["output_parse", clock.now])
        if late_phase == "parse":
            clock.advance_to(102.1, "parse_crosses_return_deadline")
        return loads(text)

    def encode(value, *args, **kwargs):
        if late_phase == "preparation":
            clock.advance_to(101.9, "preparation_crosses_work_deadline")
        return json.dumps(value, *args, **kwargs)

    receipt = dict(kind="RECEIPT", outcome="COMPLETED", group_empty_at_receipt=True,
                   nested_groups_live_at_receipt=0, cleanup_unresolved=False)
    choice = dict(backend="block", structural_route="auto", allowance_fraction=1)
    if late_phase == "preparation":
        choice["configuration"] = {"fixture": True}
    with ExitStack() as stack:
        stack.enter_context(patch("time.monotonic", clock))
        stack.enter_context(patch.object(attempts.subprocess, "Popen", FinishedProcess))
        stack.enter_context(patch.object(attempts, "kill_owned", cleanup))
        stack.enter_context(patch.object(attempts, "ledger_records", lambda *a, **k: [receipt]))
        stack.enter_context(patch.object(attempts, "json", SimpleNamespace(loads=parse, dumps=encode)))
        candidate, record = attempts.run_attempt(choice, InferenceRequest(root / "unused.uai"),
                                                 102.0, root, 0)
    command = commands[0] if commands else None
    supervisor, worker = ((command[:command.index("--")], command[command.index("--") + 1:])
                          if command else ([], []))
    return dict(candidate_published=candidate["published"] if candidate else 0,
                candidate_returned=candidate is not None, record=record, events=clock.events,
                worker_deadline=float(worker[worker.index("--deadline") + 1]) if worker else None,
                supervisor_deadline=float(supervisor[supervisor.index("--deadline-monotonic") + 1]) if supervisor else None,
                process_launches=len(commands), cleanup_calls=len(cleanup_calls))


def run_probes(root: Path):
    scenarios = {
        "incumbent_tail": lambda p: controller_case(p),
        "ample_window": lambda p: controller_case(p, ample=True),
        "middle_skip": lambda p: controller_case(p, skip_middle=True),
        "no_incumbent": lambda p: controller_case(p, incumbent=False),
        "no_mass_witness": lambda p: controller_case(p, witness=False),
        "late_api": lambda p: controller_case(p, ample=True, final_expiry=True),
        "cli_return": lambda p: cli_case(p),
        "cli_late_write": lambda p: cli_case(p, late_write=True),
        "attempt_clean": lambda p: attempt_case(p),
        "attempt_parse_expiry": lambda p: attempt_case(p, late_phase="parse"),
        "attempt_cleanup_expiry": lambda p: attempt_case(p, late_phase="cleanup"),
        "attempt_preparation_expiry": lambda p: attempt_case(p, late_phase="preparation"),
        "attempt_unresolved": lambda p: attempt_case(p, unresolved=True),
    }
    observed = {}
    for name, scenario in scenarios.items():
        directory = root / name
        directory.mkdir()
        try:
            observed[name] = scenario(directory)
        except Exception as exc:
            observed[name] = dict(error=type(exc).__name__, message=str(exc))
    return observed


def evaluate(observed):
    def get(name, key, default=None):
        return observed.get(name, {}).get(key, default)

    repaired = {
        "incumbent_tail_preserved": get("incumbent_tail", "published") == 1
        and len(get("incumbent_tail", "calls", [])) == 1,
        "middle_skip_keeps_later_choice": [x.get("backend") for x in get("middle_skip", "calls", [])]
        == ["block", "structural"],
        "cli_return_reserved": get("cli_return", "result", {}).get("published") == 2
        and get("cli_return", "api_budgets", [2])[0] < 2,
        "cli_avoids_public_deepcopy": get("cli_return", "to_dict_calls") == 0,
        "attempt_work_return_separated": get("attempt_clean", "worker_deadline", 102) < 102,
        "parse_expiry_refused": get("attempt_parse_expiry", "candidate_returned") is False,
        "cleanup_expiry_refused": get("attempt_cleanup_expiry", "candidate_returned") is False,
        "preparation_expiry_never_launches": get("attempt_preparation_expiry", "process_launches") == 0,
    }
    preserved = {
        "ample_alternative_runs": get("ample_window", "published") == 2
        and len(get("ample_window", "calls", [])) == 2,
        "no_incumbent_is_not_tail_skipped": len(get("no_incumbent", "calls", [])) == 2,
        "no_witness_is_not_tail_skipped": len(get("no_mass_witness", "calls", [])) == 2,
        "late_api_still_suppresses": get("late_api", "published") == 0
        and get("late_api", "outcome") == "DEADLINE",
        "late_cli_still_suppresses": get("cli_late_write", "result", {}).get("published") == 0
        and get("cli_late_write", "result", {}).get("outcome") == "DEADLINE",
        "clean_attempt_accepted": get("attempt_clean", "candidate_returned") is True,
        "unresolved_cleanup_refused": get("attempt_unresolved", "candidate_returned") is False
        and get("attempt_unresolved", "record", {}).get("outcome") == "CLEANUP_UNRESOLVED",
        "snapshot_isolation": get("cli_return", "source_unchanged") is True
        and get("cli_return", "public_copy_isolated") is True,
    }
    return repaired, preserved


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expect", choices=("before", "after"), required=True)
    args = parser.parse_args(argv)
    source_root = args.source_root.resolve()
    sys.path.insert(0, str(source_root / "src"))
    pgm = importlib.import_module("pgm")
    if not Path(pgm.__file__).resolve().is_relative_to(source_root / "src"):
        raise RuntimeError("probe imported a foreign pgm checkout")
    with tempfile.TemporaryDirectory(prefix="pgm-return-boundaries12-") as temporary:
        observed = run_probes(Path(temporary))
    repaired, preserved = evaluate(observed)
    expected_repairs = all(repaired.values()) if args.expect == "after" else not any(repaired.values())
    all_ok = expected_repairs and all(preserved.values()) and not any("error" in x for x in observed.values())
    result = dict(schema="return-boundaries12-probe-1", source_root=str(source_root),
                  pgm_module=str(Path(pgm.__file__).resolve()), expected=args.expect,
                  repaired=repaired, preservation=preserved, all_ok=all_ok,
                  observed=observed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(dict(all_ok=all_ok, expected=args.expect, repaired=repaired, preservation=preserved), sort_keys=True))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
