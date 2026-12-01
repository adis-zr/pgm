"""Execute the physical contraction that the automatic policy admitted.

The scheduling forecast is not a certificate.  The unchanged native executor
checks the order, exact source values, resource admission and every numerical
enclosure.  This entry point never substitutes rational source-DAG work for a
native forecast.  A support scout may propose a reduced representation, but it
must finish and obtain its own physical admission before any inference starts.
"""
from __future__ import annotations

import math
import time
from fractions import Fraction

from ...planning.features import PlanningRefused, forecast_model, refine_native_order
from . import cex_executor, core, reduction


VERSION = "admitted-native-contraction-query-5"
NATIVE_ROWS_PER_SECOND = 20_000_000
NO_ADMITTED_NATIVE_PLAN = "NO_ADMITTED_NATIVE_PLAN"


def _poll(deadline, where):
    if time.monotonic() >= deadline:
        raise TimeoutError(where)


def _admitted(forecast, model, deadline, cap_bytes):
    """One scheduling predicate, independent of certificate validity."""
    if not isinstance(forecast, dict):
        return False
    work, memory = forecast.get("sum_product"), forecast.get("native_bytes_estimate")
    order = forecast.get("order")
    active = [v for v in range(len(model["cards"])) if v not in model.get("evidence", {})]
    if not isinstance(order, list) or any(type(v) is not int for v in order) or sorted(order) != active:
        return False
    return (type(work) is int and work >= 0 and type(memory) is int and memory >= 0
            and memory <= cap_bytes
            and work <= NATIVE_ROWS_PER_SECOND * max(0.0, deadline - time.monotonic()))


def _scout_bytes(model, deadline):
    """Conservative payload forecast before the retained Python reduction.

    It covers simultaneous sparse maps, tuples, decoder/witness containers and
    the dense reduced tables.  This is a construction estimate, not an allocator
    cap; the request's process-tree RSS supervisor remains authoritative.
    Exact factor values are shared, not multiplied by this reduction.
    """
    total = 4096 + len(model["cards"]) * 2048 + sum(model["cards"]) * 512
    for factor in model["factors"]:
        _poll(deadline, "support scout memory forecast")
        total += 512 + len(factor["values"]) * (768 + 96 * len(factor["scope"]))
    return total


def _query_lift(reduced, intervals, points, query_variables):
    """Apply the checked support decoder only to requested original rows."""
    if query_variables is None:
        return reduction.lift(reduced, intervals, points)
    selected = frozenset(query_variables)
    out_i, out_p = [], []
    for v, d in enumerate(reduced["decoder"]):
        if v not in selected:
            out_i.append(None); out_p.append(None)
        elif d["kind"] == "fixed":
            row = [Fraction(int(a == d["state"])) for a in range(d["cardinality"])]
            out_p.append(row); out_i.append([(x, x) for x in row])
        else:
            reduced_v, mapping = d["variable"], d["state_map"]
            if intervals[reduced_v] is None or points[reduced_v] is None:
                raise AssertionError("requested decoder row was not computed")
            out_p.append([Fraction(0) if a is None else points[reduced_v][a] for a in mapping])
            out_i.append([(Fraction(0), Fraction(0)) if a is None else intervals[reduced_v][a] for a in mapping])
    return out_i, out_p


def _reduced_queries(reduced, query_variables):
    if query_variables is None:
        return None
    return tuple(sorted({reduced["decoder"][v]["variable"] for v in query_variables
                         if reduced["decoder"][v]["kind"] != "fixed"}))


def _verify_rows(intervals, points):
    # Each present row is complete, even for a single requested coordinate.
    # Missing variables are an explicit internal sentinel, never a zero row.
    if len(intervals) != len(points):
        raise AssertionError("mismatched query output lengths")
    present = [(i, p) for i, p in zip(intervals, points) if i is not None]
    if any((i is None) != (p is None) for i, p in zip(intervals, points)):
        raise AssertionError("mismatched query row inventory")
    core.verify_output([i for i, _ in present], [p for _, p in present])


