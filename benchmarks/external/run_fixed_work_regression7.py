#!/usr/bin/env python3
"""Run the frozen non-publishing fixed-work inventory under strict supervision.

The timed diagnostic FREEZE supplies immutable arm/input/toolchain identities.
This runner consumes PLAN.fixed_work jobs verbatim and writes a separate freeze,
ledger, launch, snapshot and comparison packet.  It does not promote round 7.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

if __package__:
    from . import fixed_work_regression7 as diagnostic
    from . import run_regression7 as timed
else:
    import fixed_work_regression7 as diagnostic
    import run_regression7 as timed


common = timed.common
sha = timed.sha
atomic_json = timed.atomic_json
REQUIRED_HARNESS = ("benchmarks/external/fixed_work_regression7.py",
                    "benchmarks/external/run_fixed_work_regression7.py")


def fixed_inventory(config):
    spec = config["plan"]["fixed_work"]
    pac = spec["pac_jobs"]
    constructors = spec["constructor_jobs"]
    if len(pac) != spec["pac_expected_cells"] or len(constructors) != spec["constructor_expected_cells"]:
        raise ValueError("fixed-work inventory count differs from PLAN")
    jobs = []
    tasks = {t["name"]: t for t in config["tasks"]}
    for cohort, records in (("pac", pac), ("constructor", constructors)):
        for index, original in enumerate(records, 1):
            job = dict(original)
            if job["sequence"] != index or job["arm"] not in ("A", "C") or job["publishing"] is not False:
                raise ValueError("malformed fixed-work sequence/arm/publication")
            if Path(job["id"]).name != job["id"] or job["task"] not in tasks:
                raise ValueError("unsafe or unbound fixed-work job")
            if not 0 < job["diagnostic_deadline_seconds"] < job["outer_seconds"]:
                raise ValueError("fixed-work deadlines must retain an outer reserve")
            if cohort == "pac":
                diagnostic.validate_prefixes(job["draw_prefixes"])
                mode = "pac"
            else:
                mode = job["mode"]
                if mode not in ("conditional", "closure"):
                    raise ValueError("unknown constructor mode")
                if mode == "conditional":
                    diagnostic.validate_prefixes(job["operation_prefixes"])
            job.update(cohort=cohort, mode=mode, job=job["id"], index=len(jobs))
            jobs.append(job)
    if len({j["job"] for j in jobs}) != len(jobs):
        raise ValueError("duplicate fixed-work job identity")
    if sum(j["outer_seconds"] for j in jobs) > spec["ceiling_s"]:
        raise ValueError("fixed-work declared worst-case exceeds reservation")
    return jobs


def command(config, task, job, folder):
    spec = config["plan"]["fixed_work"]
    cmd = [config["runtime_python"], str(Path(config["harness_root"]) / REQUIRED_HARNESS[0]),
           job["mode"], "--source-root", config["roots"][job["arm"]]["path"],
           "--model", task["model"], "--output", str(folder / "result.json"),
           "--seconds", str(job["diagnostic_deadline_seconds"]),
           "--memory-bytes", str(spec["memory_mib"] << 20), "--seed", str(job["seed"]),
           "--epsilon", config["plan"]["contract"]["epsilon"],
           "--delta", spec["archived_block_worker_delta"]]
    if job["mode"] == "pac":
        cmd += ["--prefixes", *map(str, job["draw_prefixes"])]
    elif job["mode"] == "conditional":
        cmd += ["--prefixes", *map(str, job["operation_prefixes"])]
    return cmd


def supervisor_command(config, task, job, folder, ledger):
    cmd = [config["runtime_python"], str(Path(config["harness_root"]) / "benchmarks/external/strict_supervisor.py"),
           "--ledger", str(ledger), "--scope", "regression7_fixed_work", "--job", job["job"],
           "--timeout", str(job["outer_seconds"]), "--mem-gib", "3", "--interval", ".01",
           "--cwd", config["roots"][job["arm"]]["path"], "--stdout", str(folder / "stdout.log"),
           "--stderr", str(folder / "stderr.log")]
    for key, value in timed.launch_environment(config, job["arm"]).items():
        cmd += ["--env", key + "=" + value]
    return cmd + ["--", *command(config, task, job, folder)]


def freeze(args):
    if not args.timed_run_dir:
        raise ValueError("freeze requires --timed-run-dir")
    frozen = args.run_dir / "FIXED_FREEZE.json"
    if frozen.exists():
        raise RuntimeError("fixed-work freeze is immutable")
    parent = args.timed_run_dir / "FREEZE.json"
    config = json.loads(parent.read_text())
    timed.identity(config)
    for name in REQUIRED_HARNESS:
        if config["harness_files"].get(name) != sha(Path(config["harness_root"]) / name):
            raise ValueError("fixed-work harness missing from authenticated timed freeze: " + name)
    config.update(schema="PGM_REGRESSION7_FIXED_WORK_1", jobs=fixed_inventory(config),
                  parent_timed_freeze=str(parent), parent_timed_freeze_sha256=sha(parent),
                  frozen_fixed_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                  diagnostic_only=True, release="NOT_A_RELEASE_EXPERIMENT")
    config["expected_cells"] = len(config["jobs"])
    config["fixed_ceiling_s"] = config["plan"]["fixed_work"]["ceiling_s"]
    args.run_dir.mkdir(parents=True, exist_ok=True)
    atomic_json(frozen, config)
    print(json.dumps({"frozen": True, "cells": config["expected_cells"], "diagnostic_only": True}), flush=True)


def read_result(config, task, job, folder, receipt, identity_ok):
    result = None
    issues = []
    if not identity_ok:
        issues.append("source_or_input_identity")
    if receipt is None:
        issues.append("missing_terminal_receipt")
    elif not timed.receipt_ok(receipt, job["outer_seconds"]):
        issues.append("supervisor_contract")
    try:
        result = json.loads((folder / "result.json").read_text())
        if result.get("mode") != job["mode"]:
            issues.append("diagnostic_mode")
        expected_binding = {key: task[key] for key in ("model_sha256", "evidence_sha256")}
        if result.get("binding") != expected_binding:
            issues.append("binding")
        if result.get("source", {}).get("head") != config["roots"][job["arm"]]["commit"]:
            issues.append("imported_source_commit")
        if result.get("source", {}).get("root") != config["roots"][job["arm"]]["path"]:
            issues.append("imported_source_root")
        if result.get("diagnostic_only") is not True or result.get("published") != 0:
            issues.append("not_nonpublishing")
        if result.get("harness_sha256") != config["harness_files"][REQUIRED_HARNESS[0]]:
            issues.append("executed_harness_identity")
        if job["mode"] == "pac":
            if not result.get("all_prefixes_captured") or result.get("requested_prefixes") != job["draw_prefixes"]:
                issues.append("incomplete_PAC_prefixes")
        elif job["mode"] == "conditional":
            if result.get("requested_prefixes") != job["operation_prefixes"]:
                issues.append("conditional_prefix_inventory")
            if any(s.get("status") not in ("BOUNDS", "DIAGNOSTIC_WORK_LIMIT") for s in result.get("snapshots", [])):
                issues.append("incomplete_conditional_work")
            if len(result.get("snapshots", [])) != len(job["operation_prefixes"]):
                issues.append("missing_conditional_snapshot")
        elif result.get("status") != "COMPLETE_CLOSURE":
            issues.append("incomplete_closure")
    except (OSError, ValueError, KeyError, TypeError) as error:
        issues.append("unreadable_result:" + repr(error))
    record = receipt or {}
    row = dict(job, status="INCOMPLETE" if issues else "CAPTURED", issues=issues,
               identity_ok=identity_ok, receipt_jid=record.get("jid"), wall_s=record.get("wall_s"),
               supervisor_outcome=record.get("outcome"), returncode=record.get("returncode"),
               result_status=None if result is None else result.get("status"))
    row["artifact_sha256"] = {name: sha(folder / name) for name in
        ("result.json", "launch.json", "stdout.log", "stderr.log", "supervisor.log",
         "identity_before.json", "identity_after.json") if (folder / name).is_file()}
    return row


def terminal_or_missing(ledger, job):
    records = [r for r in timed.inherited.checks.receipts(ledger) if r.get("job") == job]
    if len(records) > 1:
        raise RuntimeError("duplicate terminal receipt; stop and reconcile")
    return records[0] if records else None


def run(args):
    config = json.loads((args.run_dir / "FIXED_FREEZE.json").read_text())
    timed.identity(config)
    if sha(config["parent_timed_freeze"]) != config["parent_timed_freeze_sha256"]:
        raise RuntimeError("parent timed freeze changed")
    if str(Path(sys.executable).absolute()) != config["runtime_python"]:
        raise RuntimeError("use the frozen interpreter")
    folders = args.run_dir / "runs"
    ledger = args.run_dir / "RECEIPTS.jsonl"
    if folders.exists() or ledger.exists():
        raise RuntimeError("fixed-work output already exists; never overwrite or retry cells silently")
    folders.mkdir()
    tasks = {t["name"]: t for t in config["tasks"]}
    rows = []
    for job in config["jobs"]:
        task = tasks[job["task"]]
        charge = sum(r["wall_s"] for r in timed.inherited.checks.receipts(ledger))
        if charge + job["outer_seconds"] > config["fixed_ceiling_s"]:
            atomic_json(args.run_dir / "BUDGET_STOP.json", {"status": "INCOMPLETE", "charged_s": charge, "next_job": job})
            break
        timed.verify_task(task)
        before = timed.identity(config)
        folder = folders / job["job"]
        folder.mkdir()
        atomic_json(folder / "identity_before.json", {"identity_sha256": timed.digest(before), "identity": before})
        cmd = supervisor_command(config, task, job, folder, ledger)
        environment = common.environment(config, job["arm"])
        atomic_json(folder / "launch.json", {"job": job, "task": task,
            "command": command(config, task, job, folder), "supervisor": cmd,
            "environment": timed.launch_environment(config, job["arm"]),
            "inherited_build_environment": {key: environment.get(key) for key in
                ("PATH", "LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH", "LIBRARY_PATH", "CPATH")},
            "launched_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        with (folder / "supervisor.log").open("xb") as log:
            subprocess.run(cmd, cwd=config["roots"][job["arm"]]["path"], env=environment, stdout=log, stderr=log)
        receipt = terminal_or_missing(ledger, job["job"])
        error = None
        try:
            timed.verify_task(task)
            after = timed.identity(config)
            atomic_json(folder / "identity_after.json", {"identity_sha256": timed.digest(after), "identity": after})
        except (OSError, ValueError, RuntimeError) as caught:
            error = repr(caught)
            atomic_json(folder / "identity_after.json", {"error": error})
        row = read_result(config, task, job, folder, receipt, error is None)
        if error:
            row["identity_error"] = error
        atomic_json(folder / "cell.json", row)
        rows.append(row)
        print(json.dumps({key: row[key] for key in ("job", "status", "wall_s", "issues")}), flush=True)
        if error or receipt is None:
            break
    atomic_json(args.run_dir / "CELLS.json", rows)
    atomic_json(args.run_dir / "RUN_RETURN.json", {"cells": len(rows), "expected": config["expected_cells"],
        "charged_s": sum(r["wall_s"] for r in timed.inherited.checks.receipts(ledger)),
        "diagnostic_only": True})
    return analyze(args)


def analyze(args):
    config = json.loads((args.run_dir / "FIXED_FREEZE.json").read_text())
    tasks = {t["name"]: t for t in config["tasks"]}
    ledger = args.run_dir / "RECEIPTS.jsonl"
    rows = {}
    for job in config["jobs"]:
        folder = args.run_dir / "runs" / job["job"]
        if not (folder / "cell.json").is_file():
            continue
        row = json.loads((folder / "cell.json").read_text())
        if any(row.get(key) != value for key, value in job.items()):
            raise RuntimeError("cell identity differs from frozen job")
        for name, expected in row["artifact_sha256"].items():
            if Path(name).name != name or sha(folder / name) != expected:
                raise RuntimeError("fixed-work artifact changed")
        receipt = terminal_or_missing(ledger, job["job"])
        reproduced = read_result(config, tasks[job["task"]], job, folder, receipt, row["identity_ok"])
        if any(reproduced[key] != row[key] for key in reproduced):
            raise RuntimeError("fixed-work cell interpretation did not reproduce")
        rows[job["job"]] = row
    pairs = []
    grouping = {}
    for job in config["jobs"]:
        grouping.setdefault((job["cohort"], job["task"], job["seed"]), {})[job["arm"]] = job
    for (cohort, task, seed), arms in sorted(grouping.items()):
        pair = {"cohort": cohort, "task": task, "seed": seed, "jobs": {a: j["job"] for a, j in arms.items()}}
        if set(arms) != {"A", "C"} or any(rows.get(j["job"], {}).get("status") != "CAPTURED" for j in arms.values()):
            pair.update(status="INCOMPLETE", reasons=["missing/refused/timed-out or invalid capture"])
        else:
            left = json.loads((args.run_dir / "runs" / arms["A"]["job"] / "result.json").read_text())
            right = json.loads((args.run_dir / "runs" / arms["C"]["job"] / "result.json").read_text())
            pair.update(diagnostic.compare(left, right))
        pairs.append(pair)
    report = {"schema": "PGM_REGRESSION7_FIXED_WORK_ANALYSIS_1", "diagnostic_only": True,
              "expected_cells": config["expected_cells"], "observed_cells": len(rows),
              "captured_cells": sum(r["status"] == "CAPTURED" for r in rows.values()),
              "pairs": pairs, "historical_integration_status": "HOLD_UNCHANGED",
              "performance_claim": False,
              "charged_s": sum(r["wall_s"] for r in timed.inherited.checks.receipts(ledger))}
    output = args.output_dir or args.run_dir
    output.mkdir(parents=True, exist_ok=True)
    target = output / "ANALYSIS.json"
    if target.exists():
        if json.loads(target.read_text()) != report:
            raise RuntimeError("existing fixed-work analysis differs; use a new output directory")
    else:
        atomic_json(target, report)
    print(json.dumps({"fixed_work_pairs": len(pairs), "statuses": [p["status"] for p in pairs]}), flush=True)
    return 0 if all(p["status"] == "IDENTICAL" for p in pairs) else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "run", "analyze"))
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--timed-run-dir", type=Path)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args(argv)
    args.run_dir = args.run_dir.resolve()
    if args.timed_run_dir:
        args.timed_run_dir = args.timed_run_dir.resolve()
    with common.exclusive_run(args.run_dir):
        return globals()[args.action](args)


if __name__ == "__main__":
    raise SystemExit(main())
