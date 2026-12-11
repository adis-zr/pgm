"""Resource-owned automatic controller over isolated retained algorithms.

The public request always uses automatic selection. Private policy-bound
requests retain reference strategies for tests and benchmark comparisons.
The controller owns the absolute deadline, prospective risk allocation,
original inventory and final publication boundary. One backend runs at a time;
refusal permits the next candidate within the same request deadline.
"""
from __future__ import annotations
from fractions import Fraction as F
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import time
import math

from .contracts import InferenceRequest, InferenceResult
from .planning import inspect_model, PlanningRefused
from .planning.problem import QueryProblem
from .planning.decisions import validate_plan
from .planning.execution import ExecutionPlan
from . import policies
from .policies import experimental as _experimental
from .registry import method as resolve_method
from .runtime.deadlines import PUBLICATION_RESERVE_SECONDS, publication_reserve
from .runtime.envelope import AttemptEnvelope
from .planning.setup import SetupAllocation
from .planning.lifecycle import plan_attempt
from .runtime import observations
from .runtime import cost_receipts as resources

# Compatibility names of the frozen experimental portfolio (tests and the review reference them here).
POLICY_VERSION = _experimental.VERSION
NATIVE_ROWS_PER_SECOND = _experimental.NATIVE_ROWS_PER_SECOND
RISK_SHARES = _experimental.RISK_SHARES
FINAL_RESERVE_SECONDS = PUBLICATION_RESERVE_SECONDS


def candidate_plan(meta, request, remaining, policy=None):
    """Ordered candidates of the internal policy (default: the request's policy), without allocating a solver."""
    return policies.get(policy or getattr(request, "policy", policies.DEFAULT_POLICY)).candidates(meta, request, remaining)


from .runtime.attempts import run_attempt, ledger_records as _ledger_records, kill_owned as _kill_owned, REFUSAL_OUTCOMES as _REFUSALS      # (compatibility names)


def _consistent_candidate(record):
    """the controller's own check of a returned candidate against its attempt record (the runtime applies the same predicate)"""
    return (record.get("accepted", True) is not False and record.get("outcome") not in _REFUSALS
            and not (record.get("cleanup") or {}).get("unresolved") and not (record.get("cleanup_final") or {}).get("unresolved"))
from .validation.publication import accepted_row as _accepted_row, merge_row, assemble, empty_rows as _empty, max_published_radius


