#!/usr/bin/env python3
"""Offline BN_13 accumulator analysis; never samples or publishes an answer.

Run only after every diagnostic inference cell has finished. Exact-publication
tests here describe saved observer states, not production completions. Snapshot
spacing bounds the resolution; a sampled crossing is not a monotonicity proof.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def arrays_hash(arrays, np):
    # Same canonical byte framing as the frozen observer; no pickle or repr.
    h = hashlib.sha256()
    for name, value in sorted(arrays.items()):
        value = np.asarray(value)
        h.update(name.encode("utf8") + b"\0")
        h.update(value.dtype.str.encode("ascii") + b"\0")
        h.update(json.dumps(value.shape).encode("ascii") + b"\0")
        h.update(value.tobytes(order="C"))
    return h.hexdigest()


def load_events(path, issues):
    events = []
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError as exc:
            # A killed worker may leave one incomplete trailing write. Retain
            # the fault, never silently treat it as a complete event.
            issues.append(dict(file=str(path), line=number, error=str(exc)))
    return events


def natural_summary(event):
    if event is None:
        return None
    ctx = event.get("context") or {}
    return {key: event.get(key) for key in (
        "draws", "K", "natural_sets_calls", "original_inversion_s",
        "width_eligible_count_DIAGNOSTIC", "max_finite_width",
        "median_finite_width", "state_sha256", "lo_hi_sha256",
        "observer_elapsed_s", "process_cpu_since_install_s",
        "observer_measured_s")} | {
        "solve_elapsed_s": ctx.get("solve_elapsed_s"),
        "solve_remaining_s": ctx.get("solve_remaining_s"),
        "published_before_check": ctx.get("published_before_check"),
        "positive_mass_witness": ctx.get("positive_mass_witness"),
        "stream_s": ctx.get("stream_s"),
        "certificate_s_before_check": ctx.get("certificate_s_before_check"),
        "phases_s": ctx.get("phases_s"),
        "meaning": "Natural check diagnostic. Float width eligibility is not an exact publication test; published_before_check is the engine's already-retained row count."}


def crossing(curve, field, k):
    first = next((i for i, x in enumerate(curve) if x[field] == k), None)
    if first is None:
        return dict(status="NOT_OBSERVED", last_observed_draws=curve[-1]["draws"] if curve else None)
    i = first
    return dict(status="OBSERVED_AT_SAVED_CHECKPOINT", lower_saved_not_all_draws=(curve[i-1]["draws"] if i else None),
                upper_saved_all_draws=curve[i]["draws"],
                resolution_draws=(curve[i]["draws"]-curve[i-1]["draws"] if i else None),
                interpretation="Checkpoint crossing only. Unsaved states and possible nonmonotone intervals prevent claiming a unique first threshold.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--code", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    root, code, output = args.root.resolve(), args.code.resolve(), args.output.resolve()
    runs = root / "runs"
    frozen = json.loads((runs / "FREEZE.json").read_text())
    observed_file = runs / "OBSERVED.json"
    if not observed_file.is_file() or not (runs / "UNOBSERVED.json").is_file():
        raise RuntimeError("Inference phases have not both completed; analysis must not contend with timed cells")
    rows = json.loads(observed_file.read_text())
    assert len(rows) == frozen["protocol"]["observed"]["cells"] == 8
    if output.exists():
        raise RuntimeError("Analysis output already exists; do not overwrite prior analysis")
    output.mkdir(parents=True)
    sys.path.insert(0, str(code / "src"))
    import numpy as np
    from pgm.algorithms.block import integrated as ig
    source = Path(ig.__file__).resolve()
    assert source.is_relative_to(code)
    frozen_ig = [digest for path, digest in frozen["sources"].items()
                 if path.endswith("/src/pgm/algorithms/block/integrated.py")]
    assert frozen_ig and all(x == sha(source) for x in frozen_ig)
    eps = Fraction(frozen["protocol"]["contract"]["epsilon"])
    issues, summaries, curves, states = [], [], {}, {}
    all_input_hashes = {str(runs / "FREEZE.json"): sha(runs / "FREEZE.json"),
                        str(observed_file): sha(observed_file)}
    for cell in rows:
        job = cell["job"]
        folder = runs / job
        event_path = folder / "observer/events.jsonl"
        all_input_hashes[str(folder / "cell.json")] = sha(folder / "cell.json")
        if not event_path.is_file():
            issues.append(dict(job=job, error="Missing observer/events.jsonl"))
            continue
        all_input_hashes[str(event_path)] = sha(event_path)
        events = load_events(event_path, issues)
        snapshot_events = [x for x in events if x.get("event") == "state_checkpoint"]
        naturals = [x for x in events if x.get("event") == "natural_sets"]
        block_attempts = [x for x in cell.get("attempts", []) if x.get("backend") == "block"]
        attempt = block_attempts[0] if block_attempts else {}
        attempt_deadline = (attempt["started_s"] + attempt["allowance_s"]
                            if "started_s" in attempt and "allowance_s" in attempt else None)
        by_file = {x["file"]: x for x in snapshot_events}
        if len(by_file) != len(snapshot_events):
            issues.append(dict(job=job, error="Duplicate snapshot event filenames"))
        curve, state_by_draw = [], {}
        cum_eligible = None
        for packet in sorted((folder / "observer").glob("certificate_*.npz")):
            all_input_hashes[str(packet)] = sha(packet)
            with np.load(packet, allow_pickle=False) as saved:
                values = {name: saved[name].copy() for name in saved.files}
            state_hash = arrays_hash(values, np)
            event = by_file.get(packet.name)
            if event is None:
                issues.append(dict(job=job, file=packet.name, error="Checkpoint file has no completed event record"))
            elif event["state_sha256"] != state_hash:
                issues.append(dict(job=job, file=packet.name, error="Checkpoint hash differs from frozen observer event"))
            cert = ig.Certificate.__new__(ig.Certificate)
            for name, value in values.items():
                setattr(cert, name, value.item() if value.ndim == 0 else value.copy())
            assert arrays_hash(vars(cert), np) == state_hash
            assert isinstance(cert.K, int) and isinstance(cert.t, int)
            # Exactly one offline inversion for each saved packet.
            lo, hi = cert.sets()
            assert arrays_hash(vars(cert), np) == state_hash, "sets mutated retained accumulator state"
            finite = np.isfinite(lo) & np.isfinite(hi)
            eligible = np.array([bool(finite[j] and ig.valid_publication(Fraction(float(lo[j])), Fraction(float(hi[j])), eps))
                                 for j in range(cert.K)], dtype=bool)
            if cum_eligible is None:
                cum_eligible = np.zeros(cert.K, dtype=bool)
            cum_eligible |= eligible
            widths = hi - lo
            finite_widths = widths[finite]
            point = dict(draws=cert.t, K=cert.K, file=packet.name,
                         file_sha256=all_input_hashes[str(packet)], state_sha256=state_hash,
                         interval_sha256=arrays_hash({"lo": lo, "hi": hi}, np),
                         exact_eligible_count=int(eligible.sum()),
                         exact_eligible_indices=np.flatnonzero(eligible).tolist(),
                         offline_cumulative_eligible_count=int(cum_eligible.sum()),
                         finite_intervals=int(finite.sum()),
                         max_finite_width=float(finite_widths.max()) if finite_widths.size else None,
                         mean_weight=float(cert.SB / max(1,cert.t)),
                         observer_elapsed_s=event.get("observer_elapsed_s") if event else None,
                         process_cpu_since_install_s=event.get("process_cpu_since_install_s") if event else None,
                         observer_measured_s=event.get("observer_measured_s") if event else None,
                         past_attempt_deadline=(event["monotonic_s"] > attempt_deadline
                                                if event and attempt_deadline is not None else None),
                         publication_claim=False)
            curve.append(point)
            if cert.t in state_by_draw:
                issues.append(dict(job=job, draws=cert.t,error="Duplicate saved draw count"))
            state_by_draw[cert.t] = point
        curve.sort(key=lambda x:x["draws"])
        curves[job], states[job] = curve, state_by_draw
        # Natural sets normally occur between saved checkpoints. Exact validation
        # is possible only where a full snapshot exists at that same draw count.
        natural_snapshot_matches = []
        for natural in naturals:
            if natural["draws"] not in state_by_draw:
                continue
            saved = state_by_draw[natural["draws"]]
            match = dict(draws=natural["draws"], state_identical=natural["state_sha256"]==saved["state_sha256"],
                         intervals_identical=natural["lo_hi_sha256"]==saved["interval_sha256"])
            natural_snapshot_matches.append(match)
            if not match["state_identical"] or not match["intervals_identical"]:
                issues.append(dict(job=job,error="Natural/offline same-draw mismatch",**match))
        retained_internal = max([(x.get("context") or {}).get("published_before_check") or 0 for x in naturals]+[0])
        last = natural_summary(naturals[-1]) if naturals else None
        summary = {k:cell[k] for k in ("job","arm","policy","seed","replicate","outer_s","inner_s","complete","outcome","published","wall_s")}
        summary.update(snapshot_count=len(curve), natural_check_count=len(naturals),
                       recorded_attempt_deadline_monotonic=attempt_deadline,
                       snapshots_recorded_past_attempt_deadline=[x["draws"] for x in curve if x["past_attempt_deadline"] is True],
                       natural_checks_past_solve_deadline=[x["draws"] for x in naturals
                           if (x.get("context") or {}).get("solve_remaining_s",0) < 0],
                       natural_checks_recorded_past_attempt_deadline=[x["draws"] for x in naturals
                           if attempt_deadline is not None and x["monotonic_s"] > attempt_deadline],
                       checkpoint_draws_first=curve[0]["draws"] if curve else None,
                       checkpoint_draws_last=curve[-1]["draws"] if curve else None,
                       first_pointwise_all=crossing(curve,"exact_eligible_count",curve[0]["K"]) if curve else None,
                       first_offline_cumulative_all=crossing(curve,"offline_cumulative_eligible_count",curve[0]["K"]) if curve else None,
                       last_snapshot=curve[-1] if curve else None,
                       latest_natural_check=last,
                       max_engine_published_before_natural_check=retained_internal,
                       internally_retained_but_zero_returned=bool(retained_internal and cell.get("published")==0),
                       natural_snapshot_matches=natural_snapshot_matches,
                       observer_last_event=events[-1] if events else None,
                       observer_temp_files=[p.name for p in (folder/"observer").glob("*.tmp")])
        summaries.append(summary)
    comparisons=[]
    by_seed=defaultdict(list)
    for cell in summaries:by_seed[(cell["policy"],cell["seed"])].append(cell)
    for (policy,seed), group in sorted(by_seed.items()):
        for a,b in itertools.combinations(group,2):
            shared=sorted(set(states[a["job"]]) & set(states[b["job"]]))
            mismatches=[n for n in shared if states[a["job"]][n]["state_sha256"]!=states[b["job"]][n]["state_sha256"]]
            interval_mismatches=[n for n in shared if states[a["job"]][n]["interval_sha256"]!=states[b["job"]][n]["interval_sha256"]]
            comparisons.append(dict(policy=policy,seed=seed,a=a["job"],b=b["job"],
                relation=("cross_arm_same_contract" if a["arm"]!=b["arm"] and a["outer_s"]==b["outer_s"] else
                          "same_arm_cross_contract" if a["arm"]==b["arm"] else "cross_arm_cross_contract"),
                shared_checkpoint_count=len(shared),first_shared_draws=shared[0] if shared else None,
                last_shared_draws=shared[-1] if shared else None,
                all_shared_states_bitwise_identical=bool(shared) and not mismatches,
                mismatching_draws=mismatches,interval_mismatching_draws=interval_mismatches))
    seed_summary=[]
    for (policy,seed), group in sorted(by_seed.items()):
        seed_summary.append(dict(policy=policy,seed=seed,cells=[dict(job=c["job"],
            pointwise=c["first_pointwise_all"],offline_cumulative=c["first_offline_cumulative_all"],
            last_saved_draws=c["checkpoint_draws_last"],complete=c["complete"],returned_rows=c["published"])
            for c in group]))
    unchanged = all(sha(p)==digest for p,digest in all_input_hashes.items())
    assert unchanged
    result=dict(schema="BN13_OFFLINE_CHECKPOINT_ANALYSIS_V1",scope="Observed diagnostic states only; no new inference, no new publication, no production timing claim and no historical gate change",
        source_file=str(source),source_sha256=sha(source),script_sha256=sha(__file__),
        freeze_sha256=sha(runs/"FREEZE.json"),epsilon_exact=str(eps),
        offline_sets_calls=sum(len(c) for c in curves.values()),
        input_hashes=all_input_hashes,protected_inputs_unchanged=unchanged,
        cells=summaries,same_draw_comparisons=comparisons,per_seed_checkpoint_crossings=seed_summary,
        issues=issues,integrity_ok=not issues,
        cautions=["Observer I/O and earlier import consume the same attempt allowance; timings are instrumented diagnostics.",
                  "A snapshot passing valid_publication does not mean the production worker published it; require returned rows and contract checks for completion.",
                  "Offline cumulative eligibility uses a different check schedule and is a counterfactual diagnostic only.",
                  "Saved crossings have 16384-draw resolution and do not prove interval monotonicity or a unique first threshold.",
                  "Natural width eligibility is the observer's floating comparison; exact predicates were replayed only for complete saved accumulators."])
    (output/"CHECKPOINT_ANALYSIS.json").write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")
    (output/"CHECKPOINT_CURVES.json").write_text(json.dumps(curves,indent=2,sort_keys=True,allow_nan=False)+"\n")
    lines=["# BN_13 offline checkpoint analysis","",result["scope"],"",
           "| Observed cell | Returned | Saved draws | First saved pointwise-all bracket | Last natural already-retained rows |",
           "|---|---:|---:|---|---:|"]
    for c in summaries:
        cr=c["first_pointwise_all"] or {}
        bracket=(f"({cr.get('lower_saved_not_all_draws')}, {cr.get('upper_saved_all_draws')}]" if cr.get("status")=="OBSERVED_AT_SAVED_CHECKPOINT" else "not observed")
        lines.append(f"| {c['job']} | {c['published']} | {c['checkpoint_draws_last']} | {bracket} | {c['max_engine_published_before_natural_check']} |")
    lines += ["","Same-draw comparisons:",""]
    for c in comparisons:
        lines.append(f"- {c['a']} versus {c['b']}: {c['shared_checkpoint_count']} shared checkpoints; state bitwise identity {c['all_shared_states_bitwise_identical']}; mismatches {c['mismatching_draws']}.")
    lines += ["","Cautions:",""] + ["- "+x for x in result["cautions"]]
    lines += ["",f"Integrity issues: {len(issues)}. Offline inversions: {result['offline_sets_calls']}. Inputs unchanged: {unchanged}.",""]
    (output/"CHECKPOINT_ANALYSIS.md").write_text("\n".join(lines))
    print(json.dumps(dict(integrity_ok=not issues,observed_cells=len(summaries),offline_sets_calls=result['offline_sets_calls'],same_draw_comparisons=len(comparisons),issues=len(issues))))
    return 0 if not issues else 2


if __name__=="__main__":
    raise SystemExit(main())
