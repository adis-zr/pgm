"""Bind the qualified deterministic portfolio to the common public question.

An affordable complete exact/easy plan retains precedence. Otherwise a checked
family may replace the unpriced block opportunity before it spends the request.
Endpoint quotes have no learned seconds conversion: known overhead uses the
existing calibration, and numerical work is explicitly priced in endpoints.
"""
import json
import time

from .features import PlanningRefused
from .competition import common_cost, eligible
from .costs import seconds

SCHEMA = 'pgm.promedas-instructions/1'
WORKSPACE_CAP = 2 << 30
PROCESS_HEADROOM = 160 << 20


def source_charge(problem, entries, source_bytes):
    return (4096 + 12 * source_bytes + 160 * entries
            + 256 * sum(problem.cards) + 128 * sum(map(len, problem.scopes))
            + 320 * len(problem.scopes))


def _preserve(meta, choices, remaining):
    if not choices:
        return True
    first = choices[0]
    cfg = first.get('configuration') or {}
    if first['backend'] == 'structural' and (meta.get('pairwise_forest')
                                            or first.get('structural_route') == 'stream'):
        return True
    complete = cfg.get('complete_cost')
    if complete and complete['remaining_seconds'] <= remaining:
        return True
    native = cfg.get('native_exact') or {}
    forecast = native.get('identity')
    if first['backend'] == 'structural' and forecast:
        q = meta['query_contract']['requested_coordinates']
        price = sum(common_cost(meta, q).values()) + seconds(
            'native', 1, meta['source_entries'], q, forecast['sum_product'])
        if price <= remaining:
            return True
    return False


def select(meta, problem, request, choices, *, deadline):
    """Return a common-plan instruction, or preserve the original opportunity."""
    remaining = max(0., deadline - time.monotonic())
    if (request.policy != 'automatic' or request.mode == 'exact'
            or request.epsilon >= 1
            or not eligible(problem.cards, problem.scopes, dict(problem.evidence))
            or _preserve(meta, choices, remaining)):
        return choices
    from ..algorithms.promedas import rare_causes as C
    from ..algorithms.promedas.plan import compile
    from ..model.uai import load_bound, SourceRefused
    import psutil

    started = time.monotonic()
    info = dict(status='REFUSED', ordering='after affordable exact/easy plans; before unpriced attempts',
                confidence_risk='zero; deterministic enclosures', numerical_seconds=None)
    meta['promedas_portfolio'] = info
    known = common_cost(meta, len(problem.requested_coordinates))
    if sum(known.values()) >= remaining:
        info['reason'] = 'known startup/parse/publication costs exceed remaining time'
        return choices
    parent = max(psutil.Process().memory_info().rss,
                 meta.get('inspection_memory_estimate_bytes', 0) + problem.descriptor_charge_bytes)
    source = source_charge(problem, meta['source_entries'], meta['source_bytes'] + meta['evidence_bytes'])
    # Covers simultaneous recognition, serialization and physical-plan copies.
    metadata = 65536 + 4096 * (len(problem.cards) + len(problem.requested_coordinates))
    workspace = min(WORKSPACE_CAP, problem.memory_bytes - parent - source
                    - problem.descriptor_charge_bytes - metadata - PROCESS_HEADROOM)
    if workspace <= 0:
        info['reason'] = 'no remaining portfolio workspace'
        return choices
    try:
        C.poll(deadline)
        bound = load_bound(request.model, expected_binding=dict(problem.binding),
                           memory_bytes=max(1, problem.memory_bytes - parent - metadata))
        f = C.recognize(bound.model, deadline)
        plan = compile(f, problem.requested_coordinates, epsilon=problem.epsilon,
                       memory_bytes=workspace, deadline=deadline)
        if not plan.actions:
            info.update(reason='no admitted qualified action', quotes=[vars(q) for q in plan.quotes])
            return choices
        instruction = dict(schema=SCHEMA, problem=problem.fingerprint,
            binding=dict(problem.binding), plan=plan.record(), parent_reserved_bytes=parent,
            source_charge_bytes=source, metadata_reserved_bytes=metadata)
        encoded_bytes = len(json.dumps(instruction, sort_keys=True).encode())
        if 8 * encoded_bytes + 32768 > metadata:
            info['reason'] = 'physical plan exceeds its metadata reservation'
            return choices
        C.poll(deadline)
        info.update(status='PLANNED', fingerprint=plan.fingerprint, family_source=f.source,
            actions=list(plan.actions), quotes=[vars(q) for q in plan.quotes],
            known_phases_seconds=known, known_overhead_seconds=sum(known.values()),
            reserved_endpoints=sum(q.endpoints for q in plan.quotes if q.method in plan.actions),
            endpoint_operation_bound=plan.question.endpoint_operation_bound,
            precision_bits=plan.question.precision, workspace_bytes=workspace,
            retained_metadata_bytes=metadata, source_charge_bytes=source,
            parent_reserved_bytes=parent, timing_basis='existing overhead calibration; no endpoint timing fit')
        meta['inspection_memory_estimate_bytes'] = meta.get('inspection_memory_estimate_bytes', 0) + metadata
        option = dict(backend='block', structural_route='auto', allowance_fraction=1.0,
            reason='checked bounded Promedas portfolio; no affordable complete exact/easy forecast',
            configuration=dict(promedas_portfolio=instruction))
        return [option] + [c for c in choices if c['backend'] != 'block']
    except C.Refused as error:
        info['reason'] = str(error)
        return choices
    except SourceRefused as error:
        raise PlanningRefused(error.kind, error.reason, metadata=meta) from error
    finally:
        info['construction_s'] = time.monotonic() - started


def consume(instruction, problem, family):
    """Recheck semantics, not just hashes, before any directed arithmetic."""
    from ..algorithms.promedas.plan import Plan
    if (not isinstance(instruction, dict) or instruction.get('schema') != SCHEMA
            or instruction.get('problem') != problem.fingerprint
            or instruction.get('binding') != dict(problem.binding)
            or problem.mode == 'exact'):
        raise ValueError('portfolio instruction disagrees with the public problem')
    plan = Plan.from_record(instruction['plan'])
    plan.validate(family)
    if (plan.forced is not None or plan.epsilon != str(problem.epsilon)
            or plan.question.coordinates != problem.requested_coordinates
            or not 0 < plan.memory_bytes <= WORKSPACE_CAP):
        raise ValueError('portfolio schedule changes the requested contract')
    charges = [instruction[k] for k in ('parent_reserved_bytes', 'source_charge_bytes', 'metadata_reserved_bytes')]
    if any(type(x) is not int or x < 0 for x in charges):
        raise ValueError('invalid portfolio ownership charges')
    minimum_source = source_charge(problem, family.source_entries - sum(map(len, problem.scopes)), 0)
    minimum_metadata = 65536 + 4096 * (len(problem.cards) + len(problem.requested_coordinates))
    if (charges[0] < problem.descriptor_charge_bytes or charges[1] < minimum_source
            or charges[2] < minimum_metadata):
        raise ValueError('portfolio ownership omits retained source or metadata')
    if (plan.memory_bytes + sum(charges) + problem.descriptor_charge_bytes
            + PROCESS_HEADROOM > problem.memory_bytes):
        raise ValueError('portfolio reservations exceed total public memory')
    return plan
