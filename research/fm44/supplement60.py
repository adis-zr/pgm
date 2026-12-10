"""Post-freeze exact validation, with no change to inference or scored runs.

From the checkout root:

  python research/fm44/supplement60.py build ../supplement60
  timeout 300 taskset -c 0-7 python research/fm44/supplement60.py solve ../supplement60 ../evidence/inputs/FB30.uai

Each GMP worker fixes the three most significant left bits and Gray-enumerates
the remaining m-3. Add all eight unreduced partitions and numerators first.
Only the privately generated FM41 copies change. A worker's fixed left variable
has exactly one zero numerator. All *merged* numerators must be positive.
"""
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from time import monotonic, process_time, thread_time
import argparse
import json
import os
import resource
import subprocess
import sys
import types

BASE = Path(__file__).resolve().parents[1] / 'difficulty41'
PINS = {'truth.py':'c519b4a5c6869e369271a5a9b5eacc5447d27bd1cd6b865ffe71e4e067345b62',
        'truth.cpp':'b0a96fec2b866ee563a0f3b3c95a83ee714a33260a10f63c38df5e92c286650a'}
CPP = [
    ('m >= 1 && m <= 24', 'm >= 4 && m <= 30'),
    ('const int m = integer();', '''const int m = integer();
    const unsigned shard = integer();
    require(shard < 8);'''),
    ('''for (auto& row : left) left_mass *= row[0];
    const uint32_t limit = 1u << m;''',
     '''const uint32_t limit = 1u << (m-3), prefix = shard * limit;
    for (int i=0; i<m; ++i) {
        const unsigned fixed = (prefix >> i) & 1u;
        left_mass *= left[i][fixed];
        if (fixed) for (Move move : incident[i]) {
            key[move.j] += move.step;
            require(static_cast<unsigned>(key[move.j]) < bins[move.j].size());
        }
    }'''),
    ('const uint32_t x = t ^ (t >> 1);', 'const uint32_t x = prefix | (t ^ (t >> 1));'),
    ('uint32_t bitset = x;', 'uint32_t bitset = x & (limit-1);'),
    ('require(z > 0);', '''require(z > 0);
    for (int i=m-3; i<m; ++i) if ((prefix>>i)&1u) ones[i]=z;'''),
    ('require(q > 0 && zero > 0);', 'require(q >= 0 && zero >= 0);')]
PY = [
    ('2 <= n <= 48', '8 <= n <= 60'),
    ('def _condition(raw):', 'def _condition(raw, shard):'),
    ('data = [m]', 'data = [m, shard]'),
    ('updates += 1 << (m - i - 1)', 'if i < m-3: updates += 1 << (m - i - 4)'),
    ('all(min(pair) > 0 and sum(pair) == z for pair in nums)',
     'all(min(pair) >= 0 and sum(pair) == z for pair in nums)'),
    ('1 << m', '1 << (m-3)'),
    ('m * (1 << (m-1))', '(m-3) * (1 << (m-4))')]


def check(test, reason):
    if not test:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def derived(name):
    data=(BASE/name).read_bytes()
    check(digest(data)==PINS[name], 'base changed')
    text=data.decode()
    if name=='truth.py':
        text=text.split('def _enumerate(raw):')[0]
    for old,new in PY if name=='truth.py' else CPP:
        check(text.count(old)==(3 if old=='1 << m' else 1), old)
        text=text.replace(old,new)
    return text.encode()


def build(dest):
    t=monotonic()
    dest.mkdir(exist_ok=True,parents=True)
    check(dest!=BASE, 'private copies only')
    active={}
    for name in PINS:
        data=derived(name)
        (dest/name).write_bytes(data)
        active[name]=digest(data)
    lib=dest/'gray.so'
    cmd=['g++','-O3','-std=c++17','-fPIC','-shared',str(dest/'truth.cpp'),
         '-lgmp','-Wl,-z,defs','-o',str(lib)]
    subprocess.run(cmd,check=True,timeout=60)
    rec=dict(command=cmd,compiler=subprocess.check_output(['g++','--version'],text=True).splitlines()[0],
             base=PINS,active=active,binary_sha256=digest(lib.read_bytes()),build_s=monotonic()-t)
    (dest/'build.json').write_text(json.dumps(rec,indent=2)+'\n')
    print(rec)


