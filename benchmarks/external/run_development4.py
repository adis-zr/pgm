#!/usr/bin/env python3
"""Run only the 26 prospectively declared external development probes.

Reuse a qualified primary setup, but write a distinct development freeze,
receipt ledger and cell folders. This never emits a primary release verdict.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path

if __package__:
    from . import run_performance4 as run
    from . import analyze_performance4 as analyze
else:
    import run_performance4 as run
    import analyze_performance4 as analyze

PLAN = run.REPO / "documentation/performance/round4/DEVELOPMENT_PLAN.json"


def scheduled_cells(plan):
    probes = plan["external_probes"]
    cells = []; index = 0
    for cohort in ("bn13", "routing"):
        declaration = probes[cohort]; before = len(cells)
        for policy in declaration["policies"]:
            pair = ["BASE_" + policy.upper(), "PGM_" + policy.upper()]
            for task in declaration["tasks"]:
                for repeat in declaration["replicates"]:
                    order = pair if (index + repeat) % 2 else list(reversed(pair))
                    cells.extend(dict(task=task, arm=arm, replicate=repeat, cohort=cohort) for arm in order)
                index += 1
        if len(cells) - before != declaration["cells"] or declaration["arms"] != ["baseline", "candidate"]:
            raise ValueError("Development cohort disagrees with its declaration")
    if (len(cells) != probes["total_cells"] or probes["total_cells"] != 26
            or len({(row["task"], row["arm"], row["replicate"]) for row in cells}) != 26):
        raise ValueError("Development schedule disagrees with the frozen 26-cell declaration")
    return cells


def freeze(args):
    path = args.run_dir / "DEVELOPMENT_FREEZE.json"
    if path.exists():
        raise RuntimeError("Development freeze exists; it is immutable")
    if (args.run_dir / "FREEZE.json").exists() or args.run_dir == args.setup_dir:
        raise RuntimeError("Development outputs must be separate from primary setup/scoring")
    plan = json.loads(PLAN.read_text()); config = run.frozen_config(args.setup_dir)
    cells = scheduled_cells(plan)
    tasks = {task["name"]: task for task in config["tasks"]}
    if any(row["task"] not in tasks for row in cells):
        raise RuntimeError("Declared task is absent from the committed external inputs")
    probe = plan["external_probes"]["contract"]
    if (plan["baseline_commit"] != run.BASELINE_COMMIT or probe["outer_seconds"] != 20 or probe["pgm_seconds"] != 19.5
            or probe["memory_mib"] != 3072 or probe["epsilon"] != "1/200" or probe["delta"] != "1/1000000"):
        raise RuntimeError("Development declaration differs from the common contract")
    config.update(schema="PGM_EXTERNAL_DEVELOPMENT_4", expected_cells=26, cells=cells,
                  development_plan_path=str(PLAN), development_plan_sha256=run.sha(PLAN),
                  development_plan=plan, primary_setup=str(args.setup_dir),
                  development_charge_before_s=args.charged_before,
                  development_ceiling_s=config["protocol"]["budget"]["development_ceiling_seconds"],
                  interpretation="Exposed development diagnosis only; not the full primary experiment or release gate")
    run.archive_native_artifacts(config, args.run_dir)
    verify(config)
    run.atomic_json(path, config)


def verify(config):
    run.verify_identity(config)
    if run.sha(config["development_plan_path"]) != config["development_plan_sha256"]:
        raise RuntimeError("Development declaration changed")


def execute(args):
    config = json.loads((args.run_dir / "DEVELOPMENT_FREEZE.json").read_text())
    verify(config)
    tasks = {task["name"]: task for task in config["tasks"]}
    ledger = args.run_dir / "DEVELOPMENT_RECEIPTS.jsonl"
    rows = []
    for cell in config["cells"]:
        task = tasks[cell["task"]]; arm = cell["arm"]; repeat = cell["replicate"]
        folder = args.run_dir / "runs" / run.job_name(task, arm, repeat)
        if (folder / "launch.json").exists():
            receipt = run.terminal_receipt(ledger, folder.name)
            if not (folder / "cell.json").is_file():
                raise RuntimeError("Launched development cell needs explicit reconciliation; never rerun")
            row = json.loads((folder / "cell.json").read_text())
            if row.get("receipt_jid") != receipt["jid"] or row.get("identity_ok") is not True:
                raise RuntimeError("Invalid development resume record")
            rows.append(row); continue
        spent = config["development_charge_before_s"] + sum(row["wall_s"] for row in run.checks.receipts(ledger))
        if spent + 20 > config["development_ceiling_s"]:
            raise RuntimeError("Development ceiling cannot admit another whole cell")
        verify(config)
        if any(run.sha(task[key]) != task[key + "_sha256"] for key in ("model", "evidence")):
            raise RuntimeError("Development input changed")
        folder.mkdir(parents=True, exist_ok=True)
        run.supervised(config, task, arm, repeat, folder, ledger, "performance_round4_development")
        receipt = run.terminal_receipt(ledger, folder.name)
        identity_ok = True
        try:
            verify(config)
            if any(run.sha(task[key]) != task[key + "_sha256"] for key in ("model", "evidence")):
                raise RuntimeError("Development input changed during cell")
        except Exception:
            identity_ok = False
        row = run.read_cell(config, task, arm, repeat, folder, receipt, identity_ok)
        run.atomic_json(folder / "cell.json", row); rows.append(row)
        print(json.dumps(dict(task=task["name"], arm=arm, replicate=repeat,
                              complete=row["complete_within_contract"], wall_s=row["wall_s"], identity_ok=identity_ok)), flush=True)
        if not identity_ok:
            raise RuntimeError("Identity failure retained; development stopped")
    pairs = {}
    probes = config["development_plan"]["external_probes"]
    for cohort in ("bn13", "routing"):
        declaration = probes[cohort]
        for policy in declaration["policies"]:
            pairs[cohort + "_" + policy] = analyze.compare_pair(rows, declaration["tasks"], declaration["replicates"],
                "PGM_" + policy.upper(), "BASE_" + policy.upper())
    run.atomic_json(args.run_dir / "DEVELOPMENT_SUMMARY.json", dict(schema="PGM_DEVELOPMENT_SUMMARY_4",
        interpretation=config["interpretation"], freeze_sha256=run.sha(args.run_dir / "DEVELOPMENT_FREEZE.json"),
        recorded_cells=len(rows), expected_cells=26, pairs=pairs,
        charged_s=sum(record["wall_s"] for record in run.checks.receipts(ledger)),
        cells=rows))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "run"))
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--setup-dir", type=Path, required=True)
    parser.add_argument("--charged-before", type=float, default=0, help="Already charged development seconds, bound at freeze")
    args = parser.parse_args(argv)
    args.run_dir = args.run_dir.resolve(); args.setup_dir = args.setup_dir.resolve()
    if not 0 <= args.charged_before <= 1200:
        parser.error("Invalid prior development charge")
    with run.exclusive_run(args.run_dir):
        (freeze if args.action == "freeze" else execute)(args)


if __name__ == "__main__":
    main()
