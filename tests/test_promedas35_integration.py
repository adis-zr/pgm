"""Public-plan binding, independent truth and resource/continuation boundaries."""
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
import json
from pathlib import Path
import time
from types import SimpleNamespace

import pytest

from pgm import InferenceRequest, infer
from pgm.algorithms.promedas import rare_causes as C, plan as P
from pgm.algorithms.promedas.execute import execute
from pgm.backends import worker
from pgm.backends.base import AdapterContext
from pgm.backends.promedas import run
from pgm.model.uai import load_bound
from pgm.planning.problem import QueryProblem
from pgm.planning.execution import PlannedAttempt
from pgm.planning.promedas import consume, source_charge
from pgm.validation.publication import AdapterRefused
from test_promedas30_rare_causes import fixture, oracle
from benchmarks.work.derive_panel import write


def prepared(tmp_path, queries=None, model=None):
    path = tmp_path/'input.uai'
    write(path, fixture() if model is None else model)
    bound = load_bound(path)
    problem = QueryProblem.from_bound(bound, queries=queries, epsilon=F(1,200),
        request_delta=F(0), mode='deterministic', seed=1, memory_bytes=512<<20,
        deadline=time.monotonic()+30)
    family = C.recognize(bound.model)
    plan = P.compile(family, problem.requested_coordinates, memory_bytes=128<<20)
    instruction = dict(schema='pgm.promedas-instructions/1', problem=problem.fingerprint,
        binding=bound.binding, plan=plan.record(), parent_reserved_bytes=32<<20,
        source_charge_bytes=source_charge(problem, sum(len(f['values']) for f in bound.model['factors']),
                                         path.stat().st_size+Path(str(path)+'.evid').stat().st_size),
        metadata_reserved_bytes=65536+4096*(len(problem.cards)+len(problem.requested_coordinates)))
    context = AdapterContext(deadline=time.monotonic()+30,epsilon=F(1,200),delta=F(0),seed=1,
        memory_bytes=problem.memory_bytes,mode='deterministic',policy='automatic',
        queries=problem.queries,problem=problem,request_delta=F(0),
        configuration={'promedas_portfolio':instruction})
    return bound, problem, family, plan, instruction, context


@pytest.mark.parametrize('queries',[None,[],[(0,1)],[(3,0),(6,1)],[(5,0),(5,1)],[(5,1),(0,1)]])
@pytest.mark.parametrize('zero',[False,True])
def test_adapter_original_truth_and_global_obligations(tmp_path, queries, zero):
    model=fixture(observed=0,deterministic=True) if zero else fixture()
    b,q,f,p,i,c=prepared(tmp_path,queries,model)
    d=run(b,c,q,i); z,ns=oracle(model)
    assert consume(i,q,f)==p
    if not z:
        assert d['outcome']=='ZERO_EVIDENCE' and not d['answers']
        assert not d['positive_mass_witness']
        return
    assert d['outcome']=='COMPLETE' and d['positive_mass_witness']
    assert {(r['variable'],r['state']) for r in d['answers']}=={
        x for x in q.requested_coordinates if x[0] not in b.evidence}
    for r in d['answers']:
        assert F(r['lo'])<=ns[r['variable'],r['state']]/z<=F(r['hi'])


@pytest.mark.parametrize('change',['source','question','epsilon','precision','actions','quote','forced','memory','metadata'])
def test_self_rehashed_semantic_forgery_rejected(tmp_path,change):
    b,q,f,p,i,c=prepared(tmp_path,[(0,1)])
    if change=='source':i['binding']=dict(i['binding'],model_sha256='0'*64)
    elif change=='question':p=replace(p,question=C.compile_query(f,[(1,1)]))
    elif change=='epsilon':p=replace(p,epsilon='1/10')
    elif change=='precision':
        qp=replace(p.question,precision=p.question.precision+2)
        p=replace(p,question=replace(qp,fingerprint=C.digest(qp.identity())))
    elif change=='actions':p=replace(p,actions=('three',))
    elif change=='quote':p=replace(p,quotes=p.quotes[:-1]+(replace(p.quotes[-1],endpoints=1),))
    elif change=='forced':p=P.compile(f,q.requested_coordinates,forced='three',memory_bytes=128<<20)
    elif change=='memory':p=P.compile(f,q.requested_coordinates,memory_bytes=2<<30)
    else:i['metadata_reserved_bytes']=0
    p=replace(p,fingerprint=C.digest(p.identity()));i['plan']=p.record()
    choice=dict(backend='block',structural_route='auto',allowance_fraction=1,
                configuration={'promedas_portfolio':i})
    packet=PlannedAttempt.create(q,'automatic',choice)
    # Valid outer digest cannot turn a false physical instruction into a plan.
    cfg=packet.consume(q,backend='block',route='auto',policy='automatic')
    with pytest.raises(AdapterRefused,match='portfolio|plan|price|schedule|contract|source|precision|ownership'):
        run(b,replace(c,configuration=cfg),q,cfg['promedas_portfolio'])


