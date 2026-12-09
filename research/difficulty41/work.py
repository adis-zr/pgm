"""FM41 owner-side structural accounting from raw factors and returned schedules.

No production imports. A forecast is never a measured operation. See MECHANISM.md.
"""
import json
from pathlib import Path


def admission(j, planning):
    """Replay the ladder's work units. Exceeding even the entire API budget
    suffices for a veto. The converse does not establish actual admission.
    """
    if j.get('family') not in ('bipartite', 'odd'):
        return {}
    ceiling = 20_000_000 * j['inner']
    out = dict(full_window_unit_ceiling=ceiling)
    f = planning.get('native_forecast') or {}
    if f.get('order'):
        units, memory = f['sum_product'], f['native_bytes_estimate']
        peak = f['max_product']
        r = f.get('order_refinement') or {}
        candidate = r.get('candidate') or {}
        out.update(planned_native_units=units, planned_native_bytes=memory,
                   native_over_memory=memory > (j['memory_mib'] << 20),
                   native_over_work=units > ceiling,
                   planned_forward_rows=f.get('forward_volume', units),
                   planned_reverse_rows=f.get('selected_reverse_volume', units),
                   planned_width=peak.bit_length()-2, planned_peak_bag=peak,
                   refinement=r.get('status'), refinement_limit=r.get('kind'),
                   incumbent_units=r.get('incumbent_sum_product'),
                   incumbent_bytes=r.get('incumbent_native_bytes'),
                   alternative_units=candidate.get('sum_product'),
                   alternative_bytes=candidate.get('native_bytes_estimate'))
    if j['family'] == 'bipartite':
        m = j['m']
        steps = 1 << m
        u, v = (m-1).bit_length(), m.bit_length()
        tree = (1 << u)-1 + 2*m*((1 << v)-1) + (steps-1)*(u + 2*m*v)
        global_cost = tree + steps*(2*m+1)
        all_cost = steps*m//2 + 4*steps*m
        # Both sides are sorted. The first independent target is index zero.
        projected = j['scope'] == 'FOCUSED'
        recovery = steps*(m+6) if projected else all_cost
        full = 2*m*steps
        total = global_cost+all_cost
        units = (full*(global_cost+recovery)+total-1)//total
        buffers = 2*m*(32*(1 << v)+128) + 32*m*m + 256*(2*m+1)
        out.update(planned_stream_units=units, stream_full_units=full,
                   stream_global_forecast=global_cost, stream_recovery_forecast=recovery,
                   stream_over_work=units > ceiling,
                   stream_planned_buffers=buffers + (2*m+24 if projected else 0))
    return out


def source(j, inputs):
    path = inputs / j['model']
    it = iter(path.read_text().split())
    assert next(it) == 'MARKOV'
    n = int(next(it))
    assert all(int(next(it)) == 2 for _ in range(n))
    scopes = [tuple(int(next(it)) for _ in range(int(next(it)))) for _ in range(int(next(it)))]
    invariant = {}
    if j['family'] == 'bipartite':
        # Unique unary and XOR cross factors with exact positive integers.
        # Equal unary values remain bit-identical after max normalization.
        # Each absent pair is an identity in both independent states.
        for scope in scopes:
            values = [int(next(it)) for _ in range(int(next(it)))]
            if len(scope) == 1:
                invariant[scope[0]] = int(values[0] == values[1])
            else:
                assert values[0] != values[2] and values[1] != values[3]
        assert next(it, None) is None
    ev = list(map(int, Path(str(path) + '.evid').read_text().split()))
    assert len(ev) == 1 + 2 * ev[0]
    obs = set(ev[1::2])
    target = {v for v, _ in json.loads((inputs / j['query']).read_text())}
    return dict(free=set(range(n)) - obs, obs=obs, scopes=scopes, target=target - obs,
                invariant=invariant,
                entries=sum(1 << len(s) for s in scopes),
                scalars=sum(not (set(s) - obs) for s in scopes))


