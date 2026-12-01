#!/usr/bin/env python3
"""Read completed evidence; never invoke inference or change a frozen run.

This supplements the frozen analyzer with named historical failure diagnostics.
Coordinate preservation is descriptive and does not establish noninferiority.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


CASES = (
    ("all_marginal", "ObjectDetection_24"),
    ("query", "Pedigree_13--single2"),
    ("query", "1jer--all8"),
    ("all_marginal", "BN_13"),
    ("all_marginal", "BN_15"),
    ("all_marginal", "ObjectDetection_43"),
)
ARMS = ("MAIN_AUTOMATIC", "HELD_AUTOMATIC", "PGM_AUTOMATIC")
HISTORICAL_PAIRS_SHA256 = "d70ef84b625614e254629713a1b92dc13754ccef30d84f4b6a6a99cb09bee6ef"


def coordinates(values):
    return sorted(values, key=lambda value: tuple(map(int, value.split(":"))))


def fields(value, keys):
    return {key: value[key] for key in keys if key in value}


def forecast(value):
    if not isinstance(value, dict):
        return value
    result = fields(value, ("sum_product", "full_sum_product", "selected_reverse_volume",
                            "native_bytes_estimate", "query_variables", "query_discount_refusal"))
    result["order_length"] = len(value.get("order", []))
    return result


def attempt_diagnostic(attempt):
    result = fields(attempt, ("backend", "outcome", "accepted", "published", "guarantee",
                              "allowance_s", "wall_s", "worker_wall_s", "worker_timings",
                              "hard_deadline_respected", "return_reserve_s",
                              "work_deadline_s", "return_deadline_s", "staged_candidate_rejected"))
    mechanism = attempt.get("mechanism", {})
    result["mechanism"] = fields(mechanism, (
        "route", "inference_kind", "published", "draws", "cert_evals", "cert_s",
        "dense_blocks", "shared_blocks", "response_representation", "computation_plan_count"))
    anytime = mechanism.get("anytime_return", {})
    result["anytime_return"] = fields(anytime, (
        "completed_checkpoint_count", "completed_draws", "last_checked_draws",
        "retained_checkpoint_count", "retained_checkpoint_coordinates_sha256",
        "reserved_return_s", "stop_reason", "redundant_final_check_skipped"))
    conditional = mechanism.get("conditional_bounds")
    if isinstance(conditional, dict):
        result["conditional_bounds"] = fields(conditional, (
            "status", "primary_outcome", "primary_refusal", "primary_published",
            "allowance_s", "wall_s", "produced_coordinates", "positive_mass_witness", "refusal"))
        result["conditional_bounds"]["stats"] = fields(conditional.get("stats", {}), (
            "completed_passes", "rational_operations", "initial_variables",
            "positive_cartesian_witness", "ledger_identity"))
    native = mechanism.get("stats", {}).get("native_exact")
    if isinstance(native, dict):
        result["native_exact"] = fields(native, (
            "selected", "executor_started", "identity_admitted", "query_variables"))
        result["native_exact"]["physical_forecast"] = forecast(native.get("physical_forecast"))
        scout = native.get("scout", {})
        result["native_exact"]["scout"] = fields(scout, (
            "status", "kind", "reason", "actual_s", "requested"))
        result["native_exact"]["scout"]["physical_forecast"] = forecast(scout.get("physical_forecast"))
    result["cleanup_unresolved"] = attempt.get("cleanup_final", {}).get("unresolved", [])
    return result


def read_completed(root, job):
    folder = root / "runs" / job
    cell_path = folder / "cell.json"
    if not cell_path.is_file():
        return None
    try:
        cell = json.loads(cell_path.read_text())
    except json.JSONDecodeError:
        return None  # The writer may be completing this artifact now.
    if cell.get("job") != job or not cell.get("receipt_jid"):
        raise ValueError(f"unbound completed cell: {cell_path}")
    result = fields(cell, ("job", "seed", "published", "K", "solver_outcome",
                           "complete_within_contract", "contract_valid", "framework_valid",
                           "identity_ok", "output_valid", "wall_s", "solver_wall_s",
                           "validation_faults", "contract_faults", "framework_faults"))
    result["coordinates"] = coordinates(cell.get("published_rows", {}))
    raw_path = folder / "result.json"
    expected_hash = cell.get("artifact_sha256", {}).get("result.json")
    if expected_hash:
        raw_bytes = raw_path.read_bytes()
        if hashlib.sha256(raw_bytes).hexdigest() != expected_hash:
            raise ValueError(f"result artifact changed: {raw_path}")
        raw = json.loads(raw_bytes)
        result["public"] = fields(raw, (
            "outcome", "published", "backend", "last_attempted_backend", "publication_sources",
            "hard_deadline_respected", "api_hard_deadline_respected", "requested_budget_s",
            "wall_s", "api_wall_s", "phase_timings", "return_boundaries"))
        result["attempts"] = [attempt_diagnostic(a) for a in raw.get("attempts", [])]
    diagnostic = cell.get("return_diagnostic", {})
    result["publication_diagnostic"] = fields(diagnostic, (
        "max_accepted_attempt_published", "delivered_coordinates", "below_accepted_attempt_max",
        "maximum_count_deficit", "count_deficit_is_not_unique_coordinate_loss", "suppression_signals"))
    return result


def review(root, historical_root):
    pairs_path = historical_root / "PAIRS.json"
    pair_bytes = pairs_path.read_bytes()
    if hashlib.sha256(pair_bytes).hexdigest() != HISTORICAL_PAIRS_SHA256:
        raise ValueError("unexpected historical PAIRS.json identity")
    historic_pairs = json.loads(pair_bytes)
    jobs = json.loads((root / "JOBS.json").read_text())["jobs"]
    declared = {j["job"]: j for j in jobs}
    cases = []
    for cohort, task in CASES:
        history = {r["replicate"]: r for r in historic_pairs[cohort] if r["task"] == task}
        historical_union = set().union(*(set(r["coordinate_losses"]) for r in history.values()))
        entry = {"cohort": cohort, "task": task, "historical_loss_union": coordinates(historical_union),
                 "repeats": []}
        for repeat in (1, 2):
            pair_id = f"{cohort}--{task}--r{repeat}"
            row = {"pair_id": pair_id, "historical": fields(history[repeat], (
                "seed", "coordinate_losses", "variable_losses", "coordinate_gains", "variable_gains")),
                   "arms": {}, "comparisons": {}}
            for arm in ARMS:
                job = f"{cohort}--{task}__{arm}__r{repeat}"
                if job not in declared:
                    raise ValueError(f"required historical task absent from freeze: {job}")
                observed = read_completed(root, job)
                if observed is not None:
                    observed["same_historical_seed"] = observed["seed"] == history[repeat]["seed"]
                    seen = set(observed["coordinates"])
                    observed["historical_loss_union_missing"] = coordinates(historical_union - seen)
                    row["arms"][arm] = observed
            row["pgm_group_complete"] = len(row["arms"]) == len(ARMS)
            candidate = row["arms"].get("PGM_AUTOMATIC")
            if candidate is not None:
                candidate_coords = set(candidate["coordinates"])
                for reference in ARMS[:2]:
                    baseline = row["arms"].get(reference)
                    if baseline is not None:
                        baseline_coords = set(baseline["coordinates"])
                        row["comparisons"][reference] = {
                            "coordinate_losses": coordinates(baseline_coords - candidate_coords),
                            "coordinate_gains": coordinates(candidate_coords - baseline_coords),
                            "same_seed": baseline["seed"] == candidate["seed"],
                        }
            entry["repeats"].append(row)
        entry["both_pgm_repeats_complete"] = all(r["pgm_group_complete"] for r in entry["repeats"])
        cases.append(entry)
    return {"schema": "pgm.historical-evidence-watch/1", "fresh_root": str(root),
            "historical_root": str(historical_root), "historical_pairs_sha256": HISTORICAL_PAIRS_SHA256,
            "note": "Read-only per-repeat diagnostics. No aggregate inference before both repeats; not the frozen analyzer.",
            "cases": cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--historical-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = review(args.root, args.historical_root)
    # Output goes outside the frozen evidence/candidate directories.
    output = args.output.resolve()
    if output == args.root.resolve() or args.root.resolve() in output.parents:
        parser.error("--output must be outside the frozen run")
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    for entry in result["cases"]:
        for row in entry["repeats"]:
            if not row["arms"]:
                continue
            counts = {arm: value["published"] for arm, value in row["arms"].items()}
            losses = {arm: len(value["coordinate_losses"]) for arm, value in row["comparisons"].items()}
            print(json.dumps({"pair_id": row["pair_id"], "published": counts,
                              "candidate_losses": losses, "group_complete": row["pgm_group_complete"],
                              "both_repeats_complete": entry["both_pgm_repeats_complete"]}, sort_keys=True))


if __name__ == "__main__":
    main()
