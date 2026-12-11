"""Response adapter: the spectrally admitted exact heat-bath chain with the conditional-response certificate
(policy ``revised`` + ``--response``), through the callable solver extracted from the former CLI.  The adapter
requires a PAC-permitted request; the solver never mutates ``sys.argv`` and never writes the public output."""
from __future__ import annotations

from .base import AdapterContext, memory_policy, remaining
from ..validation.publication import AdapterRefused


def module():
    from ..algorithms.response import spectral_heatbath_run
    return spectral_heatbath_run


def native_module():
    from ..algorithms.response import heatbath_native
    return heatbath_native


def run(bound, context: AdapterContext) -> dict:
    problem = context.bound_problem(bound)
    if context.mode != "auto":
        raise AdapterRefused("INELIGIBLE", "response backend requires a PAC-permitted request")
    config = context.configuration or {}
    if "joint_field" not in config:
        return _legacy(bound, problem, context, context.delta)

    from fractions import Fraction
    import time
    from ..planning.fields import instruction
    from ..runtime.deadlines import publication_reserve
    spec = config["joint_field"]
    if (context.policy != "automatic" or spec != instruction(problem)
            or context.delta != Fraction(spec["allocated_delta"]) + Fraction(spec["legacy_delta"])):
        raise AdapterRefused("BINDING", "response suballocation or field instruction mismatch")
    # Reserve time inside the worker for proof transport and the common
    # publication boundary. A separate outer allowance protects later methods.
    reserve = publication_reserve(context.remaining())
    from ..algorithms.fields.solver import solve
    result = solve(bound, problem, spec, context.deadline - 2*reserve)
    if result["outcome"] == "COMPLETE" or time.monotonic() + reserve + 0.35 >= context.deadline:
        return result
    result["mechanism"]["joint_field"]["legacy_attempted"] = True
    try:
        legacy = _legacy(bound, problem, context, Fraction(spec["legacy_delta"]))
    except (AdapterRefused, ValueError, TimeoutError, OSError) as exc:
        result["mechanism"]["legacy_refusal"] = str(exc)[:240]
        return result
    legacy.setdefault("mechanism", {}).update(result["mechanism"])
    return legacy


def _legacy(bound, problem, context, delta):
    runner = module()
    memory_policy(runner.CE, context.memory_bytes)
    from ..algorithms.block import integrated
    memory_policy(integrated, context.memory_bytes)
    left = remaining(context.deadline)
    return runner.solve_response(bound.model, bound.binding, budget=left, admission_stop=max(0.0, left - 0.35),
                                 seed=context.seed, epsilon=context.epsilon, delta=delta,
                                 policy="revised", response=True, input_path=str(bound.path),
                                 requested_queries=problem.queries,
                                 interaction_builder="adaptive" if context.policy == "automatic" else "legacy",
                                 adaptive_plan=context.policy == "automatic")
