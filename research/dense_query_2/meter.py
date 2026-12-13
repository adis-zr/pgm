"""One process tree at a time. Linux subreaper catches detached grandchildren."""
import ctypes, datetime, hashlib, json, os, subprocess, sys, time
from pathlib import Path

import psutil

CPU, CAP = 8, 3 << 30
sys.set_int_max_str_digits(100000)
THREADS = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
           'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')

def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def tree(p):
    return {str(f.relative_to(p)):sha(f) for f in sorted(p.rglob('*')) if f.is_file()}

def read(p):
    return json.loads(p.read_bytes())

def write(p, obj):
    with p.open("x") as f:
        json.dump(obj, f, sort_keys=True, indent=2, allow_nan=False, default=str)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())

def require(condition, msg):
    if not condition:
        raise ValueError(msg)

def monitor(args, folder, audit=False, short=False):
    def place():
        os.sched_setaffinity(0, {CPU})
    require(ctypes.CDLL(None).prctl(36,1,0,0,0)==0, 'subreaper')
    parent=psutil.Process()
    require(not parent.children(), 'serial lane not empty')
    require(CPU in os.sched_getaffinity(0),'CPU unavailable')
    tag='audit' if audit else 'call'
    limit=180. if audit else 19.5
    watch=180. if audit else 20.
    budget=.001 if short else limit
    env={k:v for k,v in os.environ.items() if k in (
        'PATH','HOME','CXX','CC','LD_LIBRARY_PATH','LIBRARY_PATH','CPATH',
        'PGM_NATIVE_CACHE','LANG','LC_ALL','TZ','PYTHONNOUSERSITE','PYTHONDONTWRITEBYTECODE')}
    env.update(dict.fromkeys(THREADS,'1'))
    peak=0
    samples=0
    violation=None
    seen={}
    gap=0.
    reaped=[]
    with (folder/(tag+'.out')).open('xb') as out, (folder/(tag+'.err')).open('xb') as err:
        timestamp=utc()
        cpu0=time.process_time()
        start=last=time.monotonic()
        cmd=list(map(str,args))
        if not audit:
            cmd.extend([str(start),str(start+budget)])
        proc=subprocess.Popen(cmd,cwd=folder,env=env,start_new_session=True,
                              stdout=out,stderr=err,preexec_fn=place)
        while True:
            pid,status,usage=os.wait4(proc.pid,os.WNOHANG)
            if pid: break
            rss=0
            for p in parent.children(recursive=True):
                try:
                    r=p.memory_info().rss
                    rss+=r
                    hi=0
                    for s in Path('/proc',str(p.pid),'status').read_text().splitlines():
                        if s.startswith('VmHWM:'):
                            hi=int(s.split()[1])*1024
                    item=seen.setdefault(p.pid,dict(peak=0,hwm=0,affinity=p.cpu_affinity()))
                    item['peak']=max(item['peak'],r)
                    item['hwm']=max(item['hwm'],hi)
                except (psutil.NoSuchProcess, FileNotFoundError, ProcessLookupError):
                    pass
            peak=max(peak,rss)
            samples+=1
            now=time.monotonic()
            gap=max(gap,now-last)
            last=now
            left=start+watch-now
            if left<=0 or peak>CAP:
                violation='watchdog' if left<=0 else 'memory'
                for p in parent.children(recursive=True):
                    try: p.kill()
                    except psutil.NoSuchProcess: pass
                _,status,usage=os.wait4(proc.pid,0)
                break
            time.sleep(min(.008,left))
        proc.returncode=os.waitstatus_to_exitcode(status)
        while True:
            children=parent.children()
            if not children: break
            for p in children:
                try: p.kill()
                except psutil.NoSuchProcess: pass
                try:
                    pid,s,u=os.wait4(p.pid,0)
                    reaped.append([pid,s,u.ru_utime+u.ru_stime,u.ru_maxrss*1024])
                except ChildProcessError: pass
    end=time.monotonic()
    wall=end-start
    hwm=max([usage.ru_maxrss*1024]+[v['hwm'] for v in seen.values()]+[c[3] for c in reaped])
    if not violation:
        if hwm>CAP: violation='memory'
        elif reaped: violation='residual'
        elif any(x['affinity']!=[CPU] for x in seen.values()): violation='placement'
        elif wall>limit: violation='late'
    return dict(command=cmd,start_utc=timestamp,end_utc=utc(),start=start,end=end,cold_s=wall,
                cpu_s=usage.ru_utime+usage.ru_stime+sum(c[2] for c in reaped),
                monitor_cpu_s=time.process_time()-cpu0,peak_rss=peak,hwm_bytes=hwm,
                sampling_sleep_s=.008,gap_s=max(gap,end-last),samples=samples,processes=seen,exit=proc.returncode,
                budget_s=budget,limit_s=limit,watchdog_s=watch,memory_bytes=CAP,
                violation=violation,ok=violation is None and proc.returncode==0,
                residual_reaped=reaped,cpu=CPU,threads={k:env[k] for k in THREADS})
