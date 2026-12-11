"""Run from repo root. Always prepare in an empty output directory."""
import argparse,os,json,hashlib,sys,time,signal,subprocess,resource
from pathlib import Path
import psutil
from research.fm44 import panel,campaign
from research.fm45 import families as gen
D=Path('research/fm44')
hashfile=campaign.hashfile

def panel45(root):
    out={}
    def add(key,fam,fn,*args,ref=None,scale=None):
        tag='FM45-SEALED-R1-20261210/'+key+'/'
        model=fn(tag,*args)
        path=root/'inputs'/(key+'.uai')
        panel.u.write(str(path),model)
        ev=Path(str(path)+'.evid')
        cards=model['cards']
        out[key]=dict(part='fresh45',origin=tag,name=key,path=str(path),n=len(cards),
            family=fam,truth=ref,scale=scale,cards=cards,evidence=list(map(int,ev.read_text().split())),
            free=[i for i in range(len(cards)) if i not in model['evidence']],
            model_sha256=hashfile(path),evidence_sha256=hashfile(ev))
    for topo,code in [('clique','C'),('er50','E')]:
        for s in [50,60,65,70,75,200]:
            add(f'Q{code}64s{s}','DGP4',gen.dense,64,topo,s,scale=s)
    for n,s in [(128,60),(128,65),(160,50),(192,50),(6,70),(6,200)]:
        add(f'QC{n}s{s}','DGP4',gen.dense,n,'clique',s,scale=s,ref='oracle' if n==6 else None)
    for s in [130,150,200]:
        add(f'Y64s{s}','DGP2',gen.dense,64,'clique',s,2,scale=s)
    for n,b in [(10,128),(60,128),(60,90),(90,160)]:
        add(f'M{n}b{b}','matching',gen.matching,n,3,b,ref='oracle' if n==10 else None)
    for n,strength in [(12,12),(60,12),(120,12),(60,2)]:
        add(f'T{n}x{strength}','triangles',gen.islands,n,strength,ref='oracle' if n==12 else None)
    for n in [6,32,64]:
        add(f'H{n}','fringe',gen.fringe,n,ref='oracle' if n==6 else None)
    for n,r in [(48,(9,10)),(128,(9,10)),(64,(4,5))]:
        add(f'A{n}','anti',gen.anti,n,r,ref='count')
    for n in [44,48,52,56,60]:
        add(f'W{n}','weak-bip',gen.bipartite,n)
    add('S48','signed-bip',gen.bgraph,24)
    return out

opts={'fm45':[], 'noFit':['--no-fit'],'single':['--regions','single'],
      'pair':['--regions','pair'],'noElim':['--no-elim'],
      'plain':['--method','plain'],'sharp':['--method','sharp'],'color':['--method','color'],
      'split':['--route','split'],'pac':['--route','pac']}

