"""Serial Linux subreaper. Each invocation continues an already closed prefix only."""
import ctypes,datetime,fcntl,hashlib,json,math,os,psutil,signal,subprocess as sp,sys,time,traceback
from pathlib import Path as P
from check import verify,load,sha,checked_ref
from work import work
now=time.monotonic
here=P(__file__).resolve().parent;repo=here.parents[1];doc=repo/'documentation/difficulty41'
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
        if 'query' in j:assert sha(inputs/j['query'])==j['query_sha256']
    assert ident['env']==sha(setup/'env.json') and ident['build']==sha(setup/'build.json')
    for name,h in ident['native'].items():assert sha(setup/'native-cache'/name)==h
    for name,h in ident['files'].items():assert sha(P(ident['installed'])/name)==h

    assert sha(P(ident['python']))==ident['python_sha256']
    assert sha(setup/'deps.json')==ident['dependencies']
    if j['arm']=='reference' or j['id']=='TEST-reference':
        assert sha(setup/'truth41.so')==load(doc/'FREEZE_A.json')['setups']['setup/truth41.so']
    if j.get('sentinel'):
        target='history/'+j['case']+'.reference.json'
        assert sha(root/target)==inventory['external'][target]
    if j['arm']=='anchor':
        for k,h in inventory['external'].items():
            if k.startswith('history/'+j['id']+'.'):assert sha(root/k)==h

