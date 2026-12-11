"""Owned phase journal and two-slot checkpoints of already checked answers.

Only a worker with a bound query may write a checkpoint. Phase records are
strictly diagnostic. The commit acknowledges bytes already replaced on disk;
its timestamp is sampled AFTER replacement. An interrupted next write cannot
clobber the previous committed slot. Parent acceptance still requires bounded
files, the original launch/contract identity, independent row validation, clean
owned-tree termination and the original request return deadline.
"""
from contextvars import ContextVar
from hashlib import sha256
import json
import os
from pathlib import Path
import time

from ..validation.publication import normalize_result, merge_row

_active = ContextVar('pgm_worker_progress', default=None)
SCHEMA = 'pgm.checked-checkpoint/1'


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False, default=str).encode()


def atomic(path, data):
    temporary = path.with_name(path.name+'.tmp')
    with temporary.open('wb') as stream:
        stream.write(data)
    os.replace(temporary, path)


class WorkerProgress:
    def __init__(self, output, nonce, started, deadline):
        self.output=Path(output); self.nonce=nonce;self.started=started;self.deadline=deadline
        self.current=None;self.bound=None;self.problem=None;self.commit=None;self.metadata=None
        self.sequence=0;self.rows={};self.has_witness=False
        self.output.parent.mkdir(parents=True,exist_ok=True)

    def path(self, suffix):return Path(str(self.output)+suffix)

    def phase(self, name):
        if name == self.current:return
        atomic(self.path('.phase.json'),encoded(dict(schema='pgm.phase/1',attempt_nonce=self.nonce,
            phase=name,entered_monotonic=time.monotonic(),process_cpu_s=time.process_time(),pid=os.getpid())))
        self.current=name

    def bind(self, bound, problem, commit, metadata):
        self.bound=bound;self.problem=problem;self.commit=commit;self.metadata=metadata

    def invalidate(self):
        self.path('.checkpoint.commit.json').unlink(missing_ok=True)

    def checkpoint(self, raw):
        if self.bound is None or self.commit is None:return
        # Validate the full original inventory before transporting query rows.
        emission=tuple((v,a) for v,a in self.problem.requested_coordinates if v not in self.bound.evidence)
        checked=normalize_result(raw,self.bound.inventory,self.bound.binding,self.problem.epsilon,
            publication_inventory=emission)
        if checked.get('positive_mass_witness') is not True:return checked
        selected=dict(self.rows)
        for row in checked['answers']:
            if row['guarantee']=='NOT_PUBLISHED':continue
            key=(row['var'],row['state'])
            if key in selected:merge_row(dict(selected),key,row)
            else:selected[key]=row
        if len(selected)==len(self.rows) and self.has_witness:return checked
        # A compact transport record; costs and phase journals cannot certify.
        if not self.rows:
            # There is no union to check: every selected row came from the ONE
            # full-inventory validation immediately above. Keep the compact
            # checkpoint schema, not the backend's arbitrary diagnostic payload.
            payload={k:checked[k] for k in ('answers','positive_mass_witness','binding',
                                           'K','published','guarantee')}
            payload['outcome']='COMPLETE' if checked['published']==checked['K'] else 'PARTIAL'
            if 'publication_projection' in checked:
                payload['publication_projection']=dict(checked['publication_projection'])
        else:
            # Separately valid batches need not have a jointly feasible simplex.
            # Preserve the full combined check and the first checked row rule.
            payload=normalize_result(dict(answers=list(selected.values()),positive_mass_witness=True,
                binding=self.bound.binding,outcome='PARTIAL'),self.bound.inventory,self.bound.binding,
                self.problem.epsilon,publication_inventory=emission)
        # Retain replay inputs for checked joint-field rows even if the
        # worker exits during the subsequent full-record write. No points
        # or hidden coordinates are duplicated in this bounded witness.
        field = (checked.get('mechanism') or {}).get('joint_field')
        if field and field.get('status') == 'CERTIFIED':
            payload['mechanism'] = dict(joint_field=field)
        payload.update(self.metadata)
        payload.update(worker_commit=dict(self.commit,publication_monotonic=None),
            query_problem=self.problem.compact_record(),hard_deadline_respected=True,
            checkpoint_phase=self.current,wall_s=max(0.,time.monotonic()-self.started))
        data=encoded(payload);slot=self.sequence%2
        if time.monotonic()>self.deadline:return checked
        atomic(self.path('.checkpoint.%d.json'%slot),data)
        ready=time.monotonic()  # payload is now visible; never timestamp before encoding/writing
        if ready>self.deadline:return checked
        ack=dict(schema=SCHEMA,attempt_nonce=self.nonce,slot=slot,sequence=self.sequence,
            payload_sha256=sha256(data).hexdigest(),payload_ready_monotonic=ready)
        atomic(self.path('.checkpoint.commit.json'),encoded(ack))
        self.sequence+=1;self.rows=selected;self.has_witness=True
        return checked


def phase(name):
    progress=_active.get()
    if progress is not None:progress.phase(name)


def checkpoint(raw):
    progress=_active.get()
    if progress is not None:return progress.checkpoint(raw)


def recover(output, *, read, expected, records, process_pid, process_create_time,
            attempt_start, work_deadline, cleanup, problem, limit):
    from .completion import validate_completion, CompletionRefused
    from .envelope import finite_time
    path=lambda suffix:Path(str(output)+suffix)
    ack=read(path('.checkpoint.commit.json'),min(limit,16384))
    if (not isinstance(ack,dict) or ack.get('schema')!=SCHEMA
            or ack.get('attempt_nonce')!=expected['attempt_nonce']
            or type(ack.get('slot')) is not int or ack['slot'] not in (0,1)
            or type(ack.get('sequence')) is not int or ack['sequence']<0
            or ack['sequence']%2!=ack['slot']
            or not finite_time(ack.get('payload_ready_monotonic'))
            or not attempt_start<=ack['payload_ready_monotonic']<=work_deadline):
        raise CompletionRefused('invalid or late checkpoint acknowledgement')
    payload=read(path('.checkpoint.%d.json'%ack['slot']),limit)
    if sha256(encoded(payload)).hexdigest()!=ack.get('payload_sha256'):
        raise CompletionRefused('checkpoint payload digest mismatch')
    if not isinstance(payload.get('worker_commit'),dict) or payload['worker_commit'].get('publication_monotonic') is not None:
        raise CompletionRefused('checkpoint timestamp must come from its post-write acknowledgement')
    payload['worker_commit']['publication_monotonic']=ack['payload_ready_monotonic']
    validate_completion(payload,expected=expected,records=records,process_pid=process_pid,
        process_create_time=process_create_time,attempt_start=attempt_start,work_deadline=work_deadline,
        cleanup=cleanup,problem=problem,checkpoint=True)
    return payload,ack
