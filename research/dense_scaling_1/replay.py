"""Read-only DS1 archive verifier. Run from the imported Git history with

    python -I -B research/dense_scaling_1/replay.py /path/to/raw [--hash-only]

Check the published archive SHA-256 separately, before extraction. The local
trust roots here are the reviewed Git objects, freeze and manifest. The raw
archive is data. No recorded command, wheel, native library or solver is run.
A full pass regenerates bytes and rechecks every available receipt in a fresh
monitored process. Hash-only checks recorded audits and scores without rerunning
them. The final delivery requires all slots and the end-of-run identity.
Neither mode repeats inference, pytest, tamper cases or witness construction.
"""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import zipfile

if not (sys.flags.isolated and sys.dont_write_bytecode):
    raise SystemExit('Use python -I -B for replay')
MODULES = Path(__file__).resolve().parent
sys.path.insert(0, str(MODULES))
from design import (HERE, REPO, CPU, LIMITS, PINS, PARENT, controls, schedule, score,
                    fixtures, generate, historical, paths, keys, sha, tree, digest,
                    read, require, dense, success)
from campaign import targets

COMMIT = 'bee28dc8e226cccbd1d9ac6dfff0429e48539960'
FREEZE = '9634e1aceb084f5c85941aa29db4858b4ae30b8edcc9bda07cdf6cd65024c336'
MANIFEST = 'fd30872453d386da3c81eeb2a99a15fe366f5d74310098bda2b9fb48bf8dd363'
RESEARCH = 'research/dense_scaling_1/'
TAMPERS = {'c0': {'binding', 'duplicate_row', 'late_publication'},
           'c4': {'wrong_scope', 'gram_cost', 'support', 'confidence', 'reciprocal'}}


def emit(**report):
    print(json.dumps(report, sort_keys=True, allow_nan=False), flush=True)


def same(left, right, what):
    # Compare JSON values exactly. Keep booleans distinct from zero and one.
    require(json.dumps(left, sort_keys=True, allow_nan=False) ==
            json.dumps(right, sort_keys=True, allow_nan=False), what)


def git(*args):
    return subprocess.check_output(['git', '--no-replace-objects', '-C', REPO, *args],
                                   text=True).rstrip('\n')


def blobs(commit, folder):
    out = {}
    for entry in git('ls-tree', '-r', '-z', commit, '--', folder).rstrip('\0').split('\0'):
        meta, path = entry.split('\t', 1)
        mode, kind, oid = meta.split()
        require(kind == 'blob' and path.startswith(folder), path)
        out[path[len(folder):]] = oid
    return out


def blob_id(data):
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def check_code(pre):
    current = PINS['current'][0]
    require(pre['commit'] == COMMIT and
            git('rev-parse', COMMIT + '^{tree}', COMMIT + '^', current + '^').split() ==
            [pre['tree'], current, PARENT], 'freeze tree and ancestry')
    git('merge-base', '--is-ancestor', PINS['previous'][0], PARENT)
    git('merge-base', '--is-ancestor', COMMIT, 'HEAD')
    for ref in (COMMIT, 'HEAD'):
        changed = git('diff', '--no-ext-diff', '--no-renames', '--name-only', current, ref)
        require(all(p.startswith((RESEARCH, 'documentation/dense_scaling_1/'))
                    for p in changed.splitlines()), 'out-of-scope Git changes')
    frozen = blobs(COMMIT, RESEARCH)
    require(set(frozen) == set(pre['harness']), 'frozen file list')
    current_files = blobs('HEAD', RESEARCH)
    for name, oid in frozen.items():
        data = (HERE / name).read_bytes()
        require(oid == current_files.get(name) == blob_id(data) and
                digest(data) == pre['harness'][name], 'frozen source ' + name)
    require(dense.sources() == pre['sources'], 'upstream research sources')


