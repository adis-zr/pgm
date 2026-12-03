from dataclasses import replace
from fractions import Fraction as F
import math
from types import SimpleNamespace

import numpy as np
import pytest

from pgm.algorithms.block import integrated as I
from pgm.planning.computation import compile_bucket_program, PlanRefused
from pgm.planning.recovery_resources import shared_layout, plan_recovery_resources


def layout(cards=(2,3,2), ranges=(0,0), targets=(0,1)):
    p=compile_bucket_program([(0,1),(1,2)],cards,[0,1],targets,retained_scope=(2,))
    return shared_layout(p,ranges,cards)


def test_shared_workspace_matches_independent_single_bucket_inventory():
    # One 2-state factor: forward factor(2)+message(1)+two product arrays(4)=7.
    # Reverse factor(2)+message(1)+crossing adjoint(1)+7*2+output(2)=20.
    p=compile_bucket_program([(0,)], [2], [0], [0])
    l=shared_layout(p,[0],[2])
    assert l.bytes_per_sample == 8*(20+2+6+16)
    assert l.fixed_workspace_bytes == (16<<10)+(1<<10)*(1+6+2)


@pytest.mark.parametrize('over',[-1,0,1])
def test_one_draw_boundary_selects_required_dense_before_construction(over):
    l=layout();cert=5*8*7+16
    minimum=cert+l.fixed_workspace_bytes+l.bytes_per_sample
    p=plan_recovery_resources([(7,256,l,None)],coordinates=5,separator_variables=1,
        retained_cap=1<<24,batch_cap=minimum+over)
    c=p.continuations[0]
    assert c.shared_admitted == (over>=0)
    assert c.dense_required == (over<0)
    assert c.construction_deadline(5.,10.) == (10. if over<0 else 5.)


def test_reserves_required_output_before_optional_outputs_can_consume_it():
    l=layout(); cap=l.fixed_workspace_bytes+l.bytes_per_sample
    p=plan_recovery_resources([(0,128,None,'range refused'),(1,512,l,None)],
        coordinates=0,separator_variables=0,retained_cap=1<<24,batch_cap=cap)
    assert p.required_dense_bytes == 128
    assert p.continuations[0].dense_required and not p.continuations[1].dense_required
    with pytest.raises(PlanRefused,match='mandatory dense'):
        plan_recovery_resources([(0,128,None,'range refused')],coordinates=0,
            separator_variables=0,retained_cap=4096+256+127,batch_cap=cap)


@pytest.mark.parametrize('field,value',[('bytes_per_sample',0),('fixed_workspace_bytes',0),('nmul',0)])
def test_mutated_layout_is_rejected(field,value):
    l=replace(layout(),**{field:value})
    with pytest.raises(PlanRefused,match='changed'):
        l.bind([(0,1),(1,2)],[0,0],[2,3,2],[0,1],{0,1})


def test_changed_program_with_stale_fingerprint_is_rejected():
    l=layout(); l=replace(l,program=replace(l.program,roots=()))
    with pytest.raises(PlanRefused,match='changed'):
        l.bind([(0,1),(1,2)],[0,0],[2,3,2],[0,1],{0,1})


def test_signed_factor_range_is_preserved_in_the_common_layout():
    l=layout(ranges=(-1,0))
    assert l.source_ranges==(-1,0)
    l.bind([(0,1),(1,2)],[-1,0],[2,3,2],[0,1],{0,1})


def test_batch_uses_only_admitted_representations_and_cannot_exceed_byte_cap():
    l=layout(); cert=5*56+16
    cap=cert+l.fixed_workspace_bytes+l.bytes_per_sample
    p=plan_recovery_resources([(0,256,l,None)],coordinates=5,separator_variables=1,
        retained_cap=1<<24,batch_cap=cap)
    batch,chunk,per,fixed=p.batch_layout(1024,[(0,l)],coordinates=5,separator_variables=1)
    assert batch==chunk==1 and batch*cert+fixed+chunk*per==cap
    with pytest.raises(PlanRefused,match='unadmitted'):
        p.batch_layout(1,[(1,l)],coordinates=5,separator_variables=1)


def test_supplied_layout_prevents_symbolic_rebuild_and_keeps_rational_answers(monkeypatch):
    cards=[2,3,2]
    fs=[I.FT((0,1),np.array([[1.,2.,1.],[2.,1.,3.]]),0,F(0)),
        I.FT((1,2),np.array([[1.,0.],[2.,1.],[1.,3.]]),0,F(0))]
    block=SimpleNamespace(scope=(2,))
    plan,_=I.SharedBlock.plan(block,fs,[0,1],cards,{0,1},deadline=math.inf)
    monkeypatch.setattr(I,'_recovery_program',lambda *a,**k:pytest.fail('executor rebuilt plan'))
    sb=I.SharedBlock(block,fs,[0,1],cards,{2:0},target_variables={0,1},layout=plan)
    values,m,e=sb.responses(np.array([[0],[1]],dtype=np.int64))
    for boundary in (0,1):
        weights={(x,y):F(float(fs[0].M[x,y]))*F(float(fs[1].M[y,boundary])) for x in range(2) for y in range(3)}
        z=sum(weights.values())
        assert abs(float(F(float(m[boundary]))*F(2)**int(e[boundary])-z))<=float(sb.rho_f*z)
        for col,(v,a) in enumerate(sb.cols):
            truth=sum(w for states,w in weights.items() if states[v]==a)/z
            assert abs(float(values[boundary,col])-float(truth))<=float(sb.rho_f)
    assert sb.last_execution_counts['symbolic_rebuilds']==0
