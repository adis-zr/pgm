"""Serial Linux subreaper. Each invocation continues an already closed prefix only."""
import ctypes,datetime,fcntl,hashlib,json,math,os,psutil,signal,subprocess as sp,sys,time,traceback
from pathlib import Path as P
from check import verify,load,sha,work
now=time.monotonic
here=P(__file__).resolve().parent;repo=here.parents[1];doc=repo/'documentation/methodchoice39'
root=repo.parent/'evidence'; runs=root/'runs'; runs.mkdir(exist_ok=True)
inventory=load(doc/'INVENTORY.json')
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
    until=min(now()+2,r["deadline"]-.02)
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
            except sp.TimeoutExpired:
                if now()>=until:break
                continue
        try:
            while os.waitpid(-1,os.WNOHANG)[0]:pass
        except ChildProcessError:pass
        if not children() and not live(groups):break
        if now()>=until:break
        time.sleep(.005)
    r.update(groups=sorted(groups),live_groups=live(groups),live_descendants=[c.pid for c in children()],
             rc=p.returncode if p else None,leader_reaped=p is None or p.returncode is not None)
    r['closed']=not (r['live_groups'] or r['live_descendants'] or r.get('journal_error')) and r['leader_reaped']
import resource
def usage():
    u=resource.getrusage(resource.RUSAGE_CHILDREN)
    return u.ru_utime+u.ru_stime

def check_inputs(j,inputs,ident,setup):
    if 'model' in j:
        f=inputs/j['model']
        assert j['binding']==dict(model_sha256=sha(f),evidence_sha256=sha(P(str(f)+'.evid')))
        assert sha(inputs/j['query'])==j['query_sha256']
    assert ident['env']==sha(setup/'env.json') and ident['build']==sha(setup/'build.json')
    for name,h in ident['native'].items():assert sha(setup/'native-cache'/name)==h
    for name,h in ident['files'].items():assert sha(P(ident['installed'])/name)==h
    if j['arm']=='primary':
        rf='references/REF-'+j['case']+'/result.json'
        assert sha(root/rf)==inventory['external'][rf]
    if j['arm']=='preservation':
        for k,h in inventory['external'].items():
            if k.startswith('history/'+j['id']+'.'):assert sha(root/k)==h

