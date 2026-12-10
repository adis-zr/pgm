"""Post-freeze comparison only. No inference outcomes or scored timings.

From the repo root run
    timeout 150s python research/fm44/same_path.py ../evidence ../same_path
Use a new output directory. Requires Linux, Python, g++ and FM44 dependencies.
Recreates the four named ALL, repetition-zero streams in a private instrumented
kernel. The accepted DGP10 checkers consume only the conditional observations.
Their raw occupation intersection, scheduling and publishing are excluded.
"""
import ctypes as ct
from fractions import Fraction as F
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import tempfile
import time

start = time.monotonic()
signal.alarm(148)
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'src'))
import numpy as np
from pgm.algorithms.response import response_certificate as rc
from geometry import read, compile_tables, require
from replay import replay
from solve import PLAN, score

FREEZE = 'ed8d7f8722e64db8ecffb9014baa5a7237f8b177'
Q = 1 << 32
CENTER = Q // 4
# A floor r=floor(Q*yhat) gives y in [(r-1)/Q,(r+2)/Q] after clamping,
# since the admitted FM44 binary64 absolute error is below one Q32 tick.
# Hence |r-C|+2 ticks suffice on either side. Square in integer arithmetic,
# sum in two limbs. M<=2^26 implies the accumulator is below 2^90.
EXTRA = """
                const u64 r32=u64(Q*y), c32=u64(1)<<30;
                const u64 diff=min((r32>c32 ? r32-c32 : c32-r32)+2,3*c32);
                const u64 prior=s[13];
                s[13]+=diff*diff;
                if(s[13]<prior) ++s[14];"""


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def instrument(tmp):
    source = (HERE/'kernel.cpp').read_text()
    hook = 'u64 *s=&sum[S*a]; s[0]+=u64(Q*y);'
    require(source.count(hook) == source.count('S=1+2*H') == 1, 'kernel change')
    src = tmp/'instrument.cpp'
    src.write_text(source.replace('S=1+2*H', 'S=3+2*H').replace(hook, hook+EXTRA))
    cmd = 'g++ -std=c++17 -O3 -fno-fast-math -ffp-contract=off -fPIC -shared -o instrument.so instrument.cpp'.split()
    subprocess.run(cmd, cwd=tmp, timeout=20, check=True)
    lib = ct.CDLL(str(tmp/'instrument.so'))
    I, V = ct.c_int, ct.c_void_p
    lib.create.argtypes = [I]+[V]*10+[I, ct.c_uint64, I]
    lib.create.restype = V
    lib.run.argtypes, lib.run.restype = [V, I, I], I
    lib.snapshot.argtypes, lib.snapshot.restype = [V, V, V], None
    lib.destroy.argtypes, lib.destroy.restype = [V], None
    return lib, dict(command=cmd, source_sha256=digest(src), binary_sha256=digest(tmp/'instrument.so'),
                     compiler=subprocess.check_output(['g++','--version'], text=True).splitlines()[0])


def observe(lib, model, d):
    k, free, factors, _ = read(model)
    groups = [(i,) for i in free]
    require(k == [4]*64 and free == list(range(64)) and d['groups'] == [list(g) for g in groups], 'geometry')
    arrays, labels, B = compile_tables(k, groups, factors, free)
    require(B == d['B'] and d['labels'] == [list(s) for s in labels], 'tables')
    arrays.append(np.array(PLAN, np.int32))
    h = lib.create(64, *(a.ctypes.data for a in arrays), len(PLAN), d['request']['seed'], 0)
    require(h, 'creation')
    counts = np.zeros(64, np.int32)
    sums = np.zeros((256, 15), np.uint64)
    try:
        for key, record in [('burn', 0), ('steps', 1)]:
            require(0 < d[key] < 2**31 and lib.run(h, d[key], record)==0, 'transition')
        lib.snapshot(h, counts.ctypes.data, sums.ctypes.data)
    finally:
        lib.destroy(h)
    require(counts.tolist() == d['counts'] and sums[:, :13].tolist() == d['sums'], 'stream mismatch')
    square = [lo + (hi<<64) for lo, hi in sums[:, 13:].tolist()]
    out = []
    for site, n in enumerate(d['counts']):
        indices = range(4*site, 4*site+4)
        out.append(dict(site=site, k=4, count=n, j=PLAN.index(n)+1, center=CENTER,
                        first_lo=[max(0, d['sums'][i][0]-n) for i in indices],
                        first_hi=[min(n*Q, d['sums'][i][0]+2*n) for i in indices],
                        second_hi=[square[i] for i in indices]))
    return out


