"""Automatic dispatch prices the native plan it asks the worker to execute.

Forests retain precedence. Eligible deterministic positive pairwise requests
compare two admitted physical schedules by remaining cost. Other early
structural attempts execute an admitted compiled contraction, or a bounded
support-reduction scout followed by an independently admitted reduced plan.
If that attempt has no admitted native plan, a source-only DAG fallback is
retained exactly where the preceding policy already put structural work first.
These are deterministic rounding enclosures; strict exact requests retain the
legacy rational-capable dispatch. Rates, risk shares and the accepted default
are unchanged. No task identity or prior result participates in dispatch.
"""
from __future__ import annotations

import time

from . import experimental
from ..runtime.envelope import StructuralAllocation, native_forecast_fits
from ..runtime.deadlines import PUBLICATION_RESERVE_SECONDS

NAME = "automatic"
VERSION = "joint-field-1"
NEEDS_FORECAST = experimental.NEEDS_FORECAST
NATIVE_ROWS_PER_SECOND = experimental.NATIVE_ROWS_PER_SECOND
RISK_SHARES = dict(experimental.RISK_SHARES)
BACKENDS = experimental.BACKENDS
SUPPORT_SCOUT_SECONDS = 0.5
SUPPORT_SCOUT_FRACTION = 1 / 20


def _incumbent_first(meta, request, remaining):
    choices = experimental._candidates(meta, request, remaining, allow_binary_contraction=True)
    block_index = next(i for i, choice in enumerate(choices) if choice["backend"] == "block")
    quotient_index = next(i for i, choice in enumerate(choices) if choice["backend"] == "quotient")
    if quotient_index < block_index:
        # A rejected or unaffordable dense forecast says nothing about the cost
        # or quality of a representation we have not constructed.  Keep the
        # incumbent's remaining allowance intact; compression remains available
        # if the incumbent returns early without completing all requested rows.
        deferred = dict(choices.pop(quotient_index),
                        reason="checked quotient alternative after the incumbent block attempt",
                        allowance_fraction=1.0)
        choices.insert(block_index, deferred)  # block shifted left by the pop
    return choices


def _compute_share(remaining, fraction=1.0):
    return StructuralAllocation.create(0.0, max(0.0, remaining), fraction).compute_allowance


def _admitted_identity(meta, request, remaining, fraction=1.0):
    forecast = meta.get("native_forecast") or {}
    allowance = _compute_share(remaining, fraction)
    if not native_forecast_fits(forecast, allowance=allowance,
                                memory_bytes=request.memory_mib * (1 << 20),
                                rows_per_second=NATIVE_ROWS_PER_SECOND):
        return None
    return dict(forecast)


def candidates(meta, request, remaining, *, project_stream=True):
    from ..planning.competition import select
    entered = time.monotonic()
    legacy = _legacy_candidates(meta, request, remaining, project_stream=project_stream)
    choices = select(meta, request, remaining, legacy)
    if (request.mode == "deterministic" and project_stream and choices[0].get("structural_route") == "stream"
            and meta.get("pairwise_forest") is False and meta.get("binary_pairwise_bipartite")
            and meta.get("max_arity") == 2 and meta.get("hard_zero_entries") == 0
            and meta.get("max_cardinality") == 2 and not meta.get("_signed_candidate")):
        started = time.monotonic()
        from ..planning import pairwise
        return pairwise.select(meta, request, remaining, choices, NATIVE_ROWS_PER_SECOND, entered, started)
    return choices


def _legacy_candidates(meta, request, remaining, *, project_stream=True):
    choices = _incumbent_first(meta, request, remaining)
    if request.mode == "exact":
        return choices
    projection = meta.get("stream_query_forecast")
    stream_allowance = _compute_share(remaining) if project_stream and projection is not None else None
    if (project_stream and projection is not None and not meta.get("pairwise_forest")
            and meta.get("binary_pairwise_bipartite") and meta.get("stream_native_admissible")
            and projection["native_admissible"]
            and stream_allowance is not None
            and projection["projected_scheduling_units"] <= NATIVE_ROWS_PER_SECOND * stream_allowance):
        stream = dict(backend="structural", allowance_fraction=1.0, structural_route="stream",
                      reason="admitted query-projected binary bipartite stream; global normalization retained",
                      configuration=dict(query_stream_projection=True, query_stream_forecast=projection))
        # Preserve the same downstream order that an admitted legacy stream
        # receives. A previous unaffordable forecast may have put response first.
        return [stream] + [c for c in choices if c["backend"] not in ("structural", "response")] + [c for c in choices if c["backend"] == "response"]
    first = choices[0]
    if (first["backend"] == "structural"
            and (meta.get("pairwise_forest") or first.get("structural_route") == "stream")):
        return choices
    hint = bool(meta.get("support_reduction_hint"))
    source_dag_fallback = first["backend"] == "structural"
    if first["backend"] != "structural" and not hint:
        return choices
    fraction = first["allowance_fraction"] if first["backend"] == "structural" else 0.25
    identity = _admitted_identity(meta, request, max(0.0, remaining), fraction)
    scout_seconds = min(SUPPORT_SCOUT_SECONDS, max(0.0, remaining) * SUPPORT_SCOUT_FRACTION,
                        max(0.0, remaining) * fraction) if hint else 0.0
    scope = "query-aware" if (meta.get("native_forecast") or {}).get("query_variables") is not None else "all-marginal"
    native = dict(backend="structural", allowance_fraction=fraction, structural_route="support",
                  reason=(f"admitted compiled {scope} contraction with bounded support reduction"
                          if identity is not None and hint else
                          f"admitted compiled {scope} contraction" if identity is not None else
                          "bounded support reduction before reduced-plan admission" if hint else
                          "bounded source-DAG alternative after native-plan admission refusal"),
                  configuration={"native_exact": dict(identity=identity, support_scout=hint,
                      scout_seconds=scout_seconds, rows_per_second=NATIVE_ROWS_PER_SECOND,
                      source_dag_fallback=source_dag_fallback)})
    return [native] + [choice for choice in choices if choice["backend"] != "structural"]


