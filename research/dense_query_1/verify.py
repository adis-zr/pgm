"""DENSE-QUERY-1 independent original-receipt verifier, read-only.

No producer import, sampling, model generator, role map or optimizer. The owner
must separately bind the input and native identities to the manifest and check
launch, clocks, RSS and cleanup. A checked prefix on a refusal is not a proof
of the work or unretained statistics beyond it. Field assumptions and limits
are those of fieldcheck. Output is deterministic and contains no audit timings.
"""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
GRID = 1 << 40
EPSILON = F(1, 200)
LABELS = range(4)
PARTS = ('L0', 'L1', 'R')


def require(test, message):
    if not test:
        raise ValueError(message)


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False,
                      default=lambda x: str(x) if isinstance(x, F) else _invalid(x))


def _invalid(x):
    raise ValueError('unexpected JSON object or constant ' + repr(x)[:40])


def decode(raw):
    def unique(items):
        result = dict(items)
        require(len(result) == len(items), 'duplicate JSON key')
        return result
    return json.loads(raw, object_pairs_hook=unique, parse_constant=_invalid)


def same(actual, expected, label):
    # In particular, reject integer/bool and integer/float confusion.
    require(encode(actual) == encode(expected), 'mismatch in ' + label)


def match(obj, **expected):
    for key, value in expected.items():
        require(key in obj, 'missing ' + key)
        same(obj[key], value, key)


def digest(data):
    return sha256(data).hexdigest()


def vertices(box):
    """A simplex cut by four intervals has >=3 active box faces at every vertex."""
    bounds = [tuple(map(F, pair)) for pair in box]
    require(len(bounds) == 4 and all(0 <= l <= u <= 1 for l, u in bounds), 'simplex domain')
    points = set()
    for j in LABELS:
        for fixed in product(*(bounds[i] for i in LABELS if i != j)):
            x = 1 - sum(fixed)
            if bounds[j][0] <= x <= bounds[j][1]:
                points.add((*fixed[:j], x, *fixed[j:]))
    require(points, 'contradictory probability simplex')
    return sorted(points)


def extrema(items):
    vals = tuple(items)
    return [min(vals), max(vals)]


def project(box):
    return [extrema(col) for col in zip(*vertices(box))]


def ratio(a, ratios):
    ratios = list(map(F, ratios))
    require(len(ratios) == 4 and min(ratios) > 0, 'ratio coefficients')
    return extrema(sum(x*y for x, y in zip(vertex, ratios)) for vertex in vertices(a))


