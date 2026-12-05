"""Outcome-independent controlled variants; never represented as untouched data."""
from copy import deepcopy
from fractions import Fraction as F
import argparse
import json
from pathlib import Path
from benchmarks.external.promedas28 import digest,save
from pgm.model.uai import read_uai
from pgm.algorithms.block import signed_evidence as S


def write(path,model):
    fs=model['factors'];n=len(model['cards'])
    lines=['BAYES',str(n),' '.join(map(str,model['cards'])),str(len(fs))]
    lines += [str(len(f['scope']))+' '+' '.join(map(str,f['scope'])) for f in fs]
    for f in fs:lines += [str(len(f['values'])),' '.join(map(str,f['values']))]
    path.write_text('\n'.join(lines)+'\n')
    ev=model['evidence'];Path(str(path)+'.evid').write_text(str(len(ev))+' '+' '.join(f'{v} {a}' for v,a in sorted(ev.items()))+'\n')
    return read_uai(path)


def prefix(model,plan,count):
    wanted=set(plan.roots)|set(plan.findings[:count])
    for chain in plan.chains[:count]:wanted.update(g for g,_,_ in chain if g is not None)
    mapping={v:i for i,v in enumerate(sorted(wanted))}
    return dict(cards=[2]*len(wanted),factors=[dict(scope=tuple(mapping[v] for v in f['scope']),values=f['values'])
        for f in model['factors'] if f['scope'][0] in wanted],
        evidence={mapping[v]:a for v,a in model['evidence'].items() if v in wanted})


def coupling(model,power):
    out=deepcopy(model)
    for f in out['factors']:
        if len(f['scope'])==3:
            tp=f['values'][1]**power;th=f['values'][2]**power
            zero=[F(1),tp,th,tp*th];f['values']=zero+[1-x for x in zero]
        elif len(f['scope'])==2:
            a,b=f['values'][:2];new=a*(b/a)**power
            f['values']=[a,new,1-a,1-new]
    return out


def derive(inventory,out):
    inv=json.loads(inventory.read_text());out.mkdir(parents=True,exist_ok=False)
    tasks=[];provenance=[]
    def task(path,model,binding,label,panel,x,queries,extra=None):
        d=dict(name=label,model_name=path.stem,model=str(path.resolve()),**binding,
            panel=panel,x=x,total_variables=sum(v not in model['evidence'] for v in range(len(model['cards']))),
            queries=queries,epsilon='1/200',delta='1/1000000',mode='auto')
        d.update(extra or {});tasks.append(d)
    source=sorted(inv['models'],key=lambda r:(-r['findings'],digest(r['model_sha256'])))[0]
    m,b=read_uai(source['model']);p=S.recognize(m,None,b,float('inf'))
    for k in range(1,len(p.findings)+1):
        d=prefix(m,p,k);path=out/(source['name']+f'--findings{k}.uai');d,binding=write(path,d)
        sub=S.recognize(d,None,binding,float('inf'))
        q0=next(r for r in sub.roots if r not in d['evidence'])
        for scope,queries in [('root',[(q0,s) for s in (0,1)]),
                              ('all',[(v,s) for v in range(len(d['cards'])) if v not in d['evidence'] for s in (0,1)])]:
            task(path,d,binding,path.stem+'--'+scope,'findings',k,queries,
                 dict(scope=scope,parent=source['name'],findings=k,roots=len(sub.roots)))
        provenance.append(dict(path=str(path.resolve()),parent=source['model_sha256'],kind='finding-chain prefix',count=k))
    chosen=sorted([r for r in inv['models'] if r['findings']<=8],key=lambda r:digest(['work28-controls',r['model_sha256']]))[:4]
    for source in chosen:
        m,b=read_uai(source['model'])
        for power in (1,2,4):
            d=coupling(m,power);path=out/(source['name']+f'--coupling{power}.uai');d,binding=write(path,d)
            for scope,vs in [('single',source['query_order'][:1]),('all',source['query_order'])]:
                task(path,d,binding,path.stem+'--'+scope,'coupling',power,[(v,s) for v in vs for s in (0,1)],
                    dict(scope=scope,parent=source['name'],findings=source['findings']))
            provenance.append(dict(path=str(path.resolve()),parent=source['model_sha256'],kind='inhibition powers',power=power))
        for eps in ('1/20','1/200','1/2000'):
            for delta in ('1/1000','1/1000000','1/1000000000'):
                task(Path(source['model']),m,b,source['name']+f'--eps{eps.split("/")[1]}--delta{delta.split("/")[1]}',
                     'contract',float(F(eps)),[(source['query_order'][0],s) for s in (0,1)],
                     dict(epsilon=eps,delta=delta,parent=source['name'],findings=source['findings']))
        task(Path(source['model']),m,b,source['name']+'--exact','contract',0,[(source['query_order'][0],s) for s in (0,1)],
             dict(mode='exact',parent=source['name'],findings=source['findings']))
    save(out/'INVENTORY.json',dict(schema='pgm.promedas-work-derived/1',baseline=inv['baseline'],tasks=tasks,
        provenance=provenance,selection=dict(finding_source=p.binding,contrast_models=[x['name'] for x in chosen]),
        note='Controlled variants of exposed archived fragments; not original full-network evidence reversal or blind transfer'))
    print(json.dumps(dict(tasks=len(tasks),contrast=[x['name'] for x in chosen])))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('inventory',type=Path);p.add_argument('out',type=Path);a=p.parse_args();derive(a.inventory,a.out)
