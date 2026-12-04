"""Bounded deterministic certificates after a typed local block refusal.

The primary result is retained. This optional computation neither replaces the
probability model nor spends PAC risk; it works with exact rational conditionals
on the original evidence-restricted model. All rows still cross the common
worker/controller publication boundaries.
"""
from fractions import Fraction as F
import time

MAX_MEMORY_BYTES = 64 << 20
PROCESS_RESERVE_BYTES = 16 << 20
MAX_PASSES = 1
GRID = 1 << 52


def _compact(lo, hi):
    """Outward rational endpoints, with a coordinatewise epsilon-safe midpoint."""
    lo, hi = F(lo), F(hi)
    lower = F((lo.numerator * GRID) // lo.denominator, GRID)
    upper = F(-((-hi.numerator * GRID) // hi.denominator), GRID)
    return lower, upper, (lower + upper) / 2


def after_block_refusal(primary, bound, context, compute_deadline):
    if (context.policy != "automatic" or context.mode == "exact"
            or primary.get("outcome") not in {"NUMERIC_RANGE_REFUSED", "LOCAL_CONSTRUCTION_LIMIT",
                                             "CONSTRUCTION_FORECAST_REFUSED", "EXACT_ROUTE_UNAVAILABLE"}):
        return primary
    if primary.get("outcome") == "LOCAL_CONSTRUCTION_LIMIT":
        local = (primary.get("mechanism") or {}).get("local_construction_limit") or {}
        if (local.get("phase") not in {"contract", "constant_block_recovery"}
                or local.get("source_phase") not in {"contract", "recover"}
                or not isinstance(local.get("remaining_outer_s"), (int, float))
                or not local["remaining_outer_s"] > 0):
            return primary
    if primary.get("outcome") == "CONSTRUCTION_FORECAST_REFUSED":
        policy = (primary.get("mechanism") or {}).get("memory_policy") or {}
        tried = policy.get("ladder_tried")
        if (not isinstance(tried, list) or policy.get("cap_used") is not None
                or not any(isinstance(t, dict) and t.get("fits_memory") is True
                           and t.get("fits_time") is False and t.get("fits") is False for t in tried)
                or any(not isinstance(t, dict) or t.get("fits") is not False for t in tried)):
            return primary
    problem = context.bound_problem(bound)
    from ..algorithms.structural import conditional_bounds
    from ..planning.arithmetic import rational_arithmetic
    from ..planning.lifecycle import WorkWindow
    from ..validation.publication import normalize_result, merge_row
    import psutil

    # Validate before doing optional work. A malformed primary is a defect,
    # never a reason to hide its rows behind a different computation.
    prior = normalize_result(primary, bound.inventory, bound.binding, context.epsilon)
    selected = {(row["var"], row["state"]): row for row in prior["answers"]
                if row["guarantee"] != "NOT_PUBLISHED"}
    started = time.monotonic()
    window = WorkWindow.create(started,compute_deadline)
    allowance = max(0.,window.work_end-started)
    configuration = (context.configuration or {}).get("conditional_bounds") or {}
    passes = configuration.get("max_passes", MAX_PASSES)
    if type(passes) is not int or not 0 <= passes <= MAX_PASSES:
        raise ValueError("conditional bound pass allowance outside the frozen policy")
    record = dict(primary_outcome=primary["outcome"], primary_refusal=primary.get("refusal"),
                  primary_route=(primary.get("mechanism") or {}).get("route"),
                  max_passes=passes, allowance_s=allowance, produced_coordinates=0,
                  execution_window=window.record(), confidence_spent="0",
                  primary_published=prior['published'], publication_policy="first checked row stands")
    result = dict(primary)
    result["mechanism"] = dict(primary.get("mechanism") or {})
    result["mechanism"]["conditional_bounds"] = record
    if allowance <= 0:
        record.update(status="NOT_STARTED", reason="no remaining compute allowance", wall_s=0.0)
        return result
    available = min(MAX_MEMORY_BYTES, max(0, context.memory_bytes -
                    psutil.Process().memory_info().rss - PROCESS_RESERVE_BYTES))
    from ..runtime.progress import phase, checkpoint
    checkpoint(prior)
    # These rows have already crossed the checked publication boundary. Keep
    # the same first-publication set for the ordinary return path too: final
    # assembly may exhaust its window, and later narrower bounds cannot replace
    # a coordinate that has already been checkpointed.
    incremental=selected
    def on_bounds(variable, intervals):
        if variable in bound.evidence:return
        changed=False
        for state,interval in enumerate(intervals):
            key=(variable,state)
            if key in incremental or interval is None:continue
            lo,hi,point=_compact(*interval)
            if hi-lo>2*context.epsilon:continue
            incremental[key]=dict(var=variable,state=state,lo=str(lo),hi=str(hi),point=str(point),
                guarantee='EXACT' if lo==hi else 'DETERMINISTIC')
            changed=True
        if changed:
            phase('conditional.checkpoint')
            checkpoint(dict(answers=list(incremental.values()),positive_mass_witness=True,
                binding=bound.binding,outcome='PARTIAL'))
        phase('conditional.propagation')
    phase('conditional.preparation')
    bounds = conditional_bounds.solve(bound.model, queries=problem.queries,
        deadline=started + allowance, memory_bytes=available,
        epsilon=context.epsilon, max_passes=passes, arithmetic=rational_arithmetic(),on_bounds=on_bounds)
    record.update({key: value for key, value in bounds.items() if key != "bounds"})
    record["wall_s"] = time.monotonic() - started
    if bounds.get('status') in {'CONFLICT','INVALID_MODEL'}:
        from ..validation.publication import AdapterRefused
        raise AdapterRefused('CERTIFICATE_DEFECT','conditional continuation contradicted its validated source or bounds')
    if bounds.get("positive_mass_witness") is not True:
        return result
    phase('conditional.assembly')
    new_rows = []
    for variable, intervals in sorted(bounds.get("bounds", {}).items()):
        # Evidence rows are owned by the common controller, after it sees the
        # global witness. Workers publish only the nonobserved inventory.
        if variable in bound.evidence:
            continue
        if time.monotonic() >= compute_deadline:
            record["publication_stop"] = "compute deadline during optional assembly"
            break
        for state, interval in enumerate(intervals):
            if time.monotonic() >= compute_deadline:
                record["publication_stop"] = "compute deadline during optional assembly"
                break
            if interval is None:
                continue
            lo, hi, point = _compact(*interval)
            if hi - lo > 2 * context.epsilon:
                continue
            new_rows.append(dict(var=int(variable), state=state, lo=str(lo), hi=str(hi), point=str(point),
                                 guarantee="EXACT" if lo == hi else "DETERMINISTIC"))
    local = normalize_result(dict(answers=new_rows, positive_mass_witness=True,
        binding=bound.binding, outcome="PARTIAL"), bound.inventory, bound.binding, context.epsilon)
    for row in local["answers"]:
        if row["guarantee"] != "NOT_PUBLISHED":
            key = (row['var'], row['state'])
            # Still detect conflicting certificates; do not replace a previously
            # published row even with a better label or narrower interval.
            if key in selected:
                merge_row(dict(selected), key, row)
            else:
                selected[key] = row
    record["produced_coordinates"] = len(selected) - prior['published']
    record["primary_published"] = prior["published"]
    if record['produced_coordinates']:
        result["mechanism"] = dict(route="conditional_bounds",
            primary_mechanism=dict(primary.get("mechanism") or {}),
            conditional_bounds=record, inference_kind="deterministic_conditional_enclosure")
    result.update(answers=list(selected.values()), positive_mass_witness=True,
                  outcome="PARTIAL" if selected else primary.get("outcome", "REFUSED"))
    phases = dict(result.get("phases_s") or {})
    phases["conditional_bounds"] = time.monotonic() - started
    result["phases_s"] = phases
    checkpoint(result)
    return result


def after_range_refusal(primary, bound, context, compute_deadline):
    """Retain the original range-only helper contract for historical callers."""
    if primary.get("outcome") != "NUMERIC_RANGE_REFUSED":
        return primary
    return after_block_refusal(primary, bound, context, compute_deadline)
