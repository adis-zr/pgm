"""FM42 offline audit of original receipts. No engine import or optimizer call.

Reuse FM41's source-based operation counts, cost equations, packet/worker
checks and two elapsed-time partitions unchanged. In addition, reconstruct
the entire priced plan (including unexecuted instructions), check both
physical schedules against raw scopes, replay admissions at the paid-cost
boundary, and tie published coordinates to the producing workers. The
outer caller verifies the ledger, reference and clock limits separately.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'difficulty41'))
try:
    from check import digest
    from work import admission, schedule, source, work
    from phases import phases, _encode, _read
finally:
    sys.path.pop(0)

RATE = 20_000_000


def _instructions(d, fp, mc, native, projection):
    """Replay serialized bytes using public dispatch and recorded forecasts.

    Only the priced pair has route configurations on this input. Downstream
    block and quotient instructions retain the original dispatch fields.
    """
    ids = []
    charge = 4096
    attempts = iter(d['attempts'])
    for i, item in enumerate(d['dispatch']):
        inst = {k: v for k, v in item.items() if k not in ('attempted', 'skip_reason')}
        evidence = item['planning_evidence']
        assert evidence['order'] == i and evidence['policy'] == 'automatic'
        assert evidence['policy_version'] == d['policy_version']
        assert evidence['problem_fingerprint'] == fp and evidence['prospective_delta'] == '0'
        if i < 2:
            key = item['structural_route']
            forecasts = evidence['forecasts']
            assert forecasts['total_seconds'] == mc['total_api_s'][key]
            assert forecasts['construction_seconds'] == mc['paid_controller_s']
            assert forecasts['api_shell_estimate_s'] == mc['api_shell_estimate_s']
            cfg = dict(choice_id=mc['id'], complete_cost=mc['quotes'][key])
            if key == 'support':
                cfg['native_exact'] = dict(identity=native, support_scout=False,
                    scout_seconds=0., rows_per_second=RATE, source_dag_fallback=False)
            elif projection:
                cfg.update(query_stream_projection=True, query_stream_forecast=projection)
            inst['configuration'] = cfg
        body = _encode(dict(schema='pgm.execution-plan/1', problem=fp,
                            policy='automatic', instruction=inst)).encode()
        charge += 8192 + 8*len(body)
        ids.append(sha256(body).hexdigest())
        if item['attempted']:
            a = next(attempts)
            assert a['execution_plan_fingerprint'] == ids[-1]
            assert all(a[k] == v for k, v in inst.items())
    assert next(attempts, None) is None
    plan = d['execution_plan']
    assert plan['metadata_bytes'] == charge and plan['attempts'] == len(ids)
    assert sha256((fp + ''.join(ids)).encode()).hexdigest() == plan['fingerprint']
    return ids


def _priced(j, d, inputs, fp, bounds):
    p = d['planning']
    mc = p['method_choice']
    native = p['native_forecast']
    projection = p.get('stream_query_forecast')
    g = source(j, inputs)
    mask = None if g['target'] == g['free'] else sorted(g['target'])
    assert p['binding'] == j['binding'] and p['binary_pairwise_bipartite']
    assert p['bipartition_sizes'] == [[22, 22]] and not p['pairwise_forest']
    assert p['max_cardinality'] == p['max_arity'] == 2 and p['hard_zero_entries'] == 0
    assert p['source_entries'] == g['entries'] == 1540
    assert mc['requested_variables'] == len(g['target'])
    assert p['stream_native_admissible'] and not p.get('stream_query_forecast_refusal')
    assert not native.get('query_discount_refusal')
    assert native.get('query_variables') == (projection or {}).get('query_variables') == mask
    assert mc['estimated_bytes'] <= mc['byte_limit'] == 2 << 20
    n = schedule(g, native['order'], mask)
    assert n['scheduling_units'] == bounds['planned_native_units']
    assert n['forward'] == bounds['planned_forward_rows']
    assert n['reverse'] == bounds['planned_reverse_rows']
    assert n['peak_bag'] == bounds['planned_peak_bag']
    assert bounds['planned_native_bytes'] == (
        10*(n['forward']//2 + g['entries'] + 3*n['peak_bag']) + (64 << 20) + 2400*len(g['free']))
    s, c = (mc['quotes'][k] for k in ('stream', 'support'))
    assert s['schema'] == c['schema'] == 'pgm.pairwise-cost/1'
    assert s['unit_kind'] == 'legacy add+mul upper estimate' and c['unit_kind'] == 'bag rows'
    assert (c['global_units'], c['recovery_units']) == (n['forward'], n['reverse'])
    assert (s['global_units'], s['recovery_units']) == (
        bounds['stream_global_forecast'], bounds['stream_recovery_forecast'])
    if projection:
        assert projection['native_admissible']
        assert projection['projected_scheduling_units'] == bounds['planned_stream_units']
        assert projection['retained_arithmetic'] == s['global_units'] + s['recovery_units']
        assert projection['native_memory_bytes'] == s['memory_bytes']
    else:
        assert p['stream_native_memory_bytes'] == s['memory_bytes']
    assert 0 < s['memory_bytes'] == bounds['stream_planned_buffers'] <= 512 << 20
    assert 0 < c['memory_bytes'] == bounds['planned_native_bytes'] <= j['memory_mib'] << 20

    # Paid includes controller work through the pricing boundary. Deduct
    # the public reserve and then both return reserves from remaining time.
    reserve = d['return_boundaries']['api_publication_reserve_s']
    assert reserve == .15
    available = j['inner'] - reserve - mc['paid_controller_s']
    compute = available
    for _ in range(2):
        compute -= min(.15, compute/10)
    assert 0 < bounds['planned_stream_units'] <= RATE*compute
    assert 0 < bounds['planned_native_units'] <= RATE*compute
    fits = {k: q['remaining_seconds'] <= available for k, q in mc['quotes'].items()}
    assert fits[mc['selected']]
    bounds.update(available_at_pricing_s=available, compute_at_pricing_s=compute,
                  scheduling_rate_per_s=RATE, remaining_price_fits=fits,
                  stream_admitted=True, contraction_admitted=True,
                  query_mask=mask, native_order=native['order'])
    return _instructions(d, fp, mc, native, projection)


def _route(a, x, p):
    """Identify the actual method from the validated worker record."""
    if not a.get('accepted') or not a.get('published') or x.get('unpartitioned'):
        return False
    m = a.get('mechanism') or {}
    st = m.get('stats') or {}
    if x['route'] == 'native_exact' and x.get('selected') == 'identity_native':
        tr = st['native_exact']
        native = p['native_forecast']
        launch = a['native_launch_admission']
        assert launch['identity_admitted'] and tr['identity_admitted'] and tr['executor_started']
        assert launch['compute_deadline_s'] == a['compute_deadline_s']
        assert native['sum_product'] <= RATE * launch['remaining_compute_s']
        assert tr['native_rows_per_second'] == RATE and not tr['scout']['requested']
        assert tr['physical_forecast'] == a['configuration']['native_exact']['identity'] == native
        stats = st['components'][0]['stats']
        mask = native.get('query_variables')
        assert tr.get('query_variables') == stats.get('query_variables') == m['certificate']['query_variables'] == mask
        ct = x['measured']
        assert ct['numerator_rows'] == ct['numerator_additions'] == ct['numerator_multiplications']
        assert ct['numerator_rows'] + ct['context_only_rows'] == ct['reverse_rows']
        assert ct['numerator_buckets'] + ct['context_only_buckets'] == x['schedule']['reverse_buckets']
        assert ct['numerator_buckets'] == p['query_contract']['requested_variables']
        assert ct['source_values_converted'] == p['source_entries']
        assert stats['kernel_status'] == 'OK' and stats['phase'] == 'complete'
        return x['instruction'] == 'support'
    if x['route'] == 'stream' and 'configurations' in x:
        component, = st['components']
        stats = component['stats']
        assert stats['solver'] == 'certified_binary64_product_tree_stream'
        assert stats['source_entries_validated'] == stats['source_conversions_checked'] == p['source_entries']
        assert x['configurations'] == stats['conditioning_configurations_planned'] == 1 << 22
        cfg = a.get('configuration') or {}
        mask = (cfg.get('query_stream_forecast') or {}).get('query_variables')
        assert stats.get('query_projection', False) == (mask is not None)
        if mask is not None:
            assert sorted(stats['recovered_variables']) == mask
        return x['instruction'] == 'stream'
    return False


def audit(job, result, folder, close, inputs, build):
    """Audit a returned call after CLOSE. Directness alone is not eligibility."""
    j, d = job, result
    inputs, folder = Path(inputs), Path(folder)
    assert __debug__ and d == _read(folder/'result.json')
    probe = _read(folder/'probe.json')
    assert probe['no_research_import'] and probe['force'] == j.get('force')
    assert d['policy'] == 'automatic' and d['policy_version'] == 'pairwise-choice-39'
    assert d['binding'] == j['binding']
    if j.get('force'):
        trace = _read(folder/'diagnostic.json')
        assert trace['force'] == j['force'] and trace['status'] == 'RETURNED'
        assert trace['attempt_routes'] == [a.get('structural_route') for a in d['attempts']]
        assert trace['outcome'] == d['outcome']
    else:
        assert not (folder/'diagnostic.json').exists()
    qs = _read(inputs/j['query'])
    fp, nf, free = digest(j, inputs/j['model'], qs)
    problem = d.get('query_problem') or {}
    if problem or d['published']:
        assert problem['fingerprint'] == fp and problem['retained_factor_count'] == nf == 407
        assert problem['requested_coordinate_count'] == len(qs) and free == 88
        assert problem['global_positive_mass_required']
        assert problem['normalization_scope'] == 'entire_evidence_conditioned_model'
        assert problem['original_state_mapping'] == 'identity'
    w = work(d, j, inputs, build)
    assert w == _read(folder/'work.json')
    assert all(all(x['reconciled'].values()) for x in w)
    ph = phases(j, folder, close)
    assert ph['owned_partition_ok'] and ph['api_partition_ok']
    assert ph.get('dispatch_ok') is not False
    p = d.get('planning') or {}
    bounds = admission(j, p)
    priced = ph['comparison'] == 'PRICED'
    ids = None
    if priced:
        assert ph['choice_ok'] and ph['price_equations_ok']
        ids = _priced(j, d, inputs, fp, bounds)
        if j.get('force'):
            assert trace['method_choice'] == p['method_choice']
            assert trace['first_route'] == j['force'] and trace['first_backend'] == 'structural'

    sources = Counter()
    for row in d['answers']:
        if row['guarantee'] != 'NOT_PUBLISHED':
            s = row['source']
            sources[(s['attempt'], s['backend'])] += 1
    assert d['publication_sources'] == [
        dict(attempt=i, backend=b, published=count) for (i, b), count in sorted(sources.items())]
    assert sum(sources.values()) == d['published']
    assert all(0 <= i < len(w) and w[i]['backend'] == b for i, b in sources)
    verified = []
    for i, (a, x, packet) in enumerate(zip(d['attempts'], w, ph['packet_audits'], strict=True)):
        assert packet['registration_ok'] is not False and packet['packet_ok'] is not False
        assert packet['consumption_ok'] is not False
        count = sources[(i, a['backend'])]
        if count:
            assert packet['consumption_ok'] and a['accepted'] and count <= a['published']
            c, receipt = a['worker_commit'], a['supervisor_receipt']
            assert c['worker_create_time'] == receipt['leader_create_time']
            assert c['worker_started_monotonic'] <= c['publication_monotonic'] <= receipt['owned_work_closed_monotonic']
            assert receipt['deadline_monotonic'] == c['worker_return_monotonic']
            proj = a['worker_publication_projection']
            assert proj['emitted_published'] == a['published']
            assert proj['emitted_inventory_count'] == len(qs) and proj['validated_inventory_count'] == free
            assert a['query_transport']['bytes'] == len(_encode(qs).encode())
        verified.append(_route(a, x, p))
    direct = bool(d['outcome'] == 'COMPLETE' and len(w) == 1 and verified == [True]
                  and d['dispatch'][0]['attempted'] and d['attempts'][0]['outcome'] == 'COMPLETE'
                  and (not j.get('force') or w[0]['instruction'] == j['force']))
    return dict(phases=ph, work=w, admission=bounds, priced_both=priced, direct=direct,
                actual_route=w[-1]['route'] if w else None, instruction_sha256=ids,
                verified_method_by_attempt=verified, publication_sources=d['publication_sources'],
                priced_plan_reconstructed=ids is not None)
