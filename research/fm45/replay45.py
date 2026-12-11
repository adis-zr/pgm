"""Independent FM45 algebraic replay, given the reported observation statistics.

    python research/fm45/replay45.py INPUT.uai RECORD.json WITNESS.npz

The source, separator sums, rational decoders, margin, warm start, risk union,
score inversion and original-coordinate publication are checked here. The
recorded shift set and observer plan must have been fixed before sampling.
This does not authenticate samples, decoder evaluation in the native loop,
PRNG, timing or memory. No inference engine is imported.
"""
from fractions import Fraction as F
from itertools import product
import json
import math
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research.fm44 import replay as old

check, T, Q = old.check, old.T, old.Q
MAX_STATES = 16


def states(cards, scope):
    return product(*(range(cards[i]) for i in scope))


def eliminate(cards, free, tabs, order, query, steps=None):
    """Rebuild messages and query kernels by scalar enumeration of each local bag.

    A decoder maps a lexicographic separator tuple to a probability vector over
    one original variable. When the next elimination touches its separator,
    average that vector over the new conditional law, retaining every new axis.
    """
    check(isinstance(order, list) and all(type(i) is int for i in order)
          and len(set(order)) == len(order) and set(order) <= set(free), 'elimination order')
    factors, decoders, scale = dict(tabs), {}, F(1)
    if steps is not None:
        check(len(steps) == len(order), 'step count')
    for index, v in enumerate(order):
        incident = [s for s in factors if v in s]
        boundary = tuple(sorted({j for s in incident for j in s if j != v}))
        check((v,) in incident and len(boundary) <= 2, 'elimination boundary')
        if steps is not None:
            step = steps[index]
            check(step['v'] == v and step['boundary'] == list(boundary)
                  and step['fill'] is (len(boundary) == 2 and boundary not in factors), 'step trace')
        bucket = [(s, factors.pop(s)) for s in incident]
        carried = {i: (s, table) for i, (s, table) in decoders.items() if v in s}
        for s, _ in carried.values():
            check(set(s)-{v} <= set(boundary), 'decoder separator is not a clique')
        outputs = {i: {} for i in carried}
        if v in query:
            outputs[v] = {}
        message = {}
        for y in states(cards, boundary):
            x = dict(zip(boundary, y))
            w = []
            for a in range(cards[v]):
                x[v] = a
                w.append(math.prod(f[tuple(x[j] for j in s)] for s, f in bucket))
            mass = sum(w)
            check(mass > 0, 'zero message')
            message[y] = mass
            if v in query:
                outputs[v][y] = tuple(z / mass for z in w)
            for i, (s, decoder) in carried.items():
                # Form the joint numerator before dividing by this local mass.
                numerator = [F(0)]*cards[i]
                for a, weight in enumerate(w):
                    x[v] = a
                    old_row = decoder[tuple(x[j] for j in s)]
                    for j, value in enumerate(old_row):
                        numerator[j] += value * weight
                outputs[i][y] = tuple(z / mass for z in numerator)
        decoders.update({i: (boundary, f) for i, f in outputs.items()})
        if not boundary:
            scale *= message[()]
        else:
            previous = factors.get(boundary)
            merged = {y: value * (previous[y] if previous is not None else 1)
                      for y, value in message.items()}
            factor_scale = max(merged.values())
            factors[boundary] = {y: value/factor_scale for y, value in merged.items()}
            scale *= factor_scale
    return factors, decoders, scale


def decoder_hash(cards, decoders):
    canonical = []
    for i, (scope, table) in sorted(decoders.items()):
        entries = []
        for y in states(cards, scope):
            row = table[y]
            check(len(row) == cards[i] and min(row) > 0 and sum(row) == 1, 'decoder simplex')
            entries.extend(map(str, row))
        canonical.append([i, list(scope), entries])
    return old.digest(json.dumps(canonical, separators=(',', ':')).encode())


