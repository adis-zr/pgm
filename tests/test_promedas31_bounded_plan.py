from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
import json

import pytest

from research.promedas30 import rare_causes as C
from research.promedas31 import findings
from research.promedas31.plan import compile, Plan
from research.promedas31.execute import execute
from test_promedas30_rare_causes import fixture,oracle


@pytest.mark.parametrize('observed',[None,0,1])
@pytest.mark.parametrize('deterministic',[False,True])
@pytest.mark.parametrize('hard',[False,True])
@pytest.mark.parametrize('queries',[None,[],[(0,1)],[(3,0)],[(4,1),(3,0),(6,1)],[(5,1)]])
def test_finding_expansion_against_original_variable_enumeration(observed,deterministic,hard,queries):
    m=fixture(observed,deterministic,hard);f=C.recognize(m);p=compile(f,queries,forced='findings')
    d=findings.execute(f,p);z,num=oracle(m)
    if not z:
        assert not d['answers'] and not d['positive_mass_witness']
        assert d['outcome'] in ('ZERO_EVIDENCE','UNCERTIFIED')
    else:
        assert d['outcome']=='COMPLETE'
        for row in d['answers']:
            truth=num[row['variable'],row['state']]/z
            assert F(row['lo'])<=truth<=F(row['hi'])
            assert abs(F(row['point'])-truth)<=F(1,200)
    assert d['work']['endpoint_operations']<=next(x.endpoints for x in p.quotes if x.method=='findings')
    assert sum(d['work']['arithmetic'].values())==d['work']['endpoint_operations']


def mandatory(n):
    fs=[dict(scope=(r,),values=[F(999,1000),F(1,1000)]) for r in range(n)]
    fs += [dict(scope=(r+n,r),values=[F(1),F(0),F(0),F(1)]) for r in range(n)]
    return dict(cards=[2]*(2*n),factors=fs,evidence={r+n:1 for r in range(n)})


@pytest.mark.parametrize('n',[3,4,5,6])
def test_many_required_causes_are_included_without_raising_the_cause_cutoff(n):
    f=C.recognize(mandatory(n));p=compile(f)
    d=execute(f,p)
    assert d['outcome']=='COMPLETE'
    assert all(F(r['lo'])<=r['state']<=F(r['hi']) for r in d['answers'])
    assert all(r['method']=='findings' for r in d['answers'])
    assert d['work']['endpoint_operations']<=d['work']['reserved_endpoints']<=p.question.endpoint_operation_bound


def test_plan_roundtrip_has_identical_complete_path_and_answers():
    f=C.recognize(fixture());p=compile(f);copy=Plan.from_record(json.loads(json.dumps(p.record())))
    assert p==copy and execute(f,p)==execute(f,copy)


@pytest.mark.parametrize('field',['question','actions','quotes','memory_bytes','properties','epsilon'])
def test_self_hashed_bad_plan_is_rejected(field):
    f=C.recognize(fixture());p=compile(f)
    if field=='question':p=replace(p,question=replace(p.question,root_queries=()))
    if field=='actions':p=replace(p,actions=tuple(reversed(p.actions)))
    if field=='quotes':p=replace(p,quotes=(replace(p.quotes[0],endpoints=0),)+p.quotes[1:])
    if field=='memory_bytes':p=replace(p,memory_bytes=0)
    if field=='properties':p=replace(p,properties=())
    if field=='epsilon':p=replace(p,epsilon='0')
    p=replace(p,fingerprint=C.digest(p.identity()))
    with pytest.raises(ValueError):execute(f,p)


def test_smaller_question_removes_actual_finding_recovery():
    f=C.recognize(fixture());allp=compile(f,forced='findings');single=compile(f,[(0,1)],forced='findings')
    a=findings.execute(f,allp);b=findings.execute(f,single)
    assert a['normalizer']==b['normalizer']
    assert a['work']['visits']['prefix_steps']>0 and b['work']['visits'].get('prefix_steps',0)==0
    assert a['work']['endpoint_operations']>b['work']['endpoint_operations']


def test_forced_exponential_route_is_rejected_before_materialization():
    from research.promedas30.panel import model
    f=C.recognize(model(64));p=compile(f,[(0,1)],forced='findings')
    assert not p.actions
    assert next(x for x in p.quotes if x.method=='findings').reason=='WORK'
    assert execute(f,p)['work']['endpoint_operations']==0


def test_memory_refusal_is_planned_for_the_whole_path():
    f=C.recognize(fixture());p=compile(f,memory_bytes=0)
    assert not p.actions and all(x.reason=='MEMORY' for x in p.quotes)
    assert execute(f,p)['outcome']=='NO_ADMITTED_PATH'


def test_numeric_context_is_independent_of_ambient_rounding():
    f=C.recognize(fixture());p=compile(f,forced='findings');a=findings.execute(f,p)
    with C.G.context(precision=12,round=C.G.RoundToZero):b=findings.execute(f,p)
    assert a==b


