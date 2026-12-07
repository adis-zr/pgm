"""Installation identity and independent unary transport checks; no panel fit."""
import hashlib,json,os,subprocess,sys,time,zipfile
from pathlib import Path
from fractions import Fraction as F

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x):Path(p).write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')

def identity(out,repo):
    records={}
    for arm in ['candidate','base']:
        wheel=next((out/'wheels'/arm).glob('*.whl'))
        python=out/(arm+'-wheel/bin/python')
        info=json.loads(subprocess.check_output([str(python),'-c',
            'import pgm,json,gmpy2,numpy,scipy,psutil,sys;print(json.dumps(dict(pgm=pgm.__file__,python=sys.version,gmpy2=gmpy2.version(),mpfr=gmpy2.mpfr_version(),numpy=numpy.__version__,scipy=scipy.__version__,psutil=psutil.__version__)))'],cwd=out/'runner',env={**os.environ,'PYTHONPATH':str(out/'runner')},text=True))
        installed=Path(info['pgm']).parent.parent;files={}
        with zipfile.ZipFile(wheel) as z:
            for name in z.namelist():
                if name.startswith('pgm/') and name.endswith('.py'):
                    data=z.read(name);assert (installed/name).read_bytes()==data,name
                    expected=(repo/'src'/name).read_bytes() if arm=='candidate' else subprocess.check_output(['git','show','e6b865b69179add73e19c526279a6f0accae7a20:src/'+name],cwd=repo)
                    assert data==expected,name
                    files[name]=hashlib.sha256(data).hexdigest()
        records[arm]=dict(wheel_sha256=sha(wheel),files=files,count=len(files),environment=info)
    records['libdai_sha256']=sha(out/'comparator/libdai_plain')
    save(out/'setup/INSTALLATION_IDENTITY.json',records)
    print(json.dumps({k:v['count'] for k,v in records.items() if isinstance(v,dict)}))

def smoke(out,n):
    folder=out/'setup'/('unary-'+str(n));folder.mkdir()
    model=folder/'model.uai'
    model.write_text('MARKOV\n'+str(n)+'\n'+' '.join(['2']*n)+'\n'+str(n)+'\n'+''.join('1 '+str(i)+'\n' for i in range(n))+''.join('\n2\n1 3\n' for _ in range(n)))
    queries=[[v,s] for v in range(n) for s in [0,1]]
    task=dict(model=str(model),queries=queries,epsilon='1/200',delta='0',mode='deterministic',seed=1701)
    save(folder/'task.json',task)
    python=str(out/'candidate-wheel/bin/python')
    cmd=[python,str(out/'runner/strict_supervisor.py'),'--ledger',str(folder/'OWNED.jsonl'),'--scope','fm36r-setup','--job','unary-'+str(n),'--timeout','122','--mem-gib','3','--interval','.02','--cwd',str(out/'runner'),'--stdout',str(folder/'stdout.log'),'--stderr',str(folder/'stderr.log'),'--',python,str(out/'runner/public_probe.py'),str(folder/'task.json'),str(folder/'result.json')]
    env={**os.environ,**json.loads((out/'ENVIRONMENT.json').read_text()),'PYTHONPATH':str(out/'runner')}
    for k in ['PGM_WORK_LEDGER_DIR','PGM_WORK_SOURCE','PGM_IR_LEDGER_DIR','GBIDI_OWNER_DIR','GBIDI_PARENT_JID']:env.pop(k,None)
    save(folder/'LAUNCH.json',dict(command=cmd,epoch=time.time(),payload_bytes=len(json.dumps(queries,separators=(',',':')).encode())))
    start=time.monotonic()
    with (folder/'supervisor.log').open('w') as f:r=subprocess.run(cmd,env=env,cwd=out/'runner',stdout=f,stderr=f)
    owned=time.monotonic()-start
    terminal=next(x for x in reversed([json.loads(l) for l in (folder/'OWNED.jsonl').read_text().splitlines()]) if x.get('kind')=='RECEIPT')
    result=json.loads((folder/'result.json').read_text()) if (folder/'result.json').exists() else {}
    answers=result.get('answers',[])
    passed=(result.get('outcome')=='COMPLETE' and len(answers)==2*n and all(F(a['point'])==F(1 if a['state']==0 else 3,4) and a['guarantee']=='EXACT' for a in answers) and terminal['group_empty_at_receipt'] and not terminal['cleanup_unresolved'] and not terminal['nested_groups_live_at_receipt'] and terminal['natural_completion'])
    check=dict(passed=passed,outcome=result.get('outcome'),coordinates=len(answers),owned_wall_s=owned,terminal=terminal,returncode=r.returncode)
    save(folder/'CHECK.json',check);print(json.dumps({k:v for k,v in check.items() if k!='terminal'}),flush=True)
    assert passed

if __name__=='__main__':
    out=Path(sys.argv[2]).resolve()
    identity(out,Path(sys.argv[3]).resolve()) if sys.argv[1]=='identity' else smoke(out,int(sys.argv[3]))