def compare(lib, root, dest, case):
    t = time.monotonic()
    name = case+'-A-0-new'
    log, raw = (root/k/(name+'.json') for k in ['logs', 'raw'])
    gram, model = root/'gram'/(name+'.npz'), root/'inputs'/(case+'.uai')
    receipt, d = json.loads(log.read_bytes()), json.loads(raw.read_bytes())
    check = replay(model, raw, gram)
    req = d['request']
    require(receipt['id'] == name and receipt['complete'] and check['status']=='PASS', 'record')
    require(all(receipt[k+'_sha256'] == digest(p) for k, p in
                [('raw',raw), ('model',model), ('gram',gram), ('evidence',Path(str(model)+'.evid'))]), 'identity')
    require(all(receipt[k] == req[k] for k in ['delta','epsilon','seed']) and req['variables']=='all', 'request')
    snaps = observe(lib, model, d)
    delta = F(req['delta'])
    eta = rc.eta_lower(F(d['g']), 64)
    require(eta == F(d['eta']), 'local gap')
    fm = score(d['counts'], d['sums'], d['labels'], F(d['penalty']),
               int(F(req['epsilon'])*d['scale']), d['shifts'])
    require(fm['worst_radius'] == d['worst_radius'] and fm['half_width'] == d['half_width'], 'FM44 width')
    # Original family shares and summable weights. The grid is explicitly
    # replaced by FM44's counts. j is the one-based index on that grid.
    old = rc.response_intervals(snaps, eta, delta, 64, 256)
    require(old['n_groups'] == old['n_certified'] and not old['unavailable'], 'original check')
    groups = old['groups']
    variants = {'summable_eighth': groups}
    for key, divisor in [('uniform_eighth', 8), ('uniform_quarter', 4)]:
        results = []
        for g in groups:
            share = delta / (divisor*len(PLAN))
            c = rc.certify_group(g['M'], eta, g['y_max'], g['B'], share/64, share/256)
            require(c['available'], 'uniform check')
            c.update(j=g['j'], n_sites=g['n_sites'], R=str(c['R']))
            results.append(c)
        variants[key] = results
    radii = {}
    for policy, certificates in variants.items():
        R = max(F(g['R']) for g in certificates)
        # Check clipping does not alter widths. Q32 rounding adds at most
        # 1.5 ticks per half-width, the same in all four groups here.
        for snap in snaps:
            for lo, hi in zip(snap['first_lo'], snap['first_hi']):
                require(R < F(lo, Q*snap['count']) and F(hi, Q*snap['count']) < 1-R
                        and hi-lo == 3*snap['count'], 'unexpected clipping')
        radius = R+F(3, 2*Q)
        radii[policy] = dict(statistical_R=float(R), max_half_width=float(radius),
                             ratio_to_fm44=float(radius)/d['half_width'])
    stats = dict(case=case, trial=name, seed=req['seed'], delta=req['delta'], epsilon=req['epsilon'],
                 steps=d['steps'], burn=d['burn'], g=d['g'], eta=d['eta'],
                 M=sorted(set(d['counts'])), j=sorted(set(s['j'] for s in snaps)),
                 fm44_radius=d['worst_radius'], fm44_half=d['half_width'], dgp10=radii,
                 identical_local_counts=len(snaps), identical_sum_entries=13*256,
                 checks=check, log_sha256=digest(log), elapsed_s=time.monotonic()-t)
    (dest/(case+'.json')).write_text(json.dumps(dict(stats=stats, snapshots=snaps, certificates=variants),
                                                default=str, indent=1)+'\n')
    print(case, 'FM44', d['half_width'], {k:x['max_half_width'] for k,x in radii.items()}, flush=True)
    return stats


def main(root, dest):
    require((root/'freeze').read_text().strip() == FREEZE, 'freeze')
    files = [HERE/f for f in ('geometry.py', 'kernel.cpp', 'solve.py', 'replay.py')]
    files += [Path(m.__file__) for m in [rc, rc.CT]]
    sources = {p.name:digest(p) for p in files}
    require(sources['kernel.cpp']=='e48b8a0f2c3519e3a15685496adf7b4db001033b15426d05bd46b17a7dad573b'
            and sources['response_certificate.py']=='c7ce6432c2eb877cd5df0fc7675c2e1b56eb67bfe7b1263bf01196c274f2e4bb',
            'kernel or accepted checker changed')
    dest.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        lib, build = instrument(Path(tmp))
        cases = [compare(lib, root, dest, case) for case in ('C64','E64','FC64','FE64')]
    summary = dict(scope='Post-freeze same-stream radius diagnostic, no new scoring or publication',
                   freeze=FREEZE, source_sha256=sources, script_sha256=digest(Path(__file__)), build=build,
                   plan=PLAN, cases=cases, affinity=sorted(os.sched_getaffinity(0)),
                   elapsed_s=time.monotonic()-start, cpu_s=time.process_time(),
                   peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (dest/'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    print('PASS', summary['elapsed_s'], 'seconds')


if __name__ == '__main__':
    main(*(Path(p) for p in sys.argv[1:]))
