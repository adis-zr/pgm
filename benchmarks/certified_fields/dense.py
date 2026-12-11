"""Freeze, launch, summarize or replay the bounded dense integration panel.

Run this supervisor with an installed venv's Python (psutil required).
The candidate and base children are cold isolated processes. Only the
separate checker and optional Linux standalone arm see research code.
"""
import argparse
import csv
import datetime
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import secrets
import subprocess
import sys
import time
import traceback

import psutil

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from dense_models import EXPOSED, SALT, inputs

CAP = 3 << 30
THREADS = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
           'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')
RANK = {'EXACT': 0, 'DETERMINISTIC': 1, 'PAC': 2}


def require(ok, what):
    if not ok:
        raise ValueError(what)


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record(path, data):
    with path.open('x') as f:
        json.dump(data, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')


def read(path):
    return json.loads(path.read_bytes())


def sources():
    return {str(p.relative_to(HERE.parents[1])): sha(p) for p in [
        *sorted(HERE.glob('dense*.py')),
        HERE.parents[1] / 'research/fm44/replay.py',
        HERE.parents[1] / 'research/fm45/verifygap.py']}


def install(python, cwd):
    probe = """
import importlib.util, importlib.metadata, json, pgm, sys
from pathlib import Path
if importlib.util.find_spec('research') is not None:
    raise RuntimeError('research package reachable')
print(json.dumps(dict(executable=sys.executable, origin=str(Path(pgm.__file__).resolve()),
    version=pgm.__version__, interpreter=sys.version, path=sys.path,
    deps={n: importlib.metadata.version(n) for n in ['numpy','scipy','psutil','gmpy2']})))
"""
    data = json.loads(subprocess.check_output([python, '-I', '-B', '-c', probe], cwd=cwd))
    package = Path(data['origin']).parent
    require(not package.is_relative_to(HERE.parents[1]), 'installed wheel required')
    data['source'] = {str(p.relative_to(package)): sha(p) for p in sorted(package.rglob('*'))
                      if p.is_file() and '__pycache__' not in p.parts}
    return data


def native():
    default = Path(os.getenv('XDG_CACHE_HOME', Path.home()/'.cache')) / 'pgm/native_cache'
    cache = Path(os.getenv('PGM_NATIVE_CACHE', default))
    require(cache.is_absolute(), 'native cache must be absolute')
    libs = {str(p): sha(p) for p in sorted(cache.rglob('*')) if p.suffix in ('.dylib', '.so')}
    require(libs, 'build the two wheels and native kernels before freezing')
    return dict(cache=str(cache), libraries=libs, cc=os.getenv('CC'), cxx=os.getenv('CXX'))


def write_inputs(out, files):
    hashes = {}
    for name, raw in files.items():
        path = out / 'inputs' / name
        with path.open('xb') as f:
            f.write(raw)
        hashes[name] = sha(path)
    return hashes


def freeze(args):
    out, repo = args.out, args.repo.resolve()
    require(repo == HERE.parents[1] and not out.is_relative_to(repo), 'use an external output directory')
    if args.lab:
        require(sys.platform == 'linux' and platform.machine() == 'x86_64' and
                sys.version_info[:2] == (3, 12), 'standalone requires Linux x86-64 CPython 3.12')
    if args.salt:
        require(re.fullmatch('[0-9a-f]{32}', args.salt) and args.salt != SALT, 'post-freeze replication salt')
    out.mkdir(parents=True)
    (out / 'inputs').mkdir()
    exposures = write_inputs(out, inputs())
    installs = {arm: install(getattr(args, arm).absolute(), out) for arm in ('base', 'candidate')}
    arms = ['base', 'candidate'] + (['standalone'] if args.lab else [])
    cpus = {}
    if args.cpus:
        cpus = dict(zip(arms, map(int, args.cpus.split(',')), strict=True))
        require(set(cpus.values()) <= os.sched_getaffinity(0), 'requested CPUs unavailable')
    exposed = [f'{name}-{scope}' for name in EXPOSED for scope in ('site', 'all')]
    confirmation = [f'N{b}s{s}-all' for b in (1, 2) for s in (75, 80)]
    settings = dict(
        frozen=utc(), repo=str(repo), head=subprocess.check_output(
            ['git', '-C', repo, 'rev-parse', 'HEAD'], text=True).strip(),
        identity=read(args.identity), identity_sha256=sha(args.identity),
        platform=platform.platform(), python=sys.version, installs=installs, native=native(),
        lab=str(args.lab.resolve()) if args.lab else None,
        lab_manifest=sha(args.lab / 'MANIFEST.sha256') if args.lab else None,
        harness=sources(), exposed=exposures, replication=bool(args.salt),
        fresh_protocol='two paired 64-site draws at 75 and 80 from one post-freeze 128-bit OS salt',
        cpus=cpus,
        arms=arms, launch='one serial lane per arm, independent arms may overlap on different CPUs',
        order={arm: exposed + ([] if arm == 'standalone' else confirmation) for arm in arms},
        request=dict(policy='automatic', mode='auto', epsilon='1/200', delta='1/1000000',
                     seed=1, memory_bytes=CAP, internal_s=19.5, cold_s=19.5, outer_s=20,
                     scopes=dict(site=[[57, a] for a in range(4)], all=None)),
        score='one cold attempt per cell, complete public inventory within limits, independent '
              'signed-field audit for integrated credit, separate standalone verifier. Compare '
              'times only on matched successes. Flag both >1.25x and >0.1s. No retry.')
    record(out / 'freeze.json', settings)
    salt = args.salt or secrets.token_hex(16)
    record(out / 'draw.json', dict(freeze_sha256=sha(out / 'freeze.json'), salt=salt, at=utc()))
    fresh = write_inputs(out, inputs(salt))
    require(len({v for k, v in (exposures | fresh).items() if k.endswith('.uai')}) == 10,
            'model draw collision')
    record(out / 'manifest.json', dict(draw_sha256=sha(out / 'draw.json'), files=exposures | fresh))
    print('frozen', sha(out / 'manifest.json'), flush=True)


def validate(out, regenerate=False):
    cfg, draw, manifest = [read(out / f'{name}.json') for name in ('freeze', 'draw', 'manifest')]
    require(draw['freeze_sha256'] == sha(out / 'freeze.json') and
            manifest['draw_sha256'] == sha(out / 'draw.json'), 'freeze chain')
    require(cfg['harness'] == sources(), 'harness changed after freeze')
    for name, value in manifest['files'].items():
        require(sha(out / 'inputs' / name) == value, 'input identity: ' + name)
    if regenerate:
        rebuilt = inputs() | inputs(draw['salt'])
        require(set(rebuilt) == set(manifest['files']), 'input inventory')
        for name, data in rebuilt.items():
            require(data == (out / 'inputs' / name).read_bytes(), 'regeneration: ' + name)
    return cfg


def environment():
    env = dict(os.environ)
    for k in ('PYTHONPATH', 'PYTHONHOME', 'GBIDI_OWNER_DIR', 'FIELD_PGM_REPO'):
        env.pop(k, None)
    env.update(PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1', **dict.fromkeys(THREADS, '1'))
    return env


def supervise(cmd, folder, cpu, name, timeout):
    """Sample aggregate physical RSS, including detached worker groups."""
    def configure():
        if cpu is not None:
            os.sched_setaffinity(0, {cpu})

    peak = 0
    known = set()
    killed = None
    samples = 0
    with (folder / (name+'.out')).open('xb') as stdout, (folder / (name+'.err')).open('xb') as stderr:
        start = time.monotonic()
        child = subprocess.Popen(cmd, env=environment(), cwd=folder, start_new_session=True,
                                 stdout=stdout, stderr=stderr, preexec_fn=configure if cpu is not None else None)
        root = psutil.Process(child.pid)
        while True:
            pid, status, usage = os.wait4(child.pid, os.WNOHANG)
            if pid:
                break
            try:
                known.update(root.children(recursive=True))
                rss = root.memory_info().rss
                for p in known:
                    try:
                        rss += p.memory_info().rss
                    except psutil.NoSuchProcess:
                        pass
                samples += 1
                peak = max(peak, rss)
            except psutil.NoSuchProcess:
                pass
            left = timeout-(time.monotonic()-start)
            if left <= 0 or peak > CAP:
                killed = 'deadline' if left <= 0 else 'memory'
                for p in [*known, root]:
                    try:
                        p.kill()
                    except psutil.NoSuchProcess:
                        pass
                _, status, usage = os.wait4(child.pid, 0)
                break
            time.sleep(min(.008, left))
        child.returncode = os.waitstatus_to_exitcode(status)
        wall = time.monotonic()-start
    residual = []
    for p in known:
        try:
            if p.is_running() and p.status() != psutil.STATUS_ZOMBIE:
                residual.append(p.pid)
                p.kill()
        except psutil.NoSuchProcess:
            pass
    return dict(wall_s=wall, status=child.returncode, killed=killed, cpu=cpu, residual=residual,
                user_s=usage.ru_utime, system_s=usage.ru_stime, peak_tree_rss_bytes=peak,
                single_process_peak_bytes=usage.ru_maxrss*(1 if sys.platform == 'darwin' else 1024),
                samples=samples, cmd=list(map(str, cmd)))


def success(run, limit):
    return (run['status'] == 0 and run['wall_s'] <= limit and not run['killed']
            and not run['residual'] and run['peak_tree_rss_bytes'] <= CAP
            and run['single_process_peak_bytes'] <= CAP)


def public(rec, cfg, model, query, folder, cpu):
    arm = rec['arm']
    python = cfg['installs'][arm]['executable']
    cmd = [python, '-I', '-B', HERE / 'dense_call.py', model, query, cfg['repo']]
    run = rec['run'] = supervise(cmd, folder, cpu, 'call', 20)
    rec.update(wall_s=run['wall_s'], peak_bytes=run['peak_tree_rss_bytes'],
               cpu_s=run['user_s'] + run['system_s'], reason=run['killed'] or 'process_exit')
    path = folder / 'answer.json'
    if not path.exists():
        return
    answer = read(path)
    rec.update(answer_sha256=sha(path), outcome=answer['outcome'], guarantee=answer['guarantee'],
               backend=answer['backend'], attempt_outcomes=[a['outcome'] for a in answer['attempts']],
               engine_s=answer['wall_s'], reason=answer.get('error') or answer['outcome'])
    raw = {(r['variable'], r['state']): r for r in answer['answers'] if r['guarantee'] in RANK}
    rec['published'] = len(raw)
    field = next(((a.get('mechanism') or {}).get('joint_field') for a in answer['attempts']
                  if (a.get('mechanism') or {}).get('joint_field')), None)
    if field:
        rec.update(work(field))
    if field and answer['outcome'] == 'COMPLETE':
        check = rec['check'] = supervise(
            [python, '-I', '-B', HERE / 'dense_audit.py', model, query, path], folder, cpu, 'audit', 180)
        rec['check_s'] = check['wall_s']
        rec['verified'] = success(check, 180) and read(folder / 'audit.out')['status'] == 'VERIFIED'
    if not success(run, 19.5) or not answer['hard_deadline_respected']:
        rec['reason'] = run['killed'] or 'process, memory, cleanup or cold deadline'
        return
    require(read(folder / 'isolation.json')['pgm'] == cfg['installs'][arm]['origin'], 'install changed')
    require(answer['binding'] == dict(model_sha256=sha(model), evidence_sha256=sha(Path(str(model)+'.evid')))
            and answer['policy'] == 'automatic' and answer['mode'] == 'auto'
            and Fraction(answer['epsilon']) == Fraction(1, 200) and Fraction(answer['delta']) == Fraction(1, 10**6)
            and answer['requested_budget_s'] == 19.5 and answer['memory_mib'] == 3072, 'source or request drift')
    sites = read(query)['sites']
    expected = {(v, a) for v in (range(64) if sites == 'all' else sites) for a in range(4)}
    require(len(raw) == answer['published'] and raw.keys() <= expected, 'publication inventory')
    for row in raw.values():
        lo, pt, hi = (Fraction(row[x]) for x in ('lo', 'point', 'hi'))
        require(0 <= lo <= pt <= hi <= 1 and max(hi-pt, pt-lo) <= Fraction(1, 200), 'bad endpoints')
    if arm == 'candidate' and answer['outcome'] == 'COMPLETE' and not rec.get('verified'):
        rec['reason'] = 'independent field audit failed or missing'
        return
    rec['coordinates'] = {f'{v}.{s}': row['guarantee'] for (v, s), row in raw.items()}
    if answer['outcome'] == 'COMPLETE' and raw.keys() == expected and answer['positive_mass_witness'] is True:
        rec.update(passed=True, reason=None)


def work(field):
    return {key: field.get(key) for key in ('observations', 'stride', 'burn', 'random_uint64_consumed',
                                            'margin_m', 'radius_ticks', 'ell')}


def standalone(rec, cfg, model, query, folder, cpu):
    archived = folder / 'lab'
    cmd = [sys.executable, '-B', Path(cfg['lab'])/'cold_request.py', model, query,
           archived, '--cpu', str(cpu)]
    rec['cmd'] = list(map(str, cmd))
    with (folder/'wrapper.log').open('xb') as log:
        subprocess.run(cmd, cwd=folder, env=environment(), stdout=log, stderr=subprocess.STDOUT,
                       timeout=240, check=True)
    saved = read(archived/'receipt.json')
    run = saved['run']
    rec.update(wall_s=run['wall_s'], peak_bytes=run['peak_rss_kib']*1024,
               cpu_s=run['user_s'] + run['system_s'], outcome=saved['outcome'],
               reason=saved.get('reason'), check_s=saved.get('replay', {}).get('wall_s'),
               verified=saved.get('replay', {}).get('status') == 0, backend='standalone')
    if (archived/'answer.json').exists():
        rec.update(work(read(archived/'answer.json')), answer_sha256=sha(archived/'answer.json'))
    if saved['outcome'] == 'CERTIFIED':
        sites = read(query)['sites']
        coord = {f'{v}.{s}': 'PAC' for v in (range(64) if sites == 'all' else sites) for s in range(4)}
        rec.update(passed=True, coordinates=coord, published=len(coord), guarantee='PAC')


def paths(out, cell):
    model, scope = cell.split('-')
    return out/'inputs'/(model + '.uai'), out/'inputs'/(scope + '.json')


def run(args):
    out = args.out
    cfg = validate(out)
    for arm in (args.arms.split(',') if args.arms else cfg['arms']):
        require(arm in cfg['arms'], 'unknown arm')
        cpu = args.cpu if args.cpu is not None else cfg['cpus'].get(arm)
        if hasattr(os, 'sched_getaffinity'):
            eligible = os.sched_getaffinity(0)
            cpu = min(eligible) if cpu is None else cpu
            require(cpu in eligible, 'CPU unavailable')
        else:
            require(cpu is None, 'no CPU affinity support')
        require(cfg['cpus'].get(arm, cpu) == cpu, 'wrong CPU for frozen lane')
        if arm == 'standalone':
            require(sha(Path(cfg['lab'])/'MANIFEST.sha256') == cfg['lab_manifest'], 'archive identity')
        else:
            require(cfg['installs'][arm] == install(cfg['installs'][arm]['executable'], out), 'install drift')
            require(cfg['native'] == native(), 'native build drift')
        for cell in cfg['order'][arm]:
            folder = out / arm / cell
            receipt = folder / 'score.json'
            if receipt.exists():
                continue  # interrupted lane, never replace a recorded refusal
            require(not folder.exists(), 'partial launch already exists: ' + str(folder))
            folder.mkdir(parents=True)
            model, query = paths(out, cell)
            rec = dict(arm=arm, cell=cell, invocation=sys.argv, selected_cpu=cpu,
                       identity_sha256=cfg['identity_sha256'], panel='exposed' if cell[0] != 'N' else 'confirmation',
                       manifest_sha256=sha(out/'manifest.json'), began=utc(), passed=False, coordinates={})
            try:
                (standalone if arm == 'standalone' else public)(rec, cfg, model, query, folder, cpu)
            except Exception:
                rec.update(reason='supervision or validation failure', traceback=traceback.format_exc())
            if 'wall_s' in rec:
                rec['with_check_s'] = rec['wall_s'] + (rec.get('check_s') or 0)
            rec['ended'] = utc()
            record(receipt, rec)
            print(arm, cell, rec['passed'], rec.get('reason'), rec.get('wall_s'), flush=True)


def compare(ref, cand):
    before, after = ref['coordinates'], cand['coordinates']
    both = ref['passed'] and cand['passed']
    ratio = cand['wall_s']/ref['wall_s'] if both else None
    return dict(cell=ref['cell'], reference=ref['arm'], matched=both,
                completion_lost=ref['passed'] and not cand['passed'],
                completion_gained=cand['passed'] and not ref['passed'],
                coordinate_losses=sorted(before.keys()-after.keys()),
                coordinate_gains=sorted(after.keys()-before.keys()),
                weaker=sorted(k for k in before.keys() & after.keys() if RANK[after[k]] > RANK[before[k]]),
                wall_ratio=ratio, flagged=bool(both and ratio > 1.25 and cand['wall_s']-ref['wall_s'] > .1))


def scores(out, cfg):
    result = {}
    for arm, cells in cfg['order'].items():
        for cell in cells:
            folder = out/arm/cell
            path = folder/'score.json'
            rec = read(path)
            require((rec['arm'], rec['cell']) == (arm, cell)
                    and rec['manifest_sha256'] == sha(out/'manifest.json'), 'wrong receipt')
            if 'answer_sha256' in rec:
                answer = (folder/'lab' if arm == 'standalone' else folder)/'answer.json'
                require(sha(answer) == rec['answer_sha256'], 'answer changed')
            result[arm, cell] = rec | dict(receipt_sha256=sha(path))
    return result


def summarize(out, cfg):
    rows = scores(out, cfg)
    pairs = [compare(rec, rows['candidate', cell]) for (arm, cell), rec in rows.items() if arm != 'candidate']
    groups = {}
    for arm in cfg['arms']:
        for panel in ('exposed', 'confirmation'):
            for scope in ('site', 'all'):
                data = [r for r in rows.values() if r['arm'] == arm and r['panel'] == panel
                        and r['cell'].endswith('-'+scope)]
                if data:
                    groups[f'{arm}/{panel}/{scope}'] = dict(
                        passed=sum(r['passed'] for r in data), n=len(data),
                        scored_coordinates=sum(len(r['coordinates']) for r in data),
                        wall_s=sum(r.get('wall_s', 0) for r in data),
                        max_tree_bytes=max(r.get('peak_bytes', 0) for r in data))
    good = all(r['passed'] for r in rows.values() if r['arm'] == 'candidate')
    return dict(candidate_pass=good, replication=cfg['replication'], groups=groups,
                flagged=[[p['cell'], p['reference']] for p in pairs if p['flagged']],
                pairs=pairs, receipts={f'{a}/{c}': r['receipt_sha256'] for (a, c), r in rows.items()}), rows


def report(args):
    out = args.out
    summary, rows = summarize(out, validate(out))
    fields = ('panel cell arm passed reason outcome guarantee backend published wall_s engine_s cpu_s '
              'peak_bytes check_s with_check_s verified margin_m burn observations stride random_uint64_consumed '
              'ell radius_ticks answer_sha256 receipt_sha256').split()
    with (out/'scores.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        w.writeheader()
        for _, r in sorted(rows.items(), key=lambda item: item[0][::-1]):
            w.writerow(r)
    path = out/'summary.json'
    if path.exists():
        require(read(path) == summary, 'summary mismatch')
    else:
        record(path, summary)
    print(json.dumps({k: v for k, v in summary.items() if k not in ('pairs', 'receipts')}, indent=2))
    if args.require_pass and not summary['candidate_pass']:
        raise SystemExit(1)


def replay(args):
    """Rebuild inputs and verify retained successes without running inference."""
    out = args.out
    cfg = validate(out, regenerate=True)
    summary, rows = summarize(out, cfg)
    require(read(out/'summary.json') == summary, 'summary mismatch')
    checked = 0
    for (arm, cell), rec in rows.items():
        if not rec.get('verified'):
            continue
        model, query = paths(out, cell)
        folder = out/arm/cell
        if arm == 'standalone':
            lab = args.lab or Path(cfg['lab'])
            require(sha(lab/'MANIFEST.sha256') == cfg['lab_manifest'], 'archive manifest')
            cmd = [sys.executable, '-I', '-B', lab/'verify.py', model, query, folder/'lab/answer.json']
        else:
            cmd = [sys.executable, '-I', '-B', HERE/'dense_audit.py', model, query, folder/'answer.json']
        check = json.loads(subprocess.check_output(cmd, env=environment(), timeout=180))
        require(check['status'] == 'VERIFIED', 'offline audit')
        checked += 1
        print('verified', arm, cell, flush=True)
    print(json.dumps(dict(scores=len(rows), independent=checked, candidate_pass=summary['candidate_pass'])))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    cmd = p.add_subparsers(dest='action', required=True)
    for action in (freeze, run, report, replay):
        sub = cmd.add_parser(action.__name__)
        sub.set_defaults(fn=action)
        sub.add_argument('--out', type=Path, required=True)
        if action in (freeze, replay):
            sub.add_argument('--lab', type=Path, help='accepted extracted field_lab directory')
        if action == freeze:
            for key in ('base', 'candidate', 'repo', 'identity'):
                sub.add_argument('--'+key, type=Path, required=True)
            sub.add_argument('--cpus', help='optional pinned Linux CPUs for base,candidate[,standalone]')
            sub.add_argument('--salt', help='only for exposed replication of an existing draw')
        elif action == run:
            sub.add_argument('--arms', help='comma-separated lanes, defaults to all frozen lanes')
            sub.add_argument('--cpu', type=int, help='Linux pin for these lanes')
        elif action == report:
            sub.add_argument('--require-pass', action='store_true')
    args = p.parse_args()
    args.out = args.out.resolve()
    args.fn(args)


if __name__ == '__main__':
    main()
