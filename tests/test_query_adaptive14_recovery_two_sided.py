"""Independent primary-work bounds and real incumbent execution without shared setup.

Bounds constrain the named four-category heuristic only, never workspace,
whole-construction cost, elapsed time, or numerical correctness.
"""
from copy import deepcopy
from fractions import Fraction as F
from types import SimpleNamespace

import pytest

from pgm.algorithms.block import integrated as I
from pgm.algorithms.block import recovery_plan as R
from pgm.algorithms.block import recovery_work as W
from pgm.algorithms.quotient import coarse_envelope as CE
from pgm.planning.computation import compile_bucket_program
from test_query_adaptive14_recovery_indexed import RecordingBudget, OversizedBeforeIteration, reference_shared_work
from test_query_adaptive14_recovery_plan import fixture, prepare, materialize, values, chain_oracle


def shared_bound(cards,boundary,order,scopes):
    union=set().union(*(set(scope) for scope in scopes)) if scopes else set()
    return W.shared_forward_lower_bound(cards,boundary,order,union)


@pytest.mark.parametrize('cards,scopes,order,targets,boundary',[
    ((2,3,5),[(0,1),(1,2),(0,),()],(1,0),(0,),(2,)),
    ((1,2,3,5),[(),(0,),(0,1),(2,),()],(2,0,1),(0,2),(3,)),
    ((2,3,5),[(0,),(0,),(),(1,),()],(0,1),(1,),(2,)),
    ((2,3,5),[(0,)],(1,0),(0,),(2,)),
    ((1,1,1),[(0,1,2)],(2,0,1),(1,),()),
])
@pytest.mark.parametrize('reversed_sources',[False,True])
def test_forward_bound_is_componentwise_below_frozen_exact_shared_counts(cards,scopes,order,targets,boundary,reversed_sources):
    if reversed_sources:scopes=list(reversed(scopes))
    restricted=[tuple(v for v in scope if v not in boundary) for scope in scopes]
    program=compile_bucket_program(restricted,cards,order,targets)
    rows=1
    for v in boundary:rows*=cards[v]
    exact=reference_shared_work(program,cards,rows)
    lower=shared_bound(cards,boundary,order,scopes)
    present=set().union(*(set(scope) for scope in restricted)) & set(order)
    assert lower['schema']=='shared-recovery-lower-bound-1' and lower['kind']=='LOWER_BOUND'
    assert lower['complete_model'] is False
    assert lower['primary_lower_counts']==dict(mul=rows*len(present),reduction_add=rows*sum(cards[v]-1 for v in present),div=0,ldexp=0)
    assert lower['declared_primary_lower_bound']==rows*sum(cards[v] for v in present)
    assert lower['declared_primary_lower_bound']<=exact['declared_primary_cost']
    for key in W.PRIMARY_CATEGORIES:assert 0<=lower['primary_lower_counts'][key]<=exact['primary_counts'][key]
    assert not any('memory' in key or 'workspace' in key or 'reserve' in key for key in lower)


def test_singleton_joint_factor_disproves_one_extra_primary_operation_per_forward_variable():
    n=8;cards=(1,)*n;order=tuple(range(n));scopes=[order]
    program=compile_bucket_program(scopes,cards,order,(n-1,))
    exact=reference_shared_work(program,cards,1)
    # A source rescale, n forward rescales, root/adjoint work and one requested
    # numerator give n+7. exp2 belongs to auxiliary work, not primary ldexp.
    assert exact['declared_primary_cost']==15
    assert sum(card+1 for card in cards)==16>exact['declared_primary_cost']
    lower=shared_bound(cards,(),order,scopes)
    assert lower['declared_primary_lower_bound']==8
    assert lower['primary_lower_counts']==dict(mul=8,reduction_add=0,div=0,ldexp=0)


