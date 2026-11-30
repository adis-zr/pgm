#!/usr/bin/env python3
"""Non-publishing fixed-work check for the shared bucket program.

The two immutable checkouts run in separate processes. Numerical projections
explicitly retain arrays, exponents, arithmetic bounds, output ordering, normalizer
and certificate accumulators. Plan metadata is checked separately, never hashed
as numerical state. Instrumentation counts existing calls without changing them.
"""
from __future__ import annotations
import argparse
from contextlib import contextmanager
from fractions import Fraction as F
import hashlib
import inspect
import itertools
import json
import math
from pathlib import Path
import sys
import time
from types import SimpleNamespace

import numpy as np

if __package__:
    from . import fixed_work_regression7 as fixed
else:
    import fixed_work_regression7 as fixed

SCHEMA = 'pgm-computation-plan11-mechanism/1'
CASES = ('branch_single', 'branch_all', 'branch_empty', 'branch_zero', 'chain_single')
CERT_FIELDS = fixed.CERTIFICATE_FIELDS


def independent_program(scopes, cards, order, targets):
    """Small reference tape from ordinary sets/lists; no production compiler."""
    scopes = [tuple(s) for s in scopes]
    source_count = len(scopes)
    live = list(range(source_count)); steps = []
    for v in order:
        members = [i for i in live if v in scopes[i]]
        if not members:
            continue
        union = tuple(sorted(set().union(*(set(scopes[i]) for i in members))))
        output = len(scopes); outscope = tuple(u for u in union if u != v)
        steps.append(dict(var=v, inputs=members, output=output, union=union,
                          output_scope=outscope, volume=math.prod(cards[u] for u in union),
                          output_volume=math.prod(cards[u] for u in outscope)))
        live = [i for i in live if i not in members] + [output]
        scopes.append(outscope)
    consumers = {i:j for j,st in enumerate(steps) for i in st['inputs'] if i >= source_count}
    requested = {j for j,st in enumerate(steps) if targets is None or st['var'] in targets}
    needed = set(requested); stack = list(requested)
    while stack:
        consumer = consumers.get(steps[stack.pop()]['output'])
        if consumer is not None and consumer not in needed:
            needed.add(consumer); stack.append(consumer)
    mids = {steps[j]['output'] for j in needed}
    roots = [i for i in live if i in mids]
    return dict(source_count=source_count, steps=steps, roots=live, requested=sorted(requested), needed=sorted(needed),
                needed_messages=sorted(mids), required_roots=roots,
                forward_steps=len(steps), reverse_steps=len(needed), root_seeds=len(roots),
                child_adjoints=sum(i in mids for j in needed for i in steps[j]['inputs']),
                numerators=len(requested), forward_bag_volume=sum(st['volume'] for st in steps),
                reverse_bag_volume=sum(steps[j]['volume'] for j in needed))


def fixture(case):
    if case not in CASES:
        raise ValueError('unknown frozen fixture')
    if case.startswith('branch_'):
        cards = [2,3,2,2,3,2]; boundary = (5,); order = [0,1,2,3,4]
        scopes = [(0,1),(1,5),(2,3),(3,5),(4,5),()]
        targets = None if case == 'branch_all' else set() if case == 'branch_empty' else {0}
    else:
        cards = [2,3,2,2]; boundary=(3,); order=[0,1,2]
        scopes = [(0,1),(1,2),(2,3),()]; targets={0}
    factors=[]
    for i,scope in enumerate(scopes):
        n=math.prod(cards[u] for u in scope)
        values=[1+(j*3+i*2)%11 for j in range(n)]
        if case == 'branch_zero' and scope == (2,3): values=[0]*n
        factors.append(dict(scope=scope,values=values))
    return dict(cards=cards,boundary=boundary,order=order,targets=targets,factors=factors)


def exact_reference(spec):
    """Exhaustive rational conditional tables and boundary-weighted numerators."""
    cards=spec['cards']; order=spec['order']; boundary=spec['boundary']
    targets=[v for v in order if spec['targets'] is None or v in spec['targets']]
    roots={}; nums={}
    for bstate in itertools.product(*(range(cards[v]) for v in boundary)):
        root=F(0); n={(v,a):F(0) for v in targets for a in range(cards[v])}
        for interior in itertools.product(*(range(cards[v]) for v in order)):
            state=dict(zip(order,interior)); state.update(zip(boundary,bstate)); weight=F(1)
            for f in spec['factors']:
                idx=0
                for v in f['scope']: idx=idx*cards[v]+state[v]
                weight*=f['values'][idx]
            root+=weight
            for v in targets:n[v,state[v]]+=weight
        roots[bstate]=root; nums[bstate]=n
    return roots,nums


