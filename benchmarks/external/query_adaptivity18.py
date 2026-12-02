"""Paid query compilation, recovery planning, execution and publication.

Synthetic mechanism experiment; inputs are already in memory. It does not
include process startup or file parsing. Public CLI costs are measured by the
separate external campaign. The oracle enumerates independent three-variable
components, never production plans. No timing threshold selects an outcome.
"""
from fractions import Fraction as F
from itertools import product
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess
import time
from types import SimpleNamespace

import numpy as np

from pgm.algorithms.block import integrated as I
from pgm.planning.problem import QueryProblem
from .computation_plan11_mechanism import independent_program


def fixture(branches, zero=False):
    cards = [2] + [c for _ in range(branches) for c in (2, 3, 2)]
    factors = []
    for b in range(branches):
        u, v, w = range(1+3*b, 4+3*b)
        for j, scope in enumerate(((u,v), (v,w), (u,w), (0,u))):
            values = [1+(i*3+b+j)%7 for i in range(math.prod(cards[x] for x in scope))]
            if j == 0: values[b % len(values)] = 0
            if zero and b == 0 and j == 1: values = [0]*len(values)
            factors.append(dict(scope=scope, values=values))
    return dict(cards=cards, factors=factors, evidence={})


def oracle(model):
    cards = model['cards']; roots = []; numerators = []
    for boundary in (0, 1):
        masses = []; local = {}
        for b in range((len(cards)-1)//3):
            variables = tuple(range(1+3*b, 4+3*b)); z = 0
            nums = {(v,a): 0 for v in variables for a in range(cards[v])}
            for states in product(*(range(cards[v]) for v in variables)):
                state = dict(zip(variables, states)); state[0] = boundary; weight = 1
                for factor in model['factors'][4*b:4*b+4]:
                    ix = 0
                    for v in factor['scope']: ix = ix*cards[v]+state[v]
                    weight *= factor['values'][ix]
                z += weight
                for v in variables: nums[v,state[v]] += weight
            masses.append(z); local[b] = nums
        root = math.prod(masses); roots.append(root)
        numerators.append({key: value*math.prod(masses[:b]+masses[b+1:])
                           for b, nums in local.items() for key, value in nums.items()})
    z = sum(roots)
    return roots, {} if not z else {key: F(sum(n[key] for n in numerators), z) for key in numerators[0]}


def run(model, targets):
    start = time.perf_counter(); cards = model['cards']; order = list(range(1,len(cards)))
    binding = dict(model_sha256=hashlib.sha256(json.dumps(model,sort_keys=True).encode()).hexdigest(),
                   evidence_sha256=hashlib.sha256(b'0').hexdigest())
    request = SimpleNamespace(queries=[(v,a) for v in targets for a in range(cards[v])],
                              epsilon=F(1,200), delta=F(0), mode='deterministic', seed=18)
    problem = QueryProblem.from_metadata(dict(cards=cards, scopes=[f['scope'] for f in model['factors']],
        evidence={}, binding=binding), request, deadline=math.inf, memory_bytes=256<<20)
    factors = [I.FT(tuple(f['scope']),np.array(f['values'],dtype=float).reshape(tuple(cards[v] for v in f['scope'])),
                    0,F(0),facs={i}) for i,f in enumerate(model['factors'])]
    block = I.SharedBlock(SimpleNamespace(scope=(0,)), factors, order, cards, {0:0},
                          target_variables=problem.query_variables)
    planned = time.perf_counter()
    responses, mantissas, exponents = block.responses(np.array([[0],[1]],dtype=np.int64))
    executed = time.perf_counter(); rho = block.rho_f
    roots = [F(float(m))*F(2)**int(e) for m,e in zip(mantissas,exponents)]
    lower = [x*(1-rho) for x in roots]; upper = [x*(1+rho) for x in roots]
    zl, zu = sum(lower), sum(upper); answers = {}
    if zl > 0:
        for j,key in enumerate(block.cols):
            lo = sum(lower[b]*max(F(0),F(float(responses[b,j]))-rho) for b in (0,1))/zu
            hi = min(F(1),sum(upper[b]*min(F(1),F(float(responses[b,j]))+rho) for b in (0,1))/zl)
            answers[key] = (lo,hi)
    published = json.dumps(dict(status='COMPLETE' if zl>0 else 'ZERO_MASS',
        answers=[dict(variable=v,state=a,interval=list(map(str,interval))) for (v,a),interval in answers.items()]))
    end = time.perf_counter()
    return dict(planning_s=planned-start, execution_s=executed-planned, publication_s=end-executed,
        total_s=end-start, plan=block.computation_plan, counts=block.last_execution_counts,
        output_sha256=hashlib.sha256(published.encode()).hexdigest()), roots, rho, answers


def main():
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,required=True); a=p.parse_args()
    a.out.mkdir(exist_ok=False)
    commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    if subprocess.check_output(['git','status','--porcelain'],text=True).strip(): raise RuntimeError('dirty source')
    protocol=dict(schema='pgm.query-adaptivity18/1',commit=commit,branches=[4,16],repetitions=15,
        sizes=['all','quarter','single'],order='rotate all/quarter/single by replicate; no warmup exclusions',
        timing_scope='in-memory input through query compilation, planning, execution and serialized publication',
        excluded='interpreter startup, imports, model generation, independent oracle; measured separately in public CLI campaign')
    (a.out/'FREEZE.json').write_text(json.dumps(protocol,indent=2)+'\n')
    rows=[]; faults=[]
    for branches in protocol['branches']:
        model=fixture(branches); expected_roots, truth=oracle(model); order=list(range(1,len(model['cards'])))
        choices=dict(all=order,quarter=order[:len(order)//4],single=order[-1:])
        for rep in range(protocol['repetitions']):
            sizes=protocol['sizes'][rep%3:]+protocol['sizes'][:rep%3]
            for size in sizes:
                targets=choices[size]; row,roots,rho,answers=run(model,targets)
                row.update(branches=branches,size=size,replicate=rep)
                ref=independent_program([tuple(v for v in f['scope'] if v!=0) for f in model['factors']],
                                        model['cards'],order,set(targets))
                work=row['plan']['work_counts']
                if work['forward_buckets']!=3*branches or work['reverse_buckets']!=ref['reverse_steps']:
                    faults.append(['work',branches,size,rep])
                if (not row['counts']['completed'] or row['counts']['forward_steps'] != ref['forward_steps']
                        or row['counts']['reverse_steps'] != ref['reverse_steps']
                        or row['counts']['numerators'] != ref['numerators'] or row['counts']['symbolic_rebuilds'] != 0):
                    faults.append(['execution',branches,size,rep])
                if not all(roots[b]*(1-rho)<=expected_roots[b]<=roots[b]*(1+rho) for b in (0,1)):
                    faults.append(['global mass',branches,size,rep])
                if set(answers)!={(v,a) for v in targets for a in range(model['cards'][v])}:
                    faults.append(['inventory',branches,size,rep])
                if not all(lo<=truth[key]<=hi for key,(lo,hi) in answers.items()): faults.append(['containment',branches,size,rep])
                rows.append(row)
        zero=fixture(branches,True); row,roots,rho,answers=run(zero,order[-1:])
        if answers or any(roots): faults.append(['omitted component zero mass',branches])
    (a.out/'ROWS.json').write_text(json.dumps(rows,indent=2)+'\n')
    summary=[]
    for branches in protocol['branches']:
        for size in protocol['sizes']:
            subset=[r for r in rows if r['branches']==branches and r['size']==size]
            summary.append(dict(branches=branches,size=size,**{k:statistics.median(r[k] for r in subset)
                for k in ('total_s','planning_s','execution_s','publication_s')},
                work=subset[0]['plan']['work_counts'],counts=subset[0]['counts']))
    result=dict(protocol=protocol,summary=summary,faults=faults,zero_mass_controls=2,passed=not faults)
    (a.out/'SUMMARY.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
    if faults: raise SystemExit(1)


if __name__=='__main__': main()
