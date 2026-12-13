"""Offline cost of a DENSE-QUERY-2 original request, including refusals.

Use on the bytes, producer record, supervisor record and independent audit
from a single slot. No package, model generator, numerical fitting or sampler.
The ledger distinguishes amount spent from conditional prices. See COST.md.
"""
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
import math
import sys
sys.set_int_max_str_digits(100000)
from pathlib import Path

if __package__:
    from . import dq_fieldcost as fields, dq_publiccost as public
else:
    import dq_fieldcost as fields
    import dq_publiccost as public


TOTALS = ('core_products core_upper observations updates words rejected_words refills '
          'refill_bytes eigensolves solve_dimension_cubes mpfr100_logs gram_lanes').split()
PARTS = ('L0', 'L1', 'L2', 'L3', 'R')


def _file_size(directory, name):
    if directory is not None:
        fn = Path(directory)/name
        if fn.is_file():
            return fn.stat().st_size


def _span(t):
    # Directional MPFR log intervals. Canonical transposition does not change
    # the extreme absolute contrast or the number of eligible orientations.
    import gmpy2 as gp
    scaled = [gp.mpq(v.numerator,v.denominator) for v in t]
    ticks = []
    for mode in (gp.RoundDown, gp.RoundUp):
        with gp.context(precision=160, round=mode):
            ticks.append([int(round(gp.log(gp.mpfr(v)) * (1<<40))) for v in scaled])
    if ticks[0] != ticks[1]:
        return None
    a = [ticks[0][i:i+4] for i in range(0,16,4)]
    rows, cols = list(map(sum,a)), list(map(sum,zip(*a)))
    z = [[v + (sum(rows)-4*(rows[i]+cols[j]))//16 for j,v in enumerate(row)]
         for i,row in enumerate(a)]
    return max(max(diff)-min(diff) for diff in
               ([x-y for x,y in zip(r,s)] for r,s in combinations(z,2)))


def _inventory(raw, extra=False):
    """Numeric dimensions. Optional descriptive cost check for censored work.

    Recompute only deterministic input quantities. No assigned work follows
    from model inspection alone. All these operations are outside acquisition.
    """
    ts = raw.split()
    data = iter(ts)
    next(data)
    n = int(next(data))
    for _ in range(n):
        next(data)
    f = int(next(data))
    scopes = [tuple(int(next(data)) for _ in range(int(next(data)))) for _ in range(f)]
    e = sum(len(s)==2 for s in scopes)
    v = sum(4**len(s) for s in scopes)
    missing = n*(n-1)//2-e
    degree = [0]*n
    num_sum = den_sum = num = den = spans_failed = 0
    scale = 1
    largest = F(1)
    B = 2*n
    spans = []
    for s in scopes:
        t = [F(next(data).decode('ascii')) for _ in range(int(next(data)))]
        if len(s)==2:
            for i in s:
                degree[i] += 1
        num_sum += sum(x.numerator.bit_length() for x in t)
        den_sum += sum(x.denominator.bit_length() for x in t)
        num = max(num, max(x.numerator.bit_length() for x in t))
        den = max(den, max(x.denominator.bit_length() for x in t))
        scale *= math.lcm(*(x.denominator for x in t))
        high = max(t)
        largest = max(largest, high/min(t))
        B += (math.ceil(high/t[0])-1).bit_length()
        if extra and len(s)==2:
            span = _span(t)
            if span is None:
                spans_failed += 1
            else:
                spans.append(span)
    result = dict(n=n, factors=f, edges=e, absent_pairs=missing, entries=v,
                  model_bytes=len(raw), model_sha256=sha256(raw).hexdigest(),
                  tokens=len(ts), axes=sum(map(len,scopes)),
                  transposed_pairs=sum(len(s)==2 and s[0]>s[1] for s in scopes),
                  operand_bits=[num,den], degree=degree, bit_sums=[num_sum,den_sum], lcm_product_bits=scale.bit_length(),
                  max_table_ratio=str(largest), B=B,
                  offline_extra_mpfr160_logs=32*e if extra else 0)
    if extra:
        result['unresolved_tick_edges'] = spans_failed
        if not spans_failed:
            indices = [((x+36)*2048+(1<<40)-1)//(1<<40) for x in spans] + [1]*missing
            result.update(eligible_edges=sum(x<=1024 for x in indices),
                          distinct_deltas=len(set(indices)), padded_max=max(indices,default=0))
    return result


def _audit_work(n, k, e, a):
    """Only charge checks evidenced by the verifier, including partial histories."""
    stats = a.get('field_stats') or {}
    d, p = 4*n, n*(n-1)//2
    work = dict(status=a.get('status'), exact=a.get('exact'), proof=None,
                source_entries=a.get('source_entries'), published=a.get('published'))
    work['evidence'] = {k:v for k,v in stats.items() if k.startswith('audit_')}
    if stats.get('audit_gram_products'):
        eligible = stats['eligible_edges']
        work['proof'] = dict(mpfr160_logs=32*e, centered_cells=16*e,
            weighted_contrast_dot_lanes=2*eligible*(24*165+8*1137),
            fourth_power_square_lanes=2*eligible*8*165, mesh_neighbor_trials=165*81,
            dense_edge_batches=(p+23)//24, rational_edge_charges=2*p, root_tests=eligible,
            gram_products=d*d*(d-4)+6*n*d, support_entries=16*n*k,
            decoded_gram_bytes=4*d*d, decoded_coefficient_bytes=64*n*k,
            coefficient_sha256_bytes=64*n*k,
            endpoint_floors=stats.get('audit_endpoint_floors',0),
            minimax_checks=stats.get('audit_projections',0))
    return work


def _native_cost(record):
    meta = record.get('native_build')
    if not meta:
        return None
    spec = {k:meta.get(k) for k in ('source_sha256','platform','machine','byte_order','abi',
        'flags','compiler','random_source','independent_uniform_bits_assumed','uses_request_seed')}
    return dict(source_sha256_bytes=6103 if meta.get('source_sha256') ==
                  'f5715e80526d6928b51029f6e43a0ba597f9a220cadb0610e55722d4d6b70cd7' else None,
                spec_sha256_bytes=len(json.dumps(spec,sort_keys=True).encode()),
                binary_sha256_bytes=16736 if meta.get('binary_sha256') ==
                  'be2e7436e1a7b9ba11993c6547defbe7c6e20112980af4a2833cc0593c75e655' else None)


def _call(name, record, info, audit, call):
    n, e = info['n'], info['edges']
    k = 2 if name=='L0' else 1
    fs = audit.get('field_stats') or {}
    denom = {'G':200, 'R':16}.get(name,400)
    delta_denom = 10**6 * {'G':1,'L0':4}.get(name,6)
    desc = public.descriptor(n,k,n+e,n+2*e,denom,delta_denom)
    if not record:
        row = dict(name=name, n=n, k=k, known_core_products=0, discrepancies=[],
                   status='no solver receipt', **dict.fromkeys(TOTALS))
    else:
        row = fields.attempt(n,k,e,name,record,dict(info,**fs))
        for key in TOTALS:
            row.setdefault(key,None)
        for key in ('core_products','words','refills','updates','observations','rejected_words',
                    'eigensolves'):
            if fs.get(key) is not None and row[key] != fs[key]:
                row['discrepancies'].append('audit '+key)
        if (record.get('source_entries') != info['entries'] or
                ('B' in record and 'B' in info and record['B']!=info['B'])):
            row['discrepancies'].append('source inventory or B')
        if 'workspace_bytes' in record:
            priced = ((224<<20) + 1024*info['entries'] + 8192*n*n + 2048*n*k +
                      desc['descriptor_charge_bytes'])
            if priced != record['workspace_bytes']:
                row['discrepancies'].append('workspace')
        row['native_hashes'] = _native_cost(record)
        row['receipt_bytes'] = len(json.dumps(record,separators=(',',':')).encode())
        row['missing_work'] = _padded(info,record,row)
        if record.get('status')=='CERTIFIED':
            if (row.get('core_products')!=4*n*record['updates']+(4*n*n+16*n*k)*record['observations']
                    or F(record['epsilon'])!=F(1,denom)
                    or F(record['allocated_delta'])!=F(1,8*delta_denom)):
                row['discrepancies'].append('work identity or contract')
        # Original host identity for the pinned Linux/clang build. An alternate
        # build must have its actual hash and size established before freeze.
        row['risk_inputs'] = {key:record.get(key) for key in
            ['epsilon','allocated_delta','burn_exponent','ell','tail_events']}
    row.update(offline_audit=_audit_work(n,k,e,audit), source=info,
               descriptor_per_compilation=desc)
    if call is not None:
        row.update(forecast=call.get('forecast'),workspace_bytes=(record or {}).get('workspace_bytes'),
                   construction=dict(scope_remap_entries=n+2*e, value_strings=info['entries'],
                       byte_payload=info.get('model_bytes'), implicit_evidence_hash_bytes=1,
                       tilted_products=0 if name=='R' else 4),
                   retained_estimate_bytes=call.get('retained_estimate_bytes'))
        if call.get('forecast'):
            # Direct A/F plans. fields.validate rebuilds the full choice.
            row['choice'] = dict(builds=2, rejected_other_routes=0, cumulative_scopes=4*(n+e),
                cumulative_cardinality_checks=2*n, cumulative_free_site_scans=2*n,
                cumulative_entry_powers=2*(n+e), cumulative_exponent_searches=4,
                cumulative_exponent_guard_and_midpoints=36, cumulative_terminal_powers=4,
                compared_json_bytes=2*len(json.dumps(call['choice'],sort_keys=True).encode()),
                request_delta_denominator=delta_denom, epsilon_denominator=denom)
            S = 36*n*n + 16*n*k
            quote = call['forecast']
            if (quote.get('products_per_observation')!=S or quote.get('first_look_postburn')!=256*S
                    or quote.get('max_postburn')!=262144*S or quote.get('matrix_dimension')!=4*n):
                row['discrepancies'].append('opening arithmetic')
        if 'model_sha256' in info and info['model_sha256'] != (call.get('binding') or {}).get('model_sha256'):
            row['discrepancies'].append('submodel bytes')
        if call.get('source_bytes') is not None:
            row['construction'].update(sha256_bytes_at_encoding=call['source_bytes']+1,
                                       bit_lengths=2*info['entries'])
            if call.get('problem'):
                row['construction'].update(sha256_bytes_at_load=call['source_bytes']+1,
                                           fractions_at_load=info['entries'],inventory_pairs=8*n)
        if record and record.get('status')=='CERTIFIED':
            row['internal_published']=_normalization(n,k)
        problem = call.get('problem') or {}
        if problem and problem.get('descriptor_charge_bytes')!=desc['descriptor_charge_bytes']:
            row['discrepancies'].append('descriptor')
    return row


def _normalization(n,k):
    return dict(inventory_rows=4*n, missing_rows=4*(n-k), endpoint_and_point_parses=12*k,
                endpoint_distance_subtractions=8*k, simplex_groups=n,
                projected_coordinates=4*k)


def _orchestration(arm, result, src, directory):
    source, cut = result.get('source') or {}, result.get('cut') or {}
    phases = result.get('phases') or []
    logs = result.get('prefix_bytes') or []
    d = dict(phase_clocks=phases, measured_operations=result.get('operations'),
             source=source, prefix_writes_logged=len(logs), prefix_bytes_logged=sum(logs),
             retained_prefix_bytes=_file_size(directory,'prefix.json'),
             final_file_bytes=_file_size(directory,'answer.json'))
    if source:
        d['bind_read_and_sha256_bytes'] = sum(source.get(key,0) for key in (
            'source_bytes','evidence_bytes','query_bytes'))
    d['written_files'] = {name:_file_size(directory,name)
                          for name in ['isolation.json','publication.json','answer.json','prefix.json',
                                       *(p+'.uai' for p in PARTS)]}
    if arm=='G':
        return d
    n, e, v = src['n'], src['edges'], src['entries']
    if 'dfs_arcs' in source:
        d['filter'] = dict(source_read_and_sha256_bytes=src['model_bytes']+src['evidence_bytes'],
                           fractions_loaded=v, nonnegative_tests=v, positivity_tests=n+e,
                           min_comparisons=v-n-e, operand_bit_lengths=2*v,
                           adjacency_inserts=2*e, inventory_pairs=8*n,
                           dfs_arcs=source['dfs_arcs'], dfs_nodes=source.get('dfs_nodes'))
    if result.get('outcome')=='COMPLETE':
        d['final_published']=_normalization(n,1)
    if cut:
        r = len(cut['R'])
        left = n-r
        d['map'] = dict(endpoint_columns=4, bridge_table_entries=16, mapped_ids=n,
                        sorted_side_lengths=[left,r], degree_checks=n,
                        side_sort_comparisons_conservative_upper=left**2+r**2,
                        column_sort_size=4, column_width=4, column_comparisons_upper=6,
                        axis_membership_tests=n+2*e-2, retained_factors=n+e-1,
                        retained_scopes=n+e-1, retained_axis_tests=n+2*e-2,
                        right_entries_inspected=4*r+8*r*(r-1))
        d['gate_bisections'] = [g.get('bisections') for g in result.get('gates',[])]
        d['gate_work'] = [dict(g['work'],level=g['level'],bisections=g['bisections'],
                             endpoint_roundings=8,grid_coordinates=4,deficit_allocations=4,
                             receipt_bytes=len(json.dumps(g,separators=(',',':')).encode()))
                          for g in result.get('gates',[])]
        d['risk_plan'] = dict(order=(result.get('plan') or {}).get('order'),
                              shares=result.get('risk'), transitions=result.get('transitions'))
        d['rank'] = dict(terms=24,signs=[12,12],products=72,exact_abs=str(abs(F(cut['det']))))

        if 'coarse' in result:
            d['coarse'] = dict(incident_pairs=r-1, min_max_comparisons=24*(r-1),
                               products=8*(r-1), endpoint_divisions=8, inspected_values=16*(r-1)+4)
    return d


def _screen(d, result, supervision, directory):
    phases = d['orchestration']['phase_clocks']
    def price(*keys):
        return sum(p['wall_s'] for p in phases if p.get('name') in keys)
    pub = None
    if _file_size(directory,'publication.json'):
        pub = json.loads((Path(directory)/'publication.json').read_bytes())
    d.update(prefix_s=price('logging.prefix'),coarse_s=price('coarse'),
             early_gates_s=price('gate0','gate1'),serialization_s=(pub or {}).get('encode_write_s'),
             cold_less_screen_and_logs_s=None)
    cold = supervision.get('cold_s')
    if cold is not None and pub and not d['prefix_or_missing']:
        d['cold_less_screen_and_logs_s'] = cold-d['prefix_s']-d['coarse_s']-d['early_gates_s']
        d['orchestration']['final_payload'] = pub
        d['orchestration']['cold_unpartitioned_s'] = cold-sum(p['wall_s'] for p in phases)-d['serialization_s']
    # Derived operation counts, compared to the producer's explicit Meter.
    operations = result.get('operations') or {}
    def compare(label, **expected):
        for kind, count in expected.items():
            key = label+'.'+kind
            if (operations.get(key) or {}).get('count')!=count:
                d['discrepancies'].append('rational charges '+key)
    if result.get('cut'):
        compare('filter',mul=72,add=12,sub=12)
    for gate in result.get('gates',[]):
        w = gate['work']
        a,t = w['unique']
        pairs = a*t
        comparisons = 8*(a-1)+16*(pairs-1)
        if (w['candidates']!=[24,24] or not (1<=a<=24 and 1<=t<=24)
                or w['pairs']!=pairs or w['comparisons']!=comparisons
                or w['cross_products']!=2*comparisons or not 0<=gate['bisections']<=41):
            d['discrepancies'].append('gate work')
        compare('gate'+str(gate['level']), add=288+16*a+36*pairs, sub=253,
                mul=44+20*a+4*t+37*pairs, div=14+12*pairs,
                lcm=32+4*(a+t), exact_quotient=32+4*(a+t))
    if any(g['level']==2 for g in result.get('gates',[])):
        compare('remote',add=12,sub=6)
    if result.get('local'):
        compare('ratio',div=16)
    if result.get('coarse'):
        compare('coarse',mul=8*result['coarse']['neighbors'],div=8,add=44,sub=6)
    for x in result.get('transitions',[]):
        if x.get('action')=='subanswer checked':
            name=x['call']
            k=2 if name=='L0' else 1
            compare(name+'.check',add=16*k,sub=6*k)
            if name!='R':
                compare(name+'.encode',mul=4)


def account(model, evidence, sites, result, arm, supervision=None, audit=None, directory=None):
    """Return one standalone JSON-safe ledger. Null marks an unresolved total."""
    result, audit, supervision = result or {}, audit or {}, supervision or {}
    checks = {s.get('kind'):s for s in audit.get('fields',[]) if isinstance(s,dict)}
    src = _inventory(model, extra=arm=='G' and
                     'eligible_edges' not in (checks.get('G',{}).get('field_stats') or {}))
    src.update(evidence_bytes=len(evidence),query_bytes=_file_size(directory,'query.json'))
    n, e = src['n'], src['edges']
    work = []
    common = None
    missing = not result or (directory is not None and _file_size(directory,'answer.json') is None)
    if arm=='G':
        raw = result.get('public') or {}
        common = public.ledger(raw,n,len(sites),e,max(src['operand_bits']),src['lcm_product_bits'],
                               len(model),len(evidence),src.get('query_bytes'))
        for item in raw.get('attempts') or []:
            record = (item.get('mechanism') or {}).get('joint_field')
            if record:
                work.append(_call('G',record,src,checks.get('G',{}),None))
            elif (item.get('configuration') or {}).get('joint_field'):
                missing = True
        if not raw:
            missing = True
        if raw and not work and common['forecast'].get('planned') and common['forecast'].get('launched') is not False:
            missing = True
    else:
        calls = result.get('calls') or {}
        for name in PARTS:
            if name not in calls:
                continue
            c = calls[name]
            record = ((c.get('result') or {}).get('mechanism') or {}).get('joint_field')
            entry = checks.get(name,{})
            if not all(s in c for s in ('entries','edges','n')):
                work.append(dict(name=name,status='construction prefix',known_core_products=0,
                                 discrepancies=[],**dict.fromkeys(TOTALS)))
                missing = True
                continue
            info = dict(n=c['n'],edges=c['edges'],entries=c['entries'],model_bytes=c.get('source_bytes'),
                        operand_bits=c.get('operand_bits'))
            if directory is not None and _file_size(directory, name+'.uai') is not None:
                info = _inventory((Path(directory)/(name+'.uai')).read_bytes(),
                    extra=bool(record) and 'eligible_edges' not in (entry.get('field_stats') or {}))
            row = _call(name,record,info,entry,c)
            if not record and not missing and not any(
                    t.get('action')=='execute' and t.get('call')==name
                    for t in result.get('transitions',[])):
                row.update(dict.fromkeys(TOTALS,0),status='stopped before solver')
            work.append(row)
    d = dict(arm=arm, original=src, subcalls=work, public_path=common, prefix_or_missing=missing,
             orchestration=_orchestration(arm,result,src,directory),
             known_core_products=sum(x.get('known_core_products') or 0 for x in work),
             discrepancies=[x['name']+': '+msg for x in work for msg in x['discrepancies']],
             supervisor={s:supervision.get(s) for s in ('cold_s','cpu_s','peak_rss','hwm_bytes',
                  'gap_s','samples','monitor_cpu_s','exit','ok','violation')},
             offline_composition=audit.get('engine'))
    _screen(d,result,supervision,directory)
    if result.get('coarse'):
        d['orchestration']['coarse'].update(_growth(model,result,d['discrepancies']))
    d['external_audit'] = _audit_metrics(audit,work,src,directory)
    if common and common['forecast'].get('matches') is False:
        d['discrepancies'].append('public forecast')

    if directory is not None:
        for name in PARTS:
            call = (result.get('calls') or {}).get(name) or {}
            if 'binding' in call and _file_size(directory,name+'.uai') is None:
                d['discrepancies'].append('missing submodel '+name)
    for key in TOTALS:
        d[key] = (None if missing or any(x.get(key) is None for x in work)
                  else sum(x[key] for x in work))
    return d


def _padded(info, record, row):
    """Partition selected paid terms on the acknowledged prefix (self slots separate)."""
    if 'degree' not in info:
        return None
    n = info['n']
    missing = [n-1-d for d in info['degree']]
    targets = record['sites']
    d = dict(directed_slots=sum(missing), ordered_ones_cells=16*sum(missing),
             omitted_mesh_pairs=sum(missing)//2, padded_mesh_index=1,
             step_padded_product_bounds=[4*min(missing),4*max(missing)],
             snapshot_padded_products_per_observation=4*sum(missing),
             zero_slope_products_per_observation=16*sum(missing[i] for i in targets))
    if 'acknowledged_observations' in row:
        m, h = row['acknowledged_observations'], row['acknowledged_updates']
        fixed = m*(d['snapshot_padded_products_per_observation']+d['zero_slope_products_per_observation'])
        d.update(acknowledged_absent_products_bounds=[fixed+h*x for x in d['step_padded_product_bounds']],
                 acknowledged_self_products=4*(h+n*m)+16*len(targets)*m)
    return d


def _growth(model, record, discrepancies):
    """Replay just the incident products in source order, including pre-cancellation lengths.

    Bit length pairs are numerator, denominator. The direct product of lengths
    prices schoolbook multiplication in bit cells, not CPU instructions.
    """
    b, skip = record['cut']['B'], record['cut']['A']
    tokens=iter(model.split())
    next(tokens)
    n=int(next(tokens))
    for _ in range(n):
        next(tokens)
    scopes=[tuple(int(next(tokens)) for _ in range(int(next(tokens)))) for _ in range(int(next(tokens)))]
    pairs=[]
    for scope in scopes:
        row=[next(tokens) for _ in range(int(next(tokens)))]
        if b not in scope or skip in scope:
            continue
        values=[F(x.decode()) for x in row]
        if len(scope)==1:
            unary=values
        else:
            pairs.append([values[4*i:4*i+4] if scope[0]==b else values[i::4] for i in range(4)])
    lengths=lambda x: [x.numerator.bit_length(),x.denominator.bit_length()]
    low, high = unary.copy(), unary.copy()
    growth=[]
    cells = [0,0]
    sums = [0,0]
    before = [0,0]
    for rows in pairs:
        for side, fn in ((low,min),(high,max)):
            for i, vals in enumerate(rows):
                x, y = side[i], fn(vals)
                raw = [(x.numerator*y.numerator).bit_length(),(x.denominator*y.denominator).bit_length()]
                side[i] *= y
                for j,(a,c,z) in enumerate(zip(lengths(x),lengths(y),lengths(side[i]))):
                    cells[j] += a*c
                    sums[j] += z
                    before[j] = max(before[j],raw[j])
        growth.append(list(map(max,zip(*map(lengths,low+high)))))
    measured = record['operations']['coarse.mul']
    if (record['coarse']['neighbors']!=len(pairs) or sums!=measured['bit_sums'][4:]
            or list(map(max,zip(*growth)))!=measured['result_bits']):
        discrepancies.append('incident product bit totals')
    return dict(bits_after_each_neighbor=growth, numerator_denominator_bits_end=list(map(lengths,low+high)),
                sum_product_bits=sums, peak_raw_product_bits=before, schoolbook_bit_cells=cells,
                audit_extra_source_tokens=len(model.split()),audit_extra_fractions=4+16*len(pairs))


def _audit_metrics(audit, work, source, directory):
    engine = audit.get('engine') or {}
    gates=[]
    for g in engine.get('gate_work',[]):
        a,p=g['a_vertices'],g['pairs']
        gates.append(dict(g, candidate_upper_per_simplex=32, ratio_dot_product_lanes=16*a,
                          h_products=4*p,h_sums=3*p,h_divisions=4*p,
                          mixture_dot_product_lanes=32*p,
                          extrema_comparisons=8*(a-1)+16*(p-1)))
    return dict(verification=audit.get('verified'), composition=gates,
                input_model_bytes=source['model_bytes'], input_model_entries=source['entries'],
                retained_receipt_bytes=_file_size(directory,'answer.json'),
                submodel_binding_sha256_bytes=sum((r.get('source') or {}).get('model_bytes') or 0
                                                 for r in work if r['name']!='G'),
                cost_inventory_fraction_parses=source['entries']+sum(
                    (r.get('source') or {}).get('entries') or 0
                    for r in work if r['name']!='G' and (r.get('source') or {}).get('model_sha256')),
                cost_inventory_sha256_bytes=source['model_bytes']+sum(
                    (r.get('source') or {}).get('model_bytes') or 0
                    for r in work if r['name']!='G' and (r.get('source') or {}).get('model_sha256')))