def query_ids(req, d, free):
    raw = req['variables']
    if isinstance(raw, str):
        q = free if raw.lower() == 'all' else list(map(int, raw.split(',')))
    else:
        q = raw
    check(isinstance(q, list) and q and all(type(i) is int for i in q)
          and sorted(q) == d['variables'] and len(set(q)) == len(q)
          and set(q) <= set(free), 'query')
    return sorted(q)


def validate_labels(d, cards, retained, query, decoders):
    groups = d['groups']
    check(len(groups) == d['n_blocks'] and groups and
          all(isinstance(g, list) and g and all(type(i) is int for i in g) for g in groups)
          and sorted(i for g in groups for i in g) == retained
          and all(math.prod(cards[i] for i in g) <= MAX_STATES for g in groups), 'partition')
    owner = {i: r for r, g in enumerate(groups) for i in g}
    check(set(decoders) == set(query)-set(retained), 'decoder inventory')
    for scope, _ in decoders.values():
        check(set(scope) <= set(retained), 'stale separator')
    labels = d['labels']
    assigned = {}
    for r, i, a in labels:
        check(all(type(v) is int for v in (r, i, a)) and 0 <= r < len(groups)
              and i in query and 0 <= a < cards[i], 'label index')
        if i in decoders:
            scope = decoders[i][0]
            check(not scope or set(groups[r]).intersection(scope), 'wrong decoder observer')
        else:
            check(owner[i] == r, 'wrong ordinary observer')
        check(assigned.setdefault(i, r) == r, 'inconsistent variable observer')
    expected = sorted([assigned[i], i, a] for i in query for a in range(cards[i]) if i in assigned)
    K = sum(cards[i] for i in query)
    check(expected == labels and len(labels) == K == d['K'] == d['published'] == len(d['sums'])
          and d['scale'] == T, 'original inventory')
    return K


def verify_scores(d, cards, query, eps, delta, eta, decoders):
    bets, K = d['shifts'], d['K']
    check(isinstance(bets, list) and bets and all(type(j) is int and 0 <= j < 6 for j in bets)
          and len(set(bets)) == len(bets), 'shift indices')
    ell = old.ceil_log(4*K*len(old.CLOCK)*len(bets)/delta)
    check(d['ell'] == ell and F(d['penalty']) == ell/eta, 'risk')
    counts = d['counts']
    active = {r for r, _, _ in d['labels']}
    history = d['history']
    check(history and len(counts) == len(d['groups'])
          and all(type(t) is int and (t in old.CLOCK if r in active else t == 0)
                  for r, t in enumerate(counts)), 'local clock')
    last = history[-1]
    check(min(counts[r] for r in active) == last['M']
          and sum(counts) <= last['steps'] <= d['steps'] and last['complete'] is True, 'checkpoint')
    keys = {str(i) for i in query}
    check(keys == set(d['points']) == set(d['boxes']) == set(d['empirical'])
          and all(len(d['empirical'][str(i)]) == cards[i] for i in query), 'answer inventory')
    bounds = {str(i): [] for i in query}
    for (r, i, a), row in zip(d['labels'], d['sums'], strict=True):
        n = counts[r]
        check(len(row) == 13 and all(type(x) is int and 0 <= x < 2**64 for x in row)
              and row[0] <= n*Q, 'observation range')
        mu = F(row[0], n*Q)
        check(row[0]/Q/n == d['empirical'][str(i)][a], 'observed mean')
        if i in decoders:
            # Every observed conditional average must lie in the convex hull
            # of the exact decoder values, up to Q32 truncation and roundoff.
            values = [p[a] for p in decoders[i][1].values()]
            check(min(values)-F(2,Q) <= mu <= max(values)+F(2,Q), 'decoder mean range')
        sides = []
        for pos, mean in ((1, mu), (7, 1-mu)):
            for j, c in enumerate(old.SHIFTS):
                check(n*Q/(c+mean+F(2,Q)) <= row[pos+j] <= n*(Q/c+32), 'harmonic range')
            sides.append(max([0] + [math.floor(T*((n-ell/eta)*Q/row[pos+j]-old.SHIFTS[j]))
                                    for j in bets]))
        bounds[str(i)].append([sides[0], T-sides[1]])
    radius = width = 0
    for key, values in bounds.items():
        p = d['points'][key]
        check(len(p) == len(values) and all(type(x) is int for x in p) and sum(p) == T, 'simplex')
        box = []
        for j, (l, u) in enumerate(values):
            others = values[:j] + values[j+1:]
            lo = max(l, T-sum(z[1] for z in others))
            hi = min(u, T-sum(z[0] for z in others))
            check(0 <= lo <= p[j] <= hi <= T, 'point')
            box.append([lo, hi])
            radius = max(radius, p[j]-lo, hi-p[j])
            width = max(width, hi-lo)
        check(box == d['boxes'][key], 'interval')
    check(radius/T == d['worst_radius'] == last['radius']
          and width/(2*T) == d['half_width'] == last['half']
          and radius <= eps*T, 'radius')
    return radius/T


