"""DENSE-QUERY-2 retrospective gate and work checks. No sampler or PGM imports.

Run python3 -I -B review_prefix.py /path/to/evidence > diagnostic.csv
after verifying the sealed evidence with the original offline verifier.
Reads only retained A/F data. Results never replace scores or imply new
intermediate certificates, operational timings or out-of-sample performance.
"""
import csv
from fractions import Fraction as Q
from hashlib import sha256
from itertools import combinations, permutations, product
import json
from math import ceil, floor, lcm, prod
from pathlib import Path
import sys

I = range(4)
T = 2**40
# Retrospective comparisons. L0 requests the endpoint and target, L1–L3 the target.
LEFT = ((32768, 32768), (16384, 16384), (8192, 8192), (16384, 8192))
SEAL = '791a13df3d5fb12aabe6516b54be987161701cccc8771878c79f408aa8cb0098'
SCHEDULE = '09a2612808c504f544a3bbf18e6126c984b2b62a8fc7add0ed8fdb715754f38b'


def read(path, digest):
    raw = path.read_bytes()
    assert sha256(raw).hexdigest() == digest, path
    return json.loads(raw)


def vertices(B):
    """Box-simplex vertices by solving one coordinate at a time."""
    for i in I:
        for v in product(*(B[j] for j in I if j != i)):
            d = 1 - sum(v)
            if B[i][0] <= d <= B[i][1]:
                yield v[:i] + (d,) + v[i:]


def project(B):
    lo, hi = map(sum, zip(*B))
    assert lo <= 1 <= hi and all(0 <= a <= b <= 1 for a, b in B)
    return [(max(a, 1-hi+b), min(b, 1-lo+a)) for a, b in B]


def radius(B):
    """Outward grid and normalized minimax radius from sorted widths."""
    B = project([(Q(floor(a*T), T), Q(ceil(b*T), T)) for a, b in project(B)])
    lo, hi = map(sum, zip(*B))
    c = min(1-lo, hi-1)
    w = sorted([b-a for a, b in B], reverse=True)
    lower = max([w[0]/2] + [(sum(w[:i])-c)/i for i in range(1,5)])
    return Q(ceil(lower*T), T)


def box(B):
    return [tuple(map(Q, row)) for row in B]


def integers(values):
    scale = lcm(*(x.denominator for x in values))
    return tuple(int(x*scale) for x in values)


def gate(p, a, t, ratios):
    if t is None:
        return radius([(min(p[j][x][0] for j in I), max(p[j][x][1] for j in I)) for x in I])
    lo, hi = [1]*4, [0]*4
    remote = tuple(integers(v) for v in set(vertices(t)))
    P = [[tuple(int(p[j][x][s]*T) for j in I) for s in range(2)] for x in I]
    for A in set(vertices(a)):
        rr = integers([sum(ai*rji for ai, rji in zip(A, rj)) for rj in ratios])
        for U in remote:
            w = tuple(rj*uj for rj, uj in zip(rr, U))
            tot = sum(w)*T
            assert tot > 0
            for x in I:
                lo[x] = min(lo[x], Q(sum(i*j for i, j in zip(P[x][0], w)), tot))
                hi[x] = max(hi[x], Q(sum(i*j for i, j in zip(P[x][1], w)), tot))
    return radius(list(zip(lo, hi)))


