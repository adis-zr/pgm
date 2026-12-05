"""Frozen mechanism controls and independent exact signed references."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from copy import deepcopy
from benchmarks.work.derive_panel import write
from pgm.model.uai import read_uai
from pgm.algorithms.block import signed_evidence as S
from research.promedas30.campaign import save,sha


def model(R,last=False):
    ps=[F(1,16)]+[F(1,4*R)]*(R-1)
    fs=[dict(scope=(r,),values=[1-p,p]) for r,p in enumerate(ps)];ev={};n=R
    order=list(range(1,R))+[0] if last else list(range(R))
    for j in range(R):
        th={0:F(1,16*R)}
        th.update({r:F(1+(int(sha256(f'promedas30:{j}:{r}'.encode()).hexdigest(),16)%3),4) for r in range(1,R)})
        prev=order[0]
        for pos,r in enumerate(order[1:],1):
            tp=th[order[0]] if pos==1 else F(0);z=[F(1),tp,th[r],tp*th[r]]
            fs.append(dict(scope=(n,r,prev),values=z+[1-x for x in z]));prev=n;n+=1
        fs.append(dict(scope=(n,prev),values=[F(3,4),F(0),F(1,4),F(1)]));ev[n]=1;n+=1
    return dict(cards=[2]*n,factors=fs,evidence=ev)


def relabel(m):
    n=len(m['cards']);out=deepcopy(m)
    out['cards']=[m['cards'][(v-1)%n] for v in range(n)]
    for f in out['factors']:f['scope']=tuple((v+1)%n for v in f['scope'])
    out['evidence']={(v+1)%n:a for v,a in m['evidence'].items()}
    return out


def prepare(previous,out):
    original=json.loads(Path(previous).read_text());out=Path(out);out.mkdir(exist_ok=False,parents=True)
    tasks=[];refs={}
    def add(name,m,queries_by_scope,ref,parent=None):
        path=out/(name+'.uai');m,b=write(path,m)
        rp=out/(name+'.reference.json');ref['binding']=b;save(rp,ref);refs[name]=dict(path=str(rp.resolve()),sha256=sha(rp))
        for scope,qs in queries_by_scope:
            tasks.append(dict(name=name+'--'+scope,model_name=name,model=str(path.resolve()),panel='FM32 mechanism control',scope=scope,x=len(qs)//2,total_variables=sum(v not in m['evidence'] for v in range(len(m['cards']))),queries=qs,epsilon='1/200',delta='0',mode='auto',parent=parent,**b))
    for R in (6,8):
        for last in (False,True):
            m=model(R,last);name=f'generality-R{R}-'+('last' if last else 'first')
            qs=[(v,s) for v in range(len(m['cards'])) if v not in m['evidence'] for s in (0,1)]
            p=S.recognize(m,qs,{},float('inf'));mass=S.execute(p,float('inf'),1<<30)
            rows=S.dyadic_rows(mass,qs,exact=True)
            ref=dict(outcome='COMPLETE',reference='unchanged exact signed original-model computation',answers=[dict(variable=v,state=s,**{k:str(x) if k!='guarantee' else x for k,x in rows[i].items()}) for i,(v,s) in enumerate(qs)])
            add(name,m,[('single',[(0,0),(0,1)]),('all',qs)],ref)
    for R in (32,64):
        oldname=f'dense-causes{R}-prior16';ts=[t for t in original['tasks'] if t['model_name']==oldname]
        m=read_uai(ts[0]['model'])[0];n=len(m['cards']);rp=original['references'][oldname]
        ref=json.loads(Path(rp['path']).read_text());ref['reference']='inverse-mapped frozen Round30 reference; fixed cyclic relabeling'
        for r in ref['answers']:r['variable']=(r['variable']+1)%n
        add(oldname+'-relabel',relabel(m),[(t['scope'],[((v+1)%n,s) for v,s in t['queries']]) for t in ts],ref,oldname)
    save(out/'FREEZE.json',dict(tasks=tasks,references=refs,original_freeze_sha256=sha(previous),generation='research.promedas32.controls.prepare'))
    return out/'FREEZE.json'