def test_factorless_order_variables_and_duplicate_membership_do_not_inflate_bound():
    first=W.shared_forward_lower_bound((2,7,3),(2,),(1,0),(0,2))
    duplicate=W.shared_forward_lower_bound((2,7,3),(2,),(1,0),(0,2,0,2))
    assert first==duplicate
    assert first['declared_primary_lower_bound']==6
    empty=W.shared_forward_lower_bound((2,7,3),(2,),(1,0),())
    assert empty['declared_primary_lower_bound']==0
    assert empty['primary_lower_counts']=={key:0 for key in W.PRIMARY_CATEGORIES}


@pytest.mark.parametrize('cards,boundary,order,union',[
    ((2,0),(),(0,1),(0,1)), ((2,False),(),(0,1),(0,1)),
    ((2,3),(),(0,),(0,2)), ((2,3),(),(0,),(0,1)),
    ((2,3),(1,),(0,),(False,1)), ((2,3),(0,),(0,1),(0,1)),
    ((2,3),(),(0,0),(0,)), ((2,3),(1,1),(0,),(0,1)),
])
def test_invalid_cardinality_or_source_scope_refuses_before_pricing(cards,boundary,order,union):
    with pytest.raises(W.WorkRefused):W.shared_forward_lower_bound(cards,boundary,order,union)


@pytest.mark.parametrize('field',['cards','boundary','order','union'])
def test_shared_bound_admits_raw_sequence_lengths_before_copying(field):
    args=[(2,3),(1,),(0,),(0,1)]
    args[['cards','boundary','order','union'].index(field)]=OversizedBeforeIteration([0])
    with pytest.raises(W.WorkRefused):W.shared_forward_lower_bound(*args)


@pytest.mark.parametrize('cards,boundary,order,union',[
    (((1<<62),4,2),(0,1),(2,),(2,)),       # boundary product overflow
    (((1<<62),(1<<62)),(),(0,1),(0,1)),   # sum overflow
    (((1<<62),2),(1,),(0,),(0,)),         # scaled forward sum overflow
])
def test_every_stage_of_shared_bound_remains_inside_the_63_bit_count_domain(cards,boundary,order,union):
    with pytest.raises(W.WorkRefused):W.shared_forward_lower_bound(cards,boundary,order,union)


def test_shared_bound_polls_the_existing_owner_without_restarting_its_deadline():
    class Expired(Exception):pass
    def poll():raise Expired('same owner cutoff')
    with pytest.raises(Expired,match='same owner cutoff'):
        W.shared_forward_lower_bound((2,3),(1,),(0,),(0,1),poll=poll)


@pytest.mark.parametrize('n',[16,128])
def test_last_target_materializes_exact_incumbent_without_constructing_shared(n,monkeypatch):
    data=fixture(n);target=n+2;budget=RecordingBudget(128<<20)
    budget.charge(4096,'already owned caller state')
    legacy=W.legacy_work;calls=[]
    def counted(*args,**kwargs):
        calls.append(args[1]);return legacy(*args,**kwargs)
    monkeypatch.setattr(W,'legacy_work',counted)
    monkeypatch.setattr(I,'SharedBlock',lambda *a,**k:pytest.fail('settled incumbent constructed a shared kernel'))
    plan,_=prepare(data,[target],budget=budget,retained_byte_cap=32<<20,bound_first=True)
    try:
        comparison=plan.comparison;lower=comparison['shared_lower_bound'];decision=R.common_core_decision(plan)
        assert len(calls)==1 and tuple(calls[0])==(target,)
        assert comparison['exact_legacy_inspection']=='COMPLETED'
        assert comparison['exact_shared_inspection']=='SKIPPED_INCUMBENT_BOUND'
        assert comparison['legacy_lower_bound']['guaranteed_replay_eliminations']==0
        assert comparison['legacy']['declared_primary_cost']==14
        assert lower['input_fingerprint']==plan.demand.input_fingerprint
        assert lower['declared_primary_lower_bound']==4*n
        assert plan.shared is None and comparison['shared'] is None
        assert comparison['shared_reserved_bytes']==comparison['shared_program_bytes']==0
        assert decision['proposed']==R.ALIGNED and decision['legacy_score']==14
        assert decision['shared_score'] is None and decision['shared_score_lower_bound']==4*n
        assert decision['legacy_score_lower_bound']==10
        assert decision['complete_model'] is decision['elapsed_time_guarantee'] is decision['componentwise_dominance_claim'] is False
        exact=chain_oracle(n);before=budget.live
        with materialize(plan,R.ALIGNED) as artifact:
            assert artifact.representation==R.ALIGNED and artifact.record['completed'] is True
            assert artifact.record['completed_targets']==1 and artifact.record['legacy_query_work']==0
            assert artifact.record['completed_boundary_rows']==2 and artifact.record['table_entries_written']==4
            assert artifact.demand.columns==((target,0),(target,1))
            allowance=F(artifact.record['response_error_bound'])
            for row in range(2):
                for column,coordinate in enumerate(artifact.demand.columns):
                    normalized=float(values(artifact)[row,column])/float(data['block'].M.reshape(-1)[row])
                    assert abs(F(normalized)-exact[row][coordinate])<=allowance
        assert budget.live==before
        assert not any(event[0]=='charge' and 'shared source copies' in event[2] for event in budget.events)
    finally:plan.close()
    assert budget.live==4096


