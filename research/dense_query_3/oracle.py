"""DENSE-QUERY-3 hindsight challenge. No solver, production imports or randomness.

Input is restricted to independently checked F looks and the original anonymous
source. This does not change the recorded sampler's stopping rule or answer.
States are (gate,L0,L1,L2,L3,R). Product counts always include all opened burns.
"""
from fractions import Fraction as Q
from functools import lru_cache
from itertools import permutations, product
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify

NAMES = ('L0', 'L1', 'L2', 'L3', 'R')
RATES = (37888,37376,37376,37376,333312)
INIT = (0,8192,8192,8192,8192,0)
INCIDENT = (1,*INIT[1:])
OPEN = (2,*INIT[1:5],256)
RIGHT = ((4,512), (4,1024), (4,2048))
TOP = (2,16384,16384,16384,16384,2048)
FIXED = (*TOP[:5],1024)
TAIL = tuple((j,32768) for j in range(4))
GRID = tuple((2,*left,m) for left in product([8192,16384],repeat=4)
             for m in (256,512,1024,2048))
ORDERS = tuple(x for x in permutations(tuple((j,16384) for j in range(4)) + RIGHT)
               if tuple(a for a in x if a[0]==4)==RIGHT)
assert len(ORDERS)==840


def advance(state, action):
    i,m=action
    assert state[0]==2 and state[i+1]*2==m
    return (*state[:i+1],m,*state[i+2:])


def sequence(order):
    yield INIT
    yield INCIDENT
    state = OPEN
    yield state
    for action in (*order,*TAIL):
        state = advance(state,action)
        yield state


def successors(state):
    # Independent of order enumeration, including forced transitions.
    if state==INIT:
        return [INCIDENT]
    if state==INCIDENT:
        return [OPEN]
    free = [(j,2*v) for j,v in enumerate(state[1:]) if v<TOP[j+1]]
    if not free:
        free = [(j,32768) for j,v in enumerate(state[1:5]) if v==16384][:1]
    return [advance(state,a) for a in free]


def solve_dp(data,start,next_states):
    """Price first hits at their absolute costs on a product DAG of active targets."""
    @lru_cache(None)
    def visit(s, pending):
        fee=0
        unresolved=[]
        for i in pending:
            record=data[i].get(s)
            if record is None:
                return None
            if record['ok']:
                fee+=record['W']
            else:
                unresolved.append(i)
        if not unresolved:
            return fee
        children=[visit(t,tuple(unresolved)) for t in next_states(s)]
        return min((fee+x for x in children if x is not None),default=None)
    return visit(start,tuple(range(len(data))))


def first(table,walk):
    for state in walk:
        row=table.get(state)
        if row is None:
            return None,'unavailable',state
        if row['ok']:
            return row['W'],'success',state
    return None,'exhausted',state


def enumeration(tables, walks):
    out=[]
    for walk in walks:
        stops=[first(table,walk) for table in tables]
        total=sum(s[0] for s in stops) if all(s[0] is not None for s in stops) else None
        out.append((total,stops))
    return out


def selftest():
    """Exhaust all 16 x 16 pass landscapes on a two-action grid."""
    nodes=((0,0),(1,0),(0,1),(1,1))
    paths=[(nodes[0],nodes[i],nodes[3]) for i in (1,2)]
    def next_states(s):
        return [t for t in nodes if sum(t)==sum(s)+1 and all(a<=b for a,b in zip(s,t))]
    cases=[{s:dict(ok=bool(mask&(1<<k)),W=10+s[0]+3*s[1])
            for k,s in enumerate(nodes)} for mask in range(16)]
    count=gaps=0
    for pair in product(cases,repeat=2):
        brute=min((w for w,_ in enumeration(pair,paths) if w is not None),default=None)
        assert brute==solve_dp(pair,nodes[0],next_states)
        if brute is not None:
            gaps+=brute>sum(min(r['W'] for r in tab.values() if r['ok']) for tab in pair)
        count+=1
    assert gaps>0
    full=[tuple(sequence(order)) for order in ORDERS]
    assert len(set(full))==840 and all(len(x)==14 for x in full)
    assert all(y in successors(x) for walk in full for x,y in zip(walk,walk[1:]))
    nodes=set.union(*map(set,full))
    assert len(nodes)==70 and set(GRID)<=nodes
    pair=[{s:dict(W=sum(s[1:]),ok=s[i]==16384 and s[3-i]==8192 or s[4]==32768)
           for s in nodes} for i in (1,2)]
    optimum=min(w for w,_ in enumeration(pair,full))
    assert optimum==solve_dp(pair,INIT,successors)
    return dict(exhaustive_pass_patterns=count,strict_gaps=gaps,orders=len(full),states=len(nodes),
                toy_common_cost=optimum,matched=True)


