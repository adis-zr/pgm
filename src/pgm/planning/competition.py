"""Complete signed-evidence / native-contraction competition, before execution.

These are two representations of the same original question. Parameter checks
are exact; costs are measured forecasts. No evidence draw or certificate depends
on the forecasts. Other families keep their existing policy.
"""
import time
from .costs import CALIBRATION, seconds

WORKSPACE_CAP = 256 << 20
EXPLORATION_FRACTION = 0.25
COMMON_PHASES = frozenset(('startup_supervision_cleanup', 'worker_source_parse', 'checking_and_publication'))


def eligible(cards, scopes, evidence):
    """Screen competition beyond the already efficient pairwise forest path."""
    return (bool(cards) and all(c == 2 for c in cards) and len(scopes) == len(cards)
            and all(1 <= len(s) <= 3 for s in scopes)
            and any(len(s) == 3 for s in scopes)
            and {s[0] for s in scopes} == set(range(len(cards)))
            and all(evidence.get(s[0]) == 1 for s in scopes if len(s) == 2))


def common_cost(meta, coordinates):
    return dict(startup_supervision_cleanup=seconds('startup_return', 1),
                worker_source_parse=seconds('source', 1, meta['source_entries']),
                checking_and_publication=seconds('validation_publication', 1, coordinates))


def signed_candidate(model, meta, queries, deadline, memory_bytes):
    from ..algorithms.block import signed_evidence as S
    started = time.monotonic()
    # Recognition is an optional bounded construction. It cannot allocate an
    # unadmitted dense root/finding matrix, even before the subset price exists.
    roots = sum(len(f['scope']) == 1 for f in model['factors'])
    findings = sum(len(f['scope']) == 2 for f in model['factors'])
    matrix_bytes = roots * findings * (256 + meta['max_input_bits_estimate'])
    if findings > S.MAX_FINDINGS or matrix_bytes + len(model['cards'])*1024 + 8192 > memory_bytes // 8:
        return dict(status='MEMORY', reason='signed recognition matrix not admitted')
    coordinates = tuple((v, a) for v in range(len(model['cards'])) if v not in model['evidence']
                        for a in (0, 1)) if queries is None else tuple(q for q in queries if q[0] not in model['evidence'])
    try:
        plan = S.recognize(model, coordinates, meta['binding'], deadline)
        estimate = S.estimate(plan); q = plan.query_plan
        width = max(1, estimate['max_root_denominator_bits'] / 64)
        phases = common_cost(meta, len(coordinates))
        phases.update(source_parameter_check=seconds('signed_check', 1, meta['source_entries']),
            normalization_and_roots=seconds('signed_global', 1, estimate['subsets']*estimate['roots']*width, q.root_updates*width),
            query_recovery=seconds('signed_recovery', 1, q.prefix_steps*width, q.gate_updates*width))
        return dict(status='PLANNED', instructions=q.packet(), estimate=estimate,
                    cost=cost_record(phases, estimate['retained_bytes_estimate']),
                    construction_s=time.monotonic()-started)
    except (S.NotApplicable, S.RecognitionRefused, TimeoutError, MemoryError) as error:
        return dict(status='NOT_APPLICABLE' if isinstance(error,S.NotApplicable) else 'REFUSED',
                    reason=str(error)[:240], construction_s=time.monotonic()-started)


def cost_record(phases, memory):
    return dict(schema='pgm.complete-cost/1', phases_seconds=phases,
                remaining_seconds=sum(phases.values()), memory_bytes=memory,
                calibration=CALIBRATION, fixed_overhead_included=True,
                meaning='measured scheduling forecast; not a guarantee')


def signed_fits_memory(candidate, memory_bytes):
    return candidate['estimate']['retained_bytes_estimate'] <= min(WORKSPACE_CAP, max(0, memory_bytes-(160 << 20)))


def exploration_budget(candidate, remaining, memory_bytes):
    """Search cannot save common startup/return work, or reserve an unfit route.

    None retains the legacy planning opportunity: there is no affordable signed
    beneficiary. Zero means that an affordable beneficiary owns the last window.
    The cap is a forecast-relative bound, not a true-cost regret guarantee.
    """
    cost = candidate['cost']
    if not signed_fits_memory(candidate, memory_bytes) or cost['remaining_seconds'] > remaining:
        return None
    avoidable = sum(v for k,v in cost['phases_seconds'].items() if k not in COMMON_PHASES)
    return min(max(0, remaining-cost['remaining_seconds']), EXPLORATION_FRACTION*avoidable)


def select(meta, request, remaining, legacy):
    signed = meta.get('_signed_candidate')
    if not signed or signed.get('status') != 'PLANNED':
        return legacy
    from ..runtime.envelope import native_forecast_fits
    from ..policies.experimental import NATIVE_ROWS_PER_SECOND
    options = []
    if signed_fits_memory(signed, request.memory_mib << 20):
        options.append(dict(backend='block', structural_route='auto', allowance_fraction=1.0,
            reason='complete original-model signed-evidence plan',
            configuration=dict(signed_evidence=signed['instructions'], complete_cost=signed['cost'])))
    forecast = meta.get('native_forecast')
    if request.mode != 'exact' and forecast and native_forecast_fits(forecast,
            allowance=max(0, remaining), memory_bytes=request.memory_mib << 20,
            rows_per_second=NATIVE_ROWS_PER_SECOND):
        k = (meta.get('query_contract') or {}).get('requested_coordinates', len(meta['unobserved_inventory']))
        phases = common_cost(meta, k)
        phases['lowering_contraction_recovery'] = seconds('native', 1, meta['source_entries'], k, forecast['sum_product'])
        cost = cost_record(phases, forecast['native_bytes_estimate'])
        options.append(dict(backend='structural', structural_route='support', allowance_fraction=1.0,
            reason='complete original-model contraction order and requested reverse closure',
            configuration=dict(complete_cost=cost, native_exact=dict(identity=forecast,
                support_scout=False, scout_seconds=0.0, source_dag_fallback=False,
                rows_per_second=NATIVE_ROWS_PER_SECOND))))
    # Predicted unaffordability is not a mathematical refusal. If no priced
    # beneficiary fits, preserve the original opportunity rather than spending
    # the final window rejecting every method.
    admitted = [o for o in options if o['configuration']['complete_cost']['remaining_seconds'] <= remaining]
    if not admitted:
        meta['complete_competition']['decision'] = 'NO_AFFORDABLE_FORECAST; retain legacy opportunity'
        return legacy
    admitted.sort(key=lambda o: (o['configuration']['complete_cost']['remaining_seconds'], o['backend']))
    records = []
    for option in options:
        cost = option['configuration']['complete_cost']
        records.append(dict(backend=option['backend'], cost=cost,
            total_forecast_seconds=seconds('front_end',1)+meta['inspection_s']+cost['remaining_seconds'],
            forecast_affordable=option in admitted))
    meta['complete_competition'].update(decision='COST_DECIDED' if len(options)>1 else 'PRICED_SINGLE_PLAN', selected=admitted[0]['backend'],
        alternatives=records, confidence='existing prospective shares; deterministic routes draw no samples')
    # Both already constructed alternatives remain available on typed execution
    # refusal. The workers cannot scout a reduction or change their orders.
    selected_backends = {o['backend'] for o in admitted}
    return admitted + [c for c in legacy if c['backend'] not in selected_backends]