def check_identity(root, identity):
    setup = root / 'setup'
    cache = identity['cache']
    require(tree(setup) == identity['setup'] and
            tree(root / 'cache') == cache == read(setup / 'loaders.json')['after'],
            'setup or prepared cache')
    require((setup / 'before').read_text().split() == [PINS['current'][0], 'refs/heads/main'],
            'initial main')
    require(identity['parent'] == PARENT and identity['libs'] and
            identity['threads'] == dict.fromkeys(dense.THREADS, '1') and
            CPU in identity['affinity'] and dense.CAP == 3 << 30, 'recorded environment')
    installs = identity['installs']
    old = Path(installs['current']['install']['executable']).parents[2]
    common = {}
    for arm, pin in PINS.items():
        loc, rec = setup / arm, installs[arm]
        install, rev = rec['install'], pin[0]
        require(git('rev-parse', rev, rev+'^{tree}', rev+':src', rev+':tests').split()
                == rec['ids'] == pin, arm + ' pinned objects')
        require(all(install[k] == installs['current']['install'][k]
                    for k in ('interpreter', 'deps')), arm + ' dependencies')
        prefix = old / ('env-' + arm)
        require(Path(install['executable']) == prefix / 'bin/python' and
                Path(install['origin']) == prefix / 'lib/python3.12/site-packages/pgm/__init__.py'
                and all(not Path(p).is_relative_to(old / 'pgm') for p in install['path']),
                arm + ' installation')
        wheel, = loc.glob('*.whl')
        require(sha(wheel) == rec['wheel_sha'], arm + ' wheel')
        src, files = blobs(rev, 'src/pgm/'), {}
        with zipfile.ZipFile(wheel) as z:
            for name in z.namelist():
                if name.startswith('pgm/') and not name.endswith('/'):
                    k, data = name[4:], z.read(name)
                    require(k not in files and blob_id(data) == src.get(k), arm + ' blob ' + k)
                    files[k] = digest(data)
        require(files == install['source'] and
                all(k in files for k in src if k.endswith(('.py', '.cpp', '.c', '.hpp'))),
                arm + ' installed sources')
        build, native = read(loc / 'build.json'), read(loc / 'native.json')
        require(native == build.get('joint_fields', {}), arm + ' native metadata')
        if arm == 'current':
            require(native['binary_sha256'] == cache['fields/' + native['library']] and
                    native['source_sha256'] == files['algorithms/fields/native.cpp'],
                    'field binary and source')
            common = {k: v for k, v in build.items() if k != 'joint_fields'}
        else:
            require(build == common and not native, 'shared kernels')
        for name, info in build.items():
            flags = info.get('flags', info.get('compiler_flags'))
            require(info['binary_sha256'] in cache.values() and
                    info['source_sha256'] in files.values() and
                    {'-ffp-contract=off', '-fno-fast-math'} <= set(flags) and
                    ('-ffp-model=strict' in flags or '-frounding-math' in flags),
                    arm + ' kernel ' + name)
    return old


def read_chain(root, quick):
    require(not (root / 'FAULT.json').exists(), 'campaign recorded a fault')
    require(sha(root / 'freeze.json') == FREEZE and sha(root / 'manifest.json') == MANIFEST,
            'published anchors')
    ident, pre, gate, freeze, draw, manifest = [
        read(root / (name + '.json'))
        for name in ('identity', 'preflight', 'validated', 'freeze', 'draw', 'manifest')]
    require(pre['identity'] == sha(root / 'identity.json') and
            pre['limits'] == LIMITS and pre['schedule'] == schedule() == manifest['schedule']
            and pre['controls'] == controls(), 'preflight')
    require(gate['preflight'] == sha(root / 'preflight.json') and
            gate['files'] == tree(root / 'controls'), 'control gate')
    same(freeze, dict(pre, at=freeze['at'], preflight=gate['preflight'],
                      gate=sha(root / 'validated.json')), 'freeze')
    require((root / 'salt-lock').read_text() == draw['freeze'] == FREEZE and
            manifest['draw'] == sha(root / 'draw.json') and manifest['keys'] == keys(draw['salt'])
            and manifest['files'] == tree(root / 'inputs'), 'draw or inputs')
    require(pre['fixtures'] == tree(root / 'fixtures') ==
            {k: digest(b) for k, b in fixtures().items()}, 'control inputs')
    check_code(pre)
    old = check_identity(root, ident['identity'])
    if not quick:
        require(historical() == ident['prior'], 'historical models and queries')
        data = generate(draw['salt'], ident['prior'] | pre['fixtures'])
        require({k: digest(b) for k, b in data.items()} == manifest['files'],
                'regenerated campaign bytes')
    return ident, pre, gate, freeze, draw, manifest, old


