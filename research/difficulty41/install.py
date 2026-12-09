"""Offline FM41 dependency and installation preparation from FM40.

Run with the Python 3.12 host and a site-packages directory holding gmpy2.
The pgm checkout, accepted FM40 manifest under accepted/, and corresponding
unpacked old/fm40 tree share a parent. Creates venv/ and evidence/setup/.
No imports of engine or numerical dependencies, tests, plans or inference.
"""
import base64
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig
import time

BASE = 'b18d74d7f3ceea9bf87557e87b4a7a9196b2cf17'
MANIFEST40 = '4bd3b138e5c268cbbf37689788ec2a608d105b883322afe14c2f03a3ea6b50d4'
REPO = Path(__file__).resolve().parents[2]
TOP = REPO.parent
SETUP = TOP / 'evidence/setup'
PRIOR = TOP / 'old/fm40/setup'


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_text())


def write(name, obj):
    (SETUP / name).write_text(json.dumps(obj, sort_keys=True, indent=2) + '\n')


def files(root):
    return {str(f.relative_to(root)): sha(f) for f in sorted(root.rglob('*'))
            if f.is_file() and '__pycache__' not in f.parts}


def dependencies(site, source):
    """Bind host distributions to accepted RECORDs and gmpy2 to 18 individual hashes."""
    original = read(PRIOR / 'deps.json')['records']
    host = Path(sysconfig.get_path('purelib'))
    records, pruned, counts = {}, [], {}
    for dist in ('numpy', 'scipy', 'psutil', 'gmpy2'):
        donor = source if dist == 'gmpy2' else host
        for item in (dist, dist + '.libs', next(donor.glob(dist + '-*.dist-info')).name):
            p = donor / item
            if not p.exists():
                continue
            shutil.copytree(p, site / item, ignore=shutil.ignore_patterns('__pycache__'))
        record = next(site.glob(dist + '-*.dist-info/RECORD'))
        rel = str(record.relative_to(site))
        records[rel] = sha(record)
        if dist != 'gmpy2':
            assert records[rel] == original[rel], rel
        counts[dist] = 0
        for name, digest, size in csv.reader(record.read_text().splitlines()):
            if not digest or '..' in Path(name).parts:
                continue
            p = site / name
            if not p.exists() and dist == 'numpy' and 'tests' in Path(name).parts:
                pruned.append(name)
                continue
            h = sha(p)
            code = base64.urlsafe_b64encode(bytes.fromhex(h)).decode().rstrip('=')
            assert digest == 'sha256=' + code and p.stat().st_size == int(size), name
            counts[dist] += 1
            if dist == 'gmpy2':
                records[name] = h
    assert records == original
    assert counts == read(PRIOR / 'deps.json')['counts']
    write('dependency_files.json', files(site))
    write('deps.json', dict(records=records, counts=counts, host=str(host),
                            gmpy2_donor=str(source), omitted_host_numpy_test_files=pruned,
                            scope='All hashed in-site RECORD entries, except listed absent test fixtures'))
    print('Verified dependency files', counts, 'absent NumPy test assets', len(pruned))


