"""Frozen checks on eight tiny fixtures. No inference calls.

Only the deterministic entry imports the producer's arithmetic. The checks entry
and standalone replay use the independent verifier without that package.
"""
import base64
from copy import deepcopy
from fractions import Fraction as F
import hashlib
import io
import json
from pathlib import Path
import sys
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from meter import read, write, require


def deterministic(root):
    import producer as p
    exact = read(root/'inputs/exact.json')
    fixtures = []
    def fixed(xs):
        return [[F(x), F(x)] for x in xs]

    whole = [[F(0), F(1)] for _ in range(4)]
    for i in range(5):
        for q in 'XY':
            comp = exact[str(i)]['composition'][q]
            responses, a, t = [fixed(row) for row in comp['p']], fixed(comp['a']), fixed(comp['t'])
            ratios = [[F(v)/F(base) for v, base in zip(vec, comp['f'][0])] for vec in comp['f']]
            for loose in ([False, True] if i == 0 and q == 'Y' else [False]):
                # Test exact and deliberately uninformative sound bounds separately.
                bounds = [whole, whole if loose else t, t]
                gates = [p.gate(level, responses, a, ratios, mass) for level, mass in enumerate(bounds)]
                first = next(g['level'] for g in gates if g['ok'])
                if i in (0, 1):
                    require(first == (0 if q == 'X' else 2 if loose else 1), 'exact gate')
                require(gates[-1]['r'] == fixed(comp['r']) and gates[-1]['h'] == fixed(comp['h']),
                        'exact normalizing weights')
                for g in gates:
                    require(sum(g['point']) == 1 and all(l <= F(y) <= h for (l,h), y in
                            zip(g['box'], comp['point'], strict=True)), 'mixture containment')
                fixtures.append(dict(i=i, q=q, loose=loose, first=first, p=responses, a=a,
                                     ratios=ratios, gates=gates))
    # A synthetic positive channel with compatible marginals. A is uniform
    # before absorption, f_j has entry 8 at j and 1 otherwise. Conditional on
    # A=i the query law has entry 13/16 at i, 1/16 elsewhere. The right box
    # is within 1/16 of uniform but the final answer is still too uncertain.
    a = [[x-F(1,500), x+F(1,500)] for x in [F(8,11)]+[F(1,11)]*3]
    t = [[F(7,32), F(9,32)] for _ in range(4)]
    ratios = [[F(8 if i == j else 1, 8 if i == 0 else 1) for i in range(4)] for j in range(4)]
    responses = [fixed([F(1,16) + F(3,4)*F(8 if i == j else 1, 11) for i in range(4)])
                 for j in range(4)]
    gates = [p.gate(level, responses, a, ratios, mass) for level, mass in
             enumerate([whole, [[F(1,8), F(3,8)] for _ in range(4)], t])]
    require(gates[2]['r'][1] == [1-F(63,4000), 1+F(63,4000)] and not any(g['ok'] for g in gates),
            'wide final refusal')
    fixtures.append(dict(i=None, q=None, loose=True, first=None, p=responses, a=a, ratios=ratios, gates=gates))
    impossible = [[F(1,3), F(1,2)] for _ in range(4)]
    try:
        p.simplex(impossible)
    except p.Alarm as exc:
        require(str(exc) == 'box misses simplex', 'specific contradiction')
        write(root/'contradiction.json', dict(box=impossible, reason=str(exc)))
    else:
        raise ValueError('accepted impossible simplex')
    write(root/'gate_tests.json', fixtures)


