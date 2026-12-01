"""Completed hash-scan positivity reuse, with a frozen independent digest oracle.

Only the duplicate validation scan may disappear. Raw-byte/layout binding,
full nonnegative/range validation and later materialization rechecks remain.
"""
from copy import deepcopy
from fractions import Fraction as F
from types import SimpleNamespace
import hashlib
import json
import math

import numpy as np
import pytest

from pgm.algorithms.block import integrated as I
from pgm.algorithms.block import recovery_plan as R
from pgm.algorithms.quotient import coarse_envelope as CE
from test_query_adaptive14_recovery_indexed import RecordingBudget
from test_query_adaptive14_recovery_plan import fixture, prepare, materialize

REFERENCE_COMMIT = '9cc19d82c20d81182e642f08c82e94c9e498ba78'
REFERENCE_HASH_FUNCTIONS_SHA256 = 'a795be38bba0d4a28e2dae0084fbfde40b60c6dc7b161b314ff7ff25954c45ff'

def reference_json_hash(value):
    return hashlib.sha256(json.dumps(value, separators=(",", ":"), sort_keys=True).encode()).hexdigest()

def reference_ft_hash(ft, clock, cards):
    clock.poll("recovery table binding")
    if not isinstance(ft.M, np.ndarray) or ft.M.dtype != np.dtype("float64"):
        raise R.RecoveryRefused("BINDING", "recovery requires binary64 input tables")
    if not ft.M.flags.c_contiguous:
        raise R.RecoveryRefused("UNSUPPORTED", "optional recovery binding requires contiguous input tables")
    if (any(type(v) is not int or not 0 <= v < len(cards) for v in ft.scope)
            or tuple(sorted(set(ft.scope))) != tuple(ft.scope)
            or ft.M.shape != tuple(cards[v] for v in ft.scope)
            or type(ft.e) is not int or abs(ft.e) >= 1 << 50
            or type(ft.R) is not int or not 0 <= ft.R <= I.RANGE_BUDGET
            or not isinstance(ft.rho, F) or ft.rho < 0):
        raise R.RecoveryRefused("BINDING", "recovery factor axes, shape or enclosure metadata are invalid")
    smallest, largest = math.inf, 0.0
    for index, value in enumerate(ft.M.flat):
        value = float(value)
        if not math.isfinite(value) or value < 0:
            raise R.RecoveryRefused("BINDING", "recovery factors must have finite nonnegative mantissas")
        if value > 0:
            smallest, largest = min(smallest, value), max(largest, value)
        if index % 1024 == 0:
            clock.poll("recovery mantissa validation")
    if largest and (not 1 <= largest < 2 or smallest < math.ldexp(1.0, -ft.R)):
        raise R.RecoveryRefused("BINDING", "recovery mantissa scaling/range witness is invalid")
    digest = hashlib.sha256()
    digest.update(json.dumps((tuple(ft.scope), tuple(ft.M.shape), int(ft.e),
                              str(ft.rho), ft.R, tuple(ft.interior), sorted(ft.facs)),
                             separators=(",", ":")).encode())
    raw = memoryview(ft.M).cast("B")
    for start in range(0, len(raw), 65536):
        clock.poll("recovery table digest")
        digest.update(raw[start:start + 65536])
    return digest.hexdigest()

def reference_input_hash(block, factors, targets, trace_ft, trace_var, step_of, clock, cards,
                *, snapshot_observer=None):
    memo = {}

    def table(ft):
        key = id(ft)
        if key not in memo:
            memo[key] = reference_ft_hash(ft, clock, cards)
        return memo[key]

    records = [table(block), [table(f) for f in factors]]
    for x in targets:
        clock.poll("recovery trace binding")
        at = step_of[x]
        if snapshot_observer is None:
            snapshot = [table(f) for f in trace_ft[at] if f.facs <= block.facs]
        else:
            snapshot = []
            union = set()
            for index, f in enumerate(trace_ft[at]):
                if index % 256 == 0:
                    clock.poll("legacy lower-bound snapshot union")
                if f.facs <= block.facs:
                    snapshot.append(table(f))
                    union.update(f.scope)
            if snapshot_observer(x, union) is False:
                snapshot_observer = None
        later = [(step_of[u], trace_var[step_of[u]]) for u in block.interior if step_of[u] > at]
        records.append((x, at, snapshot, sorted(later)))
    return reference_json_hash(records)


