"""Serial diagnostic owner. Invoke once from repository root with a NEW output path."""
import os, sys, time, signal, resource, json, hashlib, subprocess, pathlib, psutil, fcntl
from pathlib import Path
P = Path('research/promedas37')
D = Path('documentation/promedas37')
JOBS = ('contexts','bounds','recurrences','dense6','split6','inventory')
NS = 10**9
def stamp(): return time.monotonic_ns()
def put(path,obj):
    with path.open('x') as f:
        json.dump(obj,f,sort_keys=True,indent=2)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def limits():
    resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    signal.alarm(110)
def no_group(pid):
    try: os.killpg(pid,0)
    except ProcessLookupError: return True
    return False
def run(out):
    assert __debug__ and sys.version_info[:2] == (3,12)
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,resource.getrlimit(resource.RLIMIT_AS)[1]))
    out.mkdir(parents=True,exist_ok=False)
    locker=(out/'owner.lock').open('x')
    fcntl.flock(locker,fcntl.LOCK_EX|fcntl.LOCK_NB)
    old=json.loads((D/'receipts/01-contexts/TERMINAL.json').read_text())
    assert old['status']=='BLOCKED' and old['terminal_ownership_closed']
    spent=old['cumulative_ns']
    # Every job is one fresh session leader, with a no-child worker.
    # Read-only input and tool identities checked inside the reservation.
    for number,name in enumerate(JOBS,2):
        start=stamp()
        d=out/('%02d-%s'%(number,name+('-retry' if number==2 else '')))
        d.mkdir()
        reserved=122*NS
        if spent+reserved>1200*NS or number>16:
            put(d/'BLOCKED.json',dict(reason='budget',spent_ns=spent))
            break
        put(d/'RESERVED.json',dict(name=name,number=number,owner=os.getpid(),start_ns=start,
            wall_unix_ns=time.time_ns(),prior_debit_ns=spent,reserved_ns=reserved,limit_bytes=3<<30,
            internal_alarm_s=110,kill_s=115,outer_s=122,cumulative_s=1200))
        pid=None; proc=None; peak=0; samples=0; status='FAILED'; cause=None; closed=False
        cmd=[sys.executable,'-B',str(P/'worker.py'),name]
        try:
            for line in ((D/'FREEZE.sha256').read_text()+(D/'AMENDMENT_1.sha256').read_text()).splitlines():
                h,path=line.split('  ',1)
                assert sha(Path(path))==h, path
            env=dict(os.environ,PYTHONHASHSEED='0',PYTHONNOUSERSITE='1',
                     OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
            with (d/'stdout.log').open('xb') as log,(d/'stderr.log').open('xb') as err:
                proc=subprocess.Popen(cmd,env=env,start_new_session=True,preexec_fn=limits,
                                      stdin=subprocess.DEVNULL,stdout=log,stderr=err)
                pid=proc.pid
                put(d/'SPAWNED.json',dict(pid=pid,pgid=pid,cmd=cmd,spawned_ns=stamp()))
                while proc.poll() is None:
                    try:
                        root=psutil.Process(pid)
                        subtree=root.children(recursive=True)
                        rss=sum(p.memory_info().rss for p in [psutil.Process(),root,*subtree])
                        peak=max(peak,rss); samples+=1
                        if subtree: cause='unexpected_child'
                        if rss>3<<30: cause='memory'
                    except psutil.NoSuchProcess: pass
                    if stamp()-start>=115*NS: cause='timeout'
                    if cause: break
                    time.sleep(.01)
            if cause is None and proc.returncode==0:
                summary=json.loads((d/'stdout.log').read_text())
                assert summary and (d/'stderr.log').stat().st_size==0
                status='PASS'
            elif cause is None:
                cause='internal_timeout' if proc.returncode==-signal.SIGALRM else 'worker_exit'
        except BaseException as exc:
            cause=repr(exc)
        finally:
            if proc is not None:
                if not no_group(pid):
                    try: os.killpg(pid,signal.SIGKILL)
                    except ProcessLookupError: pass
                proc.wait()
                closed=no_group(pid) and not psutil.pid_exists(pid)
            else: closed=True; status='BLOCKED'
            hashes={f.name:sha(f) for f in d.iterdir()}
            end=stamp()
            # Round UP with an extra full second for final receipt/bookkeeping.
            debit=((end-start+NS-1)//NS+1)*NS
            spent+=debit
            record=dict(name=name,status=status,reason=cause,exit_code=proc.returncode if proc else None,
                pid=pid,terminal_ownership_closed=closed,end_ns=end,elapsed_ns=end-start,
                charged_ns=debit,cumulative_ns=spent,peak_sampled_bytes_including_owner=peak,samples=samples,
                output_hashes=hashes,freeze_sha256=sha(D/'FREEZE.sha256'),amendment_sha256=sha(D/'AMENDMENT_1.sha256'))
            put(d/'TERMINAL.json',record)
            print(json.dumps(record),flush=True)
            assert stamp()-start<=debit<=reserved and closed and spent<=1200*NS
            if status!='PASS': break
    put(out/'BUDGET.json',dict(jobs=number,cumulative_charged_ns=spent,limit_ns=1200*NS))
if __name__=='__main__': run(Path(sys.argv[1]))
