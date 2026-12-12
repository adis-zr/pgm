"""Validation on just the six sealed tiny fixtures. No inference entry."""
from copy import deepcopy
from fractions import Fraction as F
import hashlib, json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meter import read,write,require

def deterministic(root):
    import producer as p
    exact=read(root/'inputs/exact.json')
    fixtures=[]
    def box(xs): return [[F(x),F(x)] for x in xs]
    for i in range(5):
        for q in 'XY':
            comp=exact[str(i)]['composition'][q]
            p0,p1,a=[box(comp[key]) for key in ('p0','p1','a0')]
            ratios=[F(y)/F(x) for x,y in zip(comp['f0'],comp['f1'])]
            r=p.linear(a,ratios)
            require(r==[F(comp['r'])]*2,'r identity')
            t=F(comp['t'])
            whole=[F(0),F(1)]
            for loose in ([False,True] if i==0 and q=='Y' else [False]):
                bounds=[whole,whole if loose else [t,t],[t,t]]
                gates=[p.gate(j,p0,p1,r,x) for j,x in enumerate(bounds)]
                first=next(g['level'] for g in gates if g['ok'])
                if i in (0,1): require(first==(0 if q=='X' else 2 if loose else 1),'exact gate')
                for g in gates:
                    require(sum(g['point'])==1 and all(l<=F(y)<=h
                            for (l,h),y in zip(g['box'],comp['point'])),'exact mixture')
                fixtures.append(dict(i=i,q=q,loose=loose,first=first,p0=p0,p1=p1,
                                     a=a,ratios=ratios,gates=gates))
    a=[[F(1,8),F(3,8)]]*4
    ratios=[F(1,2),F(1,2),F(2),F(2)]
    r=p.linear(a,ratios)
    require(r==[F(7,8),F(13,8)],'nontrivial simplex')
    gate=p.gate(0,a,a,r,whole)
    fixtures.append(dict(i=None,q=None,loose=True,first=None,p0=a,p1=a,a=a,ratios=ratios,gates=[gate]))
    write(root/'gate_tests.json',fixtures)


def gate_checks(root):
    import verify, fieldcheck
    tests=read(root/'gate_tests.json')
    require({0,1,2}.issubset({item['first'] for item in tests}),'all levels')
    for item in tests:
        for g in item['gates']:
            verify.gate(item['p0'],item['p1'],item['a'],item['ratios'],g['t'],g['level'],g)
    return [fieldcheck.exponents(F(1,10**6)/factor,k) for factor,k in [(8,1),(32,1),(32,2)]]

def compare(root):
    samples=[]
    exact=read(root/'inputs/exact.json')
    for r in read(root/'plan.json')['controls']:
        s=root/'slots'/r['slot']
        d=read(s/'answer.json')
        u=read(s/'audit.json')
        require(read(s/'supervision.json')['ok'] and read(s/'audit_supervision.json')['ok'],'supervision')
        require(not read(s/'cost.json')['discrepancies'],'work')
        if r['kind']!='normal':
            require(not d['answers'] and not u['complete'] and d['outcome']=='REFUSE' and
                    d['reason'].startswith('UNSUPPORTED:' if r['kind']=='unsupported' else 'DEADLINE:'),'control refusal')
            samples.append(dict(slot=r['slot'],reason=d['reason']))
            continue
        truth=list(map(F,exact[str(r['i'])][r['target']]))
        answers=sorted(d['answers'],key=lambda x:x['state'])
        require(d['outcome']=='COMPLETE' and len(answers)==4 and
                all(F(a['lo'])<=p<=F(a['hi']) and abs(F(a['point'])-p)<=F(1,200)
                    for a,p in zip(answers,truth)),'tiny truth '+r['slot'])
        total=sum(F(a['point']) for a in answers)
        require((u['complete'] and total==1) or
                (r['arm']=='G' and u['fields'][0]['exact'] and total!=1),'publication')
        samples.append(dict(slot=r['slot'],grade=d['guarantee'],sum=total,
               truth=truth,answers=answers,max_error=max(abs(F(a['point'])-p) for a,p in zip(answers,truth)),
               first=u['first'],credited=u['complete']))
    return samples

def mutations(root,native):
    import verify,base64,zlib,numpy as np,io
    slot=root/'slots/c09'
    m,e,q=[(slot/name).read_bytes() for name in ('model.uai','model.uai.evid','query.json')]
    original=read(slot/'answer.json')
    require(verify.check(m,e,q,'F',original,native)['complete'],'unmutated receipt')
    rejected={}
    for tag in ('source','transpose','ratio','class','risk','Gram','sums','normalization','updates','coefficient'):
        d=deepcopy(original)
        raw=m
        k=d['calls']['L0']['result']['mechanism']['joint_field']
        if tag=='source': raw=m+b'\n'
        if tag=='transpose':
            lines=m.decode().splitlines()
            ix=4+int(lines[3])+2*d['cut']['bridge_index']+1
            tab=lines[ix].split()
            lines[ix]=' '.join(tab[4*b+a] for a in range(4) for b in range(4))
            raw=('\n'.join(lines)+'\n').encode()
            require(raw!=m,'symmetric test bridge')
            d['binding']['model_sha256']=hashlib.sha256(raw).hexdigest()
        if tag=='ratio': del d['local']['r']
        if tag=='class': d['cut']['classes'].reverse()
        if tag=='risk': d['risk']['L0']='1/1000000'
        if tag=='Gram':
            with np.load(io.BytesIO(zlib.decompress(base64.b64decode(k['gram_b64']))),allow_pickle=False) as z:
                matrix=z['L'].copy()
            matrix[0,0]=1<<29
            f=io.BytesIO()
            np.savez(f,L=matrix)
            k['gram_b64']=base64.b64encode(zlib.compress(f.getvalue())).decode()
        if tag=='sums': k['reciprocal_sum_ticks'][0][0][0]+=10**9
        if tag=='normalization': d['answers'][0]['point']=str(F(d['answers'][0]['point'])+F(1,2**40))
        if tag=='updates': k['updates']+=1
        if tag=='coefficient': k['coefficient_sha256']='0'*64
        try: verify.check(raw,e,q,'F',d,native)
        except (ValueError,AssertionError,KeyError,ArithmeticError) as exc:
            rejected[tag]=type(exc).__name__+' '+str(exc)[:160]
        else: raise ValueError('accepted '+tag)
    write(root/'mutations.json',rejected)

if __name__=='__main__':
    action,root,native=sys.argv[1:]
    root=Path(root)
    if action=='math': deterministic(root)
    else:
        mutations(root,read(Path(native)))
        write(root/'risks.json',gate_checks(root))
        write(root/'truth_checks.json',compare(root))
    print('OK',action)