def schedule(g, order, mask):
    """Run scope elimination only, assigning raw inputs to earliest free buckets."""
    rank = {v: i for i, v in enumerate(order)}
    assert len(rank) == len(order) and set(rank) == g['free']
    ins = {v: [] for v in rank}
    children = {v: [] for v in rank}
    for scope in g['scopes']:
        active = set(scope) - g['obs']
        if active:
            ins[min(active, key=rank.get)].append(active)
    full = mask is None
    target = set(rank) if full else set(mask)
    need = set(target)
    trace = []
    for v in order:
        sep = set().union(*ins[v]) - {v}
        parent = min(sep, key=rank.get, default=None)
        k = len(ins[v])
        assert k > 0  # every free ladder and grid vertex has a unary source
        if parent is not None:
            children[parent].append(v)
            ins[parent].append(sep)
            if v in need:
                need.add(parent)
        trace.append(dict(v=v, B=2 << len(sep), separator=sorted(sep), consumer=parent,
                          source=k-len(children[v]), inputs=k, children=children[v],
                          reverse=v in need, numerator=v in target))
    roots = sum(b['consumer'] is None for b in trace) + len(g['obs'])
    nr = sum(b['consumer'] is None and b['reverse'] for b in trace) + (len(g['obs']) if full else 0)
    fmul = fadd = radd = rev = num = 0
    rmul = nr
    for b in trace:
        rows, k = b['B'], b['inputs']
        fadd += rows
        fmul += rows * (k-1)
        if b['reverse']:
            h = len(need.intersection(b['children']))
            q = int(b['numerator'])
            rev += rows
            num += rows * q
            rmul += rows * (2*(k-1) + 2*h + q)
            radd += rows * (h + q)
    peak = max(b['B'] for b in trace)
    return dict(order=order, width=peak.bit_length()-2, peak_bag=peak, forward=fadd, reverse=rev,
                numerator_rows=num, context_only_rows=rev-num, reverse_buckets=len(need),
                roots=roots, demanded_roots=nr, scheduling_units=(fadd+rev+1)//2,
                forward_mul=fmul, forward_add=fadd, root_mul=2*roots,
                reverse_mul=rmul, reverse_add=radd, adds=radd+fadd, mults=rmul+fmul+2*roots,
                buckets=trace)


def native(x, a, m, g, build):
    s = m['stats']
    stats = s['components'][0]['stats']
    cert = m['certificate']
    ct = stats['counters']
    trace = s['native_exact']
    forecast = trace['physical_forecast']
    ident = (a.get('configuration') or {}).get('native_exact', {}).get('identity') or {}
    order = cert['order']
    mask = cert.get('query_variables')
    p = schedule(g, order, mask)
    check = x['reconciled']
    for field, key in [('forward_rows', 'forward'), ('reverse_rows', 'reverse'),
                       ('numerator_rows', 'numerator_rows'), ('context_only_rows', 'context_only_rows'),
                       ('multiplications', 'mults'), ('additions', 'adds')]:
        check[field] = ct[field] == p[key]
    for k in ('binary_sha256', 'source_sha256'):
        check[k] = cert['kernel'][k] == build['structural/cex'][k]
    check.update(worker_identity=order == ident.get('order') == forecast['order'],
                 kernel_schedule=cert['physical_schedule_sha256'] == stats['physical_schedule_sha256'],
                 semantic_plan=cert['semantic_plan_sha256'] == stats['semantic_plan_sha256'],
                 peak=forecast['max_product'] == p['peak_bag'],
                 forward_forecast=forecast.get('forward_volume', forecast['sum_product']) == p['forward'],
                 query_mask=(mask is None or mask == sorted(g['target'])) and
                            (ident.get('query_variables') is None or mask == ident['query_variables']),
                 source_reads=stats['source_entries_read'] == g['entries'],
                 cancelled=stats['scalar_factors_cancelled'] == g['scalars'],
                 conversion_exact=stats['conversion_rounded'] == 0, cleared=ct['logical_bytes_at_exit'] == 0)
    if forecast.get('query_variables') is not None:
        check['reverse_forecast'] = forecast['selected_reverse_volume'] == p['reverse']
    x.update(measured=ct, schedule=p, order=order, width=p['width'], peak_bag=p['peak_bag'],
             forward_rows=ct['forward_rows'], reverse_rows=ct['reverse_rows'],
             numerator_rows=ct['numerator_rows'], context_only_rows=ct['context_only_rows'],
             global_ops=p['forward_add']+p['forward_mul']+p['root_mul'],
             recovery_ops=p['reverse_mul']+p['reverse_add'], adds=ct['additions'], mults=ct['multiplications'],
             order_heuristic=forecast['order_heuristic'], native_bytes_estimate=forecast['native_bytes_estimate'],
             max_label=stats['max_label_K'], phase_s={k:v for k,v in stats.items() if k.endswith('_s')},
             kernel_s=stats['kernel_s'], physical=cert['physical_schedule_sha256'],
             semantic=cert['semantic_plan_sha256'], source_read=stats['source_entries_read'],
             cancelled=stats['scalar_factors_cancelled'], selected=trace['selected'])