def commands(base, row, group, recorded):
    # Only the offline check command for the local trusted tree is executed.
    # The launch command and archived verifier command are comparison data.
    arm, kind, slot = row['arm'], row.get('kind', 'public'), row['slot']
    repo, root = (base / 'pgm', base / 'raw') if recorded else (REPO, base)
    scripts = repo / RESEARCH
    m, q = [root / ('fixtures' if group == 'controls' else 'inputs') / p for p in paths(row)]
    answer = root / group / slot / 'answer.json'
    args = [row['scope'], str(row['n'])]
    call = [base / ('env-' + arm) / 'bin/python', '-I', '-B']
    if kind == 'test':
        call += ['-m', 'pytest', '-q', '-p', 'no:cacheprovider', base / 'current/tests' / row['test']]
    elif kind == 'public':
        call += [repo / 'benchmarks/certified_fields/dense_call.py', m, q, repo]
    else:
        call += [scripts / 'probe.py', m, q, answer, *args]
        if kind == 'reconstruct':
            call += ['--reconstruct']
    check = [base / 'env-audit/bin/python' if recorded else sys.executable, '-I', '-B']
    if kind == 'reconstruct':
        check += [scripts / 'check_reconstruction.py', root, row['stem']]
    else:
        check += [scripts / 'publicaudit.py', m, q, answer, arm, root / 'setup' / arm / 'native.json', *args]
        if kind == 'private':
            check += ['--diagnostic']
        if recorded and slot in TAMPERS:
            check += ['--tamper']
    return list(map(str, call)), list(map(str, check))


def monitor_receipt(folder, stem, cmd, limit):
    run = read(folder / (stem + '.json'))
    require(run['cmd'] == cmd and run['cpu'] == CPU and run['watchdog_s'] == limit and
            run['enclosing_s'] >= run['wall_s'] > 0 and run['killed'] in (None, 'memory', 'deadline')
            and all(run[k] >= 0 for k in ('samples', 'peak_tree_rss_bytes', 'single_process_peak_bytes',
                                         'supervisor_cpu_s', 'user_s', 'system_s')),
            str(folder) + ' ' + stem + ' monitor')
    return run


