"""Independent driver conditioning and Bonferroni reference from raw UAI bytes.

No pgm imports, retained-diagnosis enumeration, candidate tails, or returned rows.
Small exact oracle uses original two-state conditional-table matrix elimination.
"""
import argparse
from fractions import Fraction as F
from itertools import product, combinations
from math import factorial
from pathlib import Path
import time
import numpy as np
import gmpy2
from .common import save, read, sha

ERROR=F(1,1<<24)  # proven binary64 absolute allowance for each conditional sum

def parse(path):
    tok=iter(Path(path).read_text().split());assert next(tok) in ('MARKOV','BAYES')
    n=int(next(tok));cards=[int(next(tok)) for _ in range(n)];assert set(cards)=={2}
    nf=int(next(tok));scopes=[tuple(int(next(tok)) for _ in range(int(next(tok)))) for _ in range(nf)]
    factors={}
    for sc in scopes:
        vs=[F(next(tok)) for _ in range(int(next(tok)))];assert len(vs)==2**len(sc)
        assert sc[0] not in factors;factors[sc[0]]=(sc,vs)
    assert next(tok,None) is None and nf==n
    et=iter(Path(str(path)+'.evid').read_text().split());ne=int(next(et))
    ev={int(next(et)):int(next(et)) for _ in range(ne)};assert next(et,None) is None
    roots=sorted(v for v,(sc,_) in factors.items() if len(sc)==1)
    priors={v:factors[v][1][1] for v in roots}
    chains=[];covered=set(roots)
    for y in sorted(ev):
        sc,vs=factors[y];assert len(sc)==2 and ev[y]==1 and vs==[vs[0],F(0),1-vs[0],F(1)]
        reverse=[];v=sc[1]
        while v not in priors:
            gs,gvs=factors[v];assert len(gs)==3 and gs[1] in priors
            assert gvs==[F(1),gvs[1],gvs[2],gvs[1]*gvs[2],F(0),1-gvs[1],1-gvs[2],1-gvs[1]*gvs[2]]
            reverse.append(v);v=gs[2]
        gates=reverse[::-1];assert gates
        theta={v:factors[gates[0]][1][1]};order=[v]
        for i,g in enumerate(gates):
            gs,gvs=factors[g]
            assert i==0 or gvs[1]==0
            assert gs[1] not in theta
            order.append(gs[1]);theta[gs[1]]=gvs[2]
        assert not covered.intersection(gates+[y]);covered.update(gates+[y])
        chains.append(dict(y=y,leak=vs[0],gates=gates,order=order,theta=theta))
    assert covered==set(range(n))
    return dict(n=n,roots=roots,priors=priors,chains=chains,factors=factors,ev=ev,
                binding=dict(model_sha256=sha(path),evidence_sha256=sha(str(path)+'.evid')))

def exact_raw(m):
    """Sum every root assignment; eliminate each raw conditional chain forward/backward."""
    nums={v:F(0) for v in range(m['n']) if v not in m['ev']};Z=F(0)
    for states in product((0,1),repeat=len(m['roots'])):
        x=dict(zip(m['roots'],states));prior=F(1)
        for r,s in x.items():prior*=m['factors'][r][1][s]
        likelihood=[];gate_joint=[]
        for c in m['chains']:
            forward=[F(1-x[c['order'][0]]),F(x[c['order'][0]])];saved=[];trans=[]
            for g in c['gates']:
                sc,vs=m['factors'][g]
                mat=[[vs[a*4+x[sc[1]]*2+b] for b in (0,1)] for a in (0,1)]
                forward=[sum(mat[a][b]*forward[b] for b in (0,1)) for a in (0,1)]
                trans.append(mat);saved.append(forward)
            _,ys=m['factors'][c['y']];back=ys[2:]
            likelihood.append(sum(forward[b]*back[b] for b in (0,1)))
            joints={}
            for k in range(len(c['gates'])-1,-1,-1):
                joints[c['gates'][k]]=saved[k][1]*back[1]
                mat=trans[k];back=[sum(mat[a][b]*back[a] for a in (0,1)) for b in (0,1)]
            gate_joint.append(joints)
        z=prior
        for l in likelihood:z*=l
        Z+=z
        for r,s in x.items():nums[r]+=s*z
        for j,joints in enumerate(gate_joint):
            w=prior
            for k,l in enumerate(likelihood):
                if k!=j:w*=l
            for g,v in joints.items():nums[g]+=w*v
    assert Z>0
    return Z,{v:x/Z for v,x in nums.items()}

