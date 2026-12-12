"""Post-seal descriptive cross-check. Makes no change to the frozen score."""
from collections import Counter
import json,sys
from pathlib import Path
from fractions import Fraction as F

def load(path): return json.loads(path.read_bytes())
def need(x):
    if not x: raise ValueError('cross-check failed')

def receipt(d):
    a=load(d/'answer.json')
    work=load(d/'cost.json')
    audit=load(d/'audit.json')
    measures={}
    for item in work['subcalls']:
        k=item['name']
        if k=='G':
            rec,=[b['mechanism']['joint_field'] for b in a['public']['attempts']
                  if (b.get('mechanism') or {}).get('joint_field')]
        else: rec=a['calls'][k]['result']['mechanism']['joint_field']
        n=len(rec['free'])
        t=len(rec['sites'])
        words=rec['random_uint64_consumed']
        paid=words
        B,U,M=rec['B'],rec['burn'],rec.get('observations',0)
        rate=36*n*n+16*n*t
        margin=F(rec['margin_m'])
        import math
        need(U==math.ceil((F(347,1000)*B+rec['burn_exponent'])*n/margin))
        need(rate==item['per_snapshot_core'])
        note=None
        if rec.get('reason')=='ambiguous_field_transition' and 2048%n==0 and rec['burn_completed']==U:
            # One word per step, including the failed step whose weights
            # were already computed. Each full post-burn stride calls observe.
            updates=words-1
            m,partial=divmod(updates-U,8*n)
            need(M<=m<M+128)
            note=dict(acknowledged=M,additional=m-M,partial_steps=partial,
                      failed_steps_priced=1,frozen_range=[item['core_lower'],item['core_upper']])
            M=m
        elif item['updates'] is not None and item['observations'] is not None:
            updates=rec.get('burn_completed',0)+8*n*M
            paid=updates
            need(updates==item['updates'])
        else:
            measures[k]=dict(complete_accounting=False,lower=item['core_lower'],upper=item['core_upper'])
            continue
        core=4*n*paid+4*n*(n+4*t)*M
        need(item['core_lower']<=core<=item['core_upper'])
        need(words>=paid and (2048%n!=0 or words==paid))
        refills=(words+8191)//8192
        need(item['refills']==refills)
        measures[k]=dict(complete_accounting=True,n=n,targets=t,core=core,words=words,refills=refills,
            rejected=words-paid,observations=M,updates=updates,priced_weight_calls=paid+n*M,
            divisions=4*n*M+8*t*M,partial=note)
    return dict(slot=d.name,arm=a['arm'],checked=audit['complete'],calls=measures)

def main(root):
    rows=[receipt(p) for p in sorted((root/'slots').iterdir()) if (p/'answer.json').exists()]
    sums={}
    for arm in 'GFA':
        x=[c for r in rows if r['arm']==arm for c in r['calls'].values()]
        if all(c['complete_accounting'] for c in x):
            sums[arm]={key:sum(c[key] for c in x) for key in
                       ('core','words','updates','observations','refills','divisions','rejected')}
    print(json.dumps(dict(spent=sums,rows=rows),indent=2,sort_keys=True))

if __name__=='__main__':main(Path(sys.argv[1]))