class Clock:
    def __init__(self,fail_digest=None):
        self.events=[];self.digests=0;self.fail_digest=fail_digest
    def poll(self,where):
        self.events.append(where)
        if where=='recovery table digest':
            self.digests+=1
            if self.digests==self.fail_digest:raise R.RecoveryRefused('DEADLINE','controlled later table digest')


class ScannedArray(np.ndarray):
    """Keep real ndarray buffers while observing actual Python flat iteration."""
    def __new__(cls,array):
        obj=np.asarray(array,dtype=np.float64).view(cls)
        obj.scans={'iterations':0,'items':0}
        return obj
    def __array_finalize__(self,parent):
        self.scans=getattr(parent,'scans',{'iterations':0,'items':0})
    @property
    def flat(self):
        iterator=np.ndarray.flat.__get__(self)
        def scan():
            self.scans['iterations']+=1
            for value in iterator:
                self.scans['items']+=1
                yield value
        return scan()


def table(scope,cards,*,facs=(0,),inside=(),entries=None):
    shape=tuple(cards[v] for v in scope)
    array=np.full(shape,1.5,dtype=np.float64) if entries is None else np.asarray(entries,dtype=np.float64).reshape(shape)
    return SimpleNamespace(scope=tuple(scope),M=array,e=0,rho=F(0),R=2,interior=tuple(inside),facs=frozenset(facs))


def layout():
    cards=(2,2,2)
    block=table((2,),cards,facs=(0,1,2),inside=(0,1))
    first=table((0,2),cards,facs=(0,))
    second=table((1,),cards,facs=(1,))
    scalar=table((),cards,facs=(2,))
    # This eligible retained FT contains an unrequested variable and appears
    # only in snapshots. Its value validity must still be checked and bound.
    retained=table((1,2),cards,facs=(1,))
    excluded=SimpleNamespace(facs=frozenset({99}),scope=(1,))  # deliberately no table
    factors=[first,second,scalar,first]
    trace=[[first,second,scalar,retained,excluded,retained],[retained,scalar,first,excluded]]
    return dict(block=block,factors=factors,targets=(0,1),trace_ft=trace,trace_var=(0,1),step_of={0:0,1:1},cards=cards),retained


def unique_tables(data,targets=None):
    chosen=data['targets'] if targets is None else targets
    all_tables=[data['block'],*data['factors']]
    for x in chosen:
        all_tables.extend(ft for ft in data['trace_ft'][data['step_of'][x]] if ft.facs<=data['block'].facs)
    return list({id(ft):ft for ft in all_tables}.values())


def original_second_scan(data,targets):
    positive=True
    for ft in unique_tables(data,targets):
        if ft.M.size!=math.prod(data['cards'][v] for v in ft.scope):raise R.RecoveryRefused('BINDING','shape')
        for value in ft.M.flat:
            if not math.isfinite(float(value)) or value<=0:positive=False
    return positive