def replay(path, record, witness):
    from research.fm45.verifygap import verify_gap

    raw = record.read_bytes()
    d = json.loads(raw)
    check(d['complete'] is True and d['route'] == 'pac' and d['outcome'] == 'COMPLETE'
          and d['positive_mass_witness'] is True and d['guarantee'] == 'experimental PAC',
          'not complete PAC')
    cards, free, tabs = old.source(path, d['binding'])
    ep = Path(str(path) + '.evid')
    ev = ep.read_bytes() if ep.exists() else b'0'
    check(old.digest(ev) == d['binding']['evidence_sha256'] and
          len(ev.split()) == 1 + 2 * len(d['binding']['evidence']), 'evidence count')
    req, groups = d['request'], d['groups']
    eps, delta = F(req['epsilon']), F(req['delta'])
    check(0 < eps < 1 and 0 < delta < 1 and req['route'] in ('pac', 'auto')
          and type(req['seed']) is int and 0 <= req['seed'] < 2**64, 'request')
    query = query_ids(req, d, free)
    trace = d.get('elimination')
    order = [] if trace is None else trace['order']
    factors, decoders, scale = eliminate(cards, free, tabs, order, query,
                                        (trace or {}).get('steps'))
    if trace is not None:
        check(scale == F(trace['scale']), 'elimination scale')
    checksum = decoder_hash(cards, decoders)
    check(checksum == d['decoder_hash'], 'decoder hash')
    retained = sorted(set(free)-set(order))
    K = validate_labels(d, cards, retained, query, decoders)
    margin = verify_gap(cards, factors, groups, witness, d['proof'])
    check(0 < margin <= 1, 'margin')
    gap, eta = margin/len(groups), margin/(1+margin)
    B = old.min_mass(cards, factors, groups)
    burn = math.ceil((F(347*B, 1000)+old.ceil_log(2/delta))/gap)
    check((gap, eta, B, burn) == (F(d['g']), F(d['eta']), d['B'], d['burn']), 'gap or burn')
    radius = verify_scores(d, cards, query, eps, delta, eta, decoders)
    return dict(status='PASS', scope='PAC algebra given observed sums, no trajectory or resource verification',
                model_sha256=d['binding']['model_sha256'], record_sha256=old.digest(raw),
                witness_sha256=old.digest(witness.read_bytes()), decoder_hash=checksum,
                eliminated=len(order), decoders=len(decoders), K=K, margin=str(margin),
                burn=burn, radius=radius)


if __name__ == '__main__':
    try:
        print(json.dumps(replay(*(Path(p) for p in sys.argv[1:]))))
    except Exception as error:
        print(json.dumps(dict(status='FAIL', reason=f'{type(error).__name__} {error}')))
        sys.exit(1)
