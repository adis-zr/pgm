"""Independent audit only. Accepted field_lab/path_spectral/check_rowgap.py
(SHA-256 8753c900b2a9590dd38bb2d82c417ffb44e906b12a508e68823b4df3d304aca8),
using the version-identical FM44/45 checks in this repository.
No proposer, spectral fitter or package runtime is imported.
"""
from fractions import Fraction
from itertools import combinations, product
import math

import numpy as np

from research.fm45.verifygap import interaction, certify, charge, check, T


def upperroot(f):
    n=math.isqrt(f.numerator//f.denominator)
    return n+int(n*n<f)

def table_neighbors(mesh):
    verts=[(a,b,c,mesh-a-b-c) for a in range(mesh+1) for b in range(mesh+1-a)
           for c in range(mesh+1-a-b)]
    index={v:j for j,v in enumerate(verts)}
    edge=[]
    for s,u in enumerate(verts):
        for dx in product((-1,0,1),repeat=4):
            v=tuple(a+b for a,b in zip(u,dx))
            if v in index and s<=index[v]:edge.append((s,index[v]))
    return np.array(verts,dtype=np.int64),np.array(edge,dtype=np.intp)

def proof_terms(rows,d,mesh,V,pairs):
    # columns compared pairwise, six unordered choices. First sum over
    # the simplex vertex; then take the worst absolute contrast.
    bounds=np.zeros((len(rows),len(V),4),dtype=np.int64)
    for b,c in combinations(range(4),2):
        g=rows[:,:,b]-rows[:,:,c]
        tmp=mesh*g[:,None,:]-(g@V.T)[:,:,None]
        bounds=np.maximum(bounds,abs(tmp))
    heights=(bounds+mesh-1)//mesh+4+((8192*d*d+8*2048**2-1)//(8*2048**2))[:,None,None]
    check(np.all((heights>=0)&(heights<=4500)) and mesh<=8,'fourth-power range')
    g=heights*heights
    g*=g
    p,q=pairs.T
    tot=np.zeros((len(rows),len(p)),dtype=np.int64)
    for i in range(4):
        tot+=V[p,i]*g[:,q,i]+V[q,i]*g[:,p,i]
    return tot.max(axis=1)

def verify_gap(k,tabs,groups,witness,proof,require_positive=True):
    check(groups and all(len(g)==1 and k[g[0]]==4 for g in groups),'four-state singletons')
    check(proof['mode']=='rowgeom' and type(proof['mesh']) is int and proof['mesh']==8,'certificate mode')
    mesh=proof['mesh'];vertices,neighbors=table_neighbors(mesh)
    A,states,old=interaction(k,tabs,groups,'sharp')
    coords=[tuple(i[0] for i in st) for st in states]
    edges=list(combinations(range(len(groups)),2))
    dim = len(A)
    check(dim == 4*len(groups) <= 512 and int(np.abs(A).max()) <= T, 'signed interaction range')
    eligible, distinct, improved = 0, set(), 0
    totals=[0]*len(groups)
    retained_fm45_costs=[0]*len(groups)
    for start in range(0,len(edges),24):
        batch=edges[start:start+24]
        tables=[]; spans=[]
        for i,j in batch:
            a=A[np.ix_(coords[i],coords[j])]
            u=0
            for r,s in combinations(range(4),2):
                v=a[r]-a[s]
                u=max(u,int(max(v)-min(v)))
            u=math.ceil(Fraction((u+36)*2048,T))
            check(u<2048,'removed edges outside domain')
            spans.append(u)
            # Alternative coarse rounding formula.
            t=(a*8192*2+T)//(2*T)
            tables.append(t)
        r=np.array(spans,np.int64);sel=np.flatnonzero(r<=1024)
        eligible += len(sel)
        distinct.update(spans)
        new=[charge(u,4,'sharp') for u in spans]
        for (i,j),cost in zip(batch,new):
            retained_fm45_costs[i]+=cost
            retained_fm45_costs[j]+=cost
        if len(sel):
            tab=np.array(tables)[sel];d=r[sel]
            s=np.minimum(proof_terms(tab,d,mesh,vertices,neighbors),proof_terms(tab.swapaxes(1,2),d,mesh,vertices,neighbors))
            for z,v in zip(sel,s):
                width=Fraction(spans[z],2048)
                sq=Fraction(int(v),2*mesh)*(Fraction(T,8*8192**2)/(1-width/6))**2
                excess=width**4*(4+width)/((2+width)*(4-width)*(16*(2-width)-width**2*(2+width)))
                more=math.ceil(T*(width**3/64+excess))
                alt = upperroot(sq)+more
                improved += int(alt < new[z])
                new[z]=min(new[z],alt)
        for (i,j),v in zip(batch,new):
            totals[i]+=v;totals[j]+=v
    # interaction() zeroes omitted strong-edge blocks after debiting them.
    # Their true omission fee (d>=1) is strictly larger than charge(1,4,'sharp')
    # for a zero block. Equality here proves none were discarded.
    check(retained_fm45_costs==old,'discarded strong interaction')
    check(totals==proof['cost_ticks'] and all(type(v) is int for v in proof['cost_ticks']), 'cost vector')
    if require_positive:
        check(max(totals) < T, 'local debit')
    # Restrict the generic FM45 witness to the actual singleton implementation.
    check(witness.shape == (dim,dim) and witness.dtype in (np.int32,np.int64), 'Gram witness form')
    pad, scores = certify(A,states,totals,witness)
    check(type(proof['max_pad']) is int and pad==proof['max_pad'] and
          all(type(v) is int for v in proof['score_ticks']) and
          scores==proof['score_ticks'], 'Gram scores')
    m=1-Fraction(max(scores),4*T)
    check(m==Fraction(proof['m']) and float(m)==proof['margin'] and
          (not require_positive or m>0), 'margin')
    worst = scores.index(max(scores))
    return dict(margin=str(m), max_pad=pad, worst_site=worst,
                worst_cost_ticks=totals[worst], worst_score_ticks=scores[worst],
                worst_diameter_ticks=scores[worst] - 4*totals[worst],
                max_cost_ticks=max(totals), eligible_edges=eligible, improved_edges=improved,
                distinct_deltas=len(distinct), vertices=len(vertices), neighbors=len(neighbors),
                tiles=(eligible+31)//32, audit_edge_batches=(len(edges)+23)//24,
                audit_gram_products=dim*dim*(dim-4) + 6*len(groups)*dim,
                audit_mpfr160_logs=32*len(edges))
