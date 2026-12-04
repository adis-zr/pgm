"""Independent correctness and ownership gates for complete-plan competition."""
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
from math import inf
import time
import pytest
from test_promedas23 import model, oracle
from pgm.algorithms.block import signed_evidence as S
from pgm.planning.evidence import _digest
from pgm.planning.features import inspect_model
from pgm.planning.problem import QueryProblem
from pgm.model import load_bound
from pgm.contracts import InferenceRequest
from pgm.backends.base import AdapterContext


def source(tmp_path, m):
    p=tmp_path/'case.uai'; fs=m['factors']
    p.write_text('MARKOV\n'+str(len(m['cards']))+'\n'+' '.join(map(str,m['cards']))+'\n'+str(len(fs))+'\n'+
      '\n'.join(str(len(f['scope']))+' '+' '.join(map(str,f['scope'])) for f in fs)+'\n'+
      '\n'.join(str(len(f['values']))+'\n'+' '.join(map(str,f['values'])) for f in fs)+'\n')
    e=m['evidence'];p.with_suffix('.uai.evid').write_text(str(len(e))+' '+' '.join(f'{v} {a}' for v,a in e.items())+'\n')
    return p


@pytest.mark.parametrize('observed', [None,0,1])
@pytest.mark.parametrize('queries', [None,[],[(2,1)],[(3,0),(4,1)],[(5,1),(2,0)]])
def test_planned_executor_matches_independent_original_model(tmp_path,monkeypatch,observed,queries):
    from pgm.backends import block
    m=model(observed);p=source(tmp_path,m);b=load_bound(p);end=time.monotonic()+10
    meta=inspect_model(p,compete=True,requested_queries=queries,deadline=end)
    plan=meta['_signed_candidate'];request=InferenceRequest(p,queries=queries,mode='exact')
    problem=QueryProblem.from_metadata(meta,request,deadline=end,memory_bytes=3<<30)
    ctx=AdapterContext(deadline=end,epsilon=request.epsilon,delta=request.delta/2,seed=request.seed,
      memory_bytes=3<<30,mode='exact',structural_route='auto',configuration={'signed_evidence':plan['instructions']},
      policy='automatic',queries=problem.queries,problem=problem,request_delta=request.delta)
    def forbidden(*a,**k):raise AssertionError('executor selected a new computation')
    monkeypatch.setattr(block,'module',forbidden)
    monkeypatch.setattr('pgm.planning.evidence.compile_evidence_query',forbidden)
    result=block.run(b,ctx);z,nums=oracle(m)
    assert F(result['Z'])==z
    expected=set(q for q in problem.requested_coordinates if q[0] not in m['evidence'])
    assert {(r['var'],r['state']) for r in result['answers']}==expected
    for r in result['answers']:assert F(r['point'])==nums[r['var'],r['state']]/z and r['guarantee']=='EXACT'


@pytest.mark.parametrize('change',['source','coordinate','prefix','root','memory'])
def test_consumption_rejects_forged_instructions(change):
    p=S.recognize(model(),[(4,1),(2,0)],{},inf);packet=deepcopy(p.query_plan.packet())
    if change=='source':packet['source']='0'*64
    elif change=='coordinate':packet['coordinates']=((4,0),(2,0))
    elif change=='prefix':packet['prefixes']=((0,1,(4,)),)
    elif change=='root':packet['root_indices']=()
    else:
        wrong=replace(p.query_plan,descriptor_bytes=-1);wrong=replace(wrong,fingerprint=_digest(wrong.identity()))
        packet=wrong.packet()
    with pytest.raises(ValueError):S.recognize(model(),[(4,1),(2,0)],{},inf,query_instructions=packet)


def test_same_structure_different_measured_costs_can_change_choice(tmp_path):
    from pgm.policies.automatic import candidates
    p=source(tmp_path,model());r=InferenceRequest(p,queries=[(2,1)])
    meta=inspect_model(p,compete=True,requested_queries=r.queries,query_variables=(2,))
    meta['query_contract']={'requested_coordinates':1}
    # Force opposite timing observations, preserving model, query, plans and
    # all guarantees. Selection must use prices rather than a route priority.
    cheap=deepcopy(meta);cheap['_signed_candidate']['cost']['remaining_seconds']=0.000001
    expensive=deepcopy(meta);expensive['_signed_candidate']['cost']['remaining_seconds']=5
    assert candidates(cheap,r,10)[0]['backend']=='block'
    assert candidates(expensive,r,10)[0]['backend']=='structural'
    assert candidates(expensive,r,10)[0]['configuration']['native_exact']['support_scout'] is False
    assert candidates(expensive,r,10)[0]['configuration']['native_exact']['source_dag_fallback'] is False


