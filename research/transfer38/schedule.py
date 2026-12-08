"""Scope-only, independent accounting. No pgm or arithmetic on potentials."""
from itertools import combinations
def grid(H,W):
    n=H*W
    return sorted((v,u) for v in range(n) for u in (v+1,v+W)
                  if u<n and (u==v+W or u%W))
def plan(H,W,obs,target,how):
    """Forecast either greedy rule, a constructive scan, or reconstruct a supplied order."""
    edges=grid(H,W); free=set(range(H*W))-set(obs)
    adj={v:set() for v in free}; sources={v:1 for v in free}
    for a,b in edges:
        if a in free and b in free:adj[a].add(b);adj[b].add(a)
        elif a in free:sources[a]+=1
        elif b in free:sources[b]+=1
    trace=[]; children={v:[] for v in free}
    while adj:
        def key(v):
            if how=='scan':return (v%W,v//W)
            ns=adj[v]
            fill=sum(j not in adj[i] for i,j in combinations(ns,2)) if how=='fill' else 0
            return fill,len(ns),v
        v=how[len(trace)] if isinstance(how,list) else min(adj,key=key)
        nei=adj.pop(v)
        sources[v]+=sum((min(v,u),max(v,u)) in edges for u in nei)
        for a in nei:adj[a]=(adj[a]|nei)-{v,a}
        trace.append(dict(v=v,B=2<<len(nei),separator=sorted(nei),source=sources[v]))
    rank={x['v']:i for i,x in enumerate(trace)}
    need=set(target)
    for x in trace:
        v=x['v'];p=min(x['separator'],key=rank.get,default=None);x['consumer']=p
        if p is not None:
            children[p].append(v)
            if v in need:need.add(p)
    full=target==free
    roots=sum(x['consumer'] is None for x in trace)+len(obs)
    demanded_roots=sum(x['consumer'] is None and x['v'] in need for x in trace)+(len(obs) if full else 0)
    add=0;mul=2*roots+demanded_roots;fadd=fmul=rev=num=0
    for x in trace:
        v=x['v'];b=x['B'];k=x['source']+len(children[v]);fadd+=b;fmul+=b*(k-1)
        x.update(inputs=k,children=children[v],reverse=v in need,numerator=v in target)
        if v in need:
            rev+=b; num+=b*(v in target)
            h=len(need.intersection(children[v]))
            mul+=b*(2*(k-1)+2*h+(v in target));add+=b*(h+(v in target))
    peak=max(x['B'] for x in trace);F=sum(x['B'] for x in trace)
    eff=sum(1 if v in obs else 2 for v in range(H*W))+sum(1<<len(set(edge)-set(obs)) for edge in edges)
    return dict(order=list(rank),width=peak.bit_length()-2,peak_bag=peak,forward=F,reverse=rev,
                numerator_rows=num,context_only_rows=rev-num,reverse_buckets=len(need),roots=roots,demanded_roots=demanded_roots,
                effective_entries=eff,native_bytes=10*(F//2+eff+3*peak)+(64<<20)+2400*len(free),
                scheduling_units=(F+rev+1)//2,forward_mul=fmul,forward_add=fadd,root_mul=2*roots,
                reverse_mul=mul-2*roots,reverse_add=add,adds=add+fadd,mults=mul+fmul,buckets=trace)
def stream(H,W,obs,target):
    parts=[list(range(W))] if not obs else [list(range(W//2)),list(range(W//2+1,W))]
    components=[]
    for cols in parts:
        sides=[[r*W+c for r in range(H) for c in cols if (r+c-cols[0])%2==par] for par in (0,1)]
        a,b=sorted(sides,key=len);m,n=len(a),len(b)
        aa=[i for i,v in enumerate(a) if v in target];bb=[i for i,v in enumerate(b) if v in target]
        L=1<<m;pa=1<<(m-1).bit_length();pb=1<<m.bit_length()
        tree=pa-1+2*n*(pb-1)+(L-1)*((pa.bit_length()-1)+2*n*(pb.bit_length()-1))
        full=tree+L*(6*n+1)+m*L//2
        suffix=n if len(aa)+len(bb)==m+n else n-1-min(bb) if bb else 0
        rec=len(aa)*L//2+L*(3*len(bb)+suffix)
        kept=tree+L*(2*n+1)+rec
        components.append(dict(A=a,B=b,m=m,n=n,configs=L,global_legacy=tree+L*(2*n+1),recovery=rec,
            full_recovery=m*L//2+4*n*L,legacy_upper=kept,full_units=L*(m+n),
            projected_units=(L*(m+n)*kept+full-1)//full,
            base_with_mask_bound=2*n*(2*pb*16+128)+32*m*n+256*(m+n+1)+m+n+24,
            metadata_bound=4096+16*(m+1)+8*m*n))
    return components