def gate_checks(root):
    import verify, fieldcheck
    tests = read(root/'gate_tests.json')
    require(len(tests) == 12 and {0,1,2,None} == {item['first'] for item in tests}, 'all levels')
    for item in tests:
        gates = [verify.gate(item['p'], item['a'], item['ratios'], g['t'], g['level'], g)
                 for g in item['gates']]
        require(next((g['level'] for g in gates if g['ok']), None) == item['first'], 'gate rule')
    contradiction = read(root/'contradiction.json')
    try:
        verify.vertices(contradiction['box'])
    except ValueError as exc:
        require(str(exc) == 'contradictory probability simplex'
                and contradiction['reason'] == 'box misses simplex', 'contradiction reason')
    else:
        raise ValueError('verifier accepted impossible simplex')
    return [fieldcheck.exponents(F(1,10**6)/factor, k) for factor, k in [(8,1),(32,2),(48,1)]]


def compare(root):
    samples = []
    exact = read(root/'inputs/exact.json')
    for r in read(root/'plan.json')['controls']:
        s = root/'slots'/r['slot']
        d, u = read(s/'answer.json'), read(s/'audit.json')
        require(read(s/'supervision.json')['ok'] and read(s/'audit_supervision.json')['ok'], 'supervision')
        require(not read(s/'cost.json')['discrepancies'], 'work')
        if r['kind'] != 'normal':
            reason = 'UNSUPPORTED: requires full rank bridge' if r['kind'] == 'unsupported' else 'DEADLINE:'
            require(not d['answers'] and not u['complete'] and d['outcome'] == 'REFUSE'
                    and d['reason'].startswith(reason), 'control refusal')
            samples.append(dict(slot=r['slot'], reason=d['reason']))
            continue
        if d['outcome'] == 'REFUSE' and r['i'] in (2,3,4) and r['arm'] != 'G':
            require(not d['answers'] and not u['complete'] and u['verified'] and
                    d['reason'].startswith(('FIELD_REFUSED:', 'INCONCLUSIVE:')), 'optional safe refusal')
            samples.append(dict(slot=r['slot'], reason=d['reason'], credited=False))
            continue
        truth = list(map(F, exact[str(r['i'])][r['target']]))
        answers = sorted(d['answers'], key=lambda x: x['state'])
        require(d['outcome'] == 'COMPLETE' and len(answers) == 4 and
                all(F(a['lo']) <= p <= F(a['hi']) and abs(F(a['point'])-p) <= F(1,200)
                    for a,p in zip(answers, truth)), 'tiny truth '+r['slot'])
        total = sum(F(a['point']) for a in answers)
        require((u['complete'] and total == 1) or
                (r['arm'] == 'G' and u['fields'][0]['exact'] and total != 1), 'publication')
        if r['arm'] == 'F':
            require('R' in d['calls'] and d['level'] == 2, 'mandatory remote solve')
        if r['arm'] == 'A' and r['i'] == 1 and r['target'] == 'X':
            require('R' not in d['calls'] and u['first'] in (0,1), 'early A stop')
        samples.append(dict(slot=r['slot'], grade=d['guarantee'], sum=total,
                       truth=truth, answers=answers, max_error=max(abs(F(a['point'])-p)
                       for a,p in zip(answers,truth)), first=u['first'], credited=u['complete']))
    return samples


BAD = dict(source='mismatch in binding', transpose='mismatch in cut', columns='mismatch in cut',
           ratio='mismatch in local', missing='subrequest prefix', risk='mismatch in risk',
           gram='Gram scores', earlier='look radius mismatch', skipped='earlier reported pass',
           misbound='published original labels', point='published original normalization',
           work='update or site rejection count', coefficient='coefficient digest')