def test_cancellation_cannot_turn_positive_evidence_into_a_false_certificate():
    p=F(1,1<<350)
    m=dict(cards=[2,2],factors=[dict(scope=(0,),values=[1-p,p]),
           dict(scope=(1,0),values=[F(1),F(0),F(0),F(1)])],evidence={1:1})
    f=C.recognize(m);plan=compile(f,forced='findings')
    d=findings.execute(f,plan)
    assert d['outcome']=='UNCERTIFIED' and not d['answers'] and not d['positive_mass_witness']
    r=execute(f,compile(f))
    assert r['outcome']=='COMPLETE'
    assert all(F(x['lo'])<=x['state']<=F(x['hi']) for x in r['answers'])


@pytest.mark.parametrize('failure',['NUMERIC: injected','DEADLINE'])
def test_later_refusal_preserves_checked_rows_and_charges_both_attempts(monkeypatch,failure):
    f=C.recognize(fixture());p=compile(f,[(0,0),(0,1),(3,0)])
    assert p.actions==('rare','findings')
    z,nums=oracle(fixture())
    rows=[dict(variable=0,state=s,lo=str(nums[0,s]/z),hi=str(nums[0,s]/z),
               point=str(nums[0,s]/z),guarantee='EXACT') for s in (0,1)]
    def partial(*args,**kw):
        return dict(outcome='PARTIAL',answers=rows,positive_mass_witness=True,
                    work=dict(arithmetic={'add':1},endpoint_operations=1,visits={}))
    def fail(*args,ledger=None,**kw):
        ledger['arithmetic']={'multiply':3};raise C.Refused(failure)
    monkeypatch.setattr(C,'execute',partial);monkeypatch.setattr(findings,'execute',fail)
    commits=[];d=execute(f,p,on_commit=lambda x:commits.append(deepcopy(x)))
    assert d['outcome']=='PARTIAL' and len(d['answers'])==2 and d['positive_mass_witness']
    assert d['work']['endpoint_operations']==4 and d['delta']=='0'
    assert d['attempts'][1]['outcome']==failure.split(':')[0]
    assert any(x['phase']=='before findings' and len(x['answers'])==2 for x in commits)
    assert [{k:v for k,v in x.items() if k!='method'} for x in d['answers']]==rows


def test_fallback_cannot_overwrite_first_published_coordinate(monkeypatch):
    f=C.recognize(fixture());p=compile(f,[(0,1),(3,0)]);z,nums=oracle(fixture())
    def rows(coords,extra):
        result=[]
        for v,s in coords:
            x=nums[v,s]/z
            result.append(dict(variable=v,state=s,lo=str(x-extra),hi=str(x+extra),point=str(x),guarantee='DETERMINISTIC'))
        return result
    first=rows([(0,1)],F(1,1000));second=rows([(0,1),(3,0)],F(1,2000))
    monkeypatch.setattr(C,'execute',lambda *a,**kw:dict(outcome='PARTIAL',answers=first,positive_mass_witness=True,work={'arithmetic':{}}))
    monkeypatch.setattr(findings,'execute',lambda *a,**kw:dict(outcome='COMPLETE',answers=second,positive_mass_witness=True,work={'arithmetic':{}}))
    d=execute(f,p)
    assert d['outcome']=='COMPLETE' and d['answers'][0]['lo']==first[0]['lo']


def test_entire_backup_price_is_reserved_before_any_action():
    from research.promedas31.plan import Quote,path
    choices=(Quote('rare',60,100,True,'ADMITTED'),Quote('findings',80,100,True,'ADMITTED'))
    assert path(choices,100,None)==('rare',)
    assert path(choices,140,None)==('rare','findings')


def test_numeric_range_refusal_keeps_actual_endpoint_spend(monkeypatch):
    init=findings.Arithmetic.__init__
    def narrow(self,*args):
        init(self,*args);self.d.emin=-5;self.u.emin=-5
    monkeypatch.setattr(findings.Arithmetic,'__init__',narrow)
    f=C.recognize(fixture());p=compile(f,forced='findings');ledger={}
    with pytest.raises(C.Refused,match='NUMERIC'):findings.execute(f,p,ledger=ledger)
    assert sum(ledger['arithmetic'].values())>0


@pytest.mark.parametrize('after',[1,3,10,25,37])
def test_interrupted_finding_sum_never_publishes_unchecked_rows(monkeypatch,after):
    f=C.recognize(fixture());p=compile(f,forced='findings');calls=0;ledger={}
    def stop(deadline):
        nonlocal calls
        calls+=1
        if calls==after:raise C.Refused('DEADLINE')
    monkeypatch.setattr(C,'poll',stop)
    with pytest.raises(C.Refused,match='DEADLINE'):findings.execute(f,p,ledger=ledger)
