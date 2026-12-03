"""Exact local conditional envelopes and marginal-box bound propagation.

For a positive pairwise model, each singleton marginal is the expectation of
its full conditional. Factorwise extrema bound the conditional odds. Fixing
one neighbour tightens these extrema, and a linear programme over that
neighbour's already-valid marginal box tightens the marginal. The LP is solved
exactly by filling a box-simplex in coefficient order. No independence or
mixing claim is used. Cyclic propagation is sound by induction from the initial
uniform bounds; convergence is not required. This is a bounded instance of
classical bound propagation, not a novelty claim.

Only unary hard zeros are currently admitted. After evidence restriction and
unary-zero removal, every retained pair entry must be strictly positive. This
proves a global Cartesian positive-mass witness, including unrelated components.
No normalizer, floating logarithm, sampler, or approximate state deletion is
needed. Returned Fractions are enclosures, not publication-ready point answers.

Admission charges are conservative Python workspace estimates, not an RSS
measurement. Borrowed source values belong to the caller. Every rational
operation admits its unreduced bit growth and temporary workspace first.
"""
from __future__ import annotations

from fractions import Fraction as F
from functools import cmp_to_key
from itertools import product
import time

VERSION = "conditional-box-propagation-1"
MAX_BITS = 65536
MAX_ENTRIES = 1 << 20
ZERO, ONE = F(0), F(1)


class Refused(Exception):
    def __init__(self, kind, reason):
        self.kind, self.reason = kind, reason
        super().__init__(reason)


