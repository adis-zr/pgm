"""Explicit query files preserve semantics and fail closed before inference."""
from fractions import Fraction as F
import json
import os
from pathlib import Path
from types import SimpleNamespace
import time

import pytest

from pgm.backends import worker
from pgm.contracts import InferenceRequest
from pgm.model.uai import load_bound
from pgm.planning.problem import QueryProblem
from pgm.runtime import attempts, query_transport as Q


def setup_worker(tmp_path, monkeypatch, text='[[0,1]]', *, expected=((0, 1),)):
    source = tmp_path/'model.uai'
    source.write_text('MARKOV\n2\n2 2\n2\n1 0\n1 1\n2\n1 3\n2\n2 5\n')
    bound = load_bound(source, memory_bytes=512 << 20)
    problem = QueryProblem.from_bound(bound, queries=expected, epsilon=F(1, 200),
        request_delta=F(0), mode='deterministic', seed=1, memory_bytes=512 << 20,
        deadline=time.monotonic()+30)
    payload = tmp_path/'queries.json';payload.write_text(text)
    seen = []
    def backend(actual, context):
        seen.append(context.queries)
        return dict(outcome='COMPLETE', binding=actual.binding, positive_mass_witness=True,
            answers=[dict(variable=v, state=s, lo=str(x), hi=str(x), point=str(x), guarantee='EXACT')
                     for v, probs in enumerate([(F(1,4),F(3,4)),(F(2,7),F(5,7))])
                     for s,x in enumerate(probs)])
    monkeypatch.setitem(worker.BACKENDS, 'block', backend)
    args = SimpleNamespace(input=source, output=tmp_path/'answer.json', backend='block',
        deadline=time.monotonic()+30, epsilon=F(1,200), delta=F(0), seed=1,
        memory_bytes=512 << 20, memory_mib=512, mode='deterministic', structural_route='auto',
        configuration=None, policy='automatic', expected_binding=bound.binding,
        expected_problem=problem.fingerprint, request_delta=F(0), queries=None, queries_file=payload)
    return args, seen


def run(args):
    worker.run(args)
    return json.loads(args.output.read_text())


@pytest.mark.parametrize('size', [131070,131071,131072,131073,262144])
def test_worker_accepts_valid_payloads_across_old_argument_boundary(tmp_path,monkeypatch,size):
    args,seen=setup_worker(tmp_path,monkeypatch,'[[0,1]]'+' '*(size-7))
    result=run(args)
    assert result['outcome']=='COMPLETE' and result['published']==1
    assert seen==[((0,1),)] and result['answers'][0]['point']=='3/4'
    assert 'query_transport_s' in result['runtime_timings']


@pytest.mark.parametrize('queries',[None,(),((1,1),(0,0)),((0,0),(0,1),(1,0),(1,1))])
def test_file_and_inline_have_identical_query_contract_and_publication(tmp_path,monkeypatch,queries):
    args,seen=setup_worker(tmp_path,monkeypatch,json.dumps(queries),expected=queries)
    if queries is None:args.queries_file=None
    file_result=run(args)
    args.queries_file=None;args.queries=None if queries is None else json.dumps(queries)
    inline_result=run(args)
    for field in ('outcome','answers','published','positive_mass_witness','query_problem','binding','epsilon','delta'):
        assert file_result[field]==inline_result[field],field
    assert seen==[queries,queries]


@pytest.mark.parametrize('text',['','[','[[0,1]','null','{}','[[true,0]]','[[0,9]]','[[0,1],[0,1]]','['*2000+'0'+']'*2000])
def test_invalid_file_never_reaches_backend(tmp_path,monkeypatch,text):
    args,seen=setup_worker(tmp_path,monkeypatch,text)
    result=run(args)
    assert result['outcome']=='INVALID_TASK' and result['published']==0 and not seen


@pytest.mark.parametrize('kind',['query_binding','source_binding','both_transports','missing','symlink','fifo','nonascii','oversized','expired'])
def test_file_admission_and_binding_refusals(tmp_path,monkeypatch,kind):
    args,seen=setup_worker(tmp_path,monkeypatch)
    outcome='INVALID_TASK'
    if kind=='query_binding':args.queries_file.write_text('[[1,0]]');outcome='BINDING'
    elif kind=='source_binding':args.expected_binding=dict(model_sha256='0'*64,evidence_sha256='0'*64);outcome='BINDING'
    elif kind=='both_transports':args.queries='[[0,1]]'
    elif kind=='missing':args.queries_file.unlink()
    elif kind=='symlink':
        other=tmp_path/'other.json';other.write_text('[[0,1]]');args.queries_file.unlink();args.queries_file.symlink_to(other)
    elif kind=='fifo':args.queries_file.unlink();os.mkfifo(args.queries_file)
    elif kind=='nonascii':args.queries_file.write_bytes(b'\xff')
    elif kind=='oversized':monkeypatch.setattr(Q,'payload_limit',lambda _:2);outcome='MEMORY'
    elif kind=='expired':args.deadline=time.monotonic()-1;outcome='DEADLINE'
    result=run(args)
    assert result['outcome']==outcome and result['published']==0 and not seen


