"""The isolated worker: one attempt of one backend adapter under the controller's absolute deadline.

The controller passes an absolute monotonic deadline, this attempt's PAC allowance (the policy's share, never a
fresh request-level budget), the explicit backend configuration and the expected source binding.  The worker
parses the source EXACTLY ONCE (``pgm.model.uai.load_bound``), refuses a binding mismatch, dispatches to the
adapter, normalizes the result through the common publication boundary and commits with the staged
late-suppression payload.  Isolation remains because the retained implementations use mutable module policies
(module-level ceilings lowered per attempt); nothing here or in the adapters manipulates ``sys.path`` or ``sys.argv``.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager, redirect_stdout
from fractions import Fraction
from functools import partial
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback
import psutil

from ..model.uai import SourceRefused, load_bound, read_uai
from ..validation.publication import (AdapterRefused, DETERMINISTIC_LABELS, PAC_LABELS, WALL_TOKEN, normalize_result,
                                      suppressed, write_result, empty_rows as _empty_rows)
from .base import AdapterContext, remaining
from ..runtime.envelope import AttemptEnvelope, finite_time, structural_compute_deadline
from ..planning.setup import SetupAllocation
from ..runtime.completion import SCHEMA as COMMIT_SCHEMA
from ..registry import backend, selectable_backends
from ..planning.problem import QueryProblem
from ..planning.execution import PlannedAttempt
from ..planning import PlanningRefused
from .. import policies
from ..runtime.progress import WorkerProgress, _active, phase, checkpoint
from ..runtime import observations
from ..runtime import cost_receipts as resources

F = Fraction


def _run_backend(name, bound, context):
    # Resolving a registry entry imports its adapter. The consuming worker only
    # needs the chosen one; unused routes have no startup work to perform here.
    return backend(name).run(bound, context)


BACKENDS = {name: partial(_run_backend, name) for name in selectable_backends()}


@contextmanager
def _record_stage(timings, name, cpu_timings=None, resource_usage=None):
    """Diagnostic elapsed time only; all stages precede the publication clock.

    perf_counter is separate from the hard-deadline monotonic reads so timing
    instrumentation cannot alter the clock-read protocol used by controls.
    A refused stage records its actual consumed time as well.
    """
    started = time.perf_counter(); cpu_started = time.process_time()
    before = resources.sample() if resource_usage is not None else None
    phase(name)
    observations.emit('worker.' + name + '.begin')
    try:
        yield
    finally:
        timings[name] = time.perf_counter() - started
        if cpu_timings is not None: cpu_timings[name] = time.process_time() - cpu_started
        if resource_usage is not None: resources.finish(resource_usage, name, before)
        observations.emit('worker.' + name + '.end')


def read_inventory(path: Path, memory_bytes: int):
    """Compatibility: the original nonobserved inventory and binding of a source (one exact parse)."""
    bound = load_bound(path, memory_bytes=memory_bytes)
    return bound.inventory, bound.binding


def _validated_queries(raw, cards, deadline=None):
    """Validate the transported request independently against the original model.

    The worker validates its FULL nonobserved inventory before emitting the
    requested nonobserved coordinates. Omitted states remain unknown. The
    controller separately supplies requested observed states after global mass
    is established, and checks the final requested interval box.
    """
    if raw is None:
        return None
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, TypeError, RecursionError) as error:
            raise AdapterRefused("INVALID_TASK", "queries must be a JSON array of integer pairs") from error
    if not isinstance(raw, (tuple, list)) or len(raw) > sum(cards):
        raise AdapterRefused("INVALID_TASK", "queries must be a bounded array of original coordinates")
    queries, seen = [], set()
    for pair in raw:
        if deadline is not None and time.monotonic() >= deadline:
            raise AdapterRefused('DEADLINE', 'while validating transported queries')
        if not isinstance(pair, (tuple, list)) or len(pair) != 2 or any(type(x) is not int for x in pair):
            raise AdapterRefused("INVALID_TASK", "queries must be (variable, state) integer pairs")
        variable, state = pair
        if variable < 0 or variable >= len(cards) or state < 0 or state >= cards[variable]:
            raise AdapterRefused("INVALID_TASK", "query outside original model domain")
        coordinate = (variable, state)
        if coordinate in seen:
            raise AdapterRefused("INVALID_TASK", "duplicate queries")
        seen.add(coordinate)
        queries.append(coordinate)
    return tuple(queries)


def run(args) -> dict:
    started = time.monotonic()
    observations.emit('worker.run', backend=args.backend)
    execution_plan = None
    inventory, emission_inventory, binding, problem = [], [], {}, None
    timings = {}; cpu_timings = dict(entry_process_s=time.process_time())
    resource_usage = resources.record()
    compute_deadline = None
    compute_stage = None
    setup = None
    nonce = getattr(args, 'attempt_nonce', None)
    progress = WorkerProgress(args.output, nonce, started, args.deadline) if nonce is not None else None
    progress_token = _active.set(progress)
    worker_pid, worker_create_time, request_delta = os.getpid(), None, None
    result = {"backend": args.backend, "outcome": "REFUSED", "answers": [], "mechanism": {}}
    try:
        if nonce is not None:
            if type(nonce) is not str or len(nonce) != 32 or any(c not in '0123456789abcdef' for c in nonce):
                raise AdapterRefused('INVALID_TASK', 'invalid attempt nonce')
            try:
                worker_create_time = psutil.Process(worker_pid).create_time()
            except psutil.Error:
                pass  # Unknown incarnation cannot authorize late-observation reconciliation.
            if not finite_time(worker_create_time):
                worker_create_time = None
        compute_deadline = getattr(args, 'compute_deadline', None)
        if not finite_time(args.deadline):
            raise AdapterRefused('INVALID_TASK', 'worker return deadline must be finite')
        if args.backend == 'structural':
            if compute_deadline is None:
                compute_deadline = structural_compute_deadline(started, args.deadline)
            if not finite_time(compute_deadline) or compute_deadline > args.deadline:
                raise AdapterRefused('INVALID_TASK', 'structural compute deadline must be finite and no later than worker return')
        elif compute_deadline is not None:
            raise AdapterRefused('INVALID_TASK', 'explicit compute deadline is supported only for structural')
        if getattr(args, 'setup_allocation', None) is not None:
            if args.backend != 'structural':
                raise AdapterRefused('INVALID_TASK', 'setup allocation requires a structural attempt')
            packet = json.loads(args.setup_allocation) if isinstance(args.setup_allocation, str) else args.setup_allocation
            ep = packet['envelope']
            envelope = AttemptEnvelope.from_packet(ep, deadline=ep['attempt_return'], now=started, structural=True)
            if envelope.worker_return != args.deadline or envelope.compute_deadline != compute_deadline:
                raise AdapterRefused('INVALID_TASK', 'setup allocation differs from hard worker envelope')
            setup = SetupAllocation.from_packet(packet, envelope=envelope, now=started)
        with _record_stage(timings, "source_parse_s", cpu_timings, resource_usage):
            bound = load_bound(args.input, expected_binding=args.expected_binding, memory_bytes=args.memory_bytes)
        inventory, binding = bound.inventory, bound.binding
        emission_inventory = inventory
        result["binding"] = binding
        from ..runtime.query_transport import QueryTransportRefused, read_queries
        raw_queries = getattr(args, 'queries', None)
        query_file = getattr(args, 'queries_file', None)
        query_deadline = compute_deadline if compute_deadline is not None else args.deadline
        with _record_stage(timings, 'query_transport_s', cpu_timings, resource_usage):
            if query_file is not None:
                if raw_queries is not None:
                    raise AdapterRefused('INVALID_TASK', 'query transports are mutually exclusive')
                try:
                    raw_queries = read_queries(query_file, deadline=query_deadline, memory_bytes=args.memory_bytes)
                except QueryTransportRefused as error:
                    raise AdapterRefused(error.kind, error.reason) from error
            queries = _validated_queries(raw_queries, bound.cards, query_deadline)
            # Do not keep the serialized payload alive during plan compilation
            # or inference. Coordinate copies remain in the existing descriptor.
            del raw_queries
        # The public controller transports the total request allowance separately
        # from the prospective share spent by this worker. Legacy direct worker
        # callers still compile the common problem but have no external digest.
        expected_problem = getattr(args, "expected_problem", None)
        request_delta = getattr(args, "request_delta", None)
        if expected_problem is not None or request_delta is not None:
            share = policies.get(args.policy).RISK_SHARES.get(args.backend, F(0))
            if (expected_problem is None or request_delta is None
                    or args.delta != request_delta * share):
                raise AdapterRefused("BINDING", "worker risk allowance differs from the selected policy allocation")
        else:
            # Direct internal adapter probes predate public policy allocation;
            # their explicit delta is their whole local contract.
            request_delta = args.delta
        with _record_stage(timings, "query_problem_s", cpu_timings, resource_usage):
            problem = QueryProblem.from_bound(bound, queries=queries, epsilon=args.epsilon,
                                             request_delta=request_delta, mode=args.mode, seed=args.seed,
                                             memory_bytes=args.memory_bytes, deadline=compute_deadline if compute_deadline is not None else args.deadline)
        if expected_problem is not None and expected_problem != problem.fingerprint:
            raise AdapterRefused("BINDING", "controller and worker query problems disagree")
        configuration = args.configuration
        packet = getattr(args, 'execution_plan', None)
        plan_file = getattr(args, 'execution_plan_file', None)
        if plan_file is not None:
            if packet is not None or Path(plan_file).stat().st_size > args.memory_bytes // 8:
                raise AdapterRefused('BINDING', 'invalid or unadmitted execution-plan transport')
            packet = Path(plan_file).read_text()
        if packet is not None:
            try:
                execution_plan = PlannedAttempt.from_packet(packet)
                configuration = execution_plan.consume(problem, backend=args.backend,
                    route=args.structural_route, policy=args.policy, configuration=configuration)
            except ValueError as error:
                raise AdapterRefused('BINDING', str(error)) from error
        if isinstance(configuration, dict) and 'joint_field' in configuration:
            if execution_plan is None or expected_problem is None or args.expected_binding is None:
                raise AdapterRefused('BINDING', 'joint fields require a controller-bound execution plan')
        if problem.queries is not None:
            # Evidence answers are owned by the controller. This is a projection
            # of a validated original query, never a smaller inference target or
            # a replacement for the model-wide mass obligation.
            emission_inventory = tuple((v, a) for v, a in problem.requested_coordinates
                                       if v not in bound.evidence)
        numerical_deadline = compute_deadline
        if setup is not None:
            compute_stage = setup.begin_compute(time.monotonic())
            numerical_deadline = compute_stage['compute_deadline_monotonic']
        context = AdapterContext(deadline=args.deadline, epsilon=args.epsilon, delta=args.delta, seed=args.seed,
                                 memory_bytes=args.memory_bytes, mode=args.mode, structural_route=args.structural_route,
                                 configuration=configuration, policy=args.policy, queries=problem.queries,
                                 problem=problem, request_delta=request_delta, compute_deadline=numerical_deadline)
        if progress is not None:
            commit_context=dict(schema=COMMIT_SCHEMA,attempt_nonce=nonce,
                worker_started_monotonic=started,worker_return_monotonic=args.deadline,
                worker_pid=worker_pid,worker_create_time=worker_create_time,binding=binding,
                query_problem=problem.fingerprint,backend=args.backend,policy=args.policy,mode=args.mode,
                epsilon=str(args.epsilon),delta=str(args.delta),request_delta=str(request_delta),
                seed=args.seed,memory_mib=args.memory_mib,structural_route=args.structural_route,
                compute_deadline_monotonic=compute_deadline)
            metadata=dict(backend=args.backend,binding=binding,epsilon=str(args.epsilon),delta=str(args.delta),
                seed=args.seed,memory_mib=args.memory_mib,deadline_monotonic=args.deadline,
                policy=args.policy,mode=args.mode,compute_deadline_monotonic=compute_deadline,
                compute_stage=compute_stage)
            if execution_plan is not None:
                metadata['execution_plan_fingerprint'] = execution_plan.fingerprint
            progress.bind(bound,problem,commit_context,metadata)
        context.remaining()
        if numerical_deadline is not None:
            remaining(numerical_deadline)
        # Existing runners print diagnostics; keep stdout available for one
        # adapter record and retain backend output in the worker's stderr log.
        with _record_stage(timings, "adapter_s", cpu_timings, resource_usage), redirect_stdout(sys.stderr):
            result = BACKENDS[args.backend](bound, context)
        with _record_stage(timings, 'checkpoint_s', cpu_timings, resource_usage):
            checked = checkpoint(result)
        with _record_stage(timings, "normalization_s", cpu_timings, resource_usage):
            # The owned checkpoint already performed the same full-inventory
            # check. Reuse that value immediately; the parent still verifies
            # independently. Legacy direct workers without progress check here.
            result = checked if checked is not None else normalize_result(result, inventory, binding, args.epsilon,
                                      publication_inventory=emission_inventory if problem.queries is not None else None)
        if execution_plan is not None:
            result['execution_plan_fingerprint'] = execution_plan.fingerprint
    except SourceRefused as e:
        if progress is not None:progress.invalidate()
        if e.bound is not None:
            inventory, binding = e.bound.inventory, e.bound.binding; result["binding"] = binding
            emission_inventory = inventory
        result = suppressed(result, emission_inventory, e.kind, e.reason)
    except (AdapterRefused, PlanningRefused) as e:
        if progress is not None and e.kind != 'DEADLINE':progress.invalidate()
        result = suppressed(result, emission_inventory, e.kind, getattr(e, "reason", str(e)))
    except Exception as e:
        kind = getattr(e, "kind", None)
        if isinstance(e, TimeoutError):
            kind = "DEADLINE"
        elif isinstance(e, MemoryError):
            kind = "MEMORY"
        elif isinstance(e, ValueError) and str(e) == "ZERO_EVIDENCE":
            kind = "ZERO_EVIDENCE"
        elif isinstance(e, (ValueError, AssertionError, StopIteration, OSError)) and not kind:
            kind = "INVALID_TASK" if not binding else "BACKEND_REFUSED"
        kind = kind or "BACKEND_REFUSED"
        if progress is not None and kind != 'DEADLINE':progress.invalidate()
        result = suppressed(result, emission_inventory, str(kind), str(e)[:500])
        if kind == "ZERO_EVIDENCE":
            result["positive_mass_witness"] = False
        result["mechanism"]["exception_type"] = type(e).__name__
        result["mechanism"]["traceback"] = traceback.format_exc()[-3000:]
    result.update(backend=args.backend, input=str(args.input.resolve()), binding=binding,
                  epsilon=str(args.epsilon), delta=str(args.delta), seed=args.seed,
                  memory_mib=args.memory_mib, deadline_monotonic=args.deadline if finite_time(args.deadline) else None, policy=getattr(args, "policy", None), mode=args.mode,
                  compute_deadline_monotonic=compute_deadline if finite_time(compute_deadline) else None,
                  configuration=getattr(args, "configuration", None), runtime_timings=timings, runtime_cpu_timings=cpu_timings,
                  runtime_resources=resource_usage)
    result["query_problem"] = problem.compact_record() if problem is not None else None
    if setup is not None:
        result['compute_stage'] = compute_stage
    commit = None
    if type(nonce) is str and len(nonce) == 32 and all(c in '0123456789abcdef' for c in nonce):
        commit = dict(schema=COMMIT_SCHEMA, attempt_nonce=nonce,
                      worker_started_monotonic=started, worker_return_monotonic=args.deadline if finite_time(args.deadline) else None,
                      worker_pid=worker_pid, worker_create_time=worker_create_time,
                      binding=binding, query_problem=problem.fingerprint if problem is not None else None,
                      backend=args.backend, policy=args.policy, mode=args.mode, epsilon=str(args.epsilon),
                      delta=str(args.delta), request_delta=str(request_delta) if request_delta is not None else None,
                      seed=args.seed, memory_mib=args.memory_mib, structural_route=args.structural_route,
                      compute_deadline_monotonic=compute_deadline if finite_time(compute_deadline) else None)
    # Malformed direct callers have no usable future return bound. They can
    # stage only a refusal under the entry timestamp, never a NaN/Infinity field.
    try:
        if result.get('outcome') in {'CERTIFICATE_DEFECT','INVALID_TASK','BINDING','ZERO_EVIDENCE'} and progress is not None:
            progress.invalidate()
        phase('publication')
        return write_result(args.output, result, emission_inventory,
                            args.deadline if finite_time(args.deadline) else started, started, commit=commit)
    finally:
        _active.reset(progress_token)
        observations.emit('worker.return')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--backend", choices=tuple(BACKENDS), required=True)
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--deadline", type=float, required=True)
    ap.add_argument('--compute-deadline', type=float, default=None,
                    help='frozen structural compute cutoff; --deadline still owns worker publication')
    ap.add_argument('--setup-allocation', default=None,
                    help='selected numerical allowance after paid setup, capped by the frozen hard compute cutoff')
    ap.add_argument("--epsilon", type=F, default=F(1, 200))
    ap.add_argument("--delta", type=F, default=F(1, 10**6))
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--memory-mib", type=int, default=3072)
    ap.add_argument("--mode", choices=("auto", "exact", "deterministic"), default="auto")
    ap.add_argument("--structural-route", "--route", choices=("auto", "stream", "support", "dag"), default="auto")
    ap.add_argument("--policy", default="accepted", help="the public policy that selected this attempt (recorded)")
    ap.add_argument("--configuration", default=None, help="JSON: the explicit backend configuration selected by the policy")
    ap.add_argument('--execution-plan', default=None, help='immutable query-bound instruction selected by the planner')
    ap.add_argument('--execution-plan-file', type=Path, default=None,
                    help='owned file transport for a large immutable execution instruction')
    ap.add_argument("--queries", default=None, help="JSON: original (variable, state) pairs; omitted means all nonobserved coordinates; [] is an empty request")
    ap.add_argument('--queries-file', type=Path, default=None,
                    help='owned regular file containing the explicit original-coordinate JSON array')
    ap.add_argument("--expected-binding", default=None, help="JSON: the controller's source binding (model_sha256 / evidence_sha256); a mismatch is a typed BINDING refusal")
    ap.add_argument("--expected-problem", default=None, help="controller's source-and-contract-bound query problem digest")
    ap.add_argument("--request-delta", type=F, default=None, help="total request risk; --delta is this attempt's policy share")
    ap.add_argument('--attempt-nonce', default=None, help='fresh controller token for owned completion reconciliation')
    args = ap.parse_args(argv)
    args.configuration = json.loads(args.configuration) if args.configuration else None
    args.expected_binding = json.loads(args.expected_binding) if args.expected_binding else None
    if not math.isfinite(args.deadline) or args.epsilon <= 0 or not 0 <= args.delta < 1 or (args.delta == 0 and args.backend != "structural" and args.mode == "auto") or args.memory_mib <= 0:
        ap.error("finite deadline, positive epsilon/memory and a positive PAC allowance when sampling are required")
    args.memory_bytes = args.memory_mib << 20
    run(args)


if __name__ == "__main__":
    main()
