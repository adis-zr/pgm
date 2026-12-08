"""Create only input fixtures, declared forecasts and provenance. No inference."""
import hashlib,json,sys
from pathlib import Path as P
from schedule import grid,plan,stream
here=P(__file__).resolve().parent; repo=here.parents[1]; doc=repo/'documentation/transfer38'
sys.path.insert(0,str(repo))
from research.promedas36 import generate as old
from research.promedas36.common import save,sha,read
fixtures=doc/'fixtures'; fixtures.mkdir(exist_ok=True)
root=repo.parent/'fm38'
def draw(h,w,*keys):
    blob=json.dumps(['PGM-FM38-grid-transfer-v1',3801,h,w,*keys],separators=(',',':')).encode('ascii')
    return int.from_bytes(hashlib.sha256(blob).digest(),'big')
def write(h,w,k,e):
    n=h*w;key=f'G{h}x{w}-K{k}-{e}'
    f=[((v,),([1,2],[2,1])[draw(h,w,'unary',v)%2]) for v in range(n)]
    for i,j in grid(h,w):
        f.append(((i,j),[k,1,1,k] if draw(h,w,'edge',i,j)%4 else [1,k,k,1]))
    lines=['MARKOV',str(n),' '.join(['2']*n),str(len(f))]
    lines+=[' '.join(map(str,[len(s),*s])) for s,t in f]
    for s,t in f:lines.extend([str(len(t)),' '.join(map(str,t))])
    p=fixtures/(key+'.uai');p.write_bytes(('\n'.join(lines)+'\n').encode('ascii'))
    ev={r*w+w//2:r%2 for r in range(h)} if e=='CUT' else {}
    ep=P(str(p)+'.evid');ep.write_text(' '.join(map(str,[len(ev),*(x for kv in ev.items() for x in kv)]))+'\n')
    return dict(case=key,H=h,W=w,k=k,evidence=e,n=n,edges=len(f)-n,observed=sorted(ev),
        model=p.name,binding=dict(model_sha256=sha(p),evidence_sha256=sha(ep)),source_bytes=p.stat().st_size,evidence_bytes=ep.stat().st_size)
def job(arm,key,inner,**kw):
    return dict(id=key,arm=arm,inner=inner,outer=inner+2,memory_mib=3072,**kw)
def public(arm,key,model,query,scope,seed,**kw):
    return job(arm,key,20 if arm=='primary' else 120,model=model,query=query.name,scope=scope,seed=seed,
        epsilon='1/200',delta='0',mode='deterministic',query_sha256=sha(query),requested=len(read(query)),**kw)
def main():
    tiny=[write(h,3,k,e) for h in (2,3) for k in (2,8) for e in ('NONE','CUT')]
    cases=[];tasks=[];pred=[];controls=[]
    for idx,(h,w) in enumerate([(4,8),(8,8),(8,16)]):
        pairs=[(2,'NONE'),(8,'NONE'),(8,'CUT'),(2,'CUT')]
        if idx%2:pairs.reverse()
        for k,e in pairs:
            c=write(h,w,k,e);j=len(cases);cases.append(c)
            for scope in (['FOCUSED','ALL'] if j%2==0 else ['ALL','FOCUSED']):
                key=c['case']+'-'+scope
                obs=set(c['observed']);target={0,1,w,w+1} if scope=='FOCUSED' else set(range(h*w))-obs
                q=fixtures/(key+'.json');save(q,[[v,s] for v in sorted(target) for s in (0,1)])
                tasks.append(public('primary',key,c['model'],q,scope,3801,**{a:b for a,b in c.items() if a!='model'}))
                estimates={}
                for how in ['scan','min','fill']:
                    calc=plan(h,w,obs,target,how);calc.pop('buckets');estimates[how]=calc
                comp=stream(h,w,obs,target)
                units=sum(x['projected_units'] for x in comp)
                likely='stream' if max(x['m'] for x in comp)<63 and units<350_000_000 else 'native_exact'
                pred.append(dict(id=key,stream=comp,projected_stream_units=units,contraction=estimates,
                    expected_first=likely,expected_complete=True,order_choice='UNKNOWN',elapsed='UNKNOWN',
                    positive_query_prediction='strictly fewer recovery operations; global masses retained',
                    conditioning_prediction='CUT lowers configurations or bag volume, route may change',
                    signatures=['admission or clock exit','range or width refusal','full reverse despite partial query','missing component mass','binding or accuracy defect']))
    inv={t['id']:t for t in read(repo/'documentation/promedas36/INVENTORY.json')['tasks']}
    hist={r['task']:r for r in read(repo/'documentation/promedas36r/analysis/COMBINED.json')}
    for key in ['A032-FOCUSED','A128-ALL','B064-FOCUSED','C096-FOCUSED']:
        t=inv[key]; f,ev,sem,qs=old.make(t['R'],t['profile'])
        p=root/'controls'/(t['name']+'.uai');old.write_model(p,f,ev,sem['n'])
        q=root/'controls'/(key+'.json');save(q,qs[t['scope']])
        assert len(read(q))==t['coordinate_count'] and sha(q)==t['query_sha256']
        assert sha(p)==t['binding']['model_sha256'] and sha(str(p)+'.evid')==t['binding']['evidence_sha256']
        assert hist[key]['validated_complete'] and t['seed']==1701 and [t[x] for x in ('epsilon','delta','mode')]==['1/200','0','deterministic']
        controls.append(public('preservation',key,p.name,q,t['scope'],1701,binding=t['binding'],historical=hist[key]))
    jobs=[job('diagnostic','TINY',20,cases=tiny)]+[job('reference','REF-'+c['case'],120,**c) for c in cases]+tasks+controls
    bound={str(p.relative_to(root)):sha(p) for x in ('history','setup','native-cache','controls') for p in (root/x).rglob('*') if p.is_file()}
    save(doc/'INVENTORY.json',dict(cases=cases,tiny=tiny,jobs=jobs,external=bound,generator=sha(__file__),
        old_generator=sha(old.__file__),source_inventory=sha(repo/'documentation/promedas36/INVENTORY.json'),
        owner_limit_s=3600,slot_limit=48,protected_slots=28,protected_cap_s=1016,scheduled_caps_s=sum(t['outer'] for t in jobs)))
    save(doc/'PREDICTIONS.json',pred)
if __name__=='__main__':main()
