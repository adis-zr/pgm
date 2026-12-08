"""Build isolated packages. No inference or test collection. Keep venv executable spelling."""
import base64, csv, hashlib, json, os, shutil, subprocess as sp, sys, sysconfig, time
from pathlib import Path as P

repo=P(__file__).resolve().parents[2]
top=repo.parent
root=top/'evidence'
old=top/'refs/fm38'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def save(p,x):p.write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
def digests(path):return {str(p.relative_to(path)):sha(p) for p in sorted(path.rglob('*')) if p.is_file() and '__pycache__' not in p.parts}

def main(label,deps):
    start=time.monotonic()
    setup=root/'setup'/label
    setup.mkdir()
    venv=top/('venv-'+label)
    sp.run([sys.executable,'-m','venv','--without-pip',venv],check=True)
    site=venv/'lib/python3.12/site-packages'
    py=venv/'bin/python'
    for stem in ['numpy','scipy','psutil']:
        for f in P(sysconfig.get_paths()['purelib']).glob(stem+'*'):
            (site/f.name).symlink_to(f)
    for f in deps.iterdir():
        if f.name.startswith(('gmpy2','pytest','_pytest','pygments','iniconfig','packaging','pluggy','py.py')):
            if f.is_dir():shutil.copytree(f,site/f.name,ignore=shutil.ignore_patterns('__pycache__'))
            else:shutil.copy2(f,site/f.name)
    checked={}
    for dist in site.glob('*.dist-info'):
        if dist.is_symlink():
            checked[dist.name+'/RECORD']=sha(dist/'RECORD')
            continue
        for name,h,size in csv.reader((dist/'RECORD').read_text().splitlines()):
            if not h or '..' in P(name).parts:continue
            b=(site/name).read_bytes()
            assert h=='sha256='+base64.urlsafe_b64encode(hashlib.sha256(b).digest()).decode().rstrip('=') and len(b)==int(size),name
            checked[name]=sha(site/name)
    save(setup/'deps.json',checked)
    env=read(old/'setup/env.json')
    cache=setup/'native-cache'
    if label=='tests':
        tools=top/'toolchain/root/usr'
        env.update(CC=str(tools/'bin/clang-19'),CXX=str(tools/'bin/clang++-19'),
                   LD_LIBRARY_PATH=str(tools/'lib/x86_64-linux-gnu'),PYTHONPATH=str(repo/'src')+':'+str(repo))
    else:
        shutil.copytree(old/'native-cache',cache)
    env.update(PGM_NATIVE_CACHE=str(cache),PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
    save(setup/'env.json',env)
    def call(*cmd,cwd=top,out=None):
        r=sp.run(list(map(str,cmd)),cwd=cwd,env={**os.environ,**env},check=True,stdout=sp.PIPE if out else None)
        if out:(setup/out).write_bytes(r.stdout)
    source=top/('source-'+label)
    source.mkdir()
    tree=top/'base' if label=='base' else repo
    shutil.copytree(tree/'src',source/'src',ignore=shutil.ignore_patterns('__pycache__','*.egg-info'))
    shutil.copy2(tree/'pyproject.toml',source)
    call(sys.executable,'-m','pip','wheel','--no-index','--no-deps','--no-build-isolation','-w',setup,source)
    wheel=next(setup.glob('*.whl'))
    call(sys.executable,'-m','pip','--python',py,'install','--no-compile','--no-index','--no-deps',wheel)
    files=digests(site/'pgm')
    omitted={'algorithms/structural/libcex_kernel.dylib','algorithms/structural/libstream_kernel.so','algorithms/cbi/README.md'}
    assert files=={k:v for k,v in digests(tree/'src/pgm').items() if k not in omitted}
    call(py,'-I','-B','-c',"""import sys,platform,importlib.util as u,json,pgm,numpy,psutil,scipy,gmpy2,importlib.metadata as im
assert not any(u.find_spec(k) for k in ('research','benchmarks'))
print(json.dumps(dict(python=sys.version,executable=sys.executable,paths=sys.path,platform=platform.platform(),pgm=pgm.__file__,mpfr=gmpy2.mpfr_version(),versions={k:im.version(k) for k in ('numpy','scipy','gmpy2','psutil','pytest')})))""",out='imports.json')
    assert read(setup/'imports.json')['executable']==str(py)
    t=time.monotonic()
    call(py,'-I','-B','-m','pgm.build',out='build.json')
    build=time.monotonic()-t
    native=digests(cache)
    if label!='tests':
        assert native==digests(old/'native-cache')
        assert {f'native-cache/{k}':v for k,v in native.items()}==read(old/'setup/identity.json')['native']
    for f,src in [('structural/cex','cex_kernel.cpp'),('structural/stream','stream_kernel.cpp'),('block/sampler','sampler_kernel.cpp'),('response/heatbath','heatbath_native.c')]:
        b=read(cache/(f+'_build.json'))
        assert b['source_sha256']==sha(next((site/'pgm').rglob(src))) and b['binary_sha256'] in native.values()
        flags=b.get('flags',b.get('compiler_flags'))
        assert '-ffp-contract=off' in flags and '-fno-fast-math' in flags
        assert flags==read(old/'native-cache'/(f+'_build.json')).get('flags',read(old/'native-cache'/(f+'_build.json')).get('compiler_flags'))
    save(setup/'identity.json',dict(files=files,native=native,python=str(py),installed=str(site/'pgm'),wheel_sha256=sha(wheel),
       dependencies=sha(setup/'deps.json'),env=sha(setup/'env.json'),build=sha(setup/'build.json'),
       provenance='new test-only strict Clang 19 build' if label=='tests' else 'verified FM38 strict native cache reuse; CC/CXX are original key strings only',
       setup_s=time.monotonic()-start,build_command_s=build))
    print(label,len(files),'files',len(native),'native files',round(time.monotonic()-start,3),flush=True)
if __name__=='__main__':main(sys.argv[1],P(sys.argv[2]))
