"""Optional comparison of two already admitted positive pairwise schedules.

Both kernel prices include global and demanded work. Only the physical units
within one kernel share a coefficient. No admission or certificate uses a fit.
"""
from __future__ import annotations

import hashlib
import json
import math
import time

from .pairwise_rates import CALIBRATION, RATES
from ..runtime.deadlines import publication_reserve
from ..runtime.envelope import native_forecast_fits, structural_compute_allowance

SCHEMA = "pgm.pairwise-cost/1"
MAX_SECONDS = .005
MAX_BYTES = 2 << 20


def _seconds(key, *features):
    rates = RATES[key]
    if (not any(rates) or any(not math.isfinite(x) or x < 0 for x in rates)
            or any(type(x) is not int or x < 0 for x in features)):
        raise ValueError("missing or unsafe phase price")
    result = sum(w * x for w, x in zip(rates, features, strict=True))
    if not math.isfinite(result):
        raise ValueError("nonfinite phase price")
    return result


def _poll(deadline):
    if time.monotonic() >= deadline:
        raise TimeoutError("optional cost deadline")


def _stream_work(groups, projection, deadline):
    """Global legacy arithmetic before invariant savings, plus queried updates."""
    global_ops = full_recovery = full_units = 0
    for m, n in groups:
        _poll(deadline)
        if not 0 <= m <= min(62, n):
            raise ValueError("unsafe color classes")
        count = 1 << m
        a, b = (max(m, 1) - 1).bit_length(), m.bit_length()
        tree = (1 << a) - 1 + 2*n*((1 << b) - 1) + (count - 1)*(a + 2*n*b)
        global_ops += tree + count*(2*n + 1)
        full_recovery += count*m//2 + 4*n*count
        full_units += count*(m+n)
    if projection is None:
        return global_ops, full_recovery, full_units
    recovery = projection["retained_arithmetic"] - global_ops
    if (not projection["native_admissible"] or not 0 <= recovery <= full_recovery
            or global_ops + full_recovery != projection["full_arithmetic"]):
        raise ValueError("inconsistent stream projection")
    return global_ops, recovery, projection["projected_scheduling_units"]


def _quote(route, common, entries, variables, work, memory):
    forward, recovery = work
    phases = dict(common, preparation_enclosure=_seconds(route+"_host", 1, entries, variables),
                  global_kernel=_seconds(route+"_kernel", forward),
                  recovery_kernel=_seconds(route+"_kernel", recovery))
    total = sum(phases.values())
    if not math.isfinite(total) or total <= 0:
        raise ValueError("invalid remaining cost")
    return dict(schema=SCHEMA, calibration=CALIBRATION, phases_seconds=phases,
                unit_kind="legacy add+mul upper estimate" if route == "stream" else "bag rows",
                global_units=forward, recovery_units=recovery, memory_bytes=memory,
                remaining_seconds=total, fixed_overhead_included=True,
                meaning="fitted scheduling seconds only; independent admission and checks required")


def winner(quotes):
    """Stable incumbent tie. Refuse a comparison on unlike records."""
    for q in quotes.values():
        t = q["remaining_seconds"]
        if (q["schema"] != SCHEMA or q["calibration"] != CALIBRATION
                or not q["fixed_overhead_included"] or not math.isfinite(t) or t <= 0):
            raise ValueError("incomparable complete prices")
    return min(("stream", "support"), key=lambda route: quotes[route]["remaining_seconds"])


