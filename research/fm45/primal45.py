"""Offline refinement only. No sampling or rescore. Read proof in DUAL.md."""
from pathlib import Path
import os,sys,json
import numpy as np
from scipy.optimize import minimize
from scipy.linalg import eigh
import scipy.special
from dual45 import prepare,T
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'fm44'))
from gap45 import bound
from geometry import embed
from research.fm44 import replay
from research.fm45.verifygap import verify_gap

def propose(A,c):
    B=np.array([[1,1,1],[1,-1,-1],[-1,1,-1],[-1,-1,1]])/2
    Q=np.kron(np.eye(64),B)
    U=Q.T@(A/(2*T))@Q
    U.flat[::193]+=np.repeat(np.array(c)/T,3)
    a,b=np.triu_indices(4,1)
    R=np.array([np.outer(B[i],B[j])+np.outer(B[j],B[i]) for i,j in zip(a,b)]).reshape(6,9)
    blocks=3*np.arange(64)[:,None]+np.arange(3);I=(blocks[:,:,None],blocks[:,None,:])
    def matrix(x):
        H=U.copy();H[I]-=(x.reshape(64,-1)@R).reshape(64,3,3)
        return H
    x=np.zeros(64*6)
    for temp in (150,800,4000,20000):
        def obj(y):
            h=matrix(y)
            e,V=eigh(h,subset_by_index=[192-20,191],check_finite=False)
            p=scipy.special.softmax(e*temp)
            W=V.reshape(64,3,20)
            grad=-(W*p)@W.transpose(0,2,1)
            return scipy.special.logsumexp(e*temp)/temp,(grad.reshape(64,9)@R.T).ravel()
        res=minimize(obj,x,method='L-BFGS-B',jac=True,bounds=[(0,None)]*len(x),
                         options={'maxiter':130,'gtol':1e-8,'ftol':1e-12})
        x=res.x
    e,V=np.linalg.eigh(matrix(x))
    # Gram need not recover unused constant coordinates for proof. Pad to n columns.
    L=np.pad((Q@V)*np.sqrt(2*np.maximum(0,e[-1]-e)),((0,0),(0,64)))
    return np.rint(L*2**20).astype(np.int64)

def work(arg):
    root,dest,key,mode=arg
    A,c,m=prepare(root,key)
    ids=[[i]for i in range(64)]
    z=json.loads((root/'raw'/(key+'-A-0-fm45.json')).read_text())
    k,free,tabs=replay.source(root/'inputs'/(key+'.uai'),z['binding'])
    _,I,V=embed(k,ids,{})
    wit=dest/(key+'-refine.npz')
    if mode=='fit':np.savez_compressed(wit,L=propose(A,c).astype(np.int32))
    L=np.load(wit)['L'].astype(np.int64)
    f,p=bound(A,I,V,c,L,'sharp')
    if f>0: assert f==verify_gap(k,tabs,ids,wit,p)
    return dict(model=key,initial=m,refined=float(f),proof=p)
if __name__=='__main__':
    import multiprocessing as mp
    root,dest=map(Path,sys.argv[1:3]);mode=sys.argv[3]
    assert mode in ('fit','verify')
    with mp.get_context('fork').Pool(3) as pool:
        data=pool.map(work,[(root,dest,f'LC{i}s75',mode) for i in range(1,4)])
    if mode=='fit':(dest/'lower.json').write_text(json.dumps(data,indent=1)+'\n')
    assert data==json.loads((dest/'lower.json').read_text())
    for r in data:print(r['model'],r['initial'],r['refined'])

