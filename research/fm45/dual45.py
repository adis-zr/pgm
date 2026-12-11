"""Post-evaluation mathematical diagnostic. Upper-bound every singleton fitted
margin for the frozen signed criterion and fixed grid charges on the 12 failures.
The proposal is untrusted. Replay needs only integer dot products and the input.
"""
import sys,os,time,math,json,hashlib
from pathlib import Path
from fractions import Fraction as F
import numpy as np
from research.fm44 import replay as base
from research.fm45.verifygap import interaction
T=1<<40

def prepare(root,key):
    model=root/'inputs'/(key+'.uai')
    z=json.loads((root/'raw'/(key+'-A-0-fm45.json')).read_text())
    assert not z['complete']
    k,free,tabs=base.source(model,z['binding'])
    assert k==[4]*64 and len(free)==64
    A,_,cost=interaction(k,tabs,[[i] for i in range(64)],'sharp')
    return A,cost,z['plans'][0]['proofs'][0]['margin']

def verify(A,cost,Y):
    assert Y.dtype==np.int64 and Y.shape==(256,12) and int(Y.min())>=-2**24 and int(Y.max())<=2**24
    assert np.all(Y.reshape(64,4,12).sum(1)==0)
    X=Y@Y.T
    fees=0
    for i in range(64):
        for a in range(4*i,4*i+4):
            for b in range(4*i,a):
                v=int(X[a,b])
                if v>0:
                    X[a,b]=X[b,a]=0
                    X[a,a]+=v;X[b,b]+=v
                    fees+=v
    assert np.all(X.sum(1)==0)
    # Input logs reconstructed at 2^-40. Cost charged exactly as in the test.
    tr=list(map(int,X.diagonal()))
    denom=2*sum(tr)*T
    assert denom>0
    numerator=2*sum(v*int(cost[i//4]) for i,v in enumerate(tr))
    for i,row in enumerate(X):
        for j in range(4*(i//4)):
            v=int(row[j])
            numerator+=2*(int(A[i,j])*v-9*abs(v))
    return 1-F(numerator,denom),fees

def propose(A,cost):
    from scipy.optimize import minimize
    H=A/(2*T)
    H.flat[::257]+=np.repeat(np.array(cost)/T,4)
    Q=np.linalg.eigh(H)[1][:,-12:]
    ini=(Q*np.linspace(.1,1,12)).flatten()
    best=F(1)
    for penalty in (.4,4,40,400,4000):
        def obj(x):
            V=x.reshape(64,4,12)
            V=V-V.mean(1,keepdims=True)
            n=np.linalg.norm(V)
            V/=n
            G=np.maximum(V@V.transpose(0,2,1),0)
            G[:,np.arange(4),np.arange(4)]=0
            U=V.reshape(256,12);R=H@U
            # Penalize positive within-block off-diagonal entries.
            v=64*penalty*(G**2).sum()-(U*R).sum()
            W=4*64*penalty*(G@V)-2*R.reshape(V.shape)
            W=(W-(W*V).sum()*V)/n
            return v,(W-W.mean(1,keepdims=True)).ravel()
        r=minimize(obj,ini,jac=True,method='L-BFGS-B',options={'maxiter':200,'ftol':1e-12,'gtol':1e-9,'maxcor':8})
        ini=r.x/np.linalg.norm(r.x)
        X=ini.reshape(64,4,12);X=X-X.mean(1,keepdims=True)
        Y=np.rint(X*2**23).astype(np.int64)
        Y[:,-1]=-Y[:,:-1].sum(1)
        Y=Y.reshape(256,12)
        m,_=verify(A,cost,Y)
        if m<best:best=m;ans=Y
    return ans

def work(args):
    root,dest,key,mode=args
    A,cost,primal=prepare(root,key)
    file=dest/(key+'.npy')
    if mode=='fit':np.save(file,propose(A,cost))
    v,fee=verify(A,cost,np.load(file,allow_pickle=False))
    assert float(v)>=primal
    return dict(model=key,frozen_margin=primal,upper=float(v),exact_upper=str(v),infeasible=v<=0,
                total_correction=fee,sha256=hashlib.sha256(file.read_bytes()).hexdigest())
if __name__=='__main__':
    import multiprocessing as mp
    root,dest=map(Path,sys.argv[1:3]);mode=sys.argv[3]
    assert mode in ('fit','verify')
    if mode=='fit':dest.mkdir()
    keys=[f'L{t}{k}s{s}'for s in (75,80) for t in 'CE'for k in [1,2,3]]
    with mp.get_context('fork').Pool(min(6,len(os.sched_getaffinity(0)))) as pool:
        data=pool.map(work,[(root,dest,key,mode) for key in keys])
    if mode=='fit':(dest/'bounds.json').write_text(json.dumps(data,indent=1)+'\n')
    assert data==json.loads((dest/'bounds.json').read_text())
    for r in data:print(r['model'],round(r['frozen_margin'],5),round(r['upper'],5),r['infeasible'])

    # Monotone necessary width check at the two last recorded snapshots.
    from research.fm44.solve import score
    for r in data[:2]:
        m=F(r['exact_upper'])
        z=json.loads((root/'raw'/(r['model']+'-A-0-fm45.json')).read_text())
        assert z['outcome']=='WIDE' and m>0
        diag=score(z['counts'],z['sums'],z['labels'],z['ell']*(1+1/m),T//200,z['shifts'])
        print(r['model'],'optimistic half-width',diag['half_width'])
        assert diag['half_width']>.005

