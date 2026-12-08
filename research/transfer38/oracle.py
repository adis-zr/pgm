"""Raw integer column transfer. No pgm imports, no candidate access."""
from fractions import Fraction
from pathlib import Path
from math import prod
from itertools import product
import time,json,sys,signal,hashlib
def load(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def raw(path,h,w):
    toks=iter(path.read_text().split());assert next(toks)=='MARKOV'
    n=int(next(toks));assert n==h*w
    assert [int(next(toks)) for i in range(n)]==[2]*n
    scopes=[tuple(int(next(toks)) for i in range(int(next(toks)))) for j in range(int(next(toks)))]
    tab={}
    for s in scopes:
        arr=[int(next(toks)) for i in range(int(next(toks)))]
        assert len(arr)==2**len(s) and min(arr)>0 and s not in tab
        tab[s]=arr
    assert next(toks,None) is None
    a=list(map(int,Path(str(path)+'.evid').read_text().split()))
    ev=dict(zip(a[1::2],a[2::2]));assert len(ev)==a[0] and len(a)==2*len(ev)+1
    return tab,ev
def transfer(path,h,w):
    start=time.monotonic();table,ev=raw(path,h,w)
    states=range(1<<h);bit=lambda x,i:(x>>i)&1
    local=[];links=[]
    for c in range(w):
        vs=[r*w+c for r in range(h)]
        unary=[table.pop((v,)) for v in vs]
        vertical=[table.pop((u,v)) for u,v in zip(vs,vs[1:])]
        if c:links.append([table.pop((v-1,v)) for v in vs])
        def weight(s):
            if any(v in ev and bit(s,r)!=ev[v] for r,v in enumerate(vs)):return 0
            a=prod(t[bit(s,i)] for i,t in enumerate(unary))
            return a*prod(t[2*bit(s,i)+bit(s,i+1)] for i,t in enumerate(vertical))
        local.append([weight(s) for s in states])
    assert not table
    mat_ops=0;maxbits=0
    def move(arr,edge,back=False):
        nonlocal mat_ops,maxbits
        a=arr[:]
        for r,(p,q,u,v) in enumerate(edge):
            if back:q,u=u,q
            mask=1<<r
            for i in states:
                if i&mask:continue
                j=i|mask;x,y=a[i],a[j]
                a[i]=p*x+u*y;a[j]=q*x+v*y
                mat_ops+=1
            maxbits=max(maxbits,max(a).bit_length())
        return a
    def times(a,b):return [x*y for x,y in zip(a,b,strict=True)]
    left=[local[0]]
    for c in range(1,w):left.append(times(local[c],move(left[-1],links[c-1])))
    z=sum(left[-1]);assert z>0
    right=[1]*len(states);num=[None]*(h*w)
    for c in range(w-1,-1,-1):
        joint=times(left[c],right);assert sum(joint)==z
        for i in range(h):
            num[i*w+c]=[sum(joint[s] for s in states if bit(s,i)==a) for a in (0,1)]
        if c:right=move(times(local[c],right),links[c-1],True)
    assert sum(times(right,local[0]))==z
    assert all(sum(t)==z for t in num) and all(num[v][s]==z for v,s in ev.items())
    return dict(Z=z,numerators=num,marginals=[[str(Fraction(q,z)) for q in t] for t in num],
        column_states=1<<h,allowed_states=[sum(bool(x) for x in a) for a in local],pair_transforms=mat_ops,
        transform_mults=mat_ops*4,transform_adds=mat_ops*2,max_transform_bits=maxbits,Z_bits=z.bit_length(),
        seconds=time.monotonic()-start)
def enumerate_raw(file):
    """Separate line reader, Cartesian joint enumeration, generic UAI indexing."""
    lines=file.read_text().splitlines()
    n=int(lines[1]);cards=list(map(int,lines[2].split()));nf=int(lines[3])
    factors=[]
    for j in range(nf):
        axes=list(map(int,lines[4+j].split()))[1:]
        vals=list(map(int,lines[5+nf+2*j].split()))
        factors.append((axes,vals))
    data=list(map(int,Path(str(file)+'.evid').read_text().split()))
    fixed=[(data[2*i+1],data[2*i+2]) for i in range(data[0])]
    mass=0;total=0;nums=[[0]*c for c in cards]
    for assignment in product(*map(range,cards)):
        if not all(assignment[v]==s for v,s in fixed):continue
        weight=1
        for scope,arr in factors:
            index=0
            for v in scope:index=index*cards[v]+assignment[v]
            weight*=arr[index]
        total+=1;mass+=weight
        for i,a in enumerate(assignment):nums[i][a]+=weight
    return dict(Z=mass,numerators=nums,compatible_assignments=total)
def solve(c,inputs,tiny):
    f=inputs/c['model'];binding=dict(model_sha256=sha(f),evidence_sha256=sha(Path(str(f)+'.evid')))
    assert binding==c['binding'];r=transfer(f,c['H'],c['W']);r.update(case=c['case'],binding=binding)
    if tiny:
        brute=enumerate_raw(f)
        assert brute['Z']==r['Z']>0 and brute['numerators']==r['numerators']
        r.update(raw_enumeration=brute,agrees=True)
    return r
if __name__=='__main__':
    start=time.monotonic();task,inputs,out=map(Path,sys.argv[1:]);job=load(task)
    def timeout(*_):raise TimeoutError('internal reference clock')
    signal.signal(signal.SIGALRM,timeout);signal.setitimer(signal.ITIMER_REAL,job['inner'])
    assert not any(s.split('.')[0]=='pgm' for s in sys.modules)
    result=[solve(c,inputs,True) for c in job['cases']] if job['arm']=='diagnostic' else solve(job,inputs,False)
    out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(job['id'],'elapsed',time.monotonic()-start,'raw integer transfer completed')
