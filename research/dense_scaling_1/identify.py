"""Verify clean worktrees and installed code against pins, not just version tags."""
import os,sys,subprocess,zipfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from design import *
BASE=REPO.parent
RAW=BASE/'raw'
def py(arm):return BASE/('env-'+arm)/'bin/python'
def git(folder,*args):
    return subprocess.check_output(['git','-C',folder,*args],text=True).strip()
def inspect():
    require(os.environ.get('PGM_NATIVE_CACHE')==str(RAW/'cache') and os.environ['CC']=='clang' and os.environ['CXX']=='clang++','compiler/cache')
    require(CPU in os.sched_getaffinity(0) and all(os.environ[x]=='1' for x in dense.THREADS),'placement')
    installs={}; libs={}
    for arm,pin in PINS.items():
        folder=BASE/arm
        ids=git(folder,'rev-parse','HEAD','HEAD^{tree}','HEAD:src','HEAD:tests').split()
        require(ids==pin and not git(folder,'status','--porcelain'),'pin or worktree')
        data=dense.install(py(arm),RAW)
        wheel,=(RAW/'setup'/arm).glob('*.whl')
        with zipfile.ZipFile(wheel) as z:
            contents={x[4:]:digest(z.read(x)) for x in z.namelist() if x.startswith('pgm/') and not x.endswith('/')}
        require(contents==data['source'] and contents,'package vs wheel')
        for k,h in contents.items(): require(sha(folder/'src/pgm'/k)==h,'source vs package '+k)
        src=tree(folder/'src/pgm')
        require(all(k in contents for k in src if k.endswith(('.py','.cpp','.c','.hpp'))),'unpackaged code')
        installs[arm]=dict(ids=ids,install=data,wheel_sha=sha(wheel))
    require(git(BASE/'current','rev-parse','HEAD^')==PARENT,'parent')
    git(REPO,'merge-base','--is-ancestor',PINS['previous'][0],PARENT)
    require(installs['current']['install']['deps']==installs['previous']['install']['deps'],'deps')
    for arm in (*PINS,'audit'):
        site=BASE/('env-'+arm)/'lib/python3.12/site-packages'
        lib={str(f.relative_to(site)):sha(f) for f in sorted(site.rglob('*.so*')) if f.is_file()}
        require(lib and (not libs or lib==libs),'numeric libraries')
        libs=lib
    cache=tree(RAW/'cache')
    require(cache==read(RAW/'setup/loaders.json')['after'],'cache changes')
    native=read(RAW/'setup/current/native.json')
    require(native['binary_sha256']==cache['fields/'+native['library']] and
            native['source_sha256']==installs['current']['install']['source']['algorithms/fields/native.cpp'],'field native')
    return dict(installs=installs,cache=cache,libs=libs,interpreter=sha(Path(sys.executable)),
        setup=tree(RAW/'setup'),compiler=sha(Path(shutil.which('clang++'))),parent=PARENT,
        affinity=sorted(os.sched_getaffinity(0)),threads={x:os.environ[x] for x in dense.THREADS})
if __name__=='__main__':
    start=time.monotonic()
    info=inspect(); end=time.monotonic()
    hist=historical()
    save(RAW/'identity.json',dict(identity=info,prior=hist,identity_s=end-start,regeneration_s=time.monotonic()-end,at=utc()))
    print('Identical packages, numerical libraries and all historical data verified',len(hist))