def stream(x, s, g, build):
    check = x['reconciled']
    records = []
    free = sorted(g['free'])
    visited, recovered = [], []
    check['source_reads'] = s['reduction']['source_entries_read'] == g['entries']
    check['cancelled'] = s['reduction']['scalar_factors_cancelled'] == g['scalars']
    for i, c in enumerate(s['components']):
        st, cert = c['stats'], c['certificate']
        for k in ('binary_sha256', 'source_sha256'):
            check[f'{k}_{i}'] = cert['build'][k] == build['structural/stream'][k]
        sub, = cert['components']
        original = [free[v] for v in c['variables']]
        aa = [original[v] for v in sub['conditioned']]
        bb = [original[v] for v in sub['independent']]
        visited += aa + bb
        projected = st.get('query_projection', False)
        recovered += [original[v] for v in st['recovered_variables']] if projected else original
        m, n = len(aa), len(bb)
        L = 1 << m
        da, db = (max(1, m)-1).bit_length(), m.bit_length()
        tree = (1 << da)-1 + 2*n*((1 << db)-1) + (L-1)*(da+2*n*db)
        skipped = st.get('omitted_tree_mults', 0)
        global_ops = tree + L*(2*n+1) - skipped
        selected_a = len(g['target'].intersection(aa)) if projected else m
        selected_b = [k for k,v in enumerate(bb) if v in g['target']] if projected else list(range(n))
        suffix = (n-1-min(selected_b) if selected_b else 0) if projected else n
        rec_add = selected_a*(L//2) + len(selected_b)*L
        rec_mul = (2*len(selected_b)+suffix)*L
        additions = L*(n+1) + rec_add
        check[f'configs_{i}'] = st['configurations'] == sub['configurations'] == L
        check[f'mass_{i}'] = sub['normalizer_float'] > 0
        check[f'adds_{i}'] = st['adds'] == additions
        check[f'mults_{i}'] = st['mults'] == global_ops + rec_add + rec_mul - additions
        check[f'updates_{i}'] = st['tree_updates'] + st.get('omitted_tree_updates', 0) == (L-1)*(2*n+1)
        if g['invariant'] and st.get('leaf_schedule_complete') == 1:
            # Bit t flips when step is divisible by 2^t but not 2^(t+1).
            # Count those updates algebraically, without enumerating states.
            omissions = products = invariant = dense = 0
            for t, v in enumerate(aa):
                missing = n - sum(v in scope and len(scope) == 2 for scope in g['scopes'])
                equal = g['invariant'][v]
                flips = 1 << (m-1-t)
                invariant += equal + 2*missing
                omissions += flips*(equal+2*missing)
                products += flips*(da*equal+2*db*missing)
                dense += flips if not missing else 0
            check[f'leaf_omissions_{i}'] = (st['omitted_tree_updates'], skipped) == (omissions, products)
            check[f'leaf_classes_{i}'] = (st['leaf_schedule_invariant'], st['leaf_schedule_varying']) == (
                invariant, m*(2*n+1)-invariant)
            check[f'flip_classes_{i}'] = (st['dense_axis_flips'], st['sparse_axis_flips']) == (dense, L-1-dense)
        if projected:
            check[f'recovery_{i}'] = (st['recovery_adds'], st['numerator_mults'], st['suffix_mults']) == (
                rec_add, 2*len(selected_b)*L, suffix*L)
        records.append(dict(A=aa, B=bb, m=m, n=n, global_ops=global_ops, recovery_ops=rec_add+rec_mul,
                            full_recovery_ops=m*L//2+4*n*L, recovered_variables=selected_a+len(selected_b),
                            max_label=sub['normalizer_exponent']+max(sub['numerator_exponents']),
                            phase_s={k:v for k,v in st.items() if k.endswith('_s')},
                            **{k:st.get(k) for k in ['adds','mults','configurations','tree_updates',
                                'omitted_tree_mults','omitted_tree_updates','native_allocation_bound_bytes',
                                'recovery_adds','numerator_mults','suffix_mults','source_entries_validated',
                                'source_conversions_checked']}))
    check['partition'] = sorted(visited) == free
    check['demand'] = set(recovered) >= g['target'] and len(recovered) == len(set(recovered))
    check['bipartition'] = all(any(set(scope) <= set(r['A']+r['B']) and
                                  len(set(scope).intersection(r['A'])) == 1 for r in records)
                               for scope in g['scopes'] if len(set(scope)-g['obs']) == 2)
    x.update(components=records, kernel_s=sum(r['phase_s']['execution_s'] for r in records),
             max_label=max(r['max_label'] for r in records), source_read=s['reduction']['source_entries_read'],
             cancelled=s['reduction']['scalar_factors_cancelled'],
             **{k:sum(r[k] for r in records) for k in ('global_ops','recovery_ops','adds','mults','configurations')})


def refused_native(x, trace, planned):
    """Extract a real prefix only where the worker returned measured counters."""
    refusal = trace.get('executor_refusal') or {}
    stats = refusal.get('stats') or {}
    counters = stats.get('counters') or {}
    if not counters or trace.get('selected') != 'identity_native' or not planned:
        return
    x.update(prefix_kernel_s=stats.get('kernel_s'), prefix_forward_rows=counters['forward_rows'],
             prefix_reverse_rows=counters['reverse_rows'], prefix_adds=counters['additions'],
             prefix_mults=counters['multiplications'], prefix_peak_bytes=counters['peak_logical_bytes'])
    check = x['reconciled']
    check['prefix_order'] = trace['physical_forecast']['order'] == planned['order']
    check['prefix_cleared'] = counters['logical_bytes_at_exit'] == 0
    check['prefix_recovery_rows'] = (counters['numerator_rows']+counters['context_only_rows']
                                     == counters['reverse_rows'])
    for key, bound in [('forward_rows', 'forward'), ('reverse_rows', 'reverse'),
                       ('multiplications', 'mults'), ('additions', 'adds')]:
        check['bounded_'+key] = 0 <= counters[key] <= planned[bound]


def work(d, j, inputs, build):
    """Keep all attempts, including refusals with no certificate and fallback routes."""
    attempts = []
    planning = d.get('planning') or {}
    g = None if j['family'] == 'promedas' else source(j, inputs)
    forecast = planning.get('native_forecast') or {}
    planned = None
    if g and forecast.get('order') and set(forecast['order']) == g['free']:
        planned = schedule(g, forecast['order'], forecast.get('query_variables'))
    estimates = admission(j, planning)
    for a in d.get('attempts') or []:
        m = a.get('mechanism') or {}
        s = m.get('stats') or {}
        route = m.get('structural_route') or m.get('route') or a.get('structural_route') or a['backend']
        x = dict(backend=a['backend'], route=route, instruction=a.get('structural_route'),
                 outcome=a['outcome'], elapsed_s=a.get('wall_s'), worker=a.get('worker_timings'),
                 transport=a.get('query_transport'), reason=a.get('reason'), refusal_reason=m.get('reason'), published=a.get('published'),
                 attempt_fingerprint=a.get('execution_plan_fingerprint'), choice_id=(a.get('configuration') or {}).get('choice_id'),
                 launch=a.get('native_launch_admission'), reconciled={})
        x.update(estimates)
        attempts.append(x)
        if planned:
            x.update(planned_width=planned['width'], planned_peak_bag=planned['peak_bag'],
                     planned_forward_rows=planned['forward'], planned_reverse_rows=planned['reverse'],
                     planned_order=planned['order'])
            if 'planned_native_units' in estimates:
                expected_bytes = (10*(planned['forward']//2 + g['entries'] + 3*planned['peak_bag'])
                                  + (64 << 20) + 2400*len(g['free']))
                x['reconciled'].update(
                    planned_bytes=estimates['planned_native_bytes'] == expected_bytes,
                    planned_units=estimates['planned_native_units'] == planned['scheduling_units'],
                    planned_volume=estimates['planned_peak_bag'] == planned['peak_bag'])
        projection = planning.get('stream_query_forecast') or {}
        if projection and 'planned_stream_units' in estimates:
            x['reconciled'].update(
                projected_units=projection['projected_scheduling_units'] == estimates['planned_stream_units'],
                projected_buffers=projection['native_memory_bytes'] == estimates['stream_planned_buffers'])
        cs = s.get('components') or []
        if (route == 'native_exact' and cs and m.get('certificate')
                and (s.get('native_exact') or {}).get('selected') == 'identity_native' and g):
            native(x, a, m, g, build)
        elif (route == 'stream' and cs and g and
              all(c.get('certificate') and (c.get('stats') or {}).get('solver') ==
                  'certified_binary64_product_tree_stream' for c in cs)):
            stream(x, s, g, build)
        elif route == 'promedas_portfolio' and m.get('work'):
            w = m['work']
            x.update(endpoints=w.get('endpoint_operations'), precision_bits=w.get('precision_bits'),
                     methods=[p['method'] for p in m.get('portfolio_attempts', [])],
                     arithmetic=w.get('arithmetic'), consumed_plan=m.get('consumed_plan_fingerprint'))
            if x['consumed_plan']:
                x['reconciled']['portfolio_plan'] = x['consumed_plan'] == planning['promedas_portfolio']['fingerprint']
        else:
            x['unpartitioned'] = True
            x['executor_refusal'] = (s.get('native_exact') or {}).get('executor_refusal')
            x['stats'] = s
            refused_native(x, s.get('native_exact') or {}, planned)
        mc = planning.get('method_choice') or {}
        if mc.get('status') == 'PRICED' and x['backend'] == 'structural' and x['choice_id']:
            check = x['reconciled']
            quote = mc['quotes'][x['instruction']]
            check['decision'] = x['choice_id'] == mc['id'] and a['configuration']['complete_cost'] == quote
            if 'forward_rows' in x:
                check['quoted_rows'] = (quote['global_units'], quote['recovery_units']) == (
                    x['forward_rows'], x['reverse_rows'])
            elif 'configurations' in x:
                omissions = sum(c.get('omitted_tree_mults') or 0 for c in x['components'])
                check['quoted_arithmetic'] = (quote['global_units'], quote['recovery_units']) == (
                    x['global_ops'] + omissions, x['recovery_ops'])
    return attempts
