"""Exact deterministic specification. No inference imports or outcome selection."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
from .common import save, sha

DOMAIN = 'PGM-FM36-fresh-v1'
SEED = 1701

def digest(*key):
    # JSON array, compact UTF-8, no locale or platform-dependent serialization.
    return hashlib.sha256(json.dumps([DOMAIN, SEED, *key], separators=(',', ':'),
                                    ensure_ascii=True).encode('ascii')).digest()

def pick(n, *key): return int.from_bytes(digest(*key), 'big') % n
def order(items, *key): return sorted(items, key=lambda i: (digest(*key, i), i))

def make(R, profile):
    M=R; drivers=list(range(2 if profile=='C' else 1)); ordinary=list(range(len(drivers),R))
    weights={i:1+pick(4,R,'weight',i) for i in ordinary}
    mu=F(1,4) if profile in 'BD' else F(1,64)
    priors={i:F(1,16) if i in drivers else mu*weights[i]/sum(weights.values()) for i in range(R)}
    supports={i:set(range(M)) for i in range(R)}
    if profile=='C':
        supports[0]=set(range(M//2)); supports[1]=set(range(M//2,M))
        permutation=order(range(M),R,'support-findings')
        offsets=order(range(M),R,'support-offsets')
        for rank,i in enumerate(ordinary):
            start=offsets[rank]
            supports[i]={permutation[(start+k)%M] for k in range(M//2)}
    factors=[((i,),[1-priors[i],priors[i]]) for i in range(R)]
    chains=[]; ev={}; nxt=R
    for j in range(M):
        connected=[i for i in range(R) if j in supports[i]]
        chain_order=order(connected,R,'chain',j)
        theta={i:(F(1,16) if profile=='D' else F(1,16*M)) if i in drivers
               else (F(1,4),F(1,2),F(3,4))[pick(3,R,'inhibition',j,i)] for i in connected}
        leak=(F(1,2),F(3,4),F(7,8))[pick(3,R,'leak',j)]
        prev=chain_order[0]; prefix=[]
        for k,i in enumerate(chain_order[1:],start=1):
            g=nxt; nxt+=1
            tp=theta[chain_order[0]] if k==1 else F(0)
            z=[F(1),tp,theta[i],tp*theta[i]]
            factors.append(((g,i,prev),z+[1-x for x in z]));prev=g
            prefix.append(dict(variable=g,length=k+1,roots=chain_order[:k+1]))
        y=nxt;nxt+=1
        factors.append(((y,prev),[leak,F(0),1-leak,F(1)]));ev[y]=1
        chains.append(dict(finding=y,order=chain_order,theta={str(i):str(theta[i]) for i in connected},
                           leak=str(leak),prefixes=prefix))
    # Round half up to nearest integer prefix length, then clamp to an internal gate.
    js=order(range(M),R,'query-findings')[:2]
    gates=[]
    for j,num in zip(js,(1,3)):
        length=max(2,min(len(chains[j]['order']),(num*len(chains[j]['order'])+2)//4))
        gates.append(next(p['variable'] for p in chains[j]['prefixes'] if p['length']==length))
    chosen=order(ordinary,R,'query-root')[0]
    focused=[drivers[0],chosen,*gates];assert len(set(focused))==4
    queries={scope:[[v,s] for v in vs for s in (0,1)] for scope,vs in
             [('FOCUSED',focused),('ALL',[v for v in range(nxt) if v not in ev])]}
    semantic=dict(profile=profile,R=R,M=M,n=nxt,drivers=drivers,ordinary=ordinary,
                  ordinary_mean=str(mu),weights=weights,priors={str(i):str(p) for i,p in priors.items()},
                  chains=chains,focused_variables=focused,query_findings=js,
                  incidences=sum(len(c['order']) for c in chains))
    return factors,ev,semantic,queries

def write_model(path,factors,ev,n):
    lines=['MARKOV',str(n),' '.join(['2']*n),str(len(factors))]
    lines+=[' '.join(map(str,(len(sc),*sc))) for sc,_ in factors]
    for _,vs in factors:lines.extend([str(len(vs)),' '.join(map(str,vs))])
    path.write_text('\n'.join(lines)+'\n')
    Path(str(path)+'.evid').write_text(' '.join(map(str,[len(ev),*[x for k,v in sorted(ev.items()) for x in (k,v)]]))+'\n')

def generate(out):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    models=[];tasks=[];controls=[]
    for R in (6,8,32,64,96,128):
        for profile in 'ABCD':
            name=f'{profile}{R:03d}';folder=out/('controls' if R<32 else 'inputs');folder.mkdir(exist_ok=True)
            path=folder/(name+'.uai');assert not path.exists(),'fresh generation only'
            fac,ev,sem,qs=make(R,profile);write_model(path,fac,ev,sem['n'])
            save(folder/(name+'.semantic.json'),sem)
            record=dict(name=name,R=R,profile=profile,model=str(path),semantic=str(folder/(name+'.semantic.json')),
                        binding=dict(model_sha256=sha(path),evidence_sha256=sha(str(path)+'.evid')),
                        n=sem['n'],S=sum(len(sc)+len(vs) for sc,vs in fac),E=sem['incidences'])
            for scope,query in qs.items():save(folder/(name+'.'+scope+'.json'),query)
            if R<32:controls.append(record);continue
            index=len(models);models.append(record)
            for scope in (('FOCUSED','ALL') if index%2==0 else ('ALL','FOCUSED')):
                t=dict(record,scope=scope,queries=qs[scope],query_sha256=sha(folder/(name+'.'+scope+'.json')),
                       epsilon='1/200',delta='0',mode='deterministic',seed=SEED,id=name+'-'+scope)
                save(out/'tasks'/(t['id']+'.json'),t);tasks.append(t)
    assert len(models)==16 and len(tasks)==32 and len(controls)==8
    save(out/'INVENTORY.json',dict(domain=DOMAIN,seed=SEED,models=models,tasks=tasks,controls=controls))
    return models,tasks,controls

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out');a=p.parse_args();generate(a.out)
