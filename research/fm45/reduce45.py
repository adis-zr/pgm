"""Exact elimination and conditional query recovery for positive pairwise laws.

The input is the evidence slice returned by FM44 geometry.read. Order and all
axes use original variable ids. The scale only accounts for this transformation.
The caller owns any constants removed by slicing and the overall deadline.

At v, sum W(v,B) over v to obtain S(B), update the factor on B and keep
D_v(v|B) = W/S. Keep B a clique, even if its numerical factor is constant.
A live query decoder involving v therefore has every other argument in B.
Its new boundary after integrating v is contained in B and has size at most
two. The reverse pass shares these compositions via joint conditional pair
messages. Multiplying two singleton marginals in this pass would be incorrect.
"""
from collections import Counter, defaultdict
from fractions import Fraction as F
from math import prod
from operator import index
import sys

import numpy as np

# Experimental per-request bounds. Exceeding one retains a larger exact graph.
_MAX_BITS = 4096
_MAX_LOCAL = 512_000
_MAX_REVERSE = 512_000
_ZERO = F(0)
_ONE = F(1)


class _Guard(Exception):
    pass


def _bits(x):
    return max(x.numerator.bit_length(), x.denominator.bit_length())


def _safe(x):
    if _bits(x) > _MAX_BITS:
        raise _Guard("fraction_bits")
    return x


def _prepare(k, free, tabs, query):
    ids = tuple(sorted(map(index, free)))
    selected = set(map(index, query))
    if (not ids or len(set(ids)) != len(ids) or not selected.issubset(ids)
            or any(i < 0 or i >= len(k) or not 2 <= k[i] <= 16 for i in ids)):
        raise ValueError("invalid free variables, query or cardinalities")
    graph = {i: set() for i in ids}
    work = {}
    for scope, table in tabs.items():
        if (len(scope) not in (1, 2) or tuple(sorted(set(scope))) != scope
                or any(i not in graph for i in scope)):
            raise ValueError("invalid pairwise scope")
        if not isinstance(table, np.ndarray) or table.shape != tuple(k[i] for i in scope):
            raise ValueError("invalid factor shape")
        # Accept exact integer tables too, never floating approximations.
        converted = None
        for t, x in enumerate(table.flat):
            if not isinstance(x, F):
                if not isinstance(x, (int, np.integer)):
                    raise ValueError("expected rational factor")
                if converted is None:
                    converted = table.astype(object)
                x = converted.flat[t] = F(int(x))
            if x.numerator <= 0:
                raise ValueError("non-positive factor")
        work[scope] = table if converted is None else converted
        if len(scope) == 2:
            i, j = scope
            graph[i].add(j)
            graph[j].add(i)
    if any((i,) not in work for i in ids):
        raise ValueError("missing unary factor")
    return ids, selected, graph, work


def _step(k, v, boundary, work, scale):
    """Prepare one elimination without modifying work until all guards pass."""
    shape = tuple(k[i] for i in boundary)
    D = np.empty(shape + (k[v],), object)
    C = np.empty(shape, object)
    pairs = [work[v, i].T if v < i else work[i, v] for i in boundary]
    existing = work.get(boundary)
    for b in np.ndindex(shape):
        total = _ZERO
        for a, unary in enumerate(work[v,]):
            z = _safe(unary)
            for j, f in enumerate(pairs):
                z = _safe(z * _safe(f[b[j], a]))
            D[b + (a,)] = z
            total = _safe(total + z)
        for a in range(k[v]):
            D[b + (a,)] = _safe(D[b + (a,)] / total)
        C[b] = total if existing is None else _safe(total * _safe(existing[b]))
    h = max(C.flat)
    new_scale = scale * h
    digits = sys.get_int_max_str_digits()
    if _bits(new_scale) > min(12000, 3 * digits if digits else 12000):
        raise _Guard("scale_bits")
    for b in np.ndindex(shape):
        C[b] = _safe(C[b] / h)
    return C, D, new_scale