def recheck(root, row, group, expected):
    _, cmd = commands(root, row, group, False)
    require('--tamper' not in cmd and Path(cmd[3]).name in ('publicaudit.py', 'check_reconstruction.py'),
            'offline command')
    cpu = min(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else None
    slot = row['slot']
    with tempfile.TemporaryDirectory(prefix='ds1-replay-') as tmp:
        d = Path(tmp)
        run = dense.supervise(cmd, d, cpu, 'audit', 180)
        emit(replay=slot, group=group, monitor=run)
        require(success(run, 180), slot + ' replay failed ' + (d / 'audit.err').read_text()[-1000:])
        actual = read(d / 'audit.out')
    if group != 'reconstruction':
        expected = dict(expected, tamper={})
    same(actual, expected, slot + ' offline audit changed')
    return run


def when(obj, key='at'):
    return datetime.fromisoformat(obj[key])


def isolation(folder, kind, run, old_folder, install):
    if kind == 'test':
        return
    if kind == 'public':
        p = folder / 'isolation.json'
        if not p.exists() and run['status'] != 0 and not (folder / 'answer.json').exists():
            return
        record = read(p)
    else:
        lines = (folder / 'call.out').read_text().splitlines()
        if not lines and run['status'] != 0 and not (folder / 'answer.json').exists():
            return
        record = json.loads(lines[0])
    same(record, dict(isolated=True, pgm=install['origin'], executable=install['executable'],
                      sys_path=install['path'], cwd=str(old_folder)), str(folder) + ' isolation')


def audit_binding(root, group, row, folder, audit):
    slot = row['slot']
    if group == 'reconstruction':
        require(audit['public_credit'] is False and audit['verified']['public_credit'] is False,
                slot + ' construction credit')
        mismatch = [(s, k) for s, matches in audit['matches'].items()
                    for k, ok in matches.items() if ok is not True]
        require(not mismatch, slot + ' reconstruction evidence mismatch ' + repr(mismatch))
        return
    m, q = [root / ('fixtures' if group == 'controls' else 'inputs') / p for p in paths(row)]
    required = dict(valid=True, arm=row['arm'], n=row['n'], scope=row['scope'],
                    requested=4 if row['scope'] == 'SINGLE' else 4 * row['n'],
                    diagnostic=row.get('kind') == 'private', query_sha256=sha(q),
                    model_sha256=sha(m), evidence_sha256=sha(Path(str(m) + '.evid')),
                    answer_sha256=sha(folder / 'answer.json'))
    same({k: audit[k] for k in required}, required, slot + ' receipt binding')
    require(set(audit['tamper']) == TAMPERS.get(slot, set()), slot + ' tamper inventory')


def control(folder, row, run, audit, mutations):
    kind, slot = row['kind'], row['slot']
    require(success(run, 19.5 if kind == 'public' else 20), slot + ' control exit')
    if kind == 'test':
        require(audit is None and '1 passed' in (folder / 'call.out').read_text(), slot + ' pytest')
        return
    require(audit and audit['verified'] and audit['complete']
            and audit['exact']['worlds'] == 4 ** row['n'], slot + ' exact')
    if kind == 'public':
        require(not audit['field'] and audit['route'] == 'structural', slot + ' precedence')
    else:
        trace = audit['trace_audit']
        require(audit['field_stats'] and trace['equal'] and not trace['differences'], slot + ' trace')
    mutations.update(audit['tamper'])


class Archive:
    def __init__(self, root, quick, identity, old):
        self.root, self.quick, self.old = root, quick, old
        self.installs = identity['installs']
        self.mutations = {}
        self.receipts = 0
        self.replays = []
        self.last_monotonic = 0

    def row(self, group, row, seal):
        slot, kind = row['slot'], row.get('kind', 'public')
        folder = self.root / group / slot
        start = read(folder / 'start.json')
        acquired = read(folder / 'acquired.json')
        call, check = commands(self.old, row, group, True)
        same(start['row'], row, slot + ' schedule')
        require(start['seal'] == seal and start['cmd'] == call, slot + ' start journal')
        run = monitor_receipt(folder, 'call', call, 20)
        require(start['monotonic'] >= self.last_monotonic, slot + ' overlapping launches')
        self.last_monotonic = start['monotonic'] + run['wall_s']
        require(when(start) <= when(run, 'ended') <= when(acquired), slot + ' acquisition order')
        answer = folder / 'answer.json'
        initial = {'start.json', 'call.json', 'call.out', 'call.err'}
        if answer.exists():
            initial.add('answer.json')
        if kind == 'public' and (folder / 'isolation.json').exists():
            initial.add('isolation.json')
        require({name: sha(folder / name) for name in initial} == acquired['files'],
                slot + ' acquisition seal')
        isolation(folder, kind, run, self.old / 'raw' / group / slot,
                  self.installs[row['arm']]['install'])
        names = initial | {'acquired.json'}
        audit = checked = None
        if answer.exists():
            names.update(('audit.json', 'audit.err', 'audit.out'))
            checked = monitor_receipt(folder, 'audit', check, 180)
            require(success(checked, 180), slot + ' original check exit')
            audit = read(folder / 'audit.out')
            audit_binding(self.root, group, row, folder, audit)
            self.receipts += 1
            if not self.quick:
                self.replays.append(recheck(self.root, row, group, audit))
        if group == 'controls':
            control(folder, row, run, audit, self.mutations)
        else:
            names.add('score.json')
            if group == 'primary':
                result = score(row, run, read(answer) if answer.exists() else None, checked, audit)
            else:
                result = dict(eligible=success(run, 19.5), public_credit=False)
            same(read(folder / 'score.json'), result, slot + ' score')
        require({p.name for p in folder.iterdir()} == names, slot + ' receipt inventory')
        return when(start), when(acquired), when(checked, 'ended') if checked else None

    def group(self, group, rows, seal, end=None):
        # The public pair is acquired first, then its two receipts are checked.
        # An open group in quick mode can have one incomplete batch at the end.
        folder = self.root / group
        width = 2 if group == 'primary' else 1
        if end is not None:
            require({p.name for p in folder.iterdir()} == {r['slot'] for r in rows},
                    group + ' slots')
            require(end['files'] == tree(folder), group + ' seal')
        else:
            require(self.quick, group + ' unsealed')
        anchor = sha(self.root / seal)
        previous = when(read(self.root / seal))
        done = 0
        for ix in range(0, len(rows), width):
            batch = rows[ix:ix+width]
            if end is None and not all((folder / r['slot'] / 'score.json').is_file() for r in batch):
                require(not any((folder / r['slot'] / 'score.json').exists()
                                for r in rows[ix+width:]), 'non-prefix scores')
                break
            times = [self.row(group, r, anchor) for r in batch]
            for start, acquired, _ in times:
                require(previous <= start, group + ' launch chronology')
                previous = acquired
            for _, _, checked in times:
                if checked is not None:
                    require(previous <= checked, group + ' audit chronology')
                    previous = checked
            done += len(batch)
        if end is not None:
            require(previous <= when(end), group + ' seal chronology')
        return done


def verify(root, quick):
    started = time.monotonic()
    require(root.is_dir() and not any(p.is_symlink() for p in root.rglob('*')), 'archive layout')
    ident, pre, gate, freeze, draw, manifest, old = read_chain(root, quick)
    dates = list(map(when, (ident, pre, gate, freeze, draw, manifest)))
    require(all(a < b for a, b in zip(dates, dates[1:])), 'pre-draw and manifest chronology')
    archive = Archive(root, quick, ident['identity'], old)
    archive.group('controls', controls(), 'preflight.json', gate)
    require(archive.mutations == gate['tamper'] and len(archive.mutations) == 8 and
            all(archive.mutations.values()), 'eight recorded rejections')
    sealed = root / 'sealed.json'
    plan = root / 'reconstruction_plan.json'
    analytical = root / 'analytical.json'
    end = read(sealed) if sealed.exists() else None
    if end is not None:
        require(end['manifest'] == MANIFEST, 'primary manifest')
    count = archive.group('primary', schedule(), 'manifest.json', end)
    reconstructed = 0
    if plan.exists():
        work = read(plan)
        require(end is not None and work['primary'] == sha(sealed) and
                when(end) <= when(work), 'reconstruction plan')
        same(work['targets'], targets(root / 'primary'), 'frozen reconstruction rule')
        require(len(work['targets']) <= 6, 'construction cap')
        close = read(analytical) if analytical.exists() else None
        if close is not None:
            require(close['plan'] == sha(plan), 'analytical seal')
        reconstructed = archive.group('reconstruction', work['targets'], plan.name, close)
    else:
        require(not analytical.exists() and not (root / 'reconstruction').exists(),
                'unplanned reconstruction')
    after = read(root / 'end_identity.json')
    same(after['identity'], ident['identity'], 'post-acquisition identity')
    require(after['clean'] and after['harness'] == COMMIT and
            after['main'] == (root / 'after').read_text().strip() and
            after['main'].split() == [PINS['current'][0], 'refs/heads/main'],
            'ending main and worktree')
    require(end is not None and count == 48 and analytical.exists() and
            reconstructed == 2 and when(read(analytical)) <= when(after),
            'final acquisition and reconstruction chronology')
    require(not any(k.split('.')[0] == 'pgm' for k in sys.modules), 'solver imported')
    runs = archive.replays
    seals = {p.name: sha(p) for p in (sealed, plan, analytical) if p.exists()}
    emit(mode='hash-only' if quick else 'full', verified=True,
         freeze_sha256=FREEZE, manifest_sha256=MANIFEST, seals=seals,
         primary_sealed=end is not None, primary_scored=count, reconstruction_scored=reconstructed,
         reconstruction_sealed=analytical.exists(), controls=8, recorded_tamper=8,
         archived_receipts=archive.receipts, offline_rechecks=len(runs), elapsed_s=time.monotonic()-started,
         offline_wall_s=sum(r['wall_s'] for r in runs),
         offline_cpu_s=sum(r['user_s'] + r['system_s'] for r in runs),
         offline_peak_bytes=max((max(r['peak_tree_rss_bytes'], r['single_process_peak_bytes'])
                                 for r in runs), default=None))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw', type=Path)
    parser.add_argument('--hash-only', action='store_true',
                        help='Skip byte regeneration and offline rechecks. Require the final seals.')
    args = parser.parse_args()
    verify(args.raw.resolve(), args.hash_only)
