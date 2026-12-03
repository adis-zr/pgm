"""Independent contracts for shared physical plans and adaptive work."""
from dataclasses import replace
from fractions import Fraction as F
from itertools import product

import numpy as np
import pytest

from pgm.planning.computation import PlanRefused
from pgm.planning.responses import compile_indicators, compile_dense_responses
from pgm.planning.conditional import compile_conditional
from pgm.planning.markov import plan_checkpoints


def test_response_executor_consumes_plan_and_retirement_keeps_global_mass(monkeypatch):
    from pgm.algorithms.block.sampler_native import DenseResponseTape
    from pgm.planning import responses
    mass=[np.array([1.,2.]),np.array([3.,0.])]
    logs=[np.log2(mass[0]),np.array([np.log2(3.),-np.inf])]
    scopes=[(0,),(1,)]; strides=[{0:1},{1:1}]; pos={0:0,1:1}
    Q=np.array([[.25,.75],[.125,.875]])
    blocks=[(0,Q,[],None),(1,None,[],None)]
    indicators=compile_indicators([], [2,2], pos)
    program=compile_dense_responses(mass,scopes,strides,pos,blocks,indicators,2,conditional=(0,))
    with pytest.raises(PlanRefused,match='metadata'):
        compile_dense_responses(mass,scopes,strides,pos,blocks,indicators,2,
                                byte_cap=program.metadata_bytes-1)
    with pytest.raises(PlanRefused,match='binding'):
        replace(program,width=3).bind(mass,scopes,strides,pos,blocks)
    monkeypatch.setattr(responses,'compile_dense_responses',lambda *a,**k:pytest.fail('executor replanned'))
    tape=DenseResponseTape(logs,mass,scopes,strides,pos,blocks,indicators,2,program=program)
    states=np.array(list(product(range(2),repeat=2)),dtype=np.int64)
    args=(states,np.zeros(4),np.zeros(4,dtype=bool),4.,0,0.)
    X,f,zero,_=tape.execute(*args)
    np.testing.assert_array_equal(f,Q[states[:,0]])
    retired=tape.execute(*args,has_live=lambda start,count:False)
    np.testing.assert_array_equal(retired[0],X)
    np.testing.assert_array_equal(retired[2],zero)
    assert zero.tolist()==[False,True,False,True]
    assert not retired[1].any()


def cycle():
    return dict(cards=[2,3,2,2,2],evidence={},factors=[
        dict(scope=(v,),values=[F(a+v+2,7) for a in range(k)])
        for v,k in enumerate([2,3,2,2,2])]+[
        dict(scope=(u,v),values=[F(2+(a+2*b+u)%7,11)
             for a in range([2,3,2,2,2][u]) for b in range([2,3,2,2,2][v])])
        for u,v in [(0,1),(1,2),(2,3),(3,4),(4,0)]])


def truth(model,v):
    weights=[]
    for x in product(*(range(k) for k in model['cards'])):
        w=F(1)
        for factor in model['factors']:
            index=0
            for u in factor['scope']: index=index*model['cards'][u]+x[u]
            w*=factor['values'][index]
        weights.append((x,w))
    z=sum(w for _,w in weights)
    return [sum(w for x,w in weights if x[v]==a)/z for a in range(model['cards'][v])]


@pytest.mark.parametrize('passes',[0,1,2,3])
def test_conditional_dependency_cone_matches_full_computation_and_independent_truth(passes):
    from pgm.algorithms.structural import conditional_bounds as C
    from pgm.planning.arithmetic import rational_arithmetic
    model=cycle();kw=dict(epsilon=F(1,10**12),max_passes=passes)
    full=C.solve(model,**kw)
    selected=C.solve(model,[(0,0)],arithmetic=rational_arithmetic(),**kw)
    assert full['status']==selected['status']=='BOUNDS'
    assert selected['bounds'][0]==full['bounds'][0]
    for (lo,hi),value in zip(selected['bounds'][0],truth(model,0)):
        assert lo<=value<=hi
    assert selected['stats']['rational_operations']<=full['stats']['rational_operations']
    assert selected['stats']['ledger_identity']
    plan=selected['stats']['computation_plan']
    if passes: assert plan['refinement_variables'][-1]==1
    assert plan['global_positive_support']=='retained'


