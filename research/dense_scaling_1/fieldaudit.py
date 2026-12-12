"""Receipt-only audit for DENSE-SCALING-1, based on dense_audit and FM44/45.

No production imports, solver calls, fitting or sample generation. The producer,
timing and allocation checks surrounding verify_field belong to publicaudit.
A positive result is conditional on the actual use of the verified build, chain
and statistics, strict arithmetic and independent uniform OS bits. A receipt
cannot authenticate a trajectory, the first hitting time or unretained sums.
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

import gmpy2 as gp
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
from rowgap import verify_gap
from research.fm44.replay import check, log_tick

GRID = 1 << 40
CUNIT = 1 << 22
SCORE = 1 << 30
CLOCK = [256, 512, 1024, 2048, 4096, 8192, 16384, 32768,
         49152, 65536, 81920, 98304, 114688, 131072, 196608, 262144]
DELTA = F(1, 10**6)
EPSILON = F(1, 200)
E = F(271828, 100000)
D = DELTA / 8


def sha(data):
    return hashlib.sha256(data).hexdigest()


def integer(value):
    check(type(value) is int, 'expected integer')
    return value


def same(left, right):
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(right, sort_keys=True, allow_nan=False)


def source(model, n):
    """Independent parser for exactly the unobserved, complete ladder law."""
    raw = Path(model).read_bytes()
    ev = Path(str(model) + '.evid').read_bytes()
    stream = iter(raw.split())
    check(n in (4, 8, 32, 64, 128) and next(stream) == b'MARKOV' and
          int(next(stream)) == n and ev == b'0 \n', 'source')
    check([int(next(stream)) for _ in range(n)] == [4]*n, 'cardinality')
    scopes = [(i,) for i in range(n)] + list(combinations(range(n), 2))
    check(int(next(stream)) == len(scopes), 'factor inventory')
    for scope in scopes:
        check(tuple(int(next(stream)) for _ in range(len(scope)+1)) == (len(scope), *scope), 'scope')
    tabs = {}
    B = 2*n
    for scope in scopes:
        check(int(next(stream)) == 4**len(scope), 'table volume')
        # Last index varies fastest, preserving directed row/column orientation.
        table = {x: F(next(stream).decode('ascii')) for x in product(range(4), repeat=len(scope))}
        high, low = max(table.values()), min(table.values())
        check(0 < low and high <= 16*low and all((1 << 24) % p.denominator == 0 and
              p.numerator.bit_length() <= 2048 for p in table.values()), 'positive dyadic law')
        ratio = high / table[(0,)*len(scope)]
        B += ((ratio.numerator-1)//ratio.denominator).bit_length()
        tabs[scope] = table
    check(next(stream, None) is None, 'trailing tokens')
    return dict(model_sha256=sha(raw), evidence_sha256=sha(ev)), tabs, B


def problem_digest(binding, tabs, selected, n):
    h = hashlib.sha256(b'query-problem-1')

    def put(x):
        b = x.to_bytes(max(1, (x.bit_length()+7)//8), 'big')
        h.update(b'+' + len(b).to_bytes(8, 'big') + b)

    for key in sorted(binding):
        h.update((key+binding[key]).encode('ascii'))
    for x in [n, *([4]*n), 0, len(tabs)]:
        put(x)
    for scope in tabs:
        put(len(scope))
        for i in scope:
            put(i)
    h.update(b'explicit' if selected else b'all_nonobserved')
    if selected:
        put(4)
        for s in range(4):
            for x in (2, 57*n//64, s):
                put(x)
    # The input digest does not include seconds. publicaudit checks clocks separately.
    for x in (1, 200, 1, 10**6, 1, 3 << 30):
        put(x)
    h.update(b'auto')
    return h.hexdigest()


def model_stats(tabs, B, n):
    """Offline descriptive work only. Bound sum of true log2(max/f0) outwards."""
    ratios, spans, ds = [], [], []
    max_range = F(1)
    for scope, tab in tabs.items():
        hi = max(tab.values())
        ratios.append(hi / tab[(0,)*len(scope)])
        max_range = max(max_range, hi / min(tab.values()))
        if len(scope) == 2:
            # Recreate centered ticks from directed log brackets without the fit.
            raw = [[int(log_tick(tab[i,j])) for j in range(4)] for i in range(4)]
            r = list(map(sum, raw))
            c = list(map(sum, zip(*raw)))
            z = [[raw[i][j] + (sum(r) - 4*r[i] - 4*c[j])//16
                  for j in range(4)] for i in range(4)]
            span = max(max(d)-min(d) for d in
                       ([a-b for a, b in zip(z[i], z[j])] for i,j in combinations(range(4), 2)))
            spans.append(span)
            ds.append(math.ceil(F((span+36)*2048, GRID)))

    def log_sum(direction):
        with gp.context(precision=160, round=direction):
            acc = gp.mpfr(0)
            for ratio in ratios:
                q = gp.mpq(ratio.numerator, ratio.denominator)
                acc += gp.log2(gp.mpfr(q))
            num, den = acc.as_integer_ratio()
            return F(int(num), int(den))

    lower, upper = log_sum(gp.RoundDown), log_sum(gp.RoundUp)
    added = B - 2*n
    factors, edges = len(tabs), len(ds)
    positive = sum(x>1 for x in ratios)
    positive_edges = sum(x>1 for x in ratios[n:])
    check(0 <= lower <= upper <= added, 'start debit bracket')
    if max_range < 2:
        check(added == positive, 'per-factor ceiling identity')
    return dict(B=B, factors=factors, edges=edges, entries=sum(map(len, tabs.values())),
                max_num_bits=max(p.numerator.bit_length() for t in tabs.values() for p in t.values()),
                max_den_bits=max(p.denominator.bit_length() for t in tabs.values() for p in t.values()),
                max_range=str(max_range), below_two=max_range<2, positive=positive,
                positive_edges=positive_edges, positive_fraction=str(F(positive, factors)),
                edge_fraction=str(F(positive_edges, edges)), log2_sum_lo=str(lower),
                log2_sum_hi=str(upper), ceiling_extra_lo=str(added-upper),
                ceiling_extra_hi=str(added-lower),
                min_mixed_ticks=min(spans), mean_mixed_ticks=str(F(sum(spans), edges)),
                max_mixed_ticks=max(spans), mixed_scale=GRID, mixed_abs_error_ticks=36,
                eligible_edges=sum(d<=1024 for d in ds), distinct_deltas=len(set(ds)),
                delta_min=min(ds), delta_max=max(ds),
                audit_mpfr160_log2=2*factors, audit_mpfr160_logs=32*edges)


def exponents(k):
    """Linear integer search with exact rational E. Both minima must exist."""
    check(1 <= k <= 128 and E < sum(F(1,math.factorial(i)) for i in range(10)), 'risk domain')
    a = next(x for x in range(1,257) if 1/(2*E**x) <= D/16)
    ell = next(x for x in range(1,257) if 128*k/E**x <= 15*D/16)
    check(a == 18 and (k not in (1,32,64,128) or
          ell == {1:21,32:25,64:25,128:26}[k]), 'risk prediction')
    return a, ell


def instruction(binding, sites, key, n):
    """Independent copy of the expected request-bound instruction content."""
    k = len(sites)
    check(sites in ([57*n//64], list(range(n))), 'field scope')
    a, ell = exponents(k)
    edges = n*(n-1)//2
    entries = 4*n+16*edges
    # Seven numeric bytes encode 1,200,1,10^6,1. No observed coordinates.
    descriptor = 8192+128*n+160*(n+edges)+128*(n+2*edges)+224*4*k+28
    workspace = (224<<20)+1024*entries+8192*n*n+2048*n*k+descriptor
    return dict(schema='pgm.joint-field/1', problem=key, binding=binding,
                free=list(range(n)), sites=sites, query_kind='explicit' if k==1 else 'all',
                epsilon=str(EPSILON), stride=8*n, workspace_bytes=workspace, source_entries=entries,
                gap='signed-row-geometry-mesh8', coefficients='conditional-innovation-22',
                entropy='independent OS bits', legacy_delta=str(D), allocated_delta=str(D),
                burn_exponent=a, ell=ell, tail_events=128*k, checkpoints=CLOCK)


def _unpack(text):
    compressed = b64decode(text, validate=True)
    # Maximum raw array is about 1 MiB. Reject runaway data and concatenated streams.
    stream = zlib.decompressobj()
    raw = stream.decompress(compressed, 4 << 20)
    check(stream.eof and not stream.unused_data and not stream.unconsumed_tail, 'proof framing')
    return BytesIO(raw)


def check_gram(a, tabs, n, require_positive=True):
    """Full witness audit. Negative analytical replays never receive credit."""
    with np.load(_unpack(a['gram_b64']), allow_pickle=False) as data:
        check(data.files == ['L'], 'Gram inventory')
        witness = data['L']
    return verify_gap([4]*n, tabs, [[i] for i in range(n)], witness, a['proof'], require_positive)


def support(a, k, n):
    raw = _unpack(a['coefficients_b64'])
    c = np.load(raw, allow_pickle=False)
    check(c.dtype == np.int32 and c.shape == (k, 4, n, 4) and not raw.read(1), 'coefficient tensor')
    check(sha(c.tobytes()) == a['coefficient_sha256'], 'coefficient digest')
    c = c.astype(np.int64)
    bounds = abs(c).max(axis=3)
    widths = (c.max(axis=3) - c.min(axis=3)).sum(axis=2)
    check(bounds.max() <= CUNIT and bounds.sum(axis=2).max() <= 24*CUNIT, 'control bound')
    check(widths.max() <= 32*CUNIT and same(widths.tolist(), a['padding_ticks']), 'support')
    return widths.tolist()


def prediction(n, k, B, margin, max_support_ticks):
    """Frozen continuous proxy, then next permitted look. No fit to observations."""
    a, ell = exponents(k)
    g = F(margin) / n
    eta = 8*n*g / (1+8*n*g)
    U = math.ceil((F(347,1000)*B+a)/g)
    c = F(1,4) + F(max_support_ticks,CUNIT)
    proxy = (1+2*c)*ell/(2*EPSILON*eta)
    look = next((x for x in CLOCK if x>=proxy), None)
    per_obs = 36*n*n + 16*k*n
    return dict(B=B, burn=U, stride=8*n, gap=str(g), eta=str(eta), ell=ell, burn_exponent=a,
                max_support_ticks=max_support_ticks, proxy_continuous=str(proxy), proxy_M=look,
                proxy_products=None if look is None else 4*n*U+per_obs*look)


def confidence(a, n, k, pred):
    eta, U, ell = F(pred['eta']), pred['burn'], pred['ell']
    check(integer(a['burn']) == integer(a['burn_completed']) == U and F(a['eta']) == eta,
          'burn or thinning')
    count = integer(a['observations'])
    check(count in CLOCK and count*eta > ell, 'positive confidence numerator')
    history = a['history']
    check(len(history) == CLOCK.index(count)+1, 'history length')
    for i, pair in enumerate(history):
        check(len(pair)==2 and integer(pair[0]) == CLOCK[i] and
              0 <= integer(pair[1]) <= GRID, 'reporting prefix')
        if pair[0]*eta <= ell:
            check(pair[1] == GRID, 'no confidence numerator')
        if pair[0] < count:
            check(pair[1]*200 > GRID, 'earlier completion')
    check(history[-1][1] == integer(a['radius_ticks']), 'last radius')
    check(2048%n == 0 and integer(a['random_uint64_consumed']) == integer(a['updates']) ==
          U + 8*n*count, 'consumed words')
    risk = 1/(2*E**pred['burn_exponent']) + 128*k/E**ell
    check(risk <= D, 'field spending')
    return count, F(ell)/eta, risk


def _point(box, row_points):
    """Verify exact minimax by feasibility at the claimed radius and not one tick less."""
    check(all(0<=l<=u<=GRID for l,u in box) and
          sum(l for l,_ in box) <= GRID <= sum(u for _,u in box), 'raw box infeasible')
    lo = [max(x, GRID-sum(b for j, (_, b) in enumerate(box) if j != s)) for s, (x, _) in enumerate(box)]
    hi = [min(y, GRID-sum(b for j, (b, _) in enumerate(box) if j != s)) for s, (_, y) in enumerate(box)]
    p = [int(v[1]) for v in row_points]
    check(sum(p)==GRID and all(v==(l,x,u) and l<=x<=u for v,l,x,u in zip(row_points,lo,p,hi)),
          'normalized point or exact endpoints')
    radius = max(max(x-l,u-x) for x,l,u in zip(p,lo,hi))
    formerly_lo = [max(l,u-radius+1) for l,u in zip(lo,hi)]
    formerly_hi = [min(u,l+radius-1) for l,u in zip(lo,hi)]
    check(any(a>b for a,b in zip(formerly_lo,formerly_hi)) or
          not sum(formerly_lo)<=GRID<=sum(formerly_hi), 'nonminimal radius')
    # Among minimizers the published point must be lexicographically greatest.
    for i,x in enumerate(p):
        check(x == min(hi[i], lo[i]+radius, GRID-sum(p[:i])-
                       sum(max(l,u-radius) for l,u in zip(lo[i+1:],hi[i+1:]))), 'point tie break')
    return radius, lo, hi


def check_points(a, answers, sites, widths, count, penalty):
    radius = integer(a['radius_ticks'])
    check(integer(a['point_scale']) == GRID and 0 <= 200*radius <= GRID, 'requested epsilon')
    reciprocal = a['reciprocal_sum_ticks']
    check(len(reciprocal) == len(sites), 'reciprocal site inventory')
    check(set(answers) == set(product(sites, range(4))), 'answer inventory')
    attained, max_excess = 0, F(0)
    for i, site in enumerate(sites):
        box, row_points = [], []
        check(len(reciprocal[i]) == 4, 'reciprocal labels')
        for state, pair in enumerate(reciprocal[i]):
            offset = F(1, 4) + F(widths[i][state], CUNIT)
            check(len(pair)==2 and all(count*(SCORE//80+1) <= integer(t) <= count*(5*SCORE+2) < 2**63
                                       for t in pair), 'reciprocal range')
            # The arithmetic and harmonic means imply this pairwise necessary
            # condition, even after subtracting a guard and rounding ticks up.
            excess = 1 + 2*offset - sum(F(count*SCORE, t) for t in pair)
            check(excess >= 0, 'reciprocal pair violates harmonic bound')
            max_excess = max(max_excess, excess)
            left, right = [max(0, math.floor(GRID*((count-penalty)*SCORE/t-offset))) for t in pair]
            box.append((left, GRID-right))
            row = answers[site, state]
            x = tuple(F(row[key])*GRID for key in ('lo','point','hi'))
            check(row['guarantee']=='PAC' and all(v.denominator==1 for v in x), 'grade or point grid')
            row_points.append(x)
        attained = max(attained, _point(box, row_points)[0])
    check(radius == attained, 'achieved radius')
    return radius, max_excess


def _instruction_check(a, binding, sites, key, n):
    expected = instruction(binding, sites, key, n)
    check(same({k:a[k] for k in expected}, expected) and
          a['problem_fingerprint']==key and same(a['groups'], [[i] for i in range(n)]),
          'field request mismatch')


def _spectral(a, tabs, n, require_positive):
    sw = a['spectral_work']
    solves = integer(sw['eigensolves'])
    check(integer(sw['pairs']) == n*(n-1)//2 and integer(sw['dimension']) == 4*n and
          (solves == 1 or (solves == 24 and 4*n<=320)), 'fit dimensions or solve count')
    stats = check_gram(a, tabs, n, require_positive=require_positive)
    check(F(stats['margin']) == F(a['margin_m']) <= 1, 'margin mismatch')
    stats.update(eigensolves=solves)
    return stats


def verify_field(a, answers, sites, binding, tabs, B, key, n, native, diagnostic=False):
    """Only for an actual field producer. No legacy publication can be credited here."""
    k = len(sites)
    _instruction_check(a, binding, sites, key, n)
    check(a['method_id']=='joint-field-innovation-v1' and a['status']=='CERTIFIED' and
          not a.get('legacy_attempted') and a['gap_method']=='rowgeom' and integer(a['B'])==B,
          'field delivery')
    check(same(a['native_build'], native) and native['uses_request_seed'] is False and
          native['independent_uniform_bits_assumed'] is True and
          native['binary_sha256']==a['binary_sha256'] and
          native['source_sha256']=='f5715e80526d6928b51029f6e43a0ba597f9a220cadb0610e55722d4d6b70cd7'
          and 'clang' in native['compiler_version'].lower() and
          {'-ffp-model=strict','-ffp-contract=off','-fno-fast-math'} <= set(native['flags']) and
          'random_seed_hex' not in a and native['random_source']=='getrandom(GRND_NONBLOCK)' and
          a['random_source']=='Linux getrandom(GRND_NONBLOCK), independent uniform bits, request seed unused',
          'frozen native identity or entropy')
    stats = _spectral(a, tabs, n, True)
    widths = support(a, k, n)
    pred = prediction(n, k, B, stats['margin'], max(map(max, widths)))
    count, penalty, risk = confidence(a, n, k, pred)
    radius, excess = check_points(a, answers, sites, widths, count, penalty)
    return dict(status='VERIFIED', purpose='diagnostic' if diagnostic else 'public',
                observations=count, coordinates=len(answers), radius_ticks=radius,
                max_harmonic_deficit=str(excess), risk_upper=str(risk), problem=key,
                audit_endpoint_floors=8*k, audit_support_entries=16*k*n,
                **binding, **stats, **pred)


def verify_reconstruction(a, tabs, B, n, binding=None):
    """Analytical replay of whatever a single offline construction retained.

    Pass the independent source() binding to tie this record back to the model.
    If omitted, this routine only checks its internal problem identity.
    """
    sites = a['sites']
    k = len(sites)
    if binding is None:
        binding = a['binding']
    key = problem_digest(binding, tabs, k==1, n)
    _instruction_check(a, binding, sites, key, n)
    success = a['status']=='POSITIVE_CONSTRUCTION'
    check((success or a['status']=='CONSTRUCTION_REFUSED') and
          not {'observations','random_uint64_consumed','updates','native_build'}.intersection(a),
          'construction only')
    stats = dict(status=a['status'], public_credit=False, problem=key)
    if 'coefficients_b64' not in a:
        check(not success and 'gram_b64' not in a, 'missing coefficient witness')
        return stats
    check(integer(a['B'])==B, 'construction start bound')
    widths = support(a, k, n)
    c = np.load(_unpack(a['coefficients_b64']), allow_pickle=False)
    j = sites.index(57*n//64)
    check(sha(c[j:j+1].tobytes()) == a['single_sha256'], 'single coefficient slice')
    stats.update(B=B, max_support_ticks=max(map(max, widths)),
                 single_max_support_ticks=max(widths[j]), coefficient_sha256=a['coefficient_sha256'],
                 single_sha256=a['single_sha256'])
    if 'gram_b64' not in a:
        check(not success, 'missing reconstruction Gram')
        return stats
    stats.update(_spectral(a, tabs, n, success))
    sw = a['spectral_work']
    top = sw['initial_top']
    check(math.isfinite(top) and sw['tops'][0]==top and
          stats['eigensolves']==len(sw['tops'])==(24 if 4*n<=320 and -.07<1-top<.17 else 1)
          and same(sw['cost_ticks'], a['proof']['cost_ticks']), 'construction trace')
    if success:
        pred = prediction(n, k, B, stats['margin'], stats['max_support_ticks'])
        check(pred['eta']==a['eta'] and pred['burn']==a['burn'], 'reconstructed burn')
        stats.update(pred)
    return stats
