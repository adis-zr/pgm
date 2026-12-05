"""Streaming signed finding expansion with explicit outward MPFR arithmetic.

The sum integrates every root assignment. This is existing Quickscore/signed
evidence mathematics; only the bounded precision and execution layout are new.
"""
from collections import Counter
from fractions import Fraction as F

from research.promedas30 import rare_causes as C


class Arithmetic(C.Arithmetic):
    def __init__(self,precision,limit):
        super().__init__(precision);self.limit=limit;self.total=0

    def endpoint(self,kind,operation,*args):
        if self.total>=self.limit:raise ArithmeticError('finding schedule exceeded its proved operation price')
        self.total+=1
        return super().endpoint(kind,operation,*args)


def encoded(x):
    mantissa,exponent=x.as_mantissa_exp()
    return dict(mantissa=str(mantissa),exponent=int(exponent))


def execute(f,plan,*,deadline=float('inf'),ledger=None):
    plan.validate(f);C.poll(deadline)
    quote=next(x for x in plan.quotes if x.method=='findings')
    if 'findings' not in plan.actions or not quote.applicable:
        raise ValueError('finding route was not reserved in the shared work plan')
    try:return _execute(f,plan,quote,deadline,ledger)
    except (C.G.UnderflowResultError,C.G.OverflowResultError,C.G.InvalidOperationError,
            C.G.DivisionByZeroError,C.G.RangeError) as error:
        raise C.Refused('NUMERIC: finding arithmetic range refusal: '+type(error).__name__) from error