def execute(j,prior,slot,freeze,protected):
    setup=root/'setup'/j['installation']
    ident=load(setup/'identity.json');env=load(setup/'env.json')
    folder=path(j);folder.mkdir();out=folder/'result.json';job=folder/'job.json'
    arm=j['arm']; public=arm in ('primary','preservation','calibration')
    inputs={'preservation':root/'controls','calibration':doc/'calibration'}.get(arm,repo/'documentation/transfer38/fixtures')
    if public:
        program=here/'diagnostic.py' if arm=='calibration' else here.parent/'transfer38/probe.py'
        cmd=[ident['python'],'-I','-B',str(program),str(job),str(inputs),str(out),ident['installed']]
        cwd=root/'runner'
    else:
        cwd=repo.parent/'base' if j['installation']=='base' and arm=='test' else repo
        if cwd!=repo:
            assert sp.check_output(['git','rev-parse','HEAD'],cwd=cwd,text=True).strip()=='9f300c188aa3d9557f53491803df107b65785a67'
            assert not sp.check_output(['git','status','--porcelain'],cwd=cwd)
        program=here/'fit.py' if arm=='fit' else P(__file__)
        payload=[str(program)] if arm=='fit' else ['-m','pytest','-q','-rs','--tb=short','-p','no:cacheprovider',
                                                      '--junitxml='+str(folder/'tests.xml'),*j['args']]
        if j.get('h4'):
            program=here/'supplement.py'
            assert sha(program)==j['supplement_sha256']
            payload=[str(program),str(folder),*payload]
        cmd=['/usr/bin/timeout','-k','1',str(j['inner']),ident['python'],'-B',*payload]
    registration=folder/'registrations';registration.mkdir()
    childenv={**os.environ,**env,'GBIDI_OWNER_DIR':str(registration),'GBIDI_PARENT_JID':j['id']}
    write(job,j)
    assert slot+len(protected)<=100 and prior+j['outer']+sum(x['outer'] for x in protected)<=4800
    r=dict(id=j['id'],arm=arm,slot=slot,utc=utc(),prior_s=prior,reserved_s=j['outer'],prospective_s=prior+j['outer'],
           protected_remaining_s=sum(k['outer'] for k in protected),protected_remaining_slots=len(protected),
           config_sha256=sha(job),inventory_sha256=sha(doc/'INVENTORY.json'),installation_sha256=sha(setup/'identity.json'),
           payload_sha256=sha(program),owner_sha256=sha(P(__file__)),checker_sha256=sha(here/'check.py'),
           env_sha256=sha(setup/'env.json'),commit=freeze,cmd=cmd,cwd=str(cwd),owner_pid=os.getpid())
    journal(dict(kind='RESERVE',**r))
    t=now();deadline=t+j['outer'];p=None;groups=set();u=usage();cpu=time.process_time()
    r.update(start=t,deadline=deadline,pids={},peak_tree_rss_bytes=0,peak_including_owner_bytes=0,samples=0,killed=[],closed=False,status='RESERVED')
    try:
        check_inputs(j,inputs,ident,setup)
        with (folder/'stdout.log').open('wb') as so,(folder/'stderr.log').open('wb') as se:
            r['launch_at']=now()
            try:
                if now()>=deadline-.25:raise TimeoutError('binding exceeded owner window')
                p=sp.Popen(cmd,stdout=so,stderr=se,env=childenv,cwd=cwd,start_new_session=True,stdin=sp.DEVNULL)
            except BaseException:
                r['status']='LAUNCH_FAILED';r['exception']=traceback.format_exc()
            if p is not None:
                groups.add(p.pid);r.update(pid=p.pid,spawned_at=now(),status='RUNNING')
                journal(dict(kind='SPAWNED',id=j['id'],pid=p.pid,pgid=p.pid,at=r['spawned_at']))
                while p.poll() is None:
                    rss=sample(groups,r)
                    if rss>cap or now()>=deadline-.25:
                        r['status']='MEMORY_EXIT' if rss>cap else 'EXTERNAL_TIMEOUT';break
                    time.sleep(.006)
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
                if now()>=deadline-.075 or sample(groups,r)>cap:raise TimeoutError('owner checking limit')
            signal.signal(signal.SIGALRM,limit);signal.setitimer(signal.ITIMER_REAL,.025,.025)
            try:
                check_inputs(j,inputs,ident,setup)
                if public:
                    v=verify(j,folder,inputs,root);write(folder/'validation.json',v)
                    r.update(api_outcome=v['outcome'],validation=v['status'],published=v['published'],complete=v['complete'],api_in_time=v['api_in_time'])
                    d=load(out);executed=work(d,j,root)
                    write(folder/'work.json',executed)
                    r['work_checks']=[a.get('reconciled') for a in executed]
                    assert all(all(z.values()) for z in r['work_checks'] if z is not None)
                    if arm=='calibration':
                        assert len(executed)==1 and executed[0]['reconciled'] and d['attempts'][0]['structural_route']==j['force']
                    if arm=='primary' and d['planning'].get('method_choice',{}).get('status')=='PRICED':
                        mc=d['planning']['method_choice']
                        for a in d['attempts']:
                            if a['backend']=='structural':
                                assert a['configuration']['choice_id']==mc['id'] and a['execution_plan_fingerprint']
                                if a.get('worker_commit'):assert a['worker_commit']['structural_route']==a['structural_route']
                elif arm=='fit':
                    r['fit_sha256']=sha(doc/'FIT.json')
                else:
                    assert (folder/'tests.xml').stat().st_size>0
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
    r.update(end_utc=utc(),owned_s=elapsed,debit_s=math.ceil(elapsed)+1,child_tree_cpu_s=usage()-u,owner_cpu_s=time.process_time()-cpu,
        cumulative_s=prior+math.ceil(elapsed)+1,within_cap=elapsed<=j['outer'] and r['peak_including_owner_bytes']<=cap)
    r['stop']=not r['closed'] or r['status'] in ('CHECK_FAILED','INPUT_OR_OWNER_ERROR','UNRESOLVED_OWNERSHIP') or (arm in ('fit','calibration') and r['status']!='COMPLETED')
    write(folder/'terminal.json',r);journal(dict(kind='TERMINAL',**r))
    done=now()
    journal(dict(kind='CLOSE',id=j['id'],at=done,through_terminal_s=done-t,terminal_sha256=sha(folder/'terminal.json'),covered=done-t<=r['debit_s'],outer_ok=done<=deadline))
    print(slot,j['id'],r['status'],r.get('api_outcome',''),r.get('published',''),round(done-t,4),'s',r['cumulative_s'],'charged',r.get('exception',''),flush=True)
    if done-t>r['debit_s'] or done>deadline or r['stop']:raise SystemExit('halt after '+j['id'])
    return r['cumulative_s']

