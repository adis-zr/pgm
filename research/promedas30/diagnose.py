"""Separate tail-bound looseness from genuinely omitted posterior mass."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
from math import prod

from pgm.model.uai import read_uai
from pgm.algorithms.block import signed_evidence as S
from .campaign import save


def run(a):
    tasks=json.loads((a.candidate/'FREEZE.json').read_text())['tasks'];rows=[]
    for i,t in enumerate(tasks):
        if t['panel']!='scope' or t['scope']!='all':continue
        output=a.candidate/f'{i:04d}'/'plain/result.json'
        if not output.exists():raise ValueError('candidate schedule not finished')
        d=json.loads(output.read_text());m,b=read_uai(t['model'])
        p=S.recognize(m,[],b,float('inf'));mass=S.execute(p,float('inf'),1<<30)
        exact=F(mass.Znum,mass.D);lo,hi=map(F,d['retained_Z'])
        if lo>exact:raise ValueError('retained mass exceeds total mass')
        missed_lo=max(F(0),1-hi/exact);missed_hi=max(F(0),1-lo/exact)
        # Some original cases also observe an independent root. The candidate
        # tail is conditional on those roots; restore their original mass.
        root_mass=prod((sum(p.priors[r]) for r in p.roots),start=F(1))
        cap=root_mass*F(d['tail_bound']);tight=cap/max(F(1,10**1000),exact-lo)
        kind=('CERTIFIED' if d['outcome']=='COMPLETE' else
              'RETAINED_REGION_TOO_SMALL' if missed_lo>2*F(t['epsilon']) else
              'TAIL_BOUND_TOO_LOOSE' if missed_hi<=2*F(t['epsilon']) else 'BORDERLINE')
        row=dict(model=t['model_name'],outcome=d['outcome'],cause=kind,
                 true_omitted_fraction_lower=float(missed_lo),true_omitted_fraction_upper=float(missed_hi),
                 proved_tail_over_actual_tail_lower=float(tight),exact_evidence_mass=str(exact),
                 exact_evidence_mass_float=float(exact),retained_mass_bounds=d['retained_Z'],tail_upper=d['tail_bound'])
        rows.append(row);print(json.dumps({k:v for k,v in row.items() if k not in ('exact_evidence_mass','retained_mass_bounds','tail_upper')}),flush=True)
    from collections import Counter
    save(a.out,dict(rows=rows,causes=dict(Counter(r['cause'] for r in rows)),
                   qualification='The one-percent test concerns this uniform omitted-mass enclosure; it is not a lower bound for query-specific inference.'))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('candidate',type=Path);p.add_argument('out',type=Path)
    run(p.parse_args())
