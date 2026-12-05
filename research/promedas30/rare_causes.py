"""Deterministic two-cause summation with an independently bounded remainder.

This research executor consumes a source-bound query plan. It never assumes
that a small prior tail is a small posterior tail. All interval arithmetic uses
explicit MPFR rounding; all omitted configurations remain in the certificate.
See documentation/promedas30/THEORY.md for formulas, cost units and limitations.
"""
from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import time

import gmpy2 as G


class Refused(Exception):
    pass


def digest(x):
    return sha256(repr(x).encode()).hexdigest()


def poll(deadline):
    if time.monotonic() >= deadline:
        raise Refused('DEADLINE')


@dataclass(frozen=True)
class Family:
    n: int
    priors: tuple
    findings: tuple
    chains: tuple
    evidence: tuple
    source: str
    source_entries: int
    input_bits: int


def recognize(model, deadline=float('inf')):
    """Check original tables, with no dataset-name test or finding-count cap."""
    poll(deadline)
    cards, fs, ev = model['cards'], model['factors'], model.get('evidence', {})
    n = len(cards)
    source_entries = sum(len(f['values']) + len(f['scope']) for f in fs)
    input_bit_limit = 512 + (source_entries + n + 1).bit_length()
    if any(c != 2 for c in cards) or len(fs) != n:
        raise Refused('NOT_APPLICABLE: binary one-child-factor representation required')
    priors, gates, terminals, children, uses = {}, {}, {}, set(), Counter()
    maximum_bits = 1
    source = []
    for f in fs:
        poll(deadline)
        sc, vs = tuple(f['scope']), tuple(map(F, f['values']))
        if (not 1 <= len(sc) <= 3 or len(set(sc)) != len(sc)
                or any(type(v) is not int or not 0 <= v < n for v in sc)
                or len(vs) != 2 ** len(sc) or any(not 0 <= x <= 1 for x in vs)):
            raise Refused('NOT_APPLICABLE: malformed binary conditional table')
        maximum_bits = max(maximum_bits, *(max(x.numerator.bit_length(), x.denominator.bit_length()) for x in vs))
        if maximum_bits > input_bit_limit:
            raise Refused('INPUT_PRECISION: scalar exceeds the logarithmic input-width domain')
        child = sc[0]
        if child in children:
            raise Refused('NOT_APPLICABLE: repeated child')
        children.add(child); source.append((sc, vs))
        if len(sc) == 1:
            if sum(vs) != 1:
                raise Refused('NOT_APPLICABLE: unnormalized prior')
            priors[child] = vs
        elif len(sc) == 3:
            tp, th = vs[1], vs[2]
            z = (F(1), tp, th, tp * th)
            if vs != z + tuple(1 - x for x in z):
                raise Refused('NOT_APPLICABLE: non-noisy-OR gate')
            gates[child] = (sc[1], sc[2], th, tp); uses.update(sc[1:])
        else:
            a, b, c, d = vs
            if a + c != 1 or b + d != 1 or not 0 < a <= 1 or not 0 <= b <= a:
                raise Refused('NOT_APPLICABLE: unsupported terminal')
            terminals[child] = (sc[1], a, b / a); uses.update(sc[1:])
    if (children != set(range(n)) or not set(terminals) <= set(ev)
            or not set(ev) <= set(terminals) | set(priors)
            or any(type(a) is not int or a not in (0, 1) for a in ev.values())
            or any(ev[t] != 1 for t in terminals)):
        raise Refused('NOT_APPLICABLE: positive terminals and optional root evidence required')
    for root, prev, th, tp in gates.values():
        if root not in priors or not (prev in priors or prev in gates and tp == 0):
            raise Refused('NOT_APPLICABLE: unsupported gate parent')
    if any(uses[g] != 1 for g in gates) or any(uses[t] != 0 for t in terminals):
        raise Refused('NOT_APPLICABLE: shared accumulator or consumed terminal')
    seen, chains, findings = set(), [], []
    for y, (parent, leak, theta) in sorted(terminals.items()):
        poll(deadline)
        findings.append((y, leak))
        if parent in priors:
            chains.append(((None, parent, theta),)); continue
        if theta != 0:
            raise Refused('NOT_APPLICABLE: terminal accumulator inhibition')
        back, cur, base = [], parent, None
        while cur in gates:
            poll(deadline)
            if cur in seen:
                raise Refused('NOT_APPLICABLE: shared or cyclic chain')
            seen.add(cur)
            root, prev, th, tp = gates[cur]
            back.append((cur, root, th)); cur, base = prev, tp
        if cur not in priors:
            raise Refused('NOT_APPLICABLE: chain without independent root')
        chains.append(((None, cur, base),) + tuple(reversed(back)))
    if seen != set(gates):
        raise Refused('NOT_APPLICABLE: unconsumed accumulator')
    ident = digest((tuple(cards), tuple(source), tuple(sorted(ev.items()))))
    return Family(n, tuple((r, *ab) for r, ab in sorted(priors.items())),
                  tuple(findings), tuple(chains), tuple(sorted(ev.items())),
                  ident, source_entries, maximum_bits)


