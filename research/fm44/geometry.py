"""Positive UAI model -> groups, optional variational fit, independent Gram check."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import product, combinations
import math, hashlib
from pathlib import Path
import gmpy2 as gp
import numpy as np

ONE=1<<40
def require(ok,why):
    if not ok: raise ValueError(why)

def read(path):
    raw=Path(path).read_bytes()
    ep=Path(str(path)+'.evid')
    ev=ep.read_bytes() if ep.exists() else b'0'
    a=iter(raw.decode().split())
    require(next(a)=='MARKOV','MARKOV only')
    n=int(next(a))
    require(1<=n<=512,'size')
    k=[int(next(a)) for i in range(n)]
    require(min(k)>=2 and max(k)<=16 and sum(k)<=1024,'cardinalities')
    num=int(next(a))
    require(0<=num<=200000,'factor count')
    scopes=[]
    for j in range(num):
        r=int(next(a));require(0<=r<=2,'arity')
        s=tuple(int(next(a)) for i in range(r))
        require(len(set(s))==len(s) and all(0<=i<n for i in s),'scope')
        scopes.append(s)
    b=iter(ev.split());ne=int(next(b));e={}
    require(0<=ne<=n,'evidence')
    for _ in range(ne):
        i,x=int(next(b)),int(next(b))
        require(0<=i<n and i not in e and 0<=x<k[i],'evidence')
        e[i]=x
    require(next(b,None) is None,'evidence tail')
    tabs={}; lo=hi=0
    for s in scopes:
        shape=tuple(k[i] for i in s)
        size=int(next(a));require(size==math.prod(shape),'table')
        v=[F(next(a)) for _ in range(size)]
        require(min(v)>0,'non-positive factor')
        lo+=min(x.numerator.bit_length()-x.denominator.bit_length()-1 for x in v)
        hi+=max(x.numerator.bit_length()-x.denominator.bit_length()+1 for x in v)
        f=np.array(v,object).reshape(shape)[tuple(e.get(i,slice(None)) for i in s)]
        t=tuple(i for i in s if i not in e)
        if not t: continue
        if t!=tuple(sorted(t)): t=t[::-1]; f=f.T
        if t in tabs: tabs[t]*=f
        else: tabs[t]=f.copy()
    require(next(a,None) is None,'model tail')
    free=[i for i in range(n) if i not in e]
    for i in free: tabs.setdefault((i,),np.full(k[i],F(1),object))
    binding=dict(model_sha256=hashlib.sha256(raw).hexdigest(),evidence_sha256=hashlib.sha256(ev).hexdigest(),
                 evidence=e,cards=k,factors=num,log2_Z_outer=[lo,hi+sum((k[i]-1).bit_length() for i in free)])
    return k,free,tabs,binding

def centered(tabs):
    # At most 2 ticks absolute error per raw log. Center on integer grid by floor.
    out={}
    with gp.context(precision=100,round=gp.RoundToNearest):
        for t,f in tabs.items():
            if len(t)!=2: continue
            a,b=f.shape
            v=[int(gp.rint(gp.log(gp.mpfr(gp.mpq(x.numerator,x.denominator)))*ONE)) for x in f.flat]
            require(max(map(abs,v))<=600*ONE,'log range')
            L=np.array(v,np.int64).reshape(a,b)
            C=L*a*b-L.sum(1)[:,None]*a-L.sum(0)[None,:]*b+L.sum()
            out[t]=C//(a*b)
    return out

def groups(free,k,logs,policy):
    # Isolate dominant edges as exact conditional regions. Disjoint matching only.
    scored=[(float(np.max(abs(f)))/ONE,t) for t,f in logs.items() if k[t[0]]*k[t[1]]<=16]
    used=set(); gr=[]
    if policy in ('adaptive','pair'):
        for w,(i,j) in sorted(scored,reverse=True):
            if w<(0.60 if policy=='adaptive' else 0.) or i in used or j in used: continue
            gr.append((i,j)); used.update([i,j])
    return sorted(gr+[(i,) for i in free if i not in used])

def embed(k,gr,logs):
    d=sum(k[i] for g in gr for i in g)
    G={i:r for r,g in enumerate(gr) for i in g}
    sl={}; indices=[]; features=[]; u=0
    for g in gr:
        start=u
        for i in g: sl[i]=slice(u,u+k[i]);u+=k[i]
        indices.append(np.arange(start,u))
        features.append(np.array([[sl[i].start-start+x for i,x in zip(g,a)] for a in product(*(range(k[i]) for i in g))]))
    A=np.zeros((d,d),np.int64)
    for (i,j),f in logs.items():
        if G[i]!=G[j]: A[sl[i],sl[j]]=f; A[sl[j],sl[i]]=f.T
    return A,indices,features

def propose(A,indices,features,iterations,scalar=False):
    # Compression to local contrast spaces for the numerical proposal only.
    D=len(A); Q=np.zeros((D,D)); v=0
    buckets=defaultdict(list)
    for I,Ft in zip(indices,features):
        z=0
        for col in Ft.T:
            k=len(np.unique(col))
            for j in range(1,k):
                Q[I[z:z+j],v]=1/math.sqrt(j*(j+1))
                Q[I[z+j],v]=-j/math.sqrt(j*(j+1))
                v+=1
            z+=k
        buckets[len(I)-Ft.shape[1]].append(np.arange(v-len(I)+Ft.shape[1],v))
    Q=Q[:,:v]
    scale=np.concatenate([np.full(len(I),math.sqrt(f.shape[1])) for I,f in zip(indices,features)])
    R=Q*scale[:,None]
    B=R.T@(A/ONE)@R; B=(B+B.T)/2
    buckets=[np.array(b) for b in buckets.values()]
    trace=[]; best=math.inf; M=B.copy()
    for t in range(iterations+1):
        l,U=np.linalg.eigh(M)
        # Include the null-space zero as in the original centered representation.
        low=min(float(l[0]),0.);high=max(float(l[-1]),0.)
        w=high-low;trace.append(1-w/2)
        if w<best: best=w; record=(l,U,low,high,t)
        if t==iterations or (t==0 and (w<1.45 or w>3.5)) or w<1e-7: break
        temp=90/max(0.5,w/2)
        p=np.exp(temp*(l-high));q=np.exp(temp*(low-l))
        grad=p/p.sum()-q/q.sum()
        j=abs(grad)>1e-9
        for b in buckets:
            V=U[:,j][b]
            g=(V*grad[j])@V.transpose(0,2,1)
            if scalar:
                g=np.trace(g,axis1=1,axis2=2)[:,None,None]*np.eye(g.shape[1])/g.shape[1]
            M[b[:,:,None],b[:,None,:]]-=min(1.6,0.012*v)*g
    l,U,low,high,t=record
    W=(Q/scale[:,None])@U
    return (W*np.sqrt(np.maximum(0,l-low)),W*np.sqrt(np.maximum(0,high-l))),dict(margin_trace=trace,best_iter=t,fit_dim=v)

def check(A,indices,features,factors):
    # Two exact fixed-point Grams. Signed 64-bit dot products under the bound
    # below. Store all residuals in integer ticks.
    D=len(A)
    require(D<=1024,'dimension')
    B=np.zeros_like(A); residual=[]
    for sign,L in zip((1,-1),factors,strict=True):
        require(L.dtype==np.float64 and L.ndim==2 and L.shape[0]==D and L.shape[1]<=1024 and np.isfinite(L).all(),'proposal')
        r=np.rint(L*(1<<20))
        require(np.max(abs(r))<=1<<21,'gram range')
        r=r.astype(np.int64)
        P=r@r.T
        for I in indices:
            idx=np.ix_(I,I)
            B[idx]+=P[idx]; P[idx]=0
        # L1 row sums with Python guard against integer overflow on hostile proposals.
        err=abs(P-sign*A)
        require(int(err.max())*D<1<<62,'residual range')
        residual.append(int(err.sum(1).max())+9*D)
    add=sum(residual)
    diameter=0
    for I,ft in zip(indices,features):
        C=B[np.ix_(I,I)]
        for x,y in combinations(ft,2):
            d=np.bincount(x,minlength=len(I))-np.bincount(y,minlength=len(I))
            diameter=max(diameter,int(d@C@d)+add*int(d@d))
    m=F(4*ONE-diameter,4*ONE)
    return m,dict(gram_residual_ticks=residual,diameter_ticks=diameter,m=str(m),margin=float(m))

def compile_tables(k,gr,tabs,query):
    # Recompile directly from original rational factors, including all internal edges.
    which={i:(r,t) for r,g in enumerate(gr) for t,i in enumerate(g)}
    states=[list(product(*(range(k[i]) for i in g))) for g in gr]
    sizes=list(map(len,states))
    T={(r,):np.full(size,F(1),object) for r,size in enumerate(sizes)}
    for s,f in tabs.items():
        rg=tuple(sorted({which[i][0] for i in s}))
        shape=tuple(sizes[r] for r in rg)
        if rg not in T:T[rg]=np.full(shape,F(1),object)
        if all(len(gr[r])==1 for r in rg):
            T[rg]*=f if len(s)==1 or which[s[0]][0]<which[s[1]][0] else f.T
        else:
            for a in np.ndindex(shape):
                z={r:states[r][v] for r,v in zip(rg,a)}
                T[rg][a]*=f[tuple(z[which[i][0]][which[i][1]] for i in s)]
    un=[];adj=[[] for g in gr]; bound=sum((s-1).bit_length() for s in sizes)
    bits=[0]*len(gr)
    for s,f in T.items():
        h=max(f.flat);l=min(f.flat)/h
        b=l.denominator.bit_length()-l.numerator.bit_length()+1
        bound+=b
        for r in s: bits[r]+=b
        require(max(bits)<=800,'conditional range')
        p=np.array([float(x/h) for x in f.flat]).reshape(f.shape)
        if len(s)==1:un.extend(p)
        else:
            i,j=s;adj[i].append((j,p.T));adj[j].append((i,p))
    labels=[]; masks=[]; qo=[0];data=[];starts=[0];nb=[];where=[]
    for r,g in enumerate(gr):
        for t,i in enumerate(g):
            if i not in query:continue
            for x in range(k[i]):
                labels.append((r,i,x))
                masks.append(sum(1<<b for b,a in enumerate(states[r]) if a[t]==x))
        qo.append(len(labels))
        for j,p in adj[r]:
            where.append(len(data));nb.append(j);data.extend(p.flat)
        starts.append(len(nb))
    require(len(data)<2**31,'offset')
    arrays=[np.ascontiguousarray(x,dtype=(np.float64 if idx in (5,6) else np.int32))
            for idx,x in enumerate([sizes,np.cumsum([0]+sizes),starts,nb,where,data,un,qo,masks])]
    return arrays,labels,bound

