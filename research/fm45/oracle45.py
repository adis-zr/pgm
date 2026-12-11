"""Independent integer reference for positive rational pairwise MARKOV UAI.

    python research/fm45/oracle45.py INPUT.uai [--variables all|0,4] [--output OUT]
    python research/fm45/oracle45.py --self-test

Read the original source and .uai.evid directly. No engine or candidate imports.
Each sliced factor equals a positive rational times a primitive integer table.
Min-fill elimination produces M_v(s) = sum_x B_v(x,s), where B is the product
of all local factors and incoming messages. Every full integer numerator N(s)
is divisible by M_v(s), because the rest of the graph only interacts with this
subtree through s. Thus N(x,s)=B_v(x,s) * [N(s)/M_v(s)]. Check the division,
then sum onto each requested original variable and needed child separator.
Roots use the product of *all* component masses, including unqueried ones.

Resource guards bound bag volume, aggregate cells and estimated table bytes.
Use an outer process owner for enforced time or RSS limits. A refusal concerns
this oracle and order only. An exact result always includes the clamped mass.
"""
import argparse
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations, product
import json
from math import prod
from pathlib import Path
import re
import resource
import sys
from time import monotonic

import gmpy2 as g
import numpy as np

MAX_BYTES = 32 << 20
MAX_FACTORS = 100000
MAX_ENTRIES = 1000000
MAX_BITS = 1 << 20
NUMBER = re.compile(rb'[+]?(?:[0-9]+/[0-9]+|(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)(?:[eE]([+-]?[0-9]+))?)')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def audit(ok, reason):
    if not ok:
        raise ArithmeticError(reason)


def rational(token):
    """Positive integral, rational, or decimal (including scientific notation)."""
    match = NUMBER.fullmatch(token)
    require(match and len(token) <= 1024, 'invalid or oversized numeric token')
    if match[1]:
        require(abs(int(match[1])) <= 1000, 'decimal exponent')
    x = g.mpq(token.removeprefix(b'+').decode('ascii'))
    require(x > 0, 'nonpositive factor')
    return x


def integerize(values):
    den = g.mpz(1)
    for x in values.flat:
        den = g.lcm(den, x.denominator)
        require(den.bit_length() <= 65536, 'factor common denominator')
    table = [x.numerator * g.divexact(den, x.denominator) for x in values.flat]
    common = g.mpz(0)
    for x in table:
        common = g.gcd(common, x)
    return g.mpq(common, den), np.asarray([g.divexact(x, common) for x in table],
                                       dtype=object).reshape(values.shape)


