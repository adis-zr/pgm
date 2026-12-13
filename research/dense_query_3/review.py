"""Independent, offline DENSE-QUERY-3 review. Run after the published replay.

Re-use the earlier Field Marshal's DQ2 exact inversion and vertex calculation,
then reconstruct every F allocation and enumerate all admissible paths without
the DQ3 producer, oracle, scorer or inference package. Also compare to one
fixed terminal allocation for both targets. With --wider, consider opening R
later and price products and the number of R openings separately. Both extras
are retrospective. No change to scores, methods or certificates.
"""
import csv
import importlib.util
import itertools
import json
import sys
from fractions import Fraction as Q
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / 'dense_query_2' / 'review.py'
spec = importlib.util.spec_from_file_location('earlier', BASE)
math2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(math2)
SEAL = '3adc58dd996bb9c567a8a8372714d13ec1f874208b8cec95fbf1cd85b6ba733c'
PLAN = '2719fe68093fb7ab0271bef84fa35d07910d471ceb753016c0343c952b4c59ff'


def trajectory(s):
    v = [8192]*4 + [0]
    yield (0, *v)
    yield (1, *v)
    v[-1] = 256
    yield (2, *v)
    for j in (*s, 0, 1, 2, 3):
        v[j] *= 2
        yield (2, *v)


def all_states(d):
    q, a = d['plan']['questions']['L0']['sites']
    f = [list(map(Q, row)) for row in d['cut']['f']]
    ratios = [[y/x for y,x in zip(r,f[0])] for r in f]
    cut = [j for j, in d['cut']['classes']]
    assert sorted(cut) == list(range(4))
    logs = {name:math2.invert(v['result']['mechanism']['joint_field'])
            for name,v in d['calls'].items()}
    incident = math2.box(d['coarse']['t'])
    states = set(itertools.chain.from_iterable(map(trajectory, ORDERS)))
    assert len(states) == 70
    result = {}
    for state in states:
        level,*counts,n = state
        left = [logs['L'+str(i)][m] for i,m in enumerate(counts)]
        p = [b[q] for b,_ in left]
        cost = sum(w for _,w in left)
        t = incident if level else None
        if n:
            raw,pr = logs['R'][n]
            cost += pr
            b, = raw.values()
            t = [(max(lo,b[j][0]),min(hi,b[j][1])) for j,(lo,hi) in zip(cut,incident)]
        z = math2.gate(p,left[0][0][a],t,ratios)
        result[state] = (cost,z,z<=Q(1,200))
    return result


ORDERS = sorted(set(itertools.permutations((0,1,2,3,4,4,4))))


def compare(root, k, grid):
    def stop(table, order):
        state = next(v for v in trajectory(order) if table[v][2])
        return [table[state][0], 'success', list(state)]

    x,y = grid[k,'X'],grid[k,'Y']
    assert x.keys() == y.keys()
    prices = {o:(stop(x,o),stop(y,o)) for o in ORDERS}
    separate = [min(v[i][0] for v in prices.values()) for i in (0,1)]
    common = min(a[0]+b[0] for a,b in prices.values())
    ties = [o for o,(a,b) in prices.items() if a[0]+b[0]==common]
    assert len(ORDERS)==840
    seen = set()
    with (root/'tables/F_orders.csv').open() as source:
        for r in csv.DictReader(source):
            if int(r['key']) != k:
                continue
            order = tuple(4 if j=='R' else int(j[1:]) for j,n in json.loads(r['order']))
            assert order not in seen
            seen.add(order)
            a,b = prices[order]
            assert a==json.loads(r['X']) and b==json.loads(r['Y'])
            assert a[0]+b[0] == int(r['W'])
            assert str(order in ties) == r['common_optimal_observed']
    assert seen==set(ORDERS)
    fixed,v = min((x[v][0]+y[v][0],v) for v in x if x[v][2] and y[v][2])
    return dict(key=k, separate=separate, common=common, common_gap=common-sum(separate),
                ties=len(ties), witness=prices[ties[0]], fixed_terminal_products=fixed,
                fixed_terminal_state=v, stop_saving=fixed-common)


LEVELS = (8192, 16384, 32768)