@pytest.mark.parametrize('targets',[(0,1),(1,),(0,),()])
@pytest.mark.parametrize('observer_mode',['none','keep','decline'])
@pytest.mark.parametrize('reverse_factors',[False,True])
def test_optional_aggregate_preserves_frozen_inventory_layout_and_digest(targets,observer_mode,reverse_factors):
    data,_=layout();data['targets']=targets
    if reverse_factors:data['factors'].reverse()
    histories=[]
    def observer(history):
        if observer_mode=='none':return None
        def observe(x,union):
            history.append((x,tuple(sorted(union))))
            return observer_mode!='decline'
        return observe
    for function,mode in ((reference_input_hash,None),(R._input_hash,False),(R._input_hash,True)):
        history=[];histories.append(history)
        kwargs=dict(data,clock=Clock(),snapshot_observer=observer(history))
        if mode is not None:kwargs['with_positivity']=mode
        result=function(**kwargs)
        if mode is None:expected=result
        elif mode:assert result==(expected,True) and type(result[1]) is bool
        else:assert type(result) is str and result==expected
    assert histories[0]==histories[1]==histories[2]


@pytest.mark.parametrize('entries,expected',[
    ([1.0,1.5],True),([0.0,1.5],False),([-0.0,1.5],False),([0.0,-0.0],False),
])
def test_exact_zero_property_does_not_change_raw_signed_zero_hash_bytes(entries,expected):
    ft=table((0,),(2,),entries=entries)
    old=reference_ft_hash(ft,Clock(),(2,))
    assert R._ft_hash(ft,Clock(),(2,))==old
    assert R._ft_hash(ft,Clock(),(2,),with_positivity=True)==(old,expected)
    if entries[0]==0:
        counterpart=table((0,),(2,),entries=[-entries[0],entries[1]])
        assert R._ft_hash(counterpart,Clock(),(2,))!=old


@pytest.mark.parametrize('value,positive',[(1.5,True),(0.0,False),(-0.0,False)])
def test_scalar_tables_preserve_digest_and_exact_zero_status(value,positive):
    ft=table((),(),entries=value)
    assert R._ft_hash(ft,Clock(),(),with_positivity=True)==(reference_ft_hash(ft,Clock(),()),positive)


@pytest.mark.parametrize('mode',[False,True])
@pytest.mark.parametrize('bad',[None,0,1,'yes'])
def test_positivity_flags_are_strict_boolean_contracts(mode,bad):
    data,_=layout()
    with pytest.raises(R.RecoveryRefused) as refused:
        if mode:R._input_hash(**data,clock=Clock(),with_positivity=bad)
        else:R._ft_hash(data['block'],Clock(),data['cards'],with_positivity=bad)
    assert refused.value.kind=='INVALID_PLAN'


@pytest.mark.parametrize('mode',[False,True])
def test_digest_and_optional_aggregate_validate_each_unique_table_once(mode):
    data,_=layout();members=unique_tables(data)
    for ft in members:ft.M=ScannedArray(ft.M)
    result=R._input_hash(**data,clock=Clock(),with_positivity=mode)
    assert type(result) is (tuple if mode else str)
    assert all(ft.M.scans==dict(iterations=1,items=ft.M.size) for ft in members)
    for ft in members:ft.M.scans.update(iterations=0,items=0)
    reference_input_hash(**data,clock=Clock())
    assert original_second_scan(data,data['targets']) is True
    assert all(ft.M.scans==dict(iterations=2,items=2*ft.M.size) for ft in members)


@pytest.mark.parametrize('bound_first',[False,True])
@pytest.mark.parametrize('zero',[False,True])
def test_prepare_reuses_complete_hash_scan_without_second_unique_table_iteration(bound_first,zero,monkeypatch):
    data=fixture(3,zero=zero)
    chosen=tuple(data['order']);members=unique_tables(dict(data,targets=chosen))
    for ft in members:ft.M=ScannedArray(ft.M)
    # Isolate preparation's first validation from optional numerical setup.
    def refuse(*args,**kwargs):raise I.RangeRefused('controlled optional setup refusal')
    monkeypatch.setattr(I,'SharedBlock',refuse)
    calls=[];original=R._input_hash
    def inspect(*args,**kwargs):
        assert kwargs.get('with_positivity') is True
        result=original(*args,**kwargs);calls.append(result)
        return result
    monkeypatch.setattr(R,'_input_hash',inspect)
    plan,budget=prepare(data,bound_first=bound_first)
    try:
        assert len(calls)==1 and calls[0]==(plan.demand.input_fingerprint,not zero)
        assert plan.comparison['strictly_positive_inputs'] is (not zero)
        assert all(ft.M.scans==dict(iterations=1,items=ft.M.size) for ft in members)
    finally:plan.close()
    assert budget.live==0


