"""Fresh subprocesses. Run from repository root. No data reuse in inference."""
import argparse,os,json,hashlib,sys,time,signal,subprocess,resource
from pathlib import Path
import psutil
D=Path('research/fm44')
def hashfile(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rows(m):
    for name,x in m.items():
        family=x['family']
        det=family in ('signed','FM41') or name=='DBN_11'
        for focus in [False,True] if name in {'B22','B24','O24','C64','E64','FC64','FE64','FB26','FB28','FT60m','FHub','Pair60m','DBN_11'} else [False]:
            for rep in range(2 if name in {'C64','E64','FC64','FE64','B24','FB26'} and not focus else 1):
                arms=['new','auto']
                if det:
                    if name not in ('O24','FO26','DBN_11'):arms+=['support']
                    if name in ('B22','B24','FB24'):arms+=['stream']
                elif x['family']!='UAI':arms+=['response']
                if not rep and not focus:arms+=['BP_FAST']
                if name in ['Pair10','FT10','C6','C64','B24','Hub','DBN_11','FB26','FHub'] and not rep and not focus:arms+=['JTREE']
                if not rep and not focus:
                    if name in ('C64','E64','E96','FC64','FE64'):arms+=['identity','scalar','unit']
                    if name in ('Pair10','Pair60','Pair60m','FT60m','FT90m'):arms+=['single']
                    if name in ('Hub','FHub'):arms+=['pac']
                tag='DGP9-SAMPLE' if x['part']=='exposed' else 'FM44-B-SAMPLE'
                seed=1+int.from_bytes(hashlib.sha256(f"{tag}|{x['model_sha256']}|{rep}".encode()).digest()[:8],'big')%((1<<31)-1)
                v=x['free'];q=[v[i*len(v)//4] for i in range(4)] if focus else v
                for arm in arms:
                    label='F' if focus else 'A'
                    yield dict(id=f'{name}-{label}-{rep}-{arm}',model=name,part=x['part'],family=family,
                               path=x['path'],model_sha256=x['model_sha256'],evidence_sha256=x['evidence_sha256'],
                               scope=label,variables=q,K=sum(x['cards'][i] for i in q),epsilon='1/200',
                               delta='0' if det else '1/1000000',seed=4001 if det else seed,
                               rep=rep,arm=arm,outer=22 if det else 20,inner=20 if det else 19.5,mib=3072)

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
    else:
        opts={'new':[],'identity':['--gauge','identity'],'scalar':['--gauge','scalar'],'unit':['--bets','unit'],
              'single':['--regions','single'],'pac':['--route','pac']}[arm]
        cmd=['solve.py',*common,*contract,*opts,'--witness',str(gram)]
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
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('root',type=Path)
    ap.add_argument('part',choices=['exposed','fresh'])
    ap.add_argument('lane',choices=['new','auto','response','extras','external','all','list'])
    ap.add_argument('--core',type=int)
    ap.add_argument('--shard',default='0/1')
    ap.add_argument('--only')
    a=ap.parse_args();root=a.root
    for f in ['raw','logs','gram','refs']:(root/f).mkdir(exist_ok=True,parents=True)
    m=json.loads((root/'inputs'/(a.part+'.json')).read_text())
    work=list(rows(m))
    if a.lane=='list':
        (root/(a.part+'-schedule.json')).write_text(json.dumps(work,indent=1)+'\n')
        print(len(work));sys.exit()
    if a.core is not None:os.sched_setaffinity(0,[a.core])
    i,k=map(int,a.shard.split('/'))
    def lane(arm):
        if arm in ('new','response'):return arm
        if arm in ('auto','support','stream'):return 'auto'
        if arm in ('BP_FAST','JTREE'):return 'external'
        return 'extras'
    jobs=[r for r in work if a.lane in ('all',lane(r['arm'])) and (not a.only or r['id'] in a.only.split(','))]
    for job in jobs[i::k]:run(job,root,a.core)
