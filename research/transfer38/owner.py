"""Serial Linux subreaper. Each invocation continues an already closed prefix only."""
import ctypes,datetime,fcntl,hashlib,json,math,os,psutil,signal,subprocess as sp,sys,time,traceback
from pathlib import Path as P
from check import verify,load,sha,work
now=time.monotonic
here=P(__file__).resolve().parent;repo=here.parents[1];doc=repo/'documentation/transfer38'
root=repo.parent/'fm38'; runs=root/'runs'; runs.mkdir(exist_ok=True)
inventory=load(doc/'INVENTORY.json');jobs=inventory['jobs']
ident=load(root/'setup/identity.json');env=load(root/'setup/env.json')
owner=psutil.Process();cap=3072<<20
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def path(j):return runs/j['id']
def write(p,x):
    with p.open('w') as f:
        json.dump(x,f,sort_keys=True,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
def journal(x):
    with (root/'ledger.jsonl').open('a') as f:
        f.write(json.dumps(x,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())
def children():return owner.children(recursive=True)
def sample(g,record):
    rss=0
    for c in children():
        try:
            rss+=c.memory_info().rss
            pg=os.getpgid(c.pid)
            if pg>1 and pg!=os.getpgrp():g.add(pg)
            record['pids'][str(c.pid)]=dict(created=c.create_time(),pgid=pg)
        except (ProcessLookupError,psutil.NoSuchProcess):pass
    own=owner.memory_info().rss
    record['samples']+=1
    record['peak_tree_rss_bytes']=max(record['peak_tree_rss_bytes'],rss)
    record['peak_including_owner_bytes']=max(record['peak_including_owner_bytes'],rss+own)
    return rss+own
def live(groups):
    result=[]
    for group in groups:
        try:os.killpg(group,0)
        except ProcessLookupError:continue
        result.append(group)
    return sorted(result)
def clean(p,groups,folder,r):
    if p:groups.add(p.pid)
    for x in (folder/'registrations').glob('groups.jsonl'):
        for line in x.read_text().splitlines():
            try:
                gp=json.loads(line)['pgid'];assert type(gp) is int and gp>1 and gp!=os.getpgrp()
                groups.add(gp)
            except Exception:r['journal_error']=True
    until=now()+2
    while True:
        if p:p.poll()
        for c in children():
            try:
                if c.is_running() and c.status()!=psutil.STATUS_ZOMBIE:
                    gp=os.getpgid(c.pid)
                    if gp in groups and gp!=os.getpgrp():os.killpg(gp,signal.SIGKILL)
                    else:c.kill()
                    r['killed'].append(c.pid)
            except (psutil.NoSuchProcess,ProcessLookupError):pass
        if p and p.poll() is None:
            try:p.wait(.03)
            except sp.TimeoutExpired:continue
        try:
            while os.waitpid(-1,os.WNOHANG)[0]:pass
        except ChildProcessError:pass
        if not children() and not live(groups):break
        if now()>=until:break
        time.sleep(.005)
    r.update(groups=sorted(groups),live_groups=live(groups),live_descendants=[c.pid for c in children()],
             rc=p.returncode if p else None,leader_reaped=p is None or p.returncode is not None)
    r['closed']=not (r['live_groups'] or r['live_descendants'] or r.get('journal_error')) and r['leader_reaped']
def check_inputs(j,inputs):
    for c in j.get('cases',[j]):
        f=inputs/c['model'];assert c['binding']==dict(model_sha256=sha(f),evidence_sha256=sha(P(str(f)+'.evid')))
        if 'query' in c:assert sha(inputs/c['query'])==c['query_sha256']
    for name,h in ident['native'].items():assert sha(root/name)==h
    for name,h in ident['files'].items():assert sha(P(ident['installed']).parent/name)==h
def do_job(j,index,prior,freeze):
    folder=path(j);folder.mkdir();out=folder/'result.json';job=folder/'job.json'
    inputs=root/'controls' if j['arm']=='preservation' else doc/'fixtures'
    public=j['arm'] in ('primary','preservation')
    program=here/('probe.py' if public else 'oracle.py')
    cmd=[ident['python'],'-I','-B',str(program),str(job),str(inputs),str(out)]
    if public:cmd.append(ident['installed'])
    registration=folder/'registrations';registration.mkdir()
    childenv={**os.environ,**env,'GBIDI_OWNER_DIR':str(registration),'GBIDI_PARENT_JID':j['id']}
    write(job,j);remaining=jobs[index+1:]
    protection=[k for k in remaining if k['arm'] in ('primary','preservation')]
    assert index+1+len(remaining)<=48 and prior+j['outer']+sum(k['outer'] for k in remaining)<=3600
    r=dict(id=j['id'],arm=j['arm'],slot=index+1,utc=utc(),prior_s=prior,reserved_s=j['outer'],prospective_s=prior+j['outer'],
           protected_remaining_s=sum(k['outer'] for k in protection),protected_remaining_slots=len(protection),
           all_remaining_caps_s=sum(k['outer'] for k in remaining),config_sha256=sha(job),inventory_sha256=sha(doc/'INVENTORY.json'),
           payload_sha256=sha(program),env_sha256=sha(root/'setup/env.json'),commit=freeze,cmd=cmd,owner_pid=os.getpid())
    journal(dict(kind='RESERVE',**r))
    t=now();deadline=t+j['outer'];p=None;groups=set()
    r.update(start=t,deadline=deadline,pids={},peak_tree_rss_bytes=0,peak_including_owner_bytes=0,samples=0,killed=[],closed=False,status='RESERVED')
    try:
        check_inputs(j,inputs)
        with (folder/'stdout.log').open('wb') as so,(folder/'stderr.log').open('wb') as se:
            r['launch_at']=now()
            try:
                p=sp.Popen(cmd,stdout=so,stderr=se,env=childenv,cwd=root/'runner',start_new_session=True,stdin=sp.DEVNULL)
            except BaseException:
                r['status']='LAUNCH_FAILED';r['exception']=traceback.format_exc()
            if p is not None:
                groups.add(p.pid);r.update(pid=p.pid,spawned_at=now(),status='RUNNING')
                journal(dict(kind='SPAWNED',id=j['id'],pid=p.pid,pgid=p.pid,at=r['spawned_at']))
                while p.poll() is None:
                    rss=sample(groups,r)
                    if rss>cap or now()>=deadline-.05:
                        r['status']='MEMORY_EXIT' if rss>cap else 'EXTERNAL_TIMEOUT';break
                    time.sleep(.008)
                if r['status']=='RUNNING':r['status']='EXITED' if p.returncode==0 else 'NONZERO_EXIT'
            r['exit_seen']=now()
    except BaseException:
        r.update(status='INPUT_OR_OWNER_ERROR',exception=traceback.format_exc())
    finally:
        clean(p,groups,folder,r);r['cleanup_end']=now()
    try:
        if not r['closed']:r['status']='UNRESOLVED_OWNERSHIP'
        if r['status']=='EXITED':
            if r['killed']:raise RuntimeError('unexpected survivor after natural return')
            def limit(*_):
                if now()>=deadline or owner.memory_info().rss>cap:raise TimeoutError('owner checking limit')
                sample(groups,r)
            signal.signal(signal.SIGALRM,limit);signal.setitimer(signal.ITIMER_REAL,.025,.025)
            try:
                check_inputs(j,inputs);r['result_sha256']=sha(out)
                if public:
                    v=verify(j,folder,inputs,root);write(folder/'validation.json',v)
                    r.update(api_outcome=v['outcome'],validation=v['status'],published=v['published'],complete=v['complete'],api_in_time=v['api_in_time'])
                    executed=work(load(out),j,root)
                    write(folder/'work.json',executed)
                    r['work_checks']=[a.get('reconciled') for a in executed]
                else:
                    d=load(out)
                    if j['arm']=='diagnostic':
                        assert len(d)==8 and all(v['agrees'] and v['Z']==v['raw_enumeration']['Z']>0 and v['numerators']==v['raw_enumeration']['numerators'] for v in d)
                    else:
                        assert d['binding']==j['binding'] and d['case']==j['case'] and d['Z']>0 and len(d['numerators'])==j['n']
                        assert all(sum(row)==d['Z'] and min(row)>=0 for row in d['numerators'])
                r['status']='COMPLETED'
            finally:signal.setitimer(signal.ITIMER_REAL,0)
        if out.exists():r['result_sha256']=sha(out)
    except BaseException:
        r.update(status='CHECK_FAILED',exception=traceback.format_exc())
    sample(groups,r);r['check_end']=now()
    r['postcheck_live_groups']=live(groups);r['postcheck_children']=[c.pid for c in children()]
    r['closed']=r['closed'] and not r['postcheck_live_groups'] and not r['postcheck_children']
    r['hashes']={str(z.relative_to(folder)):sha(z) for z in folder.rglob('*') if z.is_file()}
    r['end']=now();elapsed=r['end']-t
    r.update(end_utc=utc(),owned_s=elapsed,debit_s=math.ceil(elapsed)+1,
        cumulative_s=prior+math.ceil(elapsed)+1,within_cap=elapsed<=j['outer'] and r['peak_including_owner_bytes']<=cap)
    r['stop']=not r['closed'] or r['status'] in ('CHECK_FAILED','INPUT_OR_OWNER_ERROR','UNRESOLVED_OWNERSHIP') or (not public and r['status']!='COMPLETED')
    write(folder/'terminal.json',r);journal(dict(kind='TERMINAL',**r))
    done=now()
    journal(dict(kind='CLOSE',id=j['id'],at=done,through_terminal_s=done-t,terminal_sha256=sha(folder/'terminal.json'),covered=done-t<=r['debit_s']))
    print(index+1,j['id'],r['status'],r.get('api_outcome',''),r.get('published',''),round(elapsed,4),'s',r['cumulative_s'],'charged',r.get('exception',''),flush=True)
    if done-t>r['debit_s'] or r['stop']:raise SystemExit('halt after '+j['id'])
    return r['cumulative_s']
def main():
    lock=(root/'serial.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    assert ctypes.CDLL(None).prctl(36,1,0,0,0)==0 and not children()
    assert len(jobs)==41 and sum(j['outer'] for j in jobs)==2502
    assert not sp.check_output(['git','status','--porcelain'],cwd=repo)
    freeze=sp.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()
    assert sp.check_output(['git','rev-parse','HEAD:src','HEAD:tests'],cwd=repo,text=True).split()==load(root/'setup/start.json')['tree'][1:]
    assert all(sha(root/k)==v for k,v in inventory['external'].items())
    assert sha(here/'generate.py')==inventory['generator']
    prefix=load(root/'setup/start.json')
    def remaining_time():return 14400-(time.time()-datetime.datetime.fromisoformat(prefix['utc']).timestamp())
    prior=0;end=int(sys.argv[1]);assert 0<end<=len(jobs)
    for i,j in enumerate(jobs[:end]):
        if path(j).exists():
            r=load(path(j)/'terminal.json')
            assert r['id']==j['id'] and r['closed'] and not r['stop'] and r['prior_s']==prior
            prior=r['cumulative_s'];continue
        assert not children() and remaining_time()>j['outer']+2
        if i:
            last=jobs[i-1];z=load(path(last)/'terminal.json')
            assert z['closed'] and not live(z['groups'])
        prior=do_job(j,i,prior,freeze)
if __name__=='__main__':main()
