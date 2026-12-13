"""Offline description only. No role in gates or scoring."""
from collections import Counter, defaultdict
from fractions import Fraction as Q
from pathlib import Path
import csv, json, sys
sys.set_int_max_str_digits(100000)
csv.field_size_limit(10**7)
e=Path(sys.argv[1])
def read(p):
    return json.loads((e/p).read_bytes())
def summarize(it):
    x=list(it)
    return [min(x),max(x)] if x else None
cost=read("recount.json")
inv=read("inputs/invariants.json")
report=dict(scope="Post-seal description. Operational totals and gates only for verified slots 00-35. Input ranges for all eight models.",absorbed=summarize(float(Q(z)) for m in inv.values() for z in m["guards"]["absorbed_unary_ranges"]),
            ranges=summarize(float(Q(m["guards"]["range_max_including_absorbed"])) for m in inv.values()))
slots=[r for r in csv.DictReader((e/"tables/ledger.csv").open()) if r["complete"]=="True"]
alls=[]
for s in slots:
    a=read("slots/"+s["slot"]+"/audit.json")
    k=read("slots/"+s["slot"]+"/cost.json")
    alls.append((s,a,k))
counter=Counter()
margins=defaultdict(list)
obs=defaultdict(Counter)
gated=defaultdict(list)
for s,a,k in alls:
    for f in a.get('fields',[]):
        stats=f.get("field_stats") or {}
        counter.update({nm:z for nm,z in stats.items() if nm.startswith('audit_') and type(z)==int})
        counter['gram_checked']+=int(bool(stats.get('gram_checked')))
        counter['mismatched_coefficient_digest']+=int(stats.get('coefficient_mpfr192_sha256')!=stats.get('coefficient_sha256'))
    for sub in k['subcalls']:
        name=sub['name']+'-'+str(sub['n'])
        if sub.get('margin') is not None:
            margins[name].append(float(Q(sub['margin'])))
        obs[s['arm']+'-'+name][str(sub.get('observations'))]+=1
    for g in a.get('gates',[]):
        gated[s['arm']+s['target']+str(g['level'])].append(g)
report.update(checks=counter,margins={n:summarize(v) for n,v in margins.items()}, observations=obs)
report['gate_summary']={n:dict(observed=len(v),passes=sum(g['ok'] for g in v),
    radius=summarize(float(Q(g['radius'])) for g in v),
    impact_max=summarize(max(float(Q(x)) for x in g['impact']) for g in v))
    for n,v in gated.items()}
report['gate_work']={}
for lev in range(3):
    gates=[g for row in cost['rows'] for g in row.get('online_gates') or [] if g['level']==lev]
    report['gate_work'][lev]=dict(count=len(gates),vertices=[summarize(g['unique'][i] for g in gates) for i in [0,1]],
        pairs=summarize(g['pairs'] for g in gates),peak_cross_bits=summarize(g['peak_cross_bits'] for g in gates),
        products=sum(g['cross_products'] for g in gates),sum_bits=sum(g['sum_cross_bits'] for g in gates))
report['coarse']={}
for nn in [31,95]:
    c=[q['coarse'] for q in cost['rows'] if (q.get('coarse') or {}).get('incident_pairs')==nn]
    report['coarse'][nn]=dict(count=len(c),raw_peak=[summarize(q['peak_raw_product_bits'][i] for q in c) for i in [0,1]],
        end=[summarize(b[i] for q in c for b in q['numerator_denominator_bits_end']) for i in [0,1]],
        cells=summarize(sum(q['schoolbook_bit_cells']) for q in c),sum_cells=sum(sum(q['schoolbook_bit_cells']) for q in c))
report['all']={}
for arm in 'AFG':
    rr=[r for r in slots if r['arm']==arm]
    report['all'][arm]={'grade':Counter(r['grade'] for r in rr),'producer':Counter(r['producer'] for r in rr),
       'verified':sum(r['complete']=='True' for r in rr),'hwm':max(int(r['hwm_bytes']) for r in rr),
       'max_cold':max(float(r['cold_s']) for r in rr),'max_audit':max(float(r['audit_s']) for r in rr),
       'bytes':sum(int(r['slot_bytes']) for r in rr)}
    for t in 'XY':
        tt=[r for r in rr if r['target']==t]
        report['all'][arm][t]=dict(ideal_floor=summarize(float(r['ideal0_floor_decimal']) for r in tt if r['ideal0_floor_decimal']),
                    wide=sum(r['ideal0_necessarily_wide']=='True' for r in tt),
                    paid=sum(int(r['known_core_products']) for r in tt),primary=sum(int(r['known_core_products']) for r in tt if r['i'] in ('5','7')))
print(json.dumps(report,sort_keys=True,indent=2))