def geometric_lower(values,bits=64):
    q=F(1)
    for v in values:q*=v
    degree=len(values);scaled=(q.numerator << (bits*degree))//q.denominator
    root,_=gmpy2.iroot(scaled,degree)
    return F(int(root),1<<bits)

def absent_mass(m,drivers):
    """Rigorous mass upper bound for every configuration except all drivers active.

    Jensen log(1-exp(x)), sorted products, factorial moments; no count recurrence.
    """
    ordinary=[r for r in m['roots'] if r not in drivers];mu=sum(m['priors'][r] for r in ordinary)
    U=F(0);details=[]
    for states in product((0,1),repeat=len(drivers)):
        if all(states):continue
        branch=dict(zip(drivers,states));weight=F(1)
        for r,s in branch.items():weight*=m['priors'][r] if s else 1-m['priors'][r]
        # Use only findings without an active connected driver; dropping evidence is an upper bound.
        cs=[c for c in m['chains'] if not any(s and c['theta'].get(r,F(1))<1 for r,s in branch.items())]
        if not cs:cs=m['chains']
        baseline=[c['leak']*np_product([c['theta'].get(r,F(1)) for r,s in branch.items() if s]) for c in cs]
        costs={r:np_product([c['theta'].get(r,F(1)) for c in cs]) for r in ordinary}
        worst=sorted(ordinary,key=lambda r:(costs[r],r));up=F(0);terms=[]
        K=min(12,len(ordinary))
        for k in range(K+1):
            failures=[baseline[j]*np_product([c['theta'].get(r,F(1)) for r in worst[:k]]) for j,c in enumerate(cs)]
            mean=geometric_lower(failures)
            likelihood=(1-mean)**len(cs)
            mass=mu**k/factorial(k)*likelihood;up+=mass
            terms.append(dict(k=k,likelihood_upper=float(likelihood),prior_upper=str(mu**k/factorial(k))))
        if len(ordinary)>K:up+=mu**(K+1)/factorial(K+1)
        up=min(F(1),up);U+=weight*up
        details.append(dict(drivers=branch,weight=str(weight),conditional_upper=str(up),terms=terms))
    return U,details

def np_product(xs):
    a=F(1)
    for x in xs:a*=x
    return a