def execute(j,prior,slot,freeze,protected):
    t=now()
    setup=root/'setup'
    ident=load(setup/'identity.json');env=load(setup/'env.json')
    folder=path(j);folder.mkdir();out=folder/'result.json';job=folder/'job.json'
    arm=j['arm'];public='query' in j
    inputs=root/'inputs' if arm=='anchor' and not j.get('sentinel') else doc/'fixtures'
    program=here/('probe.py' if public else 'payload.py')
    cmd=[ident['python'],'-I','-B',str(program),str(job),str(inputs),str(out)]
    if public:cmd.append(ident['installed'])
    cwd=root/'runner'
    registration=folder/'registrations';registration.mkdir()
    childenv={**os.environ,**env,'GBIDI_OWNER_DIR':str(registration),'GBIDI_PARENT_JID':j['id']}
    if not public:childenv['FM41_TRUTH_SO']=str(setup/'truth41.so')
    write(job,j)
    assert slot+len(protected)<=102 and prior+j['outer']+sum(x['outer'] for x in protected)<=7200
    r=dict(id=j['id'],arm=arm,slot=slot,utc=utc(),prior_s=prior,reserved_s=j['outer'],prospective_s=prior+j['outer'],
           protected_remaining_s=sum(k['outer'] for k in protected),protected_remaining_slots=len(protected),
           config_sha256=sha(job),inventory_sha256=sha(doc/'INVENTORY.json'),installation_sha256=sha(setup/'identity.json'),
           payload_sha256=sha(program),owner_sha256=sha(P(__file__)),checker_sha256=sha(here/'check.py'),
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
                    if (arm in ('test','reference') and now() >= t+(298 if arm=='reference' else j.get('internal_limit',118))) or rss>cap or now()>=deadline-.25:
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
        if arm=='reference' and (r['status'] in ('MEMORY_EXIT','EXTERNAL_TIMEOUT') or (r['status']=='NONZERO_EXIT' and r['rc']==-signal.SIGALRM)):
            r['limit_reason']=r['status'];r['status']='REFERENCE_UNRESOLVED'
        if j['id']=='TEST-deadline':
            assert r['status']=='EXTERNAL_TIMEOUT' and r['closed'] and p.pid in r['killed'] and r['rc']==-signal.SIGKILL
            assert r['exit_seen']>=t+j['internal_limit'] and not out.exists()
            r.update(status='COMPLETED',expected_deadline_exit=True)
        if r['status']=='EXITED':

            if j['id']=='TEST-cleanup':
                assert load(out)['orphan'] in r['killed'] and not r['live_groups']
            elif r['killed']:raise RuntimeError('unexpected survivor after natural return')
            def limit(*_):
                if now()>=deadline-.075 or sample(groups,r)>cap:raise TimeoutError('owner checking limit')
            signal.signal(signal.SIGALRM,limit);signal.setitimer(signal.ITIMER_REAL,.025,.025)
            try:
                check_inputs(j,inputs,ident,setup)

                if arm=='reference':
                    checked_ref(j,load(out))
                elif public:
                    if (folder/'unavailable.json').exists():
                        un=load(folder/'unavailable.json')
                        assert j.get('force') and not out.exists() and not un['attempts'] and un['reason'] and arm!='test'
                        r.update(api_outcome='UNAVAILABLE',published=0,complete=False)
                    else:
                        v=verify(j,folder,inputs,root);write(folder/'validation.json',v)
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
                        if arm=='test':
                            assert v['complete'] and v['status']=='VALIDATED' and executed[0]['reconciled']
                elif j['id']=='TEST-reference':assert len(load(out)['cross_edges'])==12 and load(out)['matched_coordinates']==64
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
    r['stop']=not r['closed'] or (arm!='test' and r['status'] in ('CHECK_FAILED','INPUT_OR_OWNER_ERROR','UNRESOLVED_OWNERSHIP')) or (arm!='test' and r['status'] in ('NONZERO_EXIT','LAUNCH_FAILED'))
    if arm=='anchor' and not (r.get('complete') and r.get('api_in_time') and r.get('validation')=='VALIDATED'):
        r['stop']=True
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

    bound=load(doc/'FREEZE_A.json')
    assert sha(doc/'INVENTORY.json')==bound['inventory']
    assert all(sha(root/k)==v for k,v in bound['setups'].items())
    assert git('rev-parse','HEAD:src','HEAD:tests').split()==[bound['base']['src'],bound['base']['tests']]
    assert inventory['fixtures']=={f.name:sha(f) for f in (doc/'fixtures').iterdir()}
    ev=inventory['evaluation'];assert len(ev)==80 and sum(j['outer'] for j in ev)==5520
    contingent=inventory['confirmation_slots']
    assert len(contingent)==14 and sum(j['outer'] for j in contingent)==308
    tests=inventory['tests']+[load(x)['job'] for x in sorted(doc.glob('AMENDMENT*.json'))]
    assert len(tests)<=8 and all(x['outer']<=122 for x in tests)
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

    assert prefix[:len(tests+ev)]==[x['id'] for x in (tests+ev)[:len(prefix)]]
    assert now()<inventory['deadline_monotonic']
    if mode=='evaluate':
        b=load(doc/'FREEZE_B.json')
        assert b['prefix']==[x['id'] for x in tests] and len(prefix)>=len(tests)
        assert b['inventory']==bound['inventory'] and b['order']==[x['id'] for x in ev]
        assert git('rev-parse','HEAD^')==b['checked_head']['commit']
        assert git('diff','--name-only','HEAD^','HEAD')=='documentation/difficulty41/FREEZE_B.json'
        assert all(sha(here/k)==v for k,v in b['harness'].items())
        if len(prefix)==len(tests):assert sha(ledger)==b['prefix_ledger']
        batch=ev[len(prefix)-len(tests):]
    else:
        assert mode=='checks' and not (doc/'FREEZE_B.json').exists() and len(prefix)<len(tests)
        batch=tests[len(prefix):]
    for j in batch:
        assert not children() and now()+j['outer']+2<inventory['deadline_monotonic']
        if prefix:assert not live(load(runs/prefix[-1]/'terminal.json')['groups'])
        protected=[k for k in ev if k['id'] not in prefix and k['id']!=j['id']]+contingent
        prior=execute(j,prior,len(prefix)+1,freeze,protected);prefix.append(j['id'])
        if j['arm']=='test' and load(path(j)/'terminal.json')['status']!='COMPLETED':raise SystemExit('test failed; inspect log')

    if mode=='evaluate':
        selection=select(ev)
        path_selection=root/'selection.json'
        if path_selection.exists():assert load(path_selection)==selection
        else:write(path_selection,selection)
        extra=selection['jobs']
        assert len(extra)==len(contingent)==14
        assert [{k:j[k] for k in ('series','repetition','position','outer')} for j in extra]==contingent
        assert prefix==[x['id'] for x in (tests+ev+extra)[:len(prefix)]]
        for i,j in enumerate(extra):
            if j['id'] in prefix:continue
            assert not children() and not live(load(runs/prefix[-1]/'terminal.json')['groups'])
            assert now()+j['outer']+2<inventory['deadline_monotonic']
            prior=execute(j,prior,len(prefix)+1,freeze,extra[i+1:])
            prefix.append(j['id'])

def select(ev):
    jobs=[];series_results={}
    for series in ['low','high','odd']:
        rows=[]
        for j in ev:
            if j['arm']!='primary' or j['series']!=series:continue
            f=path(j)/'terminal.json';t=load(f)
            complete=bool(t.get('complete') and t.get('api_in_time') and t['status']=='COMPLETED')
            rows.append(dict(request_id=j['request_id'],id=j['id'],logical_index=j['primary_index'],
                engine_complete=complete,raw_complete=t.get('complete'),validation=t.get('validation'),
                api_outcome=t.get('api_outcome'),terminal_sha256=sha(f)))
        assert len(rows)==8 and rows==sorted(rows,key=lambda x:x['logical_index'])
        first=next((x for x in rows if not x['engine_complete']),None)
        chosen=(first or rows[-1])['request_id']
        assert first or chosen.endswith('24-P'+('1' if series=='low' else '3')+'-K8-FOCUSED')
        series_results[series]=dict(rows=rows,selected=chosen,rule='first engine noncompletion' if first else 'ceiling focused')
        jobs.extend(inventory['contingent'][chosen])
    return dict(series=series_results,jobs=jobs,inventory_sha256=sha(doc/'INVENTORY.json'))
if __name__=='__main__':main()