def solve(model, *, deadline, cap_bytes, configuration, query_variables=None, publication_deadline=None):
    """Return a core-style result or a typed refusal with an inspectable trace."""
    publication_deadline = core._publication_limit(deadline, publication_deadline)
    started = time.monotonic()
    _poll(deadline, "native exact entry")
    if not isinstance(configuration, dict):
        raise ValueError("native exact configuration must be an object")
    query_variables = cex_executor.normalize_query_variables(query_variables, model["cards"], model.get("evidence", {}))
    identity = configuration.get("identity")
    scout = configuration.get("support_scout", False)
    scout_seconds = configuration.get("scout_seconds", 0.0)
    if type(scout) is not bool or isinstance(scout_seconds, bool) or not isinstance(scout_seconds, (int, float)) or not math.isfinite(scout_seconds) or scout_seconds < 0:
        raise ValueError("invalid native exact scout configuration")
    trace = dict(version=VERSION, forecast_role="scheduling only; the executor certifies the result",
                 selected=None, executor_started=False,
                 identity_admitted=_admitted(identity, model, deadline, cap_bytes),
                 scout={"requested": scout}, native_rows_per_second=NATIVE_ROWS_PER_SECOND)
    if query_variables is not None:
        trace["query_variables"] = list(query_variables)
    selected_model, selected_forecast, reduced = model, identity, None
    if not trace["identity_admitted"]:
        selected_forecast = None

    if scout and scout_seconds > 0:
        scout_started = time.monotonic()
        scout_deadline = min(deadline, scout_started + scout_seconds)
        info = trace["scout"]
        proposed = rm = candidate = None
        try:
            estimate = _scout_bytes(model, scout_deadline)
            headroom = max(0, cap_bytes - core.rss_bytes())
            info.update(estimated_payload_bytes=estimate, rss_headroom_bytes=headroom)
            if estimate > headroom:
                raise PlanningRefused("MEMORY", "support scout payload forecast exceeds request headroom")
            from . import closure_scout
            proposed = closure_scout.reduce(model, deadline=scout_deadline, byte_ceiling=headroom)
            info["reduction"] = proposed["stats"]
            if proposed["status"] == "ZERO_EVIDENCE":
                _poll(deadline, "support scout zero-evidence return")
                return dict(status="ZERO_EVIDENCE", intervals=None, points=None,
                            stats={"native_exact": trace, "total_s": time.monotonic()-started})
            rm = proposed["model"]
            if not rm["cards"]:
                _poll(deadline, 'fixed support proof entry')
                intervals, points = _query_lift(proposed, [], [], query_variables)
                _verify_rows(intervals, points)
                _poll(publication_deadline, "fixed support publication")
                trace["selected"] = "support_reduction_exact"
                info.update(status="FIXED", actual_s=time.monotonic()-scout_started)
                return dict(status="EXACT_OR_ENCLOSED_PROTOTYPE", intervals=intervals, points=points,
                            decoder=proposed["decoder"], reduction_certificate=proposed.get("certificate"),
                            stats={"native_exact": trace, "components": [], "total_s": time.monotonic()-started})
            # Reduction remains locally bounded. With no currently admitted
            # incumbent, finish its first physical forecast under the attempt
            # deadline. Improving an admitted incumbent keeps the scout cutoff.
            incumbent_admitted = _admitted(selected_forecast, selected_model, deadline, cap_bytes)
            forecast_deadline = scout_deadline if incumbent_admitted else deadline
            forecast_headroom = cap_bytes - core.rss_bytes()
            info.update(physical_forecast_mode="optional_improvement" if incumbent_admitted else "first_usable_plan",
                        incumbent_admitted_at_forecast=incumbent_admitted,
                        physical_forecast_deadline_monotonic=forecast_deadline,
                        physical_forecast_rss_headroom_bytes=forecast_headroom)
            candidate = forecast_model(rm, deadline=forecast_deadline,
                                       memory_bytes=max(1, forecast_headroom),
                                       query_variables=_reduced_queries(proposed, query_variables))
            info["physical_forecast"] = candidate
            usable = _admitted(candidate, rm, deadline, cap_bytes)
            # The compared work is the same native physical-volume measure.
            # Equal work does not repay optional remapping, so identity wins ties.
            better = selected_forecast is None or candidate["sum_product"] < selected_forecast["sum_product"]
            if usable and better:
                selected_model, selected_forecast, reduced = rm, candidate, proposed
                info["status"] = "SELECTED"
            else:
                info["status"] = "NOT_ADMITTED" if not usable else "NO_WORK_REDUCTION"
        except (PlanningRefused, TimeoutError, MemoryError) as exc:
            info.update(status="REFUSED", kind=getattr(exc, "kind", "MEMORY" if isinstance(exc, MemoryError) else "DEADLINE"),
                        reason=str(exc)[:240])
        finally:
            info["actual_s"] = time.monotonic()-scout_started
            # A rejected optional representation must not stay alive while the
            # original plan executes.  Only selected_model/reduced own a winner.
            proposed = rm = candidate = None

    if not _admitted(selected_forecast, selected_model, deadline, cap_bytes):
        trace["selected"] = None
        return dict(status=NO_ADMITTED_NATIVE_PLAN, refusal="FORECAST", reason="no physical native plan fits the remaining allowance",
                    intervals=None, points=None, stats={"native_exact": trace, "total_s": time.monotonic()-started})
    remaining = max(0.0, deadline-time.monotonic())
    execution_queries = query_variables if reduced is None else _reduced_queries(reduced, query_variables)
    native_seconds = selected_forecast["sum_product"] / NATIVE_ROWS_PER_SECOND
    refinement_seconds = min(0.5, native_seconds, max(0.0, remaining-native_seconds))
    if refinement_seconds > 0:
        try:
            refined = refine_native_order(
                selected_model, selected_forecast,
                deadline=min(deadline, time.monotonic()+refinement_seconds),
                memory_bytes=max(1, cap_bytes-core.rss_bytes()),
                query_variables=execution_queries)
            selected_forecast = refined
            trace["order_refinement"] = selected_forecast.get("order_refinement")
        except (PlanningRefused, TimeoutError, MemoryError) as exc:
            # Every optional boundary preserves the complete incumbent, even
            # if admission inside the helper refuses before its own try block.
            trace["order_refinement"] = dict(status="REFUSED",
                kind=getattr(exc, "kind", "MEMORY" if isinstance(exc, MemoryError) else "DEADLINE"),
                reason=str(exc)[:240])
    else:
        trace["order_refinement"] = dict(status="SKIPPED", reason="no time beyond incumbent native forecast")
    if not _admitted(selected_forecast, selected_model, deadline, cap_bytes):
        trace["selected"] = None
        return dict(status=NO_ADMITTED_NATIVE_PLAN, refusal="FORECAST", reason="native plan no longer fits after bounded order refinement",
                    intervals=None, points=None, stats={"native_exact": trace, "total_s": time.monotonic()-started})
    trace["selected"] = "reduced_native" if reduced is not None else "identity_native"
    trace["physical_forecast"] = selected_forecast
    trace["executor_started"] = True
    try:
        result = cex_executor.execute(selected_model, selected_forecast["order"], deadline=deadline,
                                      cap_bytes=cap_bytes, host_reserved_bytes=core.rss_bytes(),
                                      query_variables=execution_queries)
    except cex_executor.Stop as exc:
        trace["executor_refusal"] = dict(kind=exc.kind, reason=exc.reason, stats=exc.stats)
        return dict(status="REFUSED", refusal=exc.kind, reason=exc.reason, intervals=None, points=None,
                    stats={"native_exact": trace, "total_s": time.monotonic()-started})
    if result.get("status") == "ZERO_EVIDENCE":
        return dict(result, stats={"native_exact": trace, "executor": result.get("stats"), "total_s": time.monotonic()-started})
    intervals, points = result["intervals"], result["points"]
    _poll(deadline, 'native exact final proof entry')
    if reduced is not None:
        intervals, points = _query_lift(reduced, intervals, points, query_variables)
    _verify_rows(intervals, points)
    _poll(publication_deadline, "native exact publication")
    component = dict(route="support", stats=result.get("stats"), certificate=result.get("certificate"),
                     discovery=[dict(kind="admitted_native_order", physical_forecast=selected_forecast)])
    return dict(status=result["status"], intervals=intervals, points=points, certificate=result.get("certificate"),
                decoder=reduced["decoder"] if reduced is not None else [{"kind": "identity", "variable": v} for v in range(len(model["cards"]))],
                reduction_certificate=reduced.get("certificate") if reduced is not None else None,
                stats={"native_exact": trace, "components": [component], "total_s": time.monotonic()-started})