def test_private_default_still_builds_both_exact_forecasts(monkeypatch):
    constructor=I.SharedBlock;calls=[]
    def counted(*args,**kwargs):calls.append(True);return constructor(*args,**kwargs)
    monkeypatch.setattr(I,'SharedBlock',counted)
    plan,budget=prepare(fixture(16),[18])
    try:
        decision=R.common_core_decision(plan)
        assert calls==[True] and plan.shared is not None
        assert decision['legacy_score']==14 and decision['shared_score']==402
        assert decision['shared_score_lower_bound'] is None
        assert decision['legacy_score_lower_bound'] is None
        with materialize(plan,'automatic') as artifact:assert artifact.representation==R.ALIGNED
    finally:plan.close()
    assert budget.live==0


def test_nonzero_legacy_replays_keep_shared_first_order(monkeypatch):
    data=fixture(16);events=[];legacy=W.legacy_work;constructor=I.SharedBlock
    def inspect(*args,**kwargs):events.append('legacy');return legacy(*args,**kwargs)
    def construct(*args,**kwargs):events.append('shared');return constructor(*args,**kwargs)
    monkeypatch.setattr(W,'legacy_work',inspect);monkeypatch.setattr(I,'SharedBlock',construct)
    plan,budget=prepare(data,bound_first=True)
    try:
        assert plan.comparison['legacy_lower_bound']['guaranteed_replay_eliminations']>0
        assert events==['shared','legacy']
        assert R.common_core_decision(plan)['proposed']==R.CONDITIONAL
        assert plan.comparison['legacy']['declared_primary_cost']==2264
        assert plan.comparison['shared']['declared_primary_cost']==1174
    finally:plan.close()
    assert budget.live==0


def test_empty_demand_runs_neither_bound_nor_exact_pricing_nor_shared_constructor(monkeypatch):
    data=fixture(3)
    def forbidden(*args,**kwargs):pytest.fail('empty demand invoked recovery pricing/construction')
    monkeypatch.setattr(W,'shared_forward_lower_bound',forbidden)
    monkeypatch.setattr(W,'legacy_work',forbidden);monkeypatch.setattr(I,'SharedBlock',forbidden)
    plan,budget=prepare(data,[],bound_first=True)
    try:
        assert R.common_core_decision(plan)['proposed']==R.NONE
        with materialize(plan,'automatic') as artifact:
            assert artifact.representation==R.NONE and artifact.record['table_entries_written']==0
    finally:plan.close()
    assert budget.live==0