def label(action):
    i,m=action
    return NAMES[i],m


def midpoint(box):
    lo,hi=map(sum,zip(*box))
    return [l if hi==lo else l+(1-lo)*(u-l)/(hi-lo) for l,u in box]


def contract(box):
    mid=midpoint(box)
    assert sum(mid)==1
    return verify.project([[(l+v)/2,(u+v)/2] for (l,u),v in zip(box,mid,strict=True)])


def priority(tables,cut):
    unary=tables[cut['B'],]
    return sorted(range(4),key=lambda j:(-unary[cut['classes'][j][0]],j))


def select(mode,order,state,box,rho,ratios):
    """No access to the prefix store, future legality data or target identity."""
    left=tuple((i,16384) for i in order)
    template=left+RIGHT if mode=='H' else left[:2]+RIGHT+left[2:]
    allowed=[(i,m) for i,m in template if m==2*state[i+1]]
    use_forecast=mode=='P' and bool(allowed)
    if not allowed:
        allowed=[(i,m) for i,m in TAIL if m==2*state[i+1]][:1]
    if not allowed:
        return None,None
    forecasts=[]
    if use_forecast:
        p,a,t=box
        for i,m in allowed:
            hypothetical=list(p)
            if i<4:
                hypothetical[i]=contract(p[i])
            aa=contract(a) if i==0 else a
            tt=contract(t) if i==4 else t
            gate=verify.gate(hypothetical,aa,ratios,tt,2,measured=True)
            products=RATES[i]*(m-state[i+1])
            score=max(Q(0),rho-gate['radius'])/products
            forecasts.append(dict(action=label((i,m)),products=products,radius=gate['radius'],
                                  score=score,work=gate['work']))
        best=max(x['score'] for x in forecasts)
        ties=[k for k,row in enumerate(forecasts) if row['score']==best]
        chosen=allowed[ties[0]]
    else:
        ties=[]
        chosen=allowed[0]
    return chosen,dict(counts=state[1:],allowed=list(map(label,allowed)),chosen=label(chosen),
                       forecasts=forecasts,before=rho,ties=[label(allowed[i]) for i in ties])


