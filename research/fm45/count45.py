"""Independent exact count oracle for a relabeled binary antiferromagnetic clique.

    python research/fm45/count45.py MODEL.uai --output truth.json

The original MARKOV UAI model must have one positive symmetric table per
unordered pair. Every pair must use the same two weights x < y, possibly
swapped by vertex label flips. Unary weights can be any positive rationals.
Observed vertices still participate in every interaction. No engine imports.

All potentially large integer and rational outputs use GMP decimal strings.
For audits that load these strings with Python's int or Fraction, set
PYTHONINTMAXSTRDIGITS=0 on the trusted audit process, or use gmpy2.mpq.
"""
import argparse
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import re
import resource
import sys
from time import monotonic

from gmpy2 import mpz, mpq


MAX_BITS = 1 << 19
MAX_BYTES = 32 << 20
NUMBER = re.compile(rb'[+]?(?:[0-9]+/[0-9]+|(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)(?:[eE]([+-]?[0-9]+))?)')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def check(ok, reason):
    if not ok:
        raise ArithmeticError(reason)


def parse(raw, evidence):
    """Read row-major tables directly in the two named axes, including reversals."""
    it = iter(raw.split())

    def integer():
        token = next(it)
        require(len(token) <= 9 and token.isdigit(), 'invalid integer field')
        return int(token)

    @lru_cache(maxsize=4096)
    def weight(token):
        match = NUMBER.fullmatch(token)
        require(match and len(token) <= 256, 'numeric token')
        if match[1] is not None:
            require(abs(int(match[1])) <= 512, 'decimal exponent')
        q = Fraction(token.decode('ascii'))
        require(q > 0, 'nonpositive weight')
        return mpq(q.numerator, q.denominator)

    require(next(it) == b'MARKOV', 'expected MARKOV')
    n = integer()
    require(1 <= n <= 256, 'variable count')
    require(all(integer() == 2 for _ in range(n)), 'binary variables required')
    edges = comb(n, 2)
    count = integer()
    require(edges <= count <= edges+4096, 'factor count')
    scopes, seen = [], set()
    for _ in range(count):
        arity = integer()
        require(arity <= 2, 'unsupported factor arity')
        axes = tuple(integer() for _ in range(arity))
        require(len(set(axes)) == arity and all(v < n for v in axes), 'scope')
        if arity == 2:
            pair = tuple(sorted(axes))
            require(pair not in seen, 'duplicate edge')
            seen.add(pair)
        scopes.append(axes)
    require(len(seen) == edges, 'incomplete clique')
    unary = [[mpq(1), mpq(1)] for _ in range(n)]
    scalar = mpq(1)
    pairs = []
    for scope in scopes:
        size = integer()
        require(size == 1 << len(scope), 'table length')
        table = tuple(weight(next(it)) for _ in range(size))
        if len(scope) == 2:
            i, j = scope
            pairs.append((i, j, table))
        elif scope:
            v = scope[0]
            unary[v][0] *= table[0]
            unary[v][1] *= table[1]
        else:
            scalar *= table[0]
    require(next(it, None) is None, 'trailing tokens')
    tokens = evidence.split()
    require(0 < len(tokens) <= 1+2*n and all(t.isdigit() and len(t) <= 9 for t in tokens),
            'evidence format')
    e = list(map(int, tokens))
    require(len(e) == 1+2*e[0], 'expected one evidence case')
    fixed = dict(zip(e[1::2], e[2::2]))
    require(len(fixed) == e[0] and all(v < n and a in (0, 1) for v, a in fixed.items()),
            'invalid evidence')
    return n, unary, pairs, scalar, fixed


def orient(n, pairs):
    """Certify all four entries on every edge before using the count identity.

    In oriented states z_i = original_i XOR flip_i, a smaller diagonal in the
    original table means flip_i XOR flip_j = 0, a larger one means parity 1.
    Fix flip_0=0. The star of vertex 0 then forces every other flip. A full
    entrywise test verifies all other edges and detects inconsistent cycles.
    The UAI offset is 2*a+b for original state a on the first listed axis and
    b on the second. Reversing the two variable IDs swaps the axes in this
    test. Both admitted table shapes are symmetric under transposition.
    """
    if n == 1:
        return [0], mpq(1), mpq(1)
    x, y = sorted(pairs[0][2][:2])
    require(x < y, 'distinct antiferromagnetic levels required')
    flips = [0] * n
    for i, j, table in pairs:
        if i == 0 or j == 0:
            flips[i+j] = int(table[0] > table[1])
    for i, j, table in pairs:
        for a in (0, 1):
            for b in (0, 1):
                expected = x if (a ^ flips[i]) == (b ^ flips[j]) else y
                require(table[2*a+b] == expected, 'inconsistent sign or nonuniform edge table')
    return flips, x, y


def primitive(u, v):
    """(u,v) = s*(a,b) with a,b coprime positive integers, exactly."""
    ratio = u/v
    a, b = ratio.numerator, ratio.denominator
    s = u/a
    check(a > 0 and b > 0 and s*b == v, 'integerization failure')
    return a, b, s


