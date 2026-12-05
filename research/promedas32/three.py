"""Global order-three retained region; source-bound shared recovery and prior tail.

The schedule extends the retained-state construction from Round30, kept frozen.
Only the positive generic prior tail is used. See THEORY.md for loop prices.
"""
from collections import Counter
from fractions import Fraction as F
from itertools import combinations
from math import comb
from research.promedas30 import rare_causes as C
from research.promedas30.rare_causes import State, Refused, poll
from research.promedas31.findings import encoded

class Arithmetic(C.Arithmetic):
    """Same directed operations, with one accounting transaction per pair.

    The lower call is caught separately: if it throws, only that call is
    charged. After lower success both calls are charged before upper entry.
    Counts are observational and all inputs are nonnegative checked intervals.
    """
    def __init__(self, precision, limit):
        super().__init__(precision); self.limit=limit; self.total=0
    def endpoint(self,kind,operation,*args):
        if self.total>=self.limit: raise ArithmeticError('order-three price exceeded')
        self.total+=1; self.counts[kind]+=1
        return operation(*args)
    def add(self,a,b):
        if self.total+2>self.limit: raise ArithmeticError('order-three price exceeded')
        try: lo=self.d.add(a[0],b[0])
        except BaseException:
            self.total+=1; self.counts['add']+=1
            raise
        self.total+=2; self.counts['add']+=2
        hi=self.u.add(a[1],b[1])
        return lo,hi
    def sub(self,a,b,*,nonnegative=True):
        if self.total+2>self.limit: raise ArithmeticError('order-three price exceeded')
        try: lo=self.d.sub(a[0],b[1])
        except BaseException:
            self.total+=1; self.counts['subtract']+=1
            raise
        self.total+=2; self.counts['subtract']+=2
        hi=self.u.sub(a[1],b[0])
        return self.nonnegative((lo,hi)) if nonnegative else (lo,hi)
    def mul(self,a,b):
        if a[0]<0 or b[0]<0: raise ArithmeticError('nonnegative multiplication precondition')
        if self.total+2>self.limit: raise ArithmeticError('order-three price exceeded')
        try: lo=self.d.mul(a[0],b[0])
        except BaseException:
            self.total+=1; self.counts['multiply']+=1
            raise
        self.total+=2; self.counts['multiply']+=2
        hi=self.u.mul(a[1],b[1])
        return lo,hi
    def div(self,a,b):
        if a[0]<0 or b[0]<=0: raise Refused('NUMERIC: positive divisor not resolved at planned precision')
        if self.total+2>self.limit: raise ArithmeticError('order-three price exceeded')
        try: lo=self.d.div(a[0],b[1])
        except BaseException:
            self.total+=1; self.counts['divide']+=1
            raise
        self.total+=2; self.counts['divide']+=2
        hi=self.u.div(a[1],b[0])
        return lo,hi

def count_tail(a,p0,p1,deadline=float('inf')):
    c0,c1,c2,c3,tail=a.one,a.zero,a.zero,a.zero,a.zero
    for x,y in zip(p0,p1):
        poll(deadline)
        tail=a.add(tail,a.mul(c3,y))
        c0,c1,c2,c3=(a.mul(c0,x), a.add(a.mul(c1,x),a.mul(c0,y)),
                     a.add(a.mul(c2,x),a.mul(c1,y)),a.add(a.mul(c3,x),a.mul(c2,y)))
    return tail

def execute(f,plan,*,deadline=float('inf'),ledger=None):
    plan.validate(f); poll(deadline)
    quote=next(x for x in plan.quotes if x.method=='three')
    if 'three' not in plan.actions or not quote.applicable:
        raise ValueError('order-three action was not reserved')
    try: return _execute(f,plan,quote,deadline,ledger)
    except (C.G.UnderflowResultError,C.G.OverflowResultError,C.G.InvalidOperationError,
            C.G.DivisionByZeroError,C.G.RangeError) as error:
        raise Refused('NUMERIC: order-three arithmetic range refusal: '+type(error).__name__) from error

def _execute(f, shared, quote, deadline, ledger):
    plan=shared.question; epsilon=F(shared.epsilon); memory_bytes=shared.memory_bytes
    """Return only independently enclosed original coordinates, or a refusal."""
    plan.validate(f); poll(deadline)
    epsilon = F(epsilon)
    if not 0 < epsilon < 1:
        raise ValueError('epsilon must be in (0,1)')
    a = Arithmetic(plan.precision, quote.endpoints); visits = Counter(); ev = dict(f.evidence)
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
    state_count = sum(comb(R,k) for k in range(4) if k<=R)
    H3 = sum(comb(R-1,k) for k in range(3) if k<R)
    # States, root index lists, source coefficients, one query-chain workspace,
    # endpoint mantissas, Python containers and output. Before pair allocation.
    projected = quote.workspace_bytes
    if projected > memory_bytes:
        raise Refused('MEMORY: complete three-cause workspace not affordable')
    rid = {r: i for i, (r, _, _) in enumerate(random)}
    p0 = [a.value(x) for _, x, _ in random]; p1 = [a.value(x) for _, _, x in random]
    odds = [a.div(y, x) for x, y in zip(p0, p1)]
    prior0 = a.one
    for x, o in zip(p0, odds):
        prior0 = a.mul(prior0, x)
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
    for active in chain(active_sets, combinations(range(R), 2), combinations(range(R), 3)):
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

    # Positive five-bin recurrence: counts 0,1,2,3,>=4. No subtraction.
    tail = count_tail(a, p0, p1, deadline)
    cap = tail[1]
    cap_kind = 'prior count >=4'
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
            or visits['likelihood_incidence_visits'] > H3 * incidence
            or visits['recovery_state_visits'] > H3 * incidence
            or visits['prefix_state_visits'] > H3 * L):
        raise ArithmeticError('executed work exceeds the predeclared order-three schedule')
    poll(deadline)
    z_original = a.mul(Z, original_root_mass)
    z_total = a.mul(a.add(Z, tail_box), original_root_mass)
    # Include final normalizer arithmetic in the ledger.
    operations = sum(a.counts.values())
    if operations > quote.endpoints:
        raise ArithmeticError('final publication exceeds the work envelope')
    return dict(outcome=('COMPLETE' if Z[0] > 0 and not unresolved else
                         'ZERO_EVIDENCE' if Z[1] == 0 and cap == 0 else
                         'PARTIAL' if answers else 'UNCERTIFIED'),
                answers=answers, unresolved=unresolved, positive_mass_witness=Z[0] > 0,
                normalizer=[encoded(x) for x in z_total],
                retained_normalizer=[encoded(x) for x in z_original],
                retained_normalized_mass=[encoded(x) for x in Z],
                tail_bound=encoded(cap), prior_tail_bound=encoded(tail[1]),
                tail_bound_kind=cap_kind, source=f.source, fingerprint=plan.fingerprint,
                work=dict(endpoint_operations=operations, arithmetic=dict(a.counts), visits=dict(visits),
                          precision_bits=plan.precision, size=plan.size,
                          endpoint_operation_bound=plan.endpoint_operation_bound,
                          random_roots=R, findings=M, incidences=incidence,
                          requested_prefix_steps=L, projected_workspace_bytes=projected,
                          declared_endpoint_bound=quote.endpoints,
                          unit='directed MPFR endpoint operations; precision separately explicit'))