def _recover(k, steps, selected):
    """Contract each required local reverse law once, sharing pair messages."""
    eliminated = {v for v, *_ in steps}
    # For each needed scope, the first eliminated member produces its law.
    targets = defaultdict(set)
    pos = {v: j for j, (v, *_) in enumerate(steps)}
    for i in selected & eliminated:
        targets[i].add((i,))
    deps = {}
    for v, B, *_ in steps:
        if v not in targets:
            continue
        U = tuple(i for i in B if i in eliminated)
        deps[v] = U
        if U:
            targets[min(U, key=pos.get)].add(U)
    uses = Counter(deps.values())
    messages, out = {}, {}
    cells = 0
    for v, B, D, *_ in reversed(steps):
        if v not in targets:
            continue
        U = deps[v]
        if not U:
            # B consists exclusively of retained variables (possibly none).
            R, rows = B, {(v,): D}
        else:
            R, conditional = messages[U]
            if len(R) > 2 or not set(B).issubset(R + U):
                raise ArithmeticError("separator clique invariant")
            rshape = tuple(k[i] for i in R)
            ushape = tuple(k[i] for i in U)
            cells += prod(rshape) * prod(ushape) * k[v] * len(targets[v])
            if cells > _MAX_REVERSE:
                raise _Guard("decoder_work")
            rows = {s: np.full(rshape + tuple(k[i] for i in s), _ZERO, object)
                    for s in targets[v]}
            for r in np.ndindex(rshape):
                state = dict(zip(R, r))
                for u in np.ndindex(ushape):
                    state.update(zip(U, u))
                    p = conditional[r + u]
                    local = D[tuple(state[i] for i in B)]
                    for a, w in enumerate(local):
                        state[v] = a
                        mass = _safe(p * w)
                        for s, table in rows.items():
                            key = r + tuple(state[i] for i in s)
                            table[key] = _safe(table[key] + mass)
            uses[U] -= 1
            if not uses[U]:
                del messages[U]
        for s, row in rows.items():
            if uses[s]:
                messages[s] = (R, row)
            if s == (v,) and v in selected:
                out[v] = (R, row)
    if set(out) != selected & eliminated or messages:
        raise ArithmeticError("decoder inventory")
    return dict(sorted(out.items())), cells, len(deps)


def reduce(k, free, tabs, query, limit=None):
    """Return (retained, factors, decoders, trace) for up to limit eliminations.

    The decoder for eliminated query i is (R, P) with P[r, a] the conditional
    probability of original state a given the retained variables at r on R.
    R contains zero to two sorted retained ids. Factors are treated as immutable.
    On untouched scopes the returned dictionary shares the original arrays.
    F(trace["scale"]) * Z_retained equals Z_input. No floating operations enter
    the elimination weights, normalizations, conditionals or scale.
    """
    ids, selected, graph, work = _prepare(k, free, tabs, query)
    cap = len(ids)-1 if limit is None else min(len(ids)-1, index(limit))
    if cap < 0:
        raise ValueError("negative elimination limit")
    scale = _ONE
    steps, skipped, rollback = [], [], []
    blocked = set()
    local_cells = 0
    while len(steps) < cap:
        eligible = []
        for i, nb in graph.items():
            if len(nb) > 2 or i in blocked:
                continue
            B = tuple(sorted(nb))
            fill = len(B) == 2 and B not in work
            volume = prod(k[j] for j in B)
            eligible.append((len(B), fill, volume, i in selected, k[i], i, B))
        if not eligible:
            break
        _, fill, volume, _, _, v, B = min(eligible)
        local_cells += volume*k[v]
        if local_cells > _MAX_LOCAL:
            skipped.append({"v": v, "reason": "local_work"})
            break
        try:
            C, D, new_scale = _step(k, v, B, work, scale)
        except _Guard as err:
            blocked.add(v)
            skipped.append({"v": v, "reason": str(err)})
            continue
        old = {(v,): work.pop((v,))}
        for i in B:
            s = tuple(sorted((v, i)))
            old[s] = work.pop(s)
            graph[i].remove(v)
        del graph[v]
        if B:
            if B in work:
                old[B] = work[B]
            work[B] = C
        if fill:
            i, j = B
            graph[i].add(j)
            graph[j].add(i)
        steps.append((v, B, D, old, scale, fill))
        scale = new_scale

    # A failed large decoder cannot invalidate the retained prefix. Halving
    # bounds retries, and the empty prefix always has an empty decoder set.
    while True:
        try:
            decoders, reverse_cells, n_reverse = _recover(k, steps, selected)
            break
        except _Guard as err:
            keep = len(steps)//2
            rollback.append({"from": len(steps), "to": keep, "reason": str(err)})
            while len(steps) > keep:
                v, B, D, old, scale, fill = steps.pop()
                if B:
                    del work[B]
                work.update(old)

    order = [s[0] for s in steps]
    retained = sorted(set(ids) - set(order))
    trace = dict(order=order, scale=str(scale), n_eliminated=len(order),
                 steps=[dict(v=v, boundary=list(B), fill=fill) for v,B,_,_,_,fill in steps],
                 n_fills=sum(s[-1] for s in steps), local_cells=local_cells,
                 reverse_cells=reverse_cells, reverse_buckets=n_reverse,
                 skipped=skipped, rollback=rollback)
    return retained, work, decoders, trace