def parse(raw, ev):
    tokens = iter(raw.split())
    require(next(tokens) == b'MARKOV', 'expected MARKOV')
    n = int(next(tokens))
    require(1 <= n <= 2048, 'variable count')
    cards = [int(next(tokens)) for _ in range(n)]
    require(min(cards) >= 1 and max(cards) <= 64, 'cardinality')
    e = list(map(int, ev.split()))
    require(e and len(e) == 1+2*e[0], 'one evidence case required')
    fixed = dict(zip(e[1::2], e[2::2]))
    require(len(fixed) == e[0] and all(0 <= i < n and 0 <= a < cards[i]
            for i, a in fixed.items()), 'invalid evidence')
    count = int(next(tokens))
    require(0 <= count <= MAX_FACTORS, 'factor count')
    scopes = []
    entries = 0
    for _ in range(count):
        degree = int(next(tokens))
        require(0 <= degree <= 2, 'only scalar, unary and pair factors')
        axes = tuple(int(next(tokens)) for _ in range(degree))
        require(len(set(axes)) == degree and all(0 <= i < n for i in axes), 'invalid scope')
        scopes.append(axes)
        entries += prod(cards[i] for i in axes)
    require(entries <= MAX_ENTRIES, 'source volume')

    # In UAI the last variable varies fastest. Slice using original axis order,
    # then put indices in increasing order before any product or projection.
    tables = []
    scale = g.mpq(1)
    bits, source_bytes = 1, 0
    for scope in scopes:
        shape = tuple(cards[i] for i in scope)
        length = int(next(tokens))
        require(length == prod(shape), 'factor table length')
        table = np.array([rational(next(tokens)) for _ in range(length)], dtype=object).reshape(shape)
        selection = tuple(fixed.get(i, slice(None)) for i in scope)
        local = np.asarray(table[selection], dtype=object)
        remaining = tuple(i for i in scope if i not in fixed)
        if not remaining:
            scale *= local.item()
        else:
            if len(remaining) == 2 and remaining[0] > remaining[1]:
                remaining, local = remaining[::-1], local.T
            unit, matrix = integerize(local)
            scale *= unit
            tables.append((remaining, matrix))
            b = (max(matrix.flat)-1).bit_length()
            bits += b
            source_bytes += matrix.size * (112 + (b+7)//8)
        require(max(bits, scale.numerator.bit_length(), scale.denominator.bit_length())
                <= MAX_BITS, 'integer bit budget')
    require(next(tokens, None) is None, 'trailing input')
    free = sorted(set(range(n)) - fixed.keys())
    bits += sum((cards[i]-1).bit_length() for i in free)
    return cards, fixed, free, tables, scale, bits, source_bytes


@dataclass
class Bag:
    variable: int
    scope: tuple
    separator: tuple
    local: list
    children: list
    parent: int | None = None
    message: np.ndarray | None = None
    numerator: np.ndarray | None = None


def plan(cards, free, tables, limit, total_limit):
    """Minimize missing fill edges among feasible bags, then volume and ID."""
    graph = {v: set() for v in free}
    for scope, _ in tables:
        if len(scope) == 2:
            i, j = scope
            graph[i].add(j)
            graph[j].add(i)
    order, bags = [], {}
    total, peak, sum_sep, width = 0, 0, 0, 0
    while graph:
        best = None
        for v, neighbors in graph.items():
            if len(neighbors) >= 30:
                continue
            size = cards[v]*prod(cards[i] for i in neighbors)
            if size > limit:
                continue
            if best and best[0] == 0 and (size, v) >= best[1:]:
                continue
            missing = sum(j not in graph[i] for i, j in combinations(neighbors, 2))
            key = (missing, size, v)
            if best is None or key < best:
                best = key
        require(best, 'no bag within row or rank limit')
        _, size, v = best
        total += size
        require(total <= total_limit, 'aggregate bag volume')
        peak = max(size, peak)
        sum_sep += size // cards[v]
        sep = tuple(sorted(graph.pop(v)))
        width = max(width, len(sep))
        for i in sep:
            graph[i].discard(v)
        for i, j in combinations(sep, 2):
            graph[i].add(j)
            graph[j].add(i)
        bags[v] = Bag(v, tuple(sorted(sep+(v,))), sep, [], [])
        order.append(v)
    rank = {v: i for i, v in enumerate(order)}
    for scope, table in tables:
        bags[min(scope, key=rank.get)].local.append((scope, table))
    for v in order:
        bag = bags[v]
        if bag.separator:
            bag.parent = min(bag.separator, key=rank.get)
            parent = bags[bag.parent]
            audit(set(bag.separator) <= set(parent.scope), 'separator missing from parent')
            parent.children.append(v)
    return order, bags, dict(order=order, induced_width=width, rows=peak, forward_cells=total,
                             message_cells=sum_sep, components=sum(b.parent is None for b in bags.values()))


def lift(table, scope, bag):
    """Broadcast in sorted scope order. No numerical conversion."""
    return table.reshape(
        tuple(table.shape[scope.index(i)] if i in scope else 1 for i in bag))


def project(a, scope, onto):
    return np.asarray(a.sum(axis=tuple(i for i, v in enumerate(scope) if v not in onto),
                            dtype=object), dtype=object)


def multiply(bag, bags, cards):
    shape = tuple(cards[i] for i in bag.scope)
    factors = bag.local + [(bags[j].separator, bags[j].message) for j in bag.children]
    # Start with smaller tables. Broadcasting keeps missing axes implicit.
    value = np.asarray(g.mpz(1), dtype=object)
    for scope, table in sorted(factors, key=lambda q: q[1].size):
        value = np.multiply(value, lift(table, scope, bag.scope), dtype=object)
    return np.broadcast_to(value, shape)


def exact(cards, order, bags, query):
    z = g.mpz(1)
    for v in order:
        b = bags[v]
        b.message = project(multiply(b, bags, cards), b.scope, b.separator)
        if b.parent is None:
            z *= b.message.item()
    audit(z > 0, 'nonpositive partition')
    # A focused request pays the full forward sum. Reverse work covers the
    # requested variables and every ancestor needed to normalize their bags.
    needed = set(query)
    for v in order:
        parent = bags[v].parent
        if v in needed and parent is not None:
            needed.add(parent)
    points, reverse_cells, divisions = {}, 0, 0
    for v in reversed(order):
        if v not in needed:
            continue
        b = bags[v]
        target = np.asarray(z, dtype=object) if b.parent is None else b.numerator
        outside = np.asarray(np.floor_divide(target, b.message, dtype=object), dtype=object)
        audit(np.all(outside * b.message == target), 'inexact separator division')
        divisions += outside.size
        joint = np.asarray(np.multiply(multiply(b, bags, cards),
                           lift(outside, b.separator, b.scope), dtype=object), dtype=object)
        reverse_cells += joint.size
        if v in query:
            row = project(joint, b.scope, (v,))
            audit(len(row) == cards[v] and min(row) > 0 and sum(row) == z, 'invalid marginal')
            points[str(v)] = [str(g.mpq(x, z)) for x in row]
        for j in b.children:
            if j in needed:
                bags[j].numerator = project(joint, b.scope, bags[j].separator)
        del joint, outside
        b.numerator = None
    return z, points, dict(reverse_cells=reverse_cells, reverse_bags=len(needed),
                           exact_separator_divisions=divisions)


def solve(path, variables='all', max_rows=1 << 20, max_total=1 << 24, table_mib=768):
    start = monotonic()
    path = Path(path)
    ev_path = Path(str(path)+'.evid')
    record = dict(model=str(path), method='integer_minfill', max_rows=max_rows,
                  max_total=max_total, table_mib=table_mib)
    try:
        require(path.stat().st_size <= MAX_BYTES, 'source file too large')
        require(not ev_path.exists() or ev_path.stat().st_size <= MAX_BYTES, 'evidence too large')
        raw = path.read_bytes()
        ev = ev_path.read_bytes() if ev_path.exists() else b'0'
        record['binding'] = dict(model_sha256=sha256(raw).hexdigest(), evidence_sha256=sha256(ev).hexdigest())
        cards, fixed, free, tables, scale, bits, source_bytes = parse(raw, ev)
        if variables == 'all':
            query = free
        else:
            query = list(map(int, variables.split(',') if isinstance(variables, str) else variables))
            require(query and len(query) == len(set(query)) and set(query) <= set(free), 'query variables')
        record.update(n=len(cards), cards=cards, evidence=fixed, variables=query,
                      full_rows=str(prod(g.mpz(cards[i]) for i in free)), integer_bits_bound=bits)
        order, bags, work = plan(cards, free, tables, max_rows, max_total)
        # A product or sum over a subset of factors and sites cannot exceed
        # prod_f max F_f * prod_i card_i on these positive integer tables.
        estimated = source_bytes + (2*work['message_cells']+4*work['rows']+
                       sum(cards[i] for i in query))*(112+(bits+7)//8)
        record.update(work, estimated_table_bytes=estimated)
        require(estimated <= table_mib << 20, 'estimated table storage')
        z, points, back = exact(cards, order, bags, set(query))
        record.update(back, status='EXACT', positive_mass_witness=True,
                      clamped_weight=str(scale*z), points=points)
    except (ValueError, StopIteration, ZeroDivisionError, OverflowError, UnicodeError, OSError) as exc:
        record.update(status='REFUSED', reason=str(exc) or 'truncated input')
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    record.update(elapsed_s=monotonic()-start, peak_rss_kib=peak//1024 if sys.platform == 'darwin' else peak)
    return record


def self_test():
    """Exact differential checks on hand-built and randomized local fixtures."""
    from fractions import Fraction as F
    from random import Random
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as tmp:
        path = Path(tmp)/'tiny.uai'
        ep = Path(str(path)+'.evid')

        def write(cards, factors, evidence):
            rows = ['MARKOV', str(len(cards)), ' '.join(map(str, cards)), str(len(factors))]
            for axes, _ in factors:
                rows.append(' '.join(map(str, (len(axes), *axes))))
            for _, table in factors:
                rows.extend((str(len(table)), ' '.join(table)))
            path.write_text('\n'.join(rows)+'\n')
            ep.write_text(' '.join(map(str, [len(evidence), *(x for p in evidence.items() for x in p)]))+'\n')

        def compare(cards, factors, evidence):
            # This reference uses the generated table values directly. No UAI
            # parsing, slicing, integerization, graph order or message reuse.
            write(cards, factors, evidence)
            full = solve(path)
            audit(full['status'] == 'EXACT', full)
            free = [v for v in range(len(cards)) if v not in evidence]
            domains = [[evidence[v]] if v in evidence else range(k) for v, k in enumerate(cards)]
            counts = {v: [F(0)] * cards[v] for v in free}
            source = [(s, list(map(F, t))) for s, t in factors]
            z = F(0)
            for x in product(*domains):
                mass = F(1)
                for s, t in source:
                    p = 0
                    for i in s:
                        p = p*cards[i]+x[i]
                    mass *= t[p]
                z += mass
                for v in free:
                    counts[v][x[v]] += mass
            audit(F(full['clamped_weight']) == z, 'partition disagreement')
            audit(full['points'] == {str(v): [str(m/z) for m in row] for v, row in counts.items()},
                  'enumeration disagreement')
            if not free:
                return full, None
            sub = solve(path, [free[-1]])
            audit(sub['status'] == 'EXACT' and sub['clamped_weight'] == full['clamped_weight']
                  and sub['points'] == {str(free[-1]): full['points'][str(free[-1])]},
                  'focus disagreement')
            return full, sub

        def decorated():
            # Six dense four-state variables, each touching a frustrated
            # ternary triangle. Pair preferences s->a and s->b differ by a
            # rotation, while the third edge strongly prefers a=b.
            cards = [4]*6 + [3]*12
            pairs = list(combinations(range(6), 2))
            factors = []
            for i, j in pairs:
                factors.append(((i, j), [str(1+((i+1)*(a+1)+(j+2)*(b+1)+a*b)%7)
                                         for a, b in product(range(4), repeat=2)]))
            for i in range(6):
                u, v = 6+2*i, 7+2*i
                factors.extend([((u, i), ['1001' if a == (s+i)%3 else '1'
                                          for a, s in product(range(3), range(4))]),
                                ((i, v), ['701' if b == (s+i+1)%3 else '2'
                                          for s, b in product(range(4), range(3))]),
                                ((v, u), ['901' if a == b else '1'
                                          for b, a in product(range(3), repeat=2)])])
            core = []
            for x in product(range(4), repeat=6):
                w = prod(1+((i+1)*(x[i]+1)+(j+2)*(x[j]+1)+x[i]*x[j])%7 for i, j in pairs)
                core.append((x, w))
            core_z = sum(w for _, w in core)
            prior = [[F(sum(w for x, w in core if x[i] == s), core_z) for s in range(4)]
                     for i in range(6)]
            summaries = []
            for fixed in ({}, {6: 2, 15: 1}):
                write(cards, factors, fixed)
                # Collapse the ternary pairs by summing their nine assignments
                # for every core state. Enumerate the dense core directly.
                weights = {}
                for i in range(6):
                    u, v = 6+2*i, 7+2*i
                    for s in range(4):
                        w = [((1001 if a == (s+i)%3 else 1)
                              * (701 if b == (s+i+1)%3 else 2)
                              * (901 if a == b else 1), a, b)
                             for a, b in product(range(3), repeat=2)
                             if fixed.get(u, a) == a and fixed.get(v, b) == b]
                        weights[i, s] = sum(t[0] for t in w), w
                counts = [[0]*k for k in cards]
                z = 0
                for x, w in core:
                    mass = w*prod(weights[i, s][0] for i, s in enumerate(x))
                    z += mass
                    for i, s in enumerate(x):
                        counts[i][s] += mass
                for i in range(6):
                    for s in range(4):
                        normalizer, triples = weights[i, s]
                        outside, rem = divmod(counts[i][s], normalizer)
                        audit(rem == 0, 'triangle compression')
                        for w, a, b in triples:
                            counts[6+2*i][a] += outside*w
                            counts[7+2*i][b] += outside*w
                exact_points = {str(i): [str(F(c, z)) for c in row]
                                for i, row in enumerate(counts) if i not in fixed}
                for request in ('all', [0, 7, 17]):
                    result = solve(path, request)
                    expected = exact_points if request == 'all' else {
                        str(i): exact_points[str(i)] for i in request}
                    audit(result.get('points') == expected and result['clamped_weight'] == str(z),
                          'decorated core discrepancy')
                change = max(abs(F(counts[i][s], z)-prior[i][s]) for i in range(6) for s in range(4))
                audit(bool(change) == bool(fixed), 'evidence ceased to affect the hidden core')
                summaries.append(dict(fixed=fixed, full_rows=result['full_rows'], reduced_rows=len(core),
                                      peak_bag=result['rows'], max_core_change=float(change),
                                      exact_coordinates=sum(map(len, exact_points.values())), focused=10))
            return summaries

        triangles = decorated()
        rng = Random(450101)
        cards = [2, 3, 2, 2, 3, 3, 2, 2, 3, 2]
        scopes = [*combinations(range(4), 2), (4, 1), (4, 5), (5, 6), (6, 4),
                  (6, 7), (8, 9), (3, 2)]
        factors = [((), ['2/9']), ((0,), ['1.25', '3e-2']), ((8,), ['+1', '2', '4/3'])]
        for i, j in scopes:
            factors.append(((i, j), [str(1001 if a == b else 1 + a + 3*b)
                                    for a in range(cards[i]) for b in range(cards[j])]))
        full, sub = compare(cards, factors, {})
        conditioned, _ = compare(cards, factors, {2: 1, 5: 0})
        audit(full['components'] == 2 and full['induced_width'] == 3, 'mixed structure')
        audit(sub['reverse_cells'] < full['reverse_cells'], 'no reverse savings')
        rejected = [solve(path, [2]), solve(path, [1, 1]), solve(path, max_rows=1),
                    solve(path, max_total=1), solve(path, table_mib=0)]
        for malformed in ('0', '-1', '1/0', 'NaN'):
            write([2], [((0,), ['1', malformed])], {0: 0})
            rejected.append(solve(path))
        audit(all(a['status'] == 'REFUSED' and 'points' not in a for a in rejected), 'refusal failure')
        compare([2, 2], [], {0: 1, 1: 1})
        compare([2, 3, 1], [], {})
        for _ in range(80):
            n = rng.randrange(2, 8)
            k = [rng.choice((1, 2, 2, 3, 4)) for _ in range(n)]
            tables = []
            for _ in range(rng.randrange(23)):
                s = tuple(rng.sample(range(n), rng.choice((0, 1, 2, 2, 2))))
                tables.append((s, [f'{rng.randrange(1,20)}/{rng.randrange(1,15)}'
                                   for _ in range(prod(k[i] for i in s))]))
            fixed = {i: rng.randrange(k[i]) for i in range(n) if rng.random() < .3}
            compare(k, tables, fixed)
        # A large exact contrast with a known total. Every transition is
        # bistochastic on three states with nontrivial off-diagonal support.
        n = 193
        table = ['998/1000' if i == j else '1/1000' for i in range(3) for j in range(3)]
        write([3]*n, [((i, i+1), table) for i in range(n-1)], {})
        chain = solve(path)
        audit(chain['status'] == 'EXACT' and chain['clamped_weight'] == '3'
              and chain['points'] == {str(i): ['1/3']*3 for i in range(n)}, 'long chain')
        return dict(status='PASS', enumerated=84, refusals=len(rejected), triangles=triangles,
                    mixed=dict(width=full['induced_width'], components=full['components'],
                               full_rows=full['full_rows'], max_bag=full['rows'],
                               conditioned_max_bag=conditioned['rows'],
                               reverse_all=full['reverse_cells'], reverse_focus=sub['reverse_cells']),
                    chain=dict(n=n, rows=chain['rows'], coordinates=n*3, clamped_weight=chain['clamped_weight']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path, nargs='?')
    parser.add_argument('--variables', '--query', default='all')
    parser.add_argument('--max-rows', type=int, default=1 << 20)
    parser.add_argument('--max-total', type=int, default=1 << 24)
    parser.add_argument('--table-mib', type=int, default=768)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        result = self_test()
    elif args.model:
        result = solve(args.model, args.variables, args.max_rows, args.max_total, args.table_mib)
    else:
        parser.error('provide a model or --self-test')
    line = json.dumps(result, separators=(',', ':'))
    if args.output:
        args.output.write_text(line+'\n')
    else:
        print(line)
