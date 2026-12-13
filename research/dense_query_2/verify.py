"""DENSE-QUERY-2 independent original-receipt verifier, read-only.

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
LEFT = ('L0','L1','L2','L3')
PARTS = (*LEFT,'R')
# Products of several 95-neighbor denominators can exceed default limits.
sys.set_int_max_str_digits(100_000)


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


def dot(row, vec):
    x = [v*y for v,y in zip(row,vec,strict=True)]
    return (x[0]+x[1])+(x[2]+x[3])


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


def gate(p, a, ratios, t, level, observed=None):
    """Reconstruct extrema by normalized rational weights, in probability units.

    Enumerate candidate points by active faces. Use first attaining index in
    lexicographic vertex order, recording the work of running extrema separately
    from the comparisons that establish their values here.
    """
    require(len(p)==len(ratios)==4, 'response count')
    p = [project(row) for row in p]
    a, t = project(a), project(t)
    va, vt = vertices(a), vertices(t)
    coeff = [[F(x) for x in row] for row in ratios]
    require(all(len(row)==4 and min(row)>0 for row in coeff) and
            coeff[0] == [1]*4, 'partition function ratios')
    rlist = [[dot(row,x) for row in coeff] for x in va]
    coords = list(product(range(len(va)), range(len(vt))))
    hlist = []
    for i,j in coords:
        unnormalized = [rlist[i][b]*vt[j][b] for b in LABELS]
        total = sum(unnormalized)
        require(total > 0, 'normalizer')
        hlist.append([v/total for v in unnormalized])
    work = dict(candidates=[24,24], unique=[len(va),len(vt)], pairs=len(coords),
                comparisons=0, cross_products=0, peak_cross_bits=0, sum_cross_bits=0)
    def extreme(values, upper):
        exact = (max if upper else min)(values)
        pos = values.index(exact)
        if observed is not None:
            z = values[0]
            for v in values[1:]:
                b1 = (z.numerator*v.denominator).bit_length()
                b2 = (v.numerator*z.denominator).bit_length()
                work['comparisons'] += 1
                work['cross_products'] += 2
                work['peak_cross_bits'] = max(work['peak_cross_bits'],b1,b2)
                work['sum_cross_bits'] += b1+b2
                z = (max if upper else min)(v,z)
        return exact, pos
    r, h, envelope, spread = [], [], [], []
    witnesses = dict(r=[], h=[], envelope=[])
    for x in LABELS:
        rs = [row[x] for row in rlist]
        hs = [row[x] for row in hlist]
        rpair, hpair, epair, ir, ih, ie = [], [], [], [], [], []
        for side in (0,1):
            rv, ri = extreme(rs,side)
            hv, hi = extreme(hs,side)
            data = [row[x][side] for row in p]
            bound, loc = extreme([dot(weights, data) for weights in hlist],side)
            rpair.append(rv)
            hpair.append(hv)
            epair.append(bound)
            ir.append(ri)
            ih.append(coords[hi])
            ie.append(coords[loc])
        r.append(rpair)
        h.append(hpair)
        envelope.append(epair)
        witnesses['r'].append(ir)
        witnesses['h'].append(ih)
        witnesses['envelope'].append(ie)
        spread.append(max(row[x][1] for row in p) - min(row[x][0] for row in p))
    if level==0:
        same(envelope,[[min(row[x][0] for row in p),max(row[x][1] for row in p)]
                       for x in LABELS], 'free simplex')
    tv = min(F(1), sum(y-x for x,y in h)/2)
    impact = [tv*x for x in spread]
    box, point, radius = normalized(envelope)
    low, high, count = 0, int(max(u-l for l,u in box)*GRID), 0
    while low < high:
        mid = (low+high)//2
        count += 1
        if mid>=radius*GRID:
            high = mid
        else:
            low = mid+1
    ref = dict(level=level, a=a, r=r, t=t, h=h, envelope=envelope, tv=tv,
               box=box, point=point, radius=radius, witnesses=witnesses,
               ok=radius<=EPSILON, spread=spread, impact=impact, slack=EPSILON-radius,
               bisections=count)
    if observed is not None:
        same(observed, dict(ref, work=work), 'gate '+str(level))
        ref['work'] = work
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
    eligible(max(len(left),len(right)) <= 128, 'unsupported clique size')
    labeled = sorted((tuple(tables[scope][4*i+j if scope==(a,b) else 4*j+i]
                            for i in LABELS), j) for j in LABELS)
    columns = [col for col,j in labeled]
    # Exact recursive cofactor expansion of the matrix of sorted columns.
    def determinant(mat):
        if len(mat)==1:
            return mat[0][0]
        return sum((-1)**j * x * determinant([r[:j]+r[j+1:] for r in mat[1:]])
                   for j,x in enumerate(mat[0]))
    det = determinant(columns)
    eligible(det != 0, 'deficient bridge rank')
    return dict(A=a, B=b, L=sorted(left), R=sorted(right), f=columns, det=det,
                classes=[[j] for _,j in labeled], bridge_index=list(tables).index(scope),
                scope=scope)


def reconstruct(tables, cut, q, part):
    """One subsequence per part. Preserve pair axes even when local id decreases."""
    right = part == 'R'
    members = cut['R' if right else 'L']
    remap = {v: i for i, v in enumerate(members)}
    selected = [cut['B']] if right else [q, cut['A']] if part=='L0' else [q]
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
    # Tight coordinate ranges over the 16 product corners.
    ordered = [boxes[j] for j, in cut['classes']]
    L, U = zip(*ordered)
    points = [[v/sum(corner) for v in corner] for corner in product(*ordered)]
    t = project([extrema(col) for col in zip(*points)])
    return dict(L=L, U=U, neighbors=len(cut['R'])-1, t=t)


def marginal(answers, v):
    rows = {row['state']: row for row in answers if row['variable'] == v}
    require(set(rows) == set(LABELS), 'missing marginal')
    return project([(F(rows[j]['lo']), F(rows[j]['hi'])) for j in LABELS])


def remote(box, cut, bounds):
    aligned = [box[j] for j, in cut['classes']]
    return project([[max(l,a),min(h,b)] for (l,h),(a,b) in zip(aligned,bounds,strict=True)])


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
    """Check online stopping, and separately score F at the omitted gates.

    Only a complete, verified R result can support the actual level 2 answer.
    Earlier look recompositions are strictly offline and use the proven score
    intervals even when their endpoint radii exceed the online R tolerance.
    """
    arm = d['arm']
    observed = d['gates']
    require(type(observed) is list and len(observed) <= 3, 'gate count')
    calls = d['calls']
    if 'L3' not in solved or 'local' not in d:
        require(not observed and 'coarse' not in d and 'local' not in d and
                'R' not in calls and d['outcome'] != 'COMPLETE', 'unverified local results')
        return
    q0 = cut['L'].index(q)
    p = [marginal(solved[name],q0) for name in LEFT]
    a = marginal(solved['L0'],cut['L'].index(cut['A']))
    ratios = [[x/y for x,y in zip(column,cut['f'][0])] for column in cut['f']]
    match(d, local=dict(p=p, a=a, ratios=ratios))
    out.update(p=p, a=a, ratios=ratios)
    engine = out['engine']
    engine.update(vertices=[len(vertices(x)) for x in (*p,a)],
                  simplex_candidates_per_enumeration=32, gate_work=[])
    sequence = [0,1,2] if arm=='A' else [2]
    same([g['level'] for g in observed], sequence[:len(observed)], 'online levels')
    record = {g['level']:g for g in observed}

    def compose(j, t, online=None, count=None):
        res = gate(p,a,ratios,t,j,online)
        av, tv = engine['vertices'][-1], len(vertices(t))
        engine['gate_work'].append(dict(level=j, a_vertices=av, t_vertices=tv, pairs=av*tv,
                                        offline=online is None, look_count=count))
        return res

    def reached(j, t):
        g = compose(j, t, record.get(j))
        out['gates'].append(g)
        if g['ok'] and out['first'] is None:
            out['first'] = j
        return g

    if arm=='A' and not observed:
        require('coarse' not in d and 'R' not in calls and d['outcome']!='COMPLETE',
                'missing gate zero')
        return
    zero = reached(0, [[F(0),F(1)]]*4)
    if arm=='A' and zero['ok']:
        require(len(observed)==1 and 'coarse' not in d, 'adaptive overrun at zero')
    if arm=='F' or 'coarse' in d:
        crude = coarse(tables,cut)
        if 'coarse' in d:
            same(d['coarse'], crude, 'incident bound')
        if arm=='F' or 1 in record:
            one = reached(1, crude['t'])
            if arm=='A' and one['ok']:
                require(len(observed)==2 and 'R' not in calls, 'adaptive overrun at one')
    if 'R' in calls:
        require('coarse' in d and (arm=='F' or 1 in record), 'remote call before bound')
    require(1 not in record or 'coarse' in d, 'missing gate one bound')
    require(2 not in record or 'R' in solved, 'unverified right marginal')
    right_ok = 'R' in solved
    stats = ((out['fields'][-1]['field_stats'] or {})
             if out['fields'] and out['fields'][-1]['kind']=='R' else {})
    if right_ok:
        require(stats['status']=='VERIFIED' and stats['verified'], 'right look provenance')
        b = cut['R'].index(cut['B'])
        out['b'] = marginal(solved['R'],b)
        t = remote(out['b'],cut,crude['t'])
        final = reached(2,t)
        raw = [out['b'][j] for j, in cut['classes']]
        out['raw_R_gate'] = final if raw == t else compose(2,raw)
    # A refusal can retain a fully verifiable witness after transport but
    # before publication. This allows a look replay only, never a promotion.
    if right_ok or stats.get('gram_checked'):
        b = cut['R'].index(cut['B'])
        for look in out['looks']['R']:
            if not look['positive_numerator']:
                require(not look['answers'], 'invalid numerator bound')
                continue
            require(look['replayed'] and look['answers'], 'missing certified right look')
            box = marginal(look['answers'],b)
            m = look['count']
            if right_ok and m == stats['observations']:
                same(box, out['b'], 'right look terminal')
                item = final
            else:
                item = compose(2,remote(box,cut,crude['t']),count=m)
            out['right_gates'].append(dict(count=m,ok=item['ok'],radius=item['radius'],gate=item))
        if right_ok:
            require(out['right_gates'] and out['right_gates'][-1]['count']==stats['observations'],
                    'missing terminal composition')
    if d['outcome'] != 'COMPLETE':
        return
    require(observed and observed[-1]['ok'] and out['first'] is not None,
            'no qualifying terminal gate')
    j = observed[-1]['level']
    require((arm=='A' and out['first']==j) or (arm=='F' and j==2 and 'R' in solved),
            'wrong stopping plan')
    g = out['gates'][j]
    rows = [dict(variable=q, state=i, guarantee='PAC', point=g['point'][i],
                 lo=g['box'][i][0], hi=g['box'][i][1]) for i in LABELS]
    require([(row['variable'],row['state']) for row in d['answers']] == list(product([q],LABELS)),
            'published original labels')
    published = [F(row['point']) for row in d['answers']]
    require(sum(published)==1 and min(published)>=0, 'published original normalization')
    same(d['answers'], rows, 'published original rows')
    achieved = max(abs(x-F(row[key])) for x, row in zip(published, d['answers'])
                   for key in ('lo', 'hi'))
    require(all((x*GRID).denominator == 1 for x in published) and
            achieved == g['radius'] <= EPSILON, 'publication radius or grid')
    out.update(complete=True, publication=rows, radius=achieved, grade='PAC',
               producer='four-column-composition')


def finite(t):
    return type(t) in (float, int) and math.isfinite(t)


def description(d, cut, q):
    slots = dict(L0=[q,cut['A']], L1=[q], L2=[q], L3=[q], R=[cut['B']])
    delta = F(1,1_000_000)
    risk = {name: delta/div for name,div in zip((*PARTS,'unused'),(4,6,6,6,6,12),strict=True)}
    require(sum(risk.values())==delta, 'risk sum')
    checks = {}
    for part, original in slots.items():
        members = cut[part[0]]
        checks[part] = dict(original=original, sites=[members.index(x) for x in original],
                            epsilon='1/16' if part=='R' else '1/400', delta=str(risk[part]))
    policy = {'F': 'mandatory R', 'A': 'first sufficient'}[d['arm']]
    checks_before_R = ['gate0','coarse','gate1'] if d['arm']=='A' else ['coarse']
    match(d, plan=dict(policy=policy, questions=checks, unused_risk=str(risk['unused']),
                       order=[*LEFT,*checks_before_R,'R','gate2'],
                       solve_cutoff=d['budget']['solve_cutoff'], fallback=False),
          risk=risk)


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
          binding=raw_binding, deadline=d['budget']['solve_cutoff'], queries=list(product(sites, LABELS)))
    out['engine']['components'][name] = dict(bytes=len(raw), entries=len(values),
                                            descriptor_replays=0, **raw_binding)
    if 'choice' not in info:
        require('result' not in info and d['outcome']!='COMPLETE', 'missing subplan')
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
        require(d['outcome']!='COMPLETE', 'missing subcall result')
        return
    require(estimate+record['workspace_bytes'] <= 3 << 30, 'combined workspace estimate')
    a = checker.verify(raw, b'0', sites, info['result'], native, name)
    out['engine']['components'][name]['descriptor_replays'] += 1
    out['fields'].append(a)
    out['looks'][name] = (a.get('field_stats') or {}).get('looks',[])
    if a['complete']:
        require(a['verified'] and a['field'], 'unverified subanswer')
        return info['result']['answers']
    require(d['outcome']=='REFUSE' and a['status']=='REFUSAL', 'subanswer failure')
    failure = info['result']['mechanism']['joint_field']
    match(d, reason=failure['refusal_kind']+': '+name+' '+failure['reason'])
    return None


def trace(d, pending=False):
    """Require the observed prefix of each planned execution path."""
    public = d['arm']=='G'
    expected = []
    names = ['bind','public'] if public else ['bind','load','filter','plan']
    if 'plan' in d:
        expected.append(dict(action='plan', next=','.join(LEFT), policy=d['plan']['policy']))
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
        for name in LEFT:
            execution(name)
        names.append('ratio')
        if d['arm']=='F':
            names.append('coarse')
            if 'local' in d:
                expected.append(dict(action='plan', next='coarse', reason='mandatory paid tail'))
            if 'coarse' in d:
                expected.append(dict(action='plan', next='R', reason='mandatory paid tail'))
                names.append('logging.prefix')
                execution('R')
                names.extend(['remote','gate2'])
        else:
            names.append('gate0')
        for g in d['gates']:
            j, ok = g['level'], g['ok']
            follow = 'publish' if ok else ['coarse','R','refuse'][j]
            why = 'within epsilon' if ok else 'radius above epsilon'
            expected.append(dict(action='plan', after=j, sufficient=ok, next=follow, reason=why))
            if follow == 'coarse':
                names.extend(['coarse','gate1'])
            elif follow == 'R':
                names.append('logging.prefix')
                execution('R')
                names.extend(['remote','gate2'])
            elif ok:
                names.append('publish')
    if not pending:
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
    for event in logged:
        if event['action']=='execute':
            name = event['call']
            phase = phases[path.index(name+'.solve')]
            require(phase['start'] <= event['at'] <= phase['start']+phase['wall_s'],
                    'solve phase timestamp')
            if calls[name]['result']['outcome']=='COMPLETE':
                require(event['at'] <= d['budget']['solve_cutoff'], 'started solve late')
    if pending:
        require(names[len(path)]=='logging.prefix', 'unrecognized interruption')
        return None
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
    out['looks']['G'] = (result.get('field_stats') or {}).get('looks',[])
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


def check_prefix(model, evidence, query, arm, receipt, native, budget=19.5):
    return check(model, evidence, query, arm, receipt, native, budget, pending=True)


def check(model, evidence, query, arm, receipt, native, budget=19.5, *, pending=False):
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
    match(d, schema='DENSE-QUERY-2/1', arm=arm, binding=binding, query_sha256=digest(query),
          queries=list(product([q], LABELS)))
    match(d['source'], source_bytes=len(model), evidence_bytes=len(evidence), query_bytes=len(query))
    start = d['budget']['start']
    require(finite(start) and start >= 0, 'clock basis')
    cutoff = start + budget
    match(d['budget'], cutoff=cutoff, solve_cutoff=None if arm=='G' else cutoff-.30,
          memory_bytes=3 << 30, seed=1, epsilon='1/200', delta='1/1000000')
    if pending:
        require(arm!='G' and d['calls'], 'unexpected in-progress trace')
        match(d, outcome='PENDING', reason='in progress', answers=[], guarantee='NONE')
    else:
        require(d['outcome'] in ('COMPLETE','REFUSE') and d['reason'], 'alarm or missing result')
        if d['outcome']=='REFUSE':
            match(d, answers=[], guarantee='NONE')
    out = dict(verified=True, complete=False, reason='no terminal publication' if pending else d['reason'],
               fields=[], gates=[], right_gates=[], looks={}, p=[],
               first=None, publication=[], grade='NONE', producer=None,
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
            first_online = next((g['level'] for g in d['gates'] if g['ok']),None)
            if first_online is not None:
                match(d, first_sufficient=first_online)
            else:
                require('first_sufficient' not in d, 'invented gate')
            if out['complete']:
                j = len(out['gates'])-1
                match(d, level=j, reason='level '+str(j), guarantee='PAC')
            elif d['gates'] and d['gates'][-1]['level']==2 and not d['gates'][-1]['ok']:
                match(d, reason='INCONCLUSIVE: final radius exceeds 1/200')
    timely = trace(d,pending)
    if not timely and out['complete']:
        out.update(complete=False, reason='late terminal timestamp')
    out['terminal_timely'] = timely
    require(not any(k.split('.')[0] in ('pgm','producer','observed') for k in sys.modules),
            'producer imported in verifier')
    return decode(encode(out))


def main():
    model, evidence, query, arm, receipt, native, *budget = sys.argv[1:]
    checked = check(Path(model).read_bytes(), Path(evidence).read_bytes(), Path(query).read_bytes(),
                    arm, decode(Path(receipt).read_bytes()), decode(Path(native).read_bytes()),
                    float(budget[0]) if budget else 19.5)
    print(encode(checked))


if __name__ == '__main__':
    main()