def solve(dest,path,control):
    t,cpu=monotonic(),process_time()
    rec=json.loads((dest/'build.json').read_text())
    for name in PINS:
        data=derived(name)
        check(digest(data)==rec['active'][name] and data==(dest/name).read_bytes(), 'source identity')
    lib=dest/'gray.so'
    check(digest(lib.read_bytes())==rec['binary_sha256'], 'binary identity')
    os.environ['FM41_TRUTH_SO']=str(lib)
    ref=types.ModuleType('private_fm41')
    exec(compile(derived('truth.py'),str(dest/'truth.py'),'exec'),ref.__dict__)
    raw=path.read_bytes()
    ev=Path(str(path)+'.evid').read_bytes()
    check(ev.split()==[b'0'],'empty evidence')
    m=ref._parse(raw)[0]
    binding={'model_sha256':digest(raw),'evidence_sha256':digest(ev)}

    def worker(shard):
        wc,wt=thread_time(),monotonic()
        z,nums,work=ref._condition(raw,shard)
        check(z>0 and len(nums)==2*m,'inventory')
        for i,pair in enumerate(nums):
            check(sum(pair)==z, 'mass mismatch')
            if m-3 <= i < m:
                check(pair[(shard>>(i-(m-3)))&1]==z,'incorrect fixed state')
            else:
                check(min(pair)>0,'unexpected empty state')
        out=dict(shard=shard,work=work,Z=str(z),nums=nums,elapsed_s=monotonic()-wt,cpu_s=thread_time()-wc)
        payload=json.dumps(out,separators=(',',':')).encode()
        (dest/f'{path.stem}.part{shard}.json').write_bytes(payload)
        print(path.stem,shard,out['elapsed_s'],out['cpu_s'],flush=True)
        return out

    with ThreadPoolExecutor(max_workers=8) as pool:
        parts=list(pool.map(worker,range(8)))
    check([p['shard'] for p in parts]==list(range(8)), 'partition coverage')
    check(sum(p['work']['left_assignments'] for p in parts)==1<<m, 'configuration count')
    z=sum(int(p['Z'])for p in parts)
    nums=[[sum(p['nums'][i][x]for p in parts)for x in range(2)]for i in range(2*m)]
    check(all(min(q)>0 and sum(q)==z for q in nums),'final inventory')
    points={str(i):[str(Fraction(u,z))for u in row] for i,row in enumerate(nums)}
    if control:
        prior=json.loads(control.read_bytes())
        check((binding,str(z),points)==(prior['binding'],prior['clamped_weight'],prior['points']), 'control mismatch')
    result=dict(model=str(path),binding=binding,n=2*m,rows=1<<m,evidence={},positive_mass_witness=True,
                status='EXACT',method='FM41 GMP in eight disjoint high-bit slices, post-freeze',
                control_sha256=digest(control.read_bytes()) if control else None,
                source_sha256=rec['active'],binary_sha256=rec['binary_sha256'],runner_sha256=digest(Path(__file__).read_bytes()),
                clamped_weight=str(z),points=points,
                shards=[{k:v for k,v in p.items() if k!='nums'} for p in parts],
                cpu_s=process_time()-cpu,elapsed_s=monotonic()-t,
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (dest/(path.stem+'.json')).write_text(json.dumps(result,separators=(',',':'))+'\n')
    print('EXACT',path.stem,2*m,z.bit_length(),result['elapsed_s'],result['cpu_s'],flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mode',choices=('build','solve'))
    ap.add_argument('directory',type=Path)
    ap.add_argument('model',nargs='?',type=Path)
    ap.add_argument('--control',type=Path)
    args=ap.parse_args()
    if args.mode=='build':
        build(args.directory.resolve())
    else:
        solve(args.directory.resolve(),args.model,args.control)