def source_dag_fallback(model, *, deadline, cap_bytes, epsilon, native_result, publication_deadline=None):
    """A bounded source-DAG alternative, only after native admission declined.

    No reduced graph, physical native rate, or comparison of unlike scalar
    counts is used.  The inherited DAG checker proves the normalization error;
    exact arithmetic on its normalized model is not necessarily exact inference
    on the original model.  Process-tree supervision remains the memory bound.
    """
    from . import dag
    publication_deadline = core._publication_limit(deadline, publication_deadline)
    if (native_result.get("status") != NO_ADMITTED_NATIVE_PLAN
            or native_result.get("stats", {}).get("native_exact", {}).get("executor_started") is not False):
        raise ValueError("source DAG fallback requires a pre-execution native admission refusal")
    started = time.monotonic()
    trace = dict(trigger=NO_ADMITTED_NATIVE_PLAN, source="original_bound_model",
                 planning_cap_s=2.0, status="STARTED")
    stats = dict(native_result.get("stats") or {})
    stats["source_dag_fallback"] = trace
    try:
        _poll(deadline, "source DAG fallback entry")
        headroom = cap_bytes-core.rss_bytes()
        trace["rss_headroom_before_plan_bytes"] = headroom
        if headroom <= 0:
            raise MemoryError("no RSS headroom for source DAG planning")
        plan_deadline = min(deadline, time.monotonic()+2.0)
        plan = dag.plan(model, deadline=plan_deadline, epsilon=epsilon)
        trace["planning_s"] = time.monotonic()-started
        _poll(deadline, "source DAG fallback execution admission")
        headroom = cap_bytes-core.rss_bytes()
        trace["rss_headroom_before_execution_bytes"] = headroom
        if headroom <= 0:
            raise MemoryError("no RSS headroom for source DAG execution")
        result = dag.execute_plan(plan, deadline=deadline)
        # First assert certificate geometry independently of the caller's
        # tolerance.  A valid enclosure may still be too wide for this request;
        # that is a typed accuracy refusal, not a malformed-certificate claim.
        _poll(deadline, 'source DAG fallback proof entry')
        core.verify_output(result["intervals"], result["points"], epsilon=1)
        for bounds, points in zip(result["intervals"], result["points"]):
            _poll(deadline, "source DAG fallback accuracy admission")
            if any(max(point-lo, hi-point) > epsilon for (lo, hi), point in zip(bounds, points)):
                raise PlanningRefused("WIDTH", "source DAG enclosure exceeds requested epsilon")
        _poll(publication_deadline, "source DAG fallback publication")
    except (dag.Unsupported, PlanningRefused, TimeoutError, MemoryError) as exc:
        kind = getattr(exc, "kind", "MEMORY" if isinstance(exc, MemoryError) else "DEADLINE" if isinstance(exc, TimeoutError) else "REPRESENTATION")
        trace.update(status="REFUSED", kind=kind, reason=str(exc)[:240], actual_s=time.monotonic()-started)
        return dict(status="REFUSED", refusal=kind, reason=str(exc)[:240], intervals=None, points=None,
                    dispatch_route="source_dag_fallback", stats=stats)
    delta = result["certificate"]["delta"]
    exact_original = delta == 0
    trace.update(status="CERTIFIED", actual_s=time.monotonic()-started,
                 normalization_delta=str(delta), exact_original_model=exact_original)
    stats["components"] = [dict(route="dag", stats=result.get("stats"), certificate=result.get("certificate"),
                                discovery=[dict(kind="source_dag_fallback", source="original_bound_model")])]
    stats["total_s"] = stats.get("total_s", 0.0) + time.monotonic()-started
    return dict(result, stats=stats, dispatch_route="source_dag_fallback",
                inference_kind="exact_source_dag" if exact_original else "normalized_source_dag_with_checked_model_error",
                decoder=[dict(kind="identity", variable=v) for v in range(len(model["cards"]))])
