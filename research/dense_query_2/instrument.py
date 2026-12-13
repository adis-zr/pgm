"""One reversible, non-decision telemetry addition. Never imports inference."""
from pathlib import Path
from hashlib import sha256
import difflib
import json
import sys

HERE = Path(__file__).resolve().parent
FIELDS = HERE.parents[1]/'src/pgm/algorithms/fields'
PIN = 'cee3466f927b7fec4c852fdf377774f69ad5e7709ac49184b1ea565586af829b'
NATIVE = 'f5715e80526d6928b51029f6e43a0ba597f9a220cadb0610e55722d4d6b70cd7'
LINE = b'        ticks = chain.sums()\n'
EDITS = (
    (b'from . import native, spectral', b'from pgm.algorithms.fields import native, spectral'),
    (b'from ...planning.fields import CLOCK', b'from pgm.planning.fields import CLOCK'),
    (b'from ...runtime.progress import phase', b'from pgm.runtime.progress import phase'),
    (LINE, LINE + b'        record.setdefault("tick_history", []).append([count, ticks.tolist()])\n'),
)

def digest(raw):
    return sha256(raw).hexdigest()

def transform(source, pairs):
    for old, new in pairs:
        if source.count(old) != 1:
            raise ValueError('unexpected source or telemetry')
        source = source.replace(old, new)
    return source

def prove(generate=False):
    src = (FIELDS/'solver.py').read_bytes()
    if digest(src) != PIN or digest((FIELDS/'native.cpp').read_bytes()) != NATIVE:
        raise ValueError('field source')
    expected = transform(src, EDITS)
    path = HERE/'observed.py'
    if generate:
        with path.open('xb') as f:
            f.write(expected)
    got = path.read_bytes()
    undone = transform(got, [(b,a) for a,b in reversed(EDITS)])
    if got != expected or undone != src or got.count(b'tick_history') != 1:
        raise ValueError('non-observational changes')
    diff = b''.join(difflib.diff_bytes(difflib.unified_diff,src.splitlines(True),
                    got.splitlines(True),fromfile=b'solver.py',tofile=b'observed.py'))
    return dict(generator=digest(Path(__file__).read_bytes()),original=PIN,native=NATIVE,
                generated=digest(got),undo=digest(undone),diff_sha256=digest(diff),diff=diff.decode())

if __name__ == '__main__':
    print(json.dumps(prove(sys.argv[1:]==['--generate']),indent=2))
