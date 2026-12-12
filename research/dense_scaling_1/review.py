"""Independent, archive-specific review of DENSE-SCALING-1. Standard library only.

Usage: python3 -I -B review.py raw > review.json
Verify archive identity before extraction. This supplements the full proof replay.
It never loads an engine, regenerates a path, changes the evidence or accepts a new answer.
"""
import base64
import csv
import hashlib
import itertools
import json
import math
from fractions import Fraction as F
from pathlib import Path
import sys
import zlib

if not __debug__:
    raise SystemExit("Run with assertions enabled")

G = 2**40
CLOCK = [256, 512, 1024, 2048, 4096, 8192, 16384, 32768, 49152, 65536, 81920,
         98304, 114688, 131072, 196608, 262144]
INDEX = 'a40591d4d4c843e94f023cc44f94eedeb6010033e176fb30524d2ae7b0cd6bb1'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def start_bits(path, n):
    """Every observed factor contributes either zero or one extra bit."""
    it = iter(path.read_text().split())
    assert next(it) == "MARKOV" and int(next(it)) == n
    assert [int(next(it)) for _ in range(n)] == [4]*n
    count = int(next(it))
    assert count == n + n*(n-1)//2
    sizes = []
    for _ in range(count):
        arity = int(next(it))
        sizes.append(4**arity)
        for _ in range(arity):
            next(it)
    assert sizes == [4]*n + [16]*(count-n)
    bits = 2*n
    for size in sizes:
        assert int(next(it)) == size
        v = [F(next(it)) for _ in range(size)]
        assert max(v) < 2*min(v)
        bits += v[0] < max(v)
    assert next(it, None) is None
    return bits


def power_bound(m, n):
    """Reference arithmetic for powers of two only. Compare with the exact rational."""
    h = 8*n
    scale = 2**64
    x = scale*m/n
    assert x.denominator == 1 and h == 1 << (h.bit_length()-1)
    x = int(x)
    for _ in range(h.bit_length()-1):
        x = (x*(2*scale-x))//scale
    lower = F(x, scale)
    exact = 1-(1-m/n)**h
    assert 8*m/(1+8*m) < lower <= exact < lower+F(h, scale)
    return lower