def coefficients(fields):
    """Coefficient t sums exactly the unary mass of all t-one assignments."""
    p = [mpz(1)]
    for a, b in fields.values():
        p = [a*p[0]] + [a*v + b*u for u, v in zip(p, p[1:])] + [b*p[-1]]
    return p


def exclude(p, a, b):
    """Exact division of the generating polynomial by (a+bz), low degree first."""
    last = mpz(0)
    for c in p[:-1]:
        last, rem = divmod(c-b*last, a)
        check(rem == 0 and last > 0, 'invalid polynomial division')
        yield last
    check(b*last == p[-1], 'last coefficient mismatch')


def compute(n, unary, pairs, scalar, fixed, selected):
    flips, x, y = orient(n, pairs)
    a, b, edge_unit = primitive(x, y)
    edge_count = comb(n, 2)
    field_bits = sum(max(q.numerator.bit_length()+q.denominator.bit_length() for q in u)
                     for u in unary)
    unit_bits = max(edge_unit.numerator.bit_length(), edge_unit.denominator.bit_length())
    require(edge_count*max(a.bit_length(), b.bit_length(), unit_bits)+2*field_bits
            + max(scalar.numerator.bit_length(), scalar.denominator.bit_length()) <= MAX_BITS,
            'integer size budget')
    scale = scalar * edge_unit**edge_count
    fields, observed_ones = {}, 0
    for v, u in enumerate(unary):
        left, right, unit = primitive(u[flips[v]], u[1-flips[v]])
        scale *= unit
        if v in fixed:
            oriented = fixed[v] ^ flips[v]
            observed_ones += oriented
            scale *= right if oriented else left
        else:
            fields[v] = (left, right)

    # In a clique the number of unequal pairs is q(n-q) for q oriented ones
    # over all vertices. Each pair therefore contributes to the count kernel
    # once, including observed-observed and observed-free pairs. Remove the
    # common integer powers from every bin and restore them in the scalar.
    m = len(fields)
    d = [q*(n-q) for q in range(observed_ones, observed_ones+m+1)]
    lo, hi = min(d), max(d)
    scale *= a**(edge_count-hi) * b**lo
    kernel = [a**(hi-c) * b**(c-lo) for c in d]
    p = coefficients(fields)
    total = sum((u*w for u, w in zip(p, kernel)), mpz(0))
    check(total > 0 and len(p) == m+1, 'invalid partition')
    points = {}
    for v in selected:
        u, w = fields[v]
        zero = one = mpz(0)
        for t, value in enumerate(exclude(p, u, w)):
            zero += value * kernel[t]
            one += value * kernel[t+1]
        zero *= u
        one *= w
        check(zero > 0 and one > 0 and zero+one == total, 'invalid marginal')
        numerators = (one, zero) if flips[v] else (zero, one)
        points[str(v)] = [str(mpq(count, total)) for count in numerators]
    return dict(status='EXACT', positive_mass_witness=True, clamped_weight=str(scale*total),
                integer_mass=str(total), mass_scale=str(scale), points=points,
                rows=m+1, flips=flips, observed_ones=observed_ones,
                levels=[str(x), str(y)] if pairs else [],
                work=dict(checked_edges=edge_count, bins=m+1,
                          generated_coefficients=m*(m+3)//2,
                          divisions=m*len(selected), recovered_variables=len(selected)))


def solve(path, variables='all'):
    start = monotonic()
    path = Path(path)
    ep = Path(str(path)+'.evid')
    result = dict(model=str(path), method='integer_count')
    try:
        require(path.stat().st_size <= MAX_BYTES, 'source too large')
        require(not ep.exists() or ep.stat().st_size <= 32768, 'evidence too large')
        raw = path.read_bytes()
        ev = ep.read_bytes() if ep.exists() else b'0'
        result['binding'] = dict(model_sha256=sha256(raw).hexdigest(), evidence_sha256=sha256(ev).hexdigest())
        n, unary, pairs, scalar, fixed = parse(raw, ev)
        free = [i for i in range(n) if i not in fixed]
        if variables == 'all':
            query = free
        else:
            query = list(map(int, variables.split(',') if isinstance(variables, str) else variables))
            require(query and len(set(query)) == len(query) and set(query) <= set(free), 'query variables')
        result.update(n=n, cards=[2]*n, evidence=fixed, variables=query, full_rows=str(1 << len(free)))
        result.update(compute(n, unary, pairs, scalar, fixed, query))
    except (OSError, ValueError, ZeroDivisionError, OverflowError, StopIteration) as exc:
        result.update(status='REFUSED', reason=str(exc) or 'truncated input')
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result.update(elapsed_s=monotonic()-start, peak_rss_kib=peak//1024 if sys.platform == 'darwin' else peak)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('--variables', '--query', default='all')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    line = json.dumps(solve(args.model, args.variables), separators=(',', ':'))
    if args.output:
        args.output.write_text(line+'\n')
    else:
        print(line)
