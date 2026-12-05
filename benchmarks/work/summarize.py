"""Summarize a completed work campaign without concealing unsuccessful cells."""
import argparse
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
from statistics import median
from benchmarks.external.promedas28 import save
from benchmarks.work.analyze import compare


def read(path):
    return json.loads(path.read_text())


def answers(folder, row):
    path=folder/row['id']/'result.json'
    if not path.exists():return {}
    return {(x.get('variable',x.get('var')),x['state']):x
            for x in read(path).get('answers',[]) if x['guarantee']!='NOT_PUBLISHED'}


def cross_routes(left,right,left_arm,right_arm):
    a={r['task']:r for r in read(left/'WORK.json') if r['arm']==left_arm}
    b={r['task']:r for r in read(right/'WORK.json') if r['arm']==right_arm}
    common=sorted(a.keys()&b.keys()); conflicts=[];coordinates=0
    for task in common:
        aa,bb=answers(left,a[task]),answers(right,b[task])
        for q in aa.keys()&bb.keys():
            coordinates+=1
            if max(F(aa[q]['lo']),F(bb[q]['lo']))>min(F(aa[q]['hi']),F(bb[q]['hi'])):
                conflicts.append([task,*q])
    return dict(tasks=len(common),compared_coordinates=coordinates,interval_conflicts=conflicts)


def summarize(root,out):
    out.mkdir(parents=True,exist_ok=True)
    labels=('baseline-unmetered','baseline-work','candidate-unmetered','candidate-work',
            'derived-unmetered','derived-work','native-work')
    runs={name:read(root/name/'SUMMARY.json') for name in labels}
    data={name:read(root/name/'WORK.json') for name in labels}
    comparisons={}
    for name,reference,candidate in [('unmetered_sources','baseline-unmetered','candidate-unmetered'),
            ('counted_sources','baseline-work','candidate-work'),
            ('observer_original','baseline-unmetered','baseline-work'),
            ('observer_derived','derived-unmetered','derived-work')]:
        comparisons[name]=compare(root/reference,root/candidate,out/(name+'.json'))
    cross={
        'original_auto_signed':cross_routes(root/'baseline-work',root/'baseline-work','AUTO','BLOCK'),
        'native_signed':cross_routes(root/'native-work',root/'baseline-work','STRUCTURAL','BLOCK'),
        'derived_auto_signed':cross_routes(root/'derived-work',root/'derived-work','AUTO','BLOCK')}
    signed=[r for r in data['baseline-work'] if r['arm']=='BLOCK']
    models=sorted({r['model'] for r in signed});growth=[];copy_checks=[]
    for model in models:
        rs=sorted((r for r in signed if r['model']==model),key=lambda r:r['x']);a,b=rs[0],rs[-1]
        if not all(r['complete'] and r['count_ledger']['accounting_complete'] for r in (a,b)):
            growth.append(dict(model=model,complete=False));continue
        growth.append(dict(model=model,complete=True,variables=b['x'],
            whole_vm_ratio=b['count_ledger']['vm_total']/a['count_ledger']['vm_total'],
            numerical_vm_ratio=b['count_ledger']['vm_numerical']/a['count_ledger']['vm_numerical'],
            per_variable_vm_ratio=b['count_ledger']['vm_total']/b['x']/a['count_ledger']['vm_total']))
    for r in signed:
        if not r['complete'] or not r['count_ledger']['accounting_complete']:continue
        actual=r['count_ledger']['numerical_list_input_items'];predicted=r['signed_root_reference_copies']
        copy_checks.append(dict(task=r['task'],actual=actual,predicted=predicted,match=actual==predicted))
    copied=dict(cells=len(copy_checks),matches=sum(x['match'] for x in copy_checks),rows=copy_checks)
    save(out/'COPY_AUDIT.json',copied)
    confirmed=[]
    baseline={r['task']:r for r in signed}
    for r in data['candidate-work']:
        if r['arm']!='BLOCK' or not r['complete']:continue
        b=baseline[r['task']]
        confirmed.append(dict(task=r['task'],schedule_match=r['executed_plan_ids']==b['executed_plan_ids'],
            numerical_vm_ratio=r['count_ledger']['vm_numerical']/b['count_ledger']['vm_numerical'],
            whole_vm_ratio=r['count_ledger']['vm_total']/b['count_ledger']['vm_total']))
    coupling=[]
    for parent in sorted({r['parent'] for r in data['derived-work'] if r['panel']=='coupling'}):
        rs=sorted((r for r in data['derived-work'] if r['parent']==parent and r['panel']=='coupling'
                   and r['scope']=='single' and r['arm']=='BLOCK'),key=lambda r:r['x'])
        coupling.append(dict(model=parent,points=[dict(power=r['x'],complete=r['complete'],
            numerical_vm=r['count_ledger']['vm_numerical'],denominator_bits=r['signed_max_denominator_bits']) for r in rs]))
    contracts=[]
    for r in data['derived-work']:
        if r['panel']=='contract' and r['arm']=='BLOCK':
            contracts.append(dict(model=r['parent'],mode=r['mode'],epsilon=r['epsilon'],delta=r['delta'],
                complete=r['complete'],numerical_vm=r['count_ledger']['vm_numerical'],backend=r['backend']))
    guarantee_counts={}
    for name in labels:
        counts=Counter()
        for r in data[name]:counts.update(x['guarantee'] for x in answers(root/name,r).values())
        guarantee_counts[name]=dict(counts)
    output=dict(runs=runs,comparisons=comparisons,cross_route_checks=cross,scope_growth=growth,
        scope_medians={k:median(r[k] for r in growth if r['complete']) for k in
            ('whole_vm_ratio','numerical_vm_ratio','per_variable_vm_ratio')},
        copy_audit=dict(cells=copied['cells'],matches=copied['matches']),signed_confirmations=confirmed,
        coupling=coupling,contracts=contracts,published_guarantees=guarantee_counts,
        production_pairs=read(root/'production-pairs/SUMMARY.json'),
        qualification=read(root/'qualification/qualification/QUALIFICATION.json'),
        libdai=read(root/'libdai/SUMMARY.json'))
    save(out/'RESULTS.json',output)
    print(json.dumps(dict(runs={k:{x:v[x] for x in ('cells','completed','valid_count_ledgers')}
                                 for k,v in runs.items()},copy_audit=output['copy_audit'],
                         production_pairs=output['production_pairs'],libdai=output['libdai'])))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('root',type=Path);parser.add_argument('out',type=Path)
    args=parser.parse_args();summarize(args.root,args.out)
