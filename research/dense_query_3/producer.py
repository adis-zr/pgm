"""DENSE-QUERY-3. One cold request. No generator imports, no stored trajectories.

The worker takes only model, query, checkout for isolation, arm and the
supervisor's monotonic start and cutoff. It runs with -I outside the checkout.
G is a thin pgm.infer call. F and A use checked, explicit field instructions.
H, C and P use persistent native handles and internal statistical records.
Subproblem UAI files preserve original factor order and each factor's axes.
Sorted site IDs define local numbering. Implicit empty evidence is b'0'.
"""
from contextlib import contextmanager, ExitStack
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import time

GRID = 1 << 40
EPS = F(1, 200)
DELTA = F(1, 1_000_000)
SHARES = dict(L0=DELTA/4, L1=DELTA/6, L2=DELTA/6, L3=DELTA/6,
              R=DELTA/6, unused=DELTA/12)
CAP = 3 << 30
RESERVE = 0.30
LABELS = range(4)


class Alarm(Exception):
    """A contradictory or internally invalid certificate."""


class Refusal(Exception):
    """A bounded, inconclusive result."""


def check(ok, reason):
    if not ok:
        raise Alarm(reason)


def eligible(ok, reason):
    if not ok:
        raise Refusal("UNSUPPORTED: " + reason)


def poll(cutoff, name):
    if not time.monotonic() < cutoff:
        raise Refusal("DEADLINE: " + name)


def sha(data):
    return sha256(data).hexdigest()


