"""Independent exact reference for positive rational unary/pairwise MARKOV UAI.

Small requests enumerate the full evidence slice. Otherwise condition on a
vertex cover and sum the remaining independent sites in integer arithmetic.
The cover search is bounded and need not minimize cost. Neither method imports
pgm nor makes floating decisions about the numerical answers.

python research/fm44/truth.py MODEL.uai [--method cover] [--max-rows 65536]
"""
import argparse
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from math import gcd, lcm, log2, prod
from pathlib import Path
import resource
import sys
from time import monotonic

from gmpy2 import divexact, mpq, mpz


def parse(raw, evidence):
    """Slice before integerization. Retain exact scalar for the clamped sum."""
    tokens = iter(raw.split())
    if next(tokens) != b'MARKOV':
        raise ValueError('expected MARKOV')
    n = int(next(tokens))
    cards = [int(next(tokens)) for _ in range(n)]
    if n < 1 or min(cards) < 1:
        raise ValueError('invalid cards')
    ev = list(map(int, evidence.split()))
    if not ev or len(ev) != 1 + 2 * ev[0]:
        raise ValueError('expected one evidence case')
    fixed = dict(zip(ev[1::2], ev[2::2]))
    if len(fixed) != ev[0] or any(not (0 <= v < n and 0 <= x < cards[v]) for v, x in fixed.items()):
        raise ValueError('invalid evidence')
    scopes = []
    count = int(next(tokens))
    if count < 0:
        raise ValueError('negative factor count')
    for _ in range(count):
        arity = int(next(tokens))
        if not 0 <= arity <= 2:
            raise ValueError('unsupported arity')
        scope = tuple(int(next(tokens)) for _ in range(arity))
        if len(set(scope)) != arity or any(not 0 <= i < n for i in scope):
            raise ValueError('invalid factor scope')
        scopes.append(scope)
    factors, scale = [], mpq(1)
    for scope in scopes:
        if int(next(tokens)) != prod(cards[v] for v in scope):
            raise ValueError('factor cardinality')
        values = []
        for assignment in product(*(range(cards[v]) for v in scope)):
            weight = Fraction(next(tokens).decode('ascii'))
            if weight <= 0:
                raise ValueError('nonpositive source value')
            if all(fixed.get(v, x) == x for v, x in zip(scope, assignment)):
                values.append(weight)
        free_scope = tuple(v for v in scope if v not in fixed)
        den = lcm(*(w.denominator for w in values))
        integers = [w.numerator * (den // w.denominator) for w in values]
        unit = gcd(*integers)
        scale *= mpq(unit, den)
        if free_scope:
            factors.append((free_scope, [mpz(x // unit) for x in integers]))
    if next(tokens, None) is not None:
        raise ValueError('trailing source tokens')
    free = [v for v in range(n) if v not in fixed]
    return cards, fixed, free, factors, scale


def brute(cards, free, factors):
    """Ordinary enumeration directly in UAI order, including reversed pairs."""
    totals = {i: [mpz(0)] * cards[i] for i in free}
    state = [0] * len(cards)
    z = mpz(0)
    for row in product(*(range(cards[i]) for i in free)):
        for i, x in zip(free, row):
            state[i] = x
        w = mpz(1)
        for scope, table in factors:
            if len(scope) == 1:
                w *= table[state[scope[0]]]
            else:
                i, j = scope
                w *= table[state[i] * cards[j] + state[j]]
        z += w
        for i in free:
            totals[i][state[i]] += w
    return z, totals


def find_cover(cards, free, factors, limit):
    """Branch on a vertex or all its neighbors, pruning by a matching bound."""
    edges = sorted({tuple(sorted(s)) for s, _ in factors if len(s) == 2})
    best, best_volume, nodes = None, limit + 1, 0

    def visit(active, chosen, volume):
        nonlocal best, best_volume, nodes
        if volume >= best_volume or nodes >= 8192:
            return
        nodes += 1
        if not active:
            best, best_volume = sorted(chosen), volume
            return
        adj, matched, lower = {}, set(), volume
        for i, j in active:
            adj.setdefault(i, set()).add(j)
            adj.setdefault(j, set()).add(i)
            if i not in matched and j not in matched:
                lower *= min(cards[i], cards[j])
                if lower >= best_volume:
                    return
                matched.update((i, j))
        v = max(adj, key=lambda i: (len(adj[i])/max(log2(cards[i]), 0.001), -i))
        for take in ({v}, adj[v]):
            visit([(i, j) for i, j in active if i not in take and j not in take],
                  chosen | take, volume * prod(cards[i] for i in take))

    visit(edges, {v for v in free if cards[v] == 1}, 1)
    if best is None:
        raise ValueError('no cover found within row or search budget')
    if not set(best).issubset(free) or any(i not in best and j not in best for i, j in edges):
        raise ArithmeticError('invalid cover')
    return best, best_volume, nodes


def cover_sum(cards, free, factors, cover):
    """Separate cover-only factors from one conditional weight per leaf state.

    For cover assignment c, S_j(c)=sum_x w_j(c,x). Its total contribution is
    W(c)=a(c)*prod_j S_j(c). A leaf-state numerator adds W(c)/S_j(c)*w_j(c,x).
    The division is exact because S_j(c) is one of the integer factors of W.
    """
    leaves = sorted(set(free) - set(cover))
    totals = {v: [mpz(0)] * cards[v] for v in free}
    unary = {v: [mpz(1)] * cards[v] for v in free}
    center, links = [], {j: [] for j in leaves}
    for scope, table in factors:
        i = scope[0]
        if len(scope) == 1:
            unary[i] = [x * y for x, y in zip(unary[i], table)]
            continue
        j = scope[1]
        if i in links:
            links[i].append((j, [table[x::cards[j]] for x in range(cards[j])]))
        elif j in links:
            links[j].append((i, [table[x*cards[j]:(x+1)*cards[j]] for x in range(cards[i])]))
        else:
            center.append((i, j, cards[j], table))

    # Cache partial products separately for the two halves of the cover.
    halves = [[], []]
    sizes = [1, 1]
    for i in sorted(cover, key=lambda i: -cards[i]):
        h = int(sizes[1] < sizes[0])
        halves[h].append(i)
        sizes[h] *= cards[i]

    def half_table(side, first):
        rows = []
        state = [0] * len(cards)
        for row in product(*(range(cards[i]) for i in side)):
            a = mpz(1)
            for i, x in zip(side, row):
                state[i] = x
                a *= unary[i][x]
            for i, j, k, t in center:
                if i in side and j in side:
                    a *= t[state[i]*k + state[j]]
            weights = []
            for j in leaves:
                w = unary[j][:] if first else [mpz(1)] * cards[j]
                for i, t in links[j]:
                    if i in side:
                        w = [x*y for x, y in zip(w, t[state[i]])]
                weights.append(w)
            rows.append((row, a, weights))
        return rows

    left, right = halves
    cross = [(i, j, k, t) for i, j, k, t in center if (i in left) != (j in left)]
    state = [0] * len(cards)
    z = mpz(0)
    rhs = half_table(right, False)
    for l, a, lw in half_table(left, True):
        for i, x in zip(left, l):
            state[i] = x
        for r, b, rw in rhs:
            for i, x in zip(right, r):
                state[i] = x
            w = a * b
            for i, j, k, t in cross:
                w *= t[state[i]*k + state[j]]
            terms = []
            for j, u, v in zip(leaves, lw, rw):
                local = [x*y for x, y in zip(u, v)]
                s = sum(local)
                w *= s
                terms.append((j, local, s))
            z += w
            for i in cover:
                totals[i][state[i]] += w
            for j, local, s in terms:
                outside = divexact(w, s)
                for x, value in enumerate(local):
                    totals[j][x] += outside * value
    return z, totals


def solve(path, method='auto', max_rows=65536):
    start = monotonic()
    raw = path.read_bytes()
    ep = Path(str(path) + '.evid')
    evidence = ep.read_bytes() if ep.exists() else b'0'
    record = dict(model=str(path), binding=dict(model_sha256=sha256(raw).hexdigest(),
                  evidence_sha256=sha256(evidence).hexdigest()), max_rows=max_rows)
    try:
        cards, fixed, free, factors, scale = parse(raw, evidence)
        full = prod(cards[i] for i in free)
        if method == 'auto':
            method = 'brute' if full <= min(65536, max_rows) else 'cover'
        record.update(method=method, n=len(cards), evidence=fixed, full_rows=str(full))
        if method == 'brute':
            if full > max_rows:
                raise ValueError('brute exceeds row budget')
            record.update(rows=full)
            z, totals = brute(cards, free, factors)
        elif method == 'cover':
            cover, rows, nodes = find_cover(cards, free, factors, max_rows)
            record.update(cover=cover, rows=rows, cover_search_nodes=nodes)
            z, totals = cover_sum(cards, free, factors, cover)
        else:
            raise ValueError('unsupported method')
        if z <= 0 or any(sum(row) != z or min(row) <= 0 for row in totals.values()):
            raise ArithmeticError('normalization failure')
        record.update(status='EXACT', positive_mass_witness=True,
                      clamped_weight=str(scale * z),
                      points={str(i): [str(mpq(x, z)) for x in totals[i]] for i in free})
    except (ValueError, ZeroDivisionError, StopIteration, RecursionError) as exc:
        record.update(status='REFUSED', reason=str(exc) or 'truncated input')
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    record.update(elapsed_s=monotonic()-start, peak_rss_kib=rss//1024 if sys.platform == 'darwin' else rss)
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('--max-rows', type=int, default=65536)
    parser.add_argument('--method', choices=('auto', 'brute', 'cover'), default='auto')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = solve(args.model, args.method, args.max_rows)
    line = json.dumps(result, separators=(',', ':'))
    if args.output:
        args.output.write_text(line+'\n')
    else:
        print(line)