def numerical_record(value):
    """Same typed numeric projection, including empty requested-output arrays."""
    if isinstance(value,np.ndarray):
        if value.dtype.hasobject:raise TypeError('object arrays cannot identify binary arithmetic')
        a=np.ascontiguousarray(value)
        return {'array':dict(dtype=value.dtype.str,shape=list(value.shape),
            sha256=hashlib.sha256(a.tobytes(order='C')).hexdigest())}
    if isinstance(value,dict):
        entries=[(numerical_record(k),numerical_record(v)) for k,v in value.items()]
        entries.sort(key=lambda item:json.dumps(item[0],sort_keys=True))
        return {'mapping':entries}
    if isinstance(value,(list,tuple)):return {'sequence':[numerical_record(x) for x in value]}
    if isinstance(value,(set,frozenset)):
        entries=[numerical_record(x) for x in value];entries.sort(key=lambda x:json.dumps(x,sort_keys=True))
        return {'set':entries}
    return fixed.canonical(value)


@contextmanager
def counters(ig):
    count=dict(shared_forward=0,shared_backward=0,shared_root=0,shared_rescale=0,
               exact_forward=0,exact_rescale=0)
    check,rescale,ftelim,exactscale=ig.SharedBlock._check_range,ig.SharedBlock._rescale,ig.ft_eliminate,ig._rescale
    def counted_check(ranges,where):
        key='shared_'+where
        if key in count:count[key]+=1
        return check(ranges,where)
    def counted_rescale(*a,**k):count['shared_rescale']+=1;return rescale(*a,**k)
    def counted_elim(*a,**k):count['exact_forward']+=1;return ftelim(*a,**k)
    def counted_exactscale(*a,**k):count['exact_rescale']+=1;return exactscale(*a,**k)
    ig.SharedBlock._check_range=staticmethod(counted_check)
    ig.SharedBlock._rescale=staticmethod(counted_rescale)
    ig.ft_eliminate=counted_elim;ig._rescale=counted_exactscale
    try:yield count
    finally:
        ig.SharedBlock._check_range=staticmethod(check);ig.SharedBlock._rescale=staticmethod(rescale)
        ig.ft_eliminate=ftelim;ig._rescale=exactscale


def check_truth_shared(spec, outputs, bound):
    roots,nums=exact_reference(spec); failures=[]
    columns=[(v,a) for v in spec['order'] if spec['targets'] is None or v in spec['targets'] for a in range(spec['cards'][v])]
    for states,values,root,exponent in outputs:
        for j,state in enumerate(states):
            key=tuple(map(int,state)); truth=roots[key]
            estimate=F(float(root[j]))*F(2)**int(exponent[j])
            if not estimate*(1-bound)<=truth<=estimate*(1+bound):failures.append('root enclosure')
            for k,col in enumerate(columns):
                exact=nums[key][col]/truth if truth else F(0)
                if abs(F(float(values[j,k]))-exact)>bound:failures.append('response enclosure')
    return sorted(set(failures))


