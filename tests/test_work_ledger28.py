"""Independent arithmetic, lifecycle, and metering controls for the work ledger."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from benchmarks.external.promedas28 import numerical_work, validate


@pytest.fixture(scope='module')
def meter(tmp_path_factory):
    from benchmarks.work.build import build
    out=tmp_path_factory.mktemp('work28')/'meter'
    build(out)
    return out


def probe(meter,script):
    env=dict(os.environ,PYTHONPATH=str(meter))
    env.pop('PGM_WORK_LEDGER_DIR',None)
    p=subprocess.run([sys.executable,'-c',script],env=env,text=True,capture_output=True,check=True)
    return json.loads(p.stdout)


@pytest.mark.parametrize('n',[0,1,2,5,17])
def test_vm_counter_counts_an_independently_enumerated_loop(meter,n):
    # CPython 3.12: 9 entry/exit instructions and 7 per iteration. No tracing
    # or observer instructions are counted because only this code is enabled.
    d=probe(meter,'''import _pgm_work as w,sys,json
m=sys.monitoring;m.use_tool_id(4,'test');m.register_callback(4,m.events.INSTRUCTION,w.instruction)
def f(n):
 s=0
 for i in range(n):s+=i
 return s
m.set_local_events(4,f.__code__,m.events.INSTRUCTION)
r=f('''+str(n)+''')
m.set_local_events(4,f.__code__,0);m.free_tool_id(4)
print(json.dumps(dict(result=r,count=sum(x['vm_instructions'] for x in w.snapshot()['phases'].values()))))''')
    assert d==dict(result=n*(n-1)//2,count=9+7*n)


def test_observation_preserves_exceptions_generators_and_rational_widths(meter,tmp_path):
    d=probe(meter,'''from pgm_work_observer import start
from fractions import Fraction as F
import json,sys
start('''+repr(str(tmp_path))+''','test')
def gen():
 yield F(1,2**120)
 try:yield F(3,5)/0
 except ZeroDivisionError:yield F(7,9)
values=list(gen());product=values[0]*values[1]
print(json.dumps([str(v) for v in values]+[str(product)]))''')
    from fractions import Fraction as F
    assert d==list(map(str,[F(1,2**120),F(7,9),F(7,9*2**120)]))
    files=[p for p in tmp_path.glob('*.json') if not p.name.endswith('.start.json')]
    assert len(files)==1
    receipt=json.loads(files[0].read_text());assert receipt['terminal'] is True
    qs=[q for p in receipt['phases'].values() for q in p['rational'].values()]
    assert max(q['max_operand_bits'] for q in qs)>=121
    assert max(q['max_result_bits'] for q in qs)>=124
    assert sum(p['vm_instructions'] for p in receipt['phases'].values())>0
    assert all(sum(p['opcodes'].values())==p['vm_instructions'] for p in receipt['phases'].values())
    assert any(x['calls'] for x in receipt['c_call_boundaries'].values())


def test_forecasts_and_transport_copies_are_not_executed_work():
    work=dict(subsets=4,roots=3,findings=2,executed_recovery=dict(root_updates=4),query_plan={})
    d=dict(planning=dict(estimate=work),attempts=[dict(mechanism=dict(evidence_expansion=work))])
    assert numerical_work(d)['signed']==[work]
    assert numerical_work(dict(planning=d['planning']))==dict(signed=[],native=[])


@pytest.mark.parametrize('bad',['wrong_binding','missing_answer','false_complete','bad_interval','weak_exact'])
def test_panel_checker_rejects_false_completion(bad):
    t=dict(model_sha256='a',evidence_sha256='b',queries=[(0,1)],epsilon='1/100',mode='exact')
    r=dict(binding=dict(model_sha256='a',evidence_sha256='b'),published=1,outcome='COMPLETE',
        positive_mass_witness=True,answers=[dict(variable=0,state=1,lo='1/2',hi='1/2',point='1/2',guarantee='EXACT')])
    if bad=='wrong_binding':r['binding']['model_sha256']='c'
    if bad=='missing_answer':r['answers']=[]
    if bad=='false_complete':r['answers'][0]['guarantee']='NOT_PUBLISHED';r['published']=0
    if bad=='bad_interval':r['answers'][0]['hi']='1/3'
    if bad=='weak_exact':r['answers'][0]['guarantee']='PAC'
    with pytest.raises(ValueError):validate(r,t)
