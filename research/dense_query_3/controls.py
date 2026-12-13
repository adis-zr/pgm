"""Frozen checks on seven tiny fixtures. No inference calls.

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
import math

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


from design import compare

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



# Deliberately keep the original c01 F checks separate from the continuing driver.
PROGRESS = dict(increment='contract mismatch at ticks_delta', continuity='contract mismatch at handle',
                allowed='mismatch in allowed', chosen='mismatch in chosen',
                forecast='mismatch in forecasts', tie='mismatch in ties',
                extra_gate='first sufficient stop', absent='missing dispatched research record')
REJECTIONS = {**BAD, **PROGRESS, 'absent_G':'missing dispatched G record',
              'clock':'mismatch in cutoff'}


def mutation_slot(tag):
    return 'c14' if tag in PROGRESS else 'c07' if tag == 'absent_G' else 'c01'


def damage(tag,d,raw):
    if tag in BAD:
        return alter(tag,d,raw)
    if tag == 'clock':
        d['budget']['cutoff'] = math.nextafter(d['budget']['cutoff'],math.inf)
    elif tag == 'absent_G':
        del d['public']
    elif tag == 'absent':
        d['calls'].clear()
    else:
        look=d['calls']['R']['result']['mechanism']['joint_field']['looks'][-1]
        action=d['actions'][0]
        if tag == 'increment':
            look['ticks_delta'][0][0][0] += 1
        elif tag == 'continuity':
            look['handle'] += 1
        elif tag == 'allowed':
            action['allowed'].clear()
        elif tag == 'chosen':
            action['chosen']=['R',32768]
        elif tag == 'forecast':
            action['forecasts'][0]['score']='-1'
        elif tag == 'tie':
            action['ties'].clear()
        elif tag == 'extra_gate':
            d['gates'].append(deepcopy(d['gates'][-1]))
    return raw


def mutations(root, native, replay=False):
    import verify
    path = root/'tampered'
    if not replay:
        path.mkdir()
    rejected = {}
    sources = {}
    for tag, reason in REJECTIONS.items():
        name=mutation_slot(tag)
        slot = root/'slots'/name
        arm = dict(c01='F',c14='P',c07='G')[name]
        if name not in sources:
            m,e,q=[(slot/x).read_bytes() for x in ('model.uai','model.uai.evid','query.json')]
            original=read(slot/'answer.json')
            check=verify.check(m,e,q,arm,original,native)
            require(check['complete'] or arm=='G' and check['fields'][0]['exact'], 'unmutated '+name)
            sources[name]=(m,e,q,original)
        m,e,q,original=sources[name]
        d=deepcopy(original)
        raw=damage(tag,d,m)
        require(d!=original or raw!=m,'ineffective tamper '+tag)
        file=path/(tag+'.json')
        evidence=dict(original='slots/'+name, model=raw.decode('ascii'), receipt=d)
        if replay:
            require(read(file)==evidence,'mutation record '+tag)
        else:
            write(file,evidence)
        try:
            if tag in ('absent_G','absent'):
                import audit_one, tempfile
                with tempfile.TemporaryDirectory() as tmp:
                    case=Path(tmp)
                    for src in slot.iterdir():
                        if src.name!='answer.json':
                            (case/src.name).symlink_to(src.resolve())
                    write(case/'answer.json',d)
                    audit_one.inspect(case,arm,native)
            else:
                verify.check(raw,e,q,arm,d,native)
        except Exception as exc:
            rejected[tag]=dict(exception=type(exc).__name__,reason=str(exc),expected=reason)
        else:
            rejected[tag]=dict(exception=None,reason=None,expected=reason)
    if replay:
        require(rejected==read(root/'mutations.json'),'mutation replay')
    else:
        write(root/'mutations.json',rejected)
    require(len(rejected)==23 and all(r['reason']==r['expected'] for r in rejected.values()),
            'specific tamper rejection '+str(rejected))
    return True


def check_mutations(root,native):
    return mutations(root,native,replay=True)


def synthetic(root):
    import producer as p
    from unittest.mock import patch
    times=[]
    start=1018.689013696
    for i in (0,2):
        s=start+i*math.ulp(start)
        c=s+19.5
        require((c-s-19.5)*(1 if i==0 else -1)>0,'rounding case')
        for arm in 'GAFHCP':
            require(p.clock_ok(arm,float(repr(s)),float(repr(c))),'round trip')
            for bad in (math.inf, -math.inf, math.nan, math.nextafter(c,math.inf),
                        math.nextafter(c,-math.inf)):
                require(not p.clock_ok(arm,s,bad),'accepted bad time')
        for now in (math.nextafter(c,-math.inf),c,math.nextafter(c,math.inf)):
            with patch.object(p.time,'monotonic',return_value=now):
                try:
                    p.poll(c,'test')
                    open_work=True
                except p.Refusal:
                    open_work=False
            require(open_work==(now<c),'expiry poll')
            times.append(dict(start=s,cutoff=c,reverse=c-s,now=now,poll=open_work,
                              timely_publication=now<=c))
    # Each width 1/128 qualifies for the naive half-width test but even
    # the best normalized point needs 3/512. All ticks are exact dyadics.
    narrow=[[F(127,512),F(131,512)] for i in range(4)]
    box,point,rho,_=p.minimax(narrow,p.Meter({},'test'))
    require(rho==F(3,512) and rho>p.EPS and sum(point)==1,'width alone')
    whole=[[F(0),F(1)] for i in range(4)]
    uniform=[[F(1,4)]*2 for i in range(4)]
    ratios=[[F(1)]*4 for i in range(4)]
    distant=[[[F(13 if i==j else 1,16)]*2 for i in range(4)] for j in range(4)]
    names=['L0','L1','L2','L3','R']
    prices=[37888,37376,37376,37376,333312]
    d=dict(arm='P',cut=dict(classes=[[i] for i in range(4)]),operations={},
           local=dict(ratios=ratios),
           calls={k:dict(forecast=dict(products_per_observation=v)) for k,v in zip(names,prices)})
    p.initialize_order(d,[F(1)]*4)
    require(d['priority']==list(range(4)), 'canonical unary ties')
    def choose(counts,ps,t):
        cur=p.gate(2,ps,uniform,ratios,t)
        require(not cur['ok'],'unresolved fixture')
        cur.update(counts=counts,p=ps)
        return p.rank_action(d,cur)
    base=[8192]*4+[256]
    left=choose(base,[uniform,uniform,whole,uniform],uniform)
    remote=choose(base,distant,whole)
    zero=choose(base,[whole]*4,whole)
    require(list(left['chosen'])==['L2',16384] and list(remote['chosen'])==['R',512],
            'real action direction')
    require(zero['ties']==zero['allowed'] and list(zero['chosen'])==['L0',16384]
            and all(not F(f['score']) for f in zero['forecasts']), 'tie or zero')
    tail=[]
    for i in range(5):
        counts=[32768]*i+[16384]*(4-i)+[2048]
        act=choose(counts,[whole]*4,whole)
        if i<4:
            require(list(act['chosen'])==['L'+str(i),32768], 'tail order')
        else:
            require(act is None,'exhausted grid')
        tail.append(act)
    write(root/'synthetic.json',dict(clock=times,narrow=narrow,rho=rho,left=left,
                                     remote=remote,zero=zero,tail=tail))


def failure_checks(root):
    import audit_one, score, tempfile
    import shutil
    from design import controls
    result={}
    for row in controls()[-6:]:
        if row['kind'] not in ('budget','kill','unsupported'):
            continue
        rec=score.slot(root,row)[0]
        require(rec['same_input'] and not rec['complete'] and rec['verified_coordinates']==0,
                'censored credit')
        result[row['slot']]=[rec['classification'],rec['core_products']]
    require(result['c11']==['pre-dispatch refusal',0] and
            result['c15']==['dispatched interruption',None],'loss classification')
    # Make an *explicitly synthetic* G instance of a documented late opening.
    # Reuse the bind-only c11 envelope without creating a public-engine path.
    src=root/'slots/c11'
    with tempfile.TemporaryDirectory() as tmp:
        test=Path(tmp)
        folder=test/'slots/c11'
        folder.mkdir(parents=True)
        (test/'inputs').symlink_to((root/'inputs').resolve())
        for name in ['model.uai','model.uai.evid','query.json','isolation.json','audit_supervision.json']:
            shutil.copyfile(src/name,folder/name)
        row=dict(controls()[11],arm='G',kind='synthetic')
        write(folder/'start.json',dict(row=row))
        d=read(src/'answer.json')
        u=read(src/'supervision.json')
        c=u['start']+19.5
        d.update(arm='G')
        d['budget'].update(cutoff=c,solve_cutoff=None)
        d['nondispatch'].update(arm='G',at=c,budget=d['budget'])
        d['transitions'][-1]['at']=c
        u.update(end=c+.01,cold_s=(c+.01)-u['start'],budget_s=19.5,cutoff=c,
                 violation='late',ok=False)
        u['command'][-3:]=['G',repr(u['start']),repr(c)]
        ticks=[u['start']]+[a for a,_ in u['polls']]+[u['end']]
        u['gap_s']=max(y-x for x,y in zip(ticks,ticks[1:]))
        write(folder/'answer.json',d)
        write(folder/'supervision.json',u)
        write(folder/'nondispatch.json',d['nondispatch'])
        write(folder/'publication.json',dict(cutoff=c,visible=c,timely=True,
            bytes=(folder/'answer.json').stat().st_size,encode_write_s=0.,encode_write_cpu_s=0.))
        audit_one.run(folder,'G',read(root.parent/'setup/native.json'),folder)
        rec=score.slot(test,row)[0]
        require(rec['classification']=='pre-dispatch refusal' and not rec['complete']
                and rec['core_products']==0 and rec['same_input'], 'G bind-only')
        result['synthetic_G']=dict(classification=rec['classification'],complete=False,
                                    core_products=0,cutoff=c,receipt=d)
    return result


def independent(root):
    import oracle, verify
    obj=read(root/'synthetic.json')
    require(len(obj['clock'])==6 and all(t['poll']==(t['now']<t['start']+19.5) and
            t['timely_publication']==(t['now']<=t['start']+19.5) and
            t['cutoff']==t['start']+19.5 for t in obj['clock']), 'clock transport')
    require(verify.normalized([[F(x) for x in row] for row in obj['narrow']])[2]
            ==F(obj['rho'])==F(3,512),'independent radius')
    require([obj[k]['chosen'][0] for k in ('left','remote','zero')]==['L2','R','L0'] and
            obj['zero']['allowed']==obj['zero']['ties'] and
            [a['chosen'] for a in obj['tail'][:-1]]==[['L'+str(i),32768] for i in range(4)]
            and obj['tail'][-1] is None,'synthetic decisions')
    return oracle.selftest()


if __name__=='__main__':
    action,root,native=sys.argv[1:]
    root=Path(root)
    if action=='math':
        deterministic(root)
        synthetic(root)
    else:
        import traceback
        failed=[]
        for name,test in [('risks',gate_checks),('failures',failure_checks),('truth_checks',compare),('oracle',independent),
                          ('tamper',lambda path:mutations(path,read(Path(native))))]:
            try:
                write(root/(name+'.json'),test(root))
            except Exception:
                traceback.print_exc()
                failed.append(name)
        require(not failed, 'failed checks '+str(failed))
    print('OK',action)
