"""Use the FM41 exact GMP reference independently of the FM44 kernel.

From the checkout root, build once, then run each input under a process owner.

    python research/fm44/large_truth.py build /tmp/fm41
    timeout 240 python research/fm44/large_truth.py solve /tmp/fm41 INPUT.uai

The default build uses the original source files. To check 50 through 56 variables,
use 'build /tmp/fm41wide --extended'. Only the two capacity guards change, in
private copies. The Gray code, bin grouping, arithmetic and checks are unchanged.
Both sizes use 32-bit state masks, with at most 28 bits used. FM41 requires
positive integral binary factors on two equal sides and empty evidence.
"""
import argparse
from fractions import Fraction
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
from time import monotonic, process_time

ORIGINAL = Path(__file__).resolve().parents[1] / 'difficulty41'
PINS = {'truth.py': 'c519b4a5c6869e369271a5a9b5eacc5447d27bd1cd6b865ffe71e4e067345b62',
        'truth.cpp': 'b0a96fec2b866ee563a0f3b3c95a83ee714a33260a10f63c38df5e92c286650a'}
GUARDS = {'truth.py': (b'2 <= n <= 48', b'2 <= n <= 56'),
          'truth.cpp': (b'm >= 1 && m <= 24', b'm >= 1 && m <= 28')}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def sources(directory, extended, write=False):
    active = directory if extended else ORIGINAL
    for name, pin in PINS.items():
        payload = (ORIGINAL / name).read_bytes()
        if sha256(payload).hexdigest() != pin:
            raise ValueError('FM41 source identity changed')
        if extended:
            old, new = GUARDS[name]
            if payload.count(old) != 1:
                raise ValueError('unexpected capacity guard')
            payload = payload.replace(old, new)
            if write:
                (active / name).write_bytes(payload)
            if (active / name).read_bytes() != payload:
                raise ValueError('modified expanded reference source')
    return active


def build(directory, extended):
    start = monotonic()
    directory.mkdir(exist_ok=True, parents=True)
    active = sources(directory, extended, True)
    lib = directory / 'truth41.so'
    cmd = ['g++', '-O3', '-std=c++17', '-fPIC', '-shared', str(active / 'truth.cpp'),
           '-lgmp', '-Wl,-z,defs', '-o', str(lib)]
    subprocess.run(cmd, timeout=60, check=True)
    rec = dict(max_n=56 if extended else 48, command=cmd, original=PINS,
               compiler=subprocess.check_output(['g++', '--version'], text=True).splitlines()[0],
               active={name: digest(active / name) for name in PINS},
               binary_sha256=digest(lib), elapsed_s=monotonic() - start)
    (directory / 'manifest.json').write_text(json.dumps(rec, indent=2) + '\n')
    print(json.dumps(rec))


def solve(directory, path):
    start, cpu = monotonic(), process_time()
    manifest = json.loads((directory / 'manifest.json').read_bytes())
    lib = directory / 'truth41.so'
    active = sources(directory, manifest['max_n'] == 56)
    if (manifest['max_n'] not in (48, 56) or digest(lib) != manifest['binary_sha256']
            or manifest['active'] != {name: digest(active / name) for name in PINS}):
        raise ValueError('oracle identity changed')
    spec = spec_from_file_location('fm41_oracle', active / 'truth.py')
    oracle = module_from_spec(spec)
    spec.loader.exec_module(oracle)
    os.environ['FM41_TRUTH_SO'] = str(lib)
    info = oracle.solve(path)
    z, nums = info['Z'], info['nums']
    points = {str(i): [str(Fraction(v, z)) for v in row] for i, row in enumerate(nums)}
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return dict(status='EXACT', model=str(path),
                binding=dict(model_sha256=info['sha256'], evidence_sha256=info['evidence_sha256']),
                positive_mass_witness=True, clamped_weight=str(z), points=points,
                n=len(nums), rows=info['work']['left_assignments'], evidence={},
                method='FM41 Gray order GMP', max_n=manifest['max_n'], work=info['work'],
                source_sha256=manifest['active'], binary_sha256=manifest['binary_sha256'],
                elapsed_s=monotonic() - start, cpu_s=process_time() - cpu,
                peak_rss_kib=peak // 1024 if sys.platform == 'darwin' else peak)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    b = commands.add_parser('build')
    b.add_argument('directory', type=Path)
    b.add_argument('--extended', action='store_true')
    s = commands.add_parser('solve')
    s.add_argument('directory', type=Path)
    s.add_argument('model', type=Path)
    s.add_argument('--output', type=Path)
    args = parser.parse_args()
    directory = args.directory.resolve()
    if directory == ORIGINAL:
        parser.error('use a separate build directory')
    if args.action == 'build':
        build(directory, args.extended)
    else:
        line = json.dumps(solve(directory, args.model), separators=(',', ':'))
        if args.output:
            args.output.write_text(line + '\n')
        else:
            print(line)


if __name__ == '__main__':
    main()