def test_worker_consumes_instruction_and_checkpoint_identity(tmp_path):
    b,q,f,p,i,c=prepared(tmp_path,[(0,1)])
    choice=dict(backend='block',structural_route='auto',allowance_fraction=1,
                configuration={'promedas_portfolio':i})
    instruction=PlannedAttempt.create(q,'automatic',choice)
    transport=tmp_path/'plan.json';transport.write_text(instruction.packet())
    args=SimpleNamespace(input=b.path,output=tmp_path/'answer.json',backend='block',
        deadline=time.monotonic()+30,epsilon=q.epsilon,delta=F(0),seed=1,
        memory_bytes=q.memory_bytes,memory_mib=512,mode=q.mode,structural_route='auto',
        configuration=None,policy='automatic',expected_binding=b.binding,
        expected_problem=q.fingerprint,request_delta=F(0),queries=json.dumps(q.queries),
        execution_plan=None,execution_plan_file=transport,attempt_nonce='a'*32)
    worker.run(args);d=json.loads(args.output.read_text())
    assert d['outcome']=='COMPLETE' and d['published']==1
    assert d['execution_plan_fingerprint']==instruction.fingerprint
    assert d['mechanism']['consumed_plan_fingerprint']==p.fingerprint
    checkpoint=json.loads(Path(str(args.output)+'.checkpoint.0.json').read_text())
    assert checkpoint['execution_plan_fingerprint']==instruction.fingerprint
    b.path.write_text(b.path.read_text().replace('10/11','9/11'))
    worker.run(args)
    assert json.loads(args.output.read_text())['outcome']=='BINDING'


def test_promotion_is_numerically_identical_on_same_physical_plan(tmp_path):
    from research.promedas32.plan import Plan as OldPlan
    from research.promedas32.execute import execute as old_execute
    b,q,f,p,i,c=prepared(tmp_path)
    assert execute(f,p)==old_execute(f,OldPlan.from_record(p.record()))


def test_small_memory_and_expired_deadline(tmp_path):
    b,q,f,p,i,c=prepared(tmp_path)
    with pytest.raises(AdapterRefused,match='deadline'):
        run(b,replace(c,deadline=0),q,i)
    result=infer(b.path,budget=3,memory_mib=1,mode='deterministic',delta=0).data
    assert result['published']==0 and result['outcome'] in ('MEMORY','REFUSED')


def test_no_production_dependency_on_research():
    import ast
    import pgm.algorithms.promedas as package
    for path in Path(package.__file__).parent.glob('*.py'):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node,ast.ImportFrom):
                assert not (node.module or '').startswith(('research','benchmarks','tests'))


def test_axis_permutation_falls_back_with_unchanged_truth(tmp_path):
    from itertools import product
    m=fixture();factor=m['factors'][3];old=factor['scope'];new=old[::-1]
    values=[]
    for bits in product((0,1),repeat=3):
        assignment=dict(zip(new,bits));idx=0
        for v in old:idx=2*idx+assignment[v]
        values.append(factor['values'][idx])
    factor['scope']=new;factor['values']=values
    path=tmp_path/'axes.uai';write(path,m)
    d=infer(path,budget=10,mode='deterministic',delta=0,queries=[(0,1)]).data
    assert d['outcome']=='COMPLETE',d
    z,ns=oracle(m);r=d['answers'][0]
    assert F(r['lo'])<=ns[0,1]/z<=F(r['hi'])
