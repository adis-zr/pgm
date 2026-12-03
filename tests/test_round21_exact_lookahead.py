from fractions import Fraction as F
import pytest

from pgm.algorithms.block import integrated as I
from pgm.planning.table_sizes import TableChooser


@pytest.mark.parametrize('priced,memory,selected',[(True,0,True),(False,0,False),(True,2<<30,False)])
def test_proposal_veto_preserves_only_priced_affordable_exact_opportunity(priced,memory,selected):
    n=14;c=TableChooser(scopes=[(i,j) for i in range(n) for j in range(i+1,n)],cards=[2]*n,
        maximum=16384,ladder=(1024,4096),delta=F(1,1000),problem='exact-opportunity',
        base_bytes=0,usable_bytes=1<<30,recovery_bytes=0,batch_bytes=0,
        compile_program=lambda scopes,cards,cap,deadline:I.mb_plan(scopes,cards,cap),
        clock=lambda:0.,deadline=100.,exact_targets=tuple(range(n)) if priced else None,
        exact_tile_bytes=memory)
    first=c.first();c.ready(.01,.01,1024)
    nxt=c.consider(draws=1024,batch=1024,batch_seconds=.01,check_seconds=.001,
        forecast={'remaining_s':10.},ideal_forecast={'fresh_s':10.})
    assert (nxt is not None)==selected
    if selected:
        assert nxt.cap==16384 and nxt.memory['splits']==0
        assert nxt.record['observations']['exact_recovery_forecast']['forecast_s']>0
        assert nxt.record['observations']['risk_slot']==2
        assert nxt.risk==F(1,3000) and sum(map(F,c.log['risk']['slots']))==F(1,1000)
        assert len(c.stages)==2 and nxt.record['parent']==first.record['fingerprint']
        nxt.verify('exact-opportunity')
    else:
        assert c.current is first


def test_tight_question_can_cross_a_sampling_plateau_to_exact():
    n=14;model=dict(cards=[2]*n,evidence={},factors=[
        dict(scope=(i,j),values=[F(1)]*4) for i in range(n) for j in range(i+1,n)]
        +[dict(scope=(0,),values=[F(2),F(1)])])
    result=I.solve('memory',3,seed=2101,model=model,binding={'test':'exact-after-plateau'},
        table_cap=1,enum_cap=0,mb_cap=16384,eps=F(1,500),delta=F(1,1000),
        support_closure=False,evidence_expansion=False,layered_contraction=False,
        ancestral_response=False,crosscheck=False,table_policy='adaptive')
    assert result['published']==28
    assert result['mechanism']['route']=='exact'
    log=result['mechanism']['table_adaptation']
    assert [s['instruction']['cap'] for s in log['stages']]==[1024,16384]
    assert log['stages'][-1]['instruction']['observations']['exact_recovery_forecast']['forecast_s']>0
    for row in result['answers']:
        truth=(F(2,3) if row['state']==0 else F(1,3)) if row['var']==0 else F(1,2)
        assert F(row['lo'])<=truth<=F(row['hi'])


def test_no_sampling_contract_filters_split_tables_before_build(monkeypatch):
    n=12;model=dict(cards=[2]*n,evidence={},factors=[
        dict(scope=(i,j),values=list(map(F,[1,4,4,1]))) for i in range(n) for j in range(i+1,n)])
    built=[];original=I.MBFloat.__init__
    def build(self,*args,**kwargs):
        built.append(kwargs['program'].cap)
        return original(self,*args,**kwargs)
    def sample(*args,**kwargs):raise AssertionError('sampling is not permitted')
    monkeypatch.setattr(I.MBFloat,'__init__',build);monkeypatch.setattr(I.MBFloat,'sample_batch',sample)
    result=I.solve('memory',3,seed=21,model=model,binding={'test':'deterministic-contract'},
        table_cap=1,enum_cap=0,mb_cap=4096,eps=F(1,20),delta=F(0),route='exact',
        support_closure=False,evidence_expansion=False,layered_contraction=False,
        ancestral_response=False,crosscheck=False,table_policy='adaptive')
    assert result['published']==24 and built==[4096]
    assert all(F(r['lo'])<=F(1,2)<=F(r['hi']) for r in result['answers'])
    assert any(d['action']=='sampling_not_permitted' for d in result['mechanism']['table_adaptation']['decisions'])
