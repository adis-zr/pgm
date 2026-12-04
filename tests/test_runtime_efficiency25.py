"""Remove redundant work without dropping full-source or union validation."""
from fractions import Fraction as F
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

from pgm.model.uai import load_bound
from pgm.planning.problem import QueryProblem
from pgm.runtime import progress
from pgm.validation.publication import AdapterRefused


def test_worker_import_and_dispatch_resolve_only_selected_adapter():
    code = """
import sys
from pgm.backends import worker
names = ('block', 'structural', 'quotient', 'response')
assert not any('pgm.backends.'+n in sys.modules for n in names)
calls = []
class Adapter:
    def run(self, bound, context):
        calls.append((bound, context)); return 'selected'
def resolve(name):
    assert name == 'block'; return Adapter()
worker.backend = resolve
assert worker.BACKENDS['block']('bound','context') == 'selected'
assert calls == [('bound','context')]
assert not any('pgm.backends.'+n in sys.modules for n in names)
"""
    root = Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable,'-c',code],env=dict(os.environ,PYTHONPATH=str(root/'src')),check=True)


def make_progress(tmp_path, queries=None):
    source=tmp_path/'model.uai';source.write_text('MARKOV\n1\n2\n1\n1 0\n2\n1 2\n')
    bound=load_bound(source); now=time.monotonic()
    problem=QueryProblem.from_bound(bound,queries=queries,epsilon=F(1,200),request_delta=F(1,1000000),
        mode='auto',seed=1,memory_bytes=3<<30,deadline=now+10)
    p=progress.WorkerProgress(tmp_path/'worker.json','a'*32,now,now+10)
    p.bind(bound,problem,{},{});return p


def raw(*entries):
    return dict(answers=[dict(var=0,state=s,lo=x,hi=x,point=x,guarantee='EXACT') for s,x in entries],
        positive_mass_witness=True,outcome='PARTIAL',arbitrary_backend_field='not transported')


def test_first_checkpoint_checks_once_then_union_checks_combined_box(tmp_path, monkeypatch):
    p=make_progress(tmp_path); original=progress.normalize_result;calls=[]
    def normalize(*args,**kw):
        calls.append(len(args[0]['answers']));return original(*args,**kw)
    monkeypatch.setattr(progress,'normalize_result',normalize)
    p.checkpoint(raw((0,'1/3')))
    assert calls == [1] and p.sequence == 1
    first=json.loads(p.path('.checkpoint.0.json').read_text())
    assert first['published']==1 and 'arbitrary_backend_field' not in first
    p.checkpoint(raw((1,'2/3')))
    assert calls == [1,1,2] and p.sequence == 2
    second=json.loads(p.path('.checkpoint.1.json').read_text())
    assert second['published']==2 and second['outcome']=='COMPLETE'


def test_first_checkpoint_still_rejects_bad_unrequested_row(tmp_path):
    p=make_progress(tmp_path,((0,0),))
    with pytest.raises(AdapterRefused,match='probability enclosure'):
        p.checkpoint(raw((0,'1/3'),(1,'2')))
    assert p.sequence == 0 and not p.path('.checkpoint.commit.json').exists()


def test_new_batch_cannot_make_infeasible_union_or_overwrite_old_ack(tmp_path):
    p=make_progress(tmp_path);p.checkpoint(raw((0,'1/3')))
    prior=p.path('.checkpoint.commit.json').read_bytes()
    with pytest.raises(AdapterRefused,match='simplex'):
        p.checkpoint(raw((1,'3/4')))
    assert p.path('.checkpoint.commit.json').read_bytes()==prior and p.sequence==1


def test_first_checkpoint_requires_global_mass(tmp_path):
    p=make_progress(tmp_path); result=raw((0,'1/3'));result['positive_mass_witness']=None
    with pytest.raises(AdapterRefused,match='positive-mass'):
        p.checkpoint(result)
    assert p.sequence==0


def test_overlapping_new_certificate_cannot_replace_first_row(tmp_path):
    p=make_progress(tmp_path);first=raw((0,'1/3'))
    first['answers'][0].update(lo='997/3000',hi='1003/3000',guarantee='DETERMINISTIC')
    p.checkpoint(first)
    p.checkpoint(raw((0,'1/3'),(1,'2/3')))
    assert p.rows[0,0]['lo']=='997/3000' and p.rows[0,0]['guarantee']=='DETERMINISTIC' and p.sequence==2
    payload=json.loads(p.path('.checkpoint.1.json').read_text())
    assert payload['answers'][0]['lo']=='997/3000'