def write(name, obj):
    payload = (json.dumps(obj, default=str, allow_nan=False, separators=(',', ':')) + '\n').encode()
    tmp = Path(name + '.tmp')
    with tmp.open('wb') as f:
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, name)
    directory = os.open('.', os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return len(payload)


@contextmanager
def phase(d, name):
    start, cpu = time.monotonic(), time.process_time()
    try:
        yield
    finally:
        d['phases'].append(dict(name=name, start=start, wall_s=time.monotonic()-start,
                                cpu_s=time.process_time()-cpu))


def prefix(d):
    # In-progress states are never publications, including the paid tail of F.
    with phase(d, 'logging.prefix'):
        n = write('prefix.json', d)
        d['prefix_bytes'].append(n)


def bitmax(values):
    p = q = 0
    for v in values:
        p = max(p, v.numerator.bit_length())
        q = max(q, v.denominator.bit_length())
    return [p, q]


class Meter:
    """Record exact operand and result lengths for composed rational arithmetic.

    Counts exclude comparisons, index operations and pinned library internals.
    Integer operations are included, recorded with denominator one.
    The gate separately counts comparisons for extrema.
    Bit sums are segregated by operand and by numerator/denominator.
    """
    def __init__(self, ledger, section):
        self.entries = ledger
        self.section = section + '.'

    def charge(self, kind, a, b, c):
        key = self.section + kind
        if key not in self.entries:
            self.entries[key] = dict(count=0, operand_bits=[0, 0], result_bits=[0, 0],
                                     bit_sums=[0]*6)
        row = self.entries[key]
        row['count'] += 1
        for j, v in enumerate((a, b, c)):
            field = row['result_bits' if j == 2 else 'operand_bits']
            for i, bits in enumerate((v.numerator.bit_length(), v.denominator.bit_length())):
                field[i] = max(field[i], bits)
                row['bit_sums'][2*j+i] += bits
        return c

    def mul(self, a, b):
        return self.charge('mul', a, b, a*b)

    def div(self, a, b):
        return self.charge('div', a, b, F(a, b))

    def add(self, a, b):
        return self.charge('add', a, b, a+b)

    def sub(self, a, b):
        return self.charge('sub', a, b, a-b)

    def total(self, values):
        result = F(0)
        for v in values:
            result = self.add(result, v)
        return result


def simplex(box, meter=None):
    m = meter or Meter({}, 'simplex')
    check(len(box) == 4 and all(0 <= l <= u <= 1 for l, u in box), 'empty probability box')
    left = m.total(a for a, _ in box)
    right = m.total(b for _, b in box)
    check(left <= 1 <= right, 'box misses simplex')
    short, excess = m.sub(1, left), m.sub(right, 1)
    return [[max(a, m.sub(b, excess)), min(b, m.add(a, short))] for a, b in box]


def vertices(box, m):
    """Extreme allocations of one residual over four bounded coordinates."""
    low = [v for v, _ in box]
    width = [m.sub(h, l) for l, h in box]
    mass = m.sub(1, m.total(low))
    result = set()
    for order in permutations(LABELS):
        p, rest = low.copy(), mass
        for i in order:
            amount = min(rest, width[i])
            p[i] = m.add(p[i], amount)
            rest = m.sub(rest, amount)
        check(rest == 0, 'incomplete simplex allocation')
        result.add(tuple(p))
    return sorted(result)


def lift(values, m):
    """Clear positive denominators, recording integer sizes before reduction."""
    scale = 1
    for x in values:
        q = x.denominator
        scale = m.charge('lcm', scale, q, math.lcm(scale, q))
    terms = []
    for x in values:
        q = x.denominator
        terms.append(m.mul(x.numerator, m.charge('exact_quotient', scale, q, scale//q)))
    return terms, scale


def extremize(value, index, interval, witness, direction, work):
    """One strict update. Use lexicographically earliest extremizing vertex on ties."""
    incumbent = interval[direction]
    if incumbent is not None:
        ab = value.numerator * incumbent.denominator
        ba = incumbent.numerator * value.denominator
        work['comparisons'] += 1
        work['cross_products'] += 2
        bits = ab.bit_length(), ba.bit_length()
        work['peak_cross_bits'] = max(work['peak_cross_bits'], *bits)
        work['sum_cross_bits'] += sum(bits)
        if (ab <= ba if direction else ab >= ba):
            return
    interval[direction] = value
    witness[direction] = index


def minimax(box, m):
    """Outward grid, projected once more. Largest earlier coordinates win ties."""
    ticks = [(math.floor(m.mul(a, GRID)), math.ceil(m.mul(b, GRID)))
             for a, b in simplex(box, m)]
    lo, hi = map(sum, zip(*ticks))
    check(lo <= GRID <= hi, 'grid intersection')
    ticks = [(max(a, GRID-hi+b), min(b, GRID-lo+a)) for a, b in ticks]

    def feasible(radius):
        return [(max(a, b-radius), min(b, a+radius)) for a, b in ticks]

    low, high, steps = 0, max(b-a for a, b in ticks), 0
    while low < high:
        steps += 1
        trial = (low+high)//2
        pairs = feasible(trial)
        x, y = map(sum, zip(*pairs))
        if x <= GRID <= y and all(a <= b for a, b in pairs):
            high = trial
        else:
            low = trial+1
    if low:
        prev = feasible(low - 1)
        check(any(a > b for a, b in prev) or sum(a for a, _ in prev) > GRID
              or sum(b for _, b in prev) < GRID, 'suboptimal minimax radius')
    pairs = feasible(low)
    deficit = GRID - sum(a for a, b in pairs)
    point = []
    for a, b in pairs:
        add = min(deficit, b-a)
        point.append(a+add)
        deficit -= add
    check(deficit == 0 and all(a <= p <= b for p, (a, b) in zip(point, ticks))
          and max(max(p-a, b-p) for p, (a, b) in zip(point, ticks)) == low,
          'non-normalized or invalid minimax point')
    return ([[m.div(a, GRID), m.div(b, GRID)] for a, b in ticks],
            [m.div(p, GRID) for p in point], m.div(low, GRID), steps)


def gate(level, p, a, ratios, t, meter=None):
    """Optimize over pairs of feasible vertices, sharing the A law across columns."""
    m = meter or Meter({}, 'gate')
    check(len(p) == len(ratios) == 4 and all(len(v) == 4 and min(v) > 0 for v in ratios)
          and all(x == 1 for x in ratios[0]), 'local inventory or ratio domain')
    p = [simplex(v, m) for v in p]
    a, t = simplex(a, m), simplex(t, m)
    va, vt = vertices(a, m), vertices(t, m)
    work = dict(candidates=[24, 24], unique=[len(va), len(vt)], pairs=len(va)*len(vt),
                comparisons=0, cross_products=0, peak_cross_bits=0, sum_cross_bits=0)

    def blank():
        return [[None, None] for _ in LABELS]

    r, h, envelope = blank(), blank(), blank()
    witnesses = dict(r=blank(), h=blank(), envelope=blank())
    # r and t scales cancel from every normalized mixture. P's common
    # denominator survives. Avoid repeated gcds in the inner dot products.
    P, scale = lift([p[j][x][side] for x in LABELS for side in (0, 1) for j in LABELS], m)
    T = [lift(v, m)[0] for v in vt]
    for ia, row in enumerate(va):
        rates = [m.total(m.mul(row[i], ratios[j][i]) for i in LABELS) for j in LABELS]
        for j in LABELS:
            for side in (0, 1):
                extremize(rates[j], ia, r[j], witnesses['r'][j], side, work)
        R, _ = lift(rates, m)
        for it, weights in enumerate(T):
            index = [ia, it]
            terms = [m.mul(R[j], weights[j]) for j in LABELS]
            denom = m.total(terms)
            check(denom > 0, 'nonpositive normalizer')
            for j, z in enumerate(terms):
                v = m.div(z, denom)
                for side in (0, 1):
                    extremize(v, index, h[j], witnesses['h'][j], side, work)
            total = m.mul(scale, denom)
            for x in LABELS:
                for side in (0, 1):
                    base = 4*(2*x+side)
                    value = m.div(m.total(m.mul(terms[j], P[base+j]) for j in LABELS), total)
                    extremize(value, index, envelope[x], witnesses['envelope'][x], side, work)
    tv = min(F(1), m.div(m.total(m.sub(hi, lo) for lo, hi in h), 2))
    spread = [m.sub(max(v[x][1] for v in p), min(v[x][0] for v in p)) for x in LABELS]
    impact = [m.mul(tv, width) for width in spread]
    box, point, radius, steps = minimax(envelope, m)
    return dict(level=level, a=a, t=t, r=r, h=h, tv=tv, spread=spread, impact=impact,
                envelope=envelope, witnesses=witnesses, work=work, box=box, point=point,
                radius=radius, slack=m.sub(EPS, radius), ok=radius <= EPS, bisections=steps)


def discover(bound, q, d, cutoff):
    n = len(bound.cards)
    eligible(not bound.evidence and n <= 256 and all(c == 4 for c in bound.cards),
             'requires empty evidence and four labels')
    factors = bound.model['factors']
    adj = [dict() for _ in range(n)]
    unary = {}
    entries = 0
    for idx, factor in enumerate(factors):
        poll(cutoff, 'filter')
        scope, table = factor['scope'], factor['values']
        eligible(min(table) > 0, 'nonpositive factor')
        entries += len(table)
        eligible(len(scope) in (1, 2), 'unary/pair law required')
        if len(scope) == 1:
            i, = scope
            eligible(i not in unary, 'repeated unary')
            unary[i] = idx
        else:
            i, j = scope
            eligible(i != j and j not in adj[i], 'repeated variable or pair')
            adj[i][j] = adj[j][i] = idx
    eligible(len(unary) == n and q in unary, 'one unary per site required')
    d['source'].update(n=n, entries=entries, edges=len(factors)-n, dfs_arcs=0,
                       operand_bits=bitmax(x for f in factors for x in f['values']))
    # Rooting at q makes the child of a cut edge its remote endpoint.
    preorder, seen, bridges = [], {}, []

    def visit(u, parent):
        here = low = seen[u] = len(preorder)
        preorder.append(u)
        for v, idx in adj[u].items():
            d['source']['dfs_arcs'] += 1
            if v == parent:
                continue
            if v in seen:
                low = min(low, seen[v])
            else:
                nxt = visit(v, u)
                if nxt > here:
                    bridges.append((u, v, idx, len(preorder)))
                low = min(low, nxt)
        return low

    visit(q, None)
    d['source']['dfs_nodes'] = len(preorder)
    eligible(len(seen) == n and len(bridges) == 1, 'requires one bridge in a connected graph')
    a, b, idx, stop = bridges[0]
    right = sorted(preorder[seen[b]:stop])
    left = sorted(set(seen) - set(right))
    eligible(q != a and q in left, 'query must be a non-endpoint')
    for side, anchor in ((left, a), (right, b)):
        eligible(3 <= len(side) <= 128 and all(len(adj[u]) == len(side)-1+(u == anchor)
                                              for u in side), 'requires two supported cliques')
    k = factors[idx]
    scope = k['scope']
    table = k['values']
    columns = [tuple(table[4*i+j if scope[0] == a else 4*j+i] for i in LABELS)
               for j in LABELS]
    order = sorted(LABELS, key=columns.__getitem__)
    f = [columns[j] for j in order]
    m = Meter(d['operations'], 'filter')
    det = F(0)
    for perm in permutations(LABELS):
        negative = sum(perm[i] > perm[j] for i in LABELS for j in range(i+1, 4)) % 2
        term = f[0][perm[0]]
        for j in (1, 2, 3):
            term = m.mul(term, f[j][perm[j]])
        det = m.sub(det, term) if negative else m.add(det, term)
    eligible(det != 0, 'requires full rank bridge')
    cut = dict(A=a, B=b, L=left, R=right, f=f, classes=[[j] for j in order], det=det,
               bridge_index=idx, scope=scope)
    # An explicit partition proves that all and only the retained source
    # factors enter each side. This costs a second scan of the scopes.
    maps = {s: {u: j for j, u in enumerate(cut[s])} for s in ('L', 'R')}
    parts = {'L': [], 'R': []}
    for i, factor in enumerate(factors):
        if i == idx:
            continue
        sites = factor['scope']
        side = 'L' if sites[0] in maps['L'] else 'R'
        check(all(u in maps[side] for u in sites), 'partition')
        parts[side].append(i)
    check(sum(map(len, parts.values())) + 1 == len(factors), 'factor count')
    d.update(cut=cut, maps=maps, parts=parts, positive_law=True)
    return adj, unary


def coarse(factors, cut, adj, unary, m):
    """All remote factors incident to B, excluding the cut itself."""
    anchor = cut['B']
    low = list(factors[unary[anchor]]['values'])
    high = low.copy()
    visits = 0
    for j, index in adj[anchor].items():
        if j == cut['A']:
            continue
        factor = factors[index]
        table = factor['values']
        for i in LABELS:
            row = table[4*i:4*i+4] if factor['scope'][0] == anchor else table[i::4]
            low[i] = m.mul(low[i], min(row))
            high[i] = m.mul(high[i], max(row))
        visits += 1
    check(visits == len(cut['R'])-1, 'incomplete neighbor set')
    l = [low[j] for j, in cut['classes']]
    u = [high[j] for j, in cut['classes']]
    t = [[m.div(p[i], m.add(p[i], m.total(q[j] for j in LABELS if j != i)))
          for p, q in ((l, u), (u, l))] for i in LABELS]
    return dict(L=l, U=u, t=simplex(t, m), neighbors=visits)


def solved(box, classes, cheap, m):
    ordered = [box[j] for j, in classes]
    return simplex([[max(x, lo), min(y, hi)]
                    for (x, y), (lo, hi) in zip(ordered, cheap, strict=True)], m)


def coordinates(sites):
    return [(u, a) for u in sites for a in LABELS]


def plan(d, q):
    cut = d['cut']
    original = {'L0': [q, cut['A']], 'L1': [q], 'L2': [q], 'L3': [q], 'R': [cut['B']]}
    questions = {}
    for name, selected in original.items():
        sites = [d['maps'][name[0]][i] for i in selected]
        questions[name] = dict(original=selected, sites=sites,
                               epsilon='1/16' if name == 'R' else '1/400',
                               delta=str(SHARES[name]))
    return dict(policy={'A': 'first sufficient', 'F': 'mandatory R'}.get(d['arm'], d['arm']),
                order=['L0', 'L1', 'L2', 'L3'] +
                      (['gate0', 'coarse', 'gate1'] if d['arm'] != 'F' else ['coarse']) +
                      ['R', 'gate2'],
                questions=questions, solve_cutoff=d['budget']['solve_cutoff'],
                unused_risk=str(SHARES['unused']), fallback=False)


def encode(bound, name, d, info):
    """Exact ordered subsequence with the bridge column absorbed exactly once."""
    side = name[0]
    ids = d['maps'][side]
    n = len(ids)
    indices = d['parts'][side]
    scopes = ['MARKOV', str(n), ' '.join(['4']*n), str(len(indices))]
    bodies, fields = [], []
    m = Meter(d['operations'], name+'.encode')
    absorbed = 0
    for index in indices:
        factor = bound.model['factors'][index]
        scope, row = factor['scope'], factor['values']
        if scope == (d['cut']['A'],):
            column = d['cut']['f'][int(name[1])]
            row = [m.mul(x, weight) for x, weight in zip(row, column, strict=True)]
            absorbed += 1
        scopes.append(str(len(scope)) + ' ' + ' '.join(str(ids[v]) for v in scope))
        bodies.extend((str(len(row)), ' '.join(map(str, row))))
        fields.extend(row)
    check(absorbed == int(side == 'L') and len(indices) == n*(n+1)//2
          and len(fields) == 4*n+8*n*(n-1), 'transformed source volume')
    raw = ('\n'.join(scopes+bodies) + '\n').encode('ascii')
    path = Path(name+'.uai')
    check(not Path(str(path)+'.evid').exists(), 'unexpected transformed evidence')
    with path.open('xb') as f:
        f.write(raw)
    info.update(n=n, edges=len(indices)-n, entries=len(fields), source_bytes=len(raw),
                operand_bits=bitmax(fields), binding=dict(model_sha256=sha(raw),
                                                        evidence_sha256=sha(b'0')))
    return path


def transition(d, action, **detail):
    d['transitions'].append(dict(action=action, at=time.monotonic(), **detail))


# Progressive records are statistical observations only. No local publication
# test controls these records and they have no subanswer inventory.
LEFT = ('L0', 'L1', 'L2', 'L3')
PARTS = LEFT + ('R',)


def initialize_order(d, unary_b):
    rank = sorted(LABELS, key=lambda j: (-unary_b[d['cut']['classes'][j][0]], j))
    local = [[LEFT[j], 16384] for j in rank]
    remote = [['R', m] for m in (512, 1024, 2048)]
    fixed = local + remote if d['arm'] == 'H' else local[:2] + remote + local[2:]
    d.update(priority=rank, schedule=fixed, tail=[[key, 32768] for key in LEFT],
             actions=[])


def contract(box, m):
    # A homothety in the sum-one hyperplane carries every feasible
    # coordinate extremum to a feasible extremum.
    width = [m.sub(b, a) for a, b in box]
    s = m.total(width)
    l = [a for a, _ in box]
    if s:
        f = m.div(m.sub(1, m.total(l)), s)
        v = [m.add(a, m.mul(f, w)) for a, w in zip(l, width)]
    else:
        v = l
    check(sum(v) == 1 and all(a <= x <= b for x, (a, b) in zip(v, box)), 'center')
    return [[m.div(m.add(e, x), 2) for e in row] for x, row in zip(v, box)]


def rank_action(d, current):
    counts = current['counts']
    rho = current['radius']
    check(current['level'] == 2 and not current['ok'], 'unnecessary action')
    remaining = [[key, n] for key, n in d['schedule'] if counts[PARTS.index(key)]*2 == n]
    tail = not remaining
    if tail:
        check(all(n >= 16384 for n in counts[:4]) and counts[4] == 2048, 'early tail')
        remaining = [[key, n] for key, n in d['tail'] if counts[PARTS.index(key)]*2 == n][:1]
        if not remaining:
            return None
    m = Meter(d['operations'], 'ranking')
    def cost(action):
        key, n = action
        return d['calls'][key]['forecast']['products_per_observation'] * (n-counts[PARTS.index(key)])
    forecasts, ties = [], []
    chosen = remaining[0]
    if d['arm'] == 'P' and not tail:
        for action in remaining:
            key, n = action
            p, a, t = current['p'].copy(), current['a'], current['t']
            if key == 'R':
                t = contract(t, m)
            else:
                j = LEFT.index(key)
                p[j] = contract(p[j], m)
                if not j:
                    a = contract(a, m)
            hypothetical = gate(2, p, a, d['local']['ratios'], t,
                                Meter(d['operations'], 'forecast'))
            work = cost(action)
            score = m.div(max(F(0), m.sub(rho, hypothetical['radius'])), work)
            forecasts.append(dict(action=action, products=work, p=p, a=a, t=t, score=score,
                                  radius=hypothetical['radius'], work=hypothetical['work'],
                                  bisections=hypothetical['bisections']))
        best = max(row['score'] for row in forecasts)
        ties = [row['action'] for row in forecasts if row['score'] == best]
        chosen = ties[0]
    return dict(counts=counts, allowed=remaining, chosen=chosen, forecasts=forecasts,
                ties=ties, before=rho, products=cost(chosen))


class Trajectory:
    """One handle until close. Only advance() touches the live chain."""
    def __init__(self, name, problem, spec, info):
        self.deadline = info['deadline']
        self.chain = None
        self.spec = spec
        self.previous = None
        self.record = dict(spec, status='REFUSE', method_id='joint-field-innovation-v1',
                           problem_fingerprint=problem.fingerprint,
                           handle=1+PARTS.index(name), poisoned=False, batches=[], looks=[],
                           total_inside_s=0., phase_seconds=dict(
                               folding_and_coefficients=0., gap_and_setup=0.,
                               burn_integration_inversion=0., recovery_transport=0.))
        self.result = info['result'] = dict(binding=info['binding'],
            mechanism={'joint_field': self.record}, positive_mass_witness=False,
            answers=[], outcome='FIELD_REFUSED')

    def setup(self, model):
        from pgm.algorithms.fields import native, spectral
        ob = sys.modules['observed']
        start = time.monotonic()
        r, spec = self.record, self.spec
        free, sites = spec['free'], spec['sites']
        tabs = ob.folded(model, self.deadline)
        u, pairs, c, h, B = native.arrays(model.cards, free, tabs, sites, deadline=self.deadline)
        r.update(B=B, coefficient_sha256=sha(c.tobytes()), padding_ticks=h.tolist(),
                 history=[], tick_history=[], point_scale=GRID)
        at = time.monotonic()
        r['phase_seconds']['folding_and_coefficients'] = at-start
        margin, proof, witness, stats = spectral.construct(model.cards, free, tabs,
                                                            deadline=self.deadline)
        check(0 < margin <= 1 and F(proof['m']) == margin, 'invalid checked gap')
        gap = margin/len(free)
        scaled = spec['stride']*gap
        self.eta, self.h = scaled/(1+scaled), h
        burn = math.ceil((F(347, 1000)*B+spec['burn_exponent'])/gap)
        r.update(margin_m=str(margin), proof=proof, gap_method='rowgeom',
                 groups=[[i] for i in free], spectral_work=stats,
                 eta=str(self.eta), burn=burn, observations=0, burn_completed=0, updates=0)
        if spec['ell'] >= self.eta * ob.CLOCK[-1]:
            raise ValueError('no positive confidence numerator within reporting clock')
        ob._poll(self.deadline, 'native setup')
        self.chain = native.Chain(u, pairs, c, h, sites, free)
        build = self.chain.metadata
        r.update(opened=time.monotonic(), native_build=build,
                 binary_sha256=build['binary_sha256'], random_uint64_consumed=0,
                 random_source=('Linux ' if build['platform'] == 'linux' else 'macOS ')
                 + build['random_source'] + ', independent uniform bits, request seed unused')
        before = time.monotonic()
        r['phase_seconds']['gap_and_setup'] = before-at
        ob._poll(self.deadline, 'proof transport')
        r.update(gram_b64=ob._pack(**witness), coefficients_b64=ob._pack(coefficients=c))
        r['phase_seconds']['recovery_transport'] = time.monotonic()-before

    def batch(self, burn=0, sample=0):
        r = self.record
        stamp = time.monotonic()
        if stamp >= self.deadline:
            raise TimeoutError('joint field burn' if burn else 'joint field sampling')
        try:
            if burn:
                self.chain.run(burn, False)
                r['burn_completed'] += burn
            else:
                self.chain.run(r['stride'], True, sample)
                r['observations'] += sample
        except BaseException:
            r['poisoned'] = True
            raise
        finally:
            r['random_uint64_consumed'] = self.chain.words_used()
        r['updates'] = r['burn_completed'] + r['stride']*r['observations']
        check(r['random_uint64_consumed'] >= r['updates'], 'entropy accounting')
        r['batches'].append([stamp, r['burn_completed'], r['observations'],
                             r['random_uint64_consumed']])

    def collect(self, target):
        ob, r = sys.modules['observed'], self.record
        check(not r['poisoned'] and 'closed' not in r and target in r['checkpoints']
              and target > r['observations'], 'illegal continuation')
        while r['burn_completed'] < r['burn']:
            self.batch(burn=min(60000, r['burn']-r['burn_completed']))
        for count in r['checkpoints']:
            if count <= r['observations']:
                continue
            while r['observations'] < count:
                self.batch(sample=min(128, count-r['observations']))
            ticks = self.chain.sums()
            if self.previous is not None:
                check((ticks > self.previous).all(), 'nonincreasing statistic')
            delta = ticks if self.previous is None else ticks-self.previous
            self.previous = ticks
            r['tick_history'].append([count, ticks.tolist()])
            data = ob.score(ticks, count, self.eta, r['ell'], self.h, r['sites'])
            radius = data['radius_ticks'] if data is not None else GRID
            r['history'].append([count, radius])
            r['looks'].append(dict(at=time.monotonic(), handle=r['handle'], count=count,
                                   ticks_delta=delta.tolist(), data=data, updates=r['updates'],
                                   words=r['random_uint64_consumed']))
            r.update(reciprocal_sum_ticks=ticks.tolist(), radius_ticks=radius)
            if count == target:
                if data is None:
                    raise ValueError('unavailable decision look')
                return data
        raise Alarm('target look skipped')

    def advance(self, name, target, model=None):
        r, start = self.record, time.monotonic()
        try:
            if model is not None:
                check(self.chain is None, 'repeated setup')
                self.setup(model)
            else:
                check(self.chain is not None and r['status'] == 'STATISTIC', 'missing handle')
            before = time.monotonic()
            try:
                data = self.collect(target)
            finally:
                r['phase_seconds']['burn_integration_inversion'] += time.monotonic()-before
            self.result.update(outcome='INTERNAL', positive_mass_witness=True)
            r['status'] = 'STATISTIC'
            return data
        except (ValueError, ArithmeticError, TimeoutError, MemoryError, OSError) as error:
            msg = str(error)[:240]
            if any(t in msg for t in ('empty joint-field', 'rounding inconsistency',
                                      'accounting', 'statistic domain', 'invalid_field_statistics')):
                raise Alarm(msg) from error
            kind = ('DEADLINE' if isinstance(error, TimeoutError) else
                    'MEMORY' if isinstance(error, MemoryError) else 'FIELD_REFUSED')
            # A cutoff between CLOCK counts leaves a paid non-look prefix.
            # Its last statistical snapshot remains in tick_history only.
            if r.get('history') and r['observations'] != r['history'][-1][0]:
                r.pop('reciprocal_sum_ticks', None)
                r.pop('radius_ticks', None)
            r.update(status='REFUSE', reason=msg, refusal_kind=kind)
            self.result.update(outcome='FIELD_REFUSED', positive_mass_witness=False)
            raise Refusal(kind+': '+name+' '+msg) from error
        finally:
            r['total_inside_s'] += time.monotonic()-start

    def close(self):
        if self.chain is not None:
            self.chain.close()
            self.record['closed'] = time.monotonic()


def advance(d, handles, name, target, initial=None):
    item = handles[name]
    if initial is None:
        prefix(d)
        poll(item.deadline, name+'.advance')
    with phase(d, name+('.solve' if initial is not None else '.resume')):
        if initial is not None:
            transition(d, 'execute', call=name)
        else:
            transition(d, 'resume', call=name, count=target)
        data = item.advance(name, target, initial)
    with phase(d, name+'.check'):
        m = Meter(d['operations'], name+'.check')
        boxes = []
        for u in d['plan']['questions'][name]['sites']:
            j = item.spec['sites'].index(u)
            point = data['points_ticks'][str(u)]
            check(m.total(F(x, GRID) for x in point) == 1, 'statistic normalization')
            boxes.append(simplex([[F(a, GRID), F(b, GRID)] for a, b in zip(
                data['lower_ticks'][j], data['upper_ticks'][j], strict=True)], m))
        transition(d, 'statistic checked', call=name, count=target)
    return boxes


def refine(d, handles, t):
    while True:
        current = d['gates'][-1]
        if current['counts'] == [32768]*4+[2048]:
            raise Refusal('INCONCLUSIVE: final radius exceeds 1/200')
        poll(d['budget']['solve_cutoff'], 'action')
        with phase(d, 'rank'):
            action = rank_action(d, current)
            check(action is not None, 'action omitted')
            d['actions'].append(action)
        name, count = action['chosen']
        result = advance(d, handles, name, count)
        if name == 'R':
            with phase(d, 'remote'):
                t = solved(result[0], d['cut']['classes'], d['coarse']['t'],
                           Meter(d['operations'], 'remote'))
        else:
            d['local']['p'][LEFT.index(name)] = result[0]
            if name == 'L0':
                d['local']['a'] = result[1]
        stop = decision(d, 2, t)
        action['after'] = d['gates'][-1]['radius']
        action['delta'] = Meter(d['operations'], 'ranking').sub(action['before'], action['after'])
        if stop:
            return


def subcall(d, bound, name, q, handles):
    from pgm.model.uai import load_bound
    from pgm.planning.problem import QueryProblem
    from pgm.planning import fields
    solve = sys.modules['observed'].solve
    from pgm.validation.publication import normalize_result

    check(d['plan'] == plan(d, q), 'changed subplan')
    sub = d['plan']['questions'][name]
    deadline = d['plan']['solve_cutoff']
    poll(deadline, name)
    check(name not in d['calls'] and F(sub['delta']) == d['risk'][name] == SHARES[name],
          'request repetition or risk mutation')
    info = d['calls'][name] = dict(queries=coordinates(sub['sites']), deadline=deadline)
    with phase(d, name+'.construct'):
        path = encode(bound, name, d, info)
    with phase(d, name+'.load'):
        model = load_bound(path, expected_binding=info['binding'], memory_bytes=CAP)
        check(len(model.cards) == info['n'] and not model.evidence, 'component domain')
    with phase(d, name+'.plan'):
        problem = QueryProblem.from_bound(model, queries=info['queries'], epsilon=F(sub['epsilon']),
                                          request_delta=F(sub['delta']), mode='auto',
                                          seed=1, memory_bytes=CAP, deadline=deadline)
        choice = fields.choice(problem)
        info.update(problem=problem.compact_record(), choice=choice)
        fields.validate(problem, choice, 'automatic')
        spec = choice['configuration']['joint_field']
        check(spec['sites'] == sorted(sub['sites']) and F(spec['allocated_delta']) == SHARES[name]/8
              and spec['binding'] == info['binding'] and spec['problem'] == problem.fingerprint
              and spec['epsilon'] == sub['epsilon'] and spec['source_entries'] == info['entries']
              and spec['stride'] == 8*info['n']
              and spec['burn_exponent'] == 20 and spec['ell'] == 23, 'instruction or risk')
        n, k = info['n'], len(spec['sites'])
        rate = 36*n*n + 16*k*n
        info['forecast'] = dict(matrix_dimension=4*n, workspace_bytes=spec['workspace_bytes'],
                                products_per_observation=rate,
                                first_look_postburn=rate*spec['checkpoints'][0],
                                max_postburn=rate*spec['checkpoints'][-1],
                                burn='unknown until positive checked margin',
                                completion='not predicted', available_s=deadline-time.monotonic())
        # Descriptor and field workspace are estimates. The process-tree cap
        # is external. Include the original parse and retained receipts here.
        src = d['source']
        retained = (4096 + 12*(src['source_bytes']+src['evidence_bytes'])
                    + 160*src['entries'] + 256*4*src['n']
                    + 128*(src['n']+2*src['edges']) + 320*(src['n']+src['edges'])
                    + (64 << 20))
        info['retained_estimate_bytes'] = retained
        combined = retained + spec['workspace_bytes']
        if handles is not None:
            combined += sum(h.spec['workspace_bytes'] for h in handles.values())
            info['combined_estimate_bytes'] = combined
        if combined > CAP:
            raise Refusal('MEMORY: combined workspace estimate')
        transition(d, 'validated instruction', call=name)
    prefix(d)
    poll(deadline, name+'.solve')
    if handles is not None:
        handles[name] = Trajectory(name, problem, spec, info)
        return advance(d, handles, name, 256 if name == 'R' else 8192, model)
    with phase(d, name+'.solve'):
        transition(d, 'execute', call=name)
        raw = info['result'] = solve(model, problem, spec, deadline)
    with phase(d, name+'.check'):
        record = raw['mechanism']['joint_field']
        if raw['outcome'] != 'COMPLETE':
            msg = record.get('reason', raw['outcome'])
            if any(x in msg for x in ('empty joint-field', 'rounding inconsistency',
                                       'inventory mismatch', 'accounting', 'invalid checked gap')):
                raise Alarm(msg)
            raise Refusal(record.get('refusal_kind', 'FIELD_REFUSED')+': '+name+' '+msg)
        checked = normalize_result(raw, model.inventory, model.binding, problem.epsilon,
                                   publication_inventory=problem.requested_coordinates)
        check(record['status'] == 'CERTIFIED' and checked['outcome'] == 'COMPLETE'
              and checked['guarantee'] == 'PAC' and raw['binding'] == info['binding'],
              'inconsistent field result')
        boxes = {}
        m = Meter(d['operations'], name+'.check')
        for site in sub['sites']:
            rows = [a for a in checked['answers'] if a['variable'] == site]
            check([a['state'] for a in rows] == list(LABELS)
                  and m.total(F(a['point']) for a in rows) == 1, 'subanswer normalization')
            boxes[site] = simplex([[F(a['lo']), F(a['hi'])] for a in rows], m)
        transition(d, 'subanswer checked', call=name)
    return [boxes[v] for v in sub['sites']]


def decision(d, level, t):
    local = d['local']
    name = 'gate'+str(level)
    with phase(d, name):
        test = gate(level, local['p'], local['a'], local['ratios'], t,
                    Meter(d['operations'], name))
        progressive = d['arm'] in ('H', 'C', 'P')
        if progressive:
            test.update(p=local['p'].copy(), counts=[
                d['calls'][name]['result']['mechanism']['joint_field']['observations']
                if name in d['calls'] else 0 for name in PARTS])
        d['gates'].append(test)
        if test['ok'] and 'first_sufficient' not in d:
            d['first_sufficient'] = level
        stop = test['ok'] and (d['arm'] != 'F' or level == 2)
        action = ('publish' if stop else 'refuse' if level == 2 else
                  'coarse' if level == 0 else 'R')
        if progressive and level == 2 and not stop and test['counts'] != [32768]*4+[2048]:
            action = 'refine'
        transition(d, 'plan', after=level, sufficient=test['ok'], next=action,
                   reason=('mandatory paid tail' if test['ok'] and not stop else
                           'within epsilon' if test['ok'] else 'radius above epsilon'))
    return stop


def specialized(d, path, q):
    from pgm.model.uai import load_bound
    from pgm.validation.publication import normalize_result

    deadline = d['budget']['solve_cutoff']
    with phase(d, 'load'):
        poll(deadline, 'original model')
        bound = load_bound(path, expected_binding=d['binding'], memory_bytes=CAP)
    with phase(d, 'filter'):
        poll(deadline, 'cut')
        adj, unary = discover(bound, q, d, deadline)
    with phase(d, 'plan'):
        d['risk'] = SHARES.copy()
        check(sum(d['risk'].values()) == DELTA, 'risk allocation')
        d['plan'] = plan(d, q)
        handles = {} if d['arm'] in ('H', 'C', 'P') else None
        if handles is not None:
            initialize_order(d, bound.model['factors'][unary[d['cut']['B']]]['values'])
        transition(d, 'plan', next='L0,L1,L2,L3', policy=d['plan']['policy'])
        # The observation-only copy lives beside this worker. Import by
        # absolute path, keeping the checkout unavailable on sys.path.
        spec = importlib.util.spec_from_file_location('observed', Path(__file__).with_name('observed.py'))
        module = sys.modules['observed'] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    try:
        compute(d, bound, q, handles, adj, unary, deadline)
    finally:
        if handles is not None:
            with phase(d, 'close'), ExitStack() as stack:
                for item in reversed(list(handles.values())):
                    stack.callback(item.close)
    publish(d, bound, q, normalize_result)


def compute(d, bound, q, handles, adj, unary, deadline):
    p0, a = subcall(d, bound, 'L0', q, handles)
    p = [p0]
    for name in ('L1', 'L2', 'L3'):
        marginal, = subcall(d, bound, name, q, handles)
        p.append(marginal)
    with phase(d, 'ratio'):
        m = Meter(d['operations'], 'ratio')
        columns = d['cut']['f']
        ratios = [[m.div(y, x) for x, y in zip(columns[0], col, strict=True)] for col in columns]
        d['local'] = dict(p=p, a=a, ratios=ratios)
    fixed = d['arm'] == 'F'
    if fixed:
        transition(d, 'plan', next='coarse', reason='mandatory paid tail')
    if fixed or not decision(d, 0, [[F(0), F(1)] for _ in LABELS]):
        with phase(d, 'coarse'):
            poll(deadline, 'coarse')
            d['coarse'] = coarse(bound.model['factors'], d['cut'], adj, unary,
                                 Meter(d['operations'], 'coarse'))
            t = d['coarse']['t']
        if fixed:
            transition(d, 'plan', next='R', reason='mandatory paid tail')
        if fixed or not decision(d, 1, t):
            prefix(d)
            b, = subcall(d, bound, 'R', q, handles)
            with phase(d, 'remote'):
                t = solved(b, d['cut']['classes'], t, Meter(d['operations'], 'remote'))
            if not decision(d, 2, t):
                if handles is None:
                    raise Refusal('INCONCLUSIVE: final radius exceeds 1/200')
                refine(d, handles, t)


def publish(d, bound, q, normalize_result):
    with phase(d, 'publish'):
        poll(d['budget']['cutoff'], 'publication')
        g = d['gates'][-1]
        check(g['ok'] and (d['arm'] != 'F' or g['level'] == 2), 'gate selection')
        check(sum(g['point']) == 1 and all(p >= 0 and GRID % p.denominator == 0
                                           for p in g['point']), 'dyadic sum')
        rows = [dict(variable=q, state=i, lo=str(l), hi=str(h),
                     point=str(g['point'][i]), guarantee='PAC')
                for i, (l, h) in enumerate(g['box'])]
        published = normalize_result(dict(binding=bound.binding, answers=rows,
                                          positive_mass_witness=d['positive_law']),
                                     bound.inventory, d['binding'], EPS,
                                     publication_inventory=coordinates([q]))
        check(published['outcome'] == 'COMPLETE' and published['published'] == 4,
              'original inventory or accuracy')
        d.update(outcome='COMPLETE', answers=rows, guarantee='PAC',
                 reason='level '+str(g['level']), level=g['level'])


def public(d, path, q):
    import pgm
    with phase(d, 'public'):
        request = pgm.InferenceRequest(path, budget=19.5, memory_mib=3072,
                                       mode='auto', seed=1, epsilon=EPS, delta=DELTA,
                                       queries=coordinates([q]))
        raw = d['public'] = pgm.infer(request=request).to_dict()
        complete = raw['outcome'] == 'COMPLETE'
        d.update(outcome='COMPLETE' if complete else 'REFUSE', reason=raw['outcome'],
                 answers=raw['answers'] if complete else [],
                 guarantee=raw['guarantee'] if complete else 'NONE')


def isolate(checkout):
    import pgm
    path = Path(pgm.__file__).resolve()
    isolated = bool(sys.flags.isolated and not path.is_relative_to(checkout)
                    and not Path.cwd().is_relative_to(checkout)
                    and importlib.util.find_spec('research') is None)
    sources = {name: sha(Path(module.__file__).read_bytes())
               for name, module in list(sys.modules.items())
               if (name in ('pgm', 'observed') or name.startswith('pgm.'))
               and getattr(module, '__file__', None)}
    write('isolation.json', dict(isolated=isolated, pgm=str(path), executable=sys.executable,
                                 sys_path=sys.path, cwd=str(Path.cwd()), pid=os.getpid(),
                                 sources=sources))
    check(isolated, 'package isolation')


def clock_ok(arm, start, cutoff):
    # Both sides transport repr(binary64). Replay only the forward addition.
    return (arm in ('G', 'A', 'F', 'H', 'C', 'P')
            and all(type(t) in (float, int) and math.isfinite(t) for t in (start, cutoff))
            and 0 <= start < cutoff
            and (cutoff == start+19.5 or (arm != 'G' and cutoff == start+.001)))


def execute(d, model, query, checkout):
    with phase(d, 'bind'):
        isolate(checkout)
        evidence = Path(str(model)+'.evid')
        src, ev, raw = model.read_bytes(), evidence.read_bytes(), query.read_bytes()
        d.update(binding=dict(model_sha256=sha(src), evidence_sha256=sha(ev)),
                 query_sha256=sha(raw), source=dict(source_bytes=len(src),
                                                   evidence_bytes=len(ev), query_bytes=len(raw)))
        req = json.loads(raw)
        q, = req['sites']
        eligible(type(q) is int and req == dict(sites=[q], kind='marginal',
                                                epsilon=str(EPS), delta=str(DELTA)), 'query')
        d['queries'] = coordinates([q])
        budget = d['budget']
        eligible(clock_ok(d['arm'], budget['start'], budget['cutoff']), 'contract')
        eligible(src.split(None, 1)[0] == b'MARKOV' and ev.split() == [b'0'], 'law header')
        del src, ev
    poll(budget['cutoff'] if d['arm'] == 'G' else budget['solve_cutoff'], 'opening')
    d['dispatch'] = dict(arm=d['arm'], at=time.monotonic(), binding=d['binding'],
                         queries=d['queries'], query_sha256=d['query_sha256'], budget=budget)
    # Pending dispatch prefix is not itself a dispatch receipt. Only entry
    # into the following worker branch is committed by the second rename.
    d['initial_prefix_bytes'] = write('prefix.json', d)
    write('dispatch.json', d['dispatch'])
    if d['arm'] == 'G':
        public(d, model, q)
    else:
        # Large exact fractions may exceed CPython's default output limit.
        sys.set_int_max_str_digits(100000)
        specialized(d, model, q)
    check(not any(k.split('.')[0] == 'research' for k in sys.modules), 'research imported')


def main():
    model, query, checkout = map(Path, sys.argv[1:4])
    arm = sys.argv[4]
    start, cutoff = map(float, sys.argv[5:])
    d = dict(schema='DENSE-QUERY-3/1', arm=arm, outcome='PENDING', reason='in progress',
             answers=[], guarantee='NONE', gates=[], calls={}, phases=[], transitions=[],
             operations={}, prefix_bytes=[],
             budget=dict(start=start, cutoff=cutoff, solve_cutoff=None if arm == 'G' else cutoff-RESERVE,
                         memory_bytes=CAP, epsilon=str(EPS), delta=str(DELTA), seed=1))
    try:
        execute(d, model, query, checkout)
    except (Refusal, TimeoutError, MemoryError) as error:
        d.update(outcome='REFUSE', answers=[], guarantee='NONE',
                 reason=str(error) or type(error).__name__)
    except Exception as error:
        kind = getattr(error, 'kind', None)
        d.update(outcome=('REFUSE' if kind in ('DEADLINE', 'MEMORY', 'INVALID_TASK') else 'ALARM'),
                 reason=type(error).__name__+': '+str(error)[:500], answers=[], guarantee='NONE')
    if 'dispatch' not in d:
        d['nondispatch'] = dict(arm=arm, at=time.monotonic(), budget=d['budget'], reason=d['reason'])
        write('nondispatch.json', d['nondispatch'])
    transition(d, 'terminal', outcome=d['outcome'], reason=d['reason'])
    before, cpu = time.monotonic(), time.process_time()
    isolate(checkout)
    n = write('answer.json', d)
    visible = time.monotonic()
    # Parent additionally enforces a cold deadline INCLUDING cleanup.
    write('publication.json', dict(visible=visible, cutoff=cutoff, timely=visible <= cutoff,
                                   bytes=n, encode_write_s=visible-before,
                                   encode_write_cpu_s=time.process_time()-cpu))


if __name__ == '__main__':
    main()