def run_case(case,mode,seed):
    from pgm.algorithms.block import integrated as ig
    spec=fixture(case); cards=spec['cards']; targets=spec['targets']
    fts=[ig.FT(tuple(f['scope']),np.array(f['values'],dtype=float).reshape(tuple(cards[v] for v in f['scope'])),0,F(0)) for f in spec['factors']]
    program_ref=independent_program([tuple(v for v in f['scope'] if v not in spec['boundary']) if mode=='shared' else f['scope'] for f in spec['factors']],cards,spec['order'],targets)
    record=dict(case=case,mode=mode,seed=seed,fixture=numerical_record(spec),reference_program=program_ref,
                diagnostic_only=True,published=0)
    with counters(ig) as counts:
        if mode=='shared':
            block=ig.SharedBlock(SimpleNamespace(scope=spec['boundary']),fts,spec['order'],cards,{v:i for i,v in enumerate(spec['boundary'])},target_variables=targets)
            rng=np.random.default_rng(seed); outputs=[]; snapshots=[]
            cert=ig.Certificate(len(block.cols),1e-6,max(float(block.rho_f),2**-52),.005,'targeted')
            zcert=ig.ZCertificate(1e-6)
            for size in (7,13,29):
                states=np.column_stack([rng.integers(cards[v],size=size,dtype=np.int64) for v in spec['boundary']])
                values,root,exponent=block.responses(states)
                outputs.append((states.copy(),values.copy(),root.copy(),exponent.copy()))
                # Fixed diagnostic weights. They test identical arithmetic only;
                # no confidence sequence from this synthetic stream is published.
                weights=rng.random(size).astype(np.float64)*.75
                cert.update_batch(weights,values);zcert.update_batch(weights)
                snapshots.append(numerical_record(dict(states=states,responses=values,root=root,exponent=exponent,
                    weights=weights,rng_state=rng.bit_generator.state,
                    certificate={key:getattr(cert,key) for key in CERT_FIELDS},sets=cert.sets(),
                    zcertificate=vars(zcert),zinterval=zcert.interval())))
            record['numerical']=dict(cols=block.cols,rho_f=str(block.rho_f),tol=float(block.tol).hex(),
                bytes_per_sample=block.bytes_per_sample,fixed_workspace_bytes=block.fixed_workspace_bytes,snapshots=snapshots)
            record['truth_faults']=check_truth_shared(spec,outputs,block.rho_f)
            record['computation_plan']=getattr(block,'computation_plan',None)
            record['execution_counts']=getattr(block,'execution_counts',None)
            record['program_tape']=block.program.record(include_tape=True) if getattr(block,'program',None) is not None else None
            record['calls']=3;record['rows']=49
        elif mode=='exact':
            boundary=spec['boundary']; Db=ig.FT(boundary,np.array([2,3],dtype=float),0,F(0))
            kwargs={}; sink={}
            if 'plan_record' in inspect.signature(ig.block_numerators_exact).parameters:kwargs['plan_record']=sink
            nums=ig.block_numerators_exact(fts,spec['order'],Db,cards,math.inf,targets,**kwargs)
            record['numerical']={str(v):dict(scope=list(ft.scope),M=fixed.array_record(ft.M,values=True),e=ft.e,rho=str(ft.rho)) for v,ft in nums.items()}
            roots,reference=exact_reference(spec);fail=[]
            for v,ft in nums.items():
                for a in range(cards[v]):
                    truth=sum((b[0]+2)*n[v,a] for b,n in reference.items())
                    estimate=F(float(ft.M[a]))*F(2)**ft.e
                    if not estimate*(1-ft.rho)<=truth<=estimate*(1+ft.rho):fail.append('numerator enclosure')
            record['truth_faults']=sorted(set(fail));record['computation_plan']=sink or None
            record['calls']=1;record['rows']=None
        else:raise ValueError('mode')
    record['instrumented_counts']=counts
    record['numerical_sha256']=fixed.digest(record['numerical'])
    return record


def plan_faults(record):
    """Independently check executed candidate counts against the frozen fixture."""
    faults=[]; plan=record.get('computation_plan'); ref=record['reference_program']
    if not isinstance(plan,dict) or plan.get('status')!='READY':return ['compiled program unavailable']
    for flag in ('full_forward_retained','global_mass_retained','normalization_retained'):
        if plan.get(flag) is not True:faults.append(flag)
    if plan.get('schema')!='pgm.bucket-program/1':faults.append('schema')
    if plan.get('construction_count')!=1:faults.append('construction count')
    if type(plan.get('metadata_bytes')) is not int or plan['metadata_bytes']<=0:faults.append('metadata charge')
    fingerprint=plan.get('fingerprint')
    if not isinstance(fingerprint,str) or len(fingerprint)!=64 or any(c not in '0123456789abcdef' for c in fingerprint):faults.append('fingerprint')
    expected=dict(forward_buckets=ref['forward_steps'],reverse_buckets=ref['reverse_steps'],
        full_reverse_buckets=ref['forward_steps'],forward_bag_volume=ref['forward_bag_volume'],
        full_reverse_bag_volume=ref['forward_bag_volume'],reverse_bag_volume=ref['reverse_bag_volume'],
        forward_message_entries=sum(st['output_volume'] for st in ref['steps']),
        requested_numerators=ref['numerators'],root_count=len(ref['roots']),required_root_count=ref['root_seeds'],
        message_adjoint_count=ref['child_adjoints'],
        numerator_bag_volume=sum(ref['steps'][i]['volume'] for i in ref['requested']))
    for key,value in expected.items():
        if plan.get('work_counts',{}).get(key)!=value:faults.append('work.'+key)
    for key,value in dict(source_count=ref['source_count'],step_count=ref['forward_steps'],root_count=len(ref['roots'])).items():
        if plan.get(key)!=value:faults.append(key)
    calls=record['calls']; counts=plan.get('execution_counts',{})
    expected_counts=dict(calls=calls,rows=record['rows'] if record['mode']=='shared' else 1,
        forward_steps=ref['forward_steps']*calls,reverse_steps=ref['reverse_steps']*calls,
        root_seeds=ref['root_seeds']*calls,child_adjoints=ref['child_adjoints']*calls,
        numerators=ref['numerators']*calls,symbolic_rebuilds=0)
    for key,value in expected_counts.items():
        if counts.get(key)!=value:faults.append('executed.'+key)
    if record['mode']=='exact' and counts.get('completed') is not True:faults.append('not completed')
    tape=record.get('program_tape')
    if record['mode']=='shared':
        if not isinstance(tape,dict):faults.append('missing tape')
        else:
            for key,expected_value in dict(roots=ref['roots'],needed_steps=ref['needed'],
                    needed_message_ids=ref['needed_messages'],requested_steps=ref['requested'],
                    required_roots=sorted(ref['required_roots'])).items():
                if tape.get(key)!=expected_value:faults.append('tape.'+key)
            projected=[dict(var=s['var'],inputs=s['input_ids'],output=s['output_id'],union=s['union'],
                           output_scope=s['output_scope'],volume=s['volume'],output_volume=s['output_volume']) for s in tape.get('steps',[])]
            # JSON serializes the independent tuple scopes to lists.
            if json.loads(json.dumps(projected))!=json.loads(json.dumps(ref['steps'])):faults.append('tape.steps')
    return faults


