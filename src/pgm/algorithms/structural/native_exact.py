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

from ...planning.features import PlanningRefused, forecast_model
from . import cex_executor, core, reduction


VERSION = "admitted-native-contraction-1"
NATIVE_ROWS_PER_SECOND = 20_000_000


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


def solve(model, *, deadline, cap_bytes, configuration):
    """Return a core-style result or a typed refusal with an inspectable trace."""
    started = time.monotonic()
    _poll(deadline, "native exact entry")
    if not isinstance(configuration, dict):
        raise ValueError("native exact configuration must be an object")
    identity = configuration.get("identity")
    scout = configuration.get("support_scout", False)
    scout_seconds = configuration.get("scout_seconds", 0.0)
    if type(scout) is not bool or isinstance(scout_seconds, bool) or not isinstance(scout_seconds, (int, float)) or not math.isfinite(scout_seconds) or scout_seconds < 0:
        raise ValueError("invalid native exact scout configuration")
    trace = dict(version=VERSION, forecast_role="scheduling only; the executor certifies the result",
                 selected=None, identity_admitted=_admitted(identity, model, deadline, cap_bytes),
                 scout={"requested": scout}, native_rows_per_second=NATIVE_ROWS_PER_SECOND)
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
            proposed = reduction.reduce(model, deadline=scout_deadline)
            info["reduction"] = proposed["stats"]
            if proposed["status"] == "ZERO_EVIDENCE":
                _poll(deadline, "support scout zero-evidence return")
                return dict(status="ZERO_EVIDENCE", intervals=None, points=None,
                            stats={"native_exact": trace, "total_s": time.monotonic()-started})
            rm = proposed["model"]
            if not rm["cards"]:
                intervals, points = reduction.lift(proposed, [], [])
                core.verify_output(intervals, points)
                _poll(deadline, "fixed support publication")
                trace["selected"] = "support_reduction_exact"
                info.update(status="FIXED", actual_s=time.monotonic()-scout_started)
                return dict(status="EXACT_OR_ENCLOSED_PROTOTYPE", intervals=intervals, points=points,
                            decoder=proposed["decoder"], reduction_certificate=proposed.get("certificate"),
                            stats={"native_exact": trace, "components": [], "total_s": time.monotonic()-started})
            candidate = forecast_model(rm, deadline=scout_deadline,
                                       memory_bytes=max(1, cap_bytes-core.rss_bytes()))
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
        return dict(status="REFUSED", refusal="FORECAST", reason="no physical native plan fits the remaining allowance",
                    intervals=None, points=None, stats={"native_exact": trace, "total_s": time.monotonic()-started})
    trace["selected"] = "reduced_native" if reduced is not None else "identity_native"
    trace["physical_forecast"] = selected_forecast
    try:
        result = cex_executor.execute(selected_model, selected_forecast["order"], deadline=deadline,
                                      cap_bytes=cap_bytes, host_reserved_bytes=core.rss_bytes())
    except cex_executor.Stop as exc:
        trace["executor_refusal"] = dict(kind=exc.kind, reason=exc.reason, stats=exc.stats)
        return dict(status="REFUSED", refusal=exc.kind, reason=exc.reason, intervals=None, points=None,
                    stats={"native_exact": trace, "total_s": time.monotonic()-started})
    if result.get("status") == "ZERO_EVIDENCE":
        return dict(result, stats={"native_exact": trace, "executor": result.get("stats"), "total_s": time.monotonic()-started})
    intervals, points = result["intervals"], result["points"]
    if reduced is not None:
        intervals, points = reduction.lift(reduced, intervals, points)
    core.verify_output(intervals, points)
    _poll(deadline, "native exact publication")
    component = dict(route="support", stats=result.get("stats"), certificate=result.get("certificate"),
                     discovery=[dict(kind="admitted_native_order", physical_forecast=selected_forecast)])
    return dict(status=result["status"], intervals=intervals, points=points, certificate=result.get("certificate"),
                decoder=reduced["decoder"] if reduced is not None else [{"kind": "identity", "variable": v} for v in range(len(model["cards"]))],
                reduction_certificate=reduced.get("certificate") if reduced is not None else None,
                stats={"native_exact": trace, "components": [component], "total_s": time.monotonic()-started})
