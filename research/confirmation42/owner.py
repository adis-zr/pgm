"""Serial Linux subreaper. Each invocation continues an already closed prefix only."""
import ctypes,datetime,fcntl,hashlib,json,math,os,psutil,signal,subprocess as sp,sys,time,traceback
from pathlib import Path as P
from freeze import here,repo,root,doc,prev,fixtures,files,host,git,BASE
from check import verify,load,sha
from work import work
now=time.monotonic
runs=root/'runs'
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
        if 'query' in j:assert sha(inputs/j['query'])==j['query_sha256']
    assert ident['env']==sha(setup/'env.json') and ident['build']==sha(setup/'build.json')
    for name,h in ident['native'].items():assert sha(setup/'native-cache'/name)==h
    for name,h in ident['files'].items():assert sha(P(ident['installed'])/name)==h

    assert sha(P(ident['python']))==ident['python_sha256']
    assert sha(setup/'deps.json')==ident['dependencies']

    assert files(setup)==bound['setups'] and host()==load(setup/'host.json')
    assert files(here)==bound['harness'] and files(prev)==bound['inherited']
    assert sha(doc/'INVENTORY.json')==bound['inventory'] and sha(doc/'CONTRACT.txt')==bound['contract']
    assert files(P(ident['installed']).parent)==load(setup/'site_files.json')
    if 'query' in j:
        ref=root/inventory['reference']
        assert sha(ref)==inventory['reference_sha256']
        assert sha(ref.parent/'terminal.json')==inventory['reference_terminal_sha256']