def grid(x,up=False,bits=60):
    scale=1<<bits;n=x.numerator*scale;d=x.denominator
    return F((n+d-1)//d if up else n//d,scale)

def bounded(m,drivers):
    """Integrate every ordinary assignment analytically in order-two finding moments."""
    ordinary=[r for r in m['roots'] if r not in drivers];M=len(m['chains'])
    assert M<=128 and len(m['roots'])<=128
    p=np.array([float(m['priors'][r]) for r in ordinary])
    theta=np.array([[float(c['theta'].get(r,F(1))) for r in ordinary] for c in m['chains']])
    b_exact=[c['leak']*np_product([c['theta'].get(r,F(1)) for r in drivers]) for c in m['chains']]
    b=np.array(list(map(float,b_exact)));js=[()]+[(j,) for j in range(M)]+list(combinations(range(M),2))
    sign=np.array([(-1.)**len(J) for J in js]);t=np.ones((len(js),len(ordinary)));coeff=np.ones(len(js))
    member=np.zeros((M,len(js)),dtype=bool)
    for a,J in enumerate(js):
        for j in J:t[a]*=theta[j];coeff[a]*=b[j];member[j,a]=True
    factors=1-p+p*t;moments=coeff*np.prod(factors,axis=1)
    rem=sum(b_exact)**3/6
    z2=float(np.sum(sign*moments));zl=max(F(0),F(z2)-ERROR-rem);zh=min(F(1),F(z2)+ERROR)
    U,detail=absent_mass(m,drivers);U=grid(U,True,80)
    weight=np_product([m['priors'][r] for r in drivers]);relative_U=U/weight
    if zl==0:return dict(outcome='REFERENCE_UNRESOLVED',reason='Bonferroni lower mass nonpositive',answers=[],omitted_branches=detail)
    numerators={r:(zl,zh) for r in drivers}
    for i,r in enumerate(ordinary):
        value=float(np.sum(sign*moments*p[i]*t[:,i]/factors[:,i]))
        numerators[r]=(max(F(0),F(value)-ERROR-rem*m['priors'][r]),min(F(1),F(value)+ERROR))
    rid={r:i for i,r in enumerate(ordinary)}
    for j,c in enumerate(m['chains']):
        subset=~member[j];signed=sign[subset];base=moments[subset];prefix=base.copy();a0=F(1)
        rj=(sum(b_exact)-b_exact[j])**3/6
        for k,r in enumerate(c['order']):
            th=c['theta'][r]
            if r in drivers:prefix*=float(th);a0*=th
            else:
                i=rid[r];prefix*=(1-p[i]+p[i]*t[subset,i]*float(th))/factors[subset,i]
                a0*=1-m['priors'][r]+m['priors'][r]*th
            if k==0:continue
            g=c['gates'][k-1];value=float(np.sum(signed*(base-prefix)))
            numerators[g]=(max(F(0),F(value)-ERROR-rj*(1-a0)),min(F(1),F(value)+ERROR))
    answers=[]
    for v,(nl,nh) in sorted(numerators.items()):
        lo=grid(max(F(0),nl/(zh+relative_U)));hi=grid(min(F(1),(nh+relative_U)/zl),True)
        for s,l,h in [(0,1-hi,1-lo),(1,lo,hi)]:
            answers.append(dict(variable=v,state=s,lo=str(l),hi=str(h)))
    return dict(outcome='ENCLOSED',answers=answers,conditional_Z=[str(zl),str(zh)],
                all_driver_weight=str(weight),other_driver_mass_upper=str(U),
                bonferroni_remainder=str(rem),binary64_allowance=str(ERROR),omitted_branches=detail,
                method='driver conditioning; analytic order-two finding moments; Jensen/factorial remainder')

def run(model,semantic,out,exact=False):
    start=time.monotonic();m=parse(model);sem=read(semantic)
    assert sem['n']==m['n'] and list(range(sem['R']))==m['roots']
    result=bounded(m,sem['drivers'])
    result.update(binding=m['binding'],elapsed_s=time.monotonic()-start)
    if exact:
        z,truth=exact_raw(m);errors=[]
        refs={(r['variable'],r['state']):(F(r['lo']),F(r['hi'])) for r in result['answers']}
        for v,p in truth.items():
            for s,t in [(0,1-p),(1,p)]:
                if (v,s) not in refs or not refs[v,s][0]<=t<=refs[v,s][1]:errors.append((v,s))
        result.update(exact_Z=str(z),exact_answers={str(v):str(x) for v,x in truth.items()},
                      exact_enclosure_errors=errors,elapsed_s=time.monotonic()-start)
        assert not errors,errors
    save(out,result);print(f'{Path(model).stem}: reference {result["outcome"]}, {time.monotonic()-start:.3f}s',flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('model');a.add_argument('semantic');a.add_argument('out');a.add_argument('--exact',action='store_true')
    q=a.parse_args();run(q.model,q.semantic,q.out,q.exact)
