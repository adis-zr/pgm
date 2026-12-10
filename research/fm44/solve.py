"""FM44. Experimental PAC singleton inference. See THEORY.md for assumptions."""
import argparse, time, json, ctypes as ct, resource
from pathlib import Path
from fractions import Fraction as F
import math
import numpy as np
from geometry import read, centered, groups, embed, propose, check, compile_tables, require, ONE

Q=1<<32
BET=(ONE//16,ONE//4,ONE,4*ONE,16*ONE,64*ONE)
PLAN=[4096]
while 3*PLAN[-1]//2<=1<<26: PLAN.append(3*PLAN[-1]//2)
now=time.perf_counter

def logceil(x):
    # ln(2) < .694, integer ceiling of the power-of-two upper estimate.
    i=max(0,x.numerator.bit_length()-x.denominator.bit_length())
    if (1<<i)<x:i+=1
    return (694*i+999)//1000

class Native:
    def __init__(self,arrays,seed):
        self.lib=lib=ct.CDLL(str(Path(__file__).with_name('kernel.so').resolve()))
        V=ct.c_void_p;I=ct.c_int
        lib.create.argtypes=[I]+[V]*10+[I,ct.c_uint64,I];lib.create.restype=V
        lib.run.argtypes=[V,I,I];lib.run.restype=I
        lib.snapshot.argtypes=[V,V,V];lib.snapshot.restype=None
        lib.destroy.argtypes=[V];lib.destroy.restype=None
        self.a=arrays+[np.array(PLAN,np.int32)]
        self.h=lib.create(len(arrays[0]),*(a.ctypes.data for a in self.a),len(PLAN),seed,0)
        require(bool(self.h),'allocation')
        self.count=np.empty(len(arrays[0]),np.int32)
        self.sums=np.empty((len(arrays[8]),13),np.uint64)
    def run(self,n,record):
        require(self.lib.run(self.h,n,record)==0,'ambiguous transition')
    def get(self):
        self.lib.snapshot(self.h,self.count.ctypes.data,self.sums.ctypes.data)
        return self.count.tolist(),self.sums.tolist()
    def close(self):
        self.lib.destroy(self.h)

def score(counts,sums,labels,penalty,eps,shifts):
    """Exact integer test inversion and simultaneous simplex-safe publication."""
    d=penalty.denominator; z=penalty.numerator
    boxes={}; points={}; largest=0; width=0; feasible=True; raw_est={}
    for (r,i,a),s in zip(labels,sums,strict=True):
        n=counts[r]
        require(n in PLAN,'snapshot')
        t=(n*d-z)*Q*ONE
        lo=max([0]+[t//(s[1+h]*d)-BET[h] for h in shifts])
        hi=ONE-max([0]+[t//(s[7+h]*d)-BET[h] for h in shifts])
        require(0<=lo<=hi<=ONE,'empty interval')
        boxes.setdefault(i,[]).append([lo,hi])
        raw_est.setdefault(i,[]).append(s[0]/Q/n)
    for i,B in boxes.items():
        sl=sum(l for l,u in B);su=sum(u for l,u in B)
        require(sl<=ONE<=su,'empty simplex')
        for j,(l,u) in enumerate(B):
            B[j]=[max(l,ONE-su+u),min(u,ONE-sl+l)]
        # Minimal common endpoint radius on the grid, with p in the box.
        def interval(e):
            return [max(l,u-e) for l,u in B],[min(u,l+e) for l,u in B]
        w=max(u-l for l,u in B)
        width=max(width,w)
        low=(w+1)//2; high=w
        while low<high:
            mid=(low+high)//2;L,U=interval(mid)
            if sum(L)<=ONE<=sum(U):high=mid
            else:low=mid+1
        largest=max(largest,low)
        if low>eps:feasible=False;continue
        L,U=interval(low)
        # Start as close as possible to the conditional means, then pay the simplex balance.
        p=[min(u,max(l,round(x*ONE))) for l,u,x in zip(L,U,raw_est[i])]
        left=ONE-sum(p)
        for j in range(len(B)):
            move=max(L[j]-p[j],min(left,U[j]-p[j]))
            p[j]+=move; left-=move
        require(sum(p)==ONE and all(l<=x<=u and max(x-l,u-x)<=eps for x,(l,u) in zip(p,B)),'publication')
        points[i]=p
    return dict(complete=feasible,worst_radius=largest/ONE,half_width=width/(2*ONE),
                boxes=boxes,points=points if feasible else {},empirical=raw_est)

def solve(a,out,start):
    budget=a.budget; deadline=start+budget
    eps=F(a.epsilon);delta=F(a.delta)
    require(0<eps<1 and 0<=delta<1 and 0<=a.seed<2**64,'request')
    k,free,tabs,binding=read(a.model)
    q=set(free if a.variables.lower()=='all' else [int(z) for z in a.variables.split(',')])
    require(q and q.issubset(free),'unobserved query')
    require(a.variables.lower()=='all' or len(q)==len(a.variables.split(',')),'duplicate query')
    K=sum(k[i] for i in q)
    out.update(binding=binding,positive_mass_witness=True,variables=sorted(q),K=K,parse_s=now()-start)
    require(0<=a.iters<=100,'fit count')
    if a.route!='pac' and all(k[i]==2 for i in free):
        from split import partition,integrate
        cutset=partition(free,tabs,q)
        if cutset and (a.route=='split' or len(cutset[0])+len(cutset[1])<=27 or delta==0):
            integrate(cutset,tabs,q,out,start,deadline,eps)
            return
    require(a.route!='split' and delta>0,'no eligible deterministic cover')
    out['route']='pac'
    logs=centered(tabs);gr=groups(free,k,logs,a.regions)
    A,indices,features=embed(k,gr,logs)
    out.update(groups=gr,n_blocks=len(gr),prep_s=now()-start)
    require(now()<deadline,'construction deadline')
    props,fit=propose(A,indices,features,0 if a.gauge=='identity' else a.iters,a.gauge=='scalar')
    fit_end=now();m,proof=check(A,indices,features,props)
    out.update(fit=fit,proof=proof,fit_s=fit_end-start-out['prep_s'],check_s=now()-fit_end)
    if a.witness and m>0:
        np.savez_compressed(a.witness,L=np.rint(props[0]*2**20).astype(np.int32),U=np.rint(props[1]*2**20).astype(np.int32))
    require(m>0,'spectral refusal')
    arrays,labels,B=compile_tables(k,gr,tabs,q)
    eta=m/(1+m); g=m/len(gr)
    burn=math.ceil((F(347*B,1000)+logceil(2/delta))/g)
    bets=list(range(6)) if a.bets=='all' else [2]
    ell=logceil(4*K*len(PLAN)*len(bets)/delta)
    penalty=ell/eta
    out.update(eta=str(eta),g=str(g),B=B,burn=burn,ell=ell,shifts=bets,penalty=str(penalty),
               scale=ONE,labels=labels,history=[],positive_mass_witness=True,guarantee='experimental PAC')
    sampler=Native(arrays,a.seed)
    out['construction_s']=now()-start
    cut=deadline-min(.18,budget*.09)
    try:
        rem=burn
        while rem:
            require(now()<cut,'burn deadline')
            steps=min(rem,50000);sampler.run(steps,False);rem-=steps
        out['burn_s']=now()-start-out['construction_s']
        prev=None;total=0;eval_s=0;rs=now()
        targets=sorted(set(r for r,i,b in labels))
        while now()<cut:
            batch=min(100000, max(8192,len(gr)*1024))
            sampler.run(batch,True);total+=batch
            counts,sums=sampler.get()
            n=min(counts[r] for r in targets)
            if not n or n==prev: continue
            prev=n
            t=now()
            z=score(counts,sums,labels,penalty,int(eps*ONE),bets)
            eval_s+=now()-t
            out.update(**z,counts=counts,sums=sums)
            out['history'].append(dict(wall_s=now()-start,steps=total,M=n,
                             radius=z['worst_radius'],half=z['half_width'],complete=z['complete']))
            if (z['complete'] and not a.full) or n==PLAN[-1]:break
        out.update(steps=total,stream_s=now()-rs,score_s=eval_s)
    finally:sampler.close()
    if out['complete']:
        out.update(outcome='COMPLETE',published=K)
    else:out.update(outcome='WIDE' if out.get('history') else 'NO_CHECKPOINT')

def main():
    start=now()
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('model');p.add_argument('--variables',default='all')
    p.add_argument('--budget',type=float,default=19.5);p.add_argument('--seed',type=int,default=4001)
    p.add_argument('--epsilon',default='1/200');p.add_argument('--delta',default='1/1000000')
    p.add_argument('--route',choices=['auto','split','pac'],default='auto')
    p.add_argument('--regions',choices=['adaptive','single','pair'],default='adaptive')
    p.add_argument('--gauge',choices=['block','scalar','identity'],default='block')
    p.add_argument('--iters',type=int,default=26);p.add_argument('--bets',choices=['all','unit'],default='all')
    p.add_argument('--witness');p.add_argument('--full',action='store_true');p.add_argument('--output')
    a=p.parse_args()
    out=dict(request=vars(a),complete=False,published=0,points={},positive_mass_witness=False)
    try: solve(a,out,start)
    except (ValueError,StopIteration,ZeroDivisionError,OverflowError,np.linalg.LinAlgError) as exc:
        out.update(outcome='REFUSED',reason=str(exc) or type(exc).__name__,complete=False,points={},published=0)
    out.update(api_s=now()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    if out['api_s']>a.budget:out.update(outcome='LATE',complete=False,points={},published=0)
    payload=json.dumps(out,separators=(',',':'),allow_nan=False)
    if a.output:Path(a.output).write_text(payload+'\n')
    else: print(payload)
if __name__=='__main__':main()