def incumbent_bound_plan(shared_minimum,legacy_score=14):
    # A synthetic exact incumbent record isolates the tie rule while the
    # competing lower record comes from the real scope/cardinality helper.
    lower=W.shared_forward_lower_bound((shared_minimum,),(),(0,),(0,))
    lower.update(input_fingerprint='a'*64,demand_fingerprint='b'*64)
    legacy=dict(primary_counts=dict(mul=legacy_score,reduction_add=0,div=0,ldexp=0),declared_primary_cost=legacy_score)
    legacy_minimum=dict(schema='legacy-recovery-lower-bound-1',kind='LOWER_BOUND',
        primary_lower_counts=dict(mul=8,reduction_add=0,div=0,ldexp=2),declared_primary_lower_bound=10,
        guaranteed_replay_eliminations=0,input_fingerprint='a'*64)
    return SimpleNamespace(demand=SimpleNamespace(targets=(0,),input_fingerprint='a'*64,fingerprint='b'*64,boundary_rows=1),shared=None,
        comparison=dict(operation_counts_admissible=True,strictly_positive_inputs=True,legacy=legacy,shared=None,
            legacy_lower_bound=legacy_minimum,shared_lower_bound=lower,exact_legacy_inspection='COMPLETED',
            exact_shared_inspection='SKIPPED_INCUMBENT_BOUND'))


@pytest.mark.parametrize('shared_minimum',[14,15])
def test_incumbent_bound_accepts_equality_and_strictly_larger_shared_minimum(shared_minimum):
    decision=R.common_core_decision(incumbent_bound_plan(shared_minimum))
    assert decision['proposed']==R.ALIGNED and decision['legacy_score']==14
    assert decision['shared_score'] is None and decision['shared_score_lower_bound']==shared_minimum
    assert decision['legacy_score_lower_bound']==10
    assert not decision['complete_model'] and not decision['elapsed_time_guarantee']


@pytest.mark.parametrize('mutation',['input','demand','schema','kind','sum','boolean_count','overflow','missing_legacy',
                                    'not_exact_legacy','nonzero_legacy_eliminations','boolean_legacy_eliminations','missing_shared_bound','missing_legacy_bound','boundary','inconclusive'])
def test_skipped_shared_construction_cannot_claim_unbound_or_inconclusive_evidence(mutation):
    plan=incumbent_bound_plan(14);lower=plan.comparison['shared_lower_bound']
    if mutation=='input':lower['input_fingerprint']='c'*64
    elif mutation=='demand':lower['demand_fingerprint']='c'*64
    elif mutation=='schema':lower['schema']='other'
    elif mutation=='kind':lower['kind']='EXACT'
    elif mutation=='sum':lower['declared_primary_lower_bound']+=1
    elif mutation=='boolean_count':lower['primary_lower_counts']['mul']=False
    elif mutation=='overflow':lower['primary_lower_counts']['mul']=1<<63
    elif mutation=='missing_legacy':plan.comparison['legacy']=None
    elif mutation=='not_exact_legacy':plan.comparison['exact_legacy_inspection']='REFUSED'
    elif mutation=='nonzero_legacy_eliminations':plan.comparison['legacy_lower_bound']['guaranteed_replay_eliminations']=1
    elif mutation=='boolean_legacy_eliminations':plan.comparison['legacy_lower_bound']['guaranteed_replay_eliminations']=False
    elif mutation=='missing_legacy_bound':plan.comparison['legacy_lower_bound']=None
    elif mutation=='boundary':lower['boundary_rows']=2
    elif mutation=='missing_shared_bound':plan.comparison['shared_lower_bound']=None
    else:
        lower['primary_lower_counts']['reduction_add']=12;lower['declared_primary_lower_bound']=13
    with pytest.raises(R.RecoveryRefused) as refused:R.common_core_decision(plan)
    assert refused.value.kind=='BINDING'


