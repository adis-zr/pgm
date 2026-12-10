"""Deterministic integration of conditional responses over a small binary cover."""
import ctypes as ct
import math, time
from fractions import Fraction as F
from pathlib import Path
import numpy as np
import gmpy2 as gp
from geometry import ONE,require
T=1<<30

def partition(free,tabs,query):
    # A bipartite remainder after omitting zero or one vertex. Reinsert in cover.
    E=[s for s in tabs if len(s)==2]
    adj={v:[] for v in free}
    for i,j in E:adj[i].append(j);adj[j].append(i)
    ends=set(free)
    best=None
    for omit in [None]+sorted(free,key=lambda v:-len(adj[v])):
        C={};ok=True
        for root in free:
            if root==omit or root in C:continue
            C[root]=0;todo=[root]
            while todo and ok:
                i=todo.pop()
                for j in adj[i]:
                    if j==omit:continue
                    if j not in C:C[j]=1-C[i];todo.append(j)
                    elif C[j]==C[i]:ok=False;break
            if not ok:break
        if not ok:continue
        for col in [0,1]:
            left={i for i,c in C.items() if c==col}
            if omit is not None:left.add(omit)
            if len(left)>30:continue
            conn={x for s in E if set(s)<=left for x in s}
            if len(conn)>15:continue
            A=sorted(conn);B=[]
            for v in sorted(left-conn):(A if len(A)<len(B) else B).append(v)
            R=sorted(ends-left,key=lambda x:(x not in query,x))
            cost=(len(left),len(conn),len(query-left))
            if best is None or cost<best[0]:best=(cost,(A,B,R))
        if omit is None:break
        if best and best[0][1]<=2:break
    return best and best[1]

def normalize_and_bound(tabs,left,R):
    # Exact rational rescaling. MPFR approximates the scale, which may be arbitrary.
    # Logs after rescaling are bounded in integer units of 2^-30 bits.
    sl={v:t for t,v in enumerate(left)};sr={v:t for t,v in enumerate(R)}
    U={};J=np.zeros((len(left),len(R)),object);a=0; local={v:0 for v in R}
    with gp.context(precision=110,round=gp.RoundToNearest):
        for s,f in tabs.items():
            y=math.prod(f.flat)
            scale=F(float(gp.rootn(gp.mpfr(gp.mpq(y.numerator,y.denominator)),f.size)))
            require(scale>0,'scale')
            v=[x/scale for x in f.flat]
            L=[int(gp.rint(gp.log2(gp.mpfr(gp.mpq(x.numerator,x.denominator)))*T)) for x in v]
            require(max(map(abs,L))<128*T,'range')
            U[s]=np.array(list(map(float,v))).reshape(f.shape)
            leaf=[i for i in s if i in sr]
            if leaf:
                require(len(leaf)==1,'invalid cover')
                j=leaf[0]; local[j]+=max(map(abs,L))+2
            if len(s)==2 and leaf:
                i=s[0] if s[1]==j else s[1]
                b,c,d,e=L
                J[sl[i],sr[j]]=b-c-d+e
                a+=abs(b+c+d+e)+abs(b+c-d-e)+abs(b-c+d-e)+8
            else:a+=4*(max(map(abs,L))+2)
    # ||J||_2 <= sqrt(||JJ^T||_inf). Exact integer Gram and norm.
    M=J@J.T
    g=max((sum(map(abs,row)) for row in M),default=0)
    u=math.isqrt(int(g)*len(left)*len(R))+1
    bits=(a+u+4*T-1)//(4*T)
    require(bits+len(left)+len(R)<960 and max(local.values(),default=0)<400*T,'split range')
    return U,int(bits)

def half(side,R,U,first):
    n=1<<len(side)
    X={v:((np.arange(n)>>i)&1) for i,v in enumerate(side)}
    A=np.ones((1+2*len(R),n));pos={v:1+2*i for i,v in enumerate(R)}
    for s,f in U.items():
        if len(s)==1:
            v=s[0]
            if v in X:A[0]*=f[X[v]]
            elif first and v in pos:A[pos[v]:pos[v]+2]*=f[:,None]
        else:
            i,j=s
            if i in X and j in X:A[0]*=f[X[i],X[j]]
            elif i in X and j in pos:A[pos[j]:pos[j]+2]*=f[X[i],:].T
            elif j in X and i in pos:A[pos[i]:pos[i]+2]*=f[:,X[j]]
    return A,X

def integrate(gr,tabs,query,out,start,deadline,eps):
    L,H,R=gr
    cover=L+H
    require(len(cover)<=30 and max(len(L),len(H))<=15,'volume')
    require(all(not (set(s)&set(L) and set(s)&set(H)) and len(set(s)&set(R))<=1 for s in tabs),'split')
    U,bits=normalize_and_bound(tabs,cover,R)
    # The certified path bound covers positive sums and both normalized coordinates.
    require(len(tabs)<=4096 and len(R)<=256,'split size')
    A,X=half(L,R,U,True);A=A.T.copy()
    B,Y=half(H,R,U,False)
    h=len(A);w=B.shape[1];r=len(R)
    nr=sum(i in query for i in R)
    rows=np.zeros(h);cols=np.zeros(w);right=np.zeros((nr,h))
    lib=ct.CDLL(str(Path(__file__).with_name('split_kernel.so').resolve()))
    I,V=ct.c_int,ct.c_void_p
    lib.split_sum.argtypes=[I,I,I,V,V,I,V,V,V,ct.c_double]
    lib.split_sum.restype=I
    out.update(route='split',separator=gr,range_bits=bits,construction_s=time.perf_counter()-start,
               assignments=h*w,leaf_visits=h*w*r,response_visits=h*w*nr,
               feature_cells=A.size+B.size,guarantee='experimental deterministic')
    before=time.perf_counter()
    status=lib.split_sum(h,w,r,A.ctypes.data,B.ctypes.data,nr,rows.ctypes.data,cols.ctypes.data,
                          right.ctypes.data,deadline-before-.035)
    require(status==0,'split deadline' if status==2 else 'arithmetic')
    out['contract_s']=time.perf_counter()-before
    z=rows.sum()
    require(0<z<math.inf,'normalizer')
    # Error allowance of 2^-30, plus grid rounding. Complement by subtraction on integers.
    err=ONE//T+2
    require(err<=int(eps*ONE),'split precision')
    num={i:right[j].sum() for j,i in enumerate(R[:nr])}
    for D,m in [(X,rows),(Y,cols)]:
        for i,v in D.items():
            if i in query:num[i]=m[v==1].sum()
    require(set(num)==query,'split inventory')
    points={};boxes={}
    for i,x in num.items():
        p=min(ONE,max(0,round(F(float(x))*ONE/F(float(z)))))
        points[i]=[ONE-p,p]
        boxes[i]=[[max(0,b-err),min(ONE,b+err)] for b in points[i]]
    out.update(points=points,boxes=boxes,worst_radius=err/ONE,scale=ONE,
               complete=True,outcome='COMPLETE',published=len(points)*2,
               scaled_mass=float(z).hex(),mass_relative_bound='1/1073741824')

