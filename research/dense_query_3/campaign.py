"""Acquisition only. All slots are write-once. For offline verification use replay.py."""
import hashlib, os, secrets, shutil, subprocess, sys, tempfile, time, traceback, zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
BASE=REPO.parent
E=BASE/'evidence'
PY=BASE/'env-run/bin/python'
AUD=BASE/'env-audit/bin/python'
sys.path.insert(0,str(HERE))
from meter import envelope,child_env,MONITOR,sync_directory,monitor,write,read,sha,tree,require,utc,THREADS,CPU
import design

import instrument
PIN='811999dc39df762b0e9cf250ddd82fc2f83c72de'
PINS=[PIN,'2ea09d372dbcbf9c4775ba622d86b494141cce47','100f5d0f6ad6c63d38629567de6b84d77d6217ea',
      '15e46c603e1cb923e65db76ff15d6508d3e45461','d19f82684edc6f7b2a28d208ee96576706f38cf6',
      '6cd17e87cd7981e9e0f3631f56453e36a7eb1dcb','290f9bf1beac31ba59b490e955ead9fb04049476',
      'c46a6fe33d1bd04ed8bd0ef36dc6cae4723c7fe8']

def host():
    return dict(boot=sha(Path('/proc/sys/kernel/random/boot_id')),uname=list(os.uname()),
                environment=child_env(),cpus=sorted(os.sched_getaffinity(0)),monitor=MONITOR,
                cgroup_mount=Path('/sys/fs/cgroup').is_dir(),
                address_space_per_process=3<<30,
                aggregate='sampled RSS + wait4/process HWM, shared pages counted repeatedly')

def git(*args):
    return subprocess.check_output(['git','-C',REPO,*args],text=True).strip()

def clean():
    require(not git('status','--porcelain'),'worktree changed')
    require(git('branch','--show-current')=='research/dense-query-3','branch')
    git('merge-base','--is-ancestor',PIN,'HEAD')
    require(git('rev-parse',PIN,PIN+'^{tree}',*[PIN+':'+x for x in (
        'src','tests','research/dense_query_2','documentation/dense_query_2','research/dense_scaling_1','benchmarks/certified_fields')]).split()==PINS,'base')
    paths=git('diff','--name-only',PIN,'HEAD').splitlines()
    require(paths and all(x.startswith(('documentation/dense_query_3/','research/dense_query_3/')) for x in paths),'scope')
    return dict(head=git('rev-parse','HEAD'),tree=git('rev-parse','HEAD^{tree}'),pins=PINS,
                added={p:sha(REPO/p) for p in paths})

def identity():
    require(os.getenv('PGM_NATIVE_CACHE')==str(E/'cache') and os.environ['CXX']=='clang++','cache')
    require(all(os.getenv(k)=='1' for k in THREADS) and CPU in os.sched_getaffinity(0),'threads')
    require(MONITOR in os.sched_getaffinity(0) and not host()['cgroup_mount'],'host')
    require(sha(E/'contract.txt')=='3579529248f1c47e375310b25327fa2d6a3a8516e7facb5168e97df976f301a6','prompt')
    require(not any(x.stat().st_mode & 0o222 for x in [E/'cache',*(E/'cache').rglob('*')]),'writable cache')
    require(instrument.prove()==read(E/'setup/observation.json'),'solver telemetry')
    whl,=(E/'setup').glob('*.whl')
    with zipfile.ZipFile(whl) as z:
        contents={x:hashlib.sha256(z.read(x)).hexdigest() for x in z.namelist()
                  if x.startswith('pgm/') and not x.endswith('/')}
    site=PY.parents[1]/'lib/python3.12/site-packages'
    au=AUD.parents[1]/'lib/python3.12/site-packages'
    src=tree(REPO/'src/pgm')
    installed=tree(site/'pgm')
    require(contents and not (au/'pgm').exists(),'isolation')
    for name,digest in contents.items():
        require(src[name[4:]]==installed[name[4:]]==digest,'installed vs source '+name)
    require(all('pgm/'+k in contents for k in src if k.endswith(('.py','.cpp','.c','.hpp'))),'unpackaged')
    libs=lambda p:{str(x.relative_to(p)):sha(x) for x in p.rglob('*.so*') if x.is_file()}
    shared=libs(site)
    require(shared==libs(au) and shared and sha(PY)==sha(AUD),'interpreter or numerical packages')
    cache=tree(E/'cache')
    require(cache==read(E/'setup/loaders.json')['after'],'cache')
    m=read(E/'setup/native.json')
    require(cache['fields/'+m['library']]==m['binary_sha256'] and
            src['algorithms/fields/native.cpp']==m['source_sha256'],'native')
    return dict(host=host(),commit=clean(),wheel=contents,python=sha(PY),libs=shared,cache=cache,setup=tree(E/'setup'),
                contract=sha(E/'contract.txt'),compiler=sha(Path(shutil.which('clang++'))),
                threads={k:os.environ[k] for k in THREADS},cpu=CPU)

