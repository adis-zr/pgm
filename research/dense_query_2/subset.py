"""Post-seal descriptive subset calculations only. No replacement scores."""
import csv,json,sys
from pathlib import Path
from fractions import Fraction
from collections import Counter
csv.field_size_limit(10**7)
e=Path(sys.argv[1])
def rows(name):
    with (e/'tables'/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))
ledger=rows('ledger')
looks=rows('looks')
assert len(ledger)==48 and all((r['complete']=='True')==(i<36) for i,r in enumerate(ledger))
assert ledger[36]['classification']=='audit failure' and all(r['classification']=='unlaunched' for r in ledger[37:])
def group(rr):
    out={}
    for a in 'AFG':
        d=[r for r in rr if r['arm']==a]
        totals={k:sum(float(r[k]) for r in d) for k in ('cold_s','cpu_s','monitor_cpu_s','audit_s','audit_cpu_s','audit_monitor_cpu_s','cold_plus_audit_s','total_cpu_with_monitors_s')}
        totals.update({k:sum(int(r[k]) for r in d) for k in ('receipt_bytes','audit_bytes','slot_bytes','core_products','words','refills','rejected_words','updates','observations','mpfr100_logs','gram_lanes','eigensolves','solve_dimension_cubes')})
        totals.update({k:max(float(r[k]) for r in d) for k in ('peak_rss','audit_peak_rss','gap_s','audit_gap_s')})
        out[a]=totals
    return out
def subset(model_indices):
    rr=[r for r in ledger if int(r['i']) in model_indices and r['complete']=='True']
    fixed=[r for r in rows('fixed') if int(r['i']) in model_indices and r['complete']=='True']
    passing={}
    for f in fixed:
        d={int(r['count']):int(r['original_prefix_products']) for r in looks if r['slot']==f['slot'] and
           r['name']=='R' and r['replayed']=='True' and r['positive_numerator']=='True' and
           Fraction(r['original_radius'])<=Fraction(1,200)}
        assert sorted(d)==json.loads(f['F_passing_counts'])
        passing[f['slot']]=d
    common=set.intersection(*(set(x) for x in passing.values()))
    cost=sum(x[min(common)] for x in passing.values())
    return dict(first_common_observed=min(common),paid_at_first_common=cost,slots=list(passing),
                paid=group(rr),by_target={t:group([r for r in rr if r['target']==t]) for t in 'XY'},
                prices={k:sum(int(f[k]) for f in fixed) for k in ('A_paid','F_paid','F_left','F_R_burn','F_first_level_price','F_first_prefix_price')})
out=dict(scope='Descriptive after sealing. No four-question primary count or price.',
         pairs_0_through_5=subset(range(6)),block_5=subset([5]),small=subset(range(4)),large_observed=subset([4,5]),
         looks={a:dict(Counter(r['replayed'] for r in looks if r['arm']==a)) for a in 'AFG'})
print(json.dumps(out,indent=2,sort_keys=True))
