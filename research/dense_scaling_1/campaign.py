"""Single-use control gate and serial paired campaign. No solver imports."""
import os,sys,time,secrets,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from design import *
from identify import inspect,RAW,BASE,py,git
ID=RAW/'identity.json'
PRE=RAW/'preflight.json'
GATE=RAW/'validated.json'
FZ=RAW/'freeze.json'
DRAW=RAW/'draw.json'
MAN=RAW/'manifest.json'
END=RAW/'sealed.json'

def identities():
    head=git(REPO,'rev-parse','HEAD')
    require(not git(REPO,'status','--porcelain') and git(REPO,'rev-parse','HEAD^')==PINS['current'][0],'freeze head')
    require(inspect()==read(ID)['identity'],'identity drift')
    return dict(commit=head,tree=git(REPO,'rev-parse','HEAD^{tree}'),identity=sha(ID),
                harness=tree(HERE),sources=dense.sources(),limits=LIMITS,schedule=schedule(),
                controls=controls(),fixtures={k:digest(v) for k,v in fixtures().items()})
def unchanged():
    cfg=read(PRE)
    require(all(cfg[k]==v for k,v in identities().items()),'preflight drift')
    return cfg
def stage(inputs,files):
    inputs.mkdir()
    for name,data in files.items():save(inputs/name,data)
    return tree(inputs)
def monitor(folder,cmd,name,seconds):
    wall=time.monotonic();cpu=time.process_time()
    run=dense.supervise(cmd,folder,CPU,name,seconds)
    run.update(supervisor_cpu_s=time.process_time()-cpu,enclosing_s=time.monotonic()-wall,
               watchdog_s=seconds,ended=utc())
    save(folder/(name+'.json'),run)
    return run
def launch(row,parent,inputs,seal):
    folder=parent/row['slot']; folder.mkdir()
    m,q=[inputs/x for x in paths(row)]
    path=folder/'answer.json'; arm=row['arm']; kind=row.get('kind','public')
    cmd=[py(arm),'-I','-B']
    if kind=='public':cmd += [BENCH/'dense_call.py',m,q,REPO]
    elif kind=='test':cmd+=['-m','pytest','-q','-p','no:cacheprovider',str(BASE/'current/tests'/row['test'])]
    else:
        cmd+=[HERE/'probe.py',m,q,path,row['scope'],str(row['n'])]
        if kind=='reconstruct':cmd+=['--reconstruct']
    save(folder/'start.json',dict(row=row,seal=sha(seal),cmd=list(map(str,cmd)),at=utc(),monotonic=time.monotonic()))
    run=monitor(folder,cmd,'call',20)
    files=tree(folder)
    save(folder/'acquired.json',dict(files=files,at=utc()))
    print(row['slot'],arm,row['stem'],row['scope'],run['status'],run['killed'],round(run['wall_s'],3),flush=True)
    if kind=='public' and (path.exists() or run['status']==0):
        iso=read(folder/'isolation.json')
        expected=read(ID)['identity']['installs'][arm]['install']
        require(iso['isolated'] and iso['pgm']==expected['origin'] and iso['cwd']==str(folder) and
                iso['executable']==str(py(arm)) and iso['sys_path']==expected['path'],'isolation')
    if kind in ('private','reconstruct'):
        if (folder/'call.out').stat().st_size:
            iso=json.loads((folder/'call.out').read_text().splitlines()[0])
            require(iso['isolated'] and iso['pgm']==read(ID)['identity']['installs'][arm]['install']['origin'],'probe isolation')
    return run
def audit(row,parent,inputs):
    f=parent/row['slot']; path=f/'answer.json'
    run=read(f/'call.json'); arm=row['arm']; kind=row.get('kind','public')
    checked=a=None
    if path.exists():
        m,q=[inputs/x for x in paths(row)]
        cmd=[py('audit'),'-I','-B',HERE/'publicaudit.py',m,q,path,arm,RAW/'setup'/arm/'native.json',row['scope'],str(row['n'])]
        if kind=='private':cmd+=['--diagnostic']
        if row['slot'] in ('c0','c4'):cmd+=['--tamper']
        checked=monitor(f,cmd,'audit',180)
        if (f/'audit.out').stat().st_size:a=read(f/'audit.out')
        require(success(checked,180) and a and a['valid'],'receipt audit '+row['slot'])
    if kind=='public' and parent.name=='primary':
        answer=read(path) if path.exists() else None
        result=score(row,run,answer,checked,a)
        save(f/'score.json',result)
        print(row['slot'],result['classification'],result['coordinates'],flush=True)
    return a
def validate():
    started=time.monotonic()
    data=identities(); d=RAW/'controls'; d.mkdir()
    hashes=stage(RAW/'fixtures',fixtures())
    require(hashes==data['fixtures'],'fixtures')
    save(PRE,dict(**data,at=utc(),preparation_s=time.monotonic()-started))
    changes={}
    for row in controls():
        run=launch(row,d,RAW/'fixtures',PRE)
        a=audit(row,d,RAW/'fixtures')
        require(success(run,19.5 if row['kind']=='public' else 20),'control exit')
        if row['kind']=='test':
            require('1 passed' in (d/row['slot']/'call.out').read_text(),'pytest')
        else:
            require(a and a['verified'] and a['complete'] and a.get('exact'),'positive verified control')
            if row['kind']=='public':require(not a['field'] and a['route']=='structural','easy plans')
            if row['kind']=='private':require(a.get('field_stats'),'private audit')
            changes.update(a.get('tamper') or {})
        print('control passed',row['slot'],flush=True)
    require(len(changes)==8,'eight mutations')
    unchanged()
    save(GATE,dict(preflight=sha(PRE),files=tree(d),tamper=changes,at=utc(),elapsed_s=time.monotonic()-started))