@dataclass(frozen=True)
class QueryPlan:
    source: str
    coordinates: tuple
    root_queries: tuple
    prefixes: tuple  # (finding index, prefix length, requested gate variables)
    precision: int
    size: int
    endpoint_operation_bound: int
    fingerprint: str = ''

    def identity(self):
        return (self.source, self.coordinates, self.root_queries, self.prefixes,
                self.precision, self.size, self.endpoint_operation_bound)

    def validate(self, f):
        if self.source != f.source or self.fingerprint != digest(self.identity()):
            raise ValueError('query plan/source identity differs')
        coords = self.coordinates
        if (len(set(coords)) != len(coords)
                or any(len(q) != 2 or any(type(x) is not int for x in q)
                       or not 0 <= q[0] < f.n or q[1] not in (0, 1) for q in coords)):
            raise ValueError('invalid original query coordinates')
        wanted = {v for v, _ in coords}; roots = {r for r, _, _ in f.priors}
        if self.root_queries != tuple(sorted(wanted & roots)):
            raise ValueError('root recovery inventory differs')
        recovered = set(self.root_queries) | (wanted & dict(f.evidence).keys())
        seen = set()
        for j, length, targets in self.prefixes:
            if type(j) is not int or not 0 <= j < len(f.chains) or j in seen:
                raise ValueError('invalid or repeated finding prefix')
            chain = f.chains[j]
            if type(length) is not int or not 1 <= length <= len(chain):
                raise ValueError('invalid prefix length')
            selected = tuple(g for g, _, _ in chain[:length] if g is not None and g in wanted)
            if not selected or targets != selected or chain[length-1][0] not in selected:
                raise ValueError('wrong prefix targets')
            seen.add(j); recovered.update(targets)
        if recovered != wanted:
            raise ValueError('query plan omits original coordinates')
        size = f.source_entries + len(coords) + 1
        precision = 256 + 2 * (f.source_entries + 2*f.n + 1).bit_length()
        if (self.size != size or self.precision != precision
                or self.endpoint_operation_bound != 4096 + 256 * size + 256 * size * size):
            raise ValueError('work/precision contract differs')


def compile_query(f, queries=None, deadline=float('inf')):
    poll(deadline)
    ev = dict(f.evidence)
    coords = tuple((v, a) for v in range(f.n) if v not in ev for a in (0, 1)) if queries is None else tuple(map(tuple, queries))
    wanted = {v for v, _ in coords}
    roots = tuple(r for r, _, _ in f.priors if r in wanted)
    prefixes = []
    for j, chain in enumerate(f.chains):
        poll(deadline)
        positions = [(i, g) for i, (g, _, _) in enumerate(chain) if g is not None and g in wanted]
        if positions:
            prefixes.append((j, positions[-1][0]+1, tuple(g for _, g in positions)))
    size = f.source_entries + len(coords) + 1
    p = QueryPlan(f.source, coords, roots, tuple(prefixes),
                  256 + 2 * (f.source_entries + 2*f.n + 1).bit_length(),
                  size, 4096 + 256 * size + 256 * size * size)
    p = replace(p, fingerprint=digest(p.identity()))
    p.validate(f); return p


