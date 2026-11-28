"""Automatic dispatch prices the native plan it asks the worker to execute.

Forest and admitted bipartite stream precedence are retained. Other early
structural attempts execute an admitted compiled contraction, or a bounded
support-reduction scout followed by an independently admitted reduced plan.
These are deterministic rounding enclosures; strict exact requests retain the
legacy rational-capable dispatch. Rates, risk shares and the accepted default
are unchanged. No task identity or prior result participates in dispatch.
"""
from __future__ import annotations

from . import experimental

NAME = "automatic"
VERSION = "structural-portfolio-4"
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


def _admitted_identity(meta, request, allowance):
    forecast = meta.get("native_forecast") or {}
    work, memory = forecast.get("sum_product"), forecast.get("native_bytes_estimate")
    if (work is None or memory is None or forecast.get("order") is None
            or work > NATIVE_ROWS_PER_SECOND * allowance
            or memory > request.memory_mib * (1 << 20)):
        return None
    return dict(forecast)


def candidates(meta, request, remaining):
    choices = _incumbent_first(meta, request, remaining)
    if request.mode == "exact":
        return choices
    first = choices[0]
    if (first["backend"] == "structural"
            and (meta.get("pairwise_forest") or first.get("structural_route") == "stream")):
        return choices
    hint = bool(meta.get("support_reduction_hint"))
    if first["backend"] != "structural" and not hint:
        return choices
    fraction = first["allowance_fraction"] if first["backend"] == "structural" else 0.25
    identity = _admitted_identity(meta, request, max(0.0, remaining) * fraction)
    if identity is None and not hint:
        # A plan priced against the whole request cannot consume a quarter
        # when it does not fit that allowance. The legacy alternative remains
        # available after an early refusal of the incumbent.
        if first["backend"] == "structural":
            choices = choices[1:] + [dict(first, allowance_fraction=1.0,
                reason="remaining deterministic alternative after native-plan admission failed")]
        return choices
    scout_seconds = min(SUPPORT_SCOUT_SECONDS, max(0.0, remaining) * SUPPORT_SCOUT_FRACTION,
                        max(0.0, remaining) * fraction) if hint else 0.0
    native = dict(backend="structural", allowance_fraction=fraction, structural_route="support",
                  reason=("admitted compiled all-marginal contraction with bounded support reduction"
                          if identity is not None and hint else
                          "admitted compiled all-marginal contraction" if identity is not None else
                          "bounded support reduction before reduced-plan admission"),
                  configuration={"native_exact": dict(identity=identity, support_scout=hint,
                      scout_seconds=scout_seconds, rows_per_second=NATIVE_ROWS_PER_SECOND)})
    return [native] + [choice for choice in choices if choice["backend"] != "structural"]


def risk_allocation(request):
    return {key: request.delta * share for key, share in RISK_SHARES.items()}


def record():
    result = experimental.record()
    result.update(policy=NAME, policy_version=VERSION,
                  exact_contraction_admission="explicit native order admitted against its actual attempt allowance and memory forecast; deterministic rounding enclosures, not a strict exact label",
                  support_scout=dict(max_seconds=SUPPORT_SCOUT_SECONDS,
                                     remaining_fraction=SUPPORT_SCOUT_FRACTION,
                                     eligibility="evidence-compatible positive support omits a free state or is a bijective pair",
                                     scope="scheduling heuristic; reduced execution requires independent plan admission"),
                  compression_precedence="after the incumbent block attempt, using the remaining request allowance")
    return result