def schedule(h,new):
    for r in campaign.rows(h):
        if r['arm']!='new': continue
        arms=['fm45']
        if not r['rep'] and r['scope']=='A':
            if r['model'] in ('Grids_11','Grids_14','CSP_11','Segmentation_11','C64','FC128','FT60','B24'):
                arms+=['auto','fm44']
        for arm in arms:
            yield r|dict(arm=arm,id=r['id'][:-3]+arm)
    for key,x in new.items():
        scopes=[('A',0)]
        if key in ('QC64s70','QE64s70','M60b128','H64','T120x12','W56'):
            scopes.append(('F',0))
        if key in ('QC64s70','QE64s70','T120x12'):scopes.append(('A',1))
        for scope,rep in scopes:
            arms=['fm45','fm44','auto','response']
            if scope=='A' and rep==0:
                arms+=['BP_FAST']
                if x['truth'] or key in ('W44','QC64s70','T60x12'): arms+=['JTREE']
                if key in ('QC64s65','QC64s70','QE64s70','QC64s75','QE64s75'):
                    arms+=['noFit','plain','color']
                if key in ('Y64s130','Y64s150','A48','A64','A128'):arms+=['sharp','color']
                if x['family'] in ('triangles','matching'):arms+=['single','pair']
                if x['family']=='fringe':arms+=['noElim']
                if x['family'] in ('weak-bip','signed-bip'):arms+=['pac','split']
            v=x['free']
            q=v if scope=='A' else [v[i*len(v)//4] for i in range(4)]
            seed=1+int.from_bytes(hashlib.sha256(f"FM45-R1|{x['model_sha256']}|{rep}".encode()).digest()[:8],'big')%((1<<31)-1)
            for arm in arms:
                yield dict(id=f'{key}-{scope}-{rep}-{arm}',model=key,arm=arm,part='fresh45',family=x['family'],
                    path=x['path'],model_sha256=x['model_sha256'],evidence_sha256=x['evidence_sha256'],
                    scope=scope,variables=q,K=sum(x['cards'][i]for i in q),epsilon='1/200',
                    delta='1/1000000',seed=seed,rep=rep,outer=20,inner=19.5,mib=3072)

def run(row,root,core):
    name=row['id'];arm=row['arm'];raw=root/'raw'/(name+'.json');log=root/'logs'/(name+'.json')
    assert not raw.exists() and not log.exists(),name
    p=row['path']
    assert hashfile(p)==row['model_sha256'] and hashfile(p+'.evid')==row['evidence_sha256']
    common=[p,'--variables',','.join(map(str,row['variables'])) if row['scope']=='F' else 'all','--budget',str(row['inner'])]
    contract=['--epsilon',row['epsilon'],'--delta',row['delta'],'--seed',str(row['seed'])]
    gram=root/'gram'/(name+'.npz')
    if arm in ('auto','response','support','stream'):
        cmd=['baseline.py',*common,*contract,'--arm',arm]
    elif arm in ('BP_FAST','JTREE'):
        cmd=['external.py',*common,'--arm',arm]
    elif arm=='fm44':
        cmd=['solve.py',*common,*contract,'--witness',str(gram)]
    else:
        cmd=['../fm45/engine.py',*common,*contract,*opts[arm],*([] if arm=='fm45' else ['--no-public']),'--witness',str(gram)]
    cmd[0]=str(D/cmd[0])
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0')
    cmd=[sys.executable,*cmd]
    peak=0;stop=None;start=time.time();t=time.monotonic()
    u0=resource.getrusage(resource.RUSAGE_CHILDREN)
    with raw.open('xb') as body,(root/'logs'/(name+'.stderr')).open('xb') as err:
        child=subprocess.Popen(cmd,env=env,start_new_session=True,stdout=body,stderr=err)
        proc=psutil.Process(child.pid)
        seen=set()
        while child.poll() is None:
            try:
                tree=[proc,*proc.children(recursive=True)]
                seen.update(tree)
                rss=0
                for node in tree:
                    try:rss+=node.memory_info().rss
                    except psutil.NoSuchProcess:pass
                peak=max(peak,rss)
            except psutil.NoSuchProcess:pass
            if time.monotonic()-t>=row['outer']:stop='TIMEOUT'
            if peak>(row['mib']<<20):stop='MEMORY'
            if stop:
                for node in reversed(list(seen)):
                    try:node.kill()
                    except psutil.NoSuchProcess:pass
                try:os.killpg(child.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                child.wait(timeout=5);break
            time.sleep(.009)
    wall=time.monotonic()-t
    u=resource.getrusage(resource.RUSAGE_CHILDREN)
    if not stop and wall>row['outer']:stop='LATE'
    if not stop and child.returncode:stop='ERROR'
    try:z=json.loads(raw.read_bytes())
    except (ValueError,UnicodeError): z={};stop=stop or 'NO_JSON'
    if z.get('peak_rss_kib',0)>row['mib']*1024:stop='MEMORY'
    if z:
        b=z.get('binding',z)
        if any(b.get(i)!=row[i] for i in ('model_sha256','evidence_sha256')):stop=stop or 'BINDING'
    receipt=dict(**row,cmd=cmd,start_utc=time.strftime('%FT%TZ',time.gmtime(start)),core=core,owned_s=wall,
                 cpu_s=u.ru_utime+u.ru_stime-u0.ru_utime-u0.ru_stime,tree_sample_peak=peak,returncode=child.returncode,
                 stopped=stop,raw_sha256=hashfile(raw),gram_sha256=hashfile(gram) if gram.exists() else None,
                 result=stop or z.get('outcome',z.get('status')),complete=bool(not stop and z.get('complete') and z.get('published')==row['K']))
    log.write_text(json.dumps(receipt,indent=1)+'\n')
    print(name,receipt['result'],round(wall,3),z.get('worst_radius'),z.get('reason',''),flush=True)
def lane(root,q,core):
    os.sched_setaffinity(0,[core])
    with (root/f'core{core}.log').open('x') as f:
        sys.stdout=f
        while True:
            row=q.get()
            if row is None: break
            run(row,root,core)

def main():
    import multiprocessing as mp
    root=Path(sys.argv[1])
    if sys.argv[2]=='prepare':
        for f in ['raw','logs','gram','refs','inputs']:(root/f).mkdir(parents=True)
        h=panel.models('exposed',root/'inputs')|panel.models('fresh',root/'inputs')
        x=panel45(root)
        assert not (x.keys() & h.keys())
        (root/'inputs'/'fresh45.json').write_text(json.dumps(x,indent=2)+'\n')
        rows=list(schedule(h,x))
        assert len(rows)==len({v['id'] for v in rows})
        assert sum(r['arm']=='fm45' and r['part']!='fresh45' for r in rows)==57
        (root/'schedule.json').write_text(json.dumps(rows,indent=1)+'\n')
        print(len(rows),len(x),hashfile(root/'schedule.json'))
    elif sys.argv[2]=='run':
        ctx=mp.get_context('fork')
        q=ctx.Queue()
        cores=sorted(os.sched_getaffinity(0))[:9]
        workers=[ctx.Process(target=lane,args=(root,q,i)) for i in cores]
        for p in workers:p.start()
        rows=json.loads((root/'schedule.json').read_text())
        for r in rows:q.put(r)
        for p in workers:q.put(None)
        for p in workers:p.join()
        assert all(p.exitcode==0 for p in workers)
        assert len(list((root/'logs').glob('*.json')))==len(rows)
    elif sys.argv[2]=='refs':
        for key,v in json.loads((root/'inputs'/'fresh45.json').read_text()).items():
            if v['truth']:
                cmd=[sys.executable,'research/fm45/'+v['truth']+'45.py',v['path'],'--output',str(root/'refs'/(key+'.json'))]
                subprocess.run(cmd,check=True,timeout=120)
                print(key,json.loads((root/'refs'/(key+'.json')).read_text())['status'])
if __name__=='__main__':main()
