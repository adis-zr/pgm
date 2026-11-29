"""Structural adapter: the retained structural dispatcher (pairwise forest, source DAG, support contraction, binary
bipartite stream) on the validated model.  Deterministic enclosures with simplex-feasible points; observed
variables are not reported by this marginal-only adapter; no normalizer is supplied."""
from __future__ import annotations

from .base import AdapterContext, memory_policy, remaining


def modules():
    from ..algorithms.structural import core
    return core


def native_modules():
    from ..algorithms.structural import cex_executor, stream_float
    return cex_executor, stream_float


def run(bound, context: AdapterContext) -> dict:
    core = modules()
    memory_policy(core, context.memory_bytes)
    remaining(context.deadline)
    model = bound.model
    native_configuration = (context.configuration or {}).get("native_exact")
    native_active = context.policy == "automatic" and context.mode != "exact" and native_configuration is not None
    if native_active:
        from ..algorithms.structural import native_exact
        result = native_exact.solve(model, deadline=context.deadline,
                                    cap_bytes=min(context.memory_bytes, core.CEX_CAP_BYTES), configuration=native_configuration,
                                    query_variables=None if context.queries is None else tuple(sorted({v for v, _ in context.queries})))
        if (result.get("status") == native_exact.NO_ADMITTED_NATIVE_PLAN
                and native_configuration.get("source_dag_fallback") is True):
            result = native_exact.source_dag_fallback(model, deadline=context.deadline,
                        cap_bytes=min(context.memory_bytes, core.CEX_CAP_BYTES), epsilon=context.epsilon,
                        native_result=result)
        if result.get("status") in {"REFUSED", "ZERO_EVIDENCE", native_exact.NO_ADMITTED_NATIVE_PLAN}:
            zero = result["status"] == "ZERO_EVIDENCE"
            return {"outcome": "ZERO_EVIDENCE" if zero else result.get("refusal", "REFUSED"),
                    "answers": [], "binding": bound.binding, "positive_mass_witness": False if zero else None,
                    "mechanism": {"route": "structural", "structural_route": result.get("dispatch_route", "native_exact"),
                                  "stats": result.get("stats"), "reason": result.get("reason")}}
    else:
        project_stream = (context.policy == 'automatic' and context.mode != 'exact'
                          and context.structural_route == 'stream'
                          and (context.configuration or {}).get('query_stream_projection') is True
                          and context.queries is not None)
        if project_stream:
            result = core.solve(model, deadline=context.deadline, route=context.structural_route,
                                query_variables=tuple(sorted({v for v, _ in context.queries})))
        else:
            result = core.solve(model, deadline=context.deadline, route=context.structural_route)
    rows = []
    for v, (bounds, points) in enumerate(zip(result["intervals"], result["points"])):
        if bounds is None:
            continue
        if v in model.get("evidence", {}):
            continue
        for a, ((lo, hi), point) in enumerate(zip(bounds, points)):
            rows.append({"var": v, "state": a, "lo": str(lo), "hi": str(hi),
                         "point": str(point), "guarantee": "EXACT" if lo == hi else "DETERMINISTIC"})
    mechanism = {"route": "structural", "structural_route": context.structural_route,
                 "stats": result.get("stats"), "certificate": result.get("certificate"),
                 "reduction_certificate": result.get("reduction_certificate"),
                 "decoder": result.get("decoder"),
                 "normalizer": "not supplied by this marginal-only adapter"}
    if native_active:
        mechanism.update(structural_route=result.get("dispatch_route", "native_exact"),
                         inference_kind=result.get("inference_kind", "exact_elimination_with_checked_enclosure"))
    return {"outcome": "COMPLETE", "answers": rows, "binding": bound.binding,
            "positive_mass_witness": True, "Z": None, "mechanism": mechanism}
