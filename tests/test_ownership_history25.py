"""Completed unrelated history must cost no scan, without hiding live children."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from pgm.runtime import attempts, ownership_journal as journal
from pgm.runtime.supervise import group_members, kill_group_and_wait


def write(path, rows, mode='w'):
    with path.open(mode) as stream:
        for row in rows:
            stream.write(json.dumps(row)+'\n')


def registration(jid, parent, pid):
    return dict(jid=jid, parent_jid=parent, pgid=pid, pid=pid, leader_create_time=1.0)


def test_prelaunch_prefix_is_skipped_but_new_legacy_and_concurrent_records_remain(tmp_path):
    path=tmp_path/'groups.jsonl'
    old=[registration('old-'+str(i),None,100+i) for i in range(1000)]
    write(path,old); cursor=journal.bookmark(path); prefix=path.read_bytes()
    new=[registration('child','fresh',12),registration('fresh',None,11),
         registration('sibling','other',13),registration('grandchild','child',14)]
    write(path,new,'a')
    rows,work=journal.read(path,cursor)
    assert rows==new and work['cursor_used']
    assert work['skipped_prefix_bytes']==len(prefix) and work['registrations']==4
    assert work['scanned_bytes']==path.stat().st_size-len(prefix)
    assert journal.read(path)[0]==old+new  # Ancestors retain the complete history.


@pytest.mark.parametrize('change',['replacement','truncation','boundary','invalid'])
def test_unusable_bookmark_falls_back_to_full_journal(tmp_path,change):
    path=tmp_path/'groups.jsonl';write(path,[registration('old',None,1)])
    cursor=journal.bookmark(path)
    if change=='replacement':
        other=tmp_path/'replacement';write(other,[registration('new',None,2)]);other.replace(path)
    elif change=='truncation':path.write_text('{}\n')
    elif change=='boundary':write(path,[registration('new',None,2)])
    else:cursor['offset']='not an integer'
    expected=[json.loads(line) for line in path.read_text().splitlines()]
    rows,work=journal.read(path,cursor)
    assert rows==expected and not work['cursor_used'] and work['skipped_prefix_bytes']==0


def test_interrupted_append_never_creates_a_skippable_boundary(tmp_path):
    path=tmp_path/'groups.jsonl';path.write_text('{"jid":')
    assert journal.bookmark(path) is None
    with pytest.raises(ValueError):journal.read(path)
    with path.open('a') as stream:stream.write('"old"}\n')
    cursor=journal.bookmark(path)
    with path.open('a') as stream:stream.write('{"jid":')
    with pytest.raises(ValueError):journal.read(path,cursor)


def test_closed_attempt_never_reads_shared_history(tmp_path,monkeypatch):
    ledger=tmp_path/'attempt.jsonl'
    write(ledger,[dict(kind='START',jid='fresh',owner_dir=str(tmp_path)),
                  dict(kind='SPAWNED',**registration('fresh',None,11)),
                  dict(kind='RECEIPT',jid='fresh',cleanup_unresolved=False,
                       group_empty_at_receipt=True,nested_groups_live_at_receipt=0)])
    original=attempts.ledger_records
    def read(path,**kwargs):
        assert path==ledger, 'a terminal receipt must not trigger a history scan'
        return original(path,**kwargs)
    monkeypatch.setattr(attempts,'ledger_records',read)
    groups,established,_=attempts.owned_groups(ledger)
    assert established and set(groups)=={11}


@pytest.mark.parametrize('receipt',[None,dict(jid='other'),dict(jid='fresh',cleanup_unresolved=True),
    dict(jid='fresh',cleanup_unresolved=False,group_empty_at_receipt=True,nested_groups_live_at_receipt=1)])
def test_unclosed_attempt_recovers_full_nested_history(tmp_path,receipt):
    ledger=tmp_path/'attempt.jsonl'
    rows=[dict(kind='START',jid='fresh',owner_dir=str(tmp_path),registration_cursor={'offset':10**9}),
          dict(kind='SPAWNED',**registration('fresh',None,11))]
    if receipt:rows.append(dict(kind='RECEIPT',**receipt))
    write(ledger,rows)
    write(tmp_path/'groups.jsonl',[registration('unrelated',None,99),
        registration('child','fresh',12),registration('grandchild','child',13)])
    groups,established,_=attempts.owned_groups(ledger)
    assert not established and set(groups)=={11,12,13}


def test_real_nested_survivor_is_reaped_with_a_large_old_prefix(tmp_path):
    """Kill the nested supervisor first; its separate worker group must survive until the outer owner reaps it."""
    root=Path(__file__).resolve().parents[1]
    owner=tmp_path/'owner';owner.mkdir();groups=owner/'groups.jsonl'
    write(groups,[registration('old-'+str(i),None,10**8+i) for i in range(1000)])
    prefix=groups.stat().st_size
    outer=tmp_path/'outer.jsonl';inner=tmp_path/'inner.jsonl';pidfile=tmp_path/'worker.pid'
    script=tmp_path/'nested.py'
    script.write_text('''import json,os,subprocess,sys,time
from pathlib import Path
ledger=Path(sys.argv[1]);pidfile=Path(sys.argv[2])
p=subprocess.Popen([sys.executable,'-m','pgm.supervision','--ledger',str(ledger),
 '--scope','test','--job','abandoned','--timeout','5','--',sys.executable,'-c','import time;time.sleep(10)'])
deadline=time.monotonic()+3
try:
 while time.monotonic()<deadline:
  path=Path(os.environ['GBIDI_OWNER_DIR'])/'groups.jsonl'
  rows=[json.loads(x) for x in path.read_text().splitlines()]
  owned=[r for r in rows if r.get('ledger')==str(ledger)]
  if owned:
   pidfile.write_text(str(owned[-1]['pgid']));p.kill();p.wait(timeout=1);break
  time.sleep(.005)
 else:raise RuntimeError('nested registration absent')
finally:
 if p.poll() is None:p.kill();p.wait(timeout=1)
''')
    env=dict(os.environ,PYTHONPATH=str(root/'src'),GBIDI_OWNER_DIR=str(owner),GBIDI_PARENT_JID='test-ancestor')
    try:
        result=subprocess.run([sys.executable,'-m','pgm.supervision','--ledger',str(outer),
            '--scope','test','--job','outer','--timeout','5','--interval','.005','--',
            sys.executable,str(script),str(inner),str(pidfile)],env=env,capture_output=True,text=True,timeout=8)
        receipt=[json.loads(x) for x in outer.read_text().splitlines() if json.loads(x)['kind']=='RECEIPT'][-1]
        assert result.returncode==1 and receipt['outcome']=='COMPLETED_NESTED_SURVIVORS_KILLED',result.stderr
        assert receipt['nested_groups_registered']==1 and receipt['nested_groups_killed']==1
        assert receipt['nested_groups_live_at_receipt']==0 and not receipt['cleanup_unresolved']
        assert receipt['ownership_journal_scan']['skipped_prefix_bytes']==prefix
        assert receipt['ownership_journal_scan']['registrations']==2
        assert not group_members(int(pidfile.read_text()))
        assert len(groups.read_text().splitlines())==1002
    finally:
        if pidfile.exists():kill_group_and_wait(int(pidfile.read_text()),wait_s=.3)