def _execute(f,plan,quote,deadline,ledger):
    q=plan.question;a=Arithmetic(q.precision,quote.endpoints);visits=Counter();ev=dict(f.evidence)
    if ledger is not None:ledger.update(arithmetic=a.counts,visits=visits,precision_bits=q.precision)
    fixed={};random=[];root_evidence=a.one
    for r,p0,p1 in f.priors:
        if r in ev:
            weight=(p0,p1)[ev[r]]
            if not weight:
                return dict(outcome='ZERO_EVIDENCE',answers=[],positive_mass_witness=False,
                            work=dict(endpoint_operations=a.total,arithmetic=dict(a.counts),visits=dict(visits)))
            root_evidence=a.mul(root_evidence,a.value(weight));fixed[r]=ev[r]
        elif not p0 or not p1:fixed[r]=int(not p0)
        else:random.append((r,p0,p1))
    rid={r:i for i,(r,_,_) in enumerate(random)};R=len(random);M=len(f.findings)
    p0=[a.value(x) for _,x,_ in random];p1=[a.value(x) for _,_,x in random]
    coeff=[];leaks=[]
    for (_,leak),chain in zip(f.findings,f.chains):
        C.poll(deadline);row=[a.one]*R;value=a.value(leak)
        for _,r,theta in chain:
            visits['source_steps']+=1
            if theta==1:continue
            t=a.value(theta)
            if r in fixed:
                if fixed[r]:value=a.mul(value,t)
            else:row[rid[r]]=a.mul(row[rid[r]],t)
        coeff.append(row);leaks.append(value)
    root_targets=tuple(r for r in q.root_queries if r in rid)
    roots={r:[a.zero,a.zero] for r in root_targets}
    gates={g:[a.zero,a.zero] for _,_,gs in q.prefixes for g in gs}
    correction={j:[a.zero,a.zero] for j,_,_ in q.prefixes}
    prefix=[(j,tuple((g,r,th,a.value(th)) for g,r,th in f.chains[j][:length]),frozenset(gs))
            for j,length,gs in q.prefixes]
    totals=[a.zero,a.zero]

    def leaf(mask,theta,leak,parity):
        C.poll(deadline);visits['subsets']+=1
        b=[a.mul(y,t) for y,t in zip(p1,theta)]
        factors=[a.add(x,y) for x,y in zip(p0,b)];product=a.one
        for x in factors:product=a.mul(product,x);visits['factor_visits']+=1
        term=a.mul(leak,product);totals[parity]=a.add(totals[parity],term)
        for root in root_targets:
            i=rid[root];value=a.mul(term,a.div(b[i],factors[i]))
            roots[root][parity]=a.add(roots[root][parity],value);visits['root_updates']+=1
        for j,chain,wanted in prefix:
            if mask&(1<<j):
                correction[j][1-parity]=a.add(correction[j][1-parity],term)
                visits['correction_updates']+=1;continue
            working=list(factors);partial={};current=product;constant=a.one
            for g,root,th,t in chain:
                C.poll(deadline);visits['prefix_steps']+=1
                if th!=1:
                    if root in fixed:
                        if fixed[root]:constant=a.mul(constant,t)
                    else:
                        i=rid[root];partial[i]=a.mul(partial.get(i,a.one),t)
                        new=a.add(p0[i],a.mul(b[i],partial[i]))
                        current=a.mul(a.div(current,working[i]),new);working[i]=new
                if g in wanted:
                    value=a.mul(leak,a.mul(constant,current))
                    gates[g][parity]=a.add(gates[g][parity],value);visits['gate_updates']+=1

    # Depth-first streaming retains at most M+1 vectors, not 2^M vectors.
    def walk(j,mask,theta,leak,parity):
        C.poll(deadline)
        if j==M:leaf(mask,theta,leak,parity);return
        walk(j+1,mask,theta,leak,parity)
        changed=[a.mul(x,y) for x,y in zip(theta,coeff[j])]
        visits['theta_updates']+=R
        walk(j+1,mask|(1<<j),changed,a.mul(leak,leaks[j]),1-parity)

    try:
        walk(0,0,[a.one]*R,a.one,0)
    finally:
        # Break the recursive closure's self-reference before a fallback can
        # launch. Its coefficient/workspace lifetime must not depend on GC.
        walk=None
    Z=a.sub(*totals);numerators={}
    for root,pair in roots.items():numerators[root]=(1,a.sub(*pair))
    for j,_,targets in q.prefixes:
        corr=a.sub(*correction[j],nonnegative=False)
        for g in targets:
            value=a.sub(a.sub(*gates[g],nonnegative=False),corr)
            numerators[g]=(0,value)
    for root in q.root_queries:
        if root in fixed:numerators[root]=(fixed[root],Z)
    answers=[];unresolved=[];eps=F(plan.epsilon)
    grid=max(40,(eps.denominator//eps.numerator).bit_length()+2);scale=1<<grid
    if Z[0]>0:
        for var,state in q.coordinates:
            C.poll(deadline)
            if var in ev:lo=hi=F(int(state==ev[var]))
            elif var in fixed:lo=hi=F(int(state==fixed[var]))
            else:
                native,numerator=numerators[var];box=a.div(numerator,Z)
                lo=F(int(a.endpoint('round_to_integer',a.d.floor,a.endpoint('multiply',a.d.mul,box[0],scale))),scale)
                hi=F(int(a.endpoint('round_to_integer',a.u.ceil,a.endpoint('multiply',a.u.mul,box[1],scale))),scale)
                lo,hi=max(F(0),lo),min(F(1),hi)
                if lo>hi:raise ArithmeticError('finding probability interval is empty')
                if state!=native:lo,hi=1-hi,1-lo
            if (hi-lo)/2<=eps:
                answers.append(dict(variable=var,state=state,lo=str(lo),hi=str(hi),point=str((lo+hi)/2),
                                    guarantee='EXACT' if lo==hi else 'DETERMINISTIC'))
            else:unresolved.append((var,state))
    else:unresolved=list(q.coordinates)
    original=a.mul(Z,root_evidence);C.poll(deadline)
    return dict(outcome='COMPLETE' if Z[0]>0 and not unresolved else 'ZERO_EVIDENCE' if Z[1]==0 else 'PARTIAL' if answers else 'UNCERTIFIED',
                answers=answers,unresolved=unresolved,positive_mass_witness=Z[0]>0,
                normalizer=[encoded(x) for x in original],fingerprint=plan.fingerprint,
                work=dict(endpoint_operations=a.total,arithmetic=dict(a.counts),visits=dict(visits),precision_bits=q.precision,
                          declared_endpoint_bound=quote.endpoints,projected_workspace_bytes=quote.workspace_bytes))