def normalized(box):
    """Reconstruct minimax radius without producer binary search.

    At radius e the total admissible range is
    [sum(l) + sum(max(0,d-e)), sum(u) - sum(max(0,d-e))] for widths d.
    The excess sum is a maximum over prefix sums of descending d minus m*e.
    Also require 2e >= max d for nonempty per-coordinate intersections.
    """
    hull = project(box)
    outer = [(F(math.floor(x*GRID), GRID), F(math.ceil(y*GRID), GRID)) for x, y in hull]
    final = project(outer)
    lo, hi = zip(*[(int(x*GRID), int(y*GRID)) for x, y in final])
    widths = sorted((b-a for a, b in zip(lo, hi)), reverse=True)
    room = min(GRID-sum(lo), sum(hi)-GRID)
    radius = max((widths[0]+1)//2, max((sum(widths[:m])-room+m-1)//m for m in range(1, 5)))

    def witness(e):
        left = [max(a, b-e) for a, b in zip(lo, hi)]
        right = [min(b, a+e) for a, b in zip(lo, hi)]
        if not (all(i <= j for i, j in zip(left, right)) and sum(left) <= GRID <= sum(right)):
            return None
        # Start all high, drain last components first for lexicographically greatest.
        spill = sum(right) - GRID
        for j in reversed(LABELS):
            take = min(spill, right[j]-left[j])
            right[j] -= take
            spill -= take
        return right

    ticks = witness(radius)
    require(ticks is not None and witness(radius-1) is None, 'radius optimality')
    require(min(ticks) >= 0 and sum(ticks) == GRID and
            max(max(x-a, b-x) for x, a, b in zip(ticks, lo, hi)) == radius, 'attained radius')
    return final, [F(x, GRID) for x in ticks], F(radius, GRID)


def gate(p0, p1, a, ratios, t, level, observed=None):
    """Independent full gate from pre-ratio marginal boxes, in probability units."""
    p0, p1 = project(p0), project(p1)
    r = ratio(a, ratios)
    t = list(map(F, t))
    require(len(t) == 2 and 0 <= t[0] <= t[1] <= 1, 'remote mass interval')
    h = extrema(x*y/(1-x+x*y) for x, y in product(t, r))
    hull = [extrema((1-z)*x+z*y for x, y, z in product(left, right, h))
            for left, right in zip(p0, p1)]
    spread = [extrema(y-x for x, y in product(left, right)) for left, right in zip(p0, p1)]
    impact = [(h[1]-h[0])*max(map(abs, interval)) for interval in spread]
    box, point, radius = normalized(hull)
    # The radius above was computed independently. Recover the number of
    # logged binary-search comparisons using that radius as a known rank.
    low, high, count = 0, int(max(u-l for l, u in box)*GRID), 0
    while low < high:
        mid = (low+high)//2
        count += 1
        if mid >= radius*GRID:
            high = mid
        else:
            low = mid+1
    ref = dict(level=level, r=r, t=t, h=h, box=box, point=point, radius=radius,
               ok=radius <= EPSILON, spread=spread, impact=impact, slack=EPSILON-radius,
               bisections=count)
    if observed is not None:
        same(observed, ref, 'gate '+str(level))
    return ref


def parse(model, evidence, query):
    """Independent source parser. Restrict to the study's actual input alphabet."""
    require(evidence.split() == [b'0'], 'nonempty evidence')
    stream = iter(model.decode('ascii').split())
    require(next(stream) == 'MARKOV', 'source kind')
    n = int(next(stream))
    require(1 <= n <= 256 and all(next(stream) == '4' for _ in range(n)), 'cards')
    m = int(next(stream))
    require(1 <= m <= 32768, 'factor count')
    scopes = []
    for _ in range(m):
        k = int(next(stream))
        require(k in (1, 2), 'unsupported scope')
        s = tuple(int(next(stream)) for _ in range(k))
        require(len(set(s)) == k and min(s) >= 0 and max(s) < n, 'scope')
        scopes.append(s)
    require(len({frozenset(s) for s in scopes}) == m, 'duplicate factors')
    require({s[0] for s in scopes if len(s) == 1} == set(range(n)), 'unary inventory')
    tables = {}
    for s in scopes:
        require(int(next(stream)) == 4**len(s), 'table volume')
        row = tuple(F(next(stream)) for _ in range(4**len(s)))
        require(min(row) > 0, 'nonpositive mass factor')
        tables[s] = row
    require(next(stream, None) is None, 'trailing source')
    req = decode(query)
    q, = req['sites']
    require(type(q) is int and 0 <= q < n, 'query site')
    same(req, dict(kind='marginal', sites=[q], epsilon='1/200', delta='1/1000000'), 'original request')
    return n, tables, q


class Unsupported(ValueError):
    pass


def eligible(test, message):
    if not test:
        raise Unsupported(message)


def split(n, tables, q):
    """Orient by q. In a connected graph every bridge belongs to any BFS tree.

    Test every BFS subtree's cut by counting all crossing edges, including
    possible non-tree paths. Check exact cliques on both sides independently.
    """
    graph = [set() for _ in range(n)]
    for s in tables:
        if len(s) == 2:
            a, b = s
            graph[a].add(b)
            graph[b].add(a)
    order = [q]
    parent = {q: None}
    for v in order:
        for u in sorted(graph[v] - parent.keys()):
            parent[u] = v
            order.append(u)
    eligible(len(order) == n, 'disconnected law')
    crosses = []
    below = [{i} for i in range(n)]
    for b in reversed(order[1:]):
        a, side = parent[b], below[b]
        if sum(len(graph[i] - side) for i in side) == 1:
            crosses.append((a, b, side))
        below[a].update(side)
    eligible(len(crosses) == 1, 'cut is not a unique bridge')
    a, b, right = crosses[0]
    left = set(range(n))-right
    eligible(q != a and min(len(left), len(right)) >= 3, 'query on endpoint or acyclic side')
    for side in (left, right):
        eligible(all(side - {i} <= graph[i] for i in side), 'incomplete clique')
    scope = (a, b) if (a, b) in tables else (b, a)
    grouped = {}
    for j in LABELS:
        column = tuple(tables[scope][4*i+j if scope == (a, b) else 4*j+i] for i in LABELS)
        grouped.setdefault(column, []).append(j)
    eligible(len(grouped) == 2, 'column count')
    f0, f1 = sorted(grouped)
    eligible(len({x/y for x, y in zip(f0, f1)}) > 1, 'proportional columns')
    return dict(A=a, B=b, L=sorted(left), R=sorted(right), f=[f0, f1],
                classes=[grouped[f0], grouped[f1]], bridge_index=list(tables).index(scope),
                scope=scope)


def reconstruct(tables, cut, q, part):
    """One subsequence per part. Preserve pair axes even when local id decreases."""
    right = part == 'R'
    members = cut['R' if right else 'L']
    remap = {v: i for i, v in enumerate(members)}
    selected = {'L0': [q, cut['A']], 'L1': [q], 'R': [cut['B']]}[part]
    sites = [remap[v] for v in selected]
    scopes, bodies = [], []
    entries = 0
    for scope, row in tables.items():
        if not all(i in remap for i in scope):
            continue
        if scope == (cut['A'],):
            row = [x*y for x, y in zip(row, cut['f'][int(part[-1])])]
        scopes.append(' '.join(map(str, [len(scope), *(remap[i] for i in scope)])))
        bodies.extend([str(len(row)), ' '.join(map(str, row))])
        entries += len(row)
    n = len(members)
    require(len(scopes) == n*(n+1)//2 and entries == 4*n+8*n*(n-1), 'component inventory')
    raw = ('MARKOV\n%d\n%s\n%d\n' % (n, ' '.join(['4']*n), len(scopes)) +
           '\n'.join(scopes+bodies)+'\n').encode('ascii')
    return raw, sites


def coarse(tables, cut):
    """Product bound via all four slices in the native source orientation."""
    b = cut['B']
    boxes = []
    for label in LABELS:
        low = high = tables[b,][label]
        for v in set(cut['R'])-{b}:
            vals = (tables[b, v][4*label:4*label+4] if (b, v) in tables else
                    tables[v, b][label::4])
            low *= min(vals)
            high *= max(vals)
        boxes.append([low, high])
    L, U = [list(values) for values in zip(*[
        (sum(boxes[j][0] for j in group), sum(boxes[j][1] for j in group))
        for group in cut['classes']])]
    # Optimization over all four independent class-mass corners.
    return dict(L=L, U=U, neighbors=len(cut['R'])-1,
                t=extrema(y/(x+y) for x, y in product([L[0], U[0]], [L[1], U[1]])))


def marginal(answers, v):
    rows = {row['state']: row for row in answers if row['variable'] == v}
    require(set(rows) == set(LABELS), 'missing marginal')
    return project([(F(rows[j]['lo']), F(rows[j]['hi'])) for j in LABELS])


def remote(answers, v, cut, bounds):
    points = vertices(marginal(answers, v))
    a, b = extrema(sum(x[j] for j in cut['classes'][1]) for x in points)
    t = [max(a, bounds[0]), min(b, bounds[1])]
    require(t[0] <= t[1], 'contradictory remote certificate')
    return t


def partition(d, cut, tables):
    maps = {s: {str(v): j for j, v in enumerate(cut[s])} for s in ('L', 'R')}
    parts = {s: [j for j, scope in enumerate(tables) if set(scope) <= set(cut[s])]
             for s in maps}
    same(sorted(parts['L']+parts['R']+[cut['bridge_index']]), list(range(len(tables))),
         'source factor partition')
    match(d, maps=maps, parts=parts, cut=cut, positive_law=True)
    n = len(cut['L'])+len(cut['R'])
    edges = len(tables)-n
    bits = [max(getattr(x, k).bit_length() for row in tables.values() for x in row)
            for k in ('numerator', 'denominator')]
    match(d['source'], n=n, entries=4*n+16*edges, edges=edges, dfs_arcs=2*edges,
          dfs_nodes=n, operand_bits=bits)


def decision(d, out, tables, cut, q, solved):
    """All gates and any publication are rebuilt from verified subanswers only."""
    arm = d['arm']
    observed = d['gates']
    require(type(observed) is list and len(observed) <= 3, 'gate count')
    calls = d['calls']
    if 'L1' not in solved or 'local' not in d:
        require(not observed and 'coarse' not in d and 'local' not in d and
                'R' not in calls and d['outcome'] != 'COMPLETE', 'unverified local results')
        return
    q0 = cut['L'].index(q)
    p0 = marginal(solved['L0'], q0)
    p1 = marginal(solved['L1'], q0)
    a = marginal(solved['L0'], cut['L'].index(cut['A']))
    ratios = [y/x for x, y in zip(*cut['f'])]
    r = ratio(a, ratios)
    match(d, local=dict(p0=p0, p1=p1, a=a, r=r))
    out.update(p0=p0, p1=p1, a=a, r=r)
    out['engine'].update(vertices=[len(vertices(x)) for x in (p0, p1, a)],
                         simplex_candidates_per_enumeration=32,
                         mixing_corners=32*len(observed), h_corners=4*len(observed))
    masses = [[F(0), F(1)]]
    if 'coarse' in d:
        require(observed, 'coarse check before gate zero')
        crude = coarse(tables, cut)
        same(d['coarse'], crude, 'incident bound')
        masses.append(crude['t'])
        if 'R' in solved:
            b = cut['R'].index(cut['B'])
            out['b'] = marginal(solved['R'], b)
            masses.append(remote(solved['R'], b, cut, crude['t']))
    if 'R' in calls:
        require('coarse' in d and len(observed) >= 2, 'remote call before bound')
    require(len(observed) <= len(masses), 'missing proof for remote mass')
    for j, item in enumerate(observed):
        g = gate(p0, p1, a, ratios, masses[j], j, item)
        out['gates'].append(g)
        if g['ok'] and out['first'] is None:
            out['first'] = j
    first = out['first']
    last = len(observed)-1
    if arm == 'A' and first is not None:
        require(first == last and len(masses) == last+1 and
                ('R' in calls) == (first == 2), 'adaptive overrun')
    if d['outcome'] != 'COMPLETE':
        return
    require(first is not None and out['gates'][-1]['ok'], 'no qualifying terminal gate')
    require((arm == 'A' and first == last) or
            (arm == 'F' and last == 2 and 'R' in solved), 'wrong stopping plan')
    g = out['gates'][-1]
    rows = [dict(variable=q, state=i, guarantee='PAC', point=g['point'][i],
                 lo=g['box'][i][0], hi=g['box'][i][1]) for i in LABELS]
    same(d['answers'], rows, 'published original rows')
    published = [F(row['point']) for row in d['answers']]
    achieved = max(abs(x-F(row[key])) for x, row in zip(published, d['answers'])
                   for key in ('lo', 'hi'))
    require(sum(published) == 1 and min(published) >= 0 and
            all((x*GRID).denominator == 1 for x in published) and
            achieved == g['radius'] <= EPSILON, 'publication radius, normalization or grid')
    out.update(complete=True, publication=rows, radius=achieved, grade='PAC',
               producer='two-column-composition')


def finite(t):
    return type(t) in (float, int) and math.isfinite(t)


def description(d, cut, q):
    slots = dict(L0=[q, cut['A']], L1=[q], R=[cut['B']])
    allocation = F(1, 4_000_000)
    checks = {}
    for part, original in slots.items():
        members = cut[part[0]]
        checks[part] = dict(original=original, sites=[members.index(x) for x in original],
                            epsilon='1/64' if part == 'R' else '1/400', delta=str(allocation))
    policy = {'F': 'mandatory R', 'A': 'first sufficient'}[d['arm']]
    match(d, plan=dict(policy=policy, questions=checks, unused_risk=str(allocation),
                       order=['L0', 'L1', 'gate0', 'coarse', 'gate1', 'R', 'gate2'],
                       solve_cutoff=d['budget']['solve_cutoff'], fallback=False),
          risk=dict.fromkeys((*PARTS, 'unused'), str(allocation)))


def component(d, out, cut, tables, q, name, checker, native):
    """Verify the raw subrequest independently of its declaration in the plan."""
    info = d['calls'][name]
    raw, sites = reconstruct(tables, cut, q, name)
    n = len(cut[name[0]])
    raw_binding = dict(model_sha256=digest(raw), evidence_sha256=digest(b'0'))
    values = []
    for scope, row in tables.items():
        if not set(scope) <= set(cut[name[0]]):
            continue
        if scope == (cut['A'],):
            row = [x*y for x, y in zip(row, cut['f'][int(name[-1])])]
        values.extend(row)
    maxbits = [max(getattr(x, k).bit_length() for x in values) for k in ('numerator','denominator')]
    match(info, n=n, edges=n*(n-1)//2, entries=len(values), operand_bits=maxbits, source_bytes=len(raw),
          binding=raw_binding, queries=list(product(sites, LABELS)))
    out['engine']['components'][name] = dict(bytes=len(raw), entries=len(values),
                                            descriptor_replays=0, **raw_binding)
    if 'choice' not in info:
        require('result' not in info and d['outcome']=='REFUSE', 'missing subplan')
        return
    spec = checker.describe(raw, b'0', sites, name)
    out['engine']['components'][name]['descriptor_replays'] += 1
    match(info, **spec)
    record = spec['choice']['configuration']['joint_field']
    k = len(sites)
    rate = 4*n*(8*n)+4*n*n+16*k*n
    match(info['forecast'], matrix_dimension=4*n, workspace_bytes=record['workspace_bytes'],
          products_per_observation=rate, first_look_postburn=256*rate,
          max_postburn=262144*rate, burn='unknown until positive checked margin',
          completion='not predicted')
    available = info['forecast']['available_s']
    require(finite(available) and available <= d['budget']['solve_cutoff']-d['budget']['start'],
            'forecast time')
    src = d['source']
    estimate = ((64 << 20)+4096+12*(src['source_bytes']+src['evidence_bytes'])+
                160*src['entries']+1024*src['n']+128*(src['n']+2*src['edges'])+
                320*(src['n']+src['edges']))
    match(info, retained_estimate_bytes=estimate)
    if 'result' not in info:
        require(d['outcome']=='REFUSE', 'missing subcall result')
        return
    require(estimate+record['workspace_bytes'] <= 3 << 30, 'combined workspace estimate')
    a = checker.verify(raw, b'0', sites, info['result'], native, name)
    out['engine']['components'][name]['descriptor_replays'] += 1
    out['fields'].append(a)
    if a['complete']:
        require(a['verified'] and a['field'], 'unverified subanswer')
        return info['result']['answers']
    require(d['outcome']=='REFUSE' and a['status']=='REFUSAL', 'subanswer failure')
    failure = info['result']['mechanism']['joint_field']
    match(d, reason=failure['refusal_kind']+': '+name+' '+failure['reason'])
    return None


def trace(d):
    """Require truthful transition records for every instruction and decision."""
    public = d['arm']=='G'
    expected = []
    names = ['bind']
    if public:
        names.append('public')
    else:
        names.extend(['load','filter','plan'])
    if 'plan' in d:
        expected.append(dict(action='plan', next='L0,L1', policy=d['plan']['policy']))
    calls = d['calls']

    def execution(name):
        names.extend([name+'.construct', name+'.load', name+'.plan', 'logging.prefix',
                      name+'.solve', name+'.check'])
        if name not in calls:
            return
        info = calls[name]
        if ('choice' in info and info['retained_estimate_bytes']+
                info['forecast']['workspace_bytes'] <= 3 << 30):
            expected.append(dict(action='validated instruction', call=name))
        if 'result' in info:
            expected.append(dict(action='execute', call=name))
            if info['result']['outcome']=='COMPLETE':
                expected.append(dict(action='subanswer checked', call=name))

    if not public:
        execution('L0')
        execution('L1')
        names.extend(['ratio','gate0'])
        for j, g in enumerate(d['gates']):
            ok = g['ok']
            accept = ok and (d['arm']=='A' or j==2)
            follow = 'publish' if accept else ['coarse','R','refuse'][j]
            why = ('within epsilon' if accept else 'mandatory paid tail' if ok
                   else 'radius above epsilon')
            expected.append(dict(action='plan', after=j, sufficient=ok, next=follow, reason=why))
            if follow == 'coarse':
                names.extend(['coarse','gate1'])
            elif follow == 'R':
                names.append('logging.prefix')
                execution('R')
                names.extend(['remote','gate2'])
            elif accept:
                names.append('publish')
    expected.append(dict(action='terminal', outcome=d['outcome'], reason=d['reason']))
    logged = d['transitions']
    same([{k: v for k, v in ev.items() if k != 'at'} for ev in logged], expected, 'transitions')
    times = [d['budget']['start']]+[ev['at'] for ev in logged]
    require(all(map(finite, times)) and times == sorted(times), 'transition timestamps')
    phases = d['phases']
    path = [phase['name'] for phase in phases]
    require(path and path == names[:len(path)] and (d['outcome'] != 'COMPLETE' or path == names),
            'phase prefix')
    require(len(d['prefix_bytes']) == path.count('logging.prefix') and
            all(type(x) is int and x > 0 for x in d['prefix_bytes']), 'prefix records')
    last = times[0]
    for phase in phases:
        start, wall, cpu = (phase[k] for k in ('start','wall_s','cpu_s'))
        require(all(map(finite,[start,wall,cpu])) and last <= start and wall >= 0 and cpu >= 0,
                'phase chronology')
        last = start+wall
    require(last <= times[-1], 'late phase')
    return times[-1] <= d['budget']['cutoff']


def public(d, out, model, evidence, q, native, seconds, checker):
    raw = d['public']
    complete = raw['outcome']=='COMPLETE'
    match(d, outcome='COMPLETE' if complete else 'REFUSE', reason=raw['outcome'],
          answers=raw['answers'] if complete else [], guarantee=raw['guarantee'] if complete else 'NONE',
          calls={}, gates=[])
    require(not {'plan','risk','cut','local','coarse'}.intersection(d), 'specialization in G')
    result = checker.verify(model, evidence, [q], raw, native, 'G', seconds)
    out['fields'].append(result)
    checked = result['verified'] or (result['valid'] and result['published']==0)
    out.update(verified=checked, complete=result['complete'], producer=result['producer'],
               publication=d['answers'], grade=result['grade'], radius=result['radius'],
               reason=result['reason'] or d['reason'])
    if complete:
        total = sum(F(row['point']) for row in d['answers'])
        out['point_sum'] = total
        if result['field']:
            require(total == 1, 'non-normalized global field')
        if total != 1:
            out.update(complete=False, verified=False, reason='public point does not sum to one')


def check(model, evidence, query, arm, receipt, native, budget=19.5):
    """Check all terminal data available. A refusal may have a verified prefix.

    'verified' covers only the logged prefix. 'complete' requires verification
    of the actual four-coordinate publication, subject to external supervision.
    """
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import fieldcheck
    d = receipt
    require(arm in ('G','A','F') and budget in (.001,19.5), 'contract')
    n, tables, q = parse(model, evidence, query)
    binding = dict(model_sha256=digest(model), evidence_sha256=digest(evidence))
    match(d, schema='DENSE-QUERY-1/1', arm=arm, binding=binding, query_sha256=digest(query),
          queries=list(product([q], LABELS)))
    match(d['source'], source_bytes=len(model), evidence_bytes=len(evidence), query_bytes=len(query))
    start = d['budget']['start']
    require(finite(start) and start >= 0, 'clock basis')
    cutoff = start + budget
    match(d['budget'], cutoff=cutoff, solve_cutoff=None if arm=='G' else cutoff-.30,
          memory_bytes=3 << 30, seed=1, epsilon='1/200', delta='1/1000000')
    require(d['outcome'] in ('COMPLETE','REFUSE') and d['reason'], 'alarm or missing result')
    if d['outcome']=='REFUSE':
        match(d, answers=[], guarantee='NONE')
    out = dict(verified=True, complete=False, reason=d['reason'], fields=[], gates=[],
               first=None, publication=[], grade='NONE', producer=None, p0=[], p1=[],
               cut=None, engine=dict(source_bytes=len(model), source_entries=sum(map(len,tables.values())),
                                     source_factors=len(tables),components={}),
               query_sha256=digest(query), **binding)
    if arm=='G':
        public(d,out,model,evidence,q,native,budget,fieldcheck)
    else:
        require('public' not in d, 'unauthorized fallback')
        calls = d['calls']
        require(list(calls)==list(PARTS[:len(calls)]), 'subrequest prefix')
        try:
            cut = split(n, tables, q)
        except Unsupported as error:
            require(d['reason'].startswith('UNSUPPORTED: ') and 'cut' not in d, 'unsupported bridge')
            out['unsupported'] = str(error)
            cut = None
        if 'cut' not in d:
            require(d['outcome']=='REFUSE' and
                    (cut is None or d['reason'].startswith(('DEADLINE:', 'MEMORY:', 'SourceRefused:')))
                    and not {'plan','risk','local','coarse'}.intersection(d), 'absent cut')
            match(d, calls={}, gates=[])
        else:
            require(cut is not None and budget==19.5, 'specialization eligibility')
            partition(d, cut, tables)
            description(d, cut, q)
            out['cut'] = cut
            solved = {}
            for part in calls:
                require(len(solved)==PARTS.index(part), 'refinement following failed subcall')
                answers = component(d, out, cut, tables, q, part, fieldcheck, native)
                if answers is not None:
                    solved[part] = answers
            decision(d, out, tables, cut, q, solved)
            if out['first'] is not None:
                match(d, first_sufficient=out['first'])
            else:
                require('first_sufficient' not in d, 'invented gate')
            if out['complete']:
                j = len(out['gates'])-1
                match(d, level=j, reason='level '+str(j), guarantee='PAC')
            elif len(out['gates'])==3 and not out['gates'][-1]['ok']:
                match(d, reason='INCONCLUSIVE: final radius exceeds 1/200')
    timely = trace(d)
    if not timely and out['complete']:
        out.update(complete=False, reason='late terminal timestamp')
    out['terminal_timely'] = timely
    require(not any(k.split('.')[0]=='pgm' for k in sys.modules), 'producer installed in verifier')
    return decode(encode(out))


def main():
    model, evidence, query, arm, receipt, native, *budget = sys.argv[1:]
    checked = check(Path(model).read_bytes(), Path(evidence).read_bytes(), Path(query).read_bytes(),
                    arm, decode(Path(receipt).read_bytes()), decode(Path(native).read_bytes()),
                    float(budget[0]) if budget else 19.5)
    print(encode(checked))


if __name__ == '__main__':
    main()
