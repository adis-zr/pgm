"""Real deadline kills, plus adversarial checkpoint identity/commit controls.

The backend fixture returns an independently known exact unary probability.
Its stalls exercise transport at every named phase without relying on timing a
particular numerical instance into that phase. Numerical upgrade interruptions
are separately exercised against the real block engine.
"""
from copy import deepcopy
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

import psutil
import pytest

from pgm.runtime import progress, attempts, completion
from pgm.model.uai import load_bound
from pgm.planning.problem import QueryProblem

PHASES=('source_parse_s','query_problem_s','adapter_s','block.recognition','block.integerize',
        'block.contraction','block.float_conversion','block.table_planning','block.table_build',
        'block.exact_recovery','block.query_recovery','block.sampler_preparation','block.sampling','block.certificate',
        'block.checkpoint','block.forecast','conditional.preparation','conditional.propagation',
        'conditional.checkpoint','conditional.assembly','normalization_s','publication')


def child():
    from pgm.backends import worker
    source,output,target,nonce,deadline=sys.argv[2:]
    original=progress.WorkerProgress.phase
    def phase(self,name):
        original(self,name)
        if name==target:time.sleep(max(0.,float(deadline)-time.monotonic())+2)
    progress.WorkerProgress.phase=phase
    def backend(bound,context):
        # A valid checked prefix, not an unchecked progress estimate.
        result=dict(answers=[dict(var=0,state=0,lo='1/3',hi='1/3',point='1/3',guarantee='EXACT')],
            binding=bound.binding,positive_mass_witness=True,outcome='PARTIAL')
        progress.checkpoint(result)
        for name in PHASES[3:-2]:progress.phase(name)
        return result
    worker.BACKENDS['block']=backend
    worker.main(['--backend','block','--input',source,'--output',output,'--deadline',deadline,
        '--attempt-nonce',nonce,'--policy','accepted','--seed','37'])


def owned_stall(tmp_path,target):
    source=tmp_path/'model.uai';source.write_text('MARKOV\n1\n2\n1\n1 0\n2\n1 2\n')
    bound=load_bound(source)
    output=tmp_path/'worker.json';ledger=tmp_path/'ledger.jsonl';nonce=uuid.uuid4().hex
    start=time.monotonic();deadline=start+1.
    problem=QueryProblem.from_bound(bound,queries=None,epsilon=F(1,200),request_delta=F(1,1000000),
        mode='auto',seed=37,memory_bytes=3<<30,deadline=deadline)
    command=[sys.executable,str(Path(__file__).resolve()),'--child',str(source),str(output),target,nonce,repr(deadline)]
    env=dict(os.environ);env.pop('GBIDI_OWNER_DIR',None);env.pop('GBIDI_PARENT_JID',None)
    p=subprocess.Popen([sys.executable,'-m','pgm.supervision','--ledger',str(ledger),'--scope','public-api',
        '--job','0-block','--timeout','1','--interval','.005','--deadline-monotonic',repr(deadline),
        '--attempt-nonce',nonce,'--mem-gib','3','--',*command],env=env,
        stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    born=psutil.Process(p.pid).create_time();_,stderr=p.communicate(timeout=5)
    records=attempts.ledger_records(ledger)
    assert records[-1]['outcome']=='TIMEOUT_KILL',stderr.decode()
    assert records[-1]['group_empty_at_receipt'] and not records[-1]['cleanup_unresolved']
    cleanup=attempts.kill_owned(p,ledger)
    expected=dict(attempt_nonce=nonce,job='0-block',worker_command=command,binding=bound.binding,
        query_problem=problem.fingerprint,backend='block',policy='accepted',mode='auto',epsilon='1/200',
        delta='1/1000000',request_delta='1/1000000',seed=37,memory_mib=3072,
        structural_route='auto',compute_deadline_monotonic=None)
    return output,dict(read=attempts._read_staged_output,expected=expected,records=records,
        process_pid=p.pid,process_create_time=born,attempt_start=start,work_deadline=deadline,
        cleanup=cleanup,problem=problem,limit=1<<20)


@pytest.mark.parametrize('target',PHASES)
def test_killed_phase_names_itself_and_retains_every_previously_checked_row(tmp_path,target):
    output,kwargs=owned_stall(tmp_path,target)
    journal=json.loads(Path(str(output)+'.phase.json').read_text())
    assert journal['phase']==target
    if target in PHASES[:3]:
        assert not Path(str(output)+'.checkpoint.commit.json').exists()
    else:
        recovered,ack=progress.recover(output,**kwargs)
        assert recovered['published']==1
        assert recovered['answers'][0]['lo']==recovered['answers'][0]['hi']=='1/3'
        assert ack['payload_ready_monotonic']<=kwargs['work_deadline']


@pytest.mark.parametrize('mutation',['digest','late','nonce','binding','query','risk','missing_mass','invalid_row','pid','slot'])
def test_checkpoint_tampering_is_refused(tmp_path,mutation):
    # Reuse one authentic deadline-kill fixture; mutate only the stated evidence.
    output,kwargs=owned_stall(tmp_path,'publication')
    ackpath=Path(str(output)+'.checkpoint.commit.json');ack=json.loads(ackpath.read_text())
    payloadpath=Path(str(output)+'.checkpoint.%d.json'%ack['slot']);payload=json.loads(payloadpath.read_text())
    if mutation=='digest':ack['payload_sha256']='f'*64
    elif mutation=='late':ack['payload_ready_monotonic']=kwargs['work_deadline']+.001
    elif mutation=='nonce':ack['attempt_nonce']='f'*32
    elif mutation=='slot':ack['slot']=True
    else:
        if mutation=='binding':payload['binding']['model_sha256']='f'*64
        elif mutation=='query':payload['query_problem']['fingerprint']='f'*64
        elif mutation=='risk':payload['worker_commit']['delta']='1/2'
        elif mutation=='missing_mass':payload['positive_mass_witness']=None
        elif mutation=='invalid_row':payload['answers'][0]['hi']='1'
        elif mutation=='pid':payload['worker_commit']['worker_pid']+=1
        data=progress.encoded(payload);payloadpath.write_bytes(data)
        ack['payload_sha256']=hashlib.sha256(data).hexdigest()
    ackpath.write_bytes(progress.encoded(ack))
    with pytest.raises((completion.CompletionRefused,ValueError)):
        progress.recover(output,**kwargs)


def test_unacknowledged_next_slot_cannot_destroy_previous_checkpoint(tmp_path):
    output,kwargs=owned_stall(tmp_path,'publication')
    ack=json.loads(Path(str(output)+'.checkpoint.commit.json').read_text())
    Path(str(output)+'.checkpoint.%d.json'%(1-ack['slot'])).write_text('{interrupted write')
    result,_=progress.recover(output,**kwargs)
    assert result['published']==1


if __name__=='__main__':child()
