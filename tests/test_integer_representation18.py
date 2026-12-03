"""Width proofs select exact machine integers; kernels cannot select them."""
from dataclasses import replace
from fractions import Fraction
import numpy as np
import pytest
from pgm.algorithms.block import blockres as B
from pgm.planning.contraction import ContractionPlanner
from pgm.planning.computation import PlanRefused


def plan(fs,cards):
    return ContractionPlanner([f.scope for f in fs],[f.bits for f in fs],cards,1<<20,1<<30,
        poll=lambda:None,nonnegative=[f.nonnegative for f in fs])


@pytest.mark.parametrize('bits,kind', [(0,'uint64'),(1,'uint64'),(62,'uint64'),(63,'python_int'),(90,'python_int')])
def test_width_boundary_and_exact_python_integer_output(bits,kind):
    value=(1<<bits)-1
    fs=[B.Fn((0,),np.array([value,0],dtype=object),[0],[])]
    p=plan(fs,[2]);op=p.next();assert op.arithmetic==kind
    actual=B._eliminate(fs,0,[2],union=op.union,program=op)
    assert actual.arr.dtype==object and int(actual.arr)==value
    assert type(actual.arr.item()) is int
    p.commit(op,actual.scope,actual.bits)


@pytest.mark.parametrize('seed',range(10))
def test_every_stage_matches_arbitrary_precision_with_broadcasts_and_zeros(seed):
    rng=np.random.default_rng(seed);cards=[2,3,4,2]
    fs=[B.Fn(sc,rng.integers(0,1<<6,tuple(cards[v] for v in sc)).astype(object),[i],[])
        for i,sc in enumerate([(0,1),(1,2),(2,3),(0,3),(1,)])]
    p=plan(fs,cards);values=dict(enumerate(fs));fast=0
    while (op:=p.next()) is not None:
        bucket=[values[i] for i in op.inputs]
        actual=B._eliminate(bucket,op.variable,cards,union=op.union,program=op)
        expected=B._eliminate(bucket,op.variable,cards,union=op.union)
        np.testing.assert_array_equal(actual.arr,expected.arr)
        assert all(type(v) is int for v in actual.arr.reshape(-1).tolist())
        assert (actual.scope,actual.bits,actual.facs,actual.interior)==(expected.scope,expected.bits,expected.facs,expected.interior)
        fast+=op.arithmetic=='uint64'
        p.commit(op,actual.scope,actual.bits)
        for i in op.inputs:del values[i]
        values[op.output]=actual
    assert fast>0


@pytest.mark.parametrize('value',[-3,Fraction(1,2),1.5])
def test_non_unsigned_sources_preserve_python_path(value):
    fs=[B.Fn((0,),np.array([value,1],dtype=object),[0],[])]
    op=plan(fs,[2]).next();assert op.arithmetic=='python_int'
    actual=B._eliminate(fs,0,[2],union=op.union,program=op)
    assert actual.arr.item()==value+1


@pytest.mark.parametrize('mutant',['bound','negative','too_wide','recorded_width','fractional'])
def test_mutated_integer_binding_refuses_before_overflow(mutant):
    f=B.Fn((0,),np.array([3,2],dtype=object),[0],[])
    op=plan([f],[2]).next()
    if mutant=='bound':op=replace(op,output_bits_bound=64)
    elif mutant=='negative':f.arr[0]=-1
    elif mutant=='too_wide':f.arr[0]=1<<70
    elif mutant=='fractional':f.arr[0]=Fraction(3,2)
    else:f.arr[0]=1<<20
    with pytest.raises(PlanRefused):B._eliminate([f],0,[2],union=op.union,program=op)


def test_result_width_is_checked_at_plan_commit():
    f=B.Fn((0,),np.array([3,2],dtype=object),[0],[]);p=plan([f],[2]);op=p.next()
    with pytest.raises(PlanRefused):p.commit(op,op.scope,op.output_bits_bound+1)