def execute(j,prior,slot,freeze,protected):
    t=now()
    setup=root/'setup'
    ident=load(setup/'identity.json');env=load(setup/'env.json')
    folder=path(j);folder.mkdir();out=folder/'result.json';job=folder/'job.json'
    arm=j['arm'];public='query' in j
    inputs=fixtures
    program=prev/'probe.py' if public else here/'payload.py'
    cmd=[ident['python'],'-I','-B',str(program),str(job),str(inputs),str(out)]
    if public:cmd.append(ident['installed'])
    cwd=root/'runner'
    registration=folder/'registrations';registration.mkdir()
    childenv={'PATH':'/usr/local/bin:/usr/bin:/bin','HOME':str(cwd),'LANG':'C.UTF-8',**env,'GBIDI_OWNER_DIR':str(registration),'GBIDI_PARENT_JID':j['id']}
    write(folder/'environment.json',dict(environment=childenv,host=host(),observer=psutil.__version__,
        observer_python=sys.executable,observer_python_hash=sha(P(sys.executable)),
        observer_module_hash=sha(P(psutil.__file__)),api_s=j.get('inner'),owned_s=j['outer'],rss_cap_bytes=cap,
        freeze_A=sha(doc/'FREEZE_A.json'),source=bound['base'],harness=bound['harness'],inherited=bound['inherited']))
    write(job,j)
    reserve=j['outer']+1
    remaining=sum(x['outer']+1 for x in protected)
    assert slot+len(protected)==20 and prior+reserve+remaining<=432
    r=dict(id=j['id'],arm=arm,slot=slot,utc=utc(),prior_s=prior,reserved_s=reserve,prospective_s=prior+reserve,start=t,outer_s=j['outer'],
           protected_remaining_s=remaining,protected_remaining_slots=len(protected),
           config_sha256=sha(job),inventory_sha256=sha(doc/'INVENTORY.json'),installation_sha256=sha(setup/'identity.json'),
           payload_sha256=sha(program),owner_sha256=sha(P(__file__)),checker_sha256=sha(prev/'check.py'),
           env_sha256=sha(setup/'env.json'),commit=freeze,cmd=cmd,cwd=str(cwd),owner_pid=os.getpid())
    journal(dict(kind='RESERVE',**r))
    deadline=t+j['outer'];p=None;groups=set();u=usage();cpu=time.process_time()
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
                    if (arm=='test' and now()>=t+j['internal_limit']) or rss>cap or now()>=deadline-.25:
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
        if p is None:journal(dict(kind='LAUNCH_FAILED',id=j['id'],status=r['status'],at=now()))
        if j['id']=='TEST-deadline':
            assert r['status']=='EXTERNAL_TIMEOUT' and r['closed'] and p.pid in r['killed'] and r['rc']==-signal.SIGKILL
            assert r['exit_seen']>=t+j['internal_limit'] and not out.exists()
            r.update(status='COMPLETED',expected_deadline_exit=True)
        if r['status']=='EXITED':

            if j['id']=='TEST-cleanup':
                orphan=load(out)['orphan']
                registered=load(registration/'groups.jsonl')
                assert registered['pgid']==registered['pid']==orphan!=p.pid and orphan in r['groups']
                assert orphan in r['killed'] and not r['live_groups'] and r['closed']
            elif r['killed']:raise RuntimeError('unexpected survivor after natural return')
            def limit(*_):
                if now()>=deadline-.075 or sample(groups,r)>cap:raise TimeoutError('owner checking limit')
            signal.signal(signal.SIGALRM,limit);signal.setitimer(signal.ITIMER_REAL,.025,.025)
            try:
                check_inputs(j,inputs,ident,setup)

                if public:
                    probe=load(folder/'probe.json')
                    assert probe['no_research_import'] and probe['force']==j.get('force')
                    assert (folder/'diagnostic.json').exists()==bool(j.get('force'))
                    assert P(probe['installation']).parent==P(ident['installed'])
                    if (folder/'unavailable.json').exists():
                        un=load(folder/'unavailable.json')
                        assert j.get('force') and not out.exists() and not un['attempts'] and un['reason'] and arm!='test'
                        r.update(api_outcome='UNAVAILABLE',published=0,complete=False)
                    else:
                        v=verify(j,folder,inputs,root/'accepted')
                        assert v['reference_sha256']==inventory['reference_sha256']
                        if v['published']:assert v['ordered_inventory'] and v['status']=='VALIDATED'
                        write(folder/'validation.json',v)
                        r.update(api_outcome=v['outcome'],validation=v['status'],published=v['published'],complete=v['complete'],api_in_time=v['api_in_time'])
                        d=load(out);executed=work(d,j,inputs,load(setup/'build.json'))
                        write(folder/'work.json',executed)
                        r['work_checks']=[a.get('reconciled') for a in executed]
                        assert all(all(z.values()) for z in r['work_checks'] if z is not None),r['work_checks']
                        if j.get('force'):
                            guard=load(folder/'diagnostic.json')
                            assert guard.get('first_route')==j['force'] or not d['attempts']
                            if d['attempts'] and d['dispatch'][0]['attempted']:
                                assert d['attempts'][0]['structural_route']==j['force']
                r['status']='COMPLETED'
            finally:signal.setitimer(signal.ITIMER_REAL,0)
        if out.exists():r['result_sha256']=sha(out)
    except BaseException:
        r.update(status='CHECK_FAILED',exception=traceback.format_exc())
    sample(groups,r);r['check_end']=now()
    r['postcheck_live_groups']=live(groups);r['postcheck_children']=[c.pid for c in children()]
    r['closed']=r['closed'] and not r['postcheck_live_groups'] and not r['postcheck_children']
    for file in folder.rglob('*'):
        if file.is_file():
            with file.open('rb') as f:os.fsync(f.fileno())
    r['hashes']={str(z.relative_to(folder)):sha(z) for z in folder.rglob('*') if z.is_file()}
    r['end']=now();elapsed=r['end']-t
    r.update(end_utc=utc(),owned_s=elapsed,debit_s=math.ceil(elapsed)+1,child_tree_cpu_s=usage()-u,owner_cpu_s=time.process_time()-cpu,
        cumulative_s=prior+math.ceil(elapsed)+1,within_cap=elapsed<=j['outer'] and r['peak_including_owner_bytes']<=cap)
    r['stop']=not r['closed'] or not r['within_cap'] or r['status'] in (
        'CHECK_FAILED','INPUT_OR_OWNER_ERROR','UNRESOLVED_OWNERSHIP','NONZERO_EXIT','LAUNCH_FAILED')
    if arm=='test' and r['status']!='COMPLETED':r['stop']=True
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
    global bound

    bound=load(doc/'FREEZE_A.json')
    assert sha(doc/'INVENTORY.json')==bound['inventory']
    assert all(sha(root/'setup'/k)==v for k,v in bound['setups'].items())
    assert git('rev-parse','HEAD:src','HEAD:tests').split()==[bound['base']['src'],bound['base']['tests']]

    assert files(here)==bound['harness'] and files(prev)==bound['inherited']
    tests=inventory['tests'];ev=inventory['evaluation'];jobs=tests+ev
    assert len(tests)==2 and len(ev)==18 and sum(x['outer']+1 for x in jobs)==426
    ledger=root/'ledger.jsonl'
    if sys.argv[1]=='checks':
        assert not ledger.exists() and not list(runs.iterdir()) and not (doc/'FREEZE_B.json').exists()
        assert git('rev-parse','HEAD^')==BASE
        batch=tests
    else:
        assert sys.argv[1]=='evaluate'
        b=load(doc/'FREEZE_B.json')
        assert b['freeze_a']==git('rev-parse','HEAD^') and b['inventory']==bound['inventory']
        assert git('diff','--name-only','HEAD^','HEAD')=='documentation/confirmation42/FREEZE_B.json'
        assert sha(ledger)==b['prefix_ledger'] and files(runs)==b['prefix_files']
        batch=ev
    for j in batch:
        rows=[json.loads(x) for x in ledger.read_text().splitlines()] if ledger.exists() else []
        prefix=jobs[:jobs.index(j)]
        assert len(rows)==4*len(prefix) and len(list(runs.iterdir()))==len(prefix)
        prior=0
        for i,q in enumerate(prefix):
            a,s,r,c=rows[4*i:4*i+4]
            assert [x['kind'] for x in (a,s,r,c)]==['RESERVE','SPAWNED','TERMINAL','CLOSE']
            assert all(x['id']==q['id'] for x in (a,s,r,c)) and r['closed'] and not r['stop']
            assert r['prior_s']==prior and c['covered'] and c['outer_ok']
            assert sha(path(q)/'terminal.json')==c['terminal_sha256']
            prior=r['cumulative_s']
        protected=jobs[len(prefix)+1:]
        reserve=j['outer']+1+sum(x['outer']+1 for x in protected)
        assert not children() and prior+reserve<=432 and now()+reserve<inventory['deadline_monotonic']
        if prefix:assert not live(load(path(prefix[-1])/'terminal.json')['groups'])
        execute(j,prior,len(prefix)+1,freeze,protected)


if __name__=='__main__':
    assert __debug__
    main()
