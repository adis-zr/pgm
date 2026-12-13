"""Post-panel descriptive totals. Reads frozen receipts only. No score changes."""
from collections import Counter
import json
import sys
from pathlib import Path
from fractions import Fraction
from math import ceil


def read(path, default=None):
    return json.loads(path.read_bytes()) if path.is_file() else default


def require(ok, why):
    if not ok:
        raise ValueError(why)


def trajectory(record, row):
    """Reconcile acknowledged work and check exact expenditure independently."""
    n, k = len(record['free']), len(record['sites'])
    rate = 4*n*(9*n+4*k)
    require(row['per_snapshot_core']==rate, 'products per observation')
    if 'margin_m' in record:
        m = Fraction(record['margin_m'])
        burn = ceil((Fraction(347,1000)*record['B']+record['burn_exponent'])*n/m)
        require(record['burn']==burn, 'burn')
    w = record.get('random_uint64_consumed')
    if w is None:
        return
    u = record.get('burn_completed', 0)
    M = record.get('observations', 0)
    h = u+8*n*M
    require(w>=h and row['refills']==(w+8191)//8192, 'words')
    committed=4*n*h+(n+4*k)*4*n*M
    require(committed==row['committed_core'], 'batch accounting')
    if record.get('reason')=='ambiguous_field_transition' and 2048%n==0:
        # Failed site draw occurs after the failing weight vector.
        additional=(w-1-h)//(8*n) if u==record['burn'] else 0
        require(0<=additional<128, 'interrupted sample suffix')
        paid=4*n*w+(n+4*k)*4*n*(M+additional)
        require(paid==row['core_lower']==row['core_upper'], 'failed step spending')
    if row['core_products'] is not None:
        require(committed==row['core_products']==row['core_lower']==row['core_upper'],
                'whole batches')
        require(w-h==row['rejected_words'] and row['updates']==h and
                (w==h if 2048%n==0 else w<=64*h),'site rejections')


def one(d):
    sup=read(d/'supervision.json',{})
    rev=read(d/'audit_supervision.json',{})
    work=read(d/'cost.json',{})
    audit=read(d/'audit.json',{})
    raw=read(d/'answer.json') or read(d/'prefix.json',{})
    start=read(d/'start.json',{})['row']
    stats = dict(slot=d.name, arm=start['arm'], target=start['target'], model=start['i'],
                 cost_record=bool(work), audit_complete=audit.get('complete'),
                 cold_s=sup.get('cold_s'),cpu_s=sup.get('cpu_s'),monitor_cpu_s=sup.get('monitor_cpu_s'),
                 audit_s=rev.get('cold_s'),audit_cpu_s=rev.get('cpu_s'),
                 audit_monitor_cpu_s=rev.get('monitor_cpu_s'),peak_rss=sup.get('peak_rss'),
                 audit_peak_rss=rev.get('peak_rss'),gap_s=sup.get('gap_s'),audit_gap_s=rev.get('gap_s'))
    sizes={name:(d/name).stat().st_size for name in
           ['answer.json','audit.json','cost.json','prefix.json','supervision.json','audit_supervision.json']
           if (d/name).is_file()}
    stats.update(file_bytes=sizes)
    if not work:
        return stats
    extra = work['orchestration']
    counters=Counter()
    calls={}
    for item in work['subcalls']:
        name=item['name']
        if name=='G':
            records=[b['mechanism']['joint_field'] for b in raw['public']['attempts']
                     if (b.get('mechanism') or {}).get('joint_field')]
            require(len(records)==1,'multiple field producers')
            r=records[0]
        else:
            info=raw['calls'][name]
            r=((info.get('result') or {}).get('mechanism') or {}).get('joint_field')
        if r:
            trajectory(r,item)
        fields={z:item.get(z) for z in ('n','k','U_done','M','status','native_state','reason','core_products',
                                        'committed_core','known_core_products','core_upper','words','refills',
                                        'rejected_words','performed_exact','telemetry','missing_work')}
        calls[name]=fields
        counters['calls']+=1
        if name!='G':
            c=item.get('construction',{})
            counters['constructed_entries']+=c.get('value_strings',0)
            counters['constructed_bytes']+=c.get('byte_payload') or 0
        for e in item.get('phases',[]):
            if e['phase']=='trajectory':
                for key,v in e['work'].items():
                    if type(v) is int:
                        counters['committed_'+key]+=v
                    elif type(v) is list:
                        counters['committed_'+key+'_low']+=v[0]
                        counters['committed_'+key+'_high']+=v[1]
        for key,v in (item.get('telemetry') or {}).items():
            if type(v) is int:
                counters['telemetry_'+key]+=v
        for key,v in item.get('offline_audit',{}).get('evidence',{}).items():
            if type(v) is int:
                counters[key]+=v
    phases=Counter()
    phase_cpu=Counter()
    for p in extra['phase_clocks']:
        phases[p['name']]+=p['wall_s']
        phase_cpu[p['name']]+=p['cpu_s']
    for key in ('prefix_bytes_logged','prefix_writes_logged'):
        counters[key]+=extra[key]
    counters['input_entries']=work['original']['entries']
    counters['input_bytes']=work['original']['model_bytes']
    operations=extra.get('measured_operations') or {}
    for key,op in operations.items():
        counters['meter_'+key.rsplit('.',1)[-1]]+=op['count']
        counters['meter_operand_bits']+=sum(op['bit_sums'][:4])
        counters['meter_result_bits']+=sum(op['bit_sums'][4:])
    for gate in extra.get('gate_work',[]):
        for key in ('pairs','comparisons','cross_products','sum_cross_bits','bisections','receipt_bytes'):
            counters['gate_'+key]+=gate[key]
        counters['gate_candidates']+=sum(gate['candidates'])
        counters['gate_unique']+=sum(gate['unique'])
    return dict(stats, calls=calls, counters=counters, online_gates=extra.get('gate_work'),
                coarse=extra.get('coarse'), source=work['original'], phase_s=phases, phase_cpu_s=phase_cpu,
                **{k:work[k] for k in ('core_products','known_core_products','core_upper','mpfr100_logs',
                                       'eigensolves','solve_dimension_cubes','gram_lanes','words','refills',
                                       'rejected_words','refill_bytes','updates','observations')})


def group(rows):
    totals={}
    for field in ('counters','file_bytes','phase_s','phase_cpu_s'):
        vals=Counter()
        for r in rows:
            vals.update(r.get(field) or {})
        totals[field]=vals
    for key in ('core_products','known_core_products','core_upper','mpfr100_logs','eigensolves',
                'solve_dimension_cubes','gram_lanes','words','refills','rejected_words','refill_bytes',
                'updates','observations','cold_s','cpu_s','monitor_cpu_s','audit_s','audit_cpu_s',
                'audit_monitor_cpu_s','peak_rss','audit_peak_rss','gap_s','audit_gap_s'):
        fn=max if key.endswith(('rss','gap_s')) else sum
        totals[key]=fn(r[key] for r in rows) if rows and all(r.get(key)!=None for r in rows) else None
    if totals['cold_s']!=None and totals['audit_s']!=None:
        totals['cold_plus_audit_s']=totals['cold_s']+totals['audit_s']
    totals['rows']=len(rows)
    totals['cost_records']=sum(int(r['cost_record']) for r in rows)
    totals['bounded_core_exact']=totals['known_core_products'] is not None and totals['known_core_products']==totals['core_upper']
    return totals


def main(root):
    rows=[one(p) for p in sorted((root/'slots').iterdir()) if (p/'start.json').is_file()]
    scopes={'launched':rows,'primary':[r for r in rows if r['model'] in (5,7)]}
    totals={key:{arm:group([r for r in sub if r['arm']==arm]) for arm in 'GFA'} for key,sub in scopes.items()}
    print(json.dumps(dict(spent=totals,rows=rows),indent=2,sort_keys=True,allow_nan=False))


if __name__=='__main__':
    sys.set_int_max_str_digits(100000)
    main(Path(sys.argv[1]))