def risk_allocation(request):
    return {key: request.delta * share for key, share in RISK_SHARES.items()}


def record():
    result = experimental.record()
    result.update(policy=NAME, policy_version=VERSION,
                  joint_field="positive four-state pairs after exact/easy admission, equal prospective response subshares for joint-field and legacy, independent OS bits for joint-field only",
                  pairwise_choice="pgm.pairwise-cost/1; two admitted deterministic routes, lower remaining seconds, stream ties",
                  complete_plan_competition='before method selection: original signed-evidence schedule versus original native order and query reverse closure; measured full phase costs; bounded optional graph search; workers validate and consume',
                  conditional_range_fallback=dict(trigger="block NUMERIC_RANGE_REFUSED or typed LOCAL_CONSTRUCTION_LIMIT with zero published coordinates and remaining compute time; automatic and non-exact requests only",
                    adapter_revision="query-properties13",
                    method="exact conditional odds envelopes and one-neighbor box-simplex expectation bounds",
                    allocation="complete finite query dependency plan within remaining compute and return owners",
                    arithmetic="exact native rationals, same bit-growth admission and Fraction reference",
                    max_memory_bytes=64 << 20, max_passes=1,
                    risk="deterministic; existing prospective PAC allocations unchanged"),
                  query_adaptation="global forward normalization retained; reverse ancestor closure and recovery target requested variables; confidence allocation fixed before observations; no implicit contract relaxation",
                  query_cost="native units ceil((full forward volume + selected reverse volume)/2); unchanged full memory estimate; scheduling forecast only",
                  stream_query_cost="legacy component units rescaled by retained/full native add+mul count; source preparation and global normalization retained, rate unchanged; full workspace plus mask/counters admitted; no runtime guarantee",
                  structural_allocation=dict(schema="pgm.structural-compute-share/1",
                    scope="automatic structural choices only; other schedules and full-remaining caps unchanged",
                    rule="desired compute f*R; attempt min(R, inverse of the two existing return reserves)",
                    extra_wall_bound_real_arithmetic_s=2 * PUBLICATION_RESERVE_SECONDS,
                    extra_wall_bound_scope="real arithmetic only; represented timestamps include roundoff and bounded outward corrections; actual extra wall is reported per admission",
                    tradeoff="extra possible structural wall time reduces downstream opportunity; no instancewise coverage guarantee",
                    rounding="bounded outward correction; price achieved C and record desired versus achieved compute; no refusal for target roundoff"),
                  exact_contraction_admission="preliminary native and projected-stream prices use the same compute-share allocation as dispatch; frozen compute deadline readmitted at native launch and execution; unchanged work rate excludes startup and return costs",
                  native_order_refinement="bounded weighted-min-fill competition inside shared planning before admission; execution consumes the selected order unchanged; incumbent retained on optional refusal",
                  source_dag_fallback="original source only, after NO_ADMITTED_NATIVE_PLAN and only where prior dispatch already selected structural first; no fallback after native execution begins; positive normalization delta is deterministic approximation",
                  support_scout=dict(optional_max_seconds=SUPPORT_SCOUT_SECONDS,
                                     remaining_fraction=SUPPORT_SCOUT_FRACTION,
                                     eligibility="evidence-compatible positive support omits a free state or is a bijective pair",
                                     required_construction="without an admitted incumbent, use the allocated compute deadline",
                                     scope="scheduling heuristic; reduced execution requires independent plan admission"),
                  compression_precedence="after the incumbent block attempt, using the remaining request allowance")
    return result