def select(meta, request, remaining, legacy, rate, entered, started):
    """Use bounded summaries only. On optional failure leave legacy untouched."""
    seconds = min(MAX_SECONDS, .01 * max(0., remaining))
    deadline = started + seconds
    info = dict(status="RETAINED", time_limit_s=seconds, byte_limit=MAX_BYTES)
    meta["method_choice"] = info
    try:
        _poll(deadline)
        groups = meta["bipartition_sizes"]
        cards, evidence = meta["cards"], meta["evidence"]
        n, q = len(cards), meta["query_contract"]["requested_coordinates"]
        cap = request.memory_mib << 20
        workspace = (256 << 10) + 2048*n + 16384*len(groups) + 512*q
        info["estimated_bytes"] = workspace
        # Binary pairwise scopes have at most two axes. Also leave room for
        # the ordinary plan/transport and its independent encoded-size check.
        bits = sum((x.bit_length()+7)//8 for x in (request.seed, request.epsilon.numerator,
                   request.epsilon.denominator, request.delta.numerator, request.delta.denominator))
        descriptor = 8192 + 128*n + 224*len(evidence) + 416*meta["n_factors"] + 224*q + 4*bits
        retained = meta["inspection_memory_estimate_bytes"]
        if workspace > MAX_BYTES or retained + descriptor + 2*workspace + (1 << 20) > cap:
            raise MemoryError("optional comparison workspace")
        native = meta["native_forecast"]
        if (not groups or any(c != 2 for c in cards) or not native
                or not meta["stream_native_admissible"] or meta.get("stream_query_forecast_refusal")
                or native.get("query_discount_refusal")):
            raise ValueError("missing compatible physical schedules")
        free = {v for v in range(n) if v not in evidence}
        mask = free if request.queries is None else {v for v, _ in request.queries} & free
        selected = None if mask == free else sorted(mask)
        projection = (legacy[0].get("configuration") or {}).get("query_stream_forecast")
        if (native.get("query_variables") != selected or (projection or {}).get("query_variables") != selected
                or len(native["order"]) != len(free) or set(native["order"]) != free):
            raise ValueError("incomparable order or demand")
        stream_global, stream_reverse, units = _stream_work(groups, projection, deadline)
        stream_bytes = (projection["native_memory_bytes"] if projection else meta["stream_native_memory_bytes"])
        f = native["sum_product"] if selected is None else native["forward_volume"]
        r = f if selected is None else native["selected_reverse_volume"]
        if (not 0 <= r <= f or f <= 0 or native["sum_product"] != (f+r+1)//2
                or type(stream_bytes) is not int or not 0 < stream_bytes <= min(512 << 20, cap)):
            raise ValueError("unsafe physical estimate")
        entries = meta["source_entries"]
        common = dict(startup_plan_cleanup=_seconds("startup_plan_cleanup", 1),
                      worker_parse=_seconds("worker_parse", 1, entries),
                      transport_check_output=_seconds("transport_check_output", 1, q))
        prices = dict(stream=_quote("stream", common, entries, len(mask),
                                    (stream_global, stream_reverse), stream_bytes),
                      support=_quote("support", common, entries, len(mask), (f, r),
                                     native["native_bytes_estimate"]))
        first = winner(prices)
        shell = _seconds("api_shell", 1)
        token = dict(selected=first, order=native["order"], mask=selected, quotes=prices)
        digest = hashlib.sha256(json.dumps(token, sort_keys=True, allow_nan=False,
                                           separators=(",", ":")).encode()).hexdigest()
        stream = dict(legacy[0], configuration=dict(legacy[0].get("configuration") or {}))
        contract = dict(backend="structural", structural_route="support", allowance_fraction=1.0,
                        configuration=dict(native_exact=dict(identity=native, support_scout=False,
                            scout_seconds=0., rows_per_second=rate, source_dag_fallback=False)))
        options = {"stream": stream, "support": contract}
        for route, option in options.items():
            option["configuration"].update(choice_id=digest, complete_cost=prices[route])
            option["reason"] = (("minimum remaining complete cost; stream wins ties" if route == first
                                 else "other admitted deterministic route after refusal") + " / " + route)
        ordered = [options[first], options["support" if first == "stream" else "stream"], *legacy[1:]]
        elapsed = time.monotonic() - entered
        available = max(0., remaining - elapsed)
        allowance = structural_compute_allowance(available)
        if (type(units) is not int or not 0 < units <= rate*allowance
                or not native_forecast_fits(native, allowance=allowance, memory_bytes=min(cap, 3 << 30),
                                            rows_per_second=rate)
                or prices[first]["remaining_seconds"] > available):
            raise ValueError("admission or remaining window")
        paid = max(0., request.budget - publication_reserve(request.budget) - remaining) + elapsed
        _poll(deadline)
        info.update(status="PRICED", id=digest, selected=first, quotes=prices, paid_controller_s=paid,
                    api_shell_estimate_s=shell, source_entries=entries, requested_variables=len(mask),
                    coordinates=q, total_api_s={k: paid+shell+v["remaining_seconds"] for k,v in prices.items()})
        meta["inspection_memory_estimate_bytes"] = retained + workspace
        return ordered
    except (KeyError, TypeError, ValueError, OverflowError, MemoryError, TimeoutError) as exc:
        info["reason"] = type(exc).__name__ + " " + str(exc)[:120]
        return legacy
    finally:
        info["construction_s"] = time.monotonic() - started
