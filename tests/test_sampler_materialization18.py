"""An optional row representation cannot invalidate its checked direct law."""
from fractions import Fraction as F
from math import inf
from types import SimpleNamespace

import numpy as np
import pytest

from pgm.algorithms.block import integrated as I
from pgm.algorithms.block import sampler_native as N
from pgm.planning.elimination import plan_sampler_materialization
from pgm.runtime.deadlines import publication_reserve


def prepared():
    cards=[2,3,2]
    factors=[I.FT((0,1),np.array([[0.,2.,3.],[4.,0.,1.]]),0,F(0)),
             I.FT((1,2),np.array([[1.,2.],[3.,1.],[0.,2.]]),0,F(0))]
    q=I.MBFloat(factors,cards,100,inf);q.prepare_sampler()
    return q,cards,{0:0,1:1,2:2}


@pytest.mark.parametrize('remaining',[0.,.01,1.,10.,inf])
def test_materialization_uses_the_common_optional_construction_window(remaining):
    q,_,_=prepared(); p=plan_sampler_materialization(q.program,100.,100.+remaining)
    assert p.until == min(100.+remaining,100.+publication_reserve(remaining))
    assert p.steps == frozenset(q.program.sampler_rows)
    assert p.fallback == 'direct_same_law'


@pytest.mark.parametrize('complete_prefix',[0,1])
def test_optional_row_expiry_keeps_bitwise_identical_sampling(monkeypatch,complete_prefix):
    q,cards,pos=prepared();real=N.library(inf); calls=[]
    def compile_rows(*args):
        calls.append(True)
        return real.pgm_compile_rows(*args) if len(calls)<=complete_prefix else 1
    proxy=SimpleNamespace(pgm_compile_rows=compile_rows,pgm_sample_tape=real.pgm_sample_tape)
    monkeypatch.setattr(N,'library',lambda deadline:proxy)
    compiled=N.SamplerTape(q.prep,cards,pos,inf,program=q.program)
    direct=N.SamplerTape(q.prep,cards,pos,inf)
    assert len(calls)==complete_prefix+1
    assert len(compiled.materialization['compiled_steps'])==complete_prefix
    assert compiled.materialization['optional_refusal']=='CONSTRUCTION_ALLOWANCE'
    assert sum(t is not None for t in compiled.row_cdfs)==complete_prefix
    assert compiled.row_bytes<=q.program.memory['sampler_row_bytes']
    a,b=np.random.default_rng(817),np.random.default_rng(817)
    for _ in range(3):
        for x,y in zip(compiled.sample(a,1024,pos,inf),direct.sample(b,1024,pos,inf)):
            assert x.tobytes()==y.tobytes()
        assert a.bit_generator.state==b.bit_generator.state


@pytest.mark.parametrize('code',[2,3])
def test_numerical_or_layout_defects_are_not_resource_fallbacks(monkeypatch,code):
    q,cards,pos=prepared()
    monkeypatch.setattr(N,'library',lambda deadline:SimpleNamespace(pgm_compile_rows=lambda *a:code))
    with pytest.raises(ArithmeticError):N.SamplerTape(q.prep,cards,pos,inf,program=q.program)


def test_hard_expiry_still_refuses_the_sampler(monkeypatch):
    q,cards,pos=prepared();now=[0.]
    def expired(*args):now[0]=10.;return 1
    monkeypatch.setattr(N,'library',lambda deadline:SimpleNamespace(pgm_compile_rows=expired))
    with pytest.raises(TimeoutError):
        N.SamplerTape(q.prep,cards,pos,10.,clock=lambda:now[0],program=q.program)
