"""Offline cost of a DENSE-QUERY-3 original request, including refusals.

Use on the bytes, producer record, supervisor record and independent audit
from a single slot. No package, model generator, numerical fitting or sampler.
The ledger distinguishes amount spent from conditional prices. See COST.md.
"""
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
import math
import csv
from collections import Counter, defaultdict
import sys
sys.set_int_max_str_digits(100000)
from pathlib import Path

if __package__:
    from . import dq_fieldcost as fields, dq_publiccost as public
else:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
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
        row['handle'] = record.get('handle')
        row['opened'] = record.get('opened')
        row['closed'] = record.get('closed')
        row['poisoned'] = record.get('poisoned')
        row['inversion_integers']=[]
        for M,values in record.get('tick_history') or ([(record['observations'],record['reciprocal_sum_ticks'])]
            if record.get('reciprocal_sum_ticks') else []):
            shifted=(M-F(record['ell'])/F(record['eta']))*(1<<70)
            flattened=[v for site in values for pair in site for v in pair]
            row['inversion_integers'].append(dict(M=M, count=len(flattened),available=shifted>0,
                tick_bits_max=max(flattened).bit_length(),
                tick_bits_sum=sum(v.bit_length() for v in flattened),
                numerator_bits=shifted.numerator.bit_length(),denominator_bits=shifted.denominator.bit_length(),
                divisors_bits_max=(shifted.denominator*max(flattened)).bit_length() if shifted>0 else None,
                floors=len(flattened) if shifted>0 else 0))
        if 'batches' in record:
            row['batch_polls_retained'] = len(record['batches'])
            row['batch_journal_bytes'] = len(json.dumps(record['batches'],separators=(',',':')).encode())
            reached=len(record.get('looks',[]))
            row['differential_values'] = 8*k*reached
            row['differential_uint64_subtractions'] = 8*k*max(0,reached-1)
            row['differential_uint64_comparisons'] = 8*k*max(0,reached-1)
            row['progressive_snapshot_uint64_to_python'] = 24*k*reached
            row['word_counter_polls_acknowledged'] = len(record['batches'])
        row['persistent_chain_payload_bytes'] = (78336 + 32*n + 128*n*n + 128*n*k + 32*k + 4*k + 64*k
            if record.get('native_build') else 0)
        row['witness_ascii_bytes'] = sum(len(record.get(z,'')) for z in ('gram_b64','coefficients_b64'))
        row['scored_looks'] = len(record.get('history',[]))
        row['unavailable_looks'] = sum(F(record['eta'])*m<=record['ell'] for m,_ in record.get('history',[]))
        row['successful_batch_polls'] = ((row['U_done'] or 0)+59999)//60000+(row['M'] or 0)//128
        row['receipt_bytes'] = len(json.dumps(record,separators=(',',':')).encode())
        row['missing_work'] = _padded(info,record,row)
        if record.get('status') in ('CERTIFIED','STATISTIC'):
            if (row.get('core_products')!=4*n*record['updates']+(4*n*n+16*n*k)*record['observations']
                    or F(record['epsilon'])!=F(1,denom)
                    or F(record['allocated_delta'])!=F(1,8*delta_denom)):
                row['discrepancies'].append('work identity or contract')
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
             source=source, prefix_writes_logged=len(logs)+int('initial_prefix_bytes' in result),
             prefix_bytes_logged=sum(logs)+result.get('initial_prefix_bytes',0),
             initial_prefix_bytes=result.get('initial_prefix_bytes'),
             dispatch_file_bytes=_file_size(directory,'dispatch.json'),
             nondispatch_file_bytes=_file_size(directory,'nondispatch.json'),
             retained_prefix_bytes=_file_size(directory,'prefix.json'),
             final_file_bytes=_file_size(directory,'answer.json'))
    if result.get('outcome')=='PENDING' and d['retained_prefix_bytes']:
        # prefix() serializes before it appends that write's own byte count.
        d['prefix_writes_logged']+=1
        d['prefix_bytes_logged']+=d['retained_prefix_bytes']
    if source:
        d['bind_read_and_sha256_bytes'] = sum(source.get(key,0) for key in (
            'source_bytes','evidence_bytes','query_bytes'))
    d['written_files'] = {name:_file_size(directory,name)
                          for name in ['isolation.json','publication.json','answer.json','prefix.json',
                                       *(p+'.uai' for p in PARTS)]}
    if arm=='G':
        return d
    n, e, v = src['n'], src['edges'], src['entries']
    if source.get('entries'):
        d['binding_pass']=dict(exact_read_bytes=src['model_bytes']+src['evidence_bytes'],
                               slots=src['entries'],input_tokens=src['tokens'])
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
        d['integer_minimax_bounds'] = [
            _select(_gate_row(g),'minimax_integer_bits_upper minimax_add_sub_bounds endpoint_floor_ceil_calls minimax_halvings')
            for g in [*result.get('gates',[]),*(f for act in result.get('actions',[]) for f in act.get('forecasts',[]))]]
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
    if cold is not None and pub and d['serialization_s'] is not None and not d['prefix_or_missing']:
        d['cold_less_screen_and_logs_s'] = cold-d['prefix_s']-d['coarse_s']-d['early_gates_s']
        d['orchestration']['final_payload'] = pub
        d['orchestration']['post_visibility_s'] = (supervision['end']-pub['visible']
            if 'end' in supervision and 'visible' in pub else None)
        if 'cpu_s' in supervision and 'encode_write_cpu_s' in pub:
            d['orchestration']['cpu_unpartitioned_s']=supervision['cpu_s']-sum(x['cpu_s'] for x in phases)-pub['encode_write_cpu_s']
        d['orchestration']['cold_unpartitioned_s'] = cold-sum(p['wall_s'] for p in phases)-d['serialization_s']
    # Derived operation counts, compared to the producer's explicit Meter.
    operations = result.get('operations') or {}
    for name,op in operations.items():
        count=op['count']
        x,y,z,v,r,s=op['bit_sums']
        left,right=op['operand_bits']
        top,bottom=op['result_bits']
        if not (type(count) is int and count>0 and name.rsplit('.',1)[-1] in
                ('add','sub','mul','div','exact_quotient','lcm')
                and all(type(i) is int and i>=0 for i in (x,y,z,v,r,s,left,right,top,bottom))
                and max(x,z)<=left*count and left<=x+z and max(y,v)<=right*count
                and right<=y+v and top<=r<=top*count and bottom<=s<=bottom*count
                and min(y,v,s)>=count):
            d['discrepancies'].append('meter range '+name)
    def compare(label, **expected):
        for kind, count in expected.items():
            key = label+'.'+kind
            measured=(operations.get(key) or {}).get('count',0)
            # A failed ranking can include some arithmetic of the next
            # candidate. Do not infer an unlogged forecast or refund it.
            partial = result.get('outcome')!='COMPLETE' and label in ('forecast','ranking','gate2','remote')
            if measured<count or (not partial and measured!=count):
                d['discrepancies'].append('rational charges '+key)
    if result.get('cut') or result.get('reason','').endswith('requires full rank bridge'):
        compare('filter',mul=72,add=12,sub=12)
    all_gates = [('gate'+str(g['level']),g) for g in result.get('gates',[])]
    progressive = d['arm'] in ('H','C','P')
    actions = result.get('actions',[])
    forecasts = [f for a in actions for f in a.get('forecasts',[])]
    all_gates.extend(('forecast',f) for f in forecasts)
    priced = defaultdict(Counter)
    for label, gate in all_gates:
        w = gate['work']
        a,t = w['unique']
        pairs = a*t
        comparisons = 8*(a-1)+16*(pairs-1)
        if (w['candidates']!=[24,24] or not (1<=a<=24 and 1<=t<=24)
                or w['pairs']!=pairs or w['comparisons']!=comparisons
                or w['cross_products']!=2*comparisons or not 0<=gate['bisections']<=41):
            d['discrepancies'].append('gate work')
        priced[label].update(add=288+16*a+36*pairs, sub=253,
                mul=44+20*a+4*t+37*pairs, div=14+12*pairs,
                lcm=32+4*(a+t), exact_quotient=32+4*(a+t))
    for label, charge in priced.items():
        compare(label,**charge)
    if any(g['level']==2 for g in result.get('gates',[])):
        states=len({tuple(g.get('counts',[0]))[-1] for g in result['gates'] if g['level']==2})
        compare('remote',add=12*states,sub=6*states)
    if progressive:
        _progressive(d,result,forecasts,compare)
    if result.get('local'):
        compare('ratio',div=16)
    if result.get('coarse'):
        compare('coarse',mul=8*result['coarse']['neighbors'],div=8,add=44,sub=6)
    for x in result.get('transitions',[]):
        if x.get('action')=='subanswer checked' and not progressive:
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
        if not raw and audit.get('disposition')!='NONDISPATCH':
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
    d['disposition']=audit.get('disposition')
    if d['disposition']=='NONDISPATCH':
        if work or result.get('public') or result.get('calls') or result.get('dispatch'):
            d['discrepancies'].append('inconsistent pre-dispatch price')
        elif result:
            d['prefix_or_missing']=missing=False
    elif d['disposition']=='INTERRUPTED' and not result.get('public') and not result.get('calls'):
        d['prefix_or_missing']=missing=True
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
    if missing or d['core_upper'] is None:
        d['censored'] = _bound(src,arm,work)
        if d['censored'] is not None:
            d['core_upper']=d['censored']['upper']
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
    forecasts=[]
    for action in audit.get('actions',[]):
        for f in action.get('forecasts',[]):
            a,t=f['work']['unique']
            p=a*t
            forecasts.append(dict(action=f['action'],a_vertices=a,t_vertices=t,pairs=p,
                candidate_upper_per_simplex=32,ratio_dot_product_lanes=16*a,
                h_products=4*p,h_sums=3*p,h_divisions=4*p,
                mixture_dot_product_lanes=32*p,extrema_comparisons=8*(a-1)+16*(p-1)))
    return dict(verification=audit.get('verified'), composition=gates,forecasts=forecasts,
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


def _bound(src,arm,work):
    """Finite path ceiling for a lost receipt, never an imputed exact cost.

    Each possible field entry needs m > ell/(8*(last-ell)) to open a
    trajectory at all. In particular, the burn is finite without knowing m.
    Use one full joint field instruction for G. Any nonfield fallback is
    outside W. For the planted inputs the side sizes are known.
    """
    if src['n'] not in (128, 6):
        return None
    M = fields.CLOCK[-1]
    n = src['n']
    l = 32 if n==128 else 3
    terms = [('G', n)] if arm=='G' else [(p, n-l if p=='R' else l) for p in PARTS]
    data=[]
    for part,n in terms:
        k = 2 if part=='L0' else 1
        b,ell = (18,21) if part=='G' else (20,23)
        max_B=2*n+4*(n+n*(n-1)//2)
        inverse_bound=F(8*(M-ell),ell)
        U=math.ceil((F(347,1000)*max_B+b)*n*inverse_bound)
        end=(2048 if part=='R' else 32768) if arm in ('H','C','P') else M
        data.append(dict(name=part, n=n, k=k, burn_upper=U, observations_upper=end,
                         products_upper=4*n*U+(36*n*n+16*k*n)*end,
                         words_upper=(U+8*n*end)*(64 if 2048%n else 1)))
    upper=sum(x['products_upper'] for x in data)
    low=sum(x.get('known_core_products') or 0 for x in work)
    return dict(upper=upper, prefix_lower=low, unknown_suffix_upper=upper-low, terms=data)


def _progressive(d,result,forecasts,compare):
    """Account for every reached proposal, retaining all rejected alternatives."""
    actions=result.get('actions',[])
    calls=result.get('calls',{})
    rates={p:4*c['n']*(9*c['n']+4*(1+(p=='L0'))) for p,c in calls.items() if 'n' in c}
    cumulative=0
    peak=0
    for p in PARTS:
        c=calls.get(p,{})
        quote=c.get('forecast') or {}
        if 'workspace_bytes' in quote:
            cumulative+=quote['workspace_bytes']
            combined=cumulative+c['retained_estimate_bytes']
            peak=max(peak,combined)
            if c.get('combined_estimate_bytes')!=combined:
                d['discrepancies'].append('retained workspace '+p)
        if 'binding' in c and p!='R':
            compare(p+'.encode',mul=4)
    rejected=0
    for a in actions:
        def price(pair):
            name,after=pair
            before=a['counts'][PARTS.index(name)]
            return rates[name]*(after-before)
        if a.get('products')!=price(a['chosen']):
            d['discrepancies'].append('chosen action price')
        for f in a.get('forecasts',[]):
            if f['products']!=price(f['action']):
                d['discrepancies'].append('forecast price')
            rejected+=int(f['action']!=a['chosen'])
    phases = result.get('phases',[])
    ranking=[x for x in phases if x['name']=='rank']
    solves=[x for x in phases if x['name'].endswith(('.solve','.resume'))]
    gate_clocks=[x for x in phases if x['name'] in ('gate0','gate1','gate2')]
    d['progressive']=dict(
        priority=result.get('priority'), order=result.get('schedule'),
        model_sort_size=4 if result.get('priority') else 0,
        model_sort_comparisons_upper=6 if result.get('priority') else 0,
        peak_combined_estimate_bytes=peak,
        cumulative_reserved_workspace_bytes=cumulative,
        retained_native_payloads=sum(x.get('persistent_chain_payload_bytes',0) for x in d['subcalls']),
        retained_witness_ascii_bytes=sum(x.get('witness_ascii_bytes',0) for x in d['subcalls']),
        forecast_count=len(forecasts), forecast_rejected=rejected,
        action_count=len(actions), allowed_count=sum(len(x['allowed']) for x in actions),
        total_chosen_increments=sum(x['products'] for x in actions),
        completed_increments=sum(x['products'] for x in actions if x.get('after') is not None),
        formed_increments=len(actions)+len(forecasts),
        score_max_comparisons=sum(max(0,len(x['forecasts'])-1) for x in actions),
        score_tie_tests=len(forecasts),
        forecast_pairs=sum(f['work']['pairs'] for f in forecasts),
        forecast_gate_bytes=sum(len(json.dumps(f,separators=(',',':')).encode()) for f in forecasts),
        real_pairs=sum(g['work']['pairs'] for g in result.get('gates',[])),
        resumes=sum(x['name'].endswith('.resume') for x in solves),
        rank_wall_s=sum(x['wall_s'] for x in ranking),rank_cpu_s=sum(x['cpu_s'] for x in ranking),
        active_solve_wall_s=sum(x['wall_s'] for x in solves),
        active_solve_cpu_s=sum(x['cpu_s'] for x in solves),
        gate_wall_s=sum(x['wall_s'] for x in gate_clocks),
        gate_cpu_s=sum(x['cpu_s'] for x in gate_clocks))
    charges=Counter()
    for f in forecasts:
        charges.update(sub=1,div=1)
        name=f['action'][0]
        boxes=([f['t']] if name=='R' else [f['p'][int(name[1])]])
        if name=='L0':
            boxes.append(f['a'])
        for box in boxes:
            positive = int(any(F(u)>F(l) for l,u in box))
            charges.update(add=12+8*positive,sub=4+positive,mul=4*positive,div=8+positive)
    charges.update(sub=sum(x.get('after') is not None for x in actions))
    compare('ranking',**charges)
    if result.get('outcome')=='COMPLETE':
        # Independent decomposition into initialization, burn and increments.
        total=sum(4*x['n']*x['U']+rates[x['name']]*(256 if x['name']=='R' else 8192)
                  for x in d['subcalls']) + sum(x['products'] for x in actions)
        if total!=d['known_core_products']:
            d['discrepancies'].append('initialization plus action products')
        for p in calls:
            advances=1+sum(a['chosen'][0]==p for a in actions)
            measured=(2 if p=='L0' else 1)*advances
            compare(p+'.check',add=16*measured,sub=6*measured)


def _read(path,default=None):
    return json.loads(path.read_bytes()) if path.is_file() else default


def _csv(path,rows):
    cols=list(dict.fromkeys(k for r in rows for k in r)) or ['slot']
    with path.open('w',encoding='utf-8',newline='') as output:
        writer=csv.DictWriter(output,fieldnames=cols,lineterminator='\n')
        writer.writeheader()
        for r in rows:
            writer.writerow({k:json.dumps(v,sort_keys=True,separators=(',',':'))
                             if isinstance(v,(list,tuple,dict)) else v for k,v in r.items()})


def _evidence(law,rec):
    if law=='G':
        return next(((a.get('mechanism') or {})['joint_field']
                     for a in (rec.get('public') or {}).get('attempts',[])
                     if (a.get('mechanism') or {}).get('joint_field')), {})
    return (((rec.get('calls',{}).get(law) or {}).get('result') or {})
            .get('mechanism') or {}).get('joint_field') or {}


def _trajectory(row,r):
    """Post-panel cross-foot of trajectory work, from raw counters alone."""
    if not r:
        return
    n,k=len(r['free']),len(r['sites'])
    rate=4*n*(9*n+4*k)
    if row['per_snapshot_core']!=rate:
        raise ValueError('rate')
    if 'margin_m' in r:
        u=math.ceil((F(347,1000)*r['B']+r['burn_exponent'])*n/F(r['margin_m']))
        if r['burn']!=u:
            raise ValueError('burn')
    w=r.get('random_uint64_consumed')
    if w is None:
        return
    u,m=r.get('burn_completed',0),r.get('observations',0)
    h=u+8*n*m
    cost=4*n*(h+n*m+4*k*m)
    if w<h or row['refills']!=(w+8191)//8192 or row['committed_core']!=cost:
        raise ValueError('committed prefix')
    if r.get('reason')=='ambiguous_field_transition' and 2048%n==0 and w>h:
        extra=(w-h-1)//(8*n) if u==r['burn'] else 0
        exact=4*n*(w+(n+4*k)*(m+extra))
        if not 0<=extra<128 or not row['core_lower']==row['core_upper']==exact:
            raise ValueError('failed step suffix')
    if row['core_products'] is not None:
        if not (cost==row['core_lower']==row['core_upper']==row['core_products']
                and w-h==row['rejected_words'] and row['updates']==h
                and (w==h if 2048%n==0 else w<=64*h)):
            raise ValueError('words or products')


def _gate_row(g):
    a,t=g['work']['unique']
    adjacent=int(F(g['radius'])>0)
    return dict(radius=g['radius'],ok=g.get('ok'),**g['work'],
                minimax_integer_bits_upper=43, minimax_add_sub_bounds=[61+17*g['bisections']+9*adjacent,61+18*g['bisections']+17*adjacent],
                endpoint_floor_ceil_calls=8, minimax_halvings=g['bisections'],
                bisections=g['bisections'], divisions=14+12*a*t,
                additions=288+16*a+36*a*t,subtractions=253,
                multiplications=44+20*a+4*t+37*a*t, exact_quotients=32+4*(a+t),
                receipt_bytes=len(json.dumps(g,separators=(',',':')).encode()))


def _select(obj,keys):
    return {k:obj.get(k) for k in keys.split()}


def tables(root,out):
    """Read only sealed records. No inference dependency or randomness."""
    root,out=Path(root),Path(out)
    out.mkdir(exist_ok=True,parents=True)
    names=['slots','handles','looks','actions','gate_work','phases','operations','forecasts','growth','telemetry']
    rows={k:[] for k in names}
    schedule=_read(root/'schedule.json') or (_read(root/'plan.json') or {})['controls']
    for identity in schedule:
        s=str(identity['slot'])
        p=root/'slots'/s
        meta=dict(slot=s,key=identity.get('key',identity.get('i')),target=identity.get('target'),arm=identity['arm'])
        read=lambda name:_read(p/(name+'.json'),{})
        sup,aud,verification,w=map(read,['supervision','audit_supervision','audit','cost'])
        rec=read('answer') or read('prefix')
        summary=w.get('progressive',{})
        orchestration=w.get('orchestration',{})
        phase_list=orchestration.get('phase_clocks',[])
        clocks='cold_s cpu_s peak_rss hwm_bytes gap_s samples monitor_cpu_s violation exit ok'
        cold=_select(sup,clocks)
        offline={'audit_'+k:v for k,v in _select(aud,clocks).items()}
        both=(sup['cold_s']+aud['cold_s']) if sup and aud else None
        if w and not w.get('discrepancies'):
            if w['core_products'] is not None and sum(x['core_products'] for x in w['subcalls'])!=w['core_products']:
                raise ValueError('slot sum '+s)
        rows['slots'].append(dict(meta,launched=bool(sup or (p/'start.json').exists()),
            assessed=bool(w and verification),complete=verification.get('complete'),
            verified=verification.get('verified'),disposition=verification.get('disposition'),
            reason=rec.get('reason'),grade=rec.get('guarantee'),cold_plus_audit_s=both,
            **cold,**offline,**{k:w.get(k) for k in TOTALS},
            known_core_products=w.get('known_core_products'),prefix_or_missing=w.get('prefix_or_missing'),
            **summary,slot_bytes=sum(x.stat().st_size for x in p.rglob('*') if x.is_file()),
            **{z+'_bytes':_file_size(p,z+'.json') for z in ['answer','prefix','audit','cost','dispatch','publication']},
            **_select(orchestration,'initial_prefix_bytes prefix_bytes_logged prefix_writes_logged cold_unpartitioned_s cpu_unpartitioned_s post_visibility_s'),
            **_select(w,'coarse_s early_gates_s prefix_s serialization_s')))
        for name,phase_rows in [('wrapper',phase_list),('public controller',(w.get('public_path') or {}).get('phases',[]))]:
            for i,item in enumerate(phase_rows):
                rows['phases'].append(dict(meta,layer=name,index=i,**item))
        for index,worker in enumerate((w.get('public_path') or {}).get('attempts') or []):
            for i,item in enumerate(worker.get('phases',[])):
                rows['phases'].append(dict(meta,layer='public worker '+str(index),index=i,**item))
        payload=orchestration.get('final_payload') or {}
        if payload:
            rows['phases'].append(dict(meta,layer='transport',index=0,name='serialize_and_write',
                wall_s=payload['encode_write_s'],cpu_s=payload['encode_write_cpu_s']))
        for op,x in sorted((orchestration.get('measured_operations') or {}).items()):
            rows['operations'].append(dict(meta,operation=op,**x))
        for j,bits in enumerate((orchestration.get('coarse') or {}).get('bits_after_each_neighbor',[]),1):
            rows['growth'].append(dict(meta,neighbor=j,peak_numerator_bits=bits[0],peak_denominator_bits=bits[1]))
        for x in w.get('subcalls',[]):
            name=x['name']
            r=_evidence(name,rec)
            _trajectory(x,r)
            key=dict(meta,law=name)
            m=x.get('observations')
            n=x.get('n')
            active=[z for z in phase_list if z['name'] in (name+'.solve',name+'.resume')]
            attrs='handle n k U U_done M status native_state reason margin B ell eta per_snapshot_core committed_core known_core_products opened closed poisoned successful_batch_polls differential_values persistent_chain_payload_bytes witness_ascii_bytes receipt_bytes workspace_bytes retained_estimate_bytes missing_work measured_s'
            rows['handles'].append(dict(key,**_select(x,attrs),**{k:x.get(k) for k in TOTALS},
                active_s=sum(t['wall_s'] for t in active) if active else None,
                active_cpu_s=sum(t['cpu_s'] for t in active) if active else None,
                burn_products=4*n*x['U_done'] if x.get('U_done') is not None else None,
                observation_products=m*x['per_snapshot_core'] if m is not None and 'per_snapshot_core' in x else None))
            for phase in x.get('phases',[]):
                rows['telemetry'].append(dict(key,**phase))
            history=dict(r.get('history',[]))
            ticks=dict(r.get('tick_history',[]))
            journal={item['count']:item for item in r.get('looks',[])}
            checked={z['count']:z for z in verification.get('looks',{}).get(name,[])}
            arithmetic={z['M']:z for z in x.get('inversion_integers',[])}
            for look in x.get('looks',[]):
                count=look['M']
                log=journal.get(count,{})
                snap=ticks.get(count)
                if name=='G' and r.get('observations')==count:
                    snap=r.get('reciprocal_sum_ticks')
                rows['looks'].append(dict(key,**look,reached=count in history or snap is not None,
                    reciprocal_available=snap is not None, sums=snap,inversion=arithmetic.get(count),
                    **_select(log,'ticks_delta words at'),verified=checked.get(count,{}).get('replayed'),
                    reason=checked.get(count,{}).get('reason'),
                    updates=(r['burn']+8*n*count) if count in history else None,
                    increment_paid=look['additional_core'] if count in history else None))
        indices=Counter()
        for i,g in enumerate(rec.get('gates',[])):
            level=g['level']
            label='gate'+str(level)
            phases=[v for v in phase_list if v['name']==label]
            run=phases[indices[level]] if indices[level]<len(phases) else {}
            indices[level]+=1
            rows['gate_work'].append(dict(meta,index=i,level=level,**_select(run,'wall_s cpu_s'),
                **_gate_row(g),**_select(g,'counts slack tv impact spread envelope witnesses box point')))
        ranks=[v for v in phase_list if v['name']=='rank']
        for i,a in enumerate(rec.get('actions',[])):
            rank=ranks[i] if i<len(ranks) else {}
            chosen=next((z for z in a.get('forecasts',[]) if z['action']==a['chosen']),{})
            error=(F(a['after'])-F(chosen['radius'])) if chosen and a.get('after') is not None else None
            rows['actions'].append(dict(meta,index=i,**_select(a,'counts allowed chosen before after delta products ties'),
                **_select(rank,'wall_s cpu_s'),predicted=chosen.get('radius'),actual_minus_predicted=str(error) if error is not None else None))
            for j,f in enumerate(a.get('forecasts',[])):
                rows['forecasts'].append(dict(meta,index=i,candidate=j,chosen=f['action']==a['chosen'],
                    **_select(f,'action score products p a t'),**_gate_row(f)))
    if (root/'schedule.json').exists():
        rows['break_even']=break_even(root,schedule,rows['slots'])
    for stem,entries in rows.items():
        _csv(out/(stem+'.csv'),entries)
    return {k:len(v) for k,v in rows.items()}



def break_even(root,schedule,slots):
    """Measured opportunity-cost diagnostic. Hold every non-rank clock fixed."""
    if __package__:
        from . import score
    else:
        import score
    eligible={}
    for identity,row in zip(schedule,slots,strict=True):
        arm=row['arm']
        if arm not in ('P','C') or not row['assessed']:
            continue
        result=score.slot(root,identity)[0]
        if result['complete'] and result['field_compatible']:
            eligible[arm,row['key'],row['target']]=row
    out=[]
    for key in (0,1,None):
        for target in ('X','Y',None):
            full=[(i,t) for i in (0,1) for t in 'XY'
                  if (key is None or i==key) and (target is None or t==target)]
            common=[(i,t) for i,t in full if all((a,i,t) in eligible for a in 'CP')]
            z=dict(key='all' if key is None else key,target=target or 'both',
                   scheduled=len(full),matched=len(common),instances=common)
            if common:
                def total(arm,field):
                    return sum(eligible[arm,i,t][field] for i,t in common)
                z.update(C_minus_P_products=total('C','core_products')-total('P','core_products'),
                         P_rank_s=total('P','rank_wall_s'),C_rank_s=total('C','rank_wall_s'),
                         P_rank_cpu_s=total('P','rank_cpu_s'),C_rank_cpu_s=total('C','rank_cpu_s'))
                for metric in ('cold_s','cold_plus_audit_s','cpu_s'):
                    margin=total('C',metric)-total('P',metric)
                    rank=total('P','rank_cpu_s' if metric=='cpu_s' else 'rank_wall_s')
                    z['C_minus_P_'+metric]=margin
                    z['break_even_P_rank_'+metric]=margin+rank
            out.append(z)
    return out


if __name__=='__main__':
    print(json.dumps(tables(*sys.argv[1:]),sort_keys=True))