def solve(request: InferenceRequest) -> InferenceResult:
    start = time.monotonic()
    observations.emit('controller.run')
    deadline = start + request.budget
    work_deadline = deadline - publication_reserve(request.budget)
    policy = policies.get(request.policy)
    inventory, binding, attempts, chosen, meta = list(request.queries or ()), {}, [], {}, {}
    witness = False
    outcome = "REFUSED"
    error = None
    choices = []
    admissions, attempted_choices, skipped_choices = [], set(), {}
    problem = None
    execution_plan = None
    # Observational timers only: the existing monotonic deadline remains authoritative.
    # All diagnostics are assembled before its final sample.
    phases = dict(inspection_s=0.0, query_problem_s=0.0, planning_s=0.0, attempts_s=0.0, publication_s=0.0)
    phase_cpu = dict.fromkeys(phases,0.0);phase_cpu["entry_process_s"]=time.process_time()
    resource_usage = resources.record()
    try:
        phase_start = time.perf_counter(); phase_cpu_start = time.process_time()
        resource_start = resources.sample()
        try:
            inspection = dict(deadline=work_deadline, memory_bytes=request.memory_mib << 20, forecast=policy.NEEDS_FORECAST)
            if request.policy == 'automatic':
                inspection.update(compete=True, requested_queries=request.queries, mode=request.mode)
            if request.queries is not None and request.policy == "automatic" and request.mode != "exact":
                inspection["query_variables"] = tuple(sorted({v for v, _ in request.queries}))
            meta = inspect_model(request.model, **inspection)
        finally:
            phases["inspection_s"] = time.perf_counter() - phase_start
            phase_cpu["inspection_s"] = time.process_time() - phase_cpu_start
            resources.finish(resource_usage, 'inspection_s', resource_start)
        binding = meta["binding"]
        cards, evidence = meta["cards"], meta["evidence"]
        phase_start = time.perf_counter(); phase_cpu_start = time.process_time()
        resource_start = resources.sample()
        try:
            problem = QueryProblem.from_metadata(meta, request, deadline=work_deadline,
                                                 memory_bytes=request.memory_mib << 20)
        finally:
            phases["query_problem_s"] = time.perf_counter() - phase_start
            phase_cpu["query_problem_s"] = time.process_time() - phase_cpu_start
            resources.finish(resource_usage, 'query_problem_s', resource_start)
        inventory = list(problem.requested_coordinates)
        query_set = set(inventory)
        meta["query_contract"] = dict(requested_coordinates=len(inventory),
                                     requested_variables=len({v for v, _ in inventory}),
                                     unobserved_variables=sum(v not in evidence for v in range(len(cards))),
                                     explicit_subset=request.queries is not None,
                                     epsilon=str(request.epsilon), delta=str(request.delta), mode=request.mode,
                                     global_positive_mass_required=True)
        phase_start = time.perf_counter(); phase_cpu_start = time.process_time()
        resource_start = resources.sample()
        choices = candidate_plan(meta, request, max(0, work_deadline-time.monotonic()))          # dispatches to the request's policy (tests may substitute the plan)
        from .planning.promedas import select as select_promedas
        choices = select_promedas(meta, problem, request, choices, deadline=work_deadline)
        if choices and choices[0].get("backend") == "response" and meta.get("max_cardinality") == 4:
            from .planning.fields import select as select_fields
            choices = select_fields(meta, problem, request, choices, deadline=work_deadline)
        choices = validate_plan(meta, problem, request, choices,
                                remaining=max(0, work_deadline-time.monotonic()), deadline=work_deadline)
        execution_plan = ExecutionPlan.create(problem, policy.NAME, choices,
            retained_bytes=meta.get('inspection_memory_estimate_bytes', 0))
        choices = list(execution_plan.choices())
        phases["planning_s"] = time.perf_counter() - phase_start
        phase_cpu["planning_s"] = time.process_time() - phase_cpu_start
        resources.finish(resource_usage, 'planning_s', resource_start)
        with tempfile.TemporaryDirectory(prefix="pgm-infer-") as temporary:
            for choice_index, choice in enumerate(choices):
                now = time.monotonic()
                if now >= work_deadline:
                    break
                attempt_plan = plan_attempt(now=now, deadline=work_deadline, backend=choice['backend'],
                    fraction=choice['allowance_fraction'], automatic=request.policy=='automatic',
                    request_budget=request.budget, request_start=start,
                    incumbent=witness and bool(chosen), choice_index=choice_index)
                envelope,allocation = attempt_plan.envelope,attempt_plan.setup
                attempt_deadline = envelope.attempt_return
                admissions.append(attempt_plan.record)
                if not attempt_plan.admitted:
                    skipped_choices[choice_index] = "insufficient_optional_work_window"
                    continue
                number = len(attempts)
                attempted_choices.add(choice_index)
                phase_start = time.perf_counter(); phase_cpu_start = time.process_time()
                resource_start = resources.sample()
                try:
                    result, record = run_attempt(dict(choice, expected_binding=binding, expected_problem=problem.fingerprint,
                                                     execution_window=envelope.packet(), _query_problem=problem,
                                                     setup_allocation=allocation.packet() if allocation is not None else None),
                                                 request, attempt_deadline, Path(temporary), number)
                finally:
                    phases["attempts_s"] += time.perf_counter() - phase_start
                    phase_cpu["attempts_s"] += time.process_time() - phase_cpu_start
                    resources.finish(resource_usage, 'attempts_s', resource_start)
                attempts.append(record)
                if result is not None and not _consistent_candidate(record):
                    # defense in depth: a candidate whose terminal attempt state or cleanup record contradicts success is refused
                    record["rejected_inconsistent_candidate"] = True; record["outcome"] = record.get("outcome") if record.get("outcome") in _REFUSALS else "CLEANUP_UNRESOLVED"
                    result = None
                if result is None:
                    outcome = record["outcome"]
                    continue
                if result.get("binding") != binding:
                    raise ValueError("input identity changed across an inference attempt")
                planned = record.get('execution_plan_fingerprint')
                if (planned is not None and (result.get('published', 0) or result.get('positive_mass_witness'))
                        and result.get('execution_plan_fingerprint') != planned):
                    raise ValueError('worker did not consume the selected execution plan')
                if (result.get("query_problem") or {}).get("fingerprint") != problem.fingerprint:
                    # An entry/parse refusal can precede reconstruction. It
                    # contributes no rows or mass witness; retain its typed
                    # refusal and let the next admitted option try.
                    if (result.get("query_problem") is None
                            and result.get("outcome") in {"DEADLINE", "MEMORY", "BITS", "INVALID_TASK", "BINDING"}
                            and result.get("published", 0) == 0
                            and result.get("positive_mass_witness") is not True
                            and all(r.get("guarantee") == "NOT_PUBLISHED" for r in result.get("answers", []))):
                        record["query_problem_not_constructed"] = True
                        outcome = result["outcome"]
                        continue
                    raise ValueError("query problem identity changed across an inference attempt")
                outcome = result.get("outcome", "REFUSED")
                if outcome == "ZERO_EVIDENCE":
                    chosen = {}; witness = False
                    break
                if result.get("positive_mass_witness") is True:
                    witness = True
                    for v,a in inventory:
                        if v in evidence:
                            value = str(int(a == evidence[v]))
                            chosen[(v,a)] = dict(variable=v,var=v,state=a,lo=value,hi=value,point=value,guarantee="EXACT",
                                                 source=dict(backend="evidence", attempt=number))
                for raw in result.get("answers", []):
                    key = (raw.get("variable", raw.get("var")), raw.get("state"))
                    if key not in query_set:
                        continue
                    row = _accepted_row(raw, request.mode, request.epsilon)
                    if row is None:
                        continue
                    # Bind provenance here, where the attempt is known. Never
                    # trust a backend-supplied claim about another producer.
                    row["source"] = dict(backend=choice["backend"], attempt=number)
                    merge_row(chosen, key, row)
                if witness and len(chosen) == len(inventory):
                    outcome = "COMPLETE"
                    break
    except PlanningRefused as e:
        outcome = getattr(e,"kind","REFUSED"); error = str(e)
        if request.queries is None:
            inventory = list(getattr(e, "metadata", {}).get("unobserved_inventory", getattr(e,"inventory", inventory)) or inventory)
    except (OSError, ValueError, StopIteration, OverflowError) as e:
        outcome = "INVALID_TASK" if not binding else "CERTIFICATE_DEFECT"
        error = str(e)[:500]; chosen = {}
    phase_start = time.perf_counter(); phase_cpu_start = time.process_time()
    resource_start = resources.sample()
    rows, outcome, guarantee, published, assembly_error = assemble(inventory, chosen, meta.get("cards"), witness, outcome)
    error = assembly_error or error
    source_counts = {}
    for row in rows:
        if row["guarantee"] != "NOT_PUBLISHED":
            source = row["source"]
            key = (source["attempt"], source["backend"])
            source_counts[key] = source_counts.get(key, 0) + 1
    publication_sources = [dict(attempt=a, backend=b, published=count)
                           for (a, b), count in sorted(source_counts.items())]
    producers = {source["backend"] for source in publication_sources if source["backend"] != "evidence"}
    selected_backend = next(iter(producers)) if len(producers) == 1 else "mixed" if producers else "evidence" if published else None
    result = dict(api_version="1", policy=policy.NAME, policy_version=policy.VERSION, policy_record=policy.record(), outcome=outcome, guarantee=guarantee,
                  input=str(request.model), binding=binding, epsilon=str(request.epsilon), delta=str(request.delta),
                  mode=request.mode, seed=request.seed, K=len(inventory), published=published, answers=rows,
                  positive_mass_witness=witness, backend=selected_backend,
                  last_attempted_backend=attempts[-1]["backend"] if attempts else None,
                  publication_sources=publication_sources,
                  attempts=attempts, requested_budget_s=request.budget, memory_mib=request.memory_mib,
                  risk_allocations={k:str(v) for k,v in policy.risk_allocation(request).items()},
                  error=error, planning={k:v for k,v in meta.items() if not k.startswith('_') and k not in {"inventory","all_inventory","unobserved_inventory","cards","evidence","conditioned_scopes","scopes"}},
                  max_published_radius=max_published_radius(rows))
    result["dispatch"] = [dict(backend=c["backend"], reason=c.get("reason"),
                               allowance_fraction=c["allowance_fraction"],
                               structural_route=c["structural_route"], attempted=i in attempted_choices,
                               skip_reason=skipped_choices.get(i),
                               planning_evidence=c.get("planning_evidence"))
                          for i, c in enumerate(choices)]
    result["return_boundaries"] = dict(version="nested-return-1",
                                       api_publication_reserve_s=publication_reserve(request.budget),
                                       optional_admissions=admissions)
    result["query_problem"] = problem.compact_record() if problem is not None else None
    result['execution_plan'] = execution_plan.record() if execution_plan is not None else None
    # Prepare the late-suppression inventory before the single publication
    # sample. A late result may select it, but must not build O(K) rows after it.
    late_rows = rows if published == 0 else _empty(inventory)
    phases["publication_s"] = time.perf_counter() - phase_start
    phase_cpu["publication_s"] = time.process_time() - phase_cpu_start
    result["phase_timings"] = phases
    result["phase_cpu_timings"] = phase_cpu
    resources.finish(resource_usage, 'publication_s', resource_start)
    result['phase_resources'] = resource_usage
    now = time.monotonic()
    if now > deadline:
        result.update(outcome="DEADLINE", guarantee="NONE", published=0, answers=late_rows, max_published_radius=None,
                      backend=None, publication_sources=[])
    result.update(wall_s=now-start, hard_deadline_respected=now <= deadline)
    return InferenceResult(result)
