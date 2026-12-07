"""Block adapter: the accepted engine (exact support closure, signed evidence expansion, layered contraction,
ancestral responses, block contraction with the exact route and the certified PAC residual stream).

The configuration is passed EXPLICITLY by the policy (``pgm.policies.accepted.ACCEPTED_CONFIGURATION`` for the
default policy): ``integrated.solve``'s own defaults (schedule ``baseline``) do not reproduce the accepted arm.
"""
from __future__ import annotations

from .base import AdapterContext, memory_policy, remaining
from ..runtime.deadlines import publication_reserve

DEFAULT_ROUTE_BY_MODE = {"auto": "auto", "deterministic": "exact", "exact": "exact"}


def module():
    from ..algorithms.block import integrated
    return integrated


def run(bound, context: AdapterContext) -> dict:
    problem = context.bound_problem(bound)
    cfg = dict(context.configuration or {})
    if cfg.get('promedas_portfolio') is not None:
        from .promedas import run as execute_promedas
        return execute_promedas(bound, context, problem, cfg['promedas_portfolio'])
    if cfg.get('signed_evidence') is not None:
        from .signed import run as execute_signed
        return execute_signed(bound, context, problem, cfg['signed_evidence'])
    integrated = module()
    memory_policy(integrated, context.memory_bytes)
    route_by_mode = cfg.get("route_by_mode") or DEFAULT_ROUTE_BY_MODE
    # The engine's compute window must end before its worker is required to
    # normalize, commit and exit. Reuse the common publication policy; keep the
    # original budget as the construction anchor instead of retiming its share.
    budget = remaining(context.deadline)
    compute_deadline = context.deadline - publication_reserve(budget)
    route = "exact" if context.mode in ("exact", "deterministic") else route_by_mode.get(context.mode, "exact")
    from .conditional import after_block_refusal
    def continuation(primary):
        return after_block_refusal(primary, bound, context, compute_deadline)
    result = integrated.solve(str(bound.path), budget, seed=context.seed,
                            eps=context.epsilon, delta=context.delta, schedule=cfg.get("schedule", "targeted"),
                            route=route, proposal=cfg.get("proposal", "mb"),
                            table_cap=int(cfg.get("table_cap", 1 << 18)), enum_cap=int(cfg.get("enum_cap", 1 << 16)),
                            mb_cap=int(cfg.get("mb_cap", 1 << 24)), batch=int(cfg.get("batch", 1024)),
                            crosscheck=bool(cfg.get("crosscheck", True)), model=bound.model, binding=bound.binding,
                            compute_deadline=compute_deadline, return_deadline=context.deadline,
                            requested_queries=problem.queries, query_problem=problem,
                            table_policy=("adaptive" if context.policy=="automatic" else "legacy"),
                            on_local_refusal=continuation if context.policy=='automatic' else None)

    if context.policy == "automatic" and context.mode != "exact":
        # The shared fallback boundary owns typed applicability. Duplicating
        # its outcome list here can silently suppress a newly priced refusal.
        from .conditional import after_block_refusal
        return after_block_refusal(result, bound, context, compute_deadline)
    return result