def compare(left,right):
    reasons=[]
    for key in ('schema','case','mode','seed','fixture','reference_program'):
        if left.get(key)!=right.get(key):reasons.append(key)
    for key in ('python','numpy','machine','byteorder','thread_environment','native_modules','mapped_numerical_libraries'):
        if left.get('runtime',{}).get(key)!=right.get('runtime',{}).get(key):reasons.append('runtime.'+key)
    if left.get('truth_faults') or right.get('truth_faults'):reasons.append('independent truth')
    if reasons:return dict(status='INCOMPARABLE',reasons=reasons,diagnostic_only=True)
    for arm,record in (('baseline',left),('candidate',right)):
        if record.get('numerical_sha256')!=fixed.digest(record.get('numerical')):reasons.append(arm+' numerical digest')
    plan_issues=plan_faults(right)
    if reasons or plan_issues:return dict(status='INVALID',reasons=reasons,plan_faults=plan_issues,diagnostic_only=True)
    same=left.get('numerical')==right.get('numerical')
    if not same:return dict(status='DIFFERENT',reasons=['retained numerical arithmetic'],diagnostic_only=True)
    b,c=left['instrumented_counts'],right['instrumented_counts'];ref=right['reference_program']
    if left['mode']=='shared':
        gate=c['shared_forward']==b['shared_forward']==ref['forward_steps']*3 and c['shared_backward']==ref['reverse_steps']*3 and b['shared_backward']==ref['forward_steps']*3
        saving=c['shared_backward']<b['shared_backward'] or c['shared_rescale']<b['shared_rescale']
    else:
        gate=c['exact_forward']==b['exact_forward']==ref['forward_steps']
        saving=c['exact_rescale']<b['exact_rescale']
    return dict(status='IDENTICAL',counter_gate='PASS' if gate else 'FAIL',actual_work_reduced=bool(saving),
                baseline_counts=b,candidate_counts=c,diagnostic_only=True,performance_claim=False)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('cell','compare'))
    parser.add_argument('--source-root',type=Path);parser.add_argument('--case',choices=CASES)
    parser.add_argument('--mode',choices=('shared','exact'));parser.add_argument('--seed',type=int,default=17)
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--left',type=Path);parser.add_argument('--right',type=Path)
    args=parser.parse_args(argv);start=time.monotonic()
    if args.action=='compare':
        if not args.left or not args.right:parser.error('compare needs --left and --right')
        result=compare(json.loads(args.left.read_text()),json.loads(args.right.read_text()))
    else:
        if args.source_root is None or args.case is None or args.mode is None:parser.error('cell needs source-root,case,mode')
        identity=fixed.source_identity(args.source_root)
        result=run_case(args.case,args.mode,args.seed)
        result.update(schema=SCHEMA,source=identity,runtime=fixed.runtime_identity(),harness_sha256=fixed.file_sha(__file__))
    result['instrumented_wall_s']=time.monotonic()-start
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    return 0 if not result.get('truth_faults') and result.get('status') not in ('DIFFERENT','INCOMPARABLE','INVALID') and result.get('counter_gate')!='FAIL' else 2

if __name__=='__main__':raise SystemExit(main())