def dump(dir, files):
    dir.mkdir()
    for name,data in files.items():
        with (dir/name).open('xb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
    sync_directory(dir)
    return tree(dir)

def loaded(d,row):
    isolation=read(d/'isolation.json')
    require(isolation['isolated'],'isolation')
    pkg=REPO/'src'
    sources=isolation['sources']
    require('pgm' in sources and (row['arm']!='G' or 'observed' not in sources),'packages')
    for name,h in sources.items():
        if name in ('observed','progressive'):
            path=HERE/(name+'.py')
        else:
            require(name.split('.')[0]=='pgm' and all(p.isidentifier() for p in name.split('.')),'loaded path')
            p=pkg.joinpath(*name.split('.'))
            path=p/'__init__.py' if p.is_dir() else p.with_suffix('.py')
        require(h==sha(path),'loaded source '+name)
    if (d/'answer.json').exists():
        record=read(d/'answer.json')
        if any('result' in v for v in record['calls'].values()):
            require(('observed' in sources or row['arm'] in 'HCP') and all('pgm.'+n in sources for n in (
                'algorithms.fields.native','algorithms.fields.spectral','planning.fields','model.uai')),
                'missing solver source')


INPUTS=('model.uai','model.uai.evid','query.json')


def chain(root,seq):
    if seq:
        return sha(root/'launch'/f'{seq-1:02d}-start.json')
    return sha(root/('plan.json' if (root/'plan.json').exists() else 'start.json'))


def input_hashes(root,row):
    m,q=design.paths(row)
    return {k:sha(root/'inputs'/k) for k in (m,m+'.evid',q)}


def slot(root,row,seq):
    """Flush the reservation before execution. Never launch the same slot twice."""
    d=root/'slots'/row['slot']
    m,q=design.paths(row)
    tmp=Path(tempfile.mkdtemp(dir=BASE,prefix='cold-'))
    for k,v in zip((m,m+'.evid',q),INPUTS):
        shutil.copyfile(root/'inputs'/k,tmp/v)
        (tmp/v).chmod(0o444)
    hashes=input_hashes(root,row)
    require(list(hashes.values())==[sha(tmp/v) for v in INPUTS],'staged input')
    require(not d.exists(),'duplicate slot')
    start=dict(row=row,at=utc(),input_sha=hashes,seq=seq,previous=chain(root,seq),
               reserved=time.monotonic(),cold_path=str(tmp))
    opening=root/'launch'/f'{seq:02d}-start.json'
    write(opening,start)

    def collect():
        # Relocate the complete anonymous directory atomically, never expose the
        # target name to the worker. Every child is gone when this is called.
        sync_directory(tmp)
        tmp.rename(d)
        sync_directory(d.parent)

    try:
        sup=monitor([PY,'-I','-B',HERE/'producer.py',tmp/INPUTS[0],tmp/INPUTS[2],REPO,row['arm']],
                    tmp,short=row.get('kind')=='budget',forced=row.get('kind')=='kill',collect=collect)
    finally:
        if tmp.is_dir() and not d.exists():
            collect()
    write(d/'start.json',start)
    write(d/'supervision.json',sup)
    write(d/'acquired.json',tree(d))
    aud=monitor([AUD,'-I','-B',HERE/'audit_one.py',d,row['arm'],E/'setup/native.json'],d,audit=True)
    write(d/'audit_supervision.json',aud)
    write(root/'launch'/f'{seq:02d}-closed.json',
          dict(at=utc(),closed=time.monotonic(),start=sha(opening),files=tree(d)))
    print(row['slot'],row['arm'],round(sup['cold_s'],4),sup['exit'],sup['violation'],
          aud['exit'],round(aud['cold_s'],4),flush=True)
    check_slot(root,row,seq,0.)


def check_slot(root,row,seq,last):
    """Reconcile anonymous bindings, source provenance and full supervisor records."""
    d=root/'slots'/row['slot']
    s,a=[read(d/f'{k}supervision.json') for k in ('','audit_')]
    opening=root/'launch'/f'{seq:02d}-start.json'
    start=read(opening)
    close=read(root/'launch'/f'{seq:02d}-closed.json')
    require(start==read(d/'start.json') and start['row']==row and start['seq']==seq and
            start['previous']==chain(root,seq) and close['start']==sha(opening),'launch identity')
    require(close['files']==tree(d),'closed receipt mutation')
    require(set(read(d/'acquired.json'))==set(close['files'])-{
            'acquired.json','audit.out','audit.err','audit.json','cost.json','audit_supervision.json'},
            'call inventory')
    for name,h in read(d/'acquired.json').items():
        require(sha(d/name)==h,'mutable call receipt')
    m,q=design.paths(row)
    hashes=input_hashes(root,row)
    require(start['input_sha']==hashes and
            [sha(d/v) for v in INPUTS]==[hashes[k] for k in (m,m+'.evid',q)],'input binding')
    require(last<=start['reserved']<=s['start']<=s['end']<=a['start']<=a['end']<=close['closed'],
            'serial timeline')
    envelope(s,short=row.get('kind')=='budget',forced=row.get('kind')=='kill')
    envelope(a,audit=True)
    tmp=Path(start['cold_path'])
    cmd=s['command']
    require(tmp.name.startswith('cold-') and cmd[1:3]==['-I','-B'] and
            Path(cmd[3]).name=='producer.py' and cmd[4:6]==[str(tmp/INPUTS[i]) for i in (0,2)]
            and cmd[-3]==row['arm'] and len(cmd)==10,'request command')
    cmd=a['command']
    require(cmd[1:3]==['-I','-B'] and Path(cmd[3]).name=='audit_one.py' and
            Path(cmd[4]).name==row['slot'] and cmd[5]==row['arm'] and
            Path(cmd[6]).name=='native.json' and len(cmd)==7,'audit command')
    if (d/'isolation.json').exists():
        iso=read(d/'isolation.json')
        require(iso['cwd']==str(tmp) and iso['executable']==s['command'][0] and
                iso['pid']==s['pid'],'anonymous process')
        loaded(d,row)
    if (d/'answer.json').exists():
        require(read(d/'isolation.json')['isolated'] and read(d/'answer.json')['outcome']!='ALARM',
                'alarm or isolation')
    else:
        require(s['violation'] and s['kill_at'] is not None and
                s['pid'] in s['killed_pids'] and s['exit']==-9,'unexpected exit without answer')
    require(s['ok'] or s['violation'],'unexpected worker exit')
    require(s['ok'] or not read(d/'audit.json')['complete'],'late credit')
    require(not read(d/'cost.json')['discrepancies'],'cost alarm')
    return close['closed']


def replay_ledger(e,root,rows):
    """Offline recheck of a contiguous, audited prefix. No mutable state."""
    require({r['slot'] for r in rows}=={d.name for d in (root/'slots').iterdir()},'slot coverage')
    require({f'{k:02d}-{suffix}.json' for k in range(len(rows)) for suffix in ('start','closed')}
            =={d.name for d in (root/'launch').iterdir()},'launch inventory')
    last=0.
    if root==e:
        last=read(root/'start.json')['clock']
    for seq,row in enumerate(rows):
        last=check_slot(root,row,seq,last)
    if root==e:
        for i in range(len(rows)//6):
            p=root/f'row{i}.json'
            if not p.exists() and not (e/'sealed.json').exists():
                continue
            data=read(p)
            require(data['n']==6*(i+1) and data['inventory']==sha(e/'inventory.json')
                    and data['chain']=={k:v for k,v in tree(root/'launch').items()
                                        if int(k[:2])<data['n']},'row receipt')
        if (e/'sealed.json').exists():
            end=read(e/'sealed.json')
            require(end['launch']==tree(root/'launch') and end['slots']==tree(root/'slots')
                    and end['n']==len(rows),'sealed checksums')
    return last


def validate(which):
    require(not (E/'freeze.json').exists() and which in ('initial','repair'),'phase')
    if which=='repair':
        require(not read(E/'initial/result.json')['passed']
                and (REPO/'documentation/dense_query_3/REPAIR.md').is_file(),'repair rules')
    s=time.monotonic()
    cpu=time.process_time()
    root=E/which
    root.mkdir()
    (root/'slots').mkdir()
    (root/'launch').mkdir()
    rows=design.controls()
    require(len(rows)<=16 and len(set(r['i'] for r in rows))<=8 and
            all(0<r['n']<=8 for r in rows),'control limits')
    if which=='initial': write(E/'schedule.json',design.schedule())
    require(sha(E/'schedule.json')==sha(REPO/'documentation/dense_query_3/SCHEDULE.json'),'schedule bytes')
    require(read(E/'schedule.json')==design.schedule() and len(design.schedule())==24,'schedule')
    write(root/'plan.json',dict(at=utc(),identity=identity(),schedule=sha(E/'schedule.json'),controls=rows))
    issues=[]
    t=time.monotonic()
    dump(root/'inputs',design.fixtures())
    write(root/'fixtures.json',dict(elapsed_s=time.monotonic()-t,files=tree(root/'inputs')))
    for seq,row in enumerate(rows):
        try: slot(root,row,seq)
        except Exception: issues.append(traceback.format_exc())
    if not issues:
        try: replay_ledger(E,root,rows)
        except Exception: issues.append(traceback.format_exc())
    for action,py in [('math',PY),('checks',AUD)]:
        with (root/(action+'.log')).open('xb') as f:
            rc=subprocess.call([py,'-I','-B',HERE/'controls.py',action,root,E/'setup/native.json'],
                               stdout=f,stderr=subprocess.STDOUT,cwd=root)
        if rc: issues.append(action)
    require(identity()==read(root/'plan.json')['identity'],'identity drift')
    write(root/'result.json',dict(at=utc(),passed=not issues,issues=issues,elapsed_s=time.monotonic()-s,coordinator_cpu_s=time.process_time()-cpu,
                                   seal=tree(root)))
    require(not issues,'validation did not pass')


def freeze():
    root=E/('repair' if (E/'repair').exists() else 'initial')
    result=read(root/'result.json')
    require(len(read(root/'mutations.json'))==23,'tamper count')
    require(result['passed'] and result['seal']=={k:v for k,v in tree(root).items() if k!='result.json'},'validation')
    ident=identity()
    require(ident==read(root/'plan.json')['identity'],'freeze identity')
    require(read(E/'schedule.json')==design.schedule(),'slots')
    write(E/'freeze.json',dict(at=utc(),identity=ident,schedule=sha(E/'schedule.json'),
          validation={n:tree(E/n) for n in ('initial','repair') if (E/n).exists()},
          hypothesis='A skips X, pays Y. C may tie or beat P on both keys. Score separately per contract.',
          rule='one launch per slot, six slots per row. Stop for consequential flaws. No replacements.'))
    print(sha(E/'freeze.json'))

def frozen():
    fr=read(E/'freeze.json')
    require(fr['identity']==identity() and fr['schedule']==sha(E/'schedule.json'),'postfreeze change')
    require(all(tree(E/k)==v for k,v in fr['validation'].items()),'validation changed')

def draw():
    frozen()
    write(E/'salt.lock',dict(at=utc(),freeze=sha(E/'freeze.json')))
    salt=secrets.token_hex(16)
    write(E/'draw.json',dict(salt=salt,at=utc(),freeze=sha(E/'freeze.json')))
    s=time.monotonic()
    u=time.process_time()
    h=dump(E/'inputs',design.generate(salt))
    inventory=[]
    for r in design.schedule():
        m,q=design.paths(r)
        inventory.append(dict(row=r,model=h[m],query=h[q],evidence=h[m+'.evid']))
    require(len(set(a['model'] for a in inventory))==2 and
            len(set((a['model'],a['query']) for a in inventory))==4,'identity collision')
    write(E/'inventory.json',dict(at=utc(),files=h,draw=sha(E/'draw.json'),slots=inventory,
          wall_s=time.monotonic()-s,cpu_s=time.process_time()-u))
    print(sha(E/'inventory.json'))



def inputs():
    frozen()
    inv=read(E/'inventory.json')
    require(inv['draw']==sha(E/'draw.json') and read(E/'draw.json')['freeze']==sha(E/'freeze.json')
            and inv['files']==tree(E/'inputs'),'input chain')
    require([v['row'] for v in inv['slots']]==read(E/'schedule.json')==design.schedule(),'order')
    for assignment in inv['slots']:
        m,q=design.paths(assignment['row'])
        require([assignment[k] for k in ('model','evidence','query')]==
                [inv['files'][p] for p in (m,m+'.evid',q)],'assignment')


def seal(problem=None):
    require((E/'start.json').exists(),'campaign not started')
    n=len(list((E/'launch').glob('*-start.json')))
    if not problem:
        inputs()
        require(n==24 and (E/'row3.json').exists(),'incomplete')
        replay_ledger(E,E,design.schedule())
    write(E/'sealed.json',dict(at=utc(),elapsed_s=time.monotonic()-read(E/'start.json')['clock'],
          problem=problem,n=n,start=sha(E/'start.json'),slots=tree(E/'slots'),launch=tree(E/'launch'),
          rows={p.name:sha(p) for p in E.glob('row?.json')}))
    print('seal',n,sha(E/'sealed.json'),flush=True)


def row_batch(i):
    require(0<=i<4 and not (E/'sealed.json').exists(),'sealed or invalid row')
    inputs()
    if not i and not (E/'start.json').exists():
        (E/'slots').mkdir()
        (E/'launch').mkdir()
        write(E/'start.json',dict(at=utc(),clock=time.monotonic(),inventory=sha(E/'inventory.json')))
    require(read(E/'start.json')['inventory']==sha(E/'inventory.json'),'start chain')
    require(not (E/f'row{i}.json').exists() and (not i or (E/f'row{i-1}.json').exists()),'row order')
    t,u=time.monotonic(),time.process_time()
    rows=design.schedule()
    # Resume only at a contiguous, fully audited boundary on the identical
    # host. An open reservation forbids resumption. Every launch consumes one slot.
    n=len(list((E/'launch').glob('*-start.json')))
    require(i*6<=n<=(i+1)*6,'wrong prefix')
    try:
        last=replay_ledger(E,E,rows[:n])
        require(last<=time.monotonic(),'clock regression')
        for seq in range(n,(i+1)*6):
            require(tree(E/'cache')==read(E/'freeze.json')['identity']['cache'],'cache change')
            slot(E,rows[seq],seq)
        inputs()
        write(E/f'row{i}.json',dict(at=utc(),inventory=sha(E/'inventory.json'),n=(i+1)*6,
               chain=tree(E/'launch'),from_index=n,wall_s=time.monotonic()-t,
               coordinator_cpu_s=time.process_time()-u))
        print('row',i,sha(E/f'row{i}.json'),flush=True)
    except BaseException:
        seal(traceback.format_exc())
        raise


if __name__=='__main__':
    import fcntl
    require(sys.flags.isolated and Path(sys.executable)==AUD and not sys.flags.optimize,'use isolated audit venv')
    action,=sys.argv[1:]
    with (BASE/'campaign.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if action in ('initial','repair'):
            validate(action)
        elif action in ('row0','row1','row2','row3'):
            row_batch(int(action[-1]))
        else:
            {'freeze':freeze,'draw':draw,'seal':seal}[action]()