def main():
    lock=(root/'serial.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    assert ctypes.CDLL(None).prctl(36,1,0,0,0)==0 and not children()
    git=lambda *a:sp.check_output(['git',*a],cwd=repo,text=True).strip()
    assert not git('status','--porcelain')
    freeze=git('rev-parse','HEAD')
    assert all(sha(root/k)==v for k,v in inventory['external'].items())
    ev=inventory['evaluation'];assert len(ev)==84 and sum(j['outer'] for j in ev)==2248
    cal=inventory['calibration'];tests=inventory['tests']
    extra=sorted(doc.glob('AMENDMENT-*.json'))
    tests=tests+[load(x)['job'] for x in extra]
    assert len(tests)<=8 and all(x['outer']<=602 and x['inner']<x['outer'] for x in tests)
    ledger=root/'ledger.jsonl'
    rows=[json.loads(x) for x in ledger.read_text().splitlines()] if ledger.exists() else []
    closed=[z for z in rows if z['kind']=='CLOSE']
    assert len(closed)==sum(z['kind']=='RESERVE' for z in rows)==len(list(runs.iterdir()))
    prefix=[z['id'] for z in closed];prior=0
    assert len(set(prefix))==len(prefix)
    for z in closed:
        p=runs/z['id']/'terminal.json';assert sha(p)==z['terminal_sha256'] and z['covered'] and z['outer_ok']
        r=load(p);assert r['prior_s']==prior and r['closed'] and not r['stop']
        prior=r['cumulative_s']
    mode=sys.argv[1]
    if mode=='calibrate':
        assert prefix==[]
        batch=cal
    elif mode=='evaluate':
        b=load(doc/'FREEZE_B.json')
        assert git('rev-parse','HEAD:src','HEAD:tests').split()==[b['src'],b['tests']]
        assert b['inventory']==sha(doc/'INVENTORY.json') and b['order']==[x['id'] for x in ev]
        for k,v in b['installs'].items():assert sha(root/'setup'/k/'identity.json')==v
        assert prefix==[x['id'] for x in cal+tests]+[x['id'] for x in ev[:len(prefix)-len(cal)-len(tests)]]
        batch=ev[len(prefix)-len(cal)-len(tests):]
    else:
        assert prefix==[x['id'] for x in (cal+tests)[:len(prefix)]]
        assert len(prefix)>=len(cal)
        batch=[tests[len(prefix)-len(cal)]]
        assert mode==batch[0]['id']
    for j in batch:
        assert not children() and now()+j['outer']+2<inventory['deadline_monotonic']
        if prefix:assert not live(load(runs/prefix[-1]/'terminal.json')['groups'])
        protected=[k for k in ev if k['id'] not in prefix and k['id']!=j['id']]
        prior=execute(j,prior,len(prefix)+1,freeze,protected);prefix.append(j['id'])
        if j['arm']=='test' and load(path(j)/'terminal.json')['status']!='COMPLETED':raise SystemExit('test failed; inspect log')
if __name__=='__main__':main()