class Arithmetic:
    """Nonnegative interval arithmetic; signed intermediates only in tail sums."""
    def __init__(self, precision):
        common = dict(precision=precision, trap_underflow=True, trap_overflow=True,
                      trap_invalid=True, trap_divzero=True, trap_erange=True)
        self.d = G.context(round=G.RoundDown, **common)
        self.u = G.context(round=G.RoundUp, **common)
        self.counts = Counter(); self.precision = precision
        self.zero = (G.mpfr(0), G.mpfr(0)); self.one = (G.mpfr(1), G.mpfr(1))

    def endpoint(self, kind, operation, *args):
        # Charge each actual call immediately before entry. In particular, an
        # exception in the lower endpoint must not charge an uncalled upper one.
        self.counts[kind] += 1
        return operation(*args)

    def value(self, x):
        x = F(x); q = G.mpq(x.numerator, x.denominator)
        # An integer zero would keep this operation in mpq arithmetic. Force
        # MPFR conversion under each endpoint's explicit rounding context.
        return (self.endpoint('convert', self.d.add, q, self.zero[0]),
                self.endpoint('convert', self.u.add, q, self.zero[1]))

    def add(self, a, b):
        return (self.endpoint('add', self.d.add, a[0], b[0]),
                self.endpoint('add', self.u.add, a[1], b[1]))

    def sub(self, a, b, *, nonnegative=True):
        c = (self.endpoint('subtract', self.d.sub, a[0], b[1]),
             self.endpoint('subtract', self.u.sub, a[1], b[0]))
        return self.nonnegative(c) if nonnegative else c

    def nonnegative(self, a):
        if a[1] < 0:
            raise ArithmeticError('proved nonnegative quantity has negative upper bound')
        return max(self.zero[0], a[0]), a[1]

    def mul(self, a, b):
        if a[0] < 0 or b[0] < 0:
            raise ArithmeticError('nonnegative multiplication precondition')
        return (self.endpoint('multiply', self.d.mul, a[0], b[0]),
                self.endpoint('multiply', self.u.mul, a[1], b[1]))

    def div(self, a, b):
        if a[0] < 0 or b[0] <= 0:
            raise Refused('NUMERIC: positive divisor not resolved at planned precision')
        return (self.endpoint('divide', self.d.div, a[0], b[1]),
                self.endpoint('divide', self.u.div, a[1], b[0]))


@dataclass
class State:
    active: tuple
    weighted_product: tuple  # prior mass times product of nonzero likelihoods
    zeros: int
    sole_zero: int
    mass: tuple


def rational(x):
    a, b = x.as_integer_ratio()
    return F(int(a), int(b))


def execute(f, plan, **kwargs):
    try:
        return _execute(f, plan, **kwargs)
    except (G.UnderflowResultError, G.OverflowResultError, G.InvalidOperationError,
            G.DivisionByZeroError, G.RangeError) as error:
        raise Refused('NUMERIC: MPFR range/operation refusal: '+type(error).__name__) from error


