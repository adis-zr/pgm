"""Rebind the original controls, verify the archived references, generate calibration inputs only."""
import sys, shutil, json, hashlib
from pathlib import Path as P
repo=P(__file__).resolve().parents[2]; top=repo.parent; sys.path.insert(0,str(repo))
from research.promedas36 import generate as old
from research.promedas36.common import read,save,sha
sys.path.insert(0,str(repo/'research/transfer38'))
from schedule import grid
from generate import job, public

doc=repo/'documentation/methodchoice39'; fixtures=doc/'calibration'; fixtures.mkdir(exist_ok=True)
archive=top/'refs/fm38'; root=top/'evidence'; hist=repo/'documentation/transfer38'
def draw(h,w,*keys):
    blob=json.dumps(['PGM-FM39-calibration-v1',3901,h,w,*keys],separators=(',',':')).encode('ascii')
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

def main():
    inv=read(hist/'INVENTORY.json')
    assert (archive/'documentation/transfer38/INVENTORY.json').read_bytes()==(hist/'INVENTORY.json').read_bytes()
    for key,val in inv['external'].items():assert sha(archive/key)==val
    assert sha(old.__file__)==inv['old_generator'] and sha(hist.parents[0]/'promedas36/INVENTORY.json')==inv['source_inventory']
    for key in ['controls','references','runs','runner']: (root/key).mkdir(exist_ok=True)
    shutil.copytree(archive/'history',root/'history',dirs_exist_ok=True)
    shutil.copy2(top/'refs/PGM_FM38_MANIFEST.json',root/'setup')
    for c in inv['cases']:
        name='REF-'+c['case'];d=archive/'runs'/name
        source=read(d/'result.json')
        assert sha(d/'result.json')==read(d/'terminal.json')['result_sha256']
        assert source['binding']==c['binding'] and source['case']==c['case'] and source['Z']>0
        assert len(source['numerators'])==c['n'] and all(len(z)==2 and sum(z)==source['Z'] and min(z)>=0 for z in source['numerators'])
        shutil.copytree(d,root/'references'/name,dirs_exist_ok=True)
    calibration=[]
    for i,(h,w,k,e,scope) in enumerate([(3,6,2,'NONE','FOCUSED'),(4,6,8,'CUT','ALL'),(6,6,2,'CUT','FOCUSED'),(6,6,8,'NONE','ALL')]):
        c=write(h,w,k,e)
        target={0,1,w,w+1} if scope=='FOCUSED' else set(range(h*w))-set(c['observed'])
        q=fixtures/(c['case']+'-'+scope+'.json')
        save(q,[[v,s] for v in sorted(target) for s in (0,1)])
        for route in (['stream','support'][::1 if not i%2 else -1]):
            j=public('primary',f'CAL{i}-{route}',c['model'],q,scope,3901,**{x:y for x,y in c.items() if x!='model'})
            calibration.append(dict(j,arm='calibration',installation='base',force=route,case_index=i))
    prim=[j for j in inv['jobs'] if j['arm']=='primary']
    controls=[j for j in inv['jobs'] if j['arm']=='preservation']
    orig={t['id']:t for t in read(repo/'documentation/promedas36/INVENTORY.json')['tasks']}
    for j in controls:
        t=orig[j['id']]; f,ev,sem,qs=old.make(t['R'],t['profile'])
        old.write_model(root/'controls'/j['model'],f,ev,sem['n'])
        save(root/'controls'/j['query'],qs[t['scope']])
        assert j['binding']==t['binding'] and j['query_sha256']==t['query_sha256'] and j['seed']==1701
        shutil.copy2(archive/'runs'/j['id']/'result.json',root/'history'/(j['id']+'.fm38.json'))
    for j in prim+controls:
        d=root/'controls' if j in controls else hist/'fixtures'
        for name,k in [(j['model'],'model_sha256'),(j['model']+'.evid','evidence_sha256'),(j['query'],'query_sha256')]:
            assert sha(d/name)==(j['query_sha256'] if k=='query_sha256' else j['binding'][k])
            assert sha(d/name)==sha((archive/'controls' if j in controls else archive/'documentation/transfer38/fixtures')/name)
        assert len(read(d/j['query']))==j['requested']
    evaluation=[]
    def pair(i,rep):
        j=prim[i]; order=['base','candidate'][::1 if (i+rep-1)%2==0 else -1]
        for side in order:
            evaluation.append(dict(j,installation=side,id=f"R{rep}-{j['id']}-{side}",request_id=j['id'],
                                   repetition=rep,first=order[0],target=i in range(8,12),primary_index=i))
    for i in range(24):pair(i,1)
    for rep in range(2,6):
        for pos in range(4):pair(8+(pos+rep-1)%4,rep)
    for j in controls:evaluation.append(dict(j,installation='candidate',request_id=j['id']))
    assert len(evaluation)==84 and sum(x['outer'] for x in evaluation)==2248
    assert len({x['id'] for x in evaluation+calibration})==92
    tests=[dict(id='FIT',arm='fit',inner=38,outer=42,installation='base'),
           dict(id='TEST-focused',arm='test',inner=118,outer=122,installation='tests',args=['tests/test_method_choice39.py']),
           dict(id='TEST-repository',arm='test',inner=590,outer=602,installation='tests',args=['tests'])]
    external={str(p.relative_to(root)):sha(p) for s in ['controls','history','references','setup/base','setup/tests'] for p in sorted((root/s).rglob('*')) if p.is_file()}
    save(doc/'INVENTORY.json',dict(fm38_inventory=sha(hist/'INVENTORY.json'),external=external,calibration=calibration,
         tests=tests,evaluation=evaluation,protected_slots=84,protected_cap_s=2248,
         limit_s=4800,limit_jobs=100,setup_started_monotonic=8850,deadline_monotonic=23250))
if __name__=='__main__':main()
