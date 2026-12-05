"""Compare immutable curves and fully priced, certifying forced alternatives."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import median

from research.promedas30.campaign import save


def analyze(a):
    a.out.mkdir(parents=True,exist_ok=False)
    current=json.loads((a.current/'WORK.json').read_text())
    prior=json.loads((a.prior/'WORK.json').read_text())
    forced=json.loads((a.forced/'WORK.json').read_text())
    if not len(current)==len(prior)==len(forced)==80:raise ValueError('schedule differs')
    choices=[];coverage={};routes=Counter();vetoes=Counter();executed=Counter()
    for new,old,force in zip(current,prior,forced):
        if not new['task']==old['task']==force['task']:raise ValueError('task mismatch')
        ident=new['id'];d=json.loads((a.current/ident/'plain/result.json').read_text())
        od=json.loads((a.prior/ident/'plain/result.json').read_text())
        fd=json.loads((a.forced/ident/'plain/result.json').read_text())
        plan=d['plan'];prices={x['method']:x for x in plan['quotes']}
        routes[' → '.join(plan['actions'])]+=1
        vetoes.update(x['method']+':'+x['reason'] for x in plan['quotes'] if not x['applicable'])
        executed[' → '.join(x['method'] for x in d['attempts'])]+=1
        for attempt in d['attempts']:
            reference=od if attempt['method']=='rare' else fd
            if attempt['endpoint_operations']!=reference['work']['endpoint_operations']:
                raise ValueError('automatic and forced arithmetic differ')
            if attempt['outcome']!=reference['outcome']:raise ValueError('automatic and forced outcome differ')
        # Verify that first-publication semantics hold in actual, not just mocked, runs.
        expect={}
        for attempt in d['attempts']:
            reference=od if attempt['method']=='rare' else fd
            for row in reference['answers']:
                coord=row['variable'],row['state']
                if coord not in expect:expect[coord]={k:v for k,v in row.items() if k!='method'}
        for row in d['answers']:
            if {k:v for k,v in row.items() if k!='method'}!=expect[row['variable'],row['state']]:
                raise ValueError('first publication changed')
        certifying={m:r['work']['endpoint_operations'] for m,r in [('rare',od),('findings',fd)]
                    if prices[m]['applicable'] and r['outcome']=='COMPLETE'}
        best=min(certifying.values()) if certifying else None
        if new['complete'] and best is None:raise ValueError('completion has no independently certifying arm')
        choices.append(dict(task=new['task'],model=new['model'],scope=new['scope'],panel=new['panel'],
            complete=new['complete'],previous_complete=old['complete'],actions=';'.join(plan['actions']),
            executed=';'.join(x['method'] for x in d['attempts']),
            rare_price=prices['rare']['endpoints'],rare_admitted=prices['rare']['applicable'],
            findings_price=prices['findings']['endpoints'],findings_admitted=prices['findings']['applicable'],
            findings_refusal=prices['findings']['reason'],
            rare_actual=od['work']['endpoint_operations'],rare_outcome=od['outcome'],
            findings_actual=fd['work']['endpoint_operations'],findings_outcome=fd['outcome'],
            actual=new['work']['endpoint_operations'],best_certifying=best,
            chooser_over_best=new['work']['endpoint_operations']/best if new['complete'] else None,
            previous_vm=old['observer']['vm_instructions'],vm=new['observer']['vm_instructions'],
            vm_ratio=new['observer']['vm_instructions']/old['observer']['vm_instructions'],
            size=new['work']['size'],precision=new['work']['precision_bits'],bound=new['work']['endpoint_operation_bound'],
            strength=new.get('strength'),roots=new.get('roots'),x=new['x']))
    for panel in ('scope','growth','hidden-difficulty'):
        for scope in ('single','all'):
            rs=[r for r in choices if r['panel']==panel and r['scope']==scope]
            if rs:coverage[panel+'/'+scope]=dict(cells=len(rs),previous=sum(r['previous_complete'] for r in rs),
                current=sum(r['complete'] for r in rs),losses=sum(r['previous_complete'] and not r['complete'] for r in rs))
    # Preserve every prior comparator row, including spent/censored work, in its own unit.
    with a.prior_csv.open() as f:curves=list(csv.DictReader(f))
    for r in curves:
        if r['engine']=='research candidate':r['engine']='Round30 rare-cause research'
    for r in current:
        curves.append(dict(engine='Round31 bounded choice',model=r['model'],scope=r['scope'],panel=r['panel'],x=r['x'],
            complete=r['complete'],numerical='CERTIFIED' if r['complete'] else r['outcome'],accounting=r['observer']['complete'],
            instructions=r['observer']['vm_instructions'],unit='Python VM',endpoint_operations=r['work']['endpoint_operations'],
            precision=r['work']['precision_bits'],size=r['work']['size'],quadratic_endpoint_bound=r['work']['endpoint_operation_bound']))
    for name,rows in [('CHOICES.csv',choices),('PROMEDAS_R31_CURVES.csv',curves)]:
        fields=list(dict.fromkeys(k for r in rows for k in r))
        with (a.out/name).open('w') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    ratios=[r['chooser_over_best'] for r in choices if r['complete']]
    kept=[r for r in choices if r['complete'] and r['previous_complete']]
    summary=dict(cells=len(current),previous_complete=sum(r['previous_complete'] for r in choices),
        complete=sum(r['complete'] for r in choices),gains=sum(r['complete'] and not r['previous_complete'] for r in choices),
        losses=sum(r['previous_complete'] and not r['complete'] for r in choices),coverage=coverage,
        planned_routes=dict(routes),executed_routes=dict(executed),price_vetoes=dict(vetoes),
        decision_kinds=dict(cost_decided=sum(len(r['actions'].split(';'))>1 for r in choices),
                            single_admitted=sum(len(r['actions'].split(';'))==1 for r in choices),
                            priced_experiments=0,default_order=0),
        forced_comparison=dict(certified_cells=len(ratios),median_ratio=median(ratios),max_ratio=max(ratios),
            worst=max((r for r in choices if r['complete']),key=lambda r:r['chooser_over_best']),
            automatic_and_forced_arithmetic_identical=True,first_publication_preserved=True),
        preservation=dict(cells=len(kept),max_vm_ratio=max(r['vm_ratio'] for r in kept),
            min_vm_ratio=min(r['vm_ratio'] for r in kept),median_vm_ratio=median(r['vm_ratio'] for r in kept)),
        max_endpoint_over_quadratic=max(r['actual']/r['bound'] for r in choices),
        unresolved=[r for r in choices if not r['complete']],rows=choices)
    save(a.out/'ANALYSIS.json',summary)
    print(json.dumps({k:v for k,v in summary.items() if k not in ('rows','unresolved')}))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for x in ('current','prior','forced','prior-csv','out'):p.add_argument('--'+x,type=Path,required=True)
    analyze(p.parse_args())
