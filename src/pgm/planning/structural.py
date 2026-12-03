"""Shared structural method/order planning; numerical executors consume its result.

Prices remain explicit arithmetic forecasts. The candidate inventory and
compatibility entry points are preserved; no certificate uses a price.
"""
import math
import time


def support_construction_window(*, now, deadline, scout_seconds, incumbent_admitted):
    """Only an admitted incumbent makes discovering its replacement optional.

    Without one, construction uses the already allocated compute window. It
    cannot borrow from publication or extend the request's absolute deadline.
    """
    from .lifecycle import construction_deadline
    return construction_deadline(now+scout_seconds,deadline,fallback_admitted=incumbent_admitted)

def _dag_forecast(stats):
    return sum(stats.get(k,0) for k in ('scalar_ops_predicted','normalization_adds','normalization_divisions','additive_recognition_subtractions','additive_recognition_additions'))

def _discover_stream_component(m, deadline, inherited_dag=None, *, clock=time.monotonic):
    """Recognize and price the fixed method, without building an unused order.

    This is the same binary/bipartite scopes-only forecast as general discovery.
    Execution still validates source values, eligibility and positive mass. The
    absolute compute deadline covers recognition, including every 256 visits;
    removing optional support searches does not remove cooperative cancellation.
    """
    from collections import deque
    t = clock()
    visits = 0

    def check():
        if deadline is not None and clock() >= deadline:
            raise TimeoutError('stream discovery deadline')

    def visit():
        nonlocal visits
        visits += 1
        if visits % 256 == 0:
            check()

    check()
    g = {}
    valid = True
    for v, d in enumerate(m['cards']):
        visit()
        g[v] = set()
        if d != 2:
            valid = False
    check()
    for f in m['factors']:
        visit()
        if len(f['scope']) > 2:
            valid = False
            break
        if len(f['scope']) == 2:
            a, b = f['scope']
            g[a].add(b)
            g[b].add(a)
    check()
    color = {}
    if valid:
        for a in g:
            visit()
            if a in color:
                continue
            color[a] = 0
            q = deque([a])
            while q:
                visit()
                v = q.popleft()
                for w in g[v]:
                    visit()
                    if w not in color:
                        color[w] = 1 - color[v]
                        q.append(w)
                    elif color[w] == color[v]:
                        valid = False
    check()
    candidates = []
    discovery = [dict(kind='support', not_priced='explicit stream route; support order and geometry unused')]
    cost = float('inf')
    if valid:
        sides = [0, 0]
        for c in color.values():
            visit()
            sides[c] += 1
        size = min(sides)
        entries = 0
        for f in m['factors']:
            visit()
            entries += len(f['values'])
        cost = (1 << size) * (8 * len(g) + 4) + entries
        candidates.append((cost, 'stream'))
        discovery.append(dict(kind='stream', conditioned_variables=size, scalar_forecast=cost))
    check()
    discovery.append(dict(candidate_selection='explicit stream route; no comparison with unpriced methods',
                          candidates=candidates, planning_wall_s=clock() - t))
    return dict(model=m, kind='stream', forecast=cost, dag=inherited_dag, order=None, discovery=discovery)

def _discover_component(m, deadline, route='auto', inherited_dag=None, *, clock=time.monotonic):
    if route == 'stream':
        return _discover_stream_component(m, deadline, inherited_dag, clock=clock)
    from pgm.algorithms.structural import dag, planning, geometry
    from collections import deque
    t=clock();discovery=[];candidates=[];dp=inherited_dag
    allowance=lambda: min(deadline if deadline is not None else float('inf'),clock()+2)
    try:order,ostats=planning.order_and_price(m,deadline=allowance())
    except TimeoutError:
        # A cheap complete valid order remains available after an optional search.
        order=list(range(len(m['cards'])));vol=math.prod(m['cards'])
        ostats=dict(scalar_forecast=5*(len(m['factors'])+len(order)+1)*max(1,len(order))*vol,
                    order_capped=True,forecast_kind='coarse full-product upper forecast after planning timeout')
    geo=geometry.discover(m,deadline=allowance())
    if geo:
        try:
            gp=planning.price(m,geo['order'],deadline=allowance())
            if gp['scalar_forecast']<ostats['scalar_forecast']:order=geo['order'];ostats.update(gp)
            discovery.append(dict(kind='geometry',stats=geo['stats']))
        except TimeoutError:discovery.append(dict(kind='geometry',declined='pricing deadline'))
    candidates.append((ostats['scalar_forecast'],'support'))
    discovery.append(dict(kind='support',stats=ostats))
    if route in ('auto','dag'):
        try:
            if dp is None:dp=dag.plan(m,deadline=allowance())
            ds=dp['stats'];cost=_dag_forecast(ds)
            candidates.append((cost,'dag'));discovery.append(dict(kind='dag',stats=ds,reused=inherited_dag is not None))
        except (ValueError,TimeoutError) as e:discovery.append(dict(kind='dag',declined=str(e)))
    g={v:set() for v in range(len(m['cards']))};valid=all(d==2 for d in m['cards'])
    for f in m['factors']:
        if len(f['scope'])>2:valid=False;break
        if len(f['scope'])==2:a,b=f['scope'];g[a].add(b);g[b].add(a)
    color={}
    if valid:
        for a in g:
            if a in color:continue
            color[a]=0;q=deque([a])
            while q:
                v=q.popleft()
                for w in g[v]:
                    if w not in color:color[w]=1-color[v];q.append(w)
                    elif color[w]==color[v]:valid=False
    if valid:
        size=min(sum(c==0 for c in color.values()),sum(c==1 for c in color.values()))
        cost=(1<<size)*(8*len(g)+4)+sum(len(f['values']) for f in m['factors'])
        candidates.append((cost,'stream'));discovery.append(dict(kind='stream',conditioned_variables=size,scalar_forecast=cost))
    chosen=min(candidates)[1] if route=='auto' else route
    if chosen=='dag' and dp is None:raise ValueError('requested DAG route unavailable')
    cost=next((c for c,k in candidates if k==chosen),float('inf'))
    discovery.append(dict(candidate_selection='minimum scalar forecast; not a bit-work or global optimum',candidates=candidates,planning_wall_s=clock()-t))
    return dict(model=m,kind=chosen,forecast=cost,dag=dp,order=order,discovery=discovery)

