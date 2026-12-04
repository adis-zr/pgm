"""Six paired trials per history size; no inference or model-specific policy."""
import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time


def save(path,value):path.write_text(json.dumps(value,indent=2)+'\n')


def resolve(a):
    from pgm.runtime import attempts
    path=a.out/'groups.jsonl';original=attempts.ledger_records;scans=[]
    def read(p,**kwargs):
        rows=original(p,**kwargs)
        if p==path:scans.append(dict(bytes=p.stat().st_size,registrations=len(rows)))
        return rows
    attempts.ledger_records=read
    start=time.perf_counter();cpu=time.process_time()
    groups,established,receipt=attempts.owned_groups(a.out/'closed.jsonl')
    result=dict(wall_s=time.perf_counter()-start,cpu_s=time.process_time()-cpu,
        groups=sorted(groups),established=established,scans=scans)
    assert result['groups']==[11] and established
    save(a.out/'resolution.json',result)


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True)
    p.add_argument('--before',type=Path);p.add_argument('--after',type=Path)
    p.add_argument('--resolve',action='store_true');a=p.parse_args()
    if a.resolve:return resolve(a)
    a.out.mkdir(parents=True,exist_ok=False)
    roots={'BEFORE':a.before.resolve(),'AFTER':a.after.resolve()}
    freeze=dict(repetitions=6,history_sizes=[0,1000,10000],roots={k:str(v) for k,v in roots.items()},
        commits={k:subprocess.check_output(['git','rev-parse','HEAD'],cwd=v,text=True).strip() for k,v in roots.items()})
    save(a.out/'FREEZE.json',freeze);records=[]
    for n in freeze['history_sizes']:
        prefix=''.join(json.dumps(dict(jid='historical-'+str(i),parent_jid=None,
            pid=10**8+i,pgid=10**8+i,leader_create_time=1.0))+'\n' for i in range(n))
        for rep in range(6):
            for arm in (['BEFORE','AFTER'] if rep%2==0 else ['AFTER','BEFORE']):
                folder=a.out/f'{n}-{rep}-{arm}';folder.mkdir()
                (folder/'groups.jsonl').write_text(prefix)
                rows=[dict(kind='START',jid='closed',owner_dir=str(folder)),
                    dict(kind='SPAWNED',jid='closed',pid=11,pgid=11,leader_create_time=1.0),
                    dict(kind='RECEIPT',jid='closed',cleanup_unresolved=False,
                        group_empty_at_receipt=True,nested_groups_live_at_receipt=0)]
                (folder/'closed.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in rows))
                env=dict(os.environ,PYTHONPATH=str(roots[arm]/'src'))
                env.pop('PGM_RUNTIME_TRACE_DIR',None)
                subprocess.run([sys.executable,__file__,'--resolve','--out',str(folder)],env=env,check=True,timeout=5)
                resolution=json.loads((folder/'resolution.json').read_text())
                env.update(GBIDI_OWNER_DIR=str(folder),GBIDI_PARENT_JID='diagnostic-parent')
                start=time.perf_counter()
                with (folder/'stderr.log').open('w') as err:
                    completed=subprocess.run([sys.executable,'-m','pgm.supervision','--ledger',str(folder/'run.jsonl'),
                        '--scope','history-diagnostic','--job','same-work','--timeout','3','--interval','.005','--',
                        sys.executable,'-c','pass'],env=env,stdout=subprocess.PIPE,stderr=err,timeout=5)
                total=time.perf_counter()-start
                rows=[json.loads(x) for x in (folder/'run.jsonl').read_text().splitlines()]
                receipt=next(x for x in reversed(rows) if x['kind']=='RECEIPT')
                assert completed.returncode==0 and receipt['natural_completion'] and receipt['nested_groups_registered']==0
                assert len((folder/'groups.jsonl').read_text().splitlines())==n+1
                scan=receipt.get('ownership_journal_scan',dict(cursor_used=False,skipped_prefix_bytes=0,
                    scanned_bytes=(folder/'groups.jsonl').stat().st_size,registrations=n+1))
                assert scan['registrations']==(1 if arm=='AFTER' else n+1)
                assert len(resolution['scans'])==(0 if arm=='AFTER' else 1)
                records.append(dict(history=n,rep=rep,arm=arm,resolution=resolution,supervisor_scan=scan,
                    supervisor_wall_s=receipt['wall_s'],supervisor_cpu_s=receipt['total_process_cpu_s']-receipt['entry_process_cpu_s'],
                    total_wall_s=total,complete=True))
    save(a.out/'RECORDS.json',records)
    summary=[]
    for n in freeze['history_sizes']:
        for arm in roots:
            rows=[r for r in records if r['history']==n and r['arm']==arm]
            summary.append(dict(history=n,arm=arm,n=len(rows),
                resolution_wall_s=statistics.median(r['resolution']['wall_s'] for r in rows),
                resolution_cpu_s=statistics.median(r['resolution']['cpu_s'] for r in rows),
                supervisor_wall_s=statistics.median(r['supervisor_wall_s'] for r in rows),
                supervisor_cpu_s=statistics.median(r['supervisor_cpu_s'] for r in rows),
                total_wall_s=statistics.median(r['total_wall_s'] for r in rows),
                scanned_registrations=sorted(set(r['supervisor_scan']['registrations'] for r in rows))))
    save(a.out/'SUMMARY.json',summary);print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
