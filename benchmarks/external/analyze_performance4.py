#!/usr/bin/env python3
"""Recompute the untuned-runtime campaign from raw artifacts and terminal receipts.

The existing result readers remain the independent publication boundary. Historical
Mac coverage is reported separately from the controlled same-host comparison. BP
is a point-only diagnostic; missing/timeout cells never become latency denominators.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction as F
import json
import math
from pathlib import Path
import statistics

if __package__:
    from . import run_suite as h
    from .benchmark_validity import censored_comparator, censored_fields, check_public_output
else:
    import run_suite as h
    from benchmark_validity import censored_comparator, censored_fields, check_public_output

ALLOWANCE = F(5, 10_000_000_000)
PUBLIC_ARMS = ("BASE_ACCEPTED", "PGM_ACCEPTED", "BASE_EXPERIMENTAL", "BASE_AUTOMATIC", "PGM_AUTOMATIC")
PAIRS = {
    "accepted_preservation": ("PGM_ACCEPTED", "BASE_ACCEPTED"),
    "automatic_vs_automatic": ("PGM_AUTOMATIC", "BASE_AUTOMATIC"),
    "automatic_vs_experimental": ("PGM_AUTOMATIC", "BASE_EXPERIMENTAL"),
    "automatic_vs_accepted": ("PGM_AUTOMATIC", "BASE_ACCEPTED"),
    "accepted_vs_jt": ("PGM_ACCEPTED", "LIBDAI_JT"),
    "automatic_vs_jt": ("PGM_AUTOMATIC", "LIBDAI_JT"),
    "accepted_vs_bp_points": ("PGM_ACCEPTED", "LIBDAI_BP"),
    "automatic_vs_bp_points": ("PGM_AUTOMATIC", "LIBDAI_BP"),
}


def median(values):
    return statistics.median(values) if values else None


def complete_sets(rows, tasks, arms, replicates):
    bykey = {(r["task"], r["arm"], r["replicate"]): r for r in rows}
    return {arm: sorted(name for name in tasks if all(
        bykey.get((name, arm, rep), {}).get("complete_within_contract") is True
        for rep in replicates)) for arm in arms}


def compare_pair(rows, tasks, replicates, candidate, comparator):
    """Only both-repeat mutual completions receive wall or RSS ratios."""
    bykey = {(r["task"], r["arm"], r["replicate"]): r for r in rows}
    sets = complete_sets(rows, tasks, [candidate, comparator], replicates)
    a, b = set(sets[candidate]), set(sets[comparator])
    pairs = []
    for name in sorted(a & b):
        aa = [bykey[name, candidate, r] for r in replicates]
        bb = [bykey[name, comparator, r] for r in replicates]
        aw = [r["wall_s"] for r in aa]; bw = [r["wall_s"] for r in bb]
        ratios = [x / y for x, y in zip(aw, bw)]
        differences = [x - y for x, y in zip(aw, bw)]
        pairs.append(dict(task=name, candidate_walls=aw, comparator_walls=bw,
                          ratios_per_repeat=ratios, differences_s=differences,
                          ratio_of_medians=median(aw) / median(bw),
                          speedup_of_medians=median(bw) / median(aw),
                          faster_every_repeat=all(x < 1 for x in ratios),
                          slower_every_repeat=all(x > 1 for x in ratios),
                          cost_flag=all(x > 1.25 for x in ratios) and all(x > 0.1 for x in differences),
                          candidate_peak_rss_bytes=[r.get("peak_rss_bytes") for r in aa],
                          comparator_peak_rss_bytes=[r.get("peak_rss_bytes") for r in bb]))
    return dict(candidate=candidate, comparator=comparator, mutual_both=sorted(a & b),
                candidate_only=sorted(a - b), comparator_only=sorted(b - a),
                neither=sorted(set(tasks) - a - b), per_task=pairs,
                median_wall_ratio=median([p["ratio_of_medians"] for p in pairs]),
                faster_every_repeat=sum(p["faster_every_repeat"] for p in pairs),
                slower_every_repeat=sum(p["slower_every_repeat"] for p in pairs),
                cost_flags=[p["task"] for p in pairs if p["cost_flag"]],
                interpretation=("Point-only BP comparison; this is not equal-guarantee inference."
                                if comparator == "LIBDAI_BP" else "End-to-end ratio on both-repeat mutual completions only."))


def preservation_decisions(sets, missing=()):
    out = {}
    comparisons = {
        "accepted": ("PGM_ACCEPTED", ["BASE_ACCEPTED"]),
        "automatic": ("PGM_AUTOMATIC", ["BASE_ACCEPTED", "BASE_AUTOMATIC" if "BASE_AUTOMATIC" in sets else "BASE_EXPERIMENTAL"]),
    }
    for policy, (candidate, baselines) in comparisons.items():
        if candidate not in sets or any(base not in sets for base in baselines): continue
        baseline_set = set().union(*(set(sets[base]) for base in baselines))
        candidate_set = set(sets[candidate]); losses = sorted(baseline_set - candidate_set)
        out[policy] = dict(decision="INCOMPLETE" if missing else "FAIL" if losses else "PASS",
                           baseline_count=len(baseline_set), candidate_count=len(candidate_set),
                           baseline_arms=baselines, losses=losses, gains=sorted(candidate_set - baseline_set))
    return out


def interval_conflicts(published):
    grouped = defaultdict(list)
    for (task, arm, rep), rows in published.items():
        for coordinate, row in rows.items():
            grouped[task, coordinate].append(dict(arm=arm, replicate=rep,
                lo=row["lo"], hi=row["hi"], label=row["label"]))
    deterministic, pac = [], []
    for (task, coordinate), entries in sorted(grouped.items()):
        det = [e for e in entries if not e["label"].startswith("PAC")]
        if det and max(F(e["lo"]) for e in det) > min(F(e["hi"]) for e in det):
            deterministic.append(dict(task=task, coordinate=coordinate, entries=det))
        if any(e["label"].startswith("PAC") for e in entries) and max(F(e["lo"]) for e in entries) > min(F(e["hi"]) for e in entries):
            pac.append(dict(task=task, coordinate=coordinate, entries=entries))
    return deterministic, pac


def _source_path(frozen, original, relative=None):
    """Resolve recorded source locations under this checkout without rewriting evidence.

    Relative paths must stay inside the restored repository. Original absolute
    paths remain a fallback when no restored counterpart exists. Callers retain
    the frozen SHA256 checks; resolving a filename never authenticates its bytes.
    """
    original = Path(original)
    if relative is None and not original.is_absolute():
        relative = original
    if relative is None:
        old_root = (frozen.get("roots", {}).get("candidate", {}) or {}).get("path")
        if old_root:
            try:
                relative = original.relative_to(Path(old_root))
            except ValueError:
                pass
    if relative is None:
        return original
    relative = Path(relative)
    restored_root = h.REPO.resolve()
    relocated = (restored_root / relative).resolve()
    if relative.is_absolute() or not relocated.is_relative_to(restored_root):
        raise ValueError("Frozen source path escapes the restored repository")
    return relocated if relocated.is_file() or not original.is_file() else original


def _relocate_task(task, frozen=None):
    task = dict(task)
    for key in ("model", "evidence"):
        task[key] = str(_source_path(frozen or {}, task[key], task.get(key + "_relative")))
    return task


def _historical(frozen, sets, issues):
    ref = frozen.get("historical_reference")
    if not ref:
        return dict(status="NOT_EVALUABLE", reason="No hash-bound historical reference in freeze")
    path = _source_path(frozen, ref["path"])
    if not path.is_file() or h.sha(path) != ref["sha256"]:
        issues.append("Historical reference missing or changed")
        return dict(status="INVALID_REFERENCE")
    old = json.loads(path.read_text())["complete_both"]
    result = dict(status="RECORDED_SEPARATELY", source_sha256=ref["sha256"],
                  interpretation="Historical completion targets on another host; this is not the same-host regression gate.", policies={})
    policies = ("ACCEPTED", "AUTOMATIC") if ref.get("kind") == "prior_round2" else ("ACCEPTED", "EXPERIMENTAL")
    if ref.get("kind") == "prior_round2":
        result["interpretation"] = "Historical round-2 completion targets; separate from current same-host comparisons and never a timing denominator."
    for policy in policies:
        prior = set(old["PGM_" + policy]); current = set(sets.get("PGM_ACCEPTED" if policy == "ACCEPTED" else "PGM_AUTOMATIC", []))
        baseline = set(sets.get("BASE_" + policy, []))
        result["policies"][policy.lower()] = dict(previous_count=len(prior), previous=sorted(prior),
            retained=sorted(prior & current), lost=sorted(prior - current),
            baseline_retained=sorted(prior & baseline), baseline_lost=sorted(prior - baseline),
            gained=sorted(current - prior))
    return result


def previous_candidate_target(frozen, sets, missing, issues):
    """Bind the prior completion set to its freeze and model bytes."""
    round3 = (frozen.get("protocol") or {}).get("schema") in {"PGM_UNTUNED_PERFORMANCE_PLAN_3", "PGM_UNTUNED_PERFORMANCE_PLAN_4"}
    expected_count = 52 if round3 else 50
    reference = frozen.get("previous_candidate_reference")
    if not reference:
        issues.append("Missing previous-candidate preservation reference")
        return dict(decision="FAIL", reason="missing hash-bound reference")
    try:
        analysis_path = _source_path(frozen, reference["analysis_path"])
        freeze_path = _source_path(frozen, reference["freeze_path"])
        if h.sha(analysis_path) != reference["analysis_sha256"] or h.sha(freeze_path) != reference["freeze_sha256"]:
            raise ValueError("reference file hash mismatch")
        analysis = json.loads(analysis_path.read_text()); old_freeze = json.loads(freeze_path.read_text())
        if analysis["freeze_sha256"] != reference["freeze_sha256"]:
            raise ValueError("analysis does not bind to its freeze")
        if old_freeze["roots"]["candidate"]["commit"] != reference["engine_commit"]:
            raise ValueError("previous candidate commit mismatch")
        old_tasks = {t["name"]: t for t in old_freeze["tasks"]}
        current_tasks = {t["name"]: t for t in frozen["tasks"]}
        if len(old_tasks) != len(old_freeze["tasks"]) or len(current_tasks) != len(frozen["tasks"]):
            raise ValueError("duplicate task identity")
        if set(old_tasks) != set(current_tasks):
            raise ValueError("external panel differs from previous candidate")
        for name, task in old_tasks.items():
            if any(task[k] != current_tasks[name][k] for k in ("model_sha256", "evidence_sha256")):
                raise ValueError("task input hash mismatch: " + name)
        names = analysis["complete_both"][reference["arm"]]
        if len(names) != expected_count or len(set(names)) != expected_count or not set(names) <= set(old_tasks):
            raise ValueError("previous candidate must bind exactly %d known completions" % expected_count)
        if analysis.get("completeness") != "PASS" or analysis.get("recorded_cells") != 732:
            raise ValueError("previous candidate evidence is not the complete 732-cell round")
        if round3 and analysis.get("validity") != "PASS":
            raise ValueError("round-2 coverage reference did not pass validity")
        current = set(sets.get("PGM_AUTOMATIC", [])); prior = set(names)
        lost = sorted(prior - current)
        return dict(decision="INCOMPLETE" if missing else "FAIL" if lost else "PASS", previous_count=expected_count,
                    previous=sorted(prior), retained=sorted(prior & current), lost=lost, gained=sorted(current - prior),
                    source_engine_commit=reference["engine_commit"], source_analysis_sha256=reference["analysis_sha256"],
                    source_freeze_sha256=reference["freeze_sha256"],
                    interpretation=("Known round-2 completion target; historical coverage only." if round3 else "Known first-round completion target; the original round's validity verdict is unchanged."))
    except (OSError, KeyError, TypeError, ValueError) as error:
        issues.append("Previous-candidate preservation reference invalid: " + str(error))
        return dict(decision="FAIL", reason=str(error))


def partial_coordinate_changes(rows, published, tasks, replicates, *, round3=False):
    """Report delivered coordinates on non-mutual-completion cells separately."""
    bykey = {(r["task"], r["arm"], r["replicate"]): r for r in rows}
    out = {}
    for name in ("accepted_preservation", "automatic_vs_automatic" if round3 else "automatic_vs_experimental", "automatic_vs_accepted"):
        candidate, comparator = PAIRS[name]; comparisons = []
        for task in sorted(tasks):
            for replicate in replicates:
                ak, bk = (task, candidate, replicate), (task, comparator, replicate)
                if ak not in bykey or bk not in bykey: continue
                if bykey[ak].get("complete_within_contract") and bykey[bk].get("complete_within_contract"): continue
                aa, bb = published.get(ak, {}), published.get(bk, {})
                shared = set(aa) & set(bb)
                narrower = wider = labels_changed = 0
                for coordinate in shared:
                    width_a = F(aa[coordinate]["hi"]) - F(aa[coordinate]["lo"])
                    width_b = F(bb[coordinate]["hi"]) - F(bb[coordinate]["lo"])
                    narrower += width_a < width_b; wider += width_a > width_b
                    labels_changed += aa[coordinate]["label"] != bb[coordinate]["label"]
                comparisons.append(dict(task=task, replicate=replicate, candidate_published=len(aa), comparator_published=len(bb),
                    shared=len(shared), gained=len(set(aa) - set(bb)), lost=len(set(bb) - set(aa)),
                    narrower=narrower, wider=wider, guarantee_labels_changed=labels_changed))
        out[name] = dict(candidate=candidate, comparator=comparator, cells=len(comparisons),
                        gained_coordinate_instances=sum(r["gained"] for r in comparisons),
                        lost_coordinate_instances=sum(r["lost"] for r in comparisons), per_cell=comparisons,
                        interpretation="Validated coordinates delivered within the outer contract on cells where at least one arm is incomplete. Separate diagnostic, not a completion or release gate.")
    return out


def confirmed_partial_losses(rows, delivered, tasks, replicates, missing=()):
    """The same original coordinate must be lost in every paired incomplete repeat."""
    bykey = {(row["task"], row["arm"], row["replicate"]): row for row in rows}
    pairs = {}
    for name in ("accepted_preservation", "automatic_vs_automatic"):
        candidate, baseline = PAIRS[name]
        losses = []; per_repeat = []
        for task in sorted(tasks):
            eligible = []
            lost_sets = []
            for repeat in replicates:
                ak, bk = (task, candidate, repeat), (task, baseline, repeat)
                if ak not in bykey or bk not in bykey:
                    continue
                lost = set(delivered.get(bk, {})) - set(delivered.get(ak, {}))
                mutual_incomplete = not bykey[ak].get("complete_within_contract") and not bykey[bk].get("complete_within_contract")
                if lost:
                    per_repeat.append(dict(task=task, replicate=repeat, coordinates=sorted(lost), mutual_incomplete=mutual_incomplete))
                if mutual_incomplete:
                    eligible.append(repeat); lost_sets.append(lost)
            confirmed = set.intersection(*lost_sets) if len(eligible) == len(replicates) and lost_sets else set()
            if confirmed:
                losses.append(dict(task=task, coordinates=sorted(confirmed), replicates=list(replicates)))
        pairs[name] = dict(candidate=candidate, comparator=baseline, confirmed_losses=losses,
                           all_per_replicate_losses=per_repeat,
                           decision="INCOMPLETE" if missing else "FAIL" if losses else "PASS")
    return dict(decision="INCOMPLETE" if missing else "FAIL" if any(p["confirmed_losses"] for p in pairs.values()) else "PASS",
                pairs=pairs,
                definition="A baseline original variable:state coordinate absent in candidate in both repeats, with both arms incomplete in each repeat. Every per-replicate loss is retained separately.")


def material_end_to_end_gains(pairs, tasks):
    result = {}
    for name in ("accepted_preservation", "automatic_vs_automatic"):
        pair = pairs.get(name, {})
        gains = []
        for row in pair.get("per_task", []):
            if (all(ratio <= 0.8 for ratio in row["ratios_per_repeat"])
                    and all(saved <= -0.1 for saved in row["differences_s"])):
                gains.append(dict(task=row["task"], family=tasks[row["task"]].get("family", "unknown"),
                                  ratios_per_repeat=row["ratios_per_repeat"],
                                  saved_seconds=[-value for value in row["differences_s"]]))
        result[name] = dict(count=len(gains), tasks=gains,
                            by_family=dict(sorted(Counter(row["family"] for row in gains).items())))
    return dict(decision="PASS" if any(pair["count"] for pair in result.values()) else "FAIL",
                pairs=result, unique_tasks=sorted({row["task"] for pair in result.values() for row in pair["tasks"]}),
                criterion="Same-policy candidate/base <=0.8 and >=0.1 seconds saved in both repeats of a full mutual completion.")


def selected_kernel_work(raw):
    """Selected component records only; discovery duplicates never count twice."""
    signature = []; kernels = []; issues = []
    counts = ("forward_rows", "reverse_rows", "multiplications", "additions")
    for index, attempt in enumerate(raw.get("attempts", [])):
        mechanism = attempt.get("mechanism") or {}
        signature.append(dict(attempt=index, backend=attempt.get("backend"), outcome=attempt.get("outcome"),
                              route=mechanism.get("route"), structural_route=attempt.get("structural_route")))
        components = (mechanism.get("stats") or {}).get("components", [])
        for component_index, component in enumerate(components):
            stats = component.get("stats") or {}
            identity = dict(attempt=index, component=component_index, route=component.get("route"))
            signature.append(dict(identity))
            if "kernel_s" not in stats:
                continue
            wall = stats["kernel_s"]
            counters = stats.get("counters") or {}
            if (type(wall) not in (int, float) or not math.isfinite(wall) or wall <= 0
                    or stats.get("kernel_status") != "OK" or not stats.get("semantic_plan_sha256")
                    or any(type(counters.get(name)) is not int or counters[name] < 0 for name in counts)):
                issues.append(dict(component=identity, reason="missing or invalid completed kernel time/plan/counts"))
                continue
            identity.update(semantic_plan_sha256=stats["semantic_plan_sha256"],
                            counters={name: counters[name] for name in counts})
            kernels.append(dict(identity=identity, seconds=wall))
    if not kernels:
        issues.append(dict(reason="no selected completed kernel record"))
    return dict(route_signature=signature, kernels=kernels, issues=issues,
                seconds=sum(record["seconds"] for record in kernels))


def kernel_mechanism(frozen, rows, raw_results):
    spec = frozen["protocol"]["mechanism"]
    cohort = spec["cohort"]
    bykey = {(row["task"], row["arm"], row["replicate"]): row for row in rows}
    result = {}
    for pair_name in (spec["primary_pair"], spec["secondary_pair"]):
        candidate, baseline = PAIRS[pair_name]
        comparisons = []; unmatched = []; medians = {}
        for repeat in frozen["replicates"]:
            ratios = []
            for task in cohort:
                ak, bk = (task, candidate, repeat), (task, baseline, repeat)
                reason = None; aa = bb = None
                if not all(bykey.get(key, {}).get("complete_within_contract") for key in (ak, bk)):
                    reason = "not a mutual full completion"
                elif ak not in raw_results or bk not in raw_results:
                    reason = "missing public result"
                else:
                    aa, bb = selected_kernel_work(raw_results[ak]), selected_kernel_work(raw_results[bk])
                    if aa["issues"] or bb["issues"]:
                        reason = "kernel record unavailable or incomplete"
                    elif aa["route_signature"] != bb["route_signature"]:
                        reason = "attempt/component route sequence differs"
                    elif [record["identity"] for record in aa["kernels"]] != [record["identity"] for record in bb["kernels"]]:
                        reason = "selected semantic plans or operation counts differ"
                if reason:
                    unmatched.append(dict(task=task, replicate=repeat, reason=reason, candidate=aa, baseline=bb))
                else:
                    ratio = aa["seconds"] / bb["seconds"]; ratios.append(ratio)
                    comparisons.append(dict(task=task, replicate=repeat, candidate_kernel_seconds=aa["seconds"],
                                            baseline_kernel_seconds=bb["seconds"], ratio=ratio,
                                            matched_kernels=len(aa["kernels"])))
            medians[str(repeat)] = median(ratios)
        comparable = not unmatched and len(comparisons) == len(cohort) * len(frozen["replicates"])
        verdict = ("INCONCLUSIVE" if not comparable else "SUPPORTED" if all(value <= 0.8 for value in medians.values()) else "NOT_SUPPORTED")
        result[pair_name] = dict(verdict=verdict, all_cohort_comparable=comparable,
                                median_kernel_ratio_by_repeat=medians, comparisons=comparisons, unmatched=unmatched)
    return dict(verdict=result[spec["primary_pair"]]["verdict"], primary_pair=spec["primary_pair"],
                cohort=cohort, pairs=result, criterion=spec["supported"])


def release_decision(result):
    """Repair eligibility is separate from historical coverage and JT research."""
    full = (result["completeness"] == "PASS" and result["expected_cells"] == 732
            and result["recorded_cells"] == 732 and result["terminal_receipts"] == 732)
    gates = dict(strict_validity=result["validity"], full_matrix="PASS" if full else "INCOMPLETE",
                 accepted_preservation=result["same_host_preservation"].get("accepted", {}).get("decision", "INCOMPLETE"),
                 automatic_union_preservation=result["same_host_preservation"].get("automatic", {}).get("decision", "INCOMPLETE"),
                 partial_coordinate_preservation=result["partial_preservation"]["decision"],
                 bn13_anytime_return=result["anytime_return"]["decision"])
    flags = {}
    for name in ("accepted_preservation", "automatic_vs_automatic"):
        pair = result["pairs"].get(name)
        flags[name] = None if pair is None else pair["cost_flags"]
        gates[name + "_cost"] = "INCOMPLETE" if not full or pair is None else "FAIL" if pair["cost_flags"] else "PASS"
    return dict(decision="ELIGIBLE" if all(value == "PASS" for value in gates.values()) else "HOLD", gates=gates,
                confirmed_cost_flags=flags,
                interpretation="Eligibility is for the round-4 repair. Historical52 restoration, prior HOLD and JT same-order research remain separate; no mandatory speed win or default promotion.")


def _cell_key(key):
    return "%s__%s__r%s" % key


def _source_attempt(raw, row, *, allow_inferred=True):
    """Resolve a row producer, never the final attempted backend."""
    attempts = raw.get("attempts") or []
    source = row.get("source")
    if source is not None:
        if not isinstance(source, dict) or type(source.get("attempt")) is not int:
            return None, "malformed row source"
        index = source["attempt"]
        if not 0 <= index < len(attempts):
            return None, "row source attempt outside inventory"
        backend = source.get("backend")
        if backend == "evidence":
            if row.get("guarantee") != "EXACT":
                return None, "evidence source is not EXACT"
        elif backend != attempts[index].get("backend"):
            return None, "row source backend differs from producing attempt"
        return dict(backend=backend, attempt=index, inferred=False), None
    if not allow_inferred:
        return None, "candidate row lacks an explicit producer"
    candidates = [(index, attempt) for index, attempt in enumerate(attempts)
                  if type(attempt.get("published")) is int and attempt["published"] > 0]
    if len(candidates) == 1:
        index, attempt = candidates[0]
        return dict(backend=attempt.get("backend"), attempt=index, inferred=True), None
    return None, "legacy producer ambiguous or absent"


def _algorithm_class(attempt, label):
    """The frozen declared class, including bounded source-model normalization.

    This definition is retained for comparison with the original report. Use
    _original_model_algorithm_class for the stricter scientific classification.
    """
    if str(label).startswith("PAC"):
        return "PAC"
    mechanism = attempt.get("mechanism") or {}
    backend, route = attempt.get("backend"), mechanism.get("route")
    if route == "pac":
        # An exact fixed coordinate from a PAC stream is not an exact full-law route.
        return "PAC"
    exact = False
    if backend == "structural" and route == "structural":
        components = (mechanism.get("stats") or {}).get("components") or []
        exact = bool(components) and all(component.get("route") in {"forest", "dag", "support", "stream"} for component in components)
    elif backend == "block":
        exact = route in {"signed_evidence_expansion", "layered_contraction", "ancestral_response", "support_closure"}
        if route == "exact":
            exact = (mechanism.get("exact_route") or {}).get("status") == "OK"
    if exact:
        return "STRICT_EXACT" if label == "EXACT" else "EXACT_ALGORITHM_ENCLOSURE"
    if label == "EXACT":
        return "STRICT_EXACT"
    if label == "DETERMINISTIC" and backend == "quotient":
        return "DETERMINISTIC_APPROXIMATION"
    return "UNKNOWN"


def _dag_normalization_bounds(attempt):
    """Inspect only selected source-DAG certificates, never discovery records."""
    if attempt.get("backend") != "structural":
        return []
    mechanism = attempt.get("mechanism") or {}
    components = (mechanism.get("stats") or {}).get("components") or []
    bounds = []
    for index, component in enumerate(components):
        if component.get("route") != "dag":
            continue
        certificate = component.get("certificate") or {}
        record = dict(component=index, path="mechanism.stats.components[%d].certificate.delta" % index)
        try:
            value = certificate["delta"]
            if isinstance(value, bool):
                raise ValueError("boolean normalization bound")
            delta = F(value)
            if not 0 <= delta < 1:
                raise ValueError("normalization bound outside [0,1)")
            record.update(delta=str(delta), changes_original_model=delta > 0, valid=True)
        except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError) as error:
            record.update(valid=False, error=str(error))
        bounds.append(record)
    return bounds


def _original_model_algorithm_class(attempt, label):
    """A positive source-DAG normalization bound is model approximation."""
    declared = _algorithm_class(attempt, label)
    if declared == "PAC":
        return declared
    bounds = _dag_normalization_bounds(attempt)
    if any(not bound["valid"] for bound in bounds):
        return "UNKNOWN"
    if any(bound["changes_original_model"] for bound in bounds):
        return "DETERMINISTIC_APPROXIMATION"
    return declared


def _combined_class(classes):
    classes = set(classes)
    if not classes:
        return "NO_PUBLICATION"
    if classes <= {"STRICT_EXACT", "EXACT_ALGORITHM_ENCLOSURE"}:
        return "EXACT_ALGORITHM_ENCLOSURE" if "EXACT_ALGORITHM_ENCLOSURE" in classes else "STRICT_EXACT"
    if len(classes) == 1:
        return next(iter(classes))
    if classes <= {"STRICT_EXACT", "PAC"}:
        return "PAC"
    return "MIXED"


def publication_provenance(raw_results, delivered, issues):
    """Report every valid delivered producer and authenticate candidate metadata."""
    import hashlib
    result = {}
    for key, raw in sorted(raw_results.items()):
        candidate = key[1].startswith("PGM_")
        valid = delivered.get(key, {})
        answers = {"%s:%s" % (row.get("variable", row.get("var")), row.get("state")): row
                   for row in raw.get("answers") or [] if row.get("guarantee") != "NOT_PUBLISHED"}
        classes = []; original_model_classes = []; producers = Counter(); unknown = []; sources = {}
        normalization_bounds = {}
        checkpoints = []; source_faults = []
        for coordinate in sorted(valid):
            row = answers.get(coordinate, {})
            source, error = _source_attempt(raw, row, allow_inferred=not candidate)
            if candidate and (not source or source["inferred"]):
                source_faults.append(coordinate + ": missing or invalid explicit source: " + str(error))
            if source is None:
                classes.append("UNKNOWN"); original_model_classes.append("UNKNOWN")
                unknown.append(dict(coordinate=coordinate, reason=error)); continue
            sources[coordinate] = source
            producers[source["backend"], source["attempt"]] += 1
            if source["backend"] != "evidence":
                attempt = raw["attempts"][source["attempt"]]
                cls = _algorithm_class(attempt, row.get("guarantee"))
                classes.append(cls)
                original_model_classes.append(_original_model_algorithm_class(attempt, row.get("guarantee")))
                normalization_bounds[source["attempt"]] = _dag_normalization_bounds(attempt)
                if cls == "UNKNOWN": unknown.append(dict(coordinate=coordinate, reason="unclassified producer mechanism"))
        for index, attempt in enumerate(raw.get("attempts") or []):
            if attempt.get("backend") != "block": continue
            mechanism = attempt.get("mechanism") or {}
            metadata = mechanism.get("anytime_return")
            selected = sorted(coordinate for coordinate, source in sources.items()
                              if source["backend"] == "block" and source["attempt"] == index)
            if candidate and selected and mechanism.get("route") == "pac" and metadata is None:
                source_faults.append("block PAC producer lacks anytime-return metadata")
            if metadata is None: continue
            if not isinstance(metadata, dict):
                if candidate: source_faults.append("malformed anytime-return metadata")
                continue
            commitment_fields = ("retained_checkpoint_coordinates", "retained_checkpoint_count",
                                 "retained_checkpoint_coordinates_sha256")
            supplied = [field in metadata for field in commitment_fields]
            if not any(supplied):
                error = None
                if candidate and selected and mechanism.get("route") == "pac":
                    error = "block PAC producer lacks retained-coordinate commitment"
                    source_faults.append(error)
                checkpoints.append(dict(attempt=index, selected_coordinates=selected, metadata=metadata,
                                        commitment_status="NOT_SUPPLIED", error=error))
                continue
            coordinates = metadata.get("retained_checkpoint_coordinates")
            error = None
            try:
                if not all(supplied):
                    raise ValueError("incomplete retained-coordinate commitment")
                if (not isinstance(coordinates, list) or any(not isinstance(pair, list) or len(pair) != 2
                        or any(type(value) is not int or value < 0 for value in pair) for pair in coordinates)):
                    raise ValueError("malformed retained coordinate list")
                if coordinates != sorted(coordinates) or len({tuple(pair) for pair in coordinates}) != len(coordinates):
                    raise ValueError("retained coordinate list not sorted and unique")
                digest = hashlib.sha256(json.dumps(coordinates, separators=(",", ":")).encode()).hexdigest()
                if type(metadata.get("retained_checkpoint_count")) is not int or metadata.get("retained_checkpoint_count") != len(coordinates) or metadata.get("retained_checkpoint_coordinates_sha256") != digest:
                    raise ValueError("retained checkpoint count or hash mismatch")
                retained = {"%d:%d" % tuple(pair) for pair in coordinates}
                if not set(selected) <= retained:
                    raise ValueError("delivered block rows outside retained checkpoint")
            except (TypeError, ValueError) as exc:
                error = str(exc)
                if candidate: source_faults.append("attempt %d: %s" % (index, error))
            checkpoints.append(dict(attempt=index, selected_coordinates=selected, metadata=metadata,
                                    commitment_status="INVALID" if error else "VALID", error=error))
        # Source summaries are defined over all selected public rows, even if an
        # invalid receipt later censors their delivery. Candidate publication
        # validation separately requires every such row to have valid provenance.
        if candidate:
            all_sources = Counter()
            for coordinate, row in sorted(answers.items()):
                source, error = _source_attempt(raw, row, allow_inferred=False)
                if source is None or source["inferred"]:
                    source_faults.append(coordinate + ": invalid public source: " + str(error)); continue
                all_sources[source["backend"], source["attempt"]] += 1
            summary = raw.get("publication_sources")
            expected = sorted((backend, attempt, count) for (backend, attempt), count in all_sources.items())
            try:
                if not isinstance(summary, list) or any(not isinstance(record, dict) or type(record.get("attempt")) is not int or type(record.get("published")) is not int for record in summary):
                    raise ValueError("malformed source summary")
                actual = sorted((record["backend"], record["attempt"], record["published"]) for record in summary)
                if actual != expected: raise ValueError("source summary differs from selected rows")
                contributing = {backend for backend, _, _ in expected if backend != "evidence"}
                expected_backend = next(iter(contributing)) if len(contributing) == 1 else "mixed" if contributing else "evidence" if expected else None
                if raw.get("backend") != expected_backend: raise ValueError("top-level backend differs from actual producers")
            except (KeyError, TypeError, ValueError) as exc:
                source_faults.append(str(exc))
        if candidate and source_faults:
            issues.append("Candidate publication provenance fault: " + _cell_key(key) + ": " + "; ".join(sorted(set(source_faults))))
        # Evidence-only answers are exactly known, but empty answers cannot be exact.
        cls = _combined_class(classes) if classes else "STRICT_EXACT" if valid else "NO_PUBLICATION"
        original_cls = (_combined_class(original_model_classes) if original_model_classes
                        else "STRICT_EXACT" if valid else "NO_PUBLICATION")
        result[_cell_key(key)] = dict(task=key[0], arm=key[1], replicate=key[2], published=len(valid),
            algorithm_class=cls, original_model_algorithm_class=original_cls,
            declared_algorithm_scope="Frozen definition includes certified source-model normalization enclosures.",
            original_model_scope="Positive source-DAG normalization error is deterministic approximation; missing bounds are unknown.",
            source_dag_normalization_bounds=[dict(attempt=index, bounds=bounds)
                                             for index, bounds in sorted(normalization_bounds.items()) if bounds],
            producer_counts=[dict(backend=b, attempt=i, published=n) for (b, i), n in sorted(producers.items())],
            unknown=unknown, provenance_faults=sorted(set(source_faults)), checkpoints=checkpoints,
            final_backend=raw.get("backend"), last_attempted_backend=raw.get("last_attempted_backend"))
    return result


def anytime_return_gate(frozen, rows, raw_results, delivered, missing=()):
    spec = frozen["protocol"]["anytime_return"]
    bykey = {(row["task"], row["arm"], row["replicate"]): row for row in rows}
    cells = []
    for arm in spec["candidate_arms"]:
        for repeat in frozen["replicates"]:
            key = (spec["target_task"], arm, repeat)
            row, raw = bykey.get(key, {}), raw_results.get(key, {})
            cells.append(dict(task=key[0], arm=arm, replicate=repeat, published=len(delivered.get(key, {})),
                complete=bool(row.get("complete_within_contract")), outcome=raw.get("outcome", row.get("receipt_outcome")),
                wall_s=row.get("wall_s"), present=key in bykey))
    pass_ = all(cell["present"] and cell["published"] >= spec["minimum_valid_published_coordinates"] for cell in cells)
    return dict(decision="INCOMPLETE" if missing else "PASS" if pass_ else "FAIL", target_cells=cells,
                interpretation="Positive valid PARTIAL or COMPLETE delivery in both policies and both repeats; no fitted diagnostic count and no claim of a full historical completion.")


def _timing_group(pairs, reps):
    out = {}
    for index, repeat in enumerate(reps):
        ratios = [pair["ratios_per_repeat"][index] for pair in pairs]
        differences = [pair["differences_s"][index] for pair in pairs]
        ordered = sorted(ratios)
        out[str(repeat)] = dict(count=len(ratios), median_ratio=median(ratios),
            geometric_mean_ratio=math.exp(sum(map(math.log, ratios)) / len(ratios)) if ratios else None,
            p90_ratio=ordered[max(0, math.ceil(0.9 * len(ordered)) - 1)] if ordered else None,
            maximum_ratio=max(ratios, default=None), median_excess_seconds=median(differences),
            maximum_excess_seconds=max(differences, default=None),
            over_10=[pair["task"] for pair in pairs if pair["ratios_per_repeat"][index] > 10],
            over_100=[pair["task"] for pair in pairs if pair["ratios_per_repeat"][index] > 100])
    return dict(tasks=[pair["task"] for pair in pairs], by_repeat=out, per_task=pairs)


def jt_algorithm_comparison(rows, tasks, reps, provenance, missing=()):
    out = {}
    exact_classes = {"STRICT_EXACT", "EXACT_ALGORITHM_ENCLOSURE"}
    for arm in ("PGM_AUTOMATIC", "PGM_ACCEPTED", "BASE_AUTOMATIC", "BASE_ACCEPTED"):
        pairs = compare_pair(rows, tasks, reps, arm, "LIBDAI_JT")
        groups = defaultdict(list); exact = []; excluded = []
        original_groups = defaultdict(list); original_exact = []; original_excluded = []; classification_changes = []
        for pair in pairs["per_task"]:
            records = [provenance.get(_cell_key((pair["task"], arm, rep)), {}) for rep in reps]
            # A failed producer/commitment qualification cannot support a
            # qualified timing cohort, even if a route name looks exact.
            labels = [record.get("algorithm_class", "UNKNOWN") if not record.get("provenance_faults") else "UNKNOWN"
                      for record in records]
            original_labels = [record.get("original_model_algorithm_class", "UNKNOWN")
                               if not record.get("provenance_faults") else "UNKNOWN" for record in records]
            cls = _combined_class(labels)
            pair = dict(pair, algorithm_classes_by_repeat=labels, algorithm_class=cls)
            groups[cls].append(pair)
            if all(label in exact_classes for label in labels): exact.append(pair)
            else: excluded.append(dict(task=pair["task"], classes=labels))
            original_cls = _combined_class(original_labels)
            original_pair = dict(pair, algorithm_classes_by_repeat=original_labels, algorithm_class=original_cls)
            original_groups[original_cls].append(original_pair)
            if all(label in exact_classes for label in original_labels): original_exact.append(original_pair)
            else: original_excluded.append(dict(task=pair["task"], classes=original_labels))
            if labels != original_labels:
                classification_changes.append(dict(task=pair["task"], declared_classes=labels,
                                                   original_model_classes=original_labels))
        group = _timing_group(exact, reps)
        verdict = ("INCOMPLETE" if missing else "INCONCLUSIVE" if not exact else
                   "SUPPORTED" if all(stats["median_ratio"] <= 10 for stats in group["by_repeat"].values()) else "NOT_SUPPORTED")
        original_group = _timing_group(original_exact, reps)
        original_verdict = ("INCOMPLETE" if missing else "INCONCLUSIVE" if not original_exact else
                            "SUPPORTED" if all(stats["median_ratio"] <= 10 for stats in original_group["by_repeat"].values()) else "NOT_SUPPORTED")
        out[arm] = dict(mutual_both=pairs["mutual_both"], all_mutual=_timing_group(pairs["per_task"], reps),
            by_class={cls: _timing_group(values, reps) for cls, values in sorted(groups.items())},
            exact_algorithm=group, excluded_from_exact=excluded, typical_same_order=verdict,
            declared_scope="Frozen normalization-inclusive algorithm definition; preserved separately from exact computation on the original source model.",
            original_model_exact=dict(exact_algorithm=original_group, excluded_from_exact=original_excluded,
                by_class={cls: _timing_group(values, reps) for cls, values in sorted(original_groups.items())},
                typical_same_order=original_verdict, classification_changes=classification_changes,
                interpretation="Scientific source-model scope: positive source-DAG normalization error is deterministic approximation, not numerical rounding. Unknown normalization bounds are excluded. This separate classification does not rewrite the frozen declared cohort or release gates."),
            interpretation="candidate/JT end-to-end wall under the frozen declared definition. The original_model_exact view separately excludes certified model perturbation; neither view establishes universal dominance or exact rational arithmetic.")
    return out


def partial_simplex_faults(published, cards, evidence=()):
    """Check every delivered box, giving missing states their honest [0,1]."""
    groups = defaultdict(list)
    for coordinate, row in published.items():
        variable, _state = map(int, coordinate.split(":"))
        groups[variable].append(row)
    faults = []
    for variable, cardinality in enumerate(cards):
        if variable in evidence:
            continue
        rows = groups[variable]
        lower = sum((F(row["lo"]) for row in rows), F(0))
        upper = sum((F(row["hi"]) for row in rows), F(cardinality - len(rows)))
        if not lower <= 1 <= upper:
            faults.append(dict(variable=variable, published_states=len(rows), cardinality=cardinality,
                               lower_sum=str(lower), upper_sum_with_missing=str(upper)))
    return faults


def shared_primary_accounting(frozen, charge, issues, root=None):
    """Bind a superseding full run to the immutable earlier primary charges."""
    reference = frozen.get("prior_primary_reference")
    if reference is None:
        return dict(status="NOT_APPLICABLE", prior_charge_s=0.0, combined_charge_s=charge,
                    ceiling_s=frozen["scored_ceiling_s"])
    try:
        def reference_path(kind):
            relative = reference.get(kind + "_packet_relative")
            if relative is None:
                return _source_path(frozen, reference[kind + "_path"], reference.get(kind + "_relative"))
            if root is None:
                raise ValueError("packet-relative primary reference requires the run root")
            packet = Path(root).resolve()
            relative = Path(relative)
            resolved = (packet / relative).resolve()
            if relative.is_absolute() or not resolved.is_relative_to(packet):
                raise ValueError("prior primary reference escapes its run packet")
            return resolved
        prior_freeze = reference_path("freeze")
        prior_receipts = reference_path("receipts")
        if h.sha(prior_freeze) != reference["freeze_sha256"] or h.sha(prior_receipts) != reference["receipts_sha256"]:
            raise ValueError("prior primary reference hash mismatch")
        old = json.loads(prior_freeze.read_text())
        if old["roots"]["candidate"]["commit"] != reference["candidate_commit"]:
            raise ValueError("prior primary candidate identity mismatch")
        terminal = h.receipts(prior_receipts)
        if len(terminal) != reference["recorded_cells"] or len({r["job"] for r in terminal}) != len(terminal):
            raise ValueError("prior primary receipt inventory mismatch")
        if any(type(r.get("wall_s")) not in (int, float) or not math.isfinite(r["wall_s"]) or r["wall_s"] < 0 for r in terminal):
            raise ValueError("invalid prior primary charge")
        prior_charge = sum(r["wall_s"] for r in terminal)
        if prior_charge != reference["charge_s"] or prior_charge != frozen["primary_charge_before_s"]:
            raise ValueError("prior primary charge differs from frozen declaration")
        ceiling = frozen["primary_total_ceiling_s"]
        allowance = frozen["scored_ceiling_s"]
        if (type(ceiling) not in (int, float) or not math.isfinite(ceiling) or ceiling <= 0
                or type(allowance) not in (int, float) or not math.isfinite(allowance) or allowance < 0
                or allowance > ceiling - prior_charge):
            raise ValueError("current primary allowance exceeds the shared remaining ceiling")
        if type(charge) not in (int, float) or not math.isfinite(charge) or charge < 0:
            raise ValueError("invalid current primary charge")
        combined = prior_charge + charge
        if combined > ceiling:
            raise ValueError("shared primary ceiling exceeded")
        return dict(status="PASS", prior_charge_s=prior_charge, current_charge_s=charge,
                    combined_charge_s=combined, ceiling_s=ceiling,
                    prior_freeze_sha256=reference["freeze_sha256"], prior_receipts_sha256=reference["receipts_sha256"])
    except (OSError, KeyError, TypeError, ValueError) as error:
        issues.append("Shared primary accounting fault: " + str(error))
        return dict(status="FAIL", error=str(error))


def analyze(root):
    root = Path(root)
    frozen = json.loads((root / "FREEZE.json").read_text())
    tasks = {t["name"]: _relocate_task(t, frozen) for t in frozen["tasks"]}
    arms = frozen["arms"]; reps = frozen["replicates"]
    expected = {(name, arm, rep) for name in tasks for arm in arms for rep in reps}
    rows = [json.loads(p.read_text()) for p in sorted((root / "runs").glob("*/cell.json"))]
    keys = [(r["task"], r["arm"], r["replicate"]) for r in rows]
    issues = []
    if len(set(keys)) != len(keys): issues.append("Duplicate scored cell keys")
    if len({r["job"] for r in rows}) != len(rows): issues.append("Duplicate cell jobs")
    missing = sorted(expected - set(keys)); extra = sorted(set(keys) - expected)
    if extra: issues.append("Unexpected scored cell keys")
    terminal = h.receipts(root / "RECEIPTS.jsonl")
    byreceipt = defaultdict(list)
    for r in terminal: byreceipt[r["job"]].append(r)
    extra_receipts = sorted(set(byreceipt) - {r["job"] for r in rows})
    if extra_receipts: issues.append("Terminal receipts without a scored cell")
    published = {}; delivered = {}; points = {}; raw_results = {}; faults = []; censored = []; late_refusals = []
    simplex_faults = []
    coordinates = 0
    for row in rows:
        key = (row["task"], row["arm"], row["replicate"])
        if key not in expected:
            row["complete_within_contract"] = False
            continue
        task = tasks[row["task"]]; folder = root / "runs" / row["job"]
        receipts = byreceipt.get(row["job"], [])
        receipt = receipts[0] if len(receipts) == 1 else {}
        if len(receipts) != 1: issues.append("Expected exactly one terminal receipt: " + row["job"])
        if "receipt_jid" in row and row["receipt_jid"] != receipt.get("jid"):
            issues.append("Cell/receipt incarnation disagreement: " + row["job"])
        for relative, digest in (row.get("artifact_sha256") or {}).items():
            artifact = (folder / relative).resolve()
            if not artifact.is_relative_to(folder.resolve()) or not artifact.is_file() or h.sha(artifact) != digest:
                issues.append("Recorded cell artifact changed: %s %s" % (row["job"], relative))
        for rk, ck in (("wall_s", "wall_s"), ("outcome", "receipt_outcome"), ("returncode", "returncode"), ("peak_tree_rss_bytes", "peak_rss_bytes")):
            if row.get(ck) != receipt.get(rk): issues.append("Cell/receipt disagreement: %s %s" % (row["job"], ck))
        if row.get("identity_ok") is not True: issues.append("Cell source identity failed: " + row["job"])
        if (receipt.get("cleanup_unresolved") is not False or receipt.get("group_empty_at_receipt") is not True
                or receipt.get("nested_groups_live_at_receipt") != 0):
            issues.append("Unresolved or unspecified cleanup: " + row["job"])
        try:
            input_ok = all(h.sha(task[k]) == task[k + "_sha256"] == row.get(k + "_sha256") for k in ("model", "evidence"))
        except OSError:
            input_ok = False
        if not input_ok: issues.append("Input binding failed: " + row["job"])
        output = folder / ("result.json" if row["arm"] in PUBLIC_ARMS else "output.MAR")
        checked = dict(output_valid=False, contract_valid=False, all_queries_returned=False)
        if censored_comparator(frozen, row["arm"], receipt):
            checked = censored_fields(receipt)
            censored.append(dict(job=row["job"], arm=row["arm"], outcome=receipt["outcome"], retained_output=output.exists()))
            for field, value in checked.items():
                if row.get(field) != value: issues.append("Recomputed censored output differs: %s %s" % (row["job"], field))
        elif output.exists():
            try:
                checked = check_public_output(frozen, output, task, frozen["contracts"].get(row["arm"]), receipt) if row["arm"] in PUBLIC_ARMS else h.check_libdai(folder, task)
                if row["arm"] in PUBLIC_ARMS:
                    cards, evidence = h.metadata(task)
                    additional = partial_simplex_faults(checked.get("published_rows") or {}, cards, evidence)
                    if additional:
                        simplex_faults.append(dict(job=row["job"], variables=additional))
                        checked["output_valid"] = False
                        checked["validation_faults"] = list(checked.get("validation_faults") or []) + ["partial/full probability box misses the simplex"]
                if checked.get("late_empty_deadline_refusal"):
                    late_refusals.append(dict(job=row["job"], arm=row["arm"], late_refusal_wall_s=checked["late_refusal_wall_s"],
                                              late_refusal_api_wall_s=checked.get("late_refusal_api_wall_s")))
                    for field in ("late_empty_deadline_refusal", "late_refusal_wall_s", "late_refusal_api_wall_s"):
                        if row.get(field) != checked.get(field): issues.append("Recomputed late refusal differs: %s %s" % (row["job"], field))
                if not checked["output_valid"] or not checked["contract_valid"]:
                    faults.append(dict(job=row["job"], validation_faults=checked.get("validation_faults"), contract_faults=checked.get("contract_faults")))
                if row["arm"] in PUBLIC_ARMS:
                    raw_results[key] = json.loads(output.read_text())
                    published[key] = checked["published_rows"]
                    coordinates += checked["published"]
                elif checked["output_valid"]:
                    points[key] = h.read_mar(output, task)
                for field in ("output_valid", "contract_valid", "all_queries_returned"):
                    if row.get(field) != checked.get(field): issues.append("Recomputed artifact differs: %s %s" % (row["job"], field))
            except Exception as exc:
                faults.append(dict(job=row["job"], error=repr(exc)))
        elif receipt.get("outcome") == "COMPLETED" and receipt.get("returncode") == 0:
            issues.append("Successful child has no output: " + row["job"])
        complete = bool(input_ok and row.get("identity_ok") is True and checked.get("output_valid")
                        and checked.get("contract_valid") and checked.get("all_queries_returned")
                        and len(receipts) == 1 and receipt.get("outcome") == "COMPLETED" and receipt.get("returncode") == 0
                        and 0 < receipt.get("wall_s", float("inf")) <= frozen["budget_s"] and receipt.get("cleanup_unresolved") is False
                        and receipt.get("group_empty_at_receipt") is True and receipt.get("nested_groups_live_at_receipt") == 0)
        if complete != row.get("complete_within_contract"):
            issues.append("Recomputed completion differs: " + row["job"])
        row["complete_within_contract"] = complete
        row["converged_within_contract"] = complete and (row["arm"] != "LIBDAI_BP" or checked.get("converged") is True)
        if (key in published and input_ok and row.get("identity_ok") is True and checked.get("output_valid")
                and checked.get("contract_valid") and len(receipts) == 1 and receipt.get("outcome") == "COMPLETED"
                and receipt.get("returncode") == 0 and 0 < receipt.get("wall_s", float("inf")) <= frozen["budget_s"]
                and receipt.get("cleanup_unresolved") is False and receipt.get("group_empty_at_receipt") is True
                and receipt.get("nested_groups_live_at_receipt") == 0):
            delivered[key] = published[key]
    bykey = {(r["task"], r["arm"], r["replicate"]): r for r in rows}
    jt_comparisons = []; bp_errors = []
    for key, pub in published.items():
        name, arm, rep = key
        jtkey = next(((name, "LIBDAI_JT", r) for r in [rep] + [r for r in reps if r != rep]
                      if bykey.get((name, "LIBDAI_JT", r), {}).get("complete_within_contract")), None)
        if jtkey is None: continue
        jt = points.get(jtkey, {}); outside = 0; maximum = F(0); compared = 0
        for coordinate, row in pub.items():
            coord = tuple(map(int, coordinate.split(":")))
            if coord not in jt: continue
            point = F(str(jt[coord])); distance = max(F(row["lo"]) - point, point - F(row["hi"]), F(0))
            maximum = max(maximum, distance); outside += distance > ALLOWANCE; compared += 1
        jt_comparisons.append(dict(task=name, arm=arm, replicate=rep, coordinates=compared,
                                   outside_after_allowance=outside, max_distance=float(maximum)))
        if outside: issues.append("Published interval excludes JT point: %s %s r%s" % key)
    for (name, arm, rep), bp in points.items():
        if arm != "LIBDAI_BP" or not bykey.get((name, arm, rep), {}).get("complete_within_contract"): continue
        jt = points.get((name, "LIBDAI_JT", rep))
        if not jt or not bykey.get((name, "LIBDAI_JT", rep), {}).get("complete_within_contract"): continue
        distances = [abs(v - jt[k]) for k, v in bp.items() if k in jt]
        bp_errors.append(dict(task=name, replicate=rep, max_absolute_error=max(distances, default=0),
                              converged=bykey[name, arm, rep].get("converged_within_contract")))
    det, pac = interval_conflicts(published)
    if det: issues.append("Deterministic interval conflicts")
    if faults: issues.append("Raw artifact or contract faults")
    sets = complete_sets(rows, tasks, arms, reps)
    pairs = {name: compare_pair(rows, tasks, reps, *arms_) for name, arms_ in PAIRS.items() if all(a in arms for a in arms_)}
    preservation = preservation_decisions(sets, missing)
    historical = _historical(frozen, sets, issues)
    plan_schema = (frozen.get("protocol") or {}).get("schema")
    round2 = plan_schema == "PGM_UNTUNED_PERFORMANCE_PLAN_2"
    round3 = plan_schema in {"PGM_UNTUNED_PERFORMANCE_PLAN_3", "PGM_UNTUNED_PERFORMANCE_PLAN_4"}
    round4 = plan_schema == "PGM_UNTUNED_PERFORMANCE_PLAN_4"
    previous = previous_candidate_target(frozen, sets, missing, issues) if round2 or round3 else None
    route_counts = {}; dispatch_counts = {}; phases = {}; outcomes = {}; scaling = {}; families = {}
    for arm in arms:
        armrows = [r for r in rows if r["arm"] == arm]
        outcomes[arm] = dict(Counter(r.get("solver_outcome") or r.get("receipt_outcome", "UNKNOWN") for r in armrows))
        counts = Counter(); dispatches = Counter(); timings = defaultdict(list)
        for key, raw in raw_results.items():
            if key[1] != arm: continue
            for attempt in raw.get("attempts", []):
                counts[(attempt.get("backend", "unknown"), attempt.get("outcome", "unknown"))] += 1
            for choice in raw.get("dispatch", []):
                dispatches[(choice.get("backend", "unknown"), choice.get("reason", "unknown"),
                            choice.get("structural_route", "auto"), bool(choice.get("attempted")))] += 1
            metrics = dict(raw.get("phase_timings") or raw.get("phase_times_s") or raw.get("timing") or raw.get("timings") or {})
            metrics.setdefault("inspection_s", (raw.get("planning") or {}).get("inspection_s", (raw.get("planning") or {}).get("seconds")))
            metrics.setdefault("controller_s", raw.get("wall_s"))
            attempts = raw.get("attempts") or []
            metrics.setdefault("attempts_s", sum(a.get("wall_s", 0) or 0 for a in attempts))
            workers = [a.get("worker_wall_s") for a in attempts]
            if workers and all(isinstance(x, (int, float)) for x in workers): metrics.setdefault("workers_s", sum(workers))
            for field in ("source_parse_s", "adapter_s", "normalization_s"):
                values = [(a.get("worker_timings") or {}).get(field) for a in attempts]
                if values and all(isinstance(value, (int, float)) for value in values):
                    metrics["workers_" + field] = sum(values)
            for name, value in metrics.items():
                if isinstance(value, (int, float)): timings[name].append(value)
        route_counts[arm] = [dict(backend=k[0], outcome=k[1], cells=v) for k, v in sorted(counts.items())]
        dispatch_counts[arm] = [dict(backend=k[0], reason=k[1], structural_route=k[2], attempted=k[3], choices=v)
                                for k, v in sorted(dispatches.items())]
        phases[arm] = {k: dict(count=len(v), median_s=median(v), total_s=sum(v)) for k, v in sorted(timings.items())}
    for name, pair in pairs.items():
        groups = defaultdict(list)
        family_groups = defaultdict(list)
        for row in pair["per_task"]:
            task = tasks[row["task"]]
            n = (task.get("structure") or {}).get("variables")
            if n is None:
                try: n = len(h.metadata(task)[0])
                except (OSError, ValueError, StopIteration): pass
            size = "unknown" if n is None else "1-100" if n <= 100 else "101-1000" if n <= 1000 else "1001+"
            groups[size].append(row["ratio_of_medians"])
            family_groups[task.get("family") or "unclassified"].append(row["ratio_of_medians"])
        scaling[name] = {k: dict(mutual_tasks=len(v), median_wall_ratio=median(v)) for k, v in sorted(groups.items())}
        families[name] = {k: dict(mutual_tasks=len(v), median_wall_ratio=median(v)) for k, v in sorted(family_groups.items())}
    provenance = publication_provenance(raw_results, delivered, issues)
    anytime = anytime_return_gate(frozen, rows, raw_results, delivered, missing)
    jt_classes = jt_algorithm_comparison(rows, tasks, reps, provenance, missing)
    charge = sum(r["wall_s"] for r in terminal)
    if charge > frozen["scored_ceiling_s"]: issues.append("Scored ceiling exceeded")
    shared_accounting = shared_primary_accounting(frozen, charge, issues, root)
    full = not missing and not extra and len(rows) == len(expected) and len(terminal) == len(expected)
    result = dict(schema="UNTUNED_RUNTIME_ANALYSIS_V1", freeze_sha256=h.sha(root / "FREEZE.json"),
                  expected_cells=len(expected), recorded_cells=len(rows), terminal_receipts=len(terminal),
                  missing_cells=missing, extra_cells=extra, extra_receipts=extra_receipts,
                  validation_issues=sorted(set(issues)), artifact_faults=faults,
                  validity="FAIL" if issues else "PASS" if full else "INCOMPLETE", completeness="PASS" if full else "INCOMPLETE",
                  charge_s=charge, scored_ceiling_s=frozen["scored_ceiling_s"], complete_both=sets,
                  shared_primary_accounting=shared_accounting,
                  one_replicate_only={a: sorted(t for t in tasks if sum(bykey.get((t, a, r), {}).get("complete_within_contract", False) for r in reps) == 1) for a in arms},
                  bp_converged_both=sorted(t for t in tasks if all(bykey.get((t, "LIBDAI_BP", r), {}).get("converged_within_contract") for r in reps)),
                  same_host_preservation=preservation, historical_reference=historical, pairs=pairs,
                  geometry=dict(published_coordinate_instances=coordinates, jt_coordinate_comparisons=sum(r["coordinates"] for r in jt_comparisons), jt_outside=sum(r["outside_after_allowance"] for r in jt_comparisons)),
                  jt_agreement=jt_comparisons, deterministic_conflicts=det, pac_conflicts=pac, bp_vs_jt=bp_errors,
                  partial_simplex_faults=simplex_faults,
                  outcome_counts=outcomes, attempt_counts=route_counts, dispatch_counts=dispatch_counts, phase_timing=phases,
                  scaling_by_variable_count=scaling, comparisons_by_family=families, jt_serialization_allowance=str(ALLOWANCE),
                  limitations=["All 61 tasks are exposed regression inputs; none is an unseen evaluation.",
                               "JT agreement is numerical agreement with a 5e-10 serialization allowance, not an independent proof of every large marginal.",
                               "BP output and convergence do not certify epsilon accuracy.",
                               "Timeouts and missing outputs are censored; no speed ratio uses a failed task.",
                               "Size-group comparisons are descriptive on mutual completions, not a scaling theorem.",
                               "Phase timings are diagnostic and not necessarily disjoint; end-to-end supervised wall is authoritative.",
                               "The preserved declared JT cohort includes model-normalization enclosures. The separate original-model-exact cohort treats positive source-DAG normalization error as deterministic approximation.",
                               "Checkpoint hashes authenticate the final decoded coordinate commitment, not durable delivery of an earlier checkpoint; controlled cutoff tests establish the retention behavior."])
    if round2 or round3:
        result.update(schema="UNTUNED_RUNTIME_ANALYSIS_V3" if round3 else "UNTUNED_RUNTIME_ANALYSIS_V2", previous_candidate_preservation=previous,
                      censored_comparator_outputs=censored,
                      late_empty_deadline_refusals=late_refusals,
                      partial_coordinates=partial_coordinate_changes(rows, delivered, tasks, reps, round3=round3))
        if round3:
            result["partial_preservation"] = confirmed_partial_losses(rows, delivered, tasks, reps, missing)
            result["material_gain"] = material_end_to_end_gains(pairs, tasks)
            result["anytime_return"] = anytime
            result["publication_provenance"] = provenance
            result["jt_algorithm_comparison"] = jt_classes
            result["schema"] = "UNTUNED_RUNTIME_ANALYSIS_V4"
        result["release"] = release_decision(result)
        result["research_outcome"] = dict(automatic_vs_jt=pairs.get("automatic_vs_jt"),
            interpretation="Primary same-order JT outcome is the source-bound exact-algorithm cohort; all-completion ratios include separate PAC/approximation classes. Historical restoration is separate from repair release. No universal dominance or scaling theorem is inferred.")
    return frozen, rows, result


def write_report(root, result):
    root = Path(root)
    (root / "ANALYSIS.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    fields = ["pair", "candidate", "comparator", "task", "ratio_of_medians", "speedup_of_medians", "faster_every_repeat", "slower_every_repeat", "cost_flag"]
    with (root / "PAIRS.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields); writer.writeheader()
        for name, pair in result["pairs"].items():
            for row in pair["per_task"]:
                writer.writerow({k: dict(pair=name, candidate=pair["candidate"], comparator=pair["comparator"], **row).get(k) for k in fields})
    lines = ["# Untuned runtime performance — exposed external regression", "",
             f"Validity: **{result['validity']}**. Completeness: **{result['completeness']}**. "
             f"{result['recorded_cells']}/{result['expected_cells']} cells; {result['charge_s']:.3f} supervised seconds.", "",
             "| Arm | Both-repeat completions | One-repeat only |", "|---|---:|---:|"]
    for arm, tasks in result["complete_both"].items(): lines.append(f"| {arm} | {len(tasks)} | {len(result['one_replicate_only'][arm])} |")
    accounting = result.get("shared_primary_accounting") or {}
    if accounting.get("status") != "NOT_APPLICABLE":
        lines += ["", "Shared primary accounting: " + str(accounting)]
    lines += ["", "Same-host preservation:", ""]
    for policy, d in result["same_host_preservation"].items():
        lines.append(f"- {policy}: **{d['decision']}**, baseline {d['baseline_count']}, candidate {d['candidate_count']}; losses {d['losses']}; gains {d['gains']}.")
    lines += ["", "| Comparison | Mutual tasks | Median candidate/comparator wall | Faster in both repeats | Slower in both repeats | Confirmed cost flags |",
              "|---|---:|---:|---:|---:|---:|"]
    for name, p in result["pairs"].items():
        ratio = "—" if p["median_wall_ratio"] is None else f"{p['median_wall_ratio']:.3f}"
        lines.append(f"| {name} | {len(p['mutual_both'])} | {ratio} | {p['faster_every_repeat']} | {p['slower_every_repeat']} | {len(p['cost_flags'])} |")
    lines += ["", "Historical round-2 completion targets (separate campaign):" if result.get("schema") in {"UNTUNED_RUNTIME_ANALYSIS_V3", "UNTUNED_RUNTIME_ANALYSIS_V4"} else "Historical completion targets (separate host):", ""]
    for policy, d in result["historical_reference"].get("policies", {}).items():
        lines.append(f"- {policy}: retained {len(d['retained'])}/{d['previous_count']}; candidate losses {d['lost']}; same-host baseline historical losses {d['baseline_lost']}.")
    if "release" in result:
        lines += ["", "Release gates:", "", "| Gate | Decision |", "|---|---|"]
        lines += [f"| {name} | {decision} |" for name, decision in result["release"]["gates"].items()]
        previous = result["previous_candidate_preservation"]
        lines += ["", f"Release: **{result['release']['decision']}**. Previous automatic target: "
                  f"{len(previous.get('retained', []))}/{previous.get('previous_count', 50)} retained; losses {previous.get('lost', [])}.", "",
                  f"Censored resource-killed comparator outputs: {len(result['censored_comparator_outputs'])}. "
                  f"Typed late empty deadline refusals: {len(result['late_empty_deadline_refusals'])}. "
                  "Both are nonanswers; neither contributes a completion or latency ratio.", "", "Partial-coordinate diagnostics:", ""]
        for name, comparison in result["partial_coordinates"].items():
            lines.append(f"- {name}: {comparison['gained_coordinate_instances']} gained and {comparison['lost_coordinate_instances']} lost coordinate instances across {comparison['cells']} cells with at least one incomplete arm. Separate from completion preservation.")
    if "material_gain" in result:
        lines += ["", "Material end-to-end gains (descriptive; no mandatory win):", ""]
        for name, pair in result["material_gain"]["pairs"].items():
            lines.append(f"- {name}: {pair['count']}; by family {pair['by_family']}; tasks {pair['tasks']}.")
    if "anytime_return" in result:
        lines += ["", f"BN_13 anytime return: **{result['anytime_return']['decision']}**.", ""]
        for cell in result["anytime_return"]["target_cells"]:
            lines.append(f"- {cell['arm']} repeat {cell['replicate']}: {cell['published']} valid coordinates; complete={cell['complete']}; outcome={cell['outcome']}.")
    if "jt_algorithm_comparison" in result:
        lines += ["", "Source-bound JT comparison (candidate/JT; <=10 median in each repeat means typical same-order cost):",
                  "The declared view below preserves the frozen normalization-inclusive definition. The separately labelled original-model view excludes positive source-DAG model-normalization error; this classification correction does not change release gates.", ""]
        for arm, comparison in result["jt_algorithm_comparison"].items():
            exact = comparison["exact_algorithm"]
            lines.append(f"- {arm}, frozen declared normalization-inclusive scope: **{comparison['typical_same_order']}**; cohort {len(exact['tasks'])}/{len(comparison['mutual_both'])}; per-repeat {exact['by_repeat']}; excluded {comparison['excluded_from_exact']}.")
            for cls, group in comparison["by_class"].items():
                lines.append(f"  - {cls}: {len(group['tasks'])} tasks; per-repeat {group['by_repeat']}.")
            original = comparison.get("original_model_exact")
            if original is not None:
                scientific = original["exact_algorithm"]
                lines.append(f"- {arm}, original-model exact scope: **{original['typical_same_order']}**; cohort {len(scientific['tasks'])}/{len(comparison['mutual_both'])}; per-repeat {scientific['by_repeat']}; excluded {original['excluded_from_exact']}; classification changes {original['classification_changes']}.")
    if "partial_preservation" in result:
        for name, pair in result["partial_preservation"]["pairs"].items():
            lines.append(f"- Confirmed original-coordinate losses, {name}: {pair['confirmed_losses']}; all per-replicate losses: {pair['all_per_replicate_losses']}.")
    lines += ["", f"Published coordinate instances: {result['geometry']['published_coordinate_instances']}; JT comparisons: {result['geometry']['jt_coordinate_comparisons']}; exclusions after allowance: {result['geometry']['jt_outside']}; deterministic conflicts: {len(result['deterministic_conflicts'])}.", "", "Limitations:", ""]
    lines += ["- " + text for text in result["limitations"]]
    if result["validation_issues"]:
        lines += ["", "Validation issues:", ""] + ["- " + text for text in result["validation_issues"]]
    (root / "REPORT.md").write_text("\n".join(lines) + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument("run_dir", type=Path)
    parser.add_argument("--output-dir", type=Path,
                        help="Write a separately labelled analysis view without modifying the original run's reports")
    args = parser.parse_args(argv)
    output = args.output_dir or args.run_dir
    if args.output_dir is not None:
        if output.resolve() == args.run_dir.resolve():
            parser.error("An explicit output directory must differ from the original run directory")
        if any((output / name).exists() for name in ("ANALYSIS.json", "PAIRS.csv", "REPORT.md")):
            parser.error("Separate analysis outputs already exist; preserve them and choose a new directory")
        output.mkdir(parents=True, exist_ok=True)
    _, _, result = analyze(args.run_dir); write_report(output, result)
    fields = ("validity", "completeness", "recorded_cells", "charge_s", "same_host_preservation", "release")
    print(json.dumps({k: result[k] for k in fields if k in result}))
    return 0 if result["validity"] == "PASS" and result.get("release", {}).get("decision", "ELIGIBLE") == "ELIGIBLE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
