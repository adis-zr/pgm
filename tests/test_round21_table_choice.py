from dataclasses import replace
from fractions import Fraction as F
import math

import pytest

from pgm.algorithms.block import integrated as engine
from pgm.planning.table_sizes import TableChooser, remaining_sampling


def clique(n=12, coupling=1):
    return dict(cards=[2]*n,evidence={},factors=[
        dict(scope=(i,j),values=list(map(F,[coupling,1,1,coupling])))
        for i in range(n) for j in range(i+1,n)])


def execute(coupling=1, **options):
    options=dict(options)
    return engine.solve('in-memory',5,seed=21,model=clique(coupling=coupling),
        binding=dict(model_sha256='21'*32,evidence_sha256='00'*32),
        table_cap=1,enum_cap=0,mb_cap=4096,eps=F(1,5),delta=F(1,1000),
        support_closure=False,evidence_expansion=False,layered_contraction=False,
        ancestral_response=False,crosscheck=False,table_policy=options.pop('table_policy','adaptive'),
        **options)


def chooser(delta=F(1,1000),**kwargs):
    model=clique()
    return TableChooser(scopes=[f['scope'] for f in model['factors']],cards=model['cards'],
        maximum=4096,ladder=(1024,),delta=delta,problem='test',base_bytes=0,
        usable_bytes=1<<30,recovery_bytes=0,batch_bytes=0,
        compile_program=lambda scopes,cards,cap,deadline:engine.mb_plan(scopes,cards,cap),
        clock=lambda:0.,deadline=100.,**kwargs)


def test_frozen_risks_and_instruction_tampering():
    c=chooser();i=c.first()
    assert i.cap==1024
    assert sum(map(F,c.log['risk']['slots']))==F(1,1000)
    i.verify('test')
    with pytest.raises(ValueError):replace(i,risk=F(1,1000)).verify('test')
    with pytest.raises(ValueError):i.verify('another query')


def test_veto_and_priced_experiment_use_measured_current_work():
    c=chooser();c.first();c.ready(.1,.01,1024)
    assert c.consider(draws=1024,batch=1024,batch_seconds=.01,check_seconds=.001,
                      forecast=dict(remaining_s=.001)) is None
    assert c.log['decisions'][-1]['action']=='build_cannot_repay_forecast'
    nxt=c.consider(draws=2048,batch=1024,batch_seconds=.01,check_seconds=.001,
                   forecast=dict(remaining_s=10.))
    assert nxt is not None and nxt.cap==4096
    assert nxt.record['decision_kind']=='priced_experiment'
    assert nxt.record['parent']==c.stages[0]['instruction']['fingerprint']
    assert c.stages[0]['instruction']['delta']==c.stages[1]['instruction']['delta']


def test_misleading_pilot_never_proves_zero_remaining_work():
    args=dict(draws=1024,variance=0.,mean_weight=1.,epsilon=.01,numerical_error=0.,
              alpha=1e-6,batch=1024,batch_seconds=.01,check_seconds=.001)
    quiet=remaining_sampling(**args)
    assert quiet['remaining_s']>0 and quiet['target_draws']>1024
    args['mean_weight']=0.
    empty=remaining_sampling(**args)
    assert empty['status']=='unknown' and empty['remaining_s'] is None


def test_forced_full_risk_uses_only_one_slot():
    c=chooser(forced_cap=4096,full_risk=True);i=c.first()
    assert i.cap==4096 and i.risk==F(1,1000)
    assert sum(map(F,c.log['risk']['slots']))==F(1,1000)


@pytest.mark.parametrize('coupling',[1,4])
def test_actual_worker_stages_preserve_symmetric_oracle(coupling):
    result=execute(coupling)
    assert result['published']==24, result
    assert all(F(row['lo'])<=F(1,2)<=F(row['hi']) for row in result['answers'])
    log=result['mechanism']['table_adaptation']
    assert sum(map(F,log['risk']['slots']))<=F(result['delta'])
    assert log['stages'][0]['instruction']['cap']==1024
    for stage in log['stages']:
        if 'fresh_certificate_start_draws' in stage:
            assert stage['fresh_certificate_start_draws']==0
    for old,new in zip(log['stages'],log['stages'][1:]):
        assert new['instruction']['parent']==old['instruction']['fingerprint']
        assert old['discarded_samples']>0


