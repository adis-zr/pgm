"""Finite-alphabet signed gap. Arithmetic after fitting uses integer or rational bounds."""
import math,time
from fractions import Fraction as F
from functools import lru_cache
import numpy as np
from geometry import ONE,embed,require
G=2048
@lru_cache(maxsize=16384)
def cost(u,q,mode):
    if not u:return 0
    d=F(u,G)
    if u>=G:
        if d>=8:return ONE
        e=((1+d/32)/(1-d/32))**8
        return math.ceil(ONE*(e-1)/(e+1))
    x=d/4;t=x*x;v=(1+d/2)/(1-d/2)
    k2=d*d/(4-d*d)*(1+x)/(1-x)
    h=d*d/8
    if mode!='plain':
        z=F(1,12) if q==2 else F(27*(q-1),256)
        c=F(1+math.isqrt(int(z*10000**2)),10000)
        h=min(h,c*(v-1)**2/8)
        osc=730 if 4*u<=G else 740 if 20*u<=7*G else 760 if 2*u<=G else 800 if 4*u<=3*G else 860
        h=min(h,d*d*F(osc,10000))
    return math.ceil(ONE*(h+x**3+t*k2/(1-t*v)))


def matrix(k,gr,logs,mode):
    A,idx,feat=embed(k,gr,logs)
    b=len(gr);totals=[0]*b;removed=0;maxu=0
    E=[np.eye(len(I),dtype=np.int64)[ft].sum(1) for I,ft in zip(idx,feat)]
    for i,v in enumerate(E):
        for j,z in enumerate(E[:i]):
            a=A[np.ix_(idx[i],idx[j])]
            require(int(np.max(abs(a)))*4*len(gr[i])*len(gr[j])<2**62,'edge range')
            Z=v@a@z.T
            f=np.ptp(Z[:,None,:]-Z[None,:,:],axis=-1).max()
            h=int(f)+36*len(gr[i])*len(gr[j])
            r=(h+ONE//G-1)//(ONE//G)
            maxu=max(maxu,r)
            pay=cost(r,min(len(v),len(z)),mode)
            totals[i]+=pay;totals[j]+=pay
            if r>=G:
                A[np.ix_(idx[i],idx[j])]=0;A[np.ix_(idx[j],idx[i])]=0;removed+=1
    return A,idx,feat,totals,removed,maxu


def bound(A,idx,feat,c,L,mode):
    n=len(A)
    require(A.shape==(n,n) and n<=1024 and L.shape==(n,n) and
            L.dtype==np.int64 and int(abs(L).max())<=2**21,'gram range')
    P=L@L.T
    Z=P+A
    for I in idx:Z[np.ix_(I,I)]=0
    err=abs(Z)
    require(int(err.max())*n<1<<62,'residual range')
    pad=err.sum(1)+9*n
    scores=[]
    for i,(I,ft) in enumerate(zip(idx,feat)):
        B=P[np.ix_(I,I)].copy()
        require(4*len(ft.T)**2*int(B.max())<1<<62,'region range')
        V=np.eye(len(I),dtype=np.int64)[ft].sum(1)
        D=V[:,None,:]-V[None,:,:]
        raw=((D@B)*D).sum(-1)
        pi=pad[I]
        require(int(pi.max())*2*len(ft.T)<1<<62,'pad range')
        debit=abs(D)@pi
        scores.append(int((raw+debit).max())+4*int(c[i]))
    m=F(4*ONE-max(scores),4*ONE)
    return m,dict(mode=mode,margin=float(m),m=str(m),max_pad=int(pad.max()),score_ticks=scores,cost_ticks=list(c))


def refine(H,s,idx,feat,steps=24,temp=120,rate=.015):
 # permit regional upper block displacement U with x' U x <=0 on joint differences
 buckets={}
 for i,(I,ft) in enumerate(zip(idx,feat)):
    v=np.eye(len(I))[ft].sum(1);a,b=np.triu_indices(len(ft),1)
    D=(v[a]-v[b])/s[I]
    G=(D[:,:,None]*D[:,None,:]).reshape(len(D),-1)/4
    buckets.setdefault((len(I),ft.tobytes()),([],G))[0].append(I)
 B=[]
 for ll,G in buckets.values():
    ii=np.stack(ll);B.append((ii,(ii[:,:,None],ii[:,None,:]),G,np.linalg.norm(G,2)**-2,np.zeros((len(ii),len(G)))))
 X=H.copy();best=math.inf
 for n in range(steps):
    l,Q=np.linalg.eigh(X);t=l[-1]

    if t<best:
        best=t
        L=(Q*np.sqrt(np.maximum(t-l,0)))/s[:,None]
    p=np.exp(temp*(l-t));p=p/p.sum();mask=p>1e-9
    for ii,b,G,r,Y in B:
        V=Q[:,mask][ii]
        g=((V*p[mask])@V.transpose(0,2,1))
        # objective min λ(H-U), project U by dual NNLS updates
        U=(H[b]-X[b]+rate*len(H)*g).reshape(len(ii),-1)
        for _ in range(12):
            Y[:]=np.maximum(0,Y+r*(U-Y@G)@G.T)
        W=U-Y@G
        # make feasible
        W=W.reshape(g.shape)-np.maximum(0,((W@G.T)/G.reshape(len(G),g.shape[-1],g.shape[-1]).trace(axis1=1,axis2=2)).max(axis=1))[:,None,None]*np.eye(g.shape[-1])
        X[b]=H[b]-W
 return L,1-best

def propose(A,idx,feat,c,refit):
    s=np.concatenate([np.full(len(I),math.sqrt(len(ft.T)/2)) for I,ft in zip(idx,feat)])
    z=np.repeat(np.array(c,dtype=float)/ONE,[len(I)for I in idx])
    H=(A/ONE*s)*s[:,None]
    H.flat[::len(H)+1]+=z
    eig,Q=np.linalg.eigh(H)
    t=eig[-1]
    L=(Q*np.sqrt(np.maximum(t-eig,0)))/s[:,None]
    if refit and -.07<1-t<.17 and len(A)<=320 and any(len(x)>2 for x in idx):
        L,best=refine(H,s,idx,feat)
        return L,float(best),float(1-t)
    return L,float(1-t),None

def construct(k,gr,logs,mode='sharp',refit=True):
    t=time.perf_counter()
    A,I,V,c,removed,maxu=matrix(k,gr,logs,mode)
    pre=time.perf_counter()
    require(max(c)<ONE,'local penalties alone')
    L,pred,prior=propose(A,I,V,c,refit)
    ready=time.perf_counter()
    require(np.isfinite(L).all() and abs(L).max()<=2,'proposal range')
    L=np.rint(L*2**20).astype(np.int64)
    m,proof=bound(A,I,V,c,L,mode)
    return m, proof,dict(L=L.astype(np.int32)),dict(prep=pre-t,fit=ready-pre,
        check=time.perf_counter()-ready,projection=pred,unrefined=prior,removed=removed,max_span=maxu/G)

