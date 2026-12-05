"""Independent references for the explicitly synthetic generator.

Small controls use the existing exact signed executor. Larger controls use an
exact integer sum of up to THREE ordinary causes, integrate the broad cause
without truncation, and bound the remaining binomial prior tail. This code does
not use the candidate's sparse summation, tail-pair or prefix-recovery formulas.
The generator equality check prevents applying the analytic reference elsewhere.
"""
from fractions import Fraction as F
from itertools import combinations
import json
from math import comb, prod
from pathlib import Path
import argparse

from pgm.model.uai import read_uai
from pgm.algorithms.block import signed_evidence as S
from .panel import model as generated


def reference(task):
    model, binding = read_uai(task['model'])
    R, strength = task['roots'], task['strength']
    expected = generated(R, strength)
    if any(model[k] != expected[k] for k in ('cards', 'factors', 'evidence')):
        raise ValueError('synthetic reference generator identity differs')
    if R == 8:
        p = S.recognize(model, task['queries'], binding, float('inf'))
        masses = S.execute(p, float('inf'), 1 << 30)
        rows = S.dyadic_rows(masses, task['queries'], exact=True)
        answers = [dict(variable=v, state=a, **{k:str(x) if k!='guarantee' else x for k,x in rows[i].items()})
                   for i,(v,a) in enumerate(task['queries'])]
        return dict(outcome='COMPLETE', answers=answers, binding=binding, reference='existing exact signed executor')
    # All coefficients are exact quarter multiples. Compute only evidence mass
    # in the hub=0 branch, using an integer common denominator for each degree.
    # Read physical chain inputs without using the candidate recognizer.
    theta = []
    offset = R
    for j in range(R):
        row = [int(model['factors'][offset+i]['values'][2] * 4) for i in range(R-1)]
        theta.append(row); offset += R
    p = F(strength, 64*R); n = R-1
    zlo = F(0); prior_retained = F(0)
    for k in range(4):
        denom = 4**(k+1); total = 0
        for subset in combinations(range(n), k):
            total += prod(denom-3*prod(theta[j][i] for i in subset) for j in range(R))
        prior_one = p**k*(1-p)**(n-k)
        zlo += prior_one * F(total, denom**R)
        prior_retained += comb(n, k)*prior_one
    tail = 1-prior_retained
    nohub_upper = zlo+tail
    hub_mass = F(1,16)
    beta = (1-hub_mass)*nohub_upper/(hub_mass+(1-hub_mass)*nohub_upper)
    answers = []
    for v, state in task['queries']:
        conditional = p if 0 < v < R else F(1)
        lo, hi = (1-beta)*conditional, conditional+beta*(1-conditional)
        if not state: lo,hi = 1-hi,1-lo
        answers.append(dict(variable=v,state=state,lo=str(lo),hi=str(hi),point=str((lo+hi)/2),guarantee='DETERMINISTIC'))
    return dict(outcome='COMPLETE',answers=answers,binding=binding,
                reference='independent hub integration and degree-three integer evidence sum with binomial remainder',
                reference_width=str(beta), nohub_retained_Z=str(zlo), nohub_prior_tail=str(tail))


def run(inventory, out):
    out.mkdir(parents=True, exist_ok=False)
    cache = {}
    for task in json.loads(inventory.read_text())['tasks']:
        # Full references cover the singleton coordinate too.
        if task['scope'] != 'all': continue
        r = reference(task); cache[task['model_name']] = r
        (out/(task['model_name']+'.json')).write_text(json.dumps(r)+'\n')
        print(json.dumps(dict(model=task['model_name'],reference=r['reference'],width=r.get('reference_width','0'))),flush=True)
    (out/'INDEX.json').write_text(json.dumps({k:str((out/(k+'.json')).resolve()) for k in cache},indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('inventory',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args();run(a.inventory,a.out)
