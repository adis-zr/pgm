"""One source-bound question and completely reserved deterministic action path."""
from dataclasses import asdict, dataclass, replace
from fractions import Fraction as F

from research.promedas30 import rare_causes as C
from research.promedas31 import plan as old
from math import comb


@dataclass(frozen=True)
class Quote:
    method: str
    endpoints: int | None
    workspace_bytes: int
    applicable: bool
    reason: str


def properties(f, q):
    ev=dict(f.evidence)
    random={r for r,p0,p1 in f.priors if r not in ev and p0 and p1}
    E=sum(len({r for _,r,th in chain if r in random and th!=1}) for chain in f.chains)
    return dict(R=len(random),M=len(f.findings),E=E,
                L=sum(length for _,length,_ in q.prefixes),G=sum(len(gs) for _,_,gs in q.prefixes),
                T=len(set(q.root_queries)&random),C=len(q.prefixes),q=len(q.coordinates),
                S=f.source_entries,source_steps=sum(map(len,f.chains)),observed_roots=len(set(ev)&{r for r,_,_ in f.priors}))


def quotes(f,q,memory_bytes):
    props,previous=old.quotes(f,q,memory_bytes)
    p=dict(props);R,M,E,L,G,nq=(p[k] for k in ('R','M','E','L','G','q'))
    K=sum(comb(R,k) for k in range(4) if k<=R)
    H=sum(comb(R-1,k) for k in range(3) if k<R)
    price=(64+40*R+12*M+20*K+26*H*E+6*L+6*H*L+4*G+7*nq
           +4*p['observed_roots']+4*p['source_steps'])
    mem=(1<<20)+(4096+32*((q.precision+7)//8))*(K+q.size)
    reason='WORK' if price>q.endpoint_operation_bound else 'MEMORY' if mem>memory_bytes else 'ADMITTED'
    return props,tuple(Quote(x.method,x.endpoints,x.workspace_bytes,x.applicable,x.reason) for x in previous)+(Quote('three',price,mem,reason=='ADMITTED',reason),)


def path(choices,bound,forced):
    previous=tuple(x for x in choices if x.method!='three')
    if forced in ('rare','findings'): return old.path(previous,bound,forced)
    new=next(x for x in choices if x.method=='three')
    if forced=='three': return ('three',) if new.applicable else ()
    actions=old.path(previous,bound,None)
    remaining=bound-sum(x.endpoints for x in previous if x.method in actions)
    return actions+(('three',) if new.applicable and new.endpoints<=remaining else ())


@dataclass(frozen=True)
class Plan:
    question: C.QueryPlan
    epsilon: str
    memory_bytes: int
    properties: tuple
    quotes: tuple
    actions: tuple
    forced: str | None
    fingerprint: str=''

    def identity(self):
        return (self.question.identity(),self.epsilon,self.memory_bytes,self.properties,self.quotes,self.actions,self.forced)

    def validate(self,f):
        self.question.validate(f)
        if self.fingerprint!=C.digest(self.identity()):raise ValueError('work plan fingerprint differs')
        if self.forced not in (None,'rare','findings','three'):raise ValueError('unknown forced method')
        if type(self.memory_bytes) is not int or self.memory_bytes<0 or not 0<F(self.epsilon)<1:
            raise ValueError('invalid work contract')
        props,priced=quotes(f,self.question,self.memory_bytes)
        if (self.properties!=props or self.quotes!=priced
                or self.actions!=path(priced,self.question.endpoint_operation_bound,self.forced)):
            raise ValueError('recorded complete-path price or schedule differs')

    def record(self):return asdict(self)

    @classmethod
    def from_record(cls,d):
        q=dict(d['question'])
        q['coordinates']=tuple(map(tuple,q['coordinates']));q['root_queries']=tuple(q['root_queries'])
        q['prefixes']=tuple((j,n,tuple(gs)) for j,n,gs in q['prefixes'])
        return cls(C.QueryPlan(**q),d['epsilon'],d['memory_bytes'],tuple(map(tuple,d['properties'])),
                   tuple(Quote(**x) for x in d['quotes']),tuple(d['actions']),d['forced'],d['fingerprint'])


def compile(f, queries=None, *, epsilon=F(1,200), memory_bytes=2<<30, forced=None, deadline=float('inf')):
    C.poll(deadline)
    q=C.compile_query(f,queries,deadline);props,priced=quotes(f,q,memory_bytes)
    p=Plan(q,str(F(epsilon)),memory_bytes,props,priced,path(priced,q.endpoint_operation_bound,forced),forced)
    p=replace(p,fingerprint=C.digest(p.identity()));p.validate(f);C.poll(deadline)
    return p