def test_natural_inconclusive_bound_constructs_shared_without_repeating_exact_legacy_pricing(monkeypatch):
    data=fixture(3);events=[];legacy=W.legacy_work;constructor=I.SharedBlock
    def inspect(*args,**kwargs):events.append('legacy');return legacy(*args,**kwargs)
    def construct(*args,**kwargs):events.append('shared');return constructor(*args,**kwargs)
    monkeypatch.setattr(W,'legacy_work',inspect);monkeypatch.setattr(I,'SharedBlock',construct)
    plan,budget=prepare(data,[5],bound_first=True)
    try:
        assert events==['legacy','shared']
        comparison=plan.comparison;decision=R.common_core_decision(plan)
        assert comparison['legacy_lower_bound']['guaranteed_replay_eliminations']==0
        assert comparison['shared_lower_bound']['declared_primary_lower_bound']==12
        assert comparison['exact_legacy_inspection']==comparison['exact_shared_inspection']=='COMPLETED'
        assert decision['legacy_score']==14 and decision['shared_score']==90
        assert decision['shared_score_lower_bound']==12 and decision['proposed']==R.ALIGNED
    finally:plan.close()
    assert budget.live==0


@pytest.mark.parametrize('missing',['legacy','shared'])
def test_missing_cheap_evidence_falls_back_without_double_inspection(missing,monkeypatch):
    data=fixture(16);events=[];legacy=W.legacy_work;constructor=I.SharedBlock
    def unavailable(*args,**kwargs):raise W.WorkRefused('controlled lower-bound refusal')
    def inspect(*args,**kwargs):events.append('legacy');return legacy(*args,**kwargs)
    def construct(*args,**kwargs):events.append('shared');return constructor(*args,**kwargs)
    monkeypatch.setattr(W,'legacy_work',inspect);monkeypatch.setattr(I,'SharedBlock',construct)
    monkeypatch.setattr(W,'LegacyLowerBound' if missing=='legacy' else 'shared_forward_lower_bound',unavailable)
    plan,budget=prepare(data,[18],bound_first=True)
    try:
        assert events==['shared','legacy']
        assert plan.comparison[missing+'_lower_bound'] is None
        assert plan.comparison['exact_shared_inspection']==plan.comparison['exact_legacy_inspection']=='COMPLETED'
        assert R.common_core_decision(plan)['legacy_score']==14
        assert R.common_core_decision(plan)['shared_score']==402
    finally:plan.close()
    assert budget.live==0


def test_zero_source_cannot_use_positive_path_bound_to_skip_shared_inspection(monkeypatch):
    data=fixture(3,zero=True);constructor=I.SharedBlock;calls=[]
    def construct(*args,**kwargs):calls.append(True);return constructor(*args,**kwargs)
    monkeypatch.setattr(I,'SharedBlock',construct)
    plan,budget=prepare(data,[5],bound_first=True)
    try:
        assert calls==[True]
        assert plan.comparison['strictly_positive_inputs'] is False
        assert plan.comparison['operation_counts_admissible'] is False
        assert plan.comparison['exact_shared_inspection']!='SKIPPED_INCUMBENT_BOUND'
        assert R.common_core_decision(plan)['proposed']==R.ALIGNED
    finally:plan.close()
    assert budget.live==0


def test_shared_lower_bound_scratch_is_admitted_before_helper_and_failure_releases_owner(monkeypatch):
    data=fixture(3)
    class RefuseUnion(RecordingBudget):
        def charge(self,n,what):
            if what=='temporary recovery shared lower-bound source union':
                raise CE.Refused('MEMORY','controlled shared-bound scratch admission')
            return super().charge(n,what)
    budget=RefuseUnion(64<<20);budget.charge(4096,'already owned caller state')
    monkeypatch.setattr(W,'shared_forward_lower_bound',lambda *a,**k:pytest.fail('unadmitted shared bound'))
    with pytest.raises(CE.Refused) as refused:prepare(data,[5],budget=budget,bound_first=True)
    assert refused.value.kind=='MEMORY' and budget.live==4096


