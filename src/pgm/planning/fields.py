"""Compile a bounded specialization of the automatic response opportunity.

The continuation always owns at least 10% of remaining wall time outside
this worker. The previous response solver has its own prospective half of
the response risk and can use the unused worker time on a local refusal.
"""
from fractions import Fraction as F
import json
import time

from ..policies.automatic import RISK_SHARES, VERSION

SCHEMA = "pgm.joint-field/1"
CLOCK = tuple(256 << i for i in range(8)) + (
    49152, 65536, 81920, 98304, 114688, 131072, 196608, 262144)
FRACTION = 0.90
# Truncating the positive exponential series after 1/9! proves this lower bound.
E_LO = F(271828, 100000)


def _exponent(count, allowance):
    # Exact search, with bounded construction even for hostile tiny delta.
    lo, hi = 0, 256
    if count > allowance * E_LO**hi:
        raise ValueError("risk outside supported exponent range")
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if count <= allowance * E_LO**mid:
            hi = mid
        else:
            lo = mid
    return hi


def risk(delta, k):
    if not (0 < delta < 1 and 1 <= k <= 128):
        raise ValueError("positive field risk and nonempty sites required")
    events = 2 * 4 * k * len(CLOCK)
    b = _exponent(F(1, 2), delta / 16)
    ell = _exponent(events, 15 * delta / 16)
    if F(1, 2) / E_LO**b + events / E_LO**ell > delta:
        raise ValueError("inconsistent finite-clock risk")
    return dict(allocated_delta=str(delta), burn_exponent=b, ell=ell,
                tail_events=events, checkpoints=list(CLOCK))


def instruction(problem):
    if (problem.mode != "auto" or not problem.request_delta
            or len(problem.cards) > 256 or any(d != 4 for d in problem.cards)
            or len(problem.scopes) > 32768 or any(len(a) > 2 for a in problem.scopes)):
        raise ValueError("requires positive-risk four-state unary/pair model")
    evidence = dict(problem.evidence)
    free = [i for i in range(len(problem.cards)) if i not in evidence]
    sites = free if problem.queries is None else list(problem.query_variables)
    n, k = len(free), len(sites)
    if not 2 <= n <= 128 or not k:
        raise ValueError("requires 2..128 free variables and a free target")
    allocation = problem.request_delta * RISK_SHARES["response"] / 2
    # Headroom for interpreter/processes, exact tables, bounded edge tiles,
    # dense matrix work, coefficient tensor and simultaneous proof transports.
    entries = sum(4**len(a) for a in problem.scopes)
    workspace = ((224 << 20) + 1024 * entries + 8192 * n*n + 2048 * n*k
                 + problem.descriptor_charge_bytes)
    if workspace > problem.memory_bytes:
        raise ValueError("insufficient field workspace")
    return dict(schema=SCHEMA, problem=problem.fingerprint,
                binding=dict(problem.binding), free=free, sites=sites,
                query_kind="all" if problem.queries is None else "explicit",
                epsilon=str(problem.epsilon), stride=8*n,
                workspace_bytes=workspace, source_entries=entries,
                gap="signed-row-geometry-mesh8", coefficients="conditional-innovation-22",
                entropy="independent OS bits", legacy_delta=str(allocation),
                **risk(allocation, k))


def choice(problem):
    return dict(backend="response", structural_route="auto",
                reason="positive four-state pairs, checked joint-field responses before legacy response",
                allowance_fraction=FRACTION, configuration={"joint_field": instruction(problem)})


def select(meta, problem, request, choices, *, deadline):
    # Preserve all easier schedules and all nonautomatic policies unchanged.
    if (request.policy != "automatic" or request.mode != "auto" or not choices
            or choices[0]["backend"] != "response" or choices[0].get("configuration")
            or meta.get("pairwise_forest") or meta.get("hard_zero_entries") != 0
            or meta.get("max_cardinality") != 4):
        return choices
    record = meta["joint_field"] = dict(status="INELIGIBLE")
    try:
        candidate = choice(problem)
        spec = candidate["configuration"]["joint_field"]
    except ValueError as exc:
        record["reason"] = str(exc)
        return choices
    n, k = len(spec["free"]), len(spec["sites"])
    # A scheduling estimate for opening the first checkpoint, *not* a
    # completion prediction. At fixed mesh the edge cost is quadratic and
    # dense fitting cubic. No inferred gap or variance before construction.
    pairs = n * (n - 1) // 2
    transitions = spec["stride"] * CLOCK[0]
    products = transitions * 4*n + CLOCK[0] * (4*n*n + 16*k*n)
    seconds = (0.65 + spec["source_entries"] / 100_000 + pairs / 2_500
               + (4*n)**3 / 40_000_000 + products / 500_000_000)
    available = max(0., deadline - time.monotonic()) * FRACTION
    record.update(pairs=pairs, matrix_dimension=4*n, target_sites=k,
                  workspace_bytes=spec["workspace_bytes"], opening_forecast_s=seconds,
                  first_checkpoint_products=products, available_s=available,
                  max_sample_updates=CLOCK[-1]*spec["stride"],
                  unknown_costs=["gap-dependent burn", "reporting checkpoint", "legacy continuation"],
                  protected_continuation_fraction="1/10", completion_guarantee=False)
    retained = (meta.get("inspection_memory_estimate_bytes", 0)
                + 12 * (meta.get("source_bytes", 0) + meta.get("evidence_bytes", 0)))
    if spec["workspace_bytes"] + retained > problem.memory_bytes:
        record["reason"] = "insufficient combined memory"
    elif seconds > available:
        record["reason"] = "opening forecast exceeds response window"
    else:
        record["status"] = "PLANNED"
        return [candidate, *choices[1:]]
    return choices


def validate(problem, actual, policy, *, worker=False):
    """Rebuild from the independent problem. JSON comparison distinguishes bool/int."""
    expected = choice(problem)
    def canonical(v):
        return json.dumps(v, sort_keys=True, allow_nan=False)
    if policy != "automatic" or canonical({k: actual.get(k) for k in expected}) != canonical(expected):
        raise ValueError("joint-field instruction disagrees with original request")
    if worker:
        proof = actual.get("planning_evidence")
        if (not isinstance(proof, dict) or proof.get("problem_fingerprint") != problem.fingerprint
                or set(actual) != set(expected) | {"planning_evidence"}
                or proof.get("policy_version") != VERSION
                or proof.get("reason") != expected["reason"]
                or proof.get("publication_guarantees") != ["PAC"]
                or proof.get("guarantees_require_execution_certificate") is not True
                or canonical(proof.get("observed_facts")) != canonical(dict(
                    original_variables=len(problem.cards), source_factors=len(problem.scopes),
                    source_table_entries=expected["configuration"]["joint_field"]["source_entries"],
                    conditioned_max_arity=max(map(len, problem.conditioned_scopes), default=0),
                    source_zero_entries=0, source_zeros_imply_sparse_intermediates=False))
                or proof.get("policy") != policy or type(proof.get("order")) is not int
                or proof["order"] != 0 or proof.get("prospective_delta") !=
                str(problem.request_delta * RISK_SHARES["response"])):
            raise ValueError("joint-field planning evidence or prospective risk mismatch")
