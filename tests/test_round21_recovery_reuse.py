from fractions import Fraction as F
from hashlib import sha256
from types import SimpleNamespace
import math

import pytest
from pgm.algorithms.block import integrated as I, recovery_plan as RP
from pgm.planning.problem import QueryProblem
from pgm.planning.recovery_resources import plan_recovery_reuse
from pgm.planning.computation import PlanRefused
from pgm.planning.table_sizes import TableChooser


def test_reuse_plan_is_bound_and_retained_during_new_construction():
    b={'model_sha256':'ab'*32};cards=[2]*12;columns=((0,0),(0,1))
    plan=plan_recovery_reuse('query',b,cards,range(12),columns,payload_bytes=10000,byte_cap=1<<20)
    plan.verify('query',b,cards,range(12),columns)
    with pytest.raises(PlanRefused):plan.verify('another',b,cards,range(12),columns)
    with pytest.raises(PlanRefused):plan_recovery_reuse('q',b,cards,[],columns,payload_bytes=10000,byte_cap=0)
    scopes=[(i,j) for i in range(12) for j in range(i+1,12)]
    c=TableChooser(scopes=scopes,cards=cards,maximum=4096,ladder=(1024,),delta=F(1,1000),
        problem='query',base_bytes=0,usable_bytes=1<<30,recovery_bytes=1<<20,batch_bytes=0,
        compile_program=lambda sc,ca,cap,dl:I.mb_plan(sc,ca,cap),clock=lambda:0.,deadline=100.)
    c.first();c.retain_recovery(plan);c.ready(.01,.8,1024,reusable_preparation_s=.79)
    nxt=c.consider(draws=1024,batch=1024,batch_seconds=.01,check_seconds=.001,forecast={'remaining_s':10.})
    assert nxt is not None
    assert nxt.record['retained_recovery_bytes']==plan.retained_bytes
    assert nxt.record['observations']['next_preparation_forecast_s']<.1
    with pytest.raises(ValueError):nxt.verify('query')
    nxt.verify('query',plan.retained_bytes)
    expected=plan.retained_bytes+nxt.memory['metadata_bytes']+nxt.memory['forward_bytes']+nxt.memory['peak_step_bytes']
    assert c.current_work['construct_peak']==expected


def recovery_fixture():
    n=14;model=dict(cards=[2]*30,evidence={},factors=[
        dict(scope=(i,j),values=list(map(F,[1,4,4,1]))) for i in range(n) for j in range(i+1,n)])
    chain=[0]+list(range(14,30))
    model['factors'] += [dict(scope=(a,b),values=list(map(F,[3,1,1,3]))) for a,b in zip(chain,chain[1:])]
    binding=dict(model_sha256=sha256(repr(model).encode()).hexdigest(),evidence_sha256=sha256(b'0').hexdigest())
    request=SimpleNamespace(queries=None,epsilon=F(1,20),delta=F(1,1000),mode='auto',seed=21)
    meta=dict(cards=model['cards'],evidence={},scopes=[f['scope'] for f in model['factors']],n_factors=len(model['factors']),binding=binding,inspection_memory_estimate_bytes=0)
    problem=QueryProblem.from_metadata(meta,request,deadline=math.inf,memory_bytes=3<<30)
    return model,binding,problem


@pytest.mark.parametrize('interrupt_upgrade',[False,True])
def test_request_recovery_is_prepared_once_and_owned_until_final_exit(monkeypatch,interrupt_upgrade):
    model,binding,problem=recovery_fixture();attempts=[];builds=[];artifacts=[]
    original_attempt=RP.attempt_conditional;original_build=I.MBFloat.__init__
    def attempt(*args,**kwargs):
        result=original_attempt(*args,**kwargs);attempts.append(result)
        artifacts.append(result.artifact is not None)
        return result
    def build(self,*args,**kwargs):
        builds.append(kwargs['program'].cap)
        if len(builds)>1:
            assert attempts and all(not a._owner.closed for a in attempts)
            assert all(a.artifact is None or not a.artifact._owner.closed for a in attempts)
            if interrupt_upgrade:raise I.Deadline('injected later construction expiry')
        return original_build(self,*args,**kwargs)
    monkeypatch.setattr(RP,'attempt_conditional',attempt)
    monkeypatch.setattr(I.MBFloat,'__init__',build)
    r=I.solve('memory',4,model=model,binding=binding,query_problem=problem,requested_queries=problem.queries,
        seed=21,eps=F(1,20),delta=F(1,1000),table_cap=4,enum_cap=0,mb_cap=16384,
        route='pac',support_closure=False,evidence_expansion=False,layered_contraction=False,
        ancestral_response=False,crosscheck=False,table_policy='adaptive')
    assert len(builds)>1 and attempts and any(artifacts)
    assert all(a._owner.closed and a.artifact is None for a in attempts)
    if interrupt_upgrade:
        assert r['outcome'] in {'COMPLETE','DEADLINE_PARTIAL'}
        stages=r['mechanism']['table_adaptation']['stages']
        assert stages[0]['resumptions']
        assert stages[0]['draws'] > stages[0]['resumed_certificate_draws'] > 0
        assert all(s['transaction']=='aborted' for s in stages[1:])
    else:
        assert r['published']==60
        assert all(F(row['lo'])<=F(1,2)<=F(row['hi']) for row in r['answers'])
        log=r['mechanism']['table_adaptation'];stages=log['stages']
        assert sum('query_tables' in s['phases_s'] for s in stages)==1
        assert all(s.get('recovery_reused') for s in stages[1:])
        assert all(s['fresh_certificate_start_draws']==0 for s in stages)
        assert r['mechanism']['recovery_reuse']['uses']==len(stages)
