"""Recompute the post-freeze FB30 comparison from saved bytes, offline."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path


def check(ok, why):
    if not ok:
        raise ValueError(why)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def rescale(source):
    """Independent exact reconstruction of the scales for this integer fixture.

    Check the exact geometric mean falls well inside its binary64 rounding
    cell, even if perturbed by 2^-100 relative (the 110-bit MPFR root in
    inference). Integer products here are exact at 110 bits.
    """
    it=iter(source.read_bytes().split())
    check(next(it)==b'MARKOV' and int(next(it))==60 and all(int(next(it))==2 for _ in range(60)), 'header')
    scopes=[tuple(int(next(it))for _ in range(int(next(it)))) for _ in range(int(next(it)))]
    check(len(scopes)==len({tuple(sorted(s))for s in scopes}), 'factor uniqueness')
    factor=F(1)
    for s in scopes:
        n=int(next(it))
        check(len(s) in (1,2) and n==2**len(s),'factor shape')
        y=math.prod(int(next(it))for _ in range(n))
        check(0<y<2**110,'integer product')
        x=y**(1/n)
        lower=(F(math.nextafter(x,-math.inf))+F(x))/2
        upper=(F(math.nextafter(x,math.inf))+F(x))/2
        d=F(1,1<<100)
        check(lower**n<y*(1-d)**n and upper**n>y*(1+d)**n,'ambiguous binary64 scale')
        factor*=F(x)
    check(next(it,None) is None, 'trailing tokens')
    return factor


def audit(folder,evidence):
    source=evidence/'inputs/FB30.uai'
    result=evidence/'raw/FB30-A-0-new.json'
    receipt=evidence/'logs/FB30-A-0-new.json'
    ref=folder/'FB30.json'
    z,t,r=read(result),read(ref),read(receipt)
    binding={'model_sha256':digest(source),'evidence_sha256':digest(Path(str(source)+'.evid'))}
    check(Path(str(source)+'.evid').read_bytes().split()==[b'0'], 'empty evidence')
    for ids in (z['binding'],t['binding'],r):
        check(all(ids[k]==v for k,v in binding.items()), 'input binding')
    check(digest(result)==r['raw_sha256'] and r['complete'] and z['complete'] and z['route']=='split','original result')
    check(r['delta']=='0' and r['epsilon']=='1/200' and z['K']==z['published']==120,'request')
    parts=[folder/f'FB30.part{i}.json'for i in range(8)]
    counts=[[0,0]for _ in range(60)]
    total=0
    for i,path in enumerate(parts):
        a=read(path)
        check(a['shard']==i and a['work']['left_assignments']==2**27 and len(a['nums'])==60,'shard')
        mass=int(a['Z'])
        check(mass>0,'positive slice mass')
        total+=mass
        for j,q in enumerate(a['nums']):
            check(len(q)==2 and min(q)>=0 and sum(q)==mass,'normalized slice')
            if 27<=j<30:
                check(q[(i>>(j-27))&1]==mass,'slice conditioning')
            else:
                check(min(q)>0,'positive coordinate')
            for x in range(2):
                counts[j][x]+=q[x]
    check(str(total)==t['clamped_weight'] and t['rows']==2**30 and t['status']=='EXACT','Z')
    lo,hi=z['binding']['log2_Z_outer']
    check(F(2)**lo<=total<=F(2)**hi,'Z range')
    rel=abs(F(float.fromhex(z['scaled_mass']))*rescale(source)/total-1)
    check(rel<=F(z['mass_relative_bound']),'partition relative error')
    variables=set(map(str,range(60)))
    check(set(z['points'])==set(z['boxes'])==set(t['points'])==variables,'inventory')
    scale=z['scale']
    errors={}; radii={}; missed=[]
    for v in sorted(variables,key=int):
        check(len(z['points'][v])==len(z['boxes'][v])==len(t['points'][v])==2,'states')
        check(sum(z['points'][v])==scale,'point sum')
        for x in range(2):
            q=F(counts[int(v)][x],total)
            check(0<q<1 and q==F(t['points'][v][x]),'exact merge')
            p=F(z['points'][v][x],scale)
            a,b=[F(h,scale) for h in z['boxes'][v][x]]
            check(0<=a<=p<=b<=1,'box order')
            errors[v,x]=abs(p-q)
            radii[v,x]=max(b-p,p-a)
            if not a<=q<=b:
                missed.append([v,x])
    worst=max(errors,key=errors.get)
    summary=dict(method='post-freeze eight-way Gray enumeration of the signed 60-variable input',
                 binding=binding,reference_sha256=digest(ref),result_sha256=digest(result),
                 part_sha256=[digest(p)for p in parts],rows=2**30,Z_bits=total.bit_length(),
                 partition_relative_error=float(rel),partition_bound=float(F(z['mass_relative_bound'])),
                 max_error=float(errors[worst]),worst_coordinate=worst,max_error_exact=str(errors[worst]),
                 max_radius=float(max(radii.values())),checked=len(errors),box_misses=missed,
                 point_failures=sum(x>F(r['epsilon'])for x in errors.values()),
                 radius_failures=sum(x>F(r['epsilon'])for x in radii.values()))
    (folder/'validation.json').write_text(json.dumps(summary,indent=2)+'\n')
    print({k:v for k,v in summary.items() if k not in ('max_error_exact','part_sha256')})
    check(not missed and summary['point_failures']==summary['radius_failures']==0, 'contradiction')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('evidence',type=Path)
    args=parser.parse_args()
    audit(args.folder,args.evidence)