def main(source):
    start = time.monotonic()
    assert sys.version_info[:2] == (3, 12) and __debug__
    SETUP.mkdir(parents=True, exist_ok=True)
    manifest = TOP / 'accepted/PGM_FM40_MANIFEST.json'
    assert sha(manifest) == MANIFEST40
    prefix = 'fm40/setup/'
    accepted = {k['path'][len(prefix):]: k['sha256'] for k in read(manifest)['members']
                if k['path'].startswith(prefix)}
    assert accepted == files(PRIOR)
    write('accepted_setup.json', dict(manifest40=MANIFEST40, inputs=accepted))
    subprocess.run(['git', 'diff', '--exit-code', BASE, '--', 'src', 'pyproject.toml'],
                   cwd=REPO, check=True)
    venv = TOP / 'venv'
    assert not venv.exists()
    py = venv / 'bin/python'  # preserve the spelling of the venv symlink
    site = venv / 'lib/python3.12/site-packages'
    env = read(PRIOR / 'env.json')
    cache = SETUP / 'native-cache'
    env['PGM_NATIVE_CACHE'] = str(cache)
    write('env.json', env)
    commands = []

    def call(*args):
        args = list(map(str, args))
        commands.append(args)
        print(*args, flush=True)
        return subprocess.check_output(args, env={**os.environ, **env}, cwd=TOP, text=True)

    original = read(PRIOR / 'identity.json')
    wheel = next(PRIOR.glob('*.whl'))
    assert sha(wheel) == original['wheel_sha256']
    shutil.copy2(wheel, SETUP)
    print(call(sys.executable, '-m', 'venv', '--without-pip', venv))
    dependencies(site, source)
    print(call(sys.executable, '-m', 'pip', '--python', py, 'install', '--no-compile',
               '--no-index', '--no-deps', SETUP / wheel.name))
    package = files(site / 'pgm')
    omitted = {'algorithms/structural/libcex_kernel.dylib', 'algorithms/structural/libstream_kernel.so',
               'algorithms/cbi/README.md'}
    tree = files(REPO / 'src/pgm')
    assert set(tree) - set(package) == omitted
    assert package == original['files'] == {k: v for k, v in tree.items() if k not in omitted}
    shutil.copytree(PRIOR / 'native-cache', cache)
    native = files(cache)
    assert native == original['native']
    builds = {}
    for method, basename, binary in (
        ('structural/cex', 'cex_kernel.cpp', 'libcex_kernel.dylib'),
        ('structural/stream', 'stream_kernel.cpp', 'libstream_kernel.so'),
        ('block/sampler', 'sampler_kernel.cpp', 'libsampler_kernel.so'),
        ('response/heatbath', 'heatbath_native.c', None)
    ):
        record = read(cache / (method + '_build.json'))
        folder = Path(method).parent
        assert record['source_sha256'] == sha(site / 'pgm/algorithms' / folder / basename)
        assert record['binary_sha256'] == sha(cache / folder / (binary or record['library']))
        flags = set(record.get('flags', record.get('compiler_flags')))
        assert {'-ffp-contract=off', '-fno-fast-math'} <= flags
        assert flags & {'-ffp-model=strict', '-frounding-math'}
        builds[method] = record
    write('build.json', builds)
    info = json.loads(call(py, '-I', '-B', '-c', """
import sys, importlib.metadata as md, platform, json
print(json.dumps(dict(python=sys.version, executable=sys.executable, paths=sys.path,
    prefix=sys.prefix, platform=platform.platform(), machine=platform.machine(),
    versions={k:md.version(k) for k in ('pgm-certified','numpy','scipy','psutil','gmpy2')})))
"""))
    assert info['executable'] == str(py) and info['prefix'] == str(venv)
    assert str(site) in info['paths'] and not any(p.startswith(str(REPO)) for p in info['paths'])
    previous = read(PRIOR / 'interpreter.json')
    assert previous['versions'] == info['versions']
    assert previous['python'] == info['python']
    assert sha(py) == original['python_sha256']
    assert builds == read(PRIOR / 'build.json')
    write('site_files.json', files(site))
    write('interpreter.json', info)
    write('commands.json', commands)
    identity = dict(base=BASE, python=str(py), python_sha256=sha(py), setup_python=sys.executable,
                    installed=str(site / 'pgm'), files=package, native=native,
                    wheel_sha256=sha(wheel), package_metadata=info['versions'],
                    dependencies=sha(SETUP / 'deps.json'),
                    site_manifest=sha(SETUP / 'site_files.json'),
                    dependency_manifest=sha(SETUP / 'dependency_files.json'),
                    build=sha(SETUP / 'build.json'),
                    env=sha(SETUP / 'env.json'), accepted=sha(SETUP / 'accepted_setup.json'),
                    pyproject_sha256=sha(REPO / 'pyproject.toml'), excluded_source_paths=sorted(omitted),
                    setup_s=time.monotonic() - start, compile_s=0,
                    provenance='Accepted FM40 wheel and strict native cache. Compiler paths retained as cache keys. No compilation or engine import during setup.')
    write('identity.json', identity)
    print('Installed', len(package), 'package files and', len(native), 'native cache files',
          info['versions'], 'seconds', identity['setup_s'])


if __name__ == '__main__':
    main(Path(sys.argv[1]).absolute())