def test_file_growth_is_bounded_and_rejected(tmp_path,monkeypatch):
    path=tmp_path/'query.json';path.write_text('[[0,1]]')
    real=os.read;first=[True]
    def grow(fd,size):
        if first[0]:
            first[0]=False
            with path.open('a') as f:f.write(' '*100)
        return real(fd,size)
    monkeypatch.setattr(Q.os,'read',grow)
    with pytest.raises(Q.QueryTransportRefused,match='changed'):
        Q.read_queries(path,deadline=time.monotonic()+10,memory_bytes=512 << 20)


def test_read_deadline_cannot_turn_partial_bytes_into_a_request(tmp_path,monkeypatch):
    path=tmp_path/'query.json';path.write_text('[[0,1]]')
    clock=[100.];real=os.read
    monkeypatch.setattr(Q.time,'monotonic',lambda:clock[0])
    def expire(fd,size):
        value=real(fd,size);clock[0]=111.;return value
    monkeypatch.setattr(Q.os,'read',expire)
    with pytest.raises(Q.QueryTransportRefused) as e:Q.read_queries(path,deadline=110.,memory_bytes=512 << 20)
    assert e.value.kind=='DEADLINE'


@pytest.mark.parametrize('reason',['deadline','memory'])
def test_failed_serialization_removes_partial_owned_file(tmp_path,monkeypatch,reason):
    path=tmp_path/'query.json';clock=[100.];calls=[0]
    monkeypatch.setattr(Q.time,'monotonic',lambda:clock[0])
    original=Q.poll
    def poll(end):
        calls[0]+=1
        if reason=='deadline' and calls[0]>4:clock[0]=111.
        original(end)
    monkeypatch.setattr(Q,'poll',poll)
    if reason=='memory':monkeypatch.setattr(Q,'payload_limit',lambda _:3)
    with pytest.raises(Q.QueryTransportRefused) as e:
        Q.write_queries(path,((0,0),(0,1)),deadline=110.,memory_bytes=512 << 20)
    assert e.value.kind==reason.upper() and not path.exists()


def test_large_parent_payload_is_not_an_argument_and_order_is_preserved(tmp_path,monkeypatch):
    queries=tuple((i,s) for i in range(9000) for s in (1,0));seen=[]
    class Finished:
        pid=123456789;returncode=1
        def __init__(self,command,**kwargs):seen.append(command)
        def poll(self):return 1
    monkeypatch.setattr(attempts.subprocess,'Popen',Finished)
    monkeypatch.setattr(attempts,'kill_owned',lambda *a,**k:dict(unresolved=[]))
    request=InferenceRequest(tmp_path/'unused',queries=queries)
    result,record=attempts.run_attempt(dict(backend='block',structural_route='auto'),request,time.monotonic()+10,tmp_path,0)
    assert result is None and len(seen)==1 and '--queries' not in seen[0]
    path=Path(seen[0][seen[0].index('--queries-file')+1])
    assert tuple(map(tuple,json.loads(path.read_text())))==queries
    assert path.stat().st_size>131072 and max(map(len,seen[0]))<4096
    assert record['query_transport']['bytes']==path.stat().st_size


def test_expired_transport_does_not_launch_any_owned_process(tmp_path,monkeypatch):
    monkeypatch.setattr(attempts.subprocess,'Popen',lambda *a,**k:pytest.fail('expired transport launched'))
    def expired(*a,**k):raise Q.QueryTransportRefused('DEADLINE','test expiry during serialization')
    monkeypatch.setattr(attempts,'write_queries',expired)
    result,record=attempts.run_attempt(dict(backend='block',structural_route='auto'),
        InferenceRequest(tmp_path/'unused',queries=((0,0),)),time.monotonic()+10,tmp_path,0)
    assert result is None and record['outcome']=='DEADLINE' and not record['accepted']
    assert record['cleanup_final']['unresolved']==[]


def test_public_request_closes_query_file_ownership(tmp_path,monkeypatch):
    from pgm import infer, switchboard
    source=tmp_path/'one.uai';source.write_text('MARKOV\n1\n2\n1\n1 0\n2\n1 3\n')
    original=switchboard.tempfile.TemporaryDirectory;owned=[]
    def directory(*args,**kwargs):
        value=original(*args,**kwargs);owned.append(Path(value.name));return value
    monkeypatch.setattr(switchboard.tempfile,'TemporaryDirectory',directory)
    result=infer(source,queries=((0,1),),delta='0',mode='deterministic',budget=10).to_dict()
    assert result['outcome']=='COMPLETE' and result['answers'][0]['point']=='3/4'
    assert owned and all(not p.exists() for p in owned)
    assert result['attempts'][0]['query_transport']['kind']=='owned-file'
    assert result['attempts'][0]['cleanup_final']['unresolved']==[]