def test_deadline_in_shared_bound_does_not_construct_or_price_another_route(monkeypatch):
    data=fixture(3);clock={'now':100.0};budget=RecordingBudget(64<<20)
    budget.charge(4096,'already owned caller state');helper=W.shared_forward_lower_bound;hits=[]
    def expire(*args,**kwargs):
        hits.append(budget.live);assert budget.live>4096
        clock['now']=101.0
        return helper(*args,**kwargs)
    monkeypatch.setattr(I,'tnow',lambda:clock['now'])
    monkeypatch.setattr(W,'shared_forward_lower_bound',expire)
    monkeypatch.setattr(W,'legacy_work',lambda *a,**k:pytest.fail('expired bound priced legacy'))
    monkeypatch.setattr(I,'SharedBlock',lambda *a,**k:pytest.fail('expired bound constructed shared'))
    with pytest.raises(R.RecoveryRefused) as refused:
        prepare(data,[5],budget=budget,deadline=101.0,bound_first=True)
    assert refused.value.kind=='DEADLINE' and len(hits)==1 and budget.live==4096


@pytest.mark.parametrize('failure',['memory','deadline','source','query','demand'])
def test_early_incumbent_still_enforces_materialization_owner_and_bindings(failure,monkeypatch):
    data=fixture(16);budget=RecordingBudget(64<<20);budget.charge(4096,'already owned caller state')
    monkeypatch.setattr(I,'SharedBlock',lambda *a,**k:pytest.fail('settled incumbent constructed shared'))
    plan,_=prepare(data,[18],budget=budget,bound_first=True);before=budget.live
    try:
        overrides={}
        if failure=='memory':plan.retained_byte_cap=1
        elif failure=='deadline':monkeypatch.setattr(I,'tnow',lambda:plan.deadline)
        elif failure=='source':plan.factors[0].R+=1
        elif failure=='query':overrides['query_fingerprint']='0'*64
        else:overrides['demand_fingerprint']='0'*64
        with pytest.raises(R.RecoveryRefused):materialize(plan,R.ALIGNED,**overrides)
        assert budget.live==before
    finally:plan.close()
    assert budget.live==4096


def test_exact_legacy_refusal_is_not_retried_or_replaced_by_lower_bound_workspace(monkeypatch):
    data=fixture(16);calls=[];constructor=I.SharedBlock
    def refuse(*args,**kwargs):calls.append('legacy');raise W.WorkRefused('controlled exact legacy refusal')
    def construct(*args,**kwargs):calls.append('shared');return constructor(*args,**kwargs)
    monkeypatch.setattr(W,'legacy_work',refuse);monkeypatch.setattr(I,'SharedBlock',construct)
    plan,budget=prepare(data,[18],bound_first=True)
    try:
        assert calls==['legacy','shared']
        assert plan.comparison['exact_legacy_inspection']=='REFUSED'
        assert plan.comparison['legacy'] is None
        assert plan.comparison['exact_shared_inspection']=='COMPLETED'
        before=budget.live
        with pytest.raises(R.RecoveryRefused) as refused:materialize(plan,R.ALIGNED)
        assert refused.value.kind=='INCOMPARABLE' and budget.live==before
    finally:plan.close()
    assert budget.live==0


def test_inconclusive_then_shared_refusal_preserves_exact_incumbent_and_releases_temporary_owner(monkeypatch):
    data=fixture(3);budget=RecordingBudget(64<<20);budget.charge(4096,'already owned caller state')
    events=[];legacy=W.legacy_work
    def inspect(*args,**kwargs):events.append('legacy');return legacy(*args,**kwargs)
    def refuse(*args,**kwargs):events.append('shared');raise I.RangeRefused('controlled optional range refusal')
    monkeypatch.setattr(W,'legacy_work',inspect);monkeypatch.setattr(I,'SharedBlock',refuse)
    plan,_=prepare(data,[5],budget=budget,bound_first=True)
    try:
        assert events==['legacy','shared']
        assert plan.comparison['exact_legacy_inspection']=='COMPLETED'
        assert plan.comparison['exact_shared_inspection']=='REFUSED'
        assert plan.comparison['legacy']['declared_primary_cost']==14
        assert plan.shared is None and plan.comparison['shared_reserved_bytes']==0
        before=budget.live
        with materialize(plan,R.ALIGNED) as artifact:assert artifact.record['completed'] is True
        assert budget.live==before
    finally:plan.close()
    assert budget.live==4096