def sufficient(d):
    """Every sufficient widened state, with its first sufficient stage."""
    q, a = d['plan']['questions']['L0']['sites']
    f = [list(map(Q, row)) for row in d['cut']['f']]
    ratios = [[y/x for y,x in zip(r,f[0])] for r in f]
    cut = [j for j, in d['cut']['classes']]
    logs = {name:math2.invert(v['result']['mechanism']['joint_field'])
            for name,v in d['calls'].items()}
    coarse = math2.box(d['coarse']['t'])
    out = {}
    for left in itertools.product(LEVELS, repeat=4):
        data = [logs['L'+str(i)][m] for i,m in enumerate(left)]
        p = [v[q] for v,_ in data]
        anchor = data[0][0][a]
        cost = sum(price for _,price in data)
        for n in (0,256,512,1024,2048):
            if n:
                raw,extra = logs['R'][n]
                b, = raw.values()
                t = [(max(x,b[j][0]),min(y,b[j][1])) for j,(x,y) in zip(cut,coarse)]
                z = math2.gate(p,anchor,t,ratios)
                stage = 2
            else:
                extra = 0
                z = math2.gate(p,anchor,None,ratios)
                stage = 0
                if 200*z>1:
                    z = math2.gate(p,anchor,coarse,ratios)
                    stage = 1
            if 200*z<=1:
                out[(*left,n)] = (cost+extra,stage,str(z))
    return out


def outcomes(k,x,y):
    """Comparable terminal states characterize a single common order.

    Any earlier pass in a proposed witness reduces both work and the number
    of remote openings weakly. Both resources are monotone along a path.
    """
    start = (8192,)*4 + (0,)
    assert start not in x and start not in y
    assert all(b[-1] for b in y)
    def option(a,b):
        return (x[a][0]+y[b][0], a,b)
    def comparable(a,b):
        return all(i<=j for i,j in zip(a,b)) or all(i>=j for i,j in zip(a,b))
    cases = []
    for cap in (1,2):
        pairs = [option(a,b) for a in x for b in y if int(a[-1]>0)+int(b[-1]>0)<=cap]
        sep = min(pairs)
        common = min(z for z in pairs if comparable(*z[1:]))
        def show(t):
            w,a,b=t
            return dict(products=w,X=[a,x[a]],Y=[b,y[b]])
        cases.append(dict(max_remote_openings=cap, separate=show(sep), common=show(common),
                          common_minus_separate=common[0]-sep[0]))
    return dict(key=k,counts_per_target=405,passed=[len(x),len(y)],
                passed_without_R=[sum(1 for v in z if v[-1]==0) for z in (x,y)],cases=cases)


def main(root, wider):
    if not __debug__:
        raise RuntimeError('Enable assertions')
    seal = math2.read(root/'sealed.json', SEAL)
    grid = {}
    evaluate = sufficient if wider else all_states
    for q in math2.read(root/'schedule.json', PLAN):
        if q['arm']!='F':
            continue
        name=q['slot']+'/answer.json'
        d=math2.read(root/'slots'/name,seal['slots'][name])
        assert d['arm']=='F' and d['outcome']=='COMPLETE'
        grid[q['key'],q['target']] = evaluate(d)
    if wider:
        print(json.dumps([outcomes(k, grid[k,'X'], grid[k,'Y']) for k in (0,1)], indent=2))
        return
    seen=set()
    csv.field_size_limit(2**22)
    with (root/'tables/F_states.csv').open() as src:
        for row in csv.DictReader(src):
            k=int(row['key']),row['target']
            v=(int(row['level']),*json.loads(row['counts']))
            assert (k,v) not in seen
            seen.add((k,v))
            w,z,ok=grid[k][v]
            assert z==Q(row['radius']) and w==int(row['W']) and str(ok)==row['ok']
    assert len(seen)==280
    answer=[compare(root,k,grid) for k in (0,1)]
    print(json.dumps(dict(verified_gates=len(seen), orders_checked=2*len(ORDERS),
                          pairs=answer), indent=2))


if __name__=='__main__':
    if len(sys.argv) != 2 and sys.argv[2:] != ['--wider']:
        raise SystemExit('usage: review.py PATH_TO_EVIDENCE [--wider]')
    main(Path(sys.argv[1]), len(sys.argv) == 3)
