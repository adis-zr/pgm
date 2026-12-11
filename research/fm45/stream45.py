"""Regional heat bath with query-specific exact decoder tables."""
import ctypes as ct, hashlib, json, math, time
from itertools import product
from pathlib import Path
from fractions import Fraction as F
import numpy as np
from geometry import ONE,compile_tables,require
from solve import score,logceil,PLAN
now=time.perf_counter

class Native:
    def __init__(self,arrays,seed,extra):
        self.lib=lib=ct.CDLL(str(Path(__file__).with_name('kernel45.so').resolve()))
        V=ct.c_void_p;I=ct.c_int
        lib.create.argtypes=[I]+[V]*10+[I,ct.c_uint64,I];lib.create.restype=V
        lib.run.argtypes=[V,I,I];lib.run.restype=I
        lib.snapshot.argtypes=[V,V,V];lib.snapshot.restype=None
        lib.destroy.argtypes=[V];lib.destroy.restype=None
        self.a=arrays+[np.array(PLAN,np.int32)]
        self.h=lib.create(len(arrays[0]),*(a.ctypes.data for a in self.a),len(PLAN),seed,0)
        require(bool(self.h),'allocation')
        self.keep=extra
        lib.attach.argtypes=[V,V,V];lib.attach.restype=None
        lib.attach(self.h,extra[0].ctypes.data,extra[1].ctypes.data)
        self.count=np.empty(len(arrays[0]),np.int32)
        self.sums=np.empty((len(arrays[8]),13),np.uint64)
    def run(self,n,record):
        require(self.lib.run(self.h,n,record)==0,'ambiguous transition')
    def get(self):
        self.lib.snapshot(self.h,self.count.ctypes.data,self.sums.ctypes.data)
        return self.count.tolist(),self.sums.tolist()
    def close(self):
        self.lib.destroy(self.h)


def tables(k,gr,tabs,q,dec):
    arrays,orig,B=compile_tables(k,gr,tabs,q)
    masks=dict(zip(orig,arrays[-1].tolist(),strict=True))
    assignment={i:r for r,g in enumerate(gr) for i in g}
    states=[[dict(zip(g,x))for x in product(*(range(k[i]) for i in g))] for g in gr]
    canon=[];idx=[];weights=[]
    require(set(dec)==q-set(assignment),'decoder inventory')
    for i,(scope,data) in sorted(dec.items()):
        canon.append([i,list(scope),list(map(str,data.flat))])
        # Average over the boundary site with strongest decoder variation.
        d=np.asarray(data,float)
        r=assignment[scope[max(range(len(scope)),key=lambda j:np.ptp(d,axis=j).max())]] if scope else 0
        rest={assignment[x] for x in scope}-{r}
        require(len(rest)<=1 and np.all(np.isfinite(d)) and 0<=d.min() and d.max()<=1,'decoder')
        other=next(iter(rest),-1)
        for a in range(k[i]):
            idx.append([other,len(weights)])
            for y in (states[other] if other!=-1 else [{}]):
                for x in states[r]:
                    w=x|y
                    weights.append(d[tuple(w[v] for v in scope)+(a,)])
            masks[r,i,a]=-len(idx)
    keys=sorted(masks)
    arrays[-1]=np.array([masks[key]for key in keys],np.int32)
    arrays[-2]=np.cumsum([0]+list(np.bincount([r for r,i,a in keys],minlength=len(gr))),dtype=np.int32)
    extra=(np.array(idx,np.int32),np.array(weights,float))
    return arrays,keys,B,extra,hashlib.sha256(json.dumps(canon,separators=(',',':')).encode()).hexdigest()

def params(m,n,K,B,delta,bets):
    eta=m/(1+m); g=m/n
    burn=math.ceil((F(347*B,1000)+logceil(2/delta))/g)
    ell=logceil(4*K*len(PLAN)*len(bets)/delta)
    return eta,g,burn,ell,ell/eta

def pilot(package,m,eps,delta,deadline):
    """Price using one fixed, discarded path. No candidate seed is read here."""
    arrays,labels,B,extra,_=package
    n=len(arrays[0]);K=len(labels)
    p=Native(arrays,0xbadf1a45bb79c0de,extra)
    try:
        t=now();p.run(n*512,False);warm=(now()-t)/(512*n)
        steps=n*4608;t=now();p.run(steps,True);rate=(now()-t)/steps
        counts,sums=p.get()
    finally:p.close()
    require(now()<deadline and all(counts[r]==PLAN[0] for r,i,a in labels),'pilot')
    # Scale up the observed sums. A plug-in work prediction, never used as a proof.
    bets=list(range(6))
    eta,g,burn,ell,pen=params(m,n,K,B,delta,bets)
    Q=1<<32
    X=np.asarray(sums,float)[:,1:].reshape(K,2,6)/(Q*PLAN[0])
    shifts=np.array([.0625,.25,1,4,16,64])
    for count in PLAN:
        side=np.maximum(0,np.max((1-float(pen)/count)/X-shifts,axis=2))
        hw=(1-side.sum(axis=1)).max()/2
        if hw<=float(eps):break
    return dict(pred_s=warm*burn+rate*n*count,forecast_radius=float(hw),
                burn_steps=burn,forecast_visits=count,warm_ns=warm*1e9,update_ns=rate*1e9,
                pilot_steps=steps+n*512)


def run(package,m,gr,witness,proof,trace,a,out,start,deadline):
    arrays,labels,B,extra,h=package
    eps=F(a.epsilon);delta=F(a.delta);K=len(labels)
    if a.witness:np.savez_compressed(a.witness,**witness)
    bets=list(range(6))
    eta,g,burn,ell,penalty=params(m,len(gr),K,B,delta,bets)
    out.update(route='pac',proof=proof,n_blocks=len(gr),groups=gr,decoder_hash=h,elimination=trace)
    out.update(eta=str(eta),g=str(g),B=B,burn=burn,ell=ell,shifts=bets,penalty=str(penalty),
               scale=ONE,labels=labels,history=[],positive_mass_witness=True,guarantee='experimental PAC')
    sampler=Native(arrays,a.seed,extra)
    out['construction_s']=now()-start
    cut=deadline-min(.18,a.budget*.09)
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
            if z["complete"] or n==PLAN[-1]:break
        out.update(steps=total,stream_s=now()-rs,score_s=eval_s)
    finally:sampler.close()
    if out['complete']:
        out.update(outcome='COMPLETE',published=K)
    else:out.update(outcome='WIDE' if out.get('history') else 'NO_CHECKPOINT')