@pytest.mark.parametrize('bad',['missing','negative','nan','shape','axes','dtype','noncontiguous','range','scale'])
@pytest.mark.parametrize('capture',[False,True])
def test_later_unrequested_eligible_table_keeps_frozen_refusal_semantics(bad,capture):
    data,retained=layout();data['targets']=(0,)
    # A zero seen earlier cannot stop the later full validation.
    data['block'].M[0]=0.0
    if bad=='missing':del retained.M
    elif bad=='negative':retained.M[1,1]=-1.0
    elif bad=='nan':retained.M[1,1]=np.nan
    elif bad=='shape':retained.M=retained.M.reshape(-1)
    elif bad=='axes':retained.scope=(2,1)
    elif bad=='dtype':retained.M=retained.M.astype(np.float32)
    elif bad=='noncontiguous':retained.M=retained.M[:,::-1]
    elif bad=='range':retained.R=-1
    else:retained.M[:]=2.0
    with pytest.raises((R.RecoveryRefused,AttributeError)) as old:
        reference_input_hash(**data,clock=Clock())
    with pytest.raises(type(old.value)):
        R._input_hash(**data,clock=Clock(),with_positivity=capture)


def test_zero_does_not_short_circuit_later_table_digest_deadline_or_publish_partial_aggregate():
    data,retained=layout();data['block'].M[0]=-0.0
    members=unique_tables(data)
    assert members[-1] is retained
    for ft in members:ft.M=ScannedArray(ft.M)
    clock=Clock(fail_digest=len(members))
    completed=[]
    with pytest.raises(R.RecoveryRefused) as refused:
        completed.append(R._input_hash(**data,clock=clock,with_positivity=True))
    assert refused.value.kind=='DEADLINE' and completed==[]
    assert clock.digests==len(members)
    assert all(ft.M.scans['iterations']==1 for ft in members)


def test_full_layout_remains_bound_after_a_false_positivity_aggregate():
    data,retained=layout();data['block'].M[0]=0.0
    before=R._input_hash(**data,clock=Clock(),with_positivity=True)
    retained.M[1,1]=1.25
    after=R._input_hash(**data,clock=Clock(),with_positivity=True)
    assert before[1] is after[1] is False and before[0]!=after[0]
    assert after[0]==reference_input_hash(**data,clock=Clock())


@pytest.mark.parametrize('bound_first',[False,True])
@pytest.mark.parametrize('failure',['invalid_later','deadline_later'])
def test_prepare_never_commits_an_aggregate_after_later_table_failure(bound_first,failure,monkeypatch):
    data=fixture(3);budget=RecordingBudget(64<<20);budget.charge(4096,'already owned caller state')
    target=data['order'][0]
    extra=deepcopy(data['factors'][-1])
    data['trace_ft'][data['step_of'][target]].append(extra)
    completed=[];calls=[];original=R._ft_hash
    def fail_later(ft,clock,cards,**kwargs):
        calls.append(id(ft))
        if ft is extra and failure=='deadline_later':raise R.RecoveryRefused('DEADLINE','later retained table')
        return original(ft,clock,cards,**kwargs)
    if failure=='invalid_later':extra.M.flat[0]=-1.0
    monkeypatch.setattr(R,'_ft_hash',fail_later)
    monkeypatch.setattr(I,'SharedBlock',lambda *a,**k:pytest.fail('partial hash reached shared construction'))
    with pytest.raises(R.RecoveryRefused) as refused:
        completed.append(prepare(data,[target],budget=budget,bound_first=bound_first))
    assert refused.value.kind==('BINDING' if failure=='invalid_later' else 'DEADLINE')
    assert calls[-1]==id(extra) and completed==[] and budget.live==4096