def test_no_forecast_beneficiary_preserves_legacy_opportunity(tmp_path):
    from pgm.planning.competition import select
    p=source(tmp_path,model());r=InferenceRequest(p);meta=inspect_model(p,compete=True)
    old=[dict(backend='block',allowance_fraction=1.0)]
    assert select(meta,r,1e-9,old)==old


def test_interrupted_graph_search_retains_complete_signed_plan(tmp_path,monkeypatch):
    from pgm.planning import features
    from pgm.policies.automatic import candidates
    p=source(tmp_path,model());r=InferenceRequest(p)
    def interrupted(*a,**k):raise features.PlanningRefused('DEADLINE','injected graph search interruption')
    monkeypatch.setattr(features,'_forecast',interrupted)
    meta=inspect_model(p,compete=True)
    choices=candidates(meta,r,10)
    assert choices[0]['backend']=='block' and choices[0]['configuration']['signed_evidence']
    assert meta['complete_competition']['exploration']['fraction']==.25


def test_algebra_refusal_does_not_reject_the_task(tmp_path):
    m=model();m['factors'][3]['values'][0]=F(1,2)
    meta=inspect_model(source(tmp_path,m),compete=True)
    assert '_signed_candidate' not in meta
    assert meta['complete_competition']['status']=='NOT_APPLICABLE'


def test_global_zero_mass_remains_a_refusal_for_empty_question(tmp_path):
    from pgm.backends.signed import run
    p=source(tmp_path,model(1,True));b=load_bound(p);r=InferenceRequest(p,queries=[])
    meta=inspect_model(p,compete=True,requested_queries=[]);end=time.monotonic()+10
    problem=QueryProblem.from_metadata(meta,r,deadline=end,memory_bytes=3<<30)
    ctx=AdapterContext(deadline=end,epsilon=r.epsilon,delta=r.delta/2,seed=r.seed,memory_bytes=3<<30,
      mode='auto',structural_route='auto',policy='automatic',queries=problem.queries,problem=problem,request_delta=r.delta)
    result=run(b,ctx,problem,meta['_signed_candidate']['instructions'])
    assert result['outcome']=='ZERO_EVIDENCE' and result['answers']==[]


def test_unavoidable_cost_cannot_fund_extra_exploration():
    from pgm.planning.competition import exploration_budget, cost_record
    c=dict(estimate={'retained_bytes_estimate':1<<20},cost=cost_record(dict(
      startup_supervision_cleanup=.1,worker_source_parse=.01,checking_and_publication=.01,
      normalization_and_roots=.02,query_recovery=.02),1<<20))
    original=exploration_budget(c,10,3<<30)
    c['cost']['phases_seconds']['startup_supervision_cleanup']+=1
    c['cost']['phases_seconds']['checking_and_publication']+=1
    c['cost']['remaining_seconds']+=2
    assert exploration_budget(c,10,3<<30)==original==.01
    assert exploration_budget(c,.1,3<<30) is None
    assert exploration_budget(c,c['cost']['remaining_seconds'],3<<30)==0


@pytest.mark.parametrize('failure',['cost','memory'])
def test_unaffordable_signed_plan_does_not_veto_native_planning(tmp_path,monkeypatch,failure):
    from pgm.planning import competition
    original=competition.signed_candidate
    def unaffordable(*args,**kw):
        c=original(*args,**kw)
        if failure=='cost':c['cost']['remaining_seconds']=1e10
        else:c['estimate']['retained_bytes_estimate']=4<<30
        return c
    monkeypatch.setattr(competition,'signed_candidate',unaffordable)
    meta=inspect_model(source(tmp_path,model()),compete=True,deadline=time.monotonic()+2)
    assert meta['native_forecast'] is not None
    assert 'exploration_refusal' in meta['complete_competition']


def test_strict_exactness_vetoes_ineligible_enclosure_search(tmp_path,monkeypatch):
    from pgm.planning import features
    def forbidden(*a,**k):raise AssertionError('an enclosure cannot meet strict exactness')
    monkeypatch.setattr(features,'_forecast',forbidden)
    meta=inspect_model(source(tmp_path,model()),compete=True,mode='exact')
    assert meta['_signed_candidate']['status']=='PLANNED'
    assert meta['complete_competition']['exploration']['contract_veto']


def test_existing_forest_fast_path_is_preserved(tmp_path):
    from pgm.policies.automatic import candidates
    m=dict(cards=[2],evidence={},factors=[dict(scope=(0,),values=[F(1,3),F(2,3)])])
    p=source(tmp_path,m);r=InferenceRequest(p);meta=inspect_model(p,compete=True)
    assert '_signed_candidate' not in meta
    assert candidates(meta,r,10)[0]['backend']=='structural'
    assert 'native_exact' not in (candidates(meta,r,10)[0].get('configuration') or {})
