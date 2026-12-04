"""Upgrade transactions preserve the incumbent's actual certificate and answers."""
from fractions import Fraction as F
from copy import deepcopy

import pytest
from pgm.algorithms.block import integrated as I
from pgm.planning.table_sizes import TableChooser
from pgm.backends import conditional
from pgm.validation.publication import normalize_result
from test_query_properties13_fallback import fixture, local_refusal
from test_round21_table_choice import chooser


def test_partial_fallback_adds_rows_without_replacing_first_publication():
    bound,context=fixture()
    first=dict(var=0,state=0,guarantee='PAC',lo='499/1000',hi='501/1000',point='1/2')
    primary=dict(local_refusal(),published=1,answers=[first],positive_mass_witness=True,delta=str(context.delta))
    frozen=deepcopy(primary)
    result=conditional.after_block_refusal(primary,bound,context,context.deadline-1)
    result=normalize_result(result,bound.inventory,bound.binding,context.epsilon)
    assert result['published']==4 and primary==frozen
    row=result['answers'][0]
    assert all(row[k]==v for k,v in first.items())
    assert result['delta']==str(context.delta)
    assert result['mechanism']['conditional_bounds']['confidence_spent']=='0'
    assert result['mechanism']['conditional_bounds']['produced_coordinates']==3


def test_joint_memory_is_charged_before_challenger_build():
    c=chooser();old=c.first();c.ready(.01,.01,1024)
    c.pilot(retained_bytes=1<<30,sampling_s=.01)
    assert c.consider(draws=1024,batch=1024,batch_seconds=.01,check_seconds=.001,
        forecast={'remaining_s':10.}) is None
    assert c.current is old and c.log['decisions'][-1]['action']=='upgrade_memory'
    assert c.log['decisions'][-1]['retained_incumbent_bytes']==1<<30


def test_one_exploration_account_charges_success_and_failure_without_reset():
    c=chooser();old=c.first();c.ready(.1,.1,1024)
    c.pilot(retained_bytes=1000,sampling_s=.2)
    assert c.exploration['limit_s']==25.
    nxt=c.consider(draws=1024,batch=1024,batch_seconds=.01,check_seconds=.001,
        forecast={'remaining_s':90.})
    assert nxt is not None
    nxt.verify('test',retained_incumbent_bytes=1000)
    c.resolve_upgrade(usable=False,seconds=2.,reason='DEADLINE')
    assert c.current is old and c.current_stage()['resumptions'][0]['draws']==1024
    assert c.exploration['spent_s']==2. and c.exploration['held_sampling_s']==0.
    c.pilot(retained_bytes=1000,sampling_s=.3)
    assert c.exploration['limit_s']==25. and c.exploration['spent_s']==2.
    # No refund of the refused slot, and no attempt to build it again.
    assert nxt.index in c.rejected
    assert c.consider(draws=2048,batch=1024,batch_seconds=.01,check_seconds=.001,
        forecast={'remaining_s':90.}) is None


@pytest.mark.parametrize('failure',['numeric','deadline','memory'])
def test_second_build_refusal_retains_at_least_unchallenged_answer_set(monkeypatch,failure):
    n=12;model=dict(cards=[2]*n,evidence={},factors=[
        dict(scope=(i,j),values=[F(11,10),F(1),F(1),F(11,10)]) for i in range(n) for j in range(i+1,n)])
    options=dict(model=model,binding={'test':'rollback-oracle'},seed=21,eps=F(1,20),delta=F(1,1000),
        table_cap=1,enum_cap=0,mb_cap=4096,route='pac',support_closure=False,
        evidence_expansion=False,layered_contraction=False,ancestral_response=False,crosscheck=False)
    baseline=I.solve('memory',3,table_policy='forced',forced_mb_cap=1024,**options)
    assert baseline['published']==2*n  # this acceptance control must be nonvacuous
    original_build=I.MBFloat.__init__;original_consider=TableChooser.consider
    builds=[];certificates=[];build_deadlines=[];original_init=I.Certificate.__init__
    def certificate(self,*args,**kwargs):
        original_init(self,*args,**kwargs);certificates.append(self)
    def build(self,*args,**kwargs):
        builds.append(kwargs['program'].cap);build_deadlines.append(args[3])
        if len(builds)==2:
            assert build_deadlines[1]<build_deadlines[0]
            assert 0<build_deadlines[1]-I.tnow()<.75
            assert len(certificates)==1 and certificates[0].t>0
            if failure=='memory':raise MemoryError('injected challenger allocation refusal')
            raise (I.RangeRefused('injected numeric challenger refusal') if failure=='numeric'
                   else I.Deadline('injected second build deadline'))
        return original_build(self,*args,**kwargs)
    def consider(self,**kwargs):
        # Force a deliberately misleading cost observation, not a certificate.
        kwargs.update(forecast={'remaining_s':100.},ideal_forecast=None)
        return original_consider(self,**kwargs)
    monkeypatch.setattr(I.Certificate,'__init__',certificate)
    monkeypatch.setattr(I.MBFloat,'__init__',build)
    monkeypatch.setattr(TableChooser,'consider',consider)
    result=I.solve('memory',3,table_policy='adaptive',**options)
    assert builds==[1024,4096] and len(certificates)==1
    coords=lambda r:{(x['var'],x['state']) for x in r['answers'] if x['guarantee']!='NOT_PUBLISHED'}
    assert coords(baseline)<=coords(result)
    assert all(F(r['lo'])<=F(1,2)<=F(r['hi']) for r in result['answers'])
    stages=result['mechanism']['table_adaptation']['stages']
    assert stages[1]['transaction']=='aborted'
    assert certificates[0].t==stages[0]['draws']>stages[0]['resumed_certificate_draws']
    assert stages[0]['instruction']['delta']==baseline['mechanism']['table_adaptation']['stages'][0]['instruction']['delta']


def test_successful_pilot_is_not_charged_twice_and_closed_budget_stops_forecasts():
    c=chooser();c.first();c.ready(.1,.1,1024)
    c.pilot(retained_bytes=1000,sampling_s=.2)
    c.consider(draws=1024,batch=1024,batch_seconds=.01,check_seconds=.001,forecast={'remaining_s':90.})
    c.current_stage()['pilot_sampling_s']=.01
    c.resolve_upgrade(usable=True,seconds=2.)
    assert c.exploration['spent_s']==2.2
    c.pilot(retained_bytes=1000,sampling_s=.31)
    assert c.incumbent_sampling_s==pytest.approx(.3)
    assert c.exploration['limit_s']==25.
    c.charge(23.)
    assert not c.needs_forecast(2048,1024)
    assert c.exploration['guard_overshoot_s']==pytest.approx(.2)
