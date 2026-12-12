"""DENSE-QUERY-1. One cold request. No generator imports, no stored trajectories.

The worker takes only model, query, checkout for isolation, arm and the
supervisor's monotonic start and cutoff. It runs with -I outside the checkout.
G is a thin pgm.infer call. F and A use checked, explicit field instructions.
Subproblem UAI files preserve original factor order and each factor's axes.
Sorted site IDs define local numbering. Implicit empty evidence is b'0'.
"""
from contextlib import contextmanager
from fractions import Fraction as F
from hashlib import sha256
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
SUB = DELTA / 4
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
    tmp.write_bytes(payload)
    os.replace(tmp, name)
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


def linear(box, ratios, meter=None):
    """Tight box-simplex support via fractional knapsack in either direction."""
    m = meter or Meter({}, 'linear')
    check(len(ratios) == 4 and min(ratios) > 0, 'ratio domain')
    box = simplex(box, m)
    bounds = []
    for reverse in (False, True):
        residual = m.sub(1, m.total(a for a, _ in box))
        value = F(0)
        for i in sorted(LABELS, key=ratios.__getitem__, reverse=reverse):
            a, b = box[i]
            take = min(residual, m.sub(b, a))
            value = m.add(value, m.mul(ratios[i], m.add(a, take)))
            residual = m.sub(residual, take)
        check(residual == 0, 'incomplete simplex allocation')
        bounds.append(value)
    return bounds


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


def gate(level, p0, p1, r, t, meter=None):
    """Projected input boxes p0,p1 and exact endpoints r,t. Public values in units of 1."""
    m = meter or Meter({}, 'gate')
    check(0 < r[0] <= r[1] and 0 <= t[0] <= t[1] <= 1, 'empty ratio or class range')
    h = []
    for x, y in zip(t, r):
        prod = m.mul(x, y)
        h.append(m.div(prod, m.add(m.sub(1, x), prod)))
    spread, impact, envelope = [], [], []
    width = m.sub(h[1], h[0])
    for (u, v), (a, b) in zip(p0, p1, strict=True):
        interval = [m.sub(a, v), m.sub(b, u)]
        spread.append(interval)
        impact.append(m.mul(width, max(map(abs, interval))))
        def mix(x, y, z):
            return m.add(m.mul(m.sub(1, z), x), m.mul(z, y))
        envelope.append([min(mix(u, a, z) for z in h), max(mix(v, b, z) for z in h)])
    box, point, radius, steps = minimax(envelope, m)
    return dict(level=level, r=r, t=t, h=h, spread=spread, impact=impact,
                box=box, point=point, radius=radius, slack=m.sub(EPS, radius),
                ok=radius <= EPS, bisections=steps)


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
            eligible(j not in adj[i], 'repeated pair')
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
    f = sorted(set(columns))
    eligible(len(f) == 2, 'requires exactly two distinct bridge columns')
    m = Meter(d['operations'], 'filter')
    eligible(any(m.mul(f[0][0], f[1][i]) != m.mul(f[1][0], f[0][i])
                 for i in range(1, 4)), 'proportional columns')
    classes = [[j for j in LABELS if columns[j] == c] for c in f]
    cut = dict(A=a, B=b, L=left, R=right, f=f, classes=classes, bridge_index=idx, scope=scope)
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
    l = [m.total(low[i] for i in c) for c in cut['classes']]
    u = [m.total(high[i] for i in c) for c in cut['classes']]
    t = [m.div(l[1], m.add(l[1], u[0])), m.div(u[1], m.add(u[1], l[0]))]
    return dict(L=l, U=u, t=t, neighbors=visits)


def solved(box, classes, cheap, m):
    lo = [m.total(box[i][0] for i in c) for c in classes]
    hi = [m.total(box[i][1] for i in c) for c in classes]
    t = [max(lo[1], m.sub(1, hi[0]), cheap[0]), min(hi[1], m.sub(1, lo[0]), cheap[1])]
    check(t[0] <= t[1], 'right marginal contradicts deterministic bound')
    return t


def coordinates(sites):
    return [(u, a) for u in sites for a in LABELS]


def plan(d, q):
    cut = d['cut']
    original = {'L0': [q, cut['A']], 'L1': [q], 'R': [cut['B']]}
    questions = {}
    for name, selected in original.items():
        sites = [d['maps'][name[0]][i] for i in selected]
        questions[name] = dict(original=selected, sites=sites,
                               epsilon='1/64' if name == 'R' else '1/400',
                               delta=str(SUB))
    return dict(policy='first sufficient' if d['arm'] == 'A' else 'mandatory R',
                order=['L0', 'L1', 'gate0', 'coarse', 'gate1', 'R', 'gate2'],
                questions=questions, solve_cutoff=d['budget']['solve_cutoff'],
                unused_risk=str(SUB), fallback=False)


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