def freeze():
    cfg=unchanged()
    require(read(GATE)['preflight']==sha(PRE) and tree(RAW/'controls')==read(GATE)['files']
            and tree(RAW/'fixtures')==cfg['fixtures'],'control chain')
    save(FZ,dict(**{k:v for k,v in cfg.items() if k!='at'},gate=sha(GATE),preflight=sha(PRE),at=utc()))
    print(sha(FZ))
def draw():
    unchanged()
    require(read(FZ)['gate']==sha(GATE) and read(FZ)['preflight']==sha(PRE) and not DRAW.exists(),'draw gate')
    with (RAW/'salt-lock').open('x') as lock:
        lock.write(sha(FZ));lock.flush();os.fsync(lock.fileno())
    salt=secrets.token_hex(16)
    save(DRAW,dict(at=utc(),salt=salt,freeze=sha(FZ)))
    t=time.monotonic();c=time.process_time()
    hashes=stage(RAW/'inputs',generate(salt,read(ID)['prior']|read(PRE)['fixtures']))
    save(MAN,dict(at=utc(),draw=sha(DRAW),keys=keys(salt),files=hashes,schedule=schedule(),
                  generation_wall_s=time.monotonic()-t,generation_cpu_s=time.process_time()-c))
    print('manifest',sha(MAN),flush=True)
def intact():
    unchanged()
    require(read(DRAW)['freeze']==sha(FZ)==(RAW/'salt-lock').read_text() and
            read(MAN)['draw']==sha(DRAW) and read(MAN)['schedule']==schedule()==read(FZ)['schedule'] and
            read(MAN)['files']==tree(RAW/'inputs') and read(FZ)['preflight']==sha(PRE) and
            read(FZ)['gate']==sha(GATE) and read(GATE)['files']==tree(RAW/'controls'),'sealed chain')
def run():
    intact()
    d=RAW/'primary';d.mkdir(exist_ok=True)
    require(not END.exists() and not (RAW/'FAULT.json').exists(),'closed campaign')
    rows=schedule()
    for i in range(0,len(rows),2):
        pair=rows[i:i+2]
        for row in pair:
            f=d/row['slot']
            if not f.exists():launch(row,d,RAW/'inputs',MAN)
            else:
                require((f/'start.json').exists() and read(f/'start.json')['seal']==sha(MAN),'unknown start')
                if not (f/'acquired.json').exists():
                    print('consumed interrupted slot',row['slot'],flush=True)
                    continue
                require(all(sha(f/name)==h for name,h in read(f/'acquired.json')['files'].items()),'acquisition changed')
        for row in pair:
            f=d/row['slot']
            if (f/'acquired.json').exists() and not (f/'score.json').exists():
                audit(row,d,RAW/'inputs')
        require(tree(RAW/'cache')==read(ID)['identity']['cache'],'native drift')
    intact()
    save(END,dict(at=utc(),manifest=sha(MAN),files=tree(d)))
def targets(d):
    selected={}
    for row in schedule():
        if row['arm']!='current':continue
        p=d/row['slot']/'answer.json'
        if not p.exists():continue
        obj=read(p)
        if (obj['planning'].get('joint_field') or {}).get('status')!='PLANNED':continue
        for attempt in obj['attempts']:
            if attempt['backend']!='response':continue
            a=(attempt.get('mechanism') or {}).get('joint_field') or {}
            if a.get('status')=='CERTIFIED':continue
            if not a.get('gram_b64') or not a.get('margin_m'):
                pair=(row['n'],row['strength'])
                selected.setdefault(pair,dict(row,kind='reconstruct',scope='ALL',K=4*row['n'],slot='r'+row['stem']))
    return list(selected.values())
def reconstruct():
    intact()
    d=RAW/'primary'
    require(read(END)['files']==tree(d) and read(END)['manifest']==sha(MAN),'primary seal')
    work=targets(d)
    require(len(work)<=6,'construction cap')
    save(RAW/'reconstruction_plan.json',dict(primary=sha(END),targets=work,at=utc()))
    sub=RAW/'reconstruction';sub.mkdir()
    for r in work:
        run=launch(r,sub,RAW/'inputs',RAW/'reconstruction_plan.json')
        f=sub/r['slot']
        if (f/'answer.json').exists():
            cmd=[py('audit'),'-I','-B',HERE/'check_reconstruction.py',RAW,r['stem']]
            check=monitor(f,cmd,'audit',180)
            require(success(check,180),'construction audit')
        save(f/'score.json',dict(eligible=success(run,19.5),public_credit=False))
    save(RAW/'analytical.json',dict(plan=sha(RAW/'reconstruction_plan.json'),files=tree(sub),at=utc()))
if __name__=='__main__':
    method=sys.argv[1]
    try:{f.__name__:f for f in (validate,freeze,draw,run,reconstruct)}[method]()
    except Exception:
        if not (RAW/'FAULT.json').exists():
            save(RAW/'FAULT.json',dict(action=method,at=utc(),traceback=traceback.format_exc()))
        raise
