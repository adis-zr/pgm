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


def test_signed_copy_volume_and_full_recovery_visit_identity(meter,tmp_path):
    repo=Path(__file__).resolve().parents[1]
    script='''import sys,json
sys.path[:0]=['''+repr(str(repo/'src'))+','+repr(str(repo/'tests'))+''']
from test_promedas23 import model
from pgm.algorithms.block import signed_evidence as S
from pgm_work_observer import start
plan=S.recognize(model(),[(3,0),(4,1),(6,1)],{},float('inf'))
start('''+repr(str(tmp_path))+''','test')
masses=S.execute(plan,float('inf'),1<<30)
print(json.dumps(masses.stats['executed_recovery']))'''
    assert probe(meter,script)==dict(root_updates=0,prefix_steps=10,gate_updates=6,correction_updates=4)
    p=next(p for p in tmp_path.glob('*.json') if not p.name.endswith('.start.json'))
    d=json.loads(p.read_text())
    # R=3, c=2, m=2: four actual list copies, 12 copied root references.
    copies=d['c_call_boundaries']['numerical:builtins.list']
    assert copies==dict(calls=4,sized_calls=4,first_arg_items=12)


def test_union_work_is_submodular_and_counts_match_executions():
    from itertools import combinations
    from pgm.algorithms.block import signed_evidence as S
    from test_promedas23 import model
    ground=(0,1,2,3,4,6);values={}
    for size in range(len(ground)+1):
        for vs in combinations(ground,size):
            p=S.recognize(model(),[(v,1) for v in vs],{},float('inf'));q=p.query_plan
            actual=S.execute(p,float('inf'),1<<30).stats['executed_recovery']
            assert actual==dict(root_updates=q.root_updates,prefix_steps=q.prefix_steps,
                gate_updates=q.gate_updates,correction_updates=q.correction_updates)
            g=sum(len(gs) for _,_,gs in q.prefixes)
            values[frozenset(vs)]=sum(actual.values())+3*len(q.prefixes)*2+g
    for a,va in values.items():
        for b,vb in values.items():
            assert values[a|b]+values[a&b]<=va+vb


def test_controlled_coupling_keeps_graph_and_changes_numbers():
    from benchmarks.work.derive_panel import coupling,prefix
    from pgm.algorithms.block import signed_evidence as S
    from test_promedas23 import model,oracle
    m=model();d=coupling(m,2)
    assert m['cards']==d['cards'] and m['evidence']==d['evidence']
    assert [f['scope'] for f in m['factors']]==[f['scope'] for f in d['factors']]
    assert m['factors']!=d['factors']
    p=S.recognize(d,None,{},float('inf'));out=S.execute(p,float('inf'),1<<30)
    from fractions import Fraction as F
    assert F(out.Znum,out.D)==oracle(d)[0]
    small=prefix(d,p,1);assert len(small['evidence'])==1
    sp=S.recognize(small,None,{},float('inf'));sm=S.execute(sp,float('inf'),1<<30)
    assert F(sm.Znum,sm.D)==oracle(small)[0]


@pytest.mark.parametrize('bad',['wrong_binding','missing_answer','false_complete','bad_interval','weak_exact'])
def test_panel_checker_rejects_false_completion(bad):
    t=dict(model_sha256='a',evidence_sha256='b',queries=[(0,1)],epsilon='1/100',delta='1/1000',mode='exact')
    r=dict(binding=dict(model_sha256='a',evidence_sha256='b'),published=1,outcome='COMPLETE',
        epsilon=t['epsilon'],delta=t['delta'],mode=t['mode'],
        positive_mass_witness=True,answers=[dict(variable=0,state=1,lo='1/2',hi='1/2',point='1/2',guarantee='EXACT')])
    assert validate(r,t)==[(0,1)]
    if bad=='wrong_binding':r['binding']['model_sha256']='c'
    if bad=='missing_answer':r['answers']=[]
    if bad=='false_complete':r['answers'][0]['guarantee']='NOT_PUBLISHED';r['published']=0
    if bad=='bad_interval':r['answers'][0]['hi']='1/3'
    if bad=='weak_exact':r['answers'][0]['guarantee']='PAC'
    with pytest.raises(ValueError):validate(r,t)


def test_audit_requires_terminal_and_worker_coverage(tmp_path):
    from benchmarks.work.analyze import ledger
    trace=tmp_path/'work';trace.mkdir()
    d=dict(terminal=True,argv=['python','-m','pgm'],source='fixed',meter_binary_sha256='meter',
           phases=dict(control=dict(vm_instructions=3,opcodes={'1':3},rational={})),
           c_calls=0,c_call_boundaries={},unmatched_frames={})
    (trace/'7.start.json').write_text('{}')
    assert not ledger(tmp_path,{})['accounting_complete']
    (trace/'7.json').write_text(json.dumps(d))
    assert ledger(tmp_path,{})['accounting_complete']
    assert not ledger(tmp_path,dict(attempts=[dict(worker_commit=dict(worker_pid=8))]))['accounting_complete']
    for pid,role in [(8,'pgm.backends.worker'),(9,'pgm.supervision')]:
        (trace/f'{pid}.start.json').write_text('{}')
        (trace/f'{pid}.json').write_text(json.dumps(dict(d,argv=['python','-m',role])))
    result=dict(attempts=[dict(worker_commit=dict(worker_pid=8),supervisor_receipt=dict(pid=8,supervisor_pid=9))])
    (tmp_path/'RECEIPTS.jsonl').write_text(json.dumps(dict(kind='RECEIPT',pid=7))+'\n')
    assert ledger(tmp_path,result)['accounting_complete']
    # Removing BOTH start and terminal files must not make an owned supervisor
    # disappear from the expected population. Receipts establish that population.
    (trace/'9.start.json').unlink();(trace/'9.json').unlink()
    audited=ledger(tmp_path,result)
    assert not audited['accounting_complete'] and audited['missing_owned_pids']==['9']
    d['phases']['control']['vm_instructions']=4;(trace/'7.json').write_text(json.dumps(d))
    with pytest.raises(ValueError,match='opcode total'):ledger(tmp_path,{})


def test_a_staged_complete_file_cannot_override_a_killed_process_tree():
    from benchmarks.external.promedas28 import clean_completed
    r=dict(outcome='COMPLETED',returncode=0,wall_s=1,group_empty_at_receipt=True,
           cleanup_unresolved=False,nested_groups_live_at_receipt=0)
    assert clean_completed(r,8)
    for change in [dict(outcome='TIMEOUT'),dict(returncode=-9),dict(wall_s=9),
                   dict(group_empty_at_receipt=False),dict(cleanup_unresolved=True),dict(nested_groups_live_at_receipt=1)]:
        assert not clean_completed(dict(r,**change),8)