def invert(field):
    """Reconstruct all reached boxes from the sealed reciprocal sums."""
    n, k = len(field['free']), len(field['sites'])
    margin = Q(field['margin_m'])
    burn = ceil((Q(347,1000)*field['B'] + 20)*n/margin)
    eta = 8*margin/(1+8*margin)
    assert burn == field['burn_completed'] and eta == Q(field['eta'])
    assert field['ell'] == 23 and field['burn_exponent'] == 20
    assert Q(field['allocated_delta']) == Q(1, 32000000 if k == 2 else 48000000)
    assert field['status'] == 'CERTIFIED'
    out = {}
    for (m, ticks), (count, reported) in zip(field['tick_history'], field['history'], strict=True):
        assert m == count == field['checkpoints'][len(out)] and m > 23/eta
        scale = (m-23/eta)*2**30
        sites = {}
        for site, cells, pad in zip(field['sites'], ticks, field['padding_ticks'], strict=True):
            B = []
            for (u, v), width in zip(cells, pad, strict=True):
                shift = Q(1,4) + Q(width, 2**22)
                x, y = (Q(max(0, floor(T*(scale/z-shift))), T) for z in (u, v))
                B.append((x, 1-y))
            sites[site] = project(B)
        assert max(radius(b) for b in sites.values())*T == reported
        out[m] = sites, 4*n*burn + (36*n*n+16*k*n)*m
    return out


def check_slot(meta, receipt, audit):
    assert audit['verified'] and audit['complete'] and receipt['arm'] == meta['arm']
    cut = receipt['cut']
    K = [list(map(Q,row)) for row in cut['f']]
    ratios = [[a/b for a,b in zip(row, K[0])] for row in K]
    det = sum((-1)**sum(a>b for a,b in combinations(perm, 2)) *
              prod(K[i][perm[i]] for i in I) for perm in permutations(I))
    assert abs(det) == Q(3,32) and ratios == [list(map(Q, row)) for row in audit['ratios']]
    q, anchor = receipt['plan']['questions']['L0']['sites']
    looks = {nm: invert(data['result']['mechanism']['joint_field'])
             for nm, data in receipt['calls'].items()}
    original = {0: Q(audit['gates'][0]['radius'])}
    original.update({z['count']: Q(z['radius']) for z in audit['right_gates']})
    assert set(original) == {0, *looks.get('R', {})}
    for m0, m in LEFT:
        L = [looks['L'+str(i)][m if i else m0] for i in I]
        p, a = [v[q] for v, _ in L], L[0][0][anchor]
        left = sum(price for _, price in L)
        if m0 == 32768:
            assert p == [box(z) for z in audit['p']] and a == box(audit['a'])
        # Level 1 is available only when the receipt includes incident bounds.
        if 'coarse' in receipt:
            z = gate(p, a, box(receipt['coarse']['t']), ratios)
            if m0 == 32768:
                assert z == Q(audit['gates'][1]['radius'])
            yield (meta['slot'], meta['i'], meta['arm'], meta['target'], m0, m, 1, 0,
                   int(T*z), f'{float(z):.12f}', int(200*z <= 1), left)
        for n in original:
            t, price = None, left
            if n:
                site_boxes, right = looks['R'][n]
                B, = site_boxes.values()
                ordered = [B[j] for j, in cut['classes']]
                t = [(max(lo,x), min(hi,y)) for (lo,hi), (x,y)
                     in zip(ordered, box(receipt['coarse']['t']), strict=True)]
                price += right
            z = gate(p, a, t, ratios)
            if m0 == 32768:
                assert z == original[n]
            yield (meta['slot'], meta['i'], meta['arm'], meta['target'], m0, m, 2 if n else 0, n,
                   int(T*z), f'{float(z):.12f}', int(200*z <= 1), price)


def main(root):
    if not __debug__:
        raise SystemExit("Assertions must be enabled")
    seal = read(root/'sealed.json', SEAL)['slots']
    schedule = read(root/'schedule.json', SCHEDULE)
    results = []
    for meta in schedule[:36]:
        if meta['arm'] == 'G':
            continue
        names = [meta['slot']+'/'+name+'.json' for name in ('answer','audit')]
        results.extend(check_slot(meta, *(read(root/'slots'/name, seal[name]) for name in names)))
    assert len(results) == 102*len(LEFT)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('slot block arm target L0 L123 gate R radius_ticks radius pass products'.split())
    writer.writerows(results)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