def radius(lo, hi):
    """Exact normalized integer minimax via all subsets, without bisection."""
    assert sum(lo) <= G <= sum(hi)
    r = max((u-l+1)//2 for l, u in zip(lo, hi))
    for mask in range(1, 16):
        d = mask.bit_count()
        a = sum(hi[j] if mask >> j & 1 else lo[j] for j in range(4))
        b = sum(lo[j] if mask >> j & 1 else hi[j] for j in range(4))
        r = max(r, (a-G+d-1)//d, (G-b+d-1)//d)
    lower = [max(l, u-r) for l, u in zip(lo, hi)]
    upper = [min(u, l+r) for l, u in zip(lo, hi)]
    assert all(l <= u for l, u in zip(lower, upper)) and sum(lower) <= G <= sum(upper)
    return r


def check_box(g, eta, rows=None):
    scale = (g['observations']-F(g['ell'])/eta)*2**30*G
    result = 0
    for i, site in enumerate(g['sites']):
        lo, hi = [], []
        for (a, b), pad in zip(g['reciprocal_sum_ticks'][i], g['padding_ticks'][i], strict=True):
            shift = G//4 + pad*2**18
            lo.append(scale//a - shift)
            hi.append(G - (scale//b - shift))
        # These archived final looks need neither clipping nor simplex tightening.
        assert len(lo) == 4 and all(0 < l <= u < G for l, u in zip(lo, hi))
        assert all(l >= G-sum(hi)+u and u <= G-sum(lo)+l for l, u in zip(lo, hi))
        r = radius(lo, hi)
        result = max(r, result)
        if rows is not None:
            total = 0
            for j, (l, u) in enumerate(zip(lo, hi)):
                row = rows[site, j]
                assert row['guarantee'] == 'PAC' and row['source'] == dict(backend='response', attempt=0)
                assert F(row['lo'])*G == l and F(row['hi'])*G == u
                point = F(row['point'])*G
                assert point.denominator == 1 and l <= point <= u and max(u-point, point-l) <= r
                total += point
            assert total == G
    return result


def conditional_interval(g, eta, alternative):
    """Only if both boxes are interior, unprojected and the widths dominate r."""
    N, old = g['history'][-1]
    alpha = (N-g['ell']/alternative)/(N-g['ell']/eta)
    constants = []
    min_width = 1
    for row in g['padding_ticks']:
        c = [F(1, 4)+F(t, 2**22) for t in row]
        min_width = min(min_width, (1+2*min(c))*g['ell']/(N*alternative))
        constants.extend(v+F(1, 2) for v in c)
        constants.extend((sum(c)+d)/4 for d in (1, 3))
    assert 1 < alpha < F(1001, 1000) and min_width > F(old, G)
    base = alpha*old/G
    return [float(base-(alpha-1)*max(constants)-F(4, G)),
            float(base-(alpha-1)*min(constants)+F(4, G))]


def audit_corrections(root):
    """Replacement audit_work entries, plus distinct producer counters. Preserve archived rows."""
    out = {}
    data = read(root/'tables/reconstructions.json')
    assert sorted(data) == ['128-A-75', '128-A-80']
    for name, item in data.items():
        rec = read(root/'reconstruction'/('r'+name)/'answer.json')
        g = rec['mechanism']['joint_field']
        assert rec['diagnostic']['sampling'] is False and g['status'] == 'POSITIVE_CONSTRUCTION'
        assert not item['replay']['public_credit'] and 'observations' not in g
        work = item['audit_work']
        proof = work['field_proof']
        assert proof['reciprocal_floors'] == 1024 and proof['minimax_checks'] == 128
        assert g['coefficient_sha256'] == item['replay']['verified']['coefficient_sha256']
        assert g['single_sha256'] == item['replay']['verified']['single_sha256']
        proof.update(reciprocal_floors=0, minimax_checks=0)
        work.update(hash_inputs=['model', 'evidence', 'problem', 'coefficients', 'singleton_slice'],
                    coefficient_decode_passes=2, gram_decode_passes=1,
                    coefficient_hash_bytes=2**20, singleton_slice_hash_bytes=8192,
                    tag='derived, offline construction audit only')
        packing = {}
        for array in ('gram', 'coefficients'):
            s = g[array+'_b64']
            z = base64.b64decode(s, validate=True)
            packing[array] = dict(int32_payload_bytes=2**20, framed_bytes=len(zlib.decompress(z)),
                                  zlib_bytes=len(z), base64_bytes=len(s))
        out[name] = dict(audit_work=work, producer_packing=packing, producer_gram_int32_casts=2,
                         producer_singleton_hash_bytes=8192, public_credit=False)
    return out


def review(root):
    assert sha(root/'SHA256SUMS') == INDEX
    lines = (root/'SHA256SUMS').read_text().splitlines()
    assert len(lines) == 735
    for line in lines:
        digest, name = line.split('  ', 1)
        assert sha(root/name) == digest
    calls = {r['slot']: r for r in csv.DictReader((root/'tables/calls.csv').read_text().splitlines())}
    assert len(calls) == 48
    slots, attempts, requested, answers = 0, [0, 0], [0, 0], [0, 0]
    costs, words = [0, 0], [0, 0]
    late, cases, summaries, hits, common = [], {}, {}, 0, 0
    for i, j, t, q in itertools.product(range(3), range(2), range(2), range(2)):
        n, key, strength, scope = (32, 64, 128)[i], 'AB'[j], (75, 80)[t], ('SINGLE', 'ALL')[q]
        k = n if q else 1
        stem = f'{n}-{key}-{strength}'
        path = root/'inputs'/(stem+'.uai')
        if not q:
            B = start_bits(path, n)
        for h in range(2):
            arm = (i+j+t+q+h) % 2
            slot = f'{slots:02}'
            slots += 1
            log = root/'primary'/slot
            expected = dict(n=n, key=key, strength=strength, scope=scope, K=4*k,
                            slot=slot, stem=stem, arm=('current', 'previous')[arm])
            assert read(log/'start.json')['row'] == expected
            call, a, row = read(log/'call.json'), read(log/'answer.json'), calls[slot]
            assert sha(log/'answer.json') == row['answer_sha256']
            assert sha(path) == a['binding']['model_sha256'] == row['model_sha256']
            assert a['epsilon'] == '1/200' and a['delta'] == '1/1000000'
            assert a['mode'] == 'auto' and a['policy'] == 'automatic' and a['seed'] == 1
            assert a['memory_mib'] == 3072 and a['requested_budget_s'] == 19.5
            assert call['status'] == 0 and not call['killed'] and not call['residual']
            assert call['wall_s'] <= call['watchdog_s'] == 20
            assert max(call['peak_tree_rss_bytes'], call['single_process_peak_bytes']) <= 3*2**30
            if call['wall_s'] > 19.5:
                late.append(slot)
            attempts[arm] += len(a['attempts'])
            requested[arm] += 4*k
            rows = {(x['variable'], x['state']): x for x in a['answers'] if x['guarantee'] != 'NOT_PUBLISHED'}
            assert len(rows) == a['published'] == int(row['coordinates'])
            answers[arm] += len(rows)
            if arm:
                assert not rows
                continue
            g = a['attempts'][0]['mechanism']['joint_field']
            assert g['sites'] == (list(range(n)) if q else [57*n//64])
            assert g['B'] == B and g['stride'] == 8*n and g['checkpoints'] == CLOCK
            assert not g['native_build']['uses_request_seed']
            assert g['spectral_work']['eigensolves'] == (1 if n == 128 else 24)
            m = 1 - F(max(g['proof']['score_ticks']), 4*G)
            assert m == F(g['margin_m']) > 0
            eta = 8*m/(1+8*m)
            assert eta == F(g['eta'])
            alt = power_bound(m, n)
            if not q:
                summaries[stem] = (g['proof'], g['padding_ticks'][0], rows)
            else:
                proof, pad, single = summaries[stem]
                assert proof == g['proof'] and pad == g['padding_ticks'][57*n//64]
                for coord in single.keys() & rows.keys():
                    u, v = single[coord], rows[coord]
                    assert max(F(u['lo']), F(v['lo'])) <= min(F(u['hi']), F(v['hi']))
                    common += 1
            U = math.ceil(n*(F(347, 1000)*B+18)/m)
            M = g['observations']
            assert U == g['burn'] == g['burn_completed'] == int(row['U'])
            used = U + 8*n*M
            assert used == g['random_uint64_consumed'] == int(row['words'])
            assert ((used+8191)//8192)*65536 == int(row['refill_bytes'])
            core = 4*n*(used+n*M)+16*k*n*M
            assert core == int(row['core'])
            cost_index = int(not rows)
            costs[cost_index] += core
            words[cost_index] += used
            ell = g['ell']
            assert ell == (21 if k == 1 else 25 if n < 128 else 26)
            assert F(1, 2)/F('2.71828')**18 + 128*k/F('2.71828')**ell <= F(1, 8000000)
            c = F(1, 4) + F(max(map(max, g['padding_ticks'])), 2**22)
            proxy = (1+2*c)*ell*100/eta
            predicted = next(v for v in CLOCK if v >= proxy)
            assert predicted == int(row['M_star'])
            look, ticks = g['history'][-1]
            assert [p[0] for p in g['history']] == [v for v in CLOCK if v <= M]
            case = dict(**expected, core_products=core, burn_products=4*n*U, consumed_words=used,
                        observations=M, last_look=look, radius_ticks=ticks, published=len(rows),
                        predicted_look=predicted, fixed_power_proxy=float(proxy*eta/alt))
            if rows:
                assert g['status'] == 'CERTIFIED' and len(rows) == 4*k and look == M
                assert call['wall_s'] <= 19.5 and a['wall_s'] <= 19.5
                assert check_box(g, eta, rows) == ticks == g['radius_ticks'] and 200*ticks <= G
                case['fixed_power_radius_ticks_same_sums'] = check_box(g, alt)
                assert case['fixed_power_radius_ticks_same_sums'] < ticks
                hits += predicted == M
            else:
                assert g['reason'] == 'joint field sampling' and g['refusal_kind'] == 'DEADLINE'
                assert 'reciprocal_sum_ticks' not in g and 200*ticks > G
                if strength == 75:
                    case['conditional_radius_if_interior_and_unprojected'] = conditional_interval(g, eta, alt)
            cases[slot] = case
    assert slots == 48 and requested == [3632, 3632] and answers == [1576, 0]
    assert len(summaries) == 12 and common == 32 and late == ['28', '43']
    assert len(cases) == 24 and sum(bool(v['published']) for v in cases.values()) == 18
    return dict(index=INDEX, indexed_files=len(lines), primary=slots, attempts_current_previous=attempts,
                requested_current_previous=requested, published_current_previous=answers,
                cold_overruns=late, shared_intervals_overlapping=common, look_hits=hits,
                products_completed_censored=costs, words_completed_censored=words,
                current=cases, reconstruction_corrections=audit_corrections(root))


if __name__ == '__main__':
    print(json.dumps(review(Path(sys.argv[1])), sort_keys=True, indent=2))