def _execute(f, plan, *, epsilon=F(1, 200), deadline=float('inf'), memory_bytes=2 << 30, ledger=None):
    """Return only independently enclosed original coordinates, or a refusal."""
    plan.validate(f); poll(deadline)
    epsilon = F(epsilon)
    if not 0 < epsilon < 1:
        raise ValueError('epsilon must be in (0,1)')
    a = Arithmetic(plan.precision); visits = Counter(); ev = dict(f.evidence)
    if ledger is not None:
        ledger.update(arithmetic=a.counts, visits=visits, precision_bits=plan.precision,
                      size=plan.size, endpoint_operation_bound=plan.endpoint_operation_bound)
    fixed, random, original_root_mass = {}, [], a.one
    for r, p0, p1 in f.priors:
        if r in ev:
            weight = (p0, p1)[ev[r]]
            if weight == 0:
                return dict(outcome='ZERO_EVIDENCE', answers=[], positive_mass_witness=False,
                            source=f.source, fingerprint=plan.fingerprint,
                            work=dict(endpoint_operations=sum(a.counts.values()), arithmetic=dict(a.counts),
                                      visits=dict(visits), precision_bits=plan.precision, size=plan.size,
                                      endpoint_operation_bound=plan.endpoint_operation_bound))
            original_root_mass = a.mul(original_root_mass, a.value(weight)); fixed[r] = ev[r]
        elif p0 == 0 or p1 == 0:
            fixed[r] = int(p0 == 0)
        else:
            random.append((r, p0, p1))
    R, M = len(random), len(f.findings)
    state_count = 1 + R + R * (R-1) // 2
    # States, root index lists, source coefficients, one query-chain workspace,
    # endpoint mantissas, Python containers and output. Before pair allocation.
    projected = (1 << 20) + 2048 * state_count + 2048 * plan.size
    if projected > memory_bytes:
        raise Refused('MEMORY: complete two-cause workspace not affordable')
    rid = {r: i for i, (r, _, _) in enumerate(random)}
    p0 = [a.value(x) for _, x, _ in random]; p1 = [a.value(x) for _, _, x in random]
    odds = [a.div(y, x) for x, y in zip(p0, p1)]
    prior0, odds_sum, odds_sq = a.one, a.zero, a.zero
    for x, o in zip(p0, odds):
        prior0 = a.mul(prior0, x); odds_sum = a.add(odds_sum, o)
        odds_sq = a.add(odds_sq, a.mul(o, o))
    coeff, failure0, baseline_exact_zero, adj = [], [], [], [dict() for _ in random]
    for j, ((_, leak), chain) in enumerate(zip(f.findings, f.chains)):
        poll(deadline)
        row, fail, exact_one = {}, a.value(leak), leak == 1
        for _, r, th in chain:
            visits['source_chain_steps'] += 1
            if th == 1: continue
            th_i = a.value(th)
            if r in fixed:
                if fixed[r]:
                    fail = a.mul(fail, th_i); exact_one = False
            else:
                i = rid[r]; row[i] = a.mul(row.get(i, a.one), th_i)
        coeff.append(row); failure0.append(fail); baseline_exact_zero.append(exact_one)
        for i, value in row.items(): adj[i][j] = value
    incidence = sum(map(len, coeff)); success0 = [a.sub(a.one, x) for x in failure0]
    base_product, base_zeros, base_xor = a.one, 0, 0
    for j, s in enumerate(success0):
        if baseline_exact_zero[j]:
            base_zeros += 1; base_xor ^= j+1
        else:
            if s[0] <= 0: raise Refused('NUMERIC: baseline likelihood unresolved')
            base_product = a.mul(base_product, s)

    states, by_root, zero_mass = [], [[] for _ in random], [a.zero for _ in f.findings]
    Z, root_num = a.zero, {r: a.zero for r in plan.root_queries if r in rid}
    def finding_success(j, active):
        fail = failure0[j]
        for i in active:
            if i in coeff[j]: fail = a.mul(fail, coeff[j][i])
        return a.sub(a.one, fail)

    active_sets = [()] + [(i,) for i in range(R)]
    # combinations is streamed: no second O(R^2) list of assignments.
    from itertools import chain
    for active in chain(active_sets, combinations(range(R), 2)):
        poll(deadline)
        prior, product, zeros, xor = prior0, base_product, base_zeros, base_xor
        affected = set()
        for i in active:
            prior = a.mul(prior, odds[i]); affected.update(adj[i])
        for j in affected:
            visits['likelihood_incidence_visits'] += 1
            new = finding_success(j, active)
            if new[0] <= 0: raise Refused('NUMERIC: changed likelihood unresolved')
            if baseline_exact_zero[j]:
                zeros -= 1; xor ^= j+1
            else:
                product = a.div(product, success0[j])
            product = a.mul(product, new)
        weighted = a.mul(prior, product)
        mass = weighted if not zeros else a.zero
        sid = len(states); states.append(State(active, weighted, zeros, xor-1 if zeros == 1 else -1, mass))
        for i in active:
            by_root[i].append(sid)
            r = random[i][0]
            if r in root_num:
                root_num[r] = a.add(root_num[r], mass); visits['root_recovery_updates'] += 1
        if zeros == 1: zero_mass[xor-1] = a.add(zero_mass[xor-1], weighted)
        Z = a.add(Z, mass)
    visits['retained_states'] = len(states)

    # Positive recurrence for P(K >= 3), not 1 minus nearly equal probabilities.
    c0, c1, c2, tail = a.one, a.zero, a.zero, a.zero
    for x, y in zip(p0, p1):
        tail = a.add(tail, a.mul(c2, y))
        c0, c1, c2 = (a.mul(c0, x), a.add(a.mul(c1, x), a.mul(c0, y)),
                      a.add(a.mul(c2, x), a.mul(c1, y)))
    half = a.value(F(1, 2))
    def tilted_tail(js):
        poll(deadline)
        touched = set().union(*(coeff[j].keys() for j in js))
        total, u, v, leak = a.one, odds_sum, odds_sq, a.one
        for j in js: leak = a.mul(leak, failure0[j])
        for i in touched:
            visits['tail_incidence_visits'] += 1
            theta = a.one
            for j in js:
                if i in coeff[j]: theta = a.mul(theta, coeff[j][i])
            changed = a.mul(odds[i], theta)
            u = a.sub(u, a.sub(odds[i], changed))
            v = a.sub(v, a.sub(a.mul(odds[i], odds[i]), a.mul(changed, changed)))
            total = a.mul(total, a.add(p0[i], a.mul(p1[i], theta)))
        e2 = a.mul(a.sub(a.mul(u, u), v), half)
        retained = a.mul(prior0, a.add(a.one, a.add(u, e2)))
        return a.mul(leak, a.sub(total, retained))
    singles, cap, cap_kind = [], tail[1], 'prior'
    for j in range(M):
        singles.append(tilted_tail((j,)))
        t = a.sub(tail, singles[-1])
        if t[1] < cap: cap, cap_kind = t[1], 'one finding'
    for j in range(M):
        for k in range(j):
            raw = a.sub(a.sub(tail, singles[j], nonnegative=False), singles[k], nonnegative=False)
            bound = a.nonnegative(a.add(raw, tilted_tail((j, k))))
            if bound[1] < cap: cap, cap_kind = bound[1], 'two findings'
    cap = min(tail[1], cap)
    tail_box = (a.zero[0], cap)

    gate_num = {}
    for j, length, targets in plan.prefixes:
        poll(deadline)
        touched_ids = set()
        for i in coeff[j]: touched_ids.update(by_root[i])
        masses, positive, adjustments = a.zero, a.zero, {}
        for sid in touched_ids:
            visits['recovery_state_visits'] += 1
            state = states[sid]
            if not state.zeros:
                value = a.div(state.weighted_product, finding_success(j, state.active))
                positive = a.add(positive, value); masses = a.add(masses, state.mass)
            elif state.zeros == 1 and state.sole_zero == j:
                value = state.weighted_product
            else:
                continue
            adjustments[sid] = value
        if baseline_exact_zero[j]:
            H = a.add(zero_mass[j], positive)
        else:
            H = a.add(a.div(a.sub(Z, masses), success0[j]), positive)
        current, forced_prefix, wanted = H, a.one, frozenset(targets)
        for g, root, th in f.chains[j][:length]:
            poll(deadline); visits['prefix_steps'] += 1
            if th != 1:
                th_i = a.value(th)
                if root in fixed:
                    if fixed[root]: forced_prefix = a.mul(forced_prefix, th_i)
                else:
                    decrease = a.zero; complement = a.sub(a.one, th_i)
                    for sid in by_root[rid[root]]:
                        visits['prefix_state_visits'] += 1
                        old = adjustments.get(sid)
                        if old is not None:
                            decrease = a.add(decrease, a.mul(old, complement))
                            adjustments[sid] = a.mul(old, th_i)
                    current = a.sub(current, decrease)
            if g in wanted:
                gate_num[g] = a.sub(H, a.mul(forced_prefix, current))
    numerator = dict(root_num)
    numerator.update(gate_num)
    for r in plan.root_queries:
        if r in fixed: numerator[r] = Z if fixed[r] else a.zero
    answers, unresolved = [], []
    grid = max(40, (epsilon.denominator // epsilon.numerator).bit_length()+2)
    grid_scale = 1 << grid
    if Z[0] > 0:
        denominator_lo = a.endpoint('add', a.d.add, Z[0], cap)
        denominator_hi = a.endpoint('add', a.u.add, Z[1], cap)
        for var, state in plan.coordinates:
            poll(deadline)
            if var in ev:
                lo = hi = F(int(state == ev[var]))
            else:
                nlo, nhi = numerator[var]
                lo0 = a.endpoint('divide', a.d.div, nlo, denominator_hi)
                hi0 = min(a.one[1], a.endpoint('divide', a.u.div,
                          a.endpoint('add', a.u.add, nhi, cap), denominator_lo))
                # Bound publication size by the requested precision, instead
                # of printing an exponentially small numerator's full exponent
                # as a separate huge rational for every queried coordinate.
                lo = F(int(a.endpoint('round_to_integer', a.d.floor,
                           a.endpoint('multiply', a.d.mul, lo0, grid_scale))), grid_scale)
                hi = F(int(a.endpoint('round_to_integer', a.u.ceil,
                           a.endpoint('multiply', a.u.mul, hi0, grid_scale))), grid_scale)
                if not state: lo, hi = 1-hi, 1-lo
            point = (lo+hi)/2
            if (hi-lo)/2 <= epsilon:
                answers.append(dict(variable=var, state=state, lo=str(lo), hi=str(hi),
                                    point=str(point), guarantee='EXACT' if lo == hi else 'DETERMINISTIC'))
            else:
                unresolved.append((var, state))
    else:
        unresolved = list(plan.coordinates)
    operations = sum(a.counts.values())
    L = sum(length for _, length, _ in plan.prefixes)
    if (operations > plan.endpoint_operation_bound
            or visits['likelihood_incidence_visits'] > R * incidence
            or visits['tail_incidence_visits'] > M * incidence
            or visits['recovery_state_visits'] > R * incidence
            or visits['prefix_state_visits'] > R * L):
        raise ArithmeticError('executed work exceeds the predeclared quadratic schedule')
    poll(deadline)
    z_original = a.mul(Z, original_root_mass)
    z_total = a.mul(a.add(Z, tail_box), original_root_mass)
    # Include final normalizer arithmetic in the ledger.
    operations = sum(a.counts.values())
    if operations > plan.endpoint_operation_bound:
        raise ArithmeticError('final publication exceeds the work envelope')
    return dict(outcome=('COMPLETE' if Z[0] > 0 and not unresolved else
                         'ZERO_EVIDENCE' if Z[1] == 0 and cap == 0 else
                         'PARTIAL' if answers else 'UNCERTIFIED'),
                answers=answers, unresolved=unresolved, positive_mass_witness=Z[0] > 0,
                Z=[str(rational(z_total[0])), str(rational(z_total[1]))],
                retained_Z=[str(rational(z_original[0])), str(rational(z_original[1]))],
                retained_normalized_mass=[str(rational(x)) for x in Z],
                tail_bound=str(rational(cap)), prior_tail_bound=str(rational(tail[1])),
                tail_bound_kind=cap_kind, source=f.source, fingerprint=plan.fingerprint,
                work=dict(endpoint_operations=operations, arithmetic=dict(a.counts), visits=dict(visits),
                          precision_bits=plan.precision, size=plan.size,
                          endpoint_operation_bound=plan.endpoint_operation_bound,
                          random_roots=R, findings=M, incidences=incidence,
                          requested_prefix_steps=L, projected_workspace_bytes=projected,
                          unit='directed MPFR endpoint operations; precision separately explicit'))
