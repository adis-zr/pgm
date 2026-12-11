"""Common admissibility and evidence boundary for the existing scheduling rules.

This module does not select a new algorithm or price an unmeasured operation.
It binds an ordered policy plan to the query problem, checks the prospective
guarantee/risk contract, and distinguishes inspected facts, structural checks,
and scheduling forecasts. Every backend must still check its own mathematics.
"""
from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
import math
import time

from .features import PlanningRefused
from .. import policies
from ..registry import CAPABILITIES, selectable_backends


SCHEMA = "pgm.plan-evidence/1"
_PLAN_BASE_BYTES = 4096
_CANDIDATE_BYTES = 16384
_ROUTES = frozenset(("auto", "stream", "support", "dag"))
_COMMON_CHECKS = (
    "source and query-problem identity",
    "backend applicability and resource admission at execution",
    "global positive mass and normalization",
    "original-coordinate certificate, requested mode and epsilon",
    "prospective attempt risk allocation, cleanup and hard deadline",
)


def _refuse(reason):
    raise PlanningRefused("INVALID_PLAN", reason)


def _poll(deadline):
    if time.monotonic() >= deadline:
        raise PlanningRefused("DEADLINE", "while validating the query-bound plan")


def _number(value):
    """Unknown/nonfinite estimates remain unknown, never zero or a certificate."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value if value >= 0 else None


def _flag(meta, key):
    value = meta.get(key)
    return value if type(value) is bool else None


def _query_forecast(forecast, problem, label):
    """Full-work forecasts are safe for any query; discounts need its mask."""
    if not isinstance(forecast, Mapping):
        _refuse(label + " must be an object")
    mask = forecast.get("query_variables")
    if mask is None:
        return
    if not isinstance(mask, (tuple, list)) or any(type(v) is not int for v in mask):
        _refuse(label + " has an invalid query mask")
    expected = problem.query_variables
    if expected is None or tuple(mask) != tuple(expected):
        _refuse(label + " is priced for a different query")


def _configuration(choice, problem, request):
    config = choice.get("configuration")
    if config is None:
        return
    if not isinstance(config, Mapping):
        _refuse("backend configuration must be an object")
    if "joint_field" in config:
        from .fields import validate
        try:
            validate(problem, choice, request.policy)
        except (TypeError, ValueError) as error:
            _refuse(str(error))
    native = config.get("native_exact")
    signed = config.get('signed_evidence')
    portfolio = config.get('promedas_portfolio')
    if portfolio is not None:
        if (choice['backend'] != 'block' or request.policy != 'automatic'
                or request.mode == 'exact' or signed is not None
                or not isinstance(portfolio, Mapping)
                or portfolio.get('schema') != 'pgm.promedas-instructions/1'
                or portfolio.get('problem') != problem.fingerprint
                or portfolio.get('binding') != dict(problem.binding)):
            _refuse('Promedas instructions incompatible with this source-bound request')
    if signed is not None:
        if (choice['backend'] != 'block' or request.policy != 'automatic'
                or not isinstance(signed, Mapping)
                or signed.get('schema') != 'pgm.signed-evidence-instructions/1'):
            _refuse('signed evidence instructions incompatible with this route')
        expected = tuple(q for q in problem.requested_coordinates if q[0] not in dict(problem.evidence))
        if tuple(map(tuple, signed.get('coordinates', ()))) != expected:
            _refuse('signed evidence instructions name another question')
    projection = config.get("query_stream_projection")
    if native is not None:
        if (choice["backend"] != "structural" or request.policy != "automatic"
                or request.mode == "exact" or choice["structural_route"] != "support"
                or not isinstance(native, Mapping)):
            _refuse("compiled native configuration is incompatible with this route or contract")
        identity = native.get("identity")
        if identity is not None:
            _query_forecast(identity, problem, "native identity forecast")
    if projection is not None:
        if (projection is not True or choice["backend"] != "structural"
                or choice["structural_route"] != "stream" or request.policy != "automatic"
                or request.mode == "exact" or problem.queries is None):
            _refuse("query stream projection is incompatible with this route or contract")
        forecast = config.get("query_stream_forecast")
        _query_forecast(forecast, problem, "projected stream forecast")
        # A missing mask cannot justify an explicit projection discount.
        if forecast.get("query_variables") is None:
            _refuse("projected stream forecast must name the requested query mask")


def _query_work(choice, problem, request):
    if choice["backend"] == "quotient":
        return ("requested ancestral response construction and recovery when that exact route applies; "
                "statistical quotient/PAC work retains the full response inventory; global model obligations retained")
    if choice["backend"] == "response":
        return "requested response observers; global chain and normalization retained"
    if choice["backend"] == "block":
        if (choice.get('configuration') or {}).get('promedas_portfolio') is not None:
            return 'source-bound root and prefix recovery; all evidence, priors, normalizer and tail obligations retained'
        return "requested response recovery and eligible conditional bounds; global model retained"
    config = choice.get("configuration") or {}
    if (request.policy == "automatic" and request.mode != "exact"
            and config.get("native_exact") is not None):
        return "requested reverse closure; global forward elimination and full workspace retained"
    if config.get("query_stream_projection") is True:
        return "requested stream recovery; global enumeration and full workspace retained"
    return "full structural computation; public result cropped afterward"


def _deferred_computation(choice):
    if (choice.get('configuration') or {}).get('promedas_portfolio') is not None:
        return None
    if (choice.get('configuration') or {}).get('signed_evidence') is not None:
        return None
    if choice["backend"] != "block":
        return None
    return dict(
        schema="deferred-bucket-computation-1",
        available_after="admitted reduction and block contraction",
        query_source="shared query problem, mapped through existing exact reductions",
        consumers=["deterministic block numerators", "PAC conditional responses"],
        global_obligations=["all forward messages", "all root factors", "positive mass and normalizer"],
        recovery="requested numerator roots and their reverse dependency closure",
        cost_units="realized bucket volumes and retained adjoint projections",
        cost_status="unknown until lowering; no fitted time conversion",
        sampling_law="unchanged", confidence_allocation="unchanged",
        optional_refusal="retain the existing query-specific recovery path")


def _estimates(meta, choice, policy):
    """Use only already-computed physical summaries, never rebuild an order."""
    result = dict(total_seconds=None, construction_seconds=None,
                  solve_units=None, unit_kind=None, memory_bytes=None,
                  rate_units_per_second=None, fixed_overhead_included=False,
                  meaning="scheduling forecast only; not a runtime, accuracy or memory guarantee")
    complete = (choice.get('configuration') or {}).get('complete_cost')
    if complete is not None:
        result.update(complete, total_seconds=complete['remaining_seconds']+meta.get('inspection_s',0),
                      construction_seconds=meta.get('inspection_s',0))
        decision = meta.get("method_choice") or {}
        if decision.get("status") == "PRICED" and _choice_id(choice) == decision["id"]:
            result.update(total_seconds=decision["total_api_s"][choice["structural_route"]],
                          construction_seconds=decision["paid_controller_s"],
                          api_shell_estimate_s=decision["api_shell_estimate_s"])
        return result
    if choice["backend"] != "structural":
        return result
    config = choice.get("configuration") or {}
    projection = config.get("query_stream_forecast") if config.get("query_stream_projection") else None
    native = (config.get("native_exact") or {}).get("identity")
    if projection is not None:
        result.update(solve_units=_number(projection.get("projected_scheduling_units")),
                      unit_kind="retained/full stream arithmetic ratio times legacy scheduling units",
                      memory_bytes=_number(projection.get("native_memory_bytes")))
    elif choice["structural_route"] == "stream":
        # stream_work has different physical units from the policy's legacy
        # rate expression. Report it without pretending it prices that rate.
        result.update(solve_units=_number(meta.get("stream_work")),
                      unit_kind="inspected full stream physical work (not legacy rate units)",
                      memory_bytes=_number(meta.get("stream_native_memory_bytes")))
        return result
    elif native is not None:
        result.update(solve_units=_number(native.get("sum_product")),
                      unit_kind="chosen-order full forward plus requested reverse volume, divided by two",
                      memory_bytes=_number(native.get("native_bytes_estimate")))
    else:
        return result
    rate = _number(getattr(policy, "NATIVE_ROWS_PER_SECOND", None))
    result["rate_units_per_second"] = rate
    # This is deliberately not total_seconds: parsing, construction, checking,
    # process startup, output and cleanup are not covered by these work units.
    work = result["solve_units"]
    if work is not None and rate:
        try:
            seconds = work / rate
        except OverflowError:
            seconds = None
        result["work_only_seconds"] = _number(seconds)
    return result


def _choice_id(choice):
    config = choice.get("configuration")
    return config.get("choice_id") if isinstance(config, Mapping) else None


def _zero_risk_pair(meta, request, pair, allocations):
    """A second structural route cannot spend a second risk allocation."""
    decision = meta.get("method_choice") or {}
    if (request.policy != "automatic" or request.mode != "deterministic"
            or allocations.get("structural") != 0 or decision.get("status") != "PRICED"
            or not decision.get("id") or pair[0].get("structural_route") != decision.get("selected")
            or any(x.get("backend") != "structural" or _choice_id(x) != decision["id"] for x in pair)):
        return False
    by_route = {x.get("structural_route"): x["configuration"] for x in pair}
    if set(by_route) != {"stream", "support"}:
        return False
    native = by_route["support"].get("native_exact") or {}
    return (native.get("identity") == meta.get("native_forecast") and bool(native.get("identity"))
            and native.get("support_scout") is False and native.get("source_dag_fallback") is False
            and "native_exact" not in by_route["stream"]
            and all(c.get("complete_cost") == decision["quotes"][route] for route,c in by_route.items()))


def validate_plan(meta, problem, request, choices, *, remaining, deadline):
    """Return the unchanged ordered choices with checked planning evidence.

    A forecast refusal does not reject a backend: an unknown construction may
    still be attempted under its existing bounded allowance. Plan defects do
    reject dispatch. Each backend can spend its fixed prospective risk share
    at most once. This is a shared boundary, not a new scheduling policy.
    """
    if (isinstance(deadline, bool) or not isinstance(deadline, (int, float))
            or math.isnan(deadline)):
        _refuse("deadline must be an absolute monotonic timestamp")
    _poll(deadline)
    if _number(remaining) is None:
        _refuse("remaining allowance must be finite and nonnegative")
    if not isinstance(choices, (tuple, list)):
        _refuse("the ordered plan must be a bounded sequence")
    eligible = selectable_backends()
    if len(choices) > len(eligible):
        _refuse("the plan exceeds the number of distinct selectable backends")
    fingerprint = problem.fingerprint
    if (not isinstance(fingerprint, str) or len(fingerprint) != 64
            or any(c not in "0123456789abcdef" for c in fingerprint)):
        _refuse("the plan needs a query-problem fingerprint")
    # At most four compact records are retained. Their charge is additional to
    # the inspection and immutable query descriptor, not a second full cap.
    plan_charge = _PLAN_BASE_BYTES + len(choices) * _CANDIDATE_BYTES
    retained = (meta.get("inspection_memory_estimate_bytes", 0)
                + problem.descriptor_charge_bytes)
    if plan_charge > request.memory_mib * (1 << 20) - retained:
        raise PlanningRefused("MEMORY", "query-bound planning evidence exceeds remaining headroom",
                              metadata=meta)
    try:
        policy = policies.get(request.policy)
        allocations = policy.risk_allocation(request)
        if (any(not isinstance(value, Fraction) or value < 0 for value in allocations.values())
                or sum(allocations.values(), Fraction(0)) > request.delta):
            _refuse("prospective risk allocations exceed the request contract")
    except (KeyError, TypeError, ValueError) as error:
        _refuse("invalid policy risk allocation: " + str(error))
    allowed = ("EXACT",) if request.mode == "exact" else (
        ("EXACT", "DETERMINISTIC") if request.mode == "deterministic" else
        ("EXACT", "DETERMINISTIC", "PAC"))
    facts = dict(original_variables=len(meta.get("cards", ())),
                 source_factors=_number(meta.get("n_factors")),
                 source_table_entries=_number(meta.get("source_entries")),
                 conditioned_max_arity=_number(meta.get("max_effective_arity")),
                 source_zero_entries=_number(meta.get("hard_zero_entries")),
                 source_zeros_imply_sparse_intermediates=False)
    witnesses = {key: _flag(meta, key) for key in (
        "pairwise_forest", "forest_factor_graph", "effective_pairwise",
        "binary_pairwise", "binary_pairwise_bipartite", "stream_native_admissible")}
    seen, output = set(), []
    for index, original in enumerate(choices):
        _poll(deadline)
        if not isinstance(original, Mapping):
            _refuse("each candidate must be an object")
        name = original.get("backend")
        if not isinstance(name, str) or name not in eligible or name not in policy.BACKENDS:
            _refuse("candidate is not a selectable backend of this policy")
        if name in seen and not (index == 1 and name == "structural"
                                 and _zero_risk_pair(meta, request, choices[:2], allocations)):
            _refuse("a backend cannot spend its prospective risk allocation twice")
        seen.add(name)
        fraction = original.get("allowance_fraction")
        if _number(fraction) is None or not 0 < fraction <= 1:
            _refuse("candidate allowance fraction must be finite and in (0,1]")
        route = original.get("structural_route")
        if not isinstance(route, str) or route not in _ROUTES or (name != "structural" and route != "auto"):
            _refuse("candidate has an incompatible structural route")
        risk = allocations.get(name, Fraction(0))
        if name == "response" and (request.mode != "auto" or request.delta == 0 or risk == 0):
            _refuse("response requires a PAC-permitted contract and positive prospective risk")
        _configuration(original, problem, request)
        guarantees = [g for g in CAPABILITIES[name]["guarantees"] if g in allowed]
        if not guarantees:
            _refuse("candidate cannot publish a guarantee allowed by the request")
        choice = dict(original)
        choice["planning_evidence"] = dict(
            schema=SCHEMA, problem_fingerprint=fingerprint, order=index,
            retained_plan_charge_bytes=plan_charge,
            basis="existing fixed policy rules; no claim of globally optimal ordering",
            policy=policy.NAME, policy_version=policy.VERSION,
            reason=original.get("reason"), observed_facts=dict(facts),
            structural_checks=dict(witnesses),
            structural_checks_scope="conditioned topology/addressability only; no numerical certificate",
            forecasts=_estimates(meta, original, policy),
            minimum_treewidth=None,
            treewidth_note="physical volume concerns a chosen elimination order, not minimum treewidth",
            query_work=_query_work(original, problem, request),
            deferred_computation=_deferred_computation(original),
            publication_guarantees=guarantees,
            guarantees_require_execution_certificate=True,
            prospective_delta=str(risk),
            execution_checks=list(_COMMON_CHECKS),
            backend_admission=CAPABILITIES[name]["admission"])
        output.append(choice)
    _poll(deadline)
    return output
