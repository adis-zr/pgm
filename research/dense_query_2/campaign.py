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
from meter import monitor,write,read,sha,tree,require,utc,THREADS,CPU
import design

import instrument
PIN='f4243d81be3a22ab6c83eae88d6b4ffb4c9dba90'
PINS=["f4243d81be3a22ab6c83eae88d6b4ffb4c9dba90","6765961b2d2cfe0ad1cb02e59583eff8e9895fcc","100f5d0f6ad6c63d38629567de6b84d77d6217ea","15e46c603e1cb923e65db76ff15d6508d3e45461","e2e3c6b9b94d41b503aedfc4b36b15eaf4cf19e1","8abb8f37aecaa2b5387dd9ca465c1e3159575dc3","290f9bf1beac31ba59b490e955ead9fb04049476","c46a6fe33d1bd04ed8bd0ef36dc6cae4723c7fe8"]

def git(*args):
    return subprocess.check_output(['git','-C',REPO,*args],text=True).strip()

def clean():
    require(not git('status','--porcelain'),'worktree changed')
    require(git('branch','--show-current')=='research/dense-query-2','branch')
    git('merge-base','--is-ancestor',PIN,'HEAD')
    require(git('rev-parse',PIN,PIN+'^{tree}',*[PIN+':'+x for x in (
        'src','tests','research/dense_query_1','documentation/dense_query_1','research/dense_scaling_1','benchmarks/certified_fields')]).split()==PINS,'base')
    paths=git('diff','--name-only',PIN,'HEAD').splitlines()
    require(paths and all(x.startswith(('documentation/dense_query_2/','research/dense_query_2/')) for x in paths),'scope')
    return dict(head=git('rev-parse','HEAD'),tree=git('rev-parse','HEAD^{tree}'),pins=PINS,
                added={p:sha(REPO/p) for p in paths})

def identity():
    require(os.getenv('PGM_NATIVE_CACHE')==str(E/'cache') and os.environ['CXX']=='clang++','cache')
    require(all(os.getenv(k)=='1' for k in THREADS) and CPU in os.sched_getaffinity(0),'threads')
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
    return dict(commit=clean(),wheel=contents,python=sha(PY),libs=shared,cache=cache,setup=tree(E/'setup'),
                contract=sha(E/'contract.txt'),compiler=sha(Path(shutil.which('clang++'))),
                threads={k:os.environ[k] for k in THREADS},cpu=CPU)

def dump(dir, files):
    dir.mkdir()
    for name,data in files.items():
        with (dir/name).open('xb') as f:
            f.write(data)
    return tree(dir)

def loaded(d,row):
    isolation=read(d/'isolation.json')
    require(isolation['isolated'],'isolation')
    pkg=REPO/'src'
    sources=isolation['sources']
    require('pgm' in sources and (row['arm']!='G' or 'observed' not in sources),'packages')
    for name,h in sources.items():
        if name=='observed':
            path=HERE/'observed.py'
        else:
            require(name.split('.')[0]=='pgm' and all(p.isidentifier() for p in name.split('.')),'loaded path')
            p=pkg.joinpath(*name.split('.'))
            path=p/'__init__.py' if p.is_dir() else p.with_suffix('.py')
        require(h==sha(path),'loaded source '+name)
    if (d/'answer.json').exists():
        record=read(d/'answer.json')
        if any('result' in v for v in record['calls'].values()):
            require('observed' in sources and all('pgm.'+n in sources for n in (
                'algorithms.fields.native','algorithms.fields.spectral','planning.fields','model.uai')),
                'missing solver source')

def slot(root,row):
    d=root/'slots'/row['slot']
    d.mkdir()
    m,q=design.paths(row)
    start=dict(row=row,at=utc(),input_sha={k:sha(root/'inputs'/k) for k in [m,m+'.evid',q]})
    tmp=Path(tempfile.mkdtemp(dir=BASE,prefix='cold-'))
    for k,v in zip((m,m+'.evid',q),('model.uai','model.uai.evid','query.json')):
        shutil.copyfile(root/'inputs'/k,tmp/v)
        (tmp/v).chmod(0o444)
    write(d/'start.json',start)
    sup=monitor([PY,'-I','-B',HERE/'producer.py',tmp/'model.uai',tmp/'query.json',REPO,row['arm']],
                tmp,short=row.get('kind')=='budget')
    for f in tmp.iterdir():
        f.rename(d/f.name)
    tmp.rmdir()
    write(d/'supervision.json',sup)
    write(d/'acquired.json',tree(d))
    if (d/'isolation.json').exists():
        loaded(d,row)
    aud=monitor([AUD,'-I','-B',HERE/'audit_one.py',d,row['arm'],E/'setup/native.json'],d,audit=True)
    write(d/'audit_supervision.json',aud)
    for name,h in read(d/'acquired.json').items(): require(sha(d/name)==h,'mutable receipt')
    require([sha(d/x) for x in ['model.uai','model.uai.evid','query.json']]==[start['input_sha'][k] for k in (m,m+'.evid',q)],'input')
    print(row['slot'],row['arm'],round(sup['cold_s'],4),sup['exit'],sup['violation'],aud['exit'],flush=True)
    require(aud['ok'],'audit failure '+row['slot'])
    require(sup['violation'] not in ('residual','placement'),'enforcement failure')
    if (d/'answer.json').exists():
        require(read(d/'isolation.json')['isolated'],'isolation')
        require(read(d/'answer.json')['outcome']!='ALARM','alarm')
    elif not sup['violation']:
        raise ValueError('unexpected exit without answer')