class Prefix:
    """Reveal an exact box only at the requested allocation."""
    def __init__(self,d,audit):
        model,evidence,query=[(d/f).read_bytes() for f in ('model.uai','model.uai.evid','query.json')]
        n,tables,q=verify.parse(model,evidence,query)
        cut=verify.split(n,tables,q)
        assert n==128 and len(cut['L'])==32 and len(cut['R'])==96
        self.order=priority(tables,cut)
        self.ratios=[[x/y for x,y in zip(row,cut['f'][0])] for row in cut['f']]
        self.cut=cut
        self.coarse=verify.coarse(tables,cut)['t']
        self.looks={}
        self.burn={}
        self.visited={}
        self.calls=0
        self.pairs=0
        raw=d/'answer.json'
        if not raw.exists():
            raw=d/'prefix.json'
        calls=json.loads(raw.read_bytes()).get('calls',{}) if raw.exists() else {}
        for proof in audit.get('fields',[]):
            name=proof['kind']
            stats=proof.get('field_stats') or {}
            for look in audit.get('looks',{}).get(name,[]):
                if not look['positive_numerator'] or not look.get('replayed'):
                    continue
                if not stats.get('gram_checked'):
                    continue
                assert look['boxes'] and look['ticks_sha256']
                raw_field=calls[name]['result']['mechanism']['joint_field']
                if not all(key in raw_field for key in ('native_build','coefficients_b64')):
                    continue
                assert raw_field['burn_completed']==raw_field['burn']==stats.get('burn',raw_field['burn'])
                j=NAMES.index(name)
                assert proof['n']==(96 if j==4 else 32)
                n,k=proof['n'],len(look['sites'])
                assert RATES[j]==36*n*n+16*k*n
                # Audit holds actual replayed ticks, projections and continuity checks.
                self.burn[j]=4*n*raw_field['burn']
                boxes=[verify.project(b) for b in look['boxes']]
                expected=[cut['R'].index(cut['B'])] if j==4 else [cut['L'].index(q)]
                if j==0:
                    expected.append(cut['L'].index(cut['A']))
                assert look['sites']==sorted(expected)
                # The native mask is sorted even when the explicit caller requests Q,A.
                self.looks[j,look['count']]=[boxes[look['sites'].index(x)] for x in expected]

        # Bind every terminal and every logged R composition to the same
        # boxes, including L0's native/external ordering and the B permutation.
        if audit.get('p'):
            expected=[audit['p'][j] for j in range(4)]
            assert self.ratios==[[Q(x) for x in row] for row in audit['ratios']]
            for j in range(4):
                m=calls[NAMES[j]]['result']['mechanism']['joint_field']['observations']
                assert self.looks[j,m][0]==verify.project(expected[j])
                if j==0:
                    assert self.looks[j,m][1]==verify.project(audit['a'])
        for g in audit.get('right_gates',[]):
            m=g['count']
            if (4,m) in self.looks:
                t=verify.remote(self.looks[4,m][0],cut,self.coarse)
                assert t==verify.project(g['gate']['t'])

    def get(self,state):
        if state not in self.visited:
            level=state[0]
            if any(m and (j,m) not in self.looks for j,m in enumerate(state[1:])):
                return None,None
            p=[self.looks[j,state[j+1]][0] for j in range(4)]
            a=self.looks[0,state[1]][1]
            t=([[Q(0),Q(1)]]*4 if level==0 else self.coarse if level==1 else
               verify.remote(self.looks[4,state[5]][0],self.cut,self.coarse))
            result=verify.gate(p,a,self.ratios,t,level,measured=True)
            W=[self.burn[j]+RATES[j]*m if m else 0 for j,m in enumerate(state[1:])]
            self.calls+=1
            self.pairs+=result['work']['pairs']
            result.update(W=sum(W),left=sum(W[:4]),right=W[4])
            self.visited[state]=result,(p,a,t)
        return self.visited[state]

    def replay(self,mode):
        assert mode in 'HCP'
        state=INIT
        actions=[]
        path=[]
        status='unavailable'
        while True:
            row,box=self.get(state)
            path.append(state)
            if row is None:
                break
            if row['ok']:
                status='success'
                break
            if state in (INIT,INCIDENT):
                state=INCIDENT if state==INIT else OPEN
                continue
            action,entry=select(mode,self.order,state,box,row['radius'],self.ratios)
            if action is None:
                status='exhausted'
                break
            state=advance(state,action)
            assert state in successors(path[-1])
            # The next observation becomes visible only after recording the choice.
            actions.append(entry)
            following,_=self.get(state)
            if following is not None:
                entry.update(after=following['radius'],delta=row['radius']-following['radius'],
                             products=following['W']-row['W'])
                assert entry['products']==RATES[action[0]]*(action[1]//2)
        return dict(mode=mode,status=status,state=state,path=path,actions=actions,
                    W=row['W'] if status=='success' else None,
                    radius=row['radius'] if row else None,priority=self.order)


def common_choice(x,y):
    """First different refinement at a shared, still-unresolved state."""
    other={tuple(a['counts']):a['chosen'] for a in y}
    for a in x:
        counts=tuple(a['counts'])
        if counts in other and tuple(a['chosen'])!=tuple(other[counts]):
            return dict(counts=counts,X=a['chosen'],Y=other[counts])
    return None


def challenge(key,prefixes):
    target_rows=[]
    replay={}
    tables=[]
    inventory={}
    states=(INIT,INCIDENT,*GRID,*tuple(sequence(ORDERS[0]))[-4:])
    assert len(states)==len(set(states))==70
    for target,source in zip('XY',prefixes,strict=True):
        table={}
        tables.append(table)
        # This phase precedes the grid sweep, each decision receives only current boxes.
        for mode in 'HCP':
            if source is not None:
                replay[target,mode]=source.replay(mode)
        for state in states:
            item,_=source.get(state) if source else (None,None)
            if item is not None:
                table[state]=item
            target_rows.append(dict(key=key,target=target,level=state[0],counts=state[1:],
                                    available=item is not None,**{k:v for k,v in (item or {}).items() if k!='level'}))
        inventory[target]=dict(grid=sum(s in table for s in GRID),total=len(table),
                               tail=sum(s in table for s in states[-4:]),
                               priority=source.order if source else None,
                               pairs=source.pairs if source else 0)
        fixed=table.get(FIXED)
        replay[target,'balanced']=dict(mode='balanced',state=FIXED,
             status=('unavailable' if fixed is None else 'success' if fixed['ok'] else 'insufficient'),
             W=fixed['W'] if fixed is not None and fixed['ok'] else None,
             radius=fixed['radius'] if fixed else None)
        for mode in 'HCP':
            replay.setdefault((target,mode),dict(mode=mode,status='unavailable',W=None))
    if all(prefixes):
        assert prefixes[0].order==prefixes[1].order
    paths=[tuple(sequence(order)) for order in ORDERS]
    trials=enumeration(tables,paths)
    ties={}
    out=dict(key=key,inventory=inventory,possible_orders=len(paths))
    for name,which in [('X',[0]),('Y',[1]),('common',[0,1])]:
        prices=[sum(stops[i][0] for i in which) if all(stops[i][0] is not None for i in which)
                else None for _,stops in trials]
        best=min((w for w in prices if w is not None),default=None)
        chosen=[idx for idx,w in enumerate(prices) if w==best and w is not None]
        assert best==solve_dp([tables[i] for i in which],INIT,successors)
        missing=sum(any(stops[i][1]=='unavailable' for i in which) for _,stops in trials)
        assessed=all(all(s in tables[i] for s in (INIT,INCIDENT,*GRID)) for i in which) and not missing
        out[name]=dict(best_observed=best,exact=bool(assessed),
                       feasible=len([w for w in prices if w is not None]),unavailable=missing,
                       n_ties=len(chosen),witness=chosen[0] if chosen else None)
        ties[name]=chosen
    schedules=[dict(key=key,index=i,order=list(map(label,order)),tail=list(map(label,TAIL)),
                    X=stops[0],Y=stops[1],W=w,
                    **{k+'_optimal_observed':i in v for k,v in ties.items()})
               for i,(order,(w,stops)) in enumerate(zip(ORDERS,trials,strict=True))]
    def total(a,b):
        return None if a is None or b is None else a+b
    sep=total(out['X']['best_observed'],out['Y']['best_observed'])
    common=out['common']['best_observed']
    exact=out['common']['exact'] and common is not None
    out['separate_observed']=sep
    out['common_minus_separate']=common-sep if exact else None
    if exact:
        assert sep<=common
        # Third check: costs strictly increase, so taking an earlier hit is harmless.
        possible=[x['W']+y['W'] for s,x in tables[0].items() if x['ok']
                  for t,y in tables[1].items() if y['ok']
                  and (all(i<=j for i,j in zip(s,t)) or all(j<=i for i,j in zip(s,t)))]
        assert min(possible)==common
    for mode in ('H','C','P','balanced'):
        x,y=[replay[t,mode] for t in 'XY']
        w=total(x['W'],y['W'])
        out[mode]=dict(W=w,vs_common=w-common if w is not None and exact else None,
                       vs_separate=w-sep if w is not None and exact else None,
                       first_different_choice=common_choice(x.get('actions',[]),y.get('actions',[])))
    rows=[dict(key=key,target=t,**d) for (t,m),d in replay.items()]
    return out,rows,target_rows,schedules


def alternatives(result, replay_rows, states):
    """Explain decisions after all same-record walks, never inside the policy.

    Optimal continuations after a choice need all successors or explicit
    missingness. Charge absolute stopped costs, so net regrets telescope.
    """
    rows=[]
    for target in 'XY':
        table={(s['level'],*s['counts']):s for s in states if s['target']==target and s['available']}
        full=len(table)==70
        if not table:
            continue
        for record in replay_rows:
            if record['target']!=target or record['mode']=='balanced':
                continue
            path=record.get('actions',[])
            regret=0
            for step,action in enumerate(path):
                at=(2,*action['counts'])
                optimal=solve_dp([table],at,successors) if full else None
                assert not table[at]['ok']
                for candidate in action['allowed']:
                    i,m=NAMES.index(candidate[0]),candidate[1]
                    s=advance(at,(i,m))
                    assert s in successors(at)
                    row=table.get(s)
                    cost=RATES[i]*(m-at[i+1])
                    if row:
                        assert cost==row['W']-table[at]['W']
                    chosen=action['chosen']==candidate
                    after=solve_dp([table],s,successors) if full else None
                    loss=after-optimal if after is not None else None
                    if chosen and loss is not None:
                        assert loss>=0
                        regret+=loss
                    pred=next((x for x in action['forecasts'] if x['action']==candidate),None)
                    realized=table[at]['radius']-row['radius'] if row else None
                    predicted=table[at]['radius']-pred['radius'] if pred else None
                    rows.append(dict(key=result['key'],target=target,mode=record['mode'],step=step+1,
                                     at=at,action=candidate,chosen=chosen,increment=cost,
                                     predicted_delta=predicted,actual_delta=realized,
                                     forecast_score=pred['score'] if pred else None,
                                     actual_score=max(Q(0),realized)/cost if row else None,
                                     error=realized-predicted if pred and row else None,
                                     gate_pass=row['ok'] if row else None,
                                     optimal=optimal,forced_choice_optimal=after,lost_products=loss))
            if full and record['status']=='success':
                assert regret==record['W']-result[target]['best_observed']
    return rows