def test_forced_table_consumes_selected_program(monkeypatch):
    programs=[];original=engine.MBFloat
    def build(*args,**kwargs):
        programs.append(kwargs['program'].cap)
        return original(*args,**kwargs)
    monkeypatch.setattr(engine,'MBFloat',build)
    result=execute(4,table_policy='forced',forced_mb_cap=4096)
    assert result['published']==24 and programs==[4096]
    assert result['mechanism']['table_adaptation']['counts']['priced_experiment']==0


def test_instruction_binds_the_executed_program_and_memory():
    c=chooser();i=c.first()
    memory=dict(i.memory,forward_bytes=i.memory['forward_bytes']+1)
    with pytest.raises(ValueError):replace(i,memory=memory).verify('test')
    other=engine.mb_plan(c.scopes,c.cards,4096)
    with pytest.raises(ValueError):replace(i,memory=other).verify('test')


def test_real_upgrades_start_fresh_and_account_for_discarded_work():
    model=clique(n=14,coupling=1)
    for f in model['factors']:f['values']=list(map(F,[1,4,4,1]))
    result=engine.solve('memory',3,seed=21,model=model,binding={'test':'fresh-stages'},
        table_cap=1,enum_cap=0,mb_cap=16384,eps=F(1,20),delta=F(1,1000),
        support_closure=False,evidence_expansion=False,layered_contraction=False,
        ancestral_response=False,crosscheck=False,table_policy='adaptive')
    assert result['published']==28
    assert all(F(r['lo'])<=F(1,2)<=F(r['hi']) for r in result['answers'])
    log=result['mechanism']['table_adaptation'];stages=log['stages']
    assert len(stages)>1
    assert log['total_draws']==sum(s['draws'] for s in stages)>0
    assert log['total_construction_s']==sum(s['construction_s'] for s in stages)
    assert result['phases_s']['mb_construct']==log['total_construction_s']
    for old,new in zip(stages,stages[1:]):
        assert old['discarded_samples']==old['draws']>0
        assert old['instruction']['fingerprint']==new['instruction']['parent']
        if 'fresh_certificate_start_draws' in new:
            assert new['fresh_certificate_start_draws']==0
            assert new['rng_state_at_start']==old['rng_state_at_end']
    assert log['counts']['priced_experiment']==len(stages)-1


def test_unaffordable_experiment_keeps_admitted_current_table():
    c=chooser();first=c.first();c.ready(100.,100.,1024)
    assert c.consider(draws=1024,batch=1024,batch_seconds=1.,check_seconds=.1,
                      forecast={'remaining_s':None,'status':'unknown'}) is None
    assert c.current is first and len(c.stages)==1
    assert c.log['decisions'][-1]['action']=='complete_experiment_does_not_fit'


def test_exact_subset_completion_is_counted():
    result=execute(4,table_policy='forced',forced_mb_cap=4096,requested_queries=((1,0),))
    assert result['published']==2
    log=result['mechanism']['table_adaptation']
    assert log['counts']['cost_decided']==1
    assert log['decisions'][-1]['action']=='sufficient_certificate'


@pytest.mark.parametrize('mean,epsilon',[(1e-200,.01),(1.,1e-200),(1e-200,1e-200)])
def test_forecast_underflow_is_unknown_not_worker_failure(mean,epsilon):
    result=remaining_sampling(draws=1024,variance=1e-14,mean_weight=mean,
        epsilon=epsilon,numerical_error=0.,alpha=1e-6,batch=1024,
        batch_seconds=.01,check_seconds=.001,width=1.)
    assert result['status']=='unknown' and result['remaining_s'] is None