def subcall(d, bound, name, q):
    from pgm.model.uai import load_bound
    from pgm.planning.problem import QueryProblem
    from pgm.planning import fields
    from pgm.algorithms.fields.solver import solve
    from pgm.validation.publication import normalize_result

    check(d['plan'] == plan(d, q), 'changed subplan')
    sub = d['plan']['questions'][name]
    deadline = d['plan']['solve_cutoff']
    poll(deadline, name)
    check(name not in d['calls'] and F(sub['delta']) == d['risk'][name] == SUB,
          'request repetition or risk mutation')
    info = d['calls'][name] = dict(queries=coordinates(sub['sites']))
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
        check(spec['sites'] == sorted(sub['sites']) and F(spec['allocated_delta']) == DELTA/32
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
        if retained + spec['workspace_bytes'] > CAP:
            raise Refusal('MEMORY: combined workspace estimate')
        transition(d, 'validated instruction', call=name)
    prefix(d)
    poll(deadline, name+'.solve')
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
        test = gate(level, local['p0'], local['p1'], local['r'], t, Meter(d['operations'], name))
        d['gates'].append(test)
        if test['ok'] and 'first_sufficient' not in d:
            d['first_sufficient'] = level
        stop = test['ok'] and (d['arm'] == 'A' or level == 2)
        action = ('publish' if stop else 'refuse' if level == 2 else
                  'coarse' if level == 0 else 'R')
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
        d['risk'] = dict.fromkeys(('L0', 'L1', 'R', 'unused'), SUB)
        check(sum(d['risk'].values()) == DELTA, 'risk allocation')
        d['plan'] = plan(d, q)
        transition(d, 'plan', next='L0,L1', policy=d['plan']['policy'])
    p0, a = subcall(d, bound, 'L0', q)
    p1, = subcall(d, bound, 'L1', q)
    with phase(d, 'ratio'):
        m = Meter(d['operations'], 'ratio')
        f0, f1 = d['cut']['f']
        ratios = [m.div(y, x) for x, y in zip(f0, f1)]
        d['local'] = dict(p0=p0, p1=p1, a=a, r=linear(a, ratios, m))
    if not decision(d, 0, [F(0), F(1)]):
        with phase(d, 'coarse'):
            poll(deadline, 'coarse')
            d['coarse'] = coarse(bound.model['factors'], d['cut'], adj, unary,
                                 Meter(d['operations'], 'coarse'))
            t = d['coarse']['t']
        if not decision(d, 1, t):
            prefix(d)
            b, = subcall(d, bound, 'R', q)
            with phase(d, 'remote'):
                t = solved(b, d['cut']['classes'], t, Meter(d['operations'], 'remote'))
            if not decision(d, 2, t):
                raise Refusal('INCONCLUSIVE: final radius exceeds 1/200')
    with phase(d, 'publish'):
        poll(d['budget']['cutoff'], 'publication')
        g = d['gates'][-1]
        check(g['ok'] and (d['arm'] == 'A' or g['level'] == 2), 'gate selection')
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
    write('isolation.json', dict(isolated=isolated, pgm=str(path), executable=sys.executable,
                                 sys_path=sys.path, cwd=str(Path.cwd()), pid=os.getpid()))
    check(isolated, 'package isolation')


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
        eligible(d['arm'] in ('G', 'A', 'F') and 0 < budget['cutoff']-budget['start'] <= 19.5000001
                 and (d['arm'] != 'G' or budget['cutoff']-budget['start'] == 19.5), 'contract')
        eligible(src.split(None, 1)[0] == b'MARKOV' and ev.split() == [b'0'], 'law header')
        del src, ev
    if d['arm'] == 'G':
        public(d, model, q)
    else:
        poll(budget['solve_cutoff'], 'opening')
        specialized(d, model, q)
    check(not any(k.split('.')[0] == 'research' for k in sys.modules), 'research imported')


def main():
    model, query, checkout = map(Path, sys.argv[1:4])
    arm = sys.argv[4]
    start, cutoff = map(float, sys.argv[5:])
    d = dict(schema='DENSE-QUERY-1/1', arm=arm, outcome='PENDING', reason='in progress',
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
    transition(d, 'terminal', outcome=d['outcome'], reason=d['reason'])
    before, cpu = time.monotonic(), time.process_time()
    n = write('answer.json', d)
    visible = time.monotonic()
    # Parent additionally enforces a cold deadline INCLUDING cleanup.
    write('publication.json', dict(visible=visible, cutoff=cutoff, timely=visible <= cutoff,
                                   bytes=n, encode_write_s=visible-before,
                                   encode_write_cpu_s=time.process_time()-cpu))


if __name__ == '__main__':
    main()
