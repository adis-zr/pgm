"""Offline exact audit of dense public receipts, run in a separate process.

The audit reconstructs the original conditioned tables and QueryProblem
identity independently, then checks the archived spectral witness algorithm,
risk spending, coefficient support and inversion. The OS stream and elapsed
time cannot be authenticated by replay. No solver code is imported.
"""
from base64 import b64decode
from fractions import Fraction as F
import hashlib
from io import BytesIO
from itertools import combinations, product
import json
import math
from pathlib import Path
import sys
import zlib

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
from dense_rowgap import verify_gap
from research.fm44.replay import check

GRID = 1 << 40
CUNIT = 1 << 22
SCORE = 1 << 30
CLOCK = [256, 512, 1024, 2048, 4096, 8192, 16384, 32768,
         49152, 65536, 81920, 98304, 114688, 131072, 196608, 262144]
DELTA = F(1, 10**6)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def integer(value):
    check(type(value) is int, 'expected integer')
    return value


def source(model):
    """Independent parser restricted to the qualification generator."""
    raw = model.read_bytes()
    ev = Path(str(model) + '.evid').read_bytes()
    stream = iter(raw.split())
    check(next(stream) == b'MARKOV' and int(next(stream)) == 64 and ev.split() == [b'0'], 'source')
    check([int(next(stream)) for _ in range(64)] == [4]*64, 'cardinality')
    scopes = [(i,) for i in range(64)] + list(combinations(range(64), 2))
    check(int(next(stream)) == len(scopes), 'factor inventory')
    for scope in scopes:
        check(tuple(int(next(stream)) for _ in range(len(scope)+1)) == (len(scope), *scope), 'scope')
    tabs = {}
    B = 128
    for scope in scopes:
        check(int(next(stream)) == 4**len(scope), 'table volume')
        table = {x: F(next(stream).decode('ascii')) for x in product(range(4), repeat=len(scope))}
        high, low = max(table.values()), min(table.values())
        check(0 < low and high <= 16*low, 'normalized factors')
        ratio = high / table[(0,)*len(scope)]
        B += ((ratio.numerator-1)//ratio.denominator).bit_length()
        tabs[scope] = table
    check(next(stream, None) is None, 'trailing tokens')
    return dict(model_sha256=sha(raw), evidence_sha256=sha(ev)), tabs, B


def problem_digest(binding, scopes, selected):
    h = hashlib.sha256(b'query-problem-1')

    def put(n):
        b = n.to_bytes(max(1, (n.bit_length()+7)//8), 'big')
        h.update(b'+' + len(b).to_bytes(8, 'big') + b)

    for key in sorted(binding):
        h.update((key+binding[key]).encode())
    for n in [64, *([4]*64), 0, len(scopes)]:
        put(n)
    for scope in scopes:
        put(len(scope))
        for i in scope:
            put(i)
    h.update(b'explicit' if selected else b'all_nonobserved')
    if selected:
        put(4)
        for s in range(4):
            for n in (2, 57, s):
                put(n)
    for n in (1, 200, 1, 10**6, 1, 3 << 30):
        put(n)
    h.update(b'auto')
    return h.hexdigest()


def support(a, k):
    c = np.load(BytesIO(zlib.decompress(b64decode(a['coefficients_b64'], validate=True))),
                allow_pickle=False)
    check(c.dtype == np.int32 and c.shape == (k, 4, 64, 4), 'coefficient tensor')
    check(sha(c.tobytes()) == a['coefficient_sha256'], 'coefficient digest')
    c = c.astype(np.int64)
    bounds = abs(c).max(axis=3)
    widths = (c.max(axis=3) - c.min(axis=3)).sum(axis=2)
    check(0 < bounds.max() <= CUNIT and bounds.sum(axis=2).max() <= 24*CUNIT, 'nonzero correction')
    check(widths.max() <= 32*CUNIT and widths.tolist() == a['padding_ticks'], 'support')
    return widths.tolist()


def confidence(a, attempt, k, margin, B):
    eta, g, burn = F(a['eta']), margin/64, integer(a['burn'])
    step = integer(a['stride'])
    check(step == 512 and 0 < eta <= step*g/(1 + step*g), 'thinning')
    check(integer(a['B']) == B and burn*g >= F(347, 1000)*B + 18, 'burn debit')
    ell, count = integer(a['ell']), integer(a['observations'])
    check(ell == (21 if k == 1 else 25) and count in CLOCK and count*eta > ell, 'confidence')
    check([integer(v[0]) for v in a['history']] == CLOCK[:CLOCK.index(count)+1], 'reporting times')
    check('random_seed_hex' not in a and
          any(s in a['random_source'] for s in ('getrandom', 'getentropy')), 'OS source')
    check(integer(a['burn_completed']) == burn and
          integer(a['random_uint64_consumed']) >= integer(a['updates']) == burn+count*step, 'entropy consumed')
    check(integer(a['burn_exponent']) == 18 and a['checkpoints'] == CLOCK and
          a['tail_events'] == k*4*2*len(CLOCK), 'confidence family')
    # Truncation gives a strict rational lower bound on e, so both terms
    # here err upward, including the two directions and all 16 looks.
    e_lower = sum(F(1, math.factorial(i)) for i in range(12))
    risk = 1/(2*e_lower**18) + 2*4*k*len(CLOCK)/e_lower**ell
    check(risk <= F(a['allocated_delta']) == F(a['legacy_delta']) ==
          F(attempt['delta'])/2 == DELTA/8, 'route allocation')
    return count, F(ell)/eta, risk


def check_points(a, answers, sites, widths, count, penalty):
    radius = integer(a['radius_ticks'])
    check(integer(a['point_scale']) == GRID and 0 <= 200*radius <= GRID, 'requested epsilon')
    reciprocal = a['reciprocal_sum_ticks']
    check(len(reciprocal) == len(sites), 'shape')
    for i, site in enumerate(sites):
        box = []
        check(len(reciprocal[i]) == 4, 'reciprocal shape')
        for state, pair in enumerate(reciprocal[i]):
            offset = F(1, 4) + F(widths[i][state], CUNIT)
            check(len(pair) == 2, 'direction count')
            check(all(0 < integer(t) <= count*(5*SCORE+2) < 2**63 for t in pair), 'reciprocal range')
            left, right = [max(0, math.floor(GRID*((count-penalty)*SCORE/t-offset))) for t in pair]
            box.append((left, GRID-right))
        lo = [max(x, GRID-sum(b for j, (_, b) in enumerate(box) if j != s)) for s, (x, _) in enumerate(box)]
        hi = [min(y, GRID-sum(b for j, (b, _) in enumerate(box) if j != s)) for s, (_, y) in enumerate(box)]
        total = 0
        for state in range(4):
            row = answers[site, state]
            l, p, h = (F(row[key])*GRID for key in ('lo', 'point', 'hi'))
            check(l.denominator == p.denominator == h.denominator == 1, 'off-grid row')
            check(l == lo[state] and h == hi[state] and row['guarantee'] == 'PAC', 'exact endpoints')
            check(0 <= l <= p <= h <= GRID and max(p-l, h-p) <= radius, 'point and radius')
            total += p
        check(total == GRID, 'normalized point')
    return radius


def audit(model, query, answer):
    result = json.loads(answer.read_bytes())
    request = json.loads(query.read_bytes())
    check(request['kind'] == 'marginal' and request['sites'] in ('all', [57]) and
          F(request['epsilon']) == F(1, 200) and F(request['delta']) == DELTA, 'request')
    selected = request['sites'] == [57]
    sites = [57] if selected else list(range(64))
    binding, tabs, B = source(model)
    key = problem_digest(binding, tabs, selected)
    check(result['policy'] == 'automatic' and result['mode'] == 'auto' and
          result['binding'] == binding and result['query_problem']['fingerprint'] ==
          result['execution_plan']['problem'] == key, 'public binding')
    check(result['outcome'] == 'COMPLETE' and result['guarantee'] == 'PAC' and
          result['positive_mass_witness'] is True and result['hard_deadline_respected'] is True,
          'public status')
    check(result.get('cli_requested_budget_s', result['requested_budget_s']) == 19.5 and result['requested_budget_s'] <= 19.5 and result['memory_mib'] == 3072 and
          F(result['delta']) == DELTA and F(result['epsilon']) == F(1, 200), 'public contract')
    answers = {(v['variable'], v['state']): v for v in result['answers']}
    check(len(answers) == len(result['answers']) == result['published'] == 4*len(sites) and
          set(answers) == set(product(sites, range(4))), 'original-coordinate scope')
    attempts = result['attempts']
    check(0 <= sum(F(r['delta']) for r in attempts) <= DELTA and
          all(F(r['delta']) >= 0 for r in attempts), 'total allocation')
    check(sum(map(F, result['risk_allocations'].values())) <= DELTA, 'prospective allocation')
    producers = {v['source']['attempt'] for v in answers.values()}
    check(len(producers) == 1, 'single producer')
    idx = integer(producers.pop())
    check(0 <= idx < len(attempts), 'producer index')
    attempt = attempts[idx]
    check(attempt['accepted'] is True and attempt['worker_problem'] == key and
          F(attempt['worker_delta']) == F(attempt['delta']) ==
          F(result['risk_allocations'][attempt['backend']]), 'worker contract')
    a = attempt['mechanism']['joint_field']
    check(a['method_id'] == 'joint-field-innovation-v1' and a['sites'] == sites and
          a['status'] == 'CERTIFIED' and a['groups'] == [[i] for i in range(64)] and
          a['native_build']['uses_request_seed'] is False and
          a['native_build']['binary_sha256'] == a['binary_sha256'] and
          a['binding'] == binding and a['problem_fingerprint'] == key, 'field identity')
    gram = BytesIO(zlib.decompress(b64decode(a['gram_b64'], validate=True)))
    margin = verify_gap([4]*64, tabs, [[i] for i in range(64)], gram, a['proof'])
    check(0 < margin == F(a['margin_m']) <= 1, 'margin')
    widths = support(a, len(sites))
    count, penalty, risk = confidence(a, attempt, len(sites), margin, B)
    radius = check_points(a, answers, sites, widths, count, penalty)
    return dict(status='VERIFIED', scope='conditional on original statistics and entropy assumptions',
                observations=count, coordinates=len(answers), radius_ticks=radius,
                margin=str(margin), risk_upper=str(risk), problem=key, **binding)


if __name__ == '__main__':
    print(json.dumps(audit(*map(Path, sys.argv[1:]))))