@pytest.mark.parametrize('bound_first',[False,True])
def test_empty_prepare_never_scans_tables_or_claims_a_positive_mass_proof(bound_first,monkeypatch):
    data=fixture(3)
    def forbidden(*args,**kwargs):pytest.fail('empty recovery demand entered table validation')
    monkeypatch.setattr(R,'_input_hash',forbidden);monkeypatch.setattr(R,'_ft_hash',forbidden)
    monkeypatch.setattr(I,'SharedBlock',forbidden)
    plan,budget=prepare(data,[],bound_first=bound_first)
    try:
        assert plan.comparison['strictly_positive_inputs'] is None
        assert plan.comparison['status']=='NO_WORK'
        assert R.common_core_decision(plan)['proposed']==R.NONE
    finally:plan.close()
    assert budget.live==0


@pytest.mark.parametrize('bound_first',[False,True])
@pytest.mark.parametrize('mutation',['mantissa','metadata'])
def test_materialization_rechecks_source_instead_of_reusing_prior_positive_bit(bound_first,mutation,monkeypatch):
    data=fixture(3);plan,budget=prepare(data,[5],bound_first=bound_first);before=budget.live
    try:
        assert plan.comparison['strictly_positive_inputs'] is True
        calls=[];original=R._input_hash
        def recheck(*args,**kwargs):
            assert kwargs.get('with_positivity',False) is False
            calls.append(True);return original(*args,**kwargs)
        monkeypatch.setattr(R,'_input_hash',recheck)
        if mutation=='mantissa':plan.factors[0].M.flat[0]=float(plan.factors[0].M.flat[0])*0.75
        else:plan.factors[0].R+=1
        monkeypatch.setattr(I,'recover_query_table_float',lambda *a,**k:pytest.fail('stale bound reached numerical replay'))
        with pytest.raises(R.RecoveryRefused) as refused:materialize(plan,R.ALIGNED)
        assert refused.value.kind=='BINDING' and calls==[True] and budget.live==before
    finally:plan.close()
    assert budget.live==0


@pytest.mark.parametrize('bound_first',[False,True])
@pytest.mark.parametrize('zero',[False,True])
def test_default_and_bound_first_choices_match_frozen_hash_plus_old_positivity_scan(bound_first,zero,monkeypatch):
    data=fixture(3,zero=zero);target=data['order'][-1]
    baseline,budget0=prepare(data,[target],bound_first=bound_first)
    candidate=None
    try:
        expected_input=baseline.demand.input_fingerprint;expected_demand=baseline.demand.fingerprint
        expected_comparison=deepcopy(baseline.comparison);expected_decision=R.common_core_decision(baseline)
        def frozen_with_old_scan(block,factors,targets,trace_ft,trace_var,step_of,clock,cards,*,snapshot_observer=None,with_positivity=False):
            args=dict(block=block,factors=factors,targets=targets,trace_ft=trace_ft,trace_var=trace_var,step_of=step_of,cards=cards)
            digest=reference_input_hash(**args,clock=clock,snapshot_observer=snapshot_observer)
            return (digest,original_second_scan(args,targets)) if with_positivity else digest
        monkeypatch.setattr(R,'_input_hash',frozen_with_old_scan)
        candidate,budget1=prepare(data,[target],bound_first=bound_first)
        assert candidate.demand.input_fingerprint==expected_input
        assert candidate.demand.fingerprint==expected_demand
        assert candidate.comparison==expected_comparison
        assert R.common_core_decision(candidate)==expected_decision
    finally:
        baseline.close()
        if candidate is not None:candidate.close()
    assert budget0.live==budget1.live==0
