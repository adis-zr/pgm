"""Reproducible plain/count builds from an existing pinned libDAI source tree."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
from .ir import catalog, transform

NAMES = 'graph dag bipgraph varset daialg alldai clustergraph factor factorgraph properties regiongraph cobwebgraph util weightedgraph exceptions exactinf evidence emalg io bp jtree'.split()


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(p, obj):
    Path(p).write_text(json.dumps(obj, indent=2) + '\n')


def build(a):
    a.out.mkdir(parents=True, exist_ok=False)
    here = Path(__file__).resolve().parent
    cxx = os.environ.get('CXX', 'clang++')
    version = subprocess.check_output([cxx, '--version'], text=True)
    if platform.system() != 'Linux' or 'clang version 21.1.5' not in version:
        raise ValueError('this measurement build is qualified for Clang 21.1.5 on Linux')
    flags = ['-std=c++11', '-O2', '-ffp-contract=off', '-fno-vectorize', '-fno-slp-vectorize',
             '-fPIC', '-Wno-deprecated-declarations', '-D__defined_libdai_config_h', '-DDAI_WITH_BP', '-DDAI_WITH_JTREE',
             '-I' + str(a.source / 'include'), '-I' + str(a.boost)]
    sources = [a.source / 'src' / (n + '.cpp') for n in NAMES] + [here / 'libdai_query.cpp']
    commands = []

    def command(cmd, log):
        commands.append(cmd)
        with log.open('w') as f:
            subprocess.run(cmd, check=True, stdout=f, stderr=subprocess.STDOUT)

    def emit(src):
        ll = a.out / (src.stem + '.ll')
        command([cxx, *flags, '-S', '-emit-llvm', str(src), '-o', str(ll)], ll.with_suffix('.emit.log'))
        return ll

    with ThreadPoolExecutor(max_workers=2) as pool:
        paths = list(pool.map(emit, sources))
    texts = [p.read_text() for p in paths]
    cat = catalog(texts)
    save(a.out / 'CATALOG.json', cat)

    def compile_pair(item):
        ll, txt = item
        transformed, manifest = transform(txt, cat)
        counted = ll.with_name(ll.stem + '.counted.ll')
        counted.write_text(transformed)
        save(ll.with_suffix('.segments.json'), manifest)
        for p in (ll, counted):
            command([cxx, '-O0', '-fPIC', '-c', str(p), '-o', str(p.with_suffix('.o'))], p.with_suffix('.compile.log'))

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(compile_pair, zip(paths, texts)))
    counter = a.out / 'counter.o'
    command([cxx, '-std=c++11', '-O2', '-fPIC', f'-DPGM_IR_COLUMNS={len(cat["columns"])}',
             f'-DPGM_IR_BYTE_COLUMN={cat["columns"].index("bulk_memory_bytes")}', '-c', str(here / 'counter.cpp'), '-o', str(counter)], a.out / 'counter.log')
    for counted in (False, True):
        suffix = '.counted.o' if counted else '.o'
        name = 'libdai_counted' if counted else 'libdai_plain'
        command([cxx, *[str(p.with_suffix(suffix)) for p in paths], str(counter), '-lgmpxx', '-lgmp', '-o', str(a.out / name)], a.out / (name + '.link.log'))
    record = dict(schema='pgm.llvm-build/1', compiler=version,
                  compiler_sha256=sha(cxx), platform=platform.platform(), flags=flags,
                  libdai_source={str(p.relative_to(a.source)):sha(p) for p in sorted(a.source.rglob('*'))
                                 if p.is_file() and p.suffix in ('.h','.cpp')},
                  source={p.name:sha(p) for p in sources}, counter_sha256=sha(here/'counter.cpp'),
                  instrumenter_sha256=sha(here/'ir.py'), catalog_sha256=sha(a.out/'CATALOG.json'),
                  binaries={n:sha(a.out/n) for n in ('libdai_plain','libdai_counted')}, commands=commands,
                  ir={p.name:sha(p) for p in sorted(a.out.glob('*.ll'))})
    save(a.out/'BUILD.json', record)
    print(json.dumps(dict(binaries=record['binaries'], columns=len(cat['columns']), output=str(a.out))), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for name in ('source','boost','out'):
        p.add_argument('--'+name, type=Path, required=True)
    build(p.parse_args())
