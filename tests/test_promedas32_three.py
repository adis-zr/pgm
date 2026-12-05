"""Independent original-table checks and hostile plan/refusal controls for FM32."""
from fractions import Fraction as F
from dataclasses import replace,asdict
from itertools import product
from copy import deepcopy
import json
import pytest
from research.promedas30 import rare_causes as C
from research.promedas31 import findings
from research.promedas31.plan import compile as prior_compile
from research.promedas32 import three
from research.promedas32.plan import compile,Plan,path,Quote
from research.promedas32.execute import execute
from test_promedas30_rare_causes import fixture,oracle
from test_promedas31_bounded_plan import mandatory


def rational(d):return F(int(d['mantissa']))*F(2)**d['exponent']

@pytest.mark.parametrize('observed',[None,0,1])
@pytest.mark.parametrize('fixed',[False,True])
@pytest.mark.parametrize('hard',[False,True])
@pytest.mark.parametrize('qs',[None,[],[(0,1)],[(3,0),(4,1),(6,0)],[(5,1)]])
def test_original_enumeration(observed,fixed,hard,qs):
    m=fixture(observed,fixed,hard);f=C.recognize(m);p=compile(f,qs,forced='three');d=three.execute(f,p)
    z,ns=oracle(m);zr,_=oracle(m,3)
    if not z:
        assert not d['answers'] and not d['positive_mass_witness'];return
    assert d['outcome']=='COMPLETE'
    assert rational(d['retained_normalizer'][0])<=zr<=rational(d['retained_normalizer'][1])
    assert rational(d['normalizer'][0])<=z<=rational(d['normalizer'][1])
    for row in d['answers']:
        truth=ns[row['variable'],row['state']]/z
        assert F(row['lo'])<=truth<=F(row['hi'])
    assert d['work']['endpoint_operations']<=next(x.endpoints for x in p.quotes if x.method=='three')

@pytest.mark.parametrize('ps',[[F(1,2)]*7,[F(1,7),F(2,3),F(1,11),F(3,5),F(1,17)],[F(0),F(1),F(1,5),F(2,9)],[]])
def test_count_tail_independent_enumeration(ps):
    a=three.Arithmetic(280,10000);lo,hi=three.count_tail(a,[a.value(1-p) for p in ps],[a.value(p) for p in ps])
    exact=F(0)
    for bits in product((0,1),repeat=len(ps)):
        if sum(bits)<4:continue
        w=F(1)
        for p,b in zip(ps,bits):w*=p if b else 1-p
        exact+=w
    assert C.rational(lo)<=exact<=C.rational(hi)


def test_four_mandatory_causes_are_not_false_zero():
    f=C.recognize(mandatory(4))
    for qs in (None,[],[(0,1)]):
        d=three.execute(f,compile(f,qs,forced='three'))
        assert d['outcome']=='UNCERTIFIED' and not d['answers'] and not d['positive_mass_witness']
        assert rational(d['tail_bound'])>=F(1,1000)**4


def test_no_dominating_cause():
    m=mandatory(3);f=C.recognize(m);d=execute(f,compile(f,forced='three'))
    assert d['outcome']=='COMPLETE'
    assert all(F(r['lo'])<=r['state']<=F(r['hi']) for r in d['answers'])

@pytest.mark.parametrize('field',['question','actions','quotes','memory','properties','precision','forced'])
def test_self_rehashed_forgery(field):
    f=C.recognize(fixture());p=compile(f)
    if field=='question':p=replace(p,question=replace(p.question,root_queries=()))
    if field=='actions':p=replace(p,actions=('three',)+p.actions)
    if field=='quotes':p=replace(p,quotes=p.quotes[:-1]+(replace(p.quotes[-1],endpoints=1),))
    if field=='memory':p=replace(p,memory_bytes=0)
    if field=='properties':p=replace(p,properties=())
    if field=='precision':p=replace(p,question=replace(p.question,precision=999))
    if field=='forced':p=replace(p,forced='unreserved')
    p=replace(p,fingerprint=C.digest(p.identity()))
    with pytest.raises(ValueError):execute(f,p)


def test_binding_roundtrip_and_source_mutation():
    m=fixture();f=C.recognize(m);p=compile(f);p2=Plan.from_record(json.loads(json.dumps(p.record())))
    assert p==p2 and execute(f,p)==execute(f,p2)
    m['factors'][0]['values']=[F(9,10),F(1,10)]
    with pytest.raises(ValueError):execute(C.recognize(m),p)


def test_source_query_price_and_old_order_preserved():
    f=C.recognize(fixture());p=compile(f);old=prior_compile(f)
    assert p.actions[:-1]==old.actions and [asdict(x) for x in p.quotes[:-1]]==[asdict(x) for x in old.quotes]
    small=compile(f,[(0,1)],forced='three');allp=compile(f,forced='three')
    a=three.execute(f,small);b=three.execute(f,allp)
    assert a['normalizer']==b['normalizer']
    assert a['work']['visits'].get('prefix_state_visits',0)==0<b['work']['visits']['prefix_state_visits']


def test_remaining_budget_and_unreserved_action():
    quotes=(Quote('rare',60,1,True,'ADMITTED'),Quote('findings',80,1,True,'ADMITTED'),Quote('three',30,1,True,'ADMITTED'))
    assert path(quotes,140,None)==('rare','findings')
    assert path(quotes,170,None)==('rare','findings','three')
    f=C.recognize(fixture());p=compile(f,forced='rare')
    with pytest.raises(ValueError,match='reserved'):three.execute(f,p)


