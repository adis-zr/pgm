"""Receipts explain work without becoming planning or certificate inputs."""
import copy
from fractions import Fraction as F
import time

import pytest

from pgm.runtime import cost_receipts as R
from pgm.backends.worker import _record_stage
from pgm.contracts import InferenceRequest
from pgm.planning.features import inspect_model, PlanningRefused
from pgm.planning.problem import QueryProblem
from pgm.planning.execution import ExecutionPlan
from pgm.switchboard import candidate_plan


def test_counter_deltas_and_repeated_spans_keep_unknowns(monkeypatch):
    ticks=iter([dict(wall_s=10,cpu_s=2,user_s=1,system_s=None,live_blocks=20),
                dict(wall_s=13,cpu_s=3,user_s=2,system_s=None,live_blocks=15)])
    monkeypatch.setattr(R,'sample',lambda:next(ticks))
    receipt=dict(stages={})
    R.finish(receipt,'work',dict(wall_s=8,cpu_s=1,user_s=.5,system_s=None,live_blocks=10))
    R.finish(receipt,'work',dict(wall_s=12,cpu_s=2.5,user_s=1.5,system_s=0,live_blocks=20))
    assert receipt['stages']['work']==dict(calls=2,wall_s=3,cpu_s=1.5,user_s=1,system_s=None,live_blocks=5)


@pytest.mark.parametrize('failure',[None,OSError,ValueError])
def test_unavailable_os_counters_do_not_change_inference_metadata(tmp_path,monkeypatch,failure):
    def unavailable(who):raise failure('unsupported')
    monkeypatch.setattr(R,'getrusage',unavailable if failure else None)
    path=tmp_path/'tiny.uai';path.write_text('MARKOV\n1\n2\n1\n1 0\n2\n1 2\n')
    meta=inspect_model(path,forecast=False)
    rec=meta['inspection_resources']
    assert rec['active_phase'] is None and rec['entry']['system_s'] is None
    assert list(rec['stages'])==['source','structure','signed_candidate','alternative_search','finalize']
    assert rec['stages']['source']['work']['entries']==2 and meta['source_entries']==2


def test_refused_inspection_names_unfinished_phase(tmp_path):
    path=tmp_path/'bad.uai';path.write_text('MARKOV\n1\n2\n1\n1 0\n2\n1\n')
    with pytest.raises(PlanningRefused) as caught:inspect_model(path,forecast=False)
    assert caught.value.metadata['inspection_resources']['active_phase']=='source'


def test_worker_refusal_records_resources_without_new_deadline_reads(monkeypatch):
    monkeypatch.setattr(time,'monotonic',lambda:pytest.fail('observation read the deadline clock'))
    receipt=R.record();timings={};cpu={}
    with pytest.raises(ValueError,match='refused'):
        with _record_stage(timings,'probe',cpu,receipt):raise ValueError('refused')
    assert receipt['stages']['probe']['calls']==1 and timings['probe']>=0 and cpu['probe']>=0


def test_diagnostic_mutation_cannot_change_binding_problem_or_plan(tmp_path):
    path=tmp_path/'tiny.uai';path.write_text('MARKOV\n1\n2\n1\n1 0\n2\n1 2\n')
    meta=inspect_model(path,forecast=False);req=InferenceRequest(path,queries=((0,0),))
    deadline=time.monotonic()+10
    def compile(m):
        problem=QueryProblem.from_metadata(m,req,deadline=deadline,memory_bytes=64<<20)
        choices=candidate_plan(m,req,5)
        return problem.fingerprint,ExecutionPlan.create(problem,'automatic',choices).fingerprint
    expected=compile(copy.deepcopy(meta));changed=copy.deepcopy(meta)
    changed['inspection_resources']={'entry':{'system_s':10**30},'stages':{'source':{'work':{'entries':-1}}}}
    assert compile(changed)==expected and changed['binding']==meta['binding']