def validate(which):
    require(not (E/'freeze.json').exists() and which in ('initial','repair'),'phase')
    if which=='repair':
        require(not read(E/'initial/result.json')['passed']
                and (REPO/'documentation/dense_query_2/REPAIR.md').is_file(),'repair rules')
    s=time.monotonic()
    root=E/which
    root.mkdir()
    (root/'slots').mkdir()
    rows=design.controls()
    require(len(rows)<=16 and len(set(r['i'] for r in rows))<=8,'control limits')
    if which=='initial': write(E/'schedule.json',design.schedule())
    require(sha(E/'schedule.json')==sha(REPO/'documentation/dense_query_2/SCHEDULE.json'),'schedule bytes')
    require(read(E/'schedule.json')==design.schedule() and len(design.schedule())==48,'schedule')
    write(root/'plan.json',dict(at=utc(),identity=identity(),schedule=sha(E/'schedule.json'),controls=rows))
    issues=[]
    t=time.monotonic()
    dump(root/'inputs',design.fixtures())
    write(root/'fixtures.json',dict(elapsed_s=time.monotonic()-t,files=tree(root/'inputs')))
    for row in rows:
        try: slot(root,row)
        except Exception: issues.append(traceback.format_exc())
    for action,py in [('math',PY),('checks',AUD)]:
        with (root/(action+'.log')).open('xb') as f:
            rc=subprocess.call([py,'-I','-B',HERE/'controls.py',action,root,E/'setup/native.json'],
                               stdout=f,stderr=subprocess.STDOUT,cwd=root)
        if rc: issues.append(action)
    require(identity()==read(root/'plan.json')['identity'],'identity drift')
    write(root/'result.json',dict(at=utc(),passed=not issues,issues=issues,elapsed_s=time.monotonic()-s,
                                   seal=tree(root)))
    require(not issues,'validation did not pass')


def freeze():
    root=E/('repair' if (E/'repair').exists() else 'initial')
    result=read(root/'result.json')
    require(12<=len(read(root/'mutations.json'))<=16,'tamper count')
    require(result['passed'] and result['seal']=={k:v for k,v in tree(root).items() if k!='result.json'},'validation')
    ident=identity()
    require(ident==read(root/'plan.json')['identity'],'freeze identity')
    require(read(E/'schedule.json')==design.schedule(),'slots')
    write(E/'freeze.json',dict(at=utc(),identity=ident,schedule=sha(E/'schedule.json'),
          validation={n:tree(E/n) for n in ('initial','repair') if (E/n).exists()},
          hypothesis='X earlier than Y; solve contrast and paid test at 128 positive, both keys',
          rule='one launch per row; stop for consequential flaws; no replacements'))
    print(sha(E/'freeze.json'))

def frozen():
    fr=read(E/'freeze.json')
    require(fr['identity']==identity() and fr['schedule']==sha(E/'schedule.json'),'postfreeze change')
    require(all(tree(E/k)==v for k,v in fr['validation'].items()),'validation changed')

def draw():
    frozen()
    with (E/'salt.lock').open('x') as f: f.write(utc()+'\n')
    salt=secrets.token_hex(16)
    write(E/'draw.json',dict(salt=salt,at=utc(),freeze=sha(E/'freeze.json')))
    s=time.monotonic()
    u=time.process_time()
    h=dump(E/'inputs',design.generate(salt))
    inventory=[]
    for r in design.schedule():
        m,q=design.paths(r)
        inventory.append(dict(row=r,model=h[m],query=h[q],evidence=h[m+'.evid']))
    require(len(set(a['model'] for a in inventory))==8 and
            len(set((a['model'],a['query']) for a in inventory))==16,'identity collision')
    write(E/'inventory.json',dict(at=utc(),files=h,draw=sha(E/'draw.json'),slots=inventory,
          wall_s=time.monotonic()-s,cpu_s=time.process_time()-u))
    print(sha(E/'inventory.json'))


def run():
    frozen()
    inv=read(E/'inventory.json')
    require(inv['draw']==sha(E/'draw.json') and read(E/'draw.json')['freeze']==sha(E/'freeze.json')
            and inv['files']==tree(E/'inputs'),'chain')
    require([v['row'] for v in inv['slots']]==read(E/'schedule.json'),'order')
    (E/'slots').mkdir()
    write(E/'start.json',dict(at=utc(),inventory=sha(E/'inventory.json')))
    s=time.monotonic()
    problem=None
    try:
        for row in read(E/'schedule.json'):
            require(tree(E/'cache')==read(E/'freeze.json')['identity']['cache'],'cache change')
            slot(E,row)
        frozen()
        require(inv['files']==tree(E/'inputs'),'inputs altered')
    except BaseException:
        problem=traceback.format_exc()
        raise
    finally:
        write(E/'sealed.json',dict(at=utc(),elapsed_s=time.monotonic()-s,problem=problem,
              start=sha(E/'start.json'),slots=tree(E/'slots')))

if __name__=='__main__':
    require(sys.flags.isolated and Path(sys.executable)==AUD and not sys.flags.optimize,'use isolated audit venv')
    action,=sys.argv[1:]
    if action in ('initial','repair'): validate(action)
    else: {'freeze':freeze,'draw':draw,'run':run}[action]()