def alter(tag, d, model):
    import numpy as np
    rec = d['calls']['L1']['result']['mechanism']['joint_field']
    if tag == 'source':
        return model+b'\n'
    if tag == 'transpose':
        lines = model.decode().splitlines()
        ix = 4+int(lines[3])+2*d['cut']['bridge_index']+1
        tab = lines[ix].split()
        lines[ix] = ' '.join(tab[4*b+a] for a in range(4) for b in range(4))
        raw = ('\n'.join(lines)+'\n').encode()
        require(raw != model and len(raw) == len(model), 'asymmetric test bridge')
        d['binding']['model_sha256'] = hashlib.sha256(raw).hexdigest()
        return raw
    if tag == 'columns':
        d['cut']['classes'].reverse()
    if tag == 'ratio':
        d['local']['ratios'][1][0] = str(F(d['local']['ratios'][1][0])+F(1,8))
    if tag == 'missing':
        del d['calls']['L2']
    if tag == 'risk':
        d['risk']['L0'] = '1/1000000'
    if tag == 'gram':
        with np.load(io.BytesIO(zlib.decompress(base64.b64decode(rec['gram_b64']))),
                     allow_pickle=False) as z:
            matrix = z['L'].copy()
        require(matrix.any(), 'nonzero original Gram')
        matrix.fill(0)
        f = io.BytesIO()
        np.savez(f, L=matrix)
        rec['gram_b64'] = base64.b64encode(zlib.compress(f.getvalue())).decode()
    if tag == 'earlier':
        m, ticks = rec['tick_history'][0]
        require(m < rec['observations'] and m*F(rec['eta']) > rec['ell'], 'usable earlier look')
        for row in ticks:
            for pair in row:
                pair[:] = [x + x//256 for x in pair]
    if tag == 'skipped':
        m, ticks = rec['tick_history'][-1]
        later = rec['checkpoints'][len(rec['history'])]
        extra = [[[x*later//m for x in pair] for pair in row] for row in ticks]
        rec['tick_history'].append([later, extra])
        rec['reciprocal_sum_ticks'] = extra
        rec['observations'] = later
        rec['history'].append([later, rec['radius_ticks']])
        rec['updates'] += (later-m)*rec['stride']
        rec['random_uint64_consumed'] += (later-m)*rec['stride']
    if tag == 'misbound':
        d['answers'][0]['variable'] = d['cut']['B']
    if tag == 'point':
        d['answers'][0]['point'] = str(F(d['answers'][0]['point'])+F(1,2**40))
    if tag == 'work':
        rec['updates'] += 1
    if tag == 'coefficient':
        rec['coefficient_sha256'] = '0'*64
    return model


def mutations(root, native, replay=False):
    import verify
    slot = root/'slots/c01'
    m, e, q = [(slot/name).read_bytes() for name in ('model.uai', 'model.uai.evid', 'query.json')]
    original = read(slot/'answer.json')
    require(verify.check(m,e,q,'F',original,native)['complete'], 'unmutated receipt')
    path = root/'tampered'
    if not replay:
        path.mkdir()
    rejected = {}
    for tag, reason in BAD.items():
        d = deepcopy(original)
        raw = alter(tag,d,m)
        require(d != original or raw != m, 'ineffective tamper '+tag)
        file = path/(tag+'.json')
        evidence = dict(original='slots/c01', model=raw.decode('ascii'), receipt=d)
        if replay:
            require(read(file) == evidence, 'mutation record '+tag)
        else:
            write(file, evidence)
        try:
            verify.check(raw,e,q,'F',d,native)
        except (ValueError, AssertionError, ArithmeticError) as exc:
            rejected[tag] = dict(exception=type(exc).__name__, reason=str(exc), expected=reason)
        else:
            rejected[tag] = dict(exception=None, reason=None, expected=reason)
    if replay:
        require(rejected == read(root/'mutations.json'), 'mutation replay')
    else:
        write(root/'mutations.json', rejected)
    require(len(rejected) == 13 and all(row['reason'] == row['expected'] for row in rejected.values()),
            'specific tamper rejection '+str(rejected))
    return True


def check_mutations(root, native):
    return mutations(root, native, replay=True)


if __name__ == '__main__':
    action, root, native = sys.argv[1:]
    root = Path(root)
    if action == 'math':
        deterministic(root)
    else:
        write(root/'risks.json', gate_checks(root))
        write(root/'truth_checks.json', compare(root))
        mutations(root, read(Path(native)))
    print('OK', action)
