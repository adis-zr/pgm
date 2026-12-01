#!/usr/bin/env python3
"""Inspect authenticated inversion counts without running or importing a solver."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


COUNTER = "certificate_coordinate_inversions"
SOURCE = "src/pgm/algorithms/block/integrated.py"
ARM_ROOTS = {"PGM_AUTOMATIC": "candidate", "HELD_AUTOMATIC": "held",
             "MAIN_AUTOMATIC": "baseline"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def natural(value):
    return type(value) is int and value >= 0


def counter_records(value, path="$", issues=None):
    """Walk retained primary mechanisms too, e.g. after conditional fallback."""
    if issues is None:
        issues = []
    if isinstance(value, dict):
        if COUNTER in value:
            counts = value[COUNTER]
            row = {"path": path + "." + COUNTER, "raw": counts}
            if (not isinstance(counts, dict)
                    or not natural(counts.get("evaluated"))
                    or not natural(counts.get("skipped_already_published"))):
                row["counter_status"] = "INVALID"
                issues.append(row["path"] + ": invalid nonnegative integer counts")
            else:
                evaluated = counts["evaluated"]
                skipped = counts["skipped_already_published"]
                total = evaluated + skipped
                row.update(counter_status="VALID", evaluated=evaluated,
                           skipped_already_published=skipped, total_without_retirement=total,
                           skipped_fraction=(skipped / total if total else None),
                           fraction_status="DEFINED" if total else "NO_INVERSIONS")
                original_kq, checks = value.get("Kq"), value.get("cert_evals")
                row["original_Kq"] = original_kq
                row["cert_evals"] = checks
                if original_kq is None or checks is None:
                    row["conservation"] = "BINDING_MISSING"
                elif not natural(original_kq) or not natural(checks):
                    row["conservation"] = "INVALID_BINDING"
                    issues.append(row["path"] + ": invalid Kq/check count")
                else:
                    expected = original_kq * checks
                    row["expected_from_original_Kq_times_checks"] = expected
                    row["conservation"] = "PASS" if total == expected else "FAIL"
                    if total != expected:
                        issues.append(row["path"] + ": count conservation failed")
                    checkpoints = value.get("anytime_return", {}).get("completed_checkpoint_count")
                    if checkpoints is not None:
                        row["completed_checkpoint_count"] = checkpoints
                        row["checkpoint_count_agrees"] = natural(checkpoints) and checkpoints == checks
                        if not row["checkpoint_count_agrees"]:
                            issues.append(row["path"] + ": checkpoint count disagrees with cert_evals")
            yield row
        for key, child in value.items():
            if key != COUNTER:
                yield from counter_records(child, path + "." + key, issues)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from counter_records(child, f"{path}[{index}]", issues)


def inspect_run(root):
    freeze_path = root / "FREEZE.json"
    if not freeze_path.is_file():
        return {"root": str(root), "status": "NOT_FROZEN", "cells": [], "issues": []}
    freeze_bytes = freeze_path.read_bytes()
    freeze = json.loads(freeze_bytes)
    jobs_bytes = (root / "JOBS.json").read_bytes()
    jobs = json.loads(jobs_bytes)["jobs"]
    issues = []
    if freeze.get("jobs_sha256") != digest(jobs_bytes):
        issues.append("JOBS.json does not match frozen hash")
    source_bindings = {}
    for arm, key in ARM_ROOTS.items():
        source = freeze.get("roots", {}).get(key)
        if source is not None:
            source_bindings[arm] = dict(root_key=key, commit=source.get("commit"),
                                       integrated_source_sha256=source.get("sources", {}).get(SOURCE))
    cells, pending = [], []
    for job in jobs:
        folder = root / "runs" / job["job"]
        cell_path = folder / "cell.json"
        if not cell_path.is_file():
            pending.append(job["job"])
            continue
        cell_bytes = cell_path.read_bytes()
        try:
            cell = json.loads(cell_bytes)
        except json.JSONDecodeError:
            pending.append(job["job"])
            continue
        row = {"job": job["job"], "task": job["task"], "cohort": job.get("cohort"),
               "panel": cell.get("panel"), "replicate": job.get("replicate"), "arm": job["arm"],
               "cell_sha256": digest(cell_bytes), "records": [], "issues": [],
               "source": source_bindings.get(job["arm"]),
               "cell_identity_ok": cell.get("identity_ok"),
               "cell_contract_valid": cell.get("contract_valid")}
        if cell.get("job") != job["job"] or not cell.get("receipt_jid"):
            row["issues"].append("completed cell does not bind its job/receipt")
        if job["arm"] in ARM_ROOTS and not row["source"]:
            row["issues"].append("PGM arm lacks frozen source binding")
        expected = cell.get("artifact_sha256", {}).get("result.json")
        if expected is None:
            row["counter_status"] = ("COMPARATOR_NO_PGM_MECHANISM" if job["arm"] not in ARM_ROOTS
                                      else "NO_RAW_RESULT")
        else:
            raw_path = folder / "result.json"
            if not raw_path.is_file():
                row["counter_status"] = "INVALID_ARTIFACT"
                row["issues"].append("bound result.json is missing")
            else:
                raw_bytes = raw_path.read_bytes()
                row["raw_result_sha256"] = digest(raw_bytes)
                row["raw_result_expected_sha256"] = expected
                row["raw_result_hash_verified"] = row["raw_result_sha256"] == expected
                if not row["raw_result_hash_verified"]:
                    row["counter_status"] = "INVALID_ARTIFACT"
                    row["issues"].append("result.json hash mismatch")
                else:
                    raw = json.loads(raw_bytes)
                    row["records"] = list(counter_records(raw, issues=row["issues"]))
                    row["counter_status"] = "REPORTED" if row["records"] else "COUNTERS_MISSING"
                    row["block_attempts"] = [
                        {key: attempt.get(key) for key in ("outcome", "accepted", "published")}
                        for attempt in raw.get("attempts", []) if attempt.get("backend") == "block"]
        if row["issues"]:
            issues.extend(job["job"] + ": " + issue for issue in row["issues"])
        cells.append(row)
    return {"root": str(root), "status": "COMPLETE" if not pending else "INCOMPLETE",
            "validity": "FAIL" if issues else "PASS", "freeze_sha256": digest(freeze_bytes),
            "jobs_sha256": digest(jobs_bytes), "frozen_schema": freeze.get("schema"),
            "frozen_sources": source_bindings, "expected_cells": len(jobs),
            "completed_cells": len(cells), "pending_jobs": pending,
            "cell_status_counts": dict(Counter(row["counter_status"] for row in cells)),
            "cells": cells, "issues": issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", action="append", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    for root in args.run_dir:
        if output == root.resolve() or root.resolve() in output.parents:
            parser.error("output must be outside each frozen run")
    report = {"schema": "pgm.certificate-inversion-evidence/1",
              "meaning": "Avoided coordinate inversions only; no saved-seconds or inference-speed claim.",
              "missing_rule": "Absent counters or Kq/check bindings are reported, never imputed as zero.",
              "runs": [inspect_run(root) for root in args.run_dir]}
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    for run in report["runs"]:
        print(json.dumps({key: run[key] for key in (
            "root", "status", "validity", "expected_cells", "completed_cells", "cell_status_counts")
            if key in run}, sort_keys=True))
    return int(any(run.get("validity") == "FAIL" for run in report["runs"]))


if __name__ == "__main__":
    raise SystemExit(main())
