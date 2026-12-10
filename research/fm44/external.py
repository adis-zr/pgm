"""One cold, empirical libDAI 0.3.2 call. See external_notes.md for setup."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
BINARY_SHA = 'beb2850290bdbdf353e08e8e8e9695fc8b39f5c3baa693032303e88ac9474a8a'
DEFAULT_BINARY = ROOT.parent / 'external' / 'libdai_mar'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def restore(binary):
    import zipfile
    archive = ROOT / 'documentation/performance/round3/archive/PRIMARY_RUN.zip'
    with zipfile.ZipFile(archive) as z:
        data = z.read('artifacts/' + BINARY_SHA + '_libdai_mar')
    if sha(data) != BINARY_SHA:
        raise ValueError('Unexpected binary hash')
    binary.parent.mkdir(parents=True, exist_ok=True)
    with binary.open('xb') as f:
        f.write(data)
    binary.chmod(0o755)
    return dict(binary=str(binary), binary_sha256=BINARY_SHA)


def adapt(model):
    """Check a positive UAI input. Rewrite a/b as a binary64 round-trip decimal."""
    toks = model.split()
    if toks[0] not in (b'MARKOV', b'BAYES'):
        raise ValueError('Expected UAI model')
    n = int(toks[1])
    cards = list(map(int, toks[2:n + 2]))
    nf = int(toks[n + 2])
    if n < 1 or len(cards) != n or min(cards) < 1 or nf < 0:
        raise ValueError('Invalid UAI header')
    i = n + 3
    sizes = []
    for _ in range(nf):
        k = int(toks[i])
        vs = list(map(int, toks[i + 1:i + 1 + k]))
        if k < 0 or len(set(vs)) != k or any(v < 0 or v >= n for v in vs):
            raise ValueError('Invalid UAI scope')
        sizes.append(math.prod(cards[v] for v in vs))
        i += k + 1
    fractions = rounded = 0
    for size in sizes:
        if int(toks[i]) != size:
            raise ValueError('Wrong UAI table size')
        i += 1
        for j in range(i, i + size):
            t = toks[j]
            if b'/' in t:
                a, b = map(int, t.split(b'/'))
                x = a / b
                fractions += 1
                p, q = x.as_integer_ratio()
                rounded += (p*b != a*q)
                toks[j] = repr(x).encode()
            else:
                x = float(t)
            if not (x > 0 and math.isfinite(x)):
                raise ValueError('Requires strictly positive finite binary64 factors')
        i += size
    if i != len(toks):
        raise ValueError('Extra UAI payload')
    # libDAI requires a newline immediately after the first token.
    return cards, toks[0] + b'\n' + b' '.join(toks[1:]) + b'\n', fractions, rounded


def inventory(cards, evidence, query):
    t = list(map(int, evidence.split()))
    ev = dict(zip(t[1::2], t[2::2]))
    if (not t or len(t) != 1 + 2*t[0] or len(ev) != t[0]
            or any(v < 0 or v >= len(cards) or s < 0 or s >= cards[v] for v, s in ev.items())):
        raise ValueError('Expected one valid UAI2014 assignment')
    if query.lower() == 'all':
        variables = [v for v in range(len(cards)) if v not in ev]
    else:
        variables = list(map(int, query.split(',')))
    if (not variables or len(set(variables)) != len(variables)
            or any(v < 0 or v >= len(cards) or v in ev for v in variables)):
        raise ValueError('Expected distinct unobserved variables')
    return ev, variables


def select(mar, cards, ev, variables):
    t = mar.read_bytes().split()
    if t[0] != b'MAR' or int(t[1]) != len(cards):
        raise ValueError('Wrong MAR inventory')
    i = 2
    rows = []
    for v, k in enumerate(cards):
        if int(t[i]) != k:
            raise ValueError('Wrong MAR cardinality')
        p = list(map(float, t[i + 1:i + 1 + k]))
        if (len(p) != k or not all(0 <= x <= 1 for x in p)
                or abs(math.fsum(p) - 1) > 1e-8
                or (v in ev and p[ev[v]] != 1)):
            raise ValueError('Invalid MAR probabilities')
        rows.append(p)
        i += k + 1
    if i != len(t):
        raise ValueError('Trailing MAR output')
    return {str(v): rows[v] for v in variables}


def solve(a, r, start):
    if not (math.isfinite(a.seconds) and a.seconds > 0 and a.mib > 0):
        raise ValueError('Invalid limits')
    memory = a.mib * 1024**2
    old = resource.getrlimit(resource.RLIMIT_AS)
    if old[0] != resource.RLIM_INFINITY:
        memory = min(memory, old[0])
    resource.setrlimit(resource.RLIMIT_AS, (memory, old[1]))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    model = a.model.read_bytes()
    ep = a.evidence or Path(str(a.model) + '.evid')
    missing = a.evidence is None and not ep.exists()
    evidence = b'0\n' if missing else ep.read_bytes()
    r.update(model_sha256=sha(model), evidence_sha256=None if missing else sha(evidence),
             binary_sha256=sha(a.binary.read_bytes()), max_as_bytes=memory)
    cards, adapted, fractions, rounded = adapt(model)
    ev, variables = inventory(cards, evidence, a.query)
    r.update(variables=variables, evidence=ev, adapted_sha256=sha(adapted),
             fraction_tokens=fractions, rounded_fractions=rounded,
             n=len(cards), coordinates=sum(cards[v] for v in variables))
    with tempfile.TemporaryDirectory(prefix='fm44-libdai-') as d:
        m, e, mar, side = (Path(d) / name for name in ('model.uai','model.uai.evid','out.MAR','side.json'))
        m.write_bytes(adapted)
        e.write_bytes(evidence)
        r['adapter_setup_s'] = time.monotonic() - start
        left = a.seconds - r['adapter_setup_s']
        if left <= 0:
            r['status'] = 'TIMEOUT'
            return
        if a.arm in ('BP','BP_FAST'):
            schedule = 'SEQMAX' if a.arm == 'BP' else 'PARALL'
            alg = (f'BP[inference=SUMPROD,updates={schedule},logdomain=0,tol=1e-9,'
                   f'maxiter=10000,damping=0.0,maxtime={left:.9g}]')
        else:
            alg = f'JTREE[inference=SUMPROD,updates=HUGIN,maxmem={memory}]'
        r['algorithm'] = alg
        t = time.monotonic()
        try:
            result = subprocess.run([a.binary, m, e, mar, side, alg],
                                    capture_output=True, timeout=left)
        except subprocess.TimeoutExpired:
            r['status'] = 'TIMEOUT'
            return
        finally:
            r['libdai_wall_s'] = time.monotonic() - t
        r['returncode'] = result.returncode
        if result.returncode:
            oom = any(tag in result.stderr for tag in (b'Out of memory', b'std::bad_alloc'))
            r.update(status='MEMORY_REFUSAL' if oom else 'SOLVER_FAILURE',
                     stderr=result.stderr[-1024:].decode(errors='replace'))
            return
        info = json.loads(side.read_bytes())
        if (info['algorithm'] != alg or info['n_vars'] != len(cards)
                or info['n_evidence'] != len(ev) or not math.isfinite(info['maxdiff'])):
            raise ValueError('Malformed libDAI sidecar')
        r.update(iterations=info['iterations'], maxdiff=info['maxdiff'],
                 converged=info['converged'], phases_s=info['phases_s'])
        points = select(mar, cards, ev, variables)
    if time.monotonic() - start > a.seconds:
        r['status'] = 'TIMEOUT'
    elif a.arm != 'JTREE' and not info['converged']:
        r['status'] = 'NONCONVERGED'
    else:
        r.update(status='POINT', points=points)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('model', nargs='?', type=Path)
    p.add_argument('--restore', action='store_true', help='Extract and verify the archived executable only')
    p.add_argument('--binary', type=Path, default=Path(os.environ.get('PGM_LIBDAI', DEFAULT_BINARY)))
    p.add_argument('--evidence', type=Path)
    p.add_argument('--query', '--variables', default='ALL')
    p.add_argument('--arm', choices=('BP', 'BP_FAST', 'JTREE'), default='BP')
    p.add_argument('--seconds', '--budget', type=float, default=4.0)
    p.add_argument('--mib', '--memory-mib', type=int, default=3072)
    a = p.parse_args()
    a.binary = a.binary.resolve()
    if a.restore:
        print(json.dumps(restore(a.binary)))
        return
    if a.model is None:
        p.error('model required')
    start = time.monotonic()
    r = dict(arm=a.arm, solver='libDAI', certified=False, guarantee='empirical',
             query=a.query, budget_s=a.seconds, memory_mib=a.mib, points={})
    try:
        solve(a, r, start)
    except (ArithmeticError, OSError, ValueError, IndexError, KeyError, MemoryError) as exc:
        r.update(status='ERROR', reason=f'{type(exc).__name__}: {exc}')
    r.update(wall_s=time.monotonic() - start,
             child_peak_kib=(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
                             if 'libdai_wall_s' in r else 0),
             adapter_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(json.dumps(r, allow_nan=False))


if __name__ == '__main__':
    main()
