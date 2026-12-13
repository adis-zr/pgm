"""Serial Linux process-tree supervisor. No inference imports.

The worker, including its descendants, receives one absolute clock and core.
Polls use binary64 endpoints verbatim. Duration differences are descriptive.
No delegated cgroup mount on the acquisition host. The inherited hard address
space cap is per process. Aggregate RSS enforcement is sampled.
"""
import ctypes
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import psutil

CPU, MONITOR, CAP = 6, 7, 3 << 30
sys.set_int_max_str_digits(100000)
THREADS = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
           'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def tree(p):
    return {str(f.relative_to(p)): sha(f) for f in sorted(p.rglob('*')) if f.is_file()}


def read(p):
    return json.loads(p.read_bytes())


def sync_directory(d):
    fd = os.open(d, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write(p, obj):
    """Publish a complete file once. Link fails if a record already exists."""
    tmp = p.with_name('.' + p.name + '.writing')
    with tmp.open('x') as f:
        json.dump(obj, f, sort_keys=True, indent=2, allow_nan=False, default=str)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    os.link(tmp, p)
    tmp.unlink()
    sync_directory(p.parent)


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def child_env():
    env = {k:v for k,v in os.environ.items() if k in (
        'PATH','HOME','CXX','CC','LD_LIBRARY_PATH','LIBRARY_PATH','CPATH',
        'PGM_NATIVE_CACHE','LANG','LC_ALL','TZ','PYTHONNOUSERSITE','PYTHONDONTWRITEBYTECODE')}
    env.update(dict.fromkeys(THREADS,'1'))
    return env


def terminate(parent, killed):
    for p in parent.children(recursive=True):
        try:
            p.kill()
            killed.append(p.pid)
        except psutil.NoSuchProcess:
            pass


def cleanup(parent, reaped, killed):
    # Children may have created other process groups. A subreaper can
    # collect these orphans, even if the original leader has already exited.
    while parent.children():
        terminate(parent, killed)
        for p in parent.children():
            try:
                p.kill()
                pid, status, usage = os.wait4(p.pid, 0)
                reaped.append([pid,status,usage.ru_utime+usage.ru_stime,usage.ru_maxrss*1024])
            except (psutil.NoSuchProcess, ChildProcessError):
                pass


def monitor(args, folder, audit=False, short=False, forced=False, collect=None):
    cpus = os.sched_getaffinity(0)
    require(CPU in cpus, 'worker core unavailable')
    require(not (audit and (short or forced)), 'audit options')
    monitor_cpu = MONITOR if MONITOR in cpus else min(cpus)
    require(ctypes.CDLL(None).prctl(36,1,0,0,0)==0, 'Linux subreaper')
    parent = psutil.Process()
    require(not parent.children(), 'serial lane not empty')

    def place():
        os.sched_setaffinity(0, {CPU})
        resource.setrlimit(resource.RLIMIT_AS, (CAP, CAP))

    tag = 'audit' if audit else 'call'
    limit = 180. if audit else 19.5
    watch = 180. if audit else 20.
    budget = .001 if short else limit
    env = child_env()
    gap = 0.
    pause = .00025 if forced else .005
    peak = 0
    violation = kill_at = None
    reaped, killed, seen, polls = [], [], {}, []
    cmd = list(map(str,args))
    os.sched_setaffinity(0, {monitor_cpu})
    try:
        with (folder/(tag+'.out')).open('xb') as out, (folder/(tag+'.err')).open('xb') as err:
            timestamp = utc()
            cpu0 = time.process_time()
            start = last = time.monotonic()
            cutoff = start + budget
            hard = start + limit
            outer = start + watch
            if not audit:
                cmd.extend([repr(start), repr(cutoff)])
            proc = subprocess.Popen(cmd,cwd=folder,env=env,start_new_session=True,
                                    stdout=out,stderr=err,preexec_fn=place)
            try:
                while True:
                    pid,status,usage = os.wait4(proc.pid,os.WNOHANG)
                    if pid:
                        break
                    rss = 0
                    for p in parent.children(recursive=True):
                        try:
                            r = p.memory_info().rss
                            rss += r
                            hi = 0
                            for line in Path('/proc',str(p.pid),'status').read_text().splitlines():
                                if line.startswith('VmHWM:'):
                                    hi = int(line.split()[1])*1024
                                    break
                            affinity = p.cpu_affinity()
                            item = seen.setdefault(p.pid,dict(peak=0,hwm=0,affinity=affinity,threads=0))
                            item['peak'] = max(item['peak'],r)
                            item['hwm'] = max(item['hwm'],hi)
                            if affinity != [CPU]:
                                item['affinity'] = affinity
                                violation = 'placement'
                            item['threads'] = max(item['threads'],p.num_threads())
                        except (psutil.NoSuchProcess, FileNotFoundError, ProcessLookupError):
                            pass
                    peak = max(peak,rss)
                    now = time.monotonic()
                    polls.append((now,rss))
                    gap = max(gap, now-last)
                    last = now
                    if peak>CAP or any(v['hwm']>CAP for v in seen.values()):
                        violation = 'memory'
                    elif now>=outer:
                        violation = 'watchdog'
                    elif now>=hard:
                        violation = 'late'
                    elif forced and (folder/'dispatch.json').is_file():
                        violation = 'forced'
                    if violation:
                        kill_at = time.monotonic()
                        terminate(parent, killed)
                        _,status,usage = os.wait4(proc.pid,0)
                        break
                    time.sleep(min(pause,hard-now))
                proc.returncode = os.waitstatus_to_exitcode(status)
            finally:
                if proc.returncode is None:
                    terminate(parent,killed)
                    proc.wait()
                cleanup(parent,reaped,killed)
            for f in (out,err):
                os.fsync(f.fileno())
        # Charge visibility, external work-directory cleanup and worker exit.
        if collect is not None:
            collect()
        end = time.monotonic()
    finally:
        os.sched_setaffinity(0, cpus)
    hwm = max([usage.ru_maxrss*1024]+[v['hwm'] for v in seen.values()]+[c[3] for c in reaped])
    if not violation:
        if hwm>CAP: violation='memory'
        elif reaped: violation='residual'
        elif end>outer: violation='watchdog'
        elif end>hard: violation='late'
    return dict(command=cmd,start_utc=timestamp,end_utc=utc(),start=start,end=end,cold_s=end-start,
                cutoff=cutoff,hard_deadline=hard,watchdog=outer,
                cpu_s=usage.ru_utime+usage.ru_stime+sum(c[2] for c in reaped),
                monitor_cpu=monitor_cpu,monitor_cpu_s=time.process_time()-cpu0,peak_rss=peak,hwm_bytes=hwm,
                sampling_sleep_s=pause,gap_s=max(gap,end-last),samples=len(polls),polls=polls,
                processes=seen,exit=proc.returncode,pid=proc.pid,kill_at=kill_at,killed_pids=killed,
                budget_s=budget,limit_s=limit,watchdog_s=watch,memory_bytes=CAP,rlimit_as=CAP,
                violation=violation,ok=violation is None and proc.returncode==0,
                residual_reaped=reaped,cpu=CPU,threads={k:env[k] for k in THREADS})


def envelope(s, audit=False, short=False, forced=False):
    """Offline recheck of the acquisition supervisor's limits and decisions."""
    limit,watch = (180.,180.) if audit else (19.5,20.)
    budget = .001 if short else limit
    start,end = s['start'],s['end']
    require(all(map(math.isfinite,(start,end))) and 0<=start<=end and start<start+budget and
            (s['limit_s'],s['watchdog_s'],s['budget_s'])==(limit,watch,budget) and
            (s['cutoff'],s['hard_deadline'],s['watchdog'])==(start+budget,start+limit,start+watch)
            and s['cold_s']==end-start,'supervisor clock')
    require(s['cpu']==6 and s['monitor_cpu']==7 and s['memory_bytes']==s['rlimit_as']==CAP and
            all(s['threads'][k]=='1' for k in THREADS),'limits')
    if not audit:
        require(s['command'][-2:]==[repr(start),repr(start+budget)],'worker timestamps')
    require(all(math.isfinite(s[k]) and s[k]>=0 for k in ('monitor_cpu_s','cpu_s','gap_s'))
            and s['samples']==len(s['polls']) and s['peak_rss']==max([0]+[r for _,r in s['polls']])
            and s['hwm_bytes']>=max([0]+[p['hwm'] for p in s['processes'].values()])
            and all(type(r) is int and r>=0 for _,r in s['polls']),
            'poll accounting')
    times = [start]+[t for t,_ in s['polls']]+[end]
    require(all(a<=b for a,b in zip(times,times[1:])) and
            s['gap_s']==max(b-a for a,b in zip(times,times[1:])),'poll clocks')
    placed = all(x['affinity']==[6] for x in s['processes'].values())
    fits = max(s['peak_rss'],s['hwm_bytes'])<=CAP
    timely = end<=start+limit
    require(placed and s['violation']!='residual','residual or placement')
    if forced:
        require(s['violation']=='forced' and s['exit']==-9,'interruption control')
    if s['kill_at'] is not None:
        require(start<=s['kill_at']<=end and s['violation'] is not None,'intervention')
    if s['violation'] is None:
        require(fits and timely and not s['residual_reaped'] and not s['killed_pids'],'missed violation')
    else:
        require({'memory':not fits, 'late':not timely, 'watchdog':end>=s['watchdog'],
                 'forced':forced}.get(s['violation'],False),'unsubstantiated violation')
    require((s['violation'] is None and s['exit']==0)==s['ok'],'exit score')
    if audit:
        require(s['ok'],'audit supervision')
