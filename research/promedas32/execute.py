"""Consume a completely priced path; keep checked rows across later refusals."""
from collections import Counter
from fractions import Fraction as F

from research.promedas30 import rare_causes as C
from research.promedas31 import findings
from . import three


def execute(f,plan,*,deadline=float('inf'),on_commit=None):
    plan.validate(f);q=plan.question;quotes={x.method:x for x in plan.quotes}
    requested=frozenset(q.coordinates)
    attempts=[];kept={};positive=False;spent=Counter();phase='planned';last='NO_ADMITTED_PATH'
    def result(outcome):
        return dict(outcome=outcome,answers=[kept[x] for x in q.coordinates if x in kept],
            positive_mass_witness=positive,attempts=list(attempts),phase=phase,
            fingerprint=plan.fingerprint,question_fingerprint=q.fingerprint,
            work=dict(endpoint_operations=sum(spent.values()),arithmetic=dict(spent),
                endpoint_operation_bound=q.endpoint_operation_bound,
                reserved_endpoints=sum(quotes[x].endpoints for x in plan.actions),
                size=q.size,precision_bits=q.precision),
            queries=[list(x) for x in q.coordinates],epsilon=plan.epsilon,delta='0')
    for method in plan.actions:
        phase='before '+method
        if on_commit:on_commit(result('PARTIAL' if kept else 'IN_PROGRESS'))
        ledger={};d=None;reason=None
        try:
            C.poll(deadline);phase='executing '+method
            if method=='three':d=three.execute(f,plan,deadline=deadline,ledger=ledger)
            elif method=='findings':d=findings.execute(f,plan,deadline=deadline,ledger=ledger)
            elif method=='rare':d=C.execute(f,q,epsilon=F(plan.epsilon),deadline=deadline,
                                           memory_bytes=plan.memory_bytes,ledger=ledger)
            else:raise ValueError('unrecognized reserved method')
        except C.Refused as error:reason=str(error)
        arithmetic=(d or {}).get('work',{}).get('arithmetic',ledger.get('arithmetic',{}))
        actual=sum(arithmetic.values());spent.update(arithmetic)
        if actual>quotes[method].endpoints or sum(spent.values())>q.endpoint_operation_bound:
            raise ArithmeticError('completed/failed path exceeded its reserved operation price')
        last=d['outcome'] if d else reason.split(':')[0]
        attempts.append(dict(method=method,outcome=last,reason=reason,endpoint_operations=actual,
            declared_endpoints=quotes[method].endpoints,arithmetic=dict(arithmetic),
            visits=(d or {}).get('work',{}).get('visits',dict(ledger.get('visits',{}))),
            published=len((d or {}).get('answers',[])),positive_mass_witness=bool((d or {}).get('positive_mass_witness'))))
        if d:
            if d['outcome']=='ZERO_EVIDENCE':
                if positive or kept or d['positive_mass_witness'] or d['answers']:
                    raise ArithmeticError('zero evidence conflicts with a checked witness or publication')
                phase='finished';return result('ZERO_EVIDENCE')
            positive=positive or d['positive_mass_witness']
            for row in d['answers']:
                coordinate=row['variable'],row['state']
                if coordinate not in requested:raise ArithmeticError('foreign publication')
                lo,hi,point=map(F,(row['lo'],row['hi'],row['point']))
                if (not d['positive_mass_witness'] or not 0<=lo<=point<=hi<=1
                    or max(point-lo,hi-point)>F(plan.epsilon)
                    or row['guarantee']=='EXACT' and lo!=hi
                    or row['guarantee'] not in ('EXACT','DETERMINISTIC')):
                    raise ArithmeticError('unchecked deterministic publication')
                if coordinate not in kept:kept[coordinate]=dict(row,method=method)
        phase='after '+method
        done=positive and len(kept)==len(q.coordinates)
        if on_commit:on_commit(result('COMPLETE' if done else 'PARTIAL' if kept else last))
        if done:phase='finished';return result('COMPLETE')
        if last=='DEADLINE':break
    phase='finished'
    return result('PARTIAL' if kept else last)
