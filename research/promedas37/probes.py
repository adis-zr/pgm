"""Falsification only. Algebra probes use the same operations as the retained kernels.
No change to the production context, plan, thresholds or arithmetic."""
import hashlib, itertools, json, platform, sys, time
from fractions import Fraction as F
from math import prod, comb
from pathlib import Path
import gmpy2 as g
import psutil
from pgm.algorithms.promedas import rare_causes as c, three, plan, execute

def Q(x):
    a,b=x.as_integer_ratio()
    return F(int(a),int(b))

def ctx(x):
    keys='precision round emin emax subnormalize trap_underflow trap_overflow trap_divzero trap_erange trap_inexact trap_invalid'.split()
    return {k:getattr(x,k) for k in keys}

def contexts():
    assert sys.version_info[:3]==(3,12,16) and g.version()=='2.3.2' and g.mpfr_version()=='MPFR 4.2.2'
    assert sys.get_int_max_str_digits()==0 or sys.get_int_max_str_digits()>=640
    ambient=ctx(g.get_context())
    assert ambient==ctx(g.context()) and ambient['precision']==53 and ambient['round']==g.RoundToNearest
    assert not any(v for k,v in ambient.items() if k.startswith('trap_'))
    vals={F(1),F(1,16),F(15,16),F(1,4),F(1,2),F(3,4),F(7,8)}
    vals.update(F(1,16*r) for r in range(32,129))
    for d,W,w in itertools.product((4,64),range(30,509),range(1,5)):
        y=F(w,d*W); vals.update((y,1-y))
    precisions=sorted({256+2*(13*e+1).bit_length() for e in range(64,128**2+1)})
    configs={}
    for p in precisions:
        a=c.Arithmetic(p); b=three.Arithmetic(p,1<<30)
        configs[p]={'lower':ctx(a.d),'upper':ctx(a.u)}
        for z,zz,r in ((a.d,b.d,g.RoundDown),(a.u,b.u,g.RoundUp)):
            assert ctx(z)==ctx(zz) and z.precision==p and z.round==r
            assert (z.emin,z.emax)==(-1073741823,1073741823) and not z.subnormalize
            assert not z.trap_inexact and z.trap_underflow and z.trap_overflow and z.trap_invalid and z.trap_divzero and z.trap_erange
        for x in sorted(vals):
            lo,hi=a.value(x)
            # Exact binade, independent of any MPFR logarithm.
            e=x.numerator.bit_length()-x.denominator.bit_length()
            if F(2)**e>x: e-=1
            tick=F(2)**(e+1-p)
            k=x//tick
            assert Q(lo)==k*tick and Q(hi)==-((-x)//tick)*tick and lo.precision==hi.precision==p
        assert ctx(g.get_context())==ambient
    return dict(python=sys.version,ambient=ambient,sys_int_max_str_digits=sys.get_int_max_str_digits(),
        platform=[sys.platform,platform.machine(),sys.byteorder],psutil=psutil.__version__,gmpy2=g.version(),
        gmp=g.mp_version(),mpfr=g.mpfr_version(),mpc=g.mpc_version(),module=str(g.__file__),
        configs=configs,distinct_rationals=len(vals),checked_conversions=len(vals)*len(precisions),
        pgm_file=c.__file__,extension_sha256=hashlib.sha256(Path(g.gmpy2.__file__).read_bytes()).hexdigest())

def recurrences(deadline):
    r=128; p=256+2*(13*r*r+1).bit_length(); a=c.Arithmetic(p)
    def box(B,x,err=F(2**60,2**(p-1))):
        lo,hi=map(Q,B)
        assert lo<=x<=hi and max(hi-x,x-lo)<=err
    # Adversarial lattice recurrence, deliberately synthetic. Each input is
    # exactly representable at p. Each new positive remainder loses p-1 bits.
    cur=a.one; x=F(1)
    for i in range(r):
        new=x/(1<<(p-1))
        cur=a.sub(cur,a.value(x-new)); x=new
        box(cur,x,0)
    assert x==F(1,1<<(128*(p-1))) and x<F(1,1<<2048)
    box(a.sub(cur,cur),0,0)
    signed=a.sub(a.zero,cur,nonnegative=False); box(signed,-x,0)
    box(a.add(signed,cur),0,0)
    uncertain=a.value(F(1,3))
    clip=a.sub(uncertain,uncertain); box(clip,0)
    assert clip[0]==0 and clip[1]>0
    grid=1<<40
    for y in (0,x,F(1,grid)-x,F(1,grid),F(1,grid)+x,F(1,3),1-x,1):
        l,h=a.value(y)
        lo=F(int(a.d.floor(a.d.mul(l,grid))),grid)
        hi=F(int(a.u.ceil(a.u.mul(h,grid))),grid)
        assert 0<=lo<=y<=hi<=1 and hi-lo<=F(2,grid)
        assert 1-hi<=1-y<=1-lo
    # Two legal full chains with extreme weights and coefficients, two orders.
    out=[]
    for den in (4,64):
        weights=[1]+[4]*126
        ys=[F(1,16)]+[F(w,den*sum(weights)) for w in weights]
        odds=[y/(1-y) for y in ys]
        X=[a.value(1-y) for y in ys]; Y=list(map(a.value,ys))
        O=list(map(a.div,Y,X))
        v0=u0=a.zero; prior=a.one
        for i,o in enumerate(O):
            u0=a.add(u0,o);v0=a.add(v0,a.mul(o,o));prior=a.mul(prior,X[i])
        # Independent polynomial expansion for the count and tilted tail.
        def polynomial(ts):
            poly=[F(1)]
            for y,t in zip(ys,ts):
                poly=[z*(1-y)+w*y*t for z,w in zip(poly+[0],[0]+poly)]
            return poly
        plain=polynomial([1]*r)
        box(three.count_tail(a,X,Y,deadline),sum(plain[4:]))
        theta=[F(1,16*r)**2]+[F(1 if i%2 else 9,16) for i in range(1,r)]
        poly=polynomial(theta)
        for order in (range(r),reversed(range(r))):
            u,v,total=u0,v0,a.one
            exact=list(odds)
            # Prefix analogue for one state per root plus an untouched mass.
            z=F(1,1<<384); now=a.value(z+sum(ys)); target=z+sum(ys)
            for i in order:
                t=F(1,16*r) if i==0 else F(1 if i%2 else 3,4)
                coeff=a.mul(a.one,a.value(t))
                tt=a.mul(a.mul(a.one,coeff),coeff)
                ch=a.mul(O[i],tt)
                u=a.sub(u,a.sub(O[i],ch))
                v=a.sub(v,a.sub(a.mul(O[i],O[i]),a.mul(ch,ch)))
                total=a.mul(total,a.add(X[i],a.mul(Y[i],tt)))
                exact[i]*=theta[i]
                box(u,sum(exact));box(v,sum(o*o for o in exact))
                now=a.sub(now,a.mul(Y[i],a.sub(a.one,a.value(t))))
                target-=ys[i]*(1-t);box(now,target)
            e2=a.mul(a.sub(a.mul(u,u),v),a.value(F(1,2)))
            keep=a.mul(prior,a.add(a.one,a.add(u,e2)))
            tail=a.mul(a.value(F(49,64)),a.sub(total,keep))
            box(tail,F(49,64)*sum(poly[3:]))
            out.append(dict(mu=str(F(1,den)),depth=r,tail_enclosed=True))
    return dict(p=p,synthetic_last_log2=-128*(p-1),exact_zero=True,clip_straddled=True,
                publication=8,chains=out,arithmetic=dict(a.counts))

def fixture(split):
    # Smaller than the theorem domain. Each raw first gate takes two roots.
    r=6; d=1+int(split); fs=[]; ev={}; chains=[]
    def add(sc,v):
        k=len(fs);fs.append(dict(scope=(k,*sc),values=tuple(map(F,v))))
        return k
    for i in range(r):
        y=F(1,16) if i<d else F(i-d+1,64*sum(range(1,r-d+1)))
        add((),[1-y,y])
    for j in range(r):
        roots=([j//3,2+j%4,2+(j+1)%4] if split else list(range(r)))
        rotate=j%len(roots); roots=roots[rotate:]+roots[:rotate]
        th=[F(1,16*r) if i<d else F(1+(i+j)%3,4) for i in roots]
        prev=roots[0]; chain=[]
        for k,i in enumerate(roots[1:],1):
            u=th[0] if k==1 else 0
            row=[1,u,th[k],u*th[k]]
            prev=add((i,prev),row+[1-t for t in row]);chain.append(prev)
        leak=[F(1,2),F(3,4),F(7,8)][j%3]
        y=add((prev,),[leak,0,1-leak,1]); ev[y]=1
        chains.append((chain,y))
    return dict(cards=[2]*len(fs),factors=fs,evidence=ev),chains

def raw(model,chains):
    # Enumerate every internal bit pattern of each original chain conditional
    # on roots, using the raw factors. No noisy-OR elimination formulas.
    fs=model['factors']; ev=model['evidence']; n=len(fs)
    def weight(i,X):
        a=0
        for v in fs[i]['scope']: a=2*a+X[v]
        return fs[i]['values'][a]
    nums={i:F(0) for i in range(n) if i not in ev}
    Z=F(0); retained=[F(0)]*4; assignments=0
    for bits in itertools.product((0,1),repeat=6):
        X=dict(enumerate(bits)); X.update(ev)
        root=prod(weight(i,X) for i in range(6))
        likes=[]; joints=[]
        for chain,y in chains:
            t=F(0); sub={i:F(0) for i in chain}
            for gates in itertools.product((0,1),repeat=len(chain)):
                X.update(zip(chain,gates))
                w=prod(weight(i,X) for i in chain+[y]);t+=w; assignments+=1
                for i in chain: sub[i]+=X[i]*w
            likes.append(t); joints.append(sub)
        v=root*prod(likes); Z+=v
        for k in (2,3):
            if sum(bits)<=k: retained[k]+=v
        for i in range(6): nums[i]+=bits[i]*v
        for j,sub in enumerate(joints):
            other=root*prod(likes[:j]+likes[j+1:])
            for i,value in sub.items(): nums[i]+=other*value
    return Z,retained,{i:x/Z for i,x in nums.items()},assignments

def small(split,deadline):
    model,chains=fixture(split); f=c.recognize(model,deadline)
    start=time.monotonic(); z,zs,truth,terms=raw(model,chains)
    cost=time.monotonic()-start
    qs=[(v,s) for v in sorted(truth) for s in (0,1)]
    out={}
    def decode(v): return F(v) if isinstance(v,str) else int(v['mantissa'])*F(2)**v['exponent']
    for k,arm in ((2,'rare'),(3,'three')):
        pl=plan.compile(f,qs,forced=arm,deadline=deadline)
        assert pl.actions==(arm,)
        quote=next(x for x in pl.quotes if x.method==arm)
        rec=(c.execute(f,pl.question,deadline=deadline) if k==2 else three.execute(f,pl,deadline=deadline))
        assert rec['positive_mass_witness'] and rec['work']['endpoint_operations']<=quote.endpoints<=pl.question.endpoint_operation_bound
        low,high=map(decode,rec['retained_normalized_mass'])
        assert 0<low<=zs[k]<=high and z-zs[k]<=decode(rec['tail_bound'])<=decode(rec['prior_tail_bound'])
        lo,hi=map(decode,rec['Z' if k==2 else 'normalizer'])
        assert 0<lo<=z<=hi
        if k==3 or not split: assert rec['outcome']=='COMPLETE'
        assert len(rec['answers'])+len(rec['unresolved'])==len(qs)
        boxes={}
        for row in rec['answers']:
            i,s=row['variable'],row['state']
            l,h,mid=map(F,(row['lo'],row['hi'],row['point']))
            assert 0<=l<=(truth[i] if s else 1-truth[i])<=h<=1
            assert mid==(l+h)/2 and h-l<=F(1,100) and all((a*(1<<40)).denominator==1 for a in (l,h))
            boxes[i,s]=(l,h)
        for (i,s),(l,h) in boxes.items():
            assert boxes[i,1-s]==(1-h,1-l)
        out[arm]=dict(quote=quote.endpoints,charged=rec['work']['endpoint_operations'],
                      precision=pl.question.precision,outcome=rec['outcome'],rows=len(boxes),
                      cap_kind=rec['tail_bound_kind'],cap=str(decode(rec['tail_bound'])),
                      retained=str(zs[k]),work=rec['work'])
    return dict(source=f.source,raw_Z=str(z),enumerated_patterns=terms,oracle_seconds=cost,
                coordinates=len(qs),methods=out)
def run(name,deadline):
    result={'contexts':contexts,'recurrences':lambda:recurrences(deadline),
            'dense6':lambda:small(False,deadline),'split6':lambda:small(True,deadline)}[name]()
    assert time.monotonic()<deadline
    print(json.dumps(result,sort_keys=True,indent=2))