def _fraction_bytes(x):
    # Fraction object + two arbitrary-precision integer objects, rounded up.
    return 128 + 8 * ((abs(x.numerator).bit_length() + 29) // 30 +
                      (x.denominator.bit_length() + 29) // 30)


class _Budget:
    def __init__(self, deadline, memory_bytes, max_bits, max_entries, arithmetic=None):
        self.deadline = deadline
        self.cap = memory_bytes
        self.max_bits = max_bits
        self.max_entries = max_entries
        self.live = self.peak = self.entries = self.peak_entries = 0
        self.operations = self.polls = 0
        self.rational = None if arithmetic is None else arithmetic.value

    def poll(self):
        self.polls += 1
        if self.deadline is not None and time.monotonic() >= self.deadline:
            raise Refused("DEADLINE", "local conditional allowance expired")

    def allocate(self, size, entries=0):
        self.poll()
        if size < 0 or entries < 0:
            raise AssertionError("negative reservation")
        if self.live + size > self.cap or self.entries + entries > self.max_entries:
            raise Refused("MEMORY", "conditional workspace admission")
        self.live += size; self.entries += entries
        self.peak = max(self.peak, self.live)
        self.peak_entries = max(self.peak_entries, self.entries)

    def hold(self, x):
        self.allocate(_fraction_bytes(x))
        return x

    def value(self, x):
        self.poll()
        if isinstance(x, bool) or not isinstance(x, (int, F)):
            raise Refused("INVALID_MODEL", "exact rational source values required")
        if isinstance(x, int):
            if abs(x).bit_length() > self.max_bits:
                raise Refused("BITS", "source integer bit limit")
            self.allocate(144 + 8 * ((abs(x).bit_length() + 29) // 30))
            x = F(x)
        if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > self.max_bits:
            raise Refused("BITS", "source rational bit limit")
        if x < 0:
            raise Refused("INVALID_MODEL", "negative factor entry")
        return x

    def _admit(self, a, b, kind):
        self.poll()
        an, ad = abs(a.numerator).bit_length(), a.denominator.bit_length()
        bn, bd = abs(b.numerator).bit_length(), b.denominator.bit_length()
        if kind in ("add", "sub"):
            nb, db = max(an + bd, bn + ad) + 1, ad + bd
        elif kind == "mul": nb, db = an + bn, ad + bd
        elif kind == "div": nb, db = an + bd, ad + bn
        else: nb, db = max(an + bd, bn + ad), 1
        if max(nb, db) > self.max_bits:
            raise Refused("BITS", "prospective rational operation exceeds bit limit")
        # Cover unreduced products, gcd work, result, and bounded scalar locals.
        scratch = 64 * (128 + 8 * ((nb + 29) // 30 + (db + 29) // 30))
        if self.live + scratch > self.cap:
            raise Refused("MEMORY", "rational temporary workspace admission")
        self.peak = max(self.peak, self.live + scratch)
        self.operations += 1

    def add(self, a, b): self._admit(a, b, "add"); return a + b if self.rational is None else self.rational(a) + self.rational(b)
    def sub(self, a, b): self._admit(a, b, "sub"); return a - b if self.rational is None else self.rational(a) - self.rational(b)
    def mul(self, a, b): self._admit(a, b, "mul"); return a * b if self.rational is None else self.rational(a) * self.rational(b)
    def div(self, a, b):
        if not b: raise Refused("INVALID_MODEL", "zero rational divisor")
        self._admit(a, b, "div"); return a / b if self.rational is None else self.rational(a) / self.rational(b)
    def cmp(self, a, b):
        self._admit(a, b, "cmp")
        return -1 if a < b else 1 if a > b else 0
    def min(self, a, b): return a if self.cmp(a, b) <= 0 else b
    def max(self, a, b): return a if self.cmp(a, b) >= 0 else b
    def sum(self, xs):
        out = ZERO
        for x in xs: out = self.add(out, x)
        return out

    def matrix(self, n, m):
        if n < 0 or m < 0 or (m and n > self.max_entries // m):
            raise Refused("MEMORY", "matrix addressability admission")
        self.allocate(64 + n * 64 + n * m * 8, n * m)
        return [[None] * m for _ in range(n)]

    def mark(self): return self.live, self.entries
    def release_to(self, mark):
        assert 0 <= mark[0] <= self.live and 0 <= mark[1] <= self.entries
        self.live, self.entries = mark


def _prepare(model, b):
    cards, ev = model["cards"], model.get("evidence", {})
    n = len(cards)
    if any(type(k) is not int or k < 1 for k in cards):
        raise Refused("INVALID_MODEL", "invalid cardinality")
    if any(type(v) is not int or type(a) is not int or not 0 <= v < n or not 0 <= a < cards[v]
           for v, a in ev.items()):
        raise Refused("INVALID_MODEL", "invalid evidence")
    b.allocate(2048 + n * 256 + sum(cards) * 8, sum(cards))
    unary = [[ONE] * k for k in cards]
    edges = {}; adj = [[] for _ in cards]
    for factor in model["factors"]:
        b.poll(); scope = factor["scope"]; values = factor["values"]
        b.allocate(256 + len(scope) * 128)
        if len(scope) != len(set(scope)) or any(type(v) is not int or not 0 <= v < n for v in scope):
            raise Refused("INVALID_MODEL", "invalid factor scope")
        expected = 1
        for v in scope:
            if expected > len(values) // cards[v]:
                raise Refused("INVALID_MODEL", "factor size mismatch")
            expected *= cards[v]
        if expected != len(values): raise Refused("INVALID_MODEL", "factor size mismatch")
        for x in values: b.value(x)
        free = tuple(v for v in scope if v not in ev)
        if len(free) > 2:
            raise Refused("INELIGIBLE", "conditioned factor arity exceeds two")
        edge = tuple(sorted(free)) if len(free) == 2 else None
        if edge is not None and edge not in edges:
            u, v = edge
            edges[edge] = b.matrix(cards[u], cards[v])
            b.allocate(192)
            adj[u].append(v); adj[v].append(u)
        # itertools.product materializes range pools, including owned ints.
        b.allocate(256 + sum(cards[v] for v in free) * 48)
        for assignment in product(*(range(cards[v]) for v in free)):
            b.poll(); index = 0; pos = 0
            for v in scope:
                a = ev[v] if v in ev else assignment[pos]
                if v not in ev: pos += 1
                index = index * cards[v] + a
            val = values[index]
            if not isinstance(val, F): val = b.value(val)
            if not free:
                if not val: raise Refused("ZERO_EVIDENCE", "zero conditioned scalar")
            elif len(free) == 1:
                v = free[0]; a = assignment[0]
                unary[v][a] = b.hold(b.mul(unary[v][a], val))
            else:
                a, c = assignment if free == edge else assignment[::-1]
                prior = edges[edge][a][c]
                edges[edge][a][c] = (val if isinstance(values[index], F) else b.hold(val)) if prior is None else b.hold(b.mul(prior, val))
    b.allocate(128 * n + sum(cards) * 48, sum(cards))
    domains = []
    for v, row in enumerate(unary):
        domain = []
        if v in ev: domain.append(ev[v])
        else:
            for a, value in enumerate(row):
                b.poll()
                if value: domain.append(a)
        domains.append(domain)
    if any(not domain for domain in domains):
        raise Refused("ZERO_EVIDENCE", "empty unary support")
    for (u, v), table in edges.items():
        for a in domains[u]:
            for c in domains[v]:
                b.poll()
                if not table[a][c]:
                    raise Refused("INELIGIBLE", "pairwise hard zero on unary-supported domains")
    for row in adj: row.sort()
    return cards, ev, unary, domains, edges, adj


def _pair(m, v, u, a, s):
    edges = m[4]
    return edges[v, u][a][s] if v < u else edges[u, v][s][a]


def _products(m, v, b, *, collect_extremes=True):
    unary, domains, adj = m[2], m[3], m[5]
    dom = domains[v]; k = len(dom)
    lower, upper = b.matrix(k, k), b.matrix(k, k)
    extremes = {}
    for ai, a in enumerate(dom):
        for ci, c in enumerate(dom):
            ratio = b.hold(b.div(unary[v][c], unary[v][a]))
            lower[ai][ci] = upper[ai][ci] = ratio
    for u in adj[v]:
        if collect_extremes:
            mn, mx = b.matrix(k, k), b.matrix(k, k)
        for ai, a in enumerate(dom):
            for ci, c in enumerate(dom):
                lo = hi = None
                for s in domains[u]:
                    ratio = b.div(_pair(m, v, u, c, s), _pair(m, v, u, a, s))
                    lo = ratio if lo is None else b.min(lo, ratio)
                    hi = ratio if hi is None else b.max(hi, ratio)
                if collect_extremes:
                    mn[ai][ci], mx[ai][ci] = b.hold(lo), b.hold(hi)
                lower[ai][ci] = b.hold(b.mul(lower[ai][ci], lo))
                upper[ai][ci] = b.hold(b.mul(upper[ai][ci], hi))
        if collect_extremes:
            extremes[u] = mn, mx
    return lower, upper, extremes


def _initial_reciprocal(m, v, b):
    unary, domains, adj = m[2], m[3], m[5]
    dom = domains[v]; k = len(dom)
    if not adj[v]:
        # Full-model _prepare has already proved positive Cartesian support.
        # An isolated variable therefore has its exact normalized unary row.
        b.allocate(128 + 16 * k)
        mass = b.sum(unary[v][a] for a in dom)
        row = [b.hold(b.div(unary[v][a], mass)) for a in dom]
        return row, list(row)

    lower, upper = b.matrix(k, k), b.matrix(k, k)
    for ai, a in enumerate(dom):
        b.poll()
        lower[ai][ai] = upper[ai][ai] = ONE
        for ci in range(ai + 1, k):
            ratio = b.hold(b.div(unary[v][dom[ci]], unary[v][a]))
            lower[ai][ci] = upper[ai][ci] = ratio
    for u in adj[v]:
        b.poll()
        for ai, a in enumerate(dom):
            for ci in range(ai + 1, k):
                c = dom[ci]; lo = hi = None
                for s in domains[u]:
                    ratio = b.div(_pair(m, v, u, c, s), _pair(m, v, u, a, s))
                    lo = ratio if lo is None else b.min(lo, ratio)
                    hi = ratio if hi is None else b.max(hi, ratio)
                lower[ai][ci] = b.hold(b.mul(lower[ai][ci], lo))
                upper[ai][ci] = b.hold(b.mul(upper[ai][ci], hi))
    # Positive reversed odds are reciprocal, swapping extrema. Apply this to
    # the complete products, so reverse pairs need no neighbor-state scans.
    # Propagation still uses _products' full per-neighbor extrema contract.
    for ai in range(k):
        b.poll()
        for ci in range(ai + 1, k):
            lower[ci][ai] = b.hold(b.div(ONE, upper[ai][ci]))
            upper[ci][ai] = b.hold(b.div(ONE, lower[ai][ci]))
    b.allocate(128 + 16 * k)
    return ([b.hold(b.div(ONE, b.sum(row))) for row in upper],
            [b.hold(b.div(ONE, b.sum(row))) for row in lower])


def _initial(m, v, b):
    mark = b.mark()
    try:
        return _initial_reciprocal(m, v, b)
    except Refused as exc:
        if exc.kind != "BITS":
            raise
    # Leave the exception scope first: its traceback owned the failed helper's
    # matrices/rows. No partial row has escaped or been committed. Reclaim only
    # that arena, keeping trial operations, polls and peak charges recorded.
    b.release_to(mark)
    b.poll()
    # Different exact representations can have different prospective bit
    # growth. Try the previous construction once at the original limits.
    lower, upper, _ = _products(m, v, b, collect_extremes=False)
    b.allocate(128 + 16 * len(lower))
    return ([b.hold(b.div(ONE, b.sum(row))) for row in upper],
            [b.hold(b.div(ONE, b.sum(row))) for row in lower])


def _box_lp(coefficients, lower, upper, b, maximize=False):
    """Exact LP on {p: lower <= p <= upper, sum(p)=1}."""
    b.allocate(64 + len(coefficients) * 32)
    order = sorted(range(len(coefficients)), key=cmp_to_key(
        lambda i, j: (-1 if maximize else 1) * b.cmp(coefficients[i], coefficients[j])))
    value = b.sum(b.mul(c, p) for c, p in zip(coefficients, lower))
    room = b.sub(ONE, b.sum(lower))
    if room < 0: raise Refused("CONFLICT", "marginal lower box outside simplex")
    for s in order:
        cap = b.sub(upper[s], lower[s])
        if cap < 0: raise Refused("CONFLICT", "empty marginal interval")
        take = b.min(room, cap)
        value = b.add(value, b.mul(coefficients[s], take)); room = b.sub(room, take)
        if not room: break
    if room: raise Refused("CONFLICT", "marginal upper box outside simplex")
    return value


def _narrow_enough(box, epsilon, b):
    return all(b.cmp(b.sub(h, l), epsilon) <= 0 for l, h in zip(*box))


def _conditional_update(m, v, previous, current, b, epsilon, state):
    lower, upper, extremes = _products(m, v, b)
    dom = m[3][v]; k = len(dom)
    b.allocate(128 + 16 * k)
    lo, hi = list(current[0]), list(current[1])
    for u in m[5][v]:
        if u not in previous: continue
        mn, mx = extremes[u]; ud = m[3][u]
        lc, hc = b.matrix(k, len(ud)), b.matrix(k, len(ud))
        for ai, a in enumerate(dom):
            for si, s in enumerate(ud):
                nl = nu = ZERO
                for ci, c in enumerate(dom):
                    ratio = b.div(_pair(m, v, u, c, s), _pair(m, v, u, a, s))
                    nl = b.add(nl, b.mul(b.div(lower[ai][ci], mn[ai][ci]), ratio))
                    nu = b.add(nu, b.mul(b.div(upper[ai][ci], mx[ai][ci]), ratio))
                lc[ai][si] = b.hold(b.div(ONE, nu)); hc[ai][si] = b.hold(b.div(ONE, nl))
        ul, uh = previous[u]
        b.allocate(128 + 16 * k)
        newlo, newhi = [], []
        for a in range(k):
            newlo.append(b.hold(b.max(lo[a], _box_lp(lc[a], ul, uh, b))))
            newhi.append(b.hold(b.min(hi[a], _box_lp(hc[a], ul, uh, b, True))))
            if b.cmp(newlo[-1], newhi[-1]) > 0:
                raise Refused("CONFLICT", "conditional intersection empty")
        lo, hi = newlo, newhi
        state["active"][v] = (lo, hi)
        if v in state["requested"]: _commit(m, v, (lo, hi), state, b)
        state["stats"]["conditional_neighbor_updates"] += 1
        if _narrow_enough((lo, hi), epsilon, b): break
    return lo, hi


def _commit(m, v, box, state, b):
    """Reserve the durable row before allocation; replace it atomically."""
    cards, ev, _, domains = m[:4]
    # Conservative separate ownership of the returned references and values.
    # Computation-arena charges stay held until _run unwinds, including refusals.
    charge = 136 + cards[v] * 72 + sum(_fraction_bytes(x) for side in box for x in side)
    b.allocate(charge, cards[v])
    row = [(ZERO, ZERO)] * cards[v]
    for i, a in enumerate(domains[v]): row[a] = (box[0][i], box[1][i])
    prior = state["output_charges"].get(v, 0)
    state["bounds"][v] = row
    state["output_charges"][v] = charge
    state["output_live"] += charge - prior
    if state.get('on_bounds') is not None:
        state['on_bounds'](v,row)


def _run(model, targets, b, state, twice_epsilon, max_passes):
    m = _prepare(model, b)
    state["positive_mass_witness"] = True
    state["stats"]["positive_cartesian_witness"] = True
    cards, ev, unary, domains, edges, adj = m
    state["stats"].update(active_states=sum(map(len, domains)), removed_unary_states=sum(cards)-sum(map(len, domains)), pair_edges=len(edges))
    b.allocate(512 + len(cards) * 256)
    requested = set(targets)
    state["requested"] = requested
    from ...planning.conditional import compile_conditional
    program = compile_conditional(domains,adj,ev,targets,max_passes,poll=b.poll,reserve=b.allocate)
    program.bind(domains,adj,ev,targets,max_passes)
    state['stats']['computation_plan'] = program.record()
    for v in targets:
        if v in ev:
            _commit(m, v, ([ONE], [ONE]), state, b)
    def done():
        return all(v in ev or (v in state["active"] and _narrow_enough(state["active"][v], twice_epsilon, b)) for v in targets)
    if done(): return
    b.allocate(64 + len(program.initial) * 80)
    for v in program.initial:
        b.poll()
        box = _initial(m, v, b)
        b.allocate(128 + len(domains[v]) * 16)
        for side in box:
            for value in side: b.hold(value)
        state["active"][v] = box
        state["stats"]["initial_variables"] += 1
        if v in requested: _commit(m, v, box, state, b)
        if done(): return
    for pass_index in range(max_passes):
        b.allocate(256 + len(state["active"]) * 72)
        previous = dict(state["active"])
        # Only helpers within the remaining dependency radius can influence
        # the requested final boxes. The shared plan supplies those updates.
        changed = False
        b.allocate(64 + len(program.initial) * 80)
        for v in program.sweeps[pass_index]:
            if v not in previous: continue
            if _narrow_enough(previous[v], twice_epsilon, b): continue
            b.poll()
            updated = _conditional_update(m, v, previous, state["active"][v], b, twice_epsilon, state)
            changed |= updated != previous[v]
            # Charge the active-box container; the arena still owns its values.
            b.allocate(128 + len(domains[v]) * 160)
            for side in state["active"][v]:
                for value in side: b.hold(value)
            if done(): return
        state["stats"]["completed_passes"] = pass_index + 1
        if not changed: break


def solve(model, queries=None, *, deadline=None, memory_bytes=64 << 20,
          epsilon=F(1, 200), max_passes=1, max_bits=MAX_BITS,
          max_entries=MAX_ENTRIES, arithmetic=None, on_bounds=None):
    """Return exact original-variable boxes and a global positive-mass witness.

    queries is None or original (variable,state) pairs. Whole state rows are
    computed for selected variables. Local expiry retains completed valid boxes;
    the caller still owns the absolute request publication deadline and points.
    """
    b = _Budget(deadline, memory_bytes, max_bits, max_entries, arithmetic=arithmetic)
    state = dict(bounds={}, active={}, output_charges={}, output_live=0, positive_mass_witness=False,on_bounds=on_bounds,
                 stats=dict(initial_variables=0, conditional_neighbor_updates=0,
                            completed_passes=0, positive_cartesian_witness=False))
    kind, reason = "BOUNDS", None
    try:
        b.poll()
        if type(memory_bytes) is not int or memory_bytes < 1 or type(max_bits) is not int or max_bits < 2 or type(max_entries) is not int or max_entries < 1:
            raise Refused("INVALID_MODEL", "invalid resource contract")
        if type(max_passes) is not int or not 0 <= max_passes <= 3:
            raise Refused("INVALID_MODEL", "max_passes must be in 0..3")
        eps = b.value(epsilon)
        if not 0 < eps <= 1: raise Refused("INVALID_MODEL", "invalid epsilon")
        cards = model["cards"]
        if queries is None:
            b.allocate(128 + len(cards) * 48)
            targets = [v for v in range(len(cards)) if v not in model.get("evidence", {})]
        else:
            b.allocate(256 + len(queries) * 192)
            seen = set(); targets = []
            for q in queries:
                b.poll()
                if len(q) != 2 or any(type(x) is not int for x in q): raise Refused("INVALID_MODEL", "invalid query")
                v, a = q
                if not 0 <= v < len(cards) or not 0 <= a < cards[v] or (v, a) in seen:
                    raise Refused("INVALID_MODEL", "invalid or duplicate query")
                seen.add((v, a))
                if v not in targets: targets.append(v)
        _run(model, targets, b, state, b.mul(F(2), eps), max_passes)
    except Refused as error:
        kind, reason = error.kind, error.reason
        if kind in ("INELIGIBLE", "INVALID_MODEL", "ZERO_EVIDENCE", "CONFLICT"):
            state["bounds"].clear(); state["output_charges"].clear(); state["output_live"] = 0
            state["positive_mass_witness"] = False
    except (KeyError, TypeError, ValueError, IndexError) as error:
        kind, reason = "INVALID_MODEL", str(error)[:200]
        state["bounds"].clear(); state["output_charges"].clear(); state["output_live"] = 0
        state["positive_mass_witness"] = False
    # _run has unwound: its source copies and temporary arenas are no longer
    # owned. Keep only returned rows; helpers and earlier boxes are released.
    state.pop("active", None)
    state.pop('on_bounds', None)
    state.pop("requested", None)
    output_bytes = state.pop("output_live")
    charged_rows = state.pop("output_charges")
    assert output_bytes == sum(charged_rows.values()) and output_bytes <= b.live
    b.live = output_bytes
    state["stats"].update(workspace_peak_bytes=b.peak, retained_output_bytes=output_bytes,
                          workspace_live_bytes=0, ledger_live_bytes=b.live,
                          ledger_identity=b.live == output_bytes,
                          peak_entries=b.peak_entries, rational_operations=b.operations,
                          clock_polls=b.polls, requested_passes=max_passes,
                          admission_scope="conservative owned workspace estimates; borrowed source excluded; not measured RSS")
    state.update(version=VERSION, status=kind, refusal=reason)
    state['stats']['rational_arithmetic'] = 'fractions.Fraction' if arithmetic is None else arithmetic.name
    return state