def test_conditional_final_pass_has_no_unused_helpers():
    domains=[[0,1]]*7; adj=[[1],[0,2],[1,3],[2,4],[3,5],[4,6],[5]]
    plan=compile_conditional(domains,adj,{},[0],2)
    assert set(plan.initial)=={0,1,2}
    assert list(map(set,plan.sweeps))==[{0,1},{0}]
    plan.bind(domains,adj,{},[0],2)
    with pytest.raises(PlanRefused): plan.bind(domains,adj,{},[1],2)


def checkpoint(**changes):
    args=dict(policy='revised',available_seconds=100.,rate=10000.,burn_in=100,
        paid_seconds=.25,return_seconds=.15,certificate_seconds=.2,epsilon=F(1,10),
        coordinates=8,gap=F(3,4),delta_sample=F(1,1000000),beta=F(1,1000000),
        rho=F(5,4),limit=64,fixed_count=4)
    args.update(changes)
    return plan_checkpoints(**args)


def test_accuracy_confidence_and_query_choose_the_least_sufficient_initial_checkpoint():
    from pgm.algorithms.response.markov_certificate import radius_upper
    p=checkpoint();first=p.checkpoints[0]
    assert first==p.first_sufficient
    assert radius_upper(first,8,p.risks[0],F(3,4))<=F(1,10)
    assert radius_upper(first-1,8,p.risks[0],F(3,4))>F(1,10)
    assert checkpoint(epsilon=F(1,20)).checkpoints[0]>first
    assert checkpoint(delta_sample=F(1,10**9)).checkpoints[0]>first
    assert checkpoint(coordinates=2).checkpoints[0]<first
    assert sum(p.risks,F(0))<=F(1,1000000)
    assert all(a<b for a,b in zip(p.checkpoints,p.checkpoints[1:]))


def test_checkpoint_cost_includes_paid_setup_burnin_check_and_return():
    p=checkpoint(available_seconds=2.,burn_in=10000,certificate_seconds=.8)
    cost=p.record['cost']
    assert cost['already_paid_s']==.25
    assert cost['burn_in_forecast_s']==1.
    assert cost['sampling_window_s']==pytest.approx(.05)
    assert checkpoint(available_seconds=.5,burn_in=10000).checkpoints==()


def test_only_an_admitted_continuation_permits_an_optional_construction_cut():
    from pgm.planning.structural import support_construction_window
    from pgm.planning.lifecycle import WorkWindow
    assert support_construction_window(now=10.,deadline=12.,scout_seconds=.1,incumbent_admitted=True)==10.1
    assert support_construction_window(now=10.,deadline=12.,scout_seconds=.1,incumbent_admitted=False)==12.
    w=WorkWindow.create(10.,12.)
    assert 10.<=w.work_end<w.return_end==12.
    assert w.work_end-10.+w.return_allowance==pytest.approx(2.)


def test_predictable_batch_plan_uses_measured_work_and_keeps_check_cost():
    from pgm.planning.sampling import BatchSchedule
    p=BatchSchedule(1024)
    assert p.next_batch(10.)==1024
    p.observe_batch(1024,1.);p.observe_check(.25)
    assert p.next_batch(.75)==0
    assert p.next_batch(1.25)==0
    assert p.next_batch(1.26)==1024
    assert p.next_batch(.25)==0
    assert p.next_batch(10.)==1024
    assert p.record()['completed_batches']==1


@pytest.mark.parametrize('backend',['structural','block','quotient','response'])
def test_complete_attempt_never_refunds_paid_setup_or_restarts_return_deadline(backend):
    from pgm.planning.lifecycle import plan_attempt
    def plan(now):
        return plan_attempt(now=now,deadline=12.,backend=backend,fraction=.25,automatic=True,
            request_budget=2.,request_start=10.,incumbent=True,choice_index=0)
    first,last=plan(10.),plan(11.99)
    assert first.admitted and not last.admitted
    assert last.envelope.attempt_return<=12.
    assert last.record['complete_cost']['already_paid_s']==pytest.approx(1.99)
    assert last.record['complete_cost']['completion_guarantee'] is False
    assert 'startup' in last.record['complete_cost']['unknown_seconds']
    if last.setup is not None:
        begun=last.setup.begin_compute(11.995)
        assert begun['paid_setup_s']==pytest.approx(.005)
        assert begun['compute_deadline_monotonic']<=last.envelope.compute_deadline
