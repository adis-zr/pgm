"""Setup only. Use accepted native build cache and an isolated wheel from the pinned base."""
import base64,csv,hashlib,json,os,shutil,subprocess as sp,sys,sysconfig,time
from pathlib import Path as P
t0=time.monotonic()
base='87178585b32a680f6079e1c6bef7afb5204bba92'
repo=P.cwd(); top=repo.parent; hist=top/'historical'; evidence=top/'fm38'; setup=evidence/'setup'
rroot=hist/'36R'/'fm36r'; oroot=hist/'36'/'FM36'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def save(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
start=dict(utc=(top/'start').read_text().strip(),branch='research/fm38-grid-transfer',base=base,
           live_main=sp.check_output(['git','ls-remote','origin','refs/heads/main'],text=True).split()[0],
           tree=sp.check_output(['git','rev-parse',base+'^{tree}',base+':src',base+':tests'],text=True).splitlines())
assert start['tree']==['16d05f22b68c185b0057cdb02ecce7cc582f3fcc','ac9bd5e526760ff6dee27adab9d32270c7134aec','123f114ddb5cfaec48984753c99960b76c15f652']
save(setup/'start.json',start)
record={}
for man,folder in [(hist/'PGM_FM36R_MANIFEST.json',hist/'36R'),(rroot/'ORIGINAL_MANIFEST.json',hist/'36')]:
    d=read(man); fn=d['archive']['name']
    assert sha(hist/fn)==d['archive']['sha256']
    for m in d['members']:assert sha(folder/m['path'])==m['sha256'],m
    record[fn]=dict(archive=sha(hist/fn),manifest=sha(man),verified=len(d['members']))
    shutil.copy2(man,setup/man.name)
save(setup/'historical.json',record)
assert sha(rroot/'ORIGINAL_COMPLETE_EVIDENCE.tar.xz')==sha(hist/'PGM_FM36_COMPLETE_EVIDENCE.tar.xz')
for key in ['A032-FOCUSED','A128-ALL','B064-FOCUSED','C096-FOCUSED']:
    root=rroot if key=='A128-ALL' else oroot
    for s,p in [('candidate',root/'runs'/key/'result.json'),('reference',root/'references'/key[:4]/'result.json')]:
        shutil.copy2(p,evidence/'history'/(key+'.'+s+'.json'))
shutil.copy2(rroot/'runs/CONTROL-A032-FOCUSED/result.json',evidence/'history/A032-FOCUSED.repair.json')
env={k:v for k,v in read(rroot/'ENVIRONMENT.json').items() if k.endswith('THREADS') or k in ['CC','CXX']}
env.update(PGM_NATIVE_CACHE=str(evidence/'native-cache'),PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',PYTHONPATH='')
save(setup/'env.json',env)
for part in ['block','response','structural']:
    shutil.copytree(rroot/'native-cache'/part,evidence/'native-cache'/part,dirs_exist_ok=True)
src=top/'build-source';src.mkdir(exist_ok=True)
sp.run(['bash','-ec',f'git archive {base} src pyproject.toml | tar -x -C "{src}"'],check=True)
venv=top/'installed';py=venv/'bin/python'
def call(*cmd,cwd=top,out=None):
    print('setup',*cmd,flush=True)
    r=sp.run(list(map(str,cmd)),cwd=cwd,check=True,env={**os.environ,**env},stdout=sp.PIPE if out else None)
    if out:(setup/out).write_bytes(r.stdout)
call(sys.executable,'-m','venv','--without-pip',venv)
site=venv/'lib/python3.12/site-packages'
for stem in ['numpy','scipy','psutil']:
    for path in P(sysconfig.get_paths()['purelib']).glob(stem+'*'):
        if not (site/path.name).exists():(site/path.name).symlink_to(path)
dep=P(sys.argv[1])
for path in dep.glob('gmpy2*'):shutil.copytree(path,site/path.name,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
verified={}
for name,h,sz in csv.reader((site/'gmpy2-2.3.2.dist-info/RECORD').read_text().splitlines()):
    if not h:continue
    b=(site/name).read_bytes()
    assert h=='sha256='+base64.urlsafe_b64encode(hashlib.sha256(b).digest()).decode().rstrip('=') and len(b)==int(sz)
    verified[name]=sha(site/name)
save(setup/'gmpy2.json',verified)
call(sys.executable,'-m','pip','wheel','--no-index','--no-build-isolation','--no-deps','-w',setup,src)
wheel=next(setup.glob('*.whl'))
call(sys.executable,'-m','pip','--python',py,'install','--no-index','--no-deps','--force-reinstall',wheel)
files={}
for f in (site/'pgm').rglob('*'):
    if f.is_file() and '__pycache__' not in f.parts:
        name=str(f.relative_to(site));assert sha(f)==sha(repo/'src'/name)==sha(src/'src'/name)
        files[name]=sha(f)
assert all(str(p.relative_to(src/'src')) in files for p in (src/'src/pgm').rglob('*.py'))
call(py,'-I','-c',"""import sys,importlib.util,json,pgm,numpy,scipy,psutil,gmpy2,platform
assert not any(importlib.util.find_spec(k) for k in ('research','benchmarks'))
print(json.dumps(dict(pgm=pgm.__file__,python=sys.version,numpy=numpy.__version__,scipy=scipy.__version__,psutil=psutil.__version__,gmpy2=gmpy2.version(),mpfr=gmpy2.mpfr_version(),platform=platform.platform(),paths=sys.path)))""",out='imports.json')
def cache():return {str(p.relative_to(evidence)):sha(p) for p in (evidence/'native-cache').rglob('*') if p.is_file()}
native=cache()
for suffix,srcname in [('structural/cex','cex_kernel.cpp'),('structural/stream','stream_kernel.cpp'),('block/sampler','sampler_kernel.cpp'),('response/heatbath','heatbath_native.c')]:
    d=read(evidence/'native-cache'/(suffix+'_build.json'))
    assert d['source_sha256']==sha(next((site/'pgm').rglob(srcname))) and d['binary_sha256'] in native.values()
call(py,'-I','-m','pgm.build',cwd=evidence/'runner',out='build.json')
assert native==cache()
save(setup/'identity.json',dict(files=files,wheel_sha256=sha(wheel),installed=str(site/'pgm'),native=native,python=str(py),
     setup_wall_s=time.monotonic()-t0,compilation_s=0,provenance='FM36-R manifest-verified exact build cache. Original CC and CXX strings retained for cache identity only. No compiler executed.'))
print('verified',len(files),'installed files and',len(native),'native files',flush=True)