def test_workspace_deadline_and_empty_global_obligation():
    f=C.recognize(fixture());p=compile(f,memory_bytes=0,forced='three');assert not p.actions
    assert execute(f,p)['outcome']=='NO_ADMITTED_PATH'
    with pytest.raises(C.Refused,match='DEADLINE'):three.execute(f,compile(f,forced='three'),deadline=0)
    f=C.recognize(fixture(observed=0,deterministic=True));d=execute(f,compile(f,[],forced='three'))
    assert d['outcome']=='ZERO_EVIDENCE' and not d['positive_mass_witness']

@pytest.mark.parametrize('after',[1,3,9,20,25])
def test_interrupted_spend(monkeypatch,after):
    f=C.recognize(fixture());p=compile(f,forced='three');calls=0;ledger={}
    def stop(deadline):
        nonlocal calls
        calls+=1
        if calls==after:raise C.Refused('DEADLINE')
    monkeypatch.setattr(three,'poll',stop)
    with pytest.raises(C.Refused):three.execute(f,p,ledger=ledger)
    assert sum(ledger.get('arithmetic',{}).values())<=p.quotes[-1].endpoints


def test_cancellation_and_range_refuse(monkeypatch):
    tiny=F(1,1<<350)
    m=dict(cards=[2,2],factors=[dict(scope=(0,),values=[F(1,2),F(1,2)]),dict(scope=(1,0),values=[1-tiny,1-tiny,tiny,tiny])],evidence={1:1})
    f=C.recognize(m)
    with pytest.raises(C.Refused,match='NUMERIC'):three.execute(f,compile(f,forced='three'))
    original=three.Arithmetic.__init__
    def narrow(self,*args):
        original(self,*args);self.d.emin=-5;self.u.emin=-5
    monkeypatch.setattr(three.Arithmetic,'__init__',narrow)
    f=C.recognize(fixture());ledger={}
    with pytest.raises(C.Refused,match='NUMERIC'):three.execute(f,compile(f,forced='three'),ledger=ledger)
    assert sum(ledger['arithmetic'].values())>0

@pytest.mark.parametrize('failure',['NUMERIC: injected','DEADLINE'])
def test_first_publication_survives_new_refusal(monkeypatch,failure):
    f=C.recognize(fixture());p=compile(f,[(0,1),(3,0)]);z,ns=oracle(fixture());x=ns[0,1]/z
    row=dict(variable=0,state=1,lo=str(x),hi=str(x),point=str(x),guarantee='EXACT')
    monkeypatch.setattr(C,'execute',lambda *a,**k:dict(outcome='PARTIAL',answers=[row],positive_mass_witness=True,work={'arithmetic':{'add':2}}))
    monkeypatch.setattr(findings,'execute',lambda *a,**k:dict(outcome='UNCERTIFIED',answers=[],positive_mass_witness=False,work={'arithmetic':{'add':3}}))
    def fail(*a,ledger=None,**kw):ledger['arithmetic']={'multiply':5};raise C.Refused(failure)
    monkeypatch.setattr(three,'execute',fail);commits=[];d=execute(f,p,on_commit=lambda x:commits.append(deepcopy(x)))
    assert d['outcome']=='PARTIAL' and d['answers']==[dict(row,method='rare')] and d['work']['endpoint_operations']==10
    assert any(x['phase']=='before three' and x['answers'] for x in commits)

@pytest.mark.parametrize('method',['add','sub','mul','div'])
@pytest.mark.parametrize('endpoint',['lower','upper'])
def test_repaired_pair_charges_exact_failed_calls(method,endpoint):
    a=three.Arithmetic(280,10000)
    class Fail:
        def __getattr__(self,name):
            def raise_error(*args):raise C.G.UnderflowResultError('injected')
            return raise_error
    if endpoint=='lower':a.d=Fail()
    else:a.u=Fail()
    with pytest.raises(C.G.UnderflowResultError):getattr(a,method)(a.one,a.one)
    assert a.total==sum(a.counts.values())==(1 if endpoint=='lower' else 2)


def test_repaired_arithmetic_identical_to_frozen_primitives():
    a=three.Arithmetic(280,100000);b=C.Arithmetic(280)
    for x,y in [(F(7,11),F(3,17)),(F(1,2**350),F(1,3)),(F(0),F(1)),(F(1),F(1))]:
        ax,ay=a.value(x),a.value(y);bx,by=b.value(x),b.value(y)
        for method in ('add','mul','div'):
            assert getattr(a,method)(ax,ay)==getattr(b,method)(bx,by)
        assert a.sub(ax,ay,nonnegative=False)==b.sub(bx,by,nonnegative=False)
    assert a.counts==b.counts and a.total==sum(b.counts.values())

@pytest.mark.parametrize('observed',[None,0,1])
def test_four_random_causes_against_original_tables(observed):
    m=mandatory(4)
    for i in range(4):
        p=F(i+1,100);m['factors'][i]['values']=[1-p,p]
        m['factors'][4+i]['values']=[F(3,4),F(1,4),F(1,4),F(3,4)]
    if observed is not None:m['evidence'][0]=observed
    f=C.recognize(m);d=three.execute(f,compile(f,forced='three'));z,ns=oracle(m);z3,_=oracle(m,3)
    assert d['outcome']=='COMPLETE'
    assert rational(d['retained_normalizer'][0])<=z3<=rational(d['retained_normalizer'][1])
    for r in d['answers']:assert F(r['lo'])<=ns[r['variable'],r['state']]/z<=F(r['hi'])
