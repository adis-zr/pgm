"""Byte-only preparation. No numerical inference, reference or planner imports."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
from pathlib import Path as P
import json, shutil

repo = P(__file__).resolve().parents[2]
doc = repo/'documentation/difficulty41'
root = repo.parent/'evidence'
original = repo.parent/'old/fm40'
fixtures = doc/'fixtures'
inputs = root/'inputs'
history = root/'history'
def load(f): return json.loads(f.read_bytes())
def sha(f): return sha256(f.read_bytes()).hexdigest()
def save(f,x): f.write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
def packed(x): return json.dumps(x,separators=(',',':')).encode()
def H(tag,*args): return sha256(packed(['PGM-FM40-v1',4001,tag,*args])).digest()
def make(m,p,k,odd,folder):
    n=2*m
    case=f'{"O" if odd else "B"}{m:02d}-P{p}-K{k}'
    cross={(u,j) for j in range(m) for u in [j,(j+1)%m]}
    missing=sorted((H('edge',m,i,j),i,j) for i in range(m) for j in range(m) if (i,j) not in cross)
    count=max(2*m,(p*m*m+3)//4)
    cross.update((i,j) for _,i,j in missing[:count-2*m])
    factors=[]
    for v in range(n):
        d=H('unary',m,v)
        factors.append(((v,),[1+d[0]%3,1+d[1]%3]))
    for i,j in sorted(cross):
        b=H('pair',m,i,j)[0]&1
        factors.append(((i,j+m),[k if (x^y)==b else 1 for x in (0,1) for y in (0,1)]))
    extra=None
    if odd:
        extra=next((a,b) for a,b in combinations(range(m),2) if any((a,j) in cross and (b,j) in cross for j in range(m)))
        factors.append((extra,[k,1,1,k]))
    def line(a):return ' '.join(map(str,a))
    raw=['MARKOV',str(n),line([2]*n),str(len(factors))]
    raw += [line([len(s),*s]) for s,t in factors]
    for s,t in factors:raw.extend(['',str(len(t)),line(t)])
    f=folder/(case+'.uai')
    f.write_text('\n'.join(raw)+'\n')
    ev=folder/(case+'.uai.evid')
    ev.write_bytes(b'0\n')
    deg=Counter(v for s,t in factors[n:] for v in s)
    edges=len(factors)-n
    base=dict(case=case,n=n,m=m,k=k,p_quarters=p,cross_density=len(cross)/(m*m),density=edges*2/(n*(n-1)),
        family='odd' if odd else 'bipartite',bipartite=not odd,extra_edge=extra,components=1,edges=edges,
        degrees=[deg[v] for v in range(n)],degree_histogram=dict(Counter(deg.values())),observed=[],evidence='NONE',
        source_entries=sum(len(t) for s,t in factors),model=f.name,binding=dict(model_sha256=sha(f),evidence_sha256=sha(ev)))
    result=[]
    for scope,targets in [('ALL',range(n)),('FOCUSED',[0,m//2,m,m+m//2])]:
        rid=case+'-'+scope
        qs=[[v,s] for v in targets for s in (0,1)]
        q=folder/(rid+'.json')
        q.write_bytes(packed(qs)+b'\n')
        result.append(dict(base,request_id=rid,scope=scope,requested=len(qs),query=q.name,query_sha256=sha(q),
            seed=4001,mode='deterministic',epsilon='1/200',delta='0',memory_mib=3072,inner=20,outer=22))
    return base,result

def old():
    prior=original/'documentation/generalization40'
    inv=load(prior/'INVENTORY.json')
    assert sha(prior/'INVENTORY.json')==sha(repo/'documentation/generalization40/INVENTORY.json')
    assert all(sha(original/k)==v for k,v in inv['external'].items())
    for d in ('inputs','history'):
        shutil.copytree(original/d,root/d,dirs_exist_ok=True)
    shutil.copytree(original/'provenance',root/'provenance/fm40',dirs_exist_ok=True)
    anchors=[]
    for j in inv['evaluation']:
        if j['arm']!='anchor' and not (j.get('sentinel') and j['arm']=='primary'):continue
        rid=j['id']
        assert 'force' not in j
        run=original/'runs'/rid
        assert load(run/'job.json')==j
        assert sha(run/'result.json')==load(run/'terminal.json')['result_sha256']
        for f in ['result','validation','job','work','terminal','probe']:
            shutil.copyfile(run/(f+'.json'),history/(rid+'.fm40.'+f+'.json'))
        if j.get('sentinel'):
            for k in (j['model'],j['model']+'.evid',j['query']):
                shutil.copyfile(prior/'fixtures'/k,fixtures/k)
            ref=original/'runs'/('REF-'+j['case'])/'result.json'
            assert sha(ref)==load(run/'validation.json')['reference_sha256']
            shutil.copyfile(ref,history/(j['case']+'.reference.json'))
            j.update(series='low' if j['p_quarters']==1 else 'high',arm='anchor')
            anchors.extend(triplet(j,1))
        else:
            assert sha(history/(rid+'.reference.json'))==load(run/'validation.json')['reference_sha256']
            anchors.append(j)
    assert [x['request_id'] for x in anchors if x['arm']=='anchor']==[
        'A032-FOCUSED','A128-ALL','B064-FOCUSED','C096-FOCUSED','G8x8-K8-CUT-ALL',
        'G8x8-K8-CUT-FOCUSED','B16-P1-K8-FOCUSED','B16-P3-K8-FOCUSED']
    assert sum(j['requested'] for j in anchors if j['arm']=='anchor')==32928
    return anchors

def triplet(j,rep):
    arms={'low':['auto','stream','support'],'high':['support','stream','auto'],'odd':['auto']}[j['series']]
    s=(rep-1)%len(arms)
    out=[]
    for pos,a in enumerate(arms[s:]+arms[:s],1):
        arm='forced' if a!='auto' else ('anchor' if j.get('sentinel') else 'primary' if rep==1 else 'repeat')
        row=dict(j,id=f"R{rep}-{j['request_id']}-{a}",arm=arm,repetition=rep,position=pos)
        if a!='auto':row['force']=a
        out.append(row)
    return out

def main():
    fixtures.mkdir(exist_ok=True)
    anchors=old()
    jobs=[];refs=[];idx=0;options={}
    for m in (18,20,22,24):
        for series,p in [('low',1),('high',3),('odd',3)]:
            model,requests=make(m,p,8,series=='odd',fixtures)
            refs.append(dict(model,id='REF-'+model['case'],arm='reference',series=series,
                             inner=298,outer=302,crosscheck=False))
            for j in requests:
                idx+=1
                j.update(series=series,primary_index=idx,sentinel=False)
                jobs.extend(triplet(j,1))
                options[j['request_id']]=triplet(j,2)+triplet(j,3)
    tests=[dict(arm='test',id='TEST-'+k,inner=118,outer=122) for k in ('reference','cleanup','deadline')]
    tests[2].update(internal_limit=.60)
    for odd,scope,a in [(False,0,'auto'),(False,1,'stream'),(False,1,'support'),(True,1,'auto')]:
        _,requests=make(4,3,8,odd,fixtures)
        j=dict(requests[scope],id='TEST-'+('odd' if odd else a),arm='test',outer=122,repetition=1,internal_limit=118)
        if a!='auto':j['force']=a
        tests.append(j)
    ev=anchors+refs+jobs
    assert len(ev)==len({j['id'] for j in ev})==80 and sum(x['outer'] for x in ev)==5520
    assert Counter(x['arm'] for x in ev)==dict(anchor=8,reference=12,primary=24,forced=36)
    assert [sum(j['requested'] for j in jobs if j['arm']=='primary' and j['family']==fam)
            for fam in ('bipartite','odd')]==[736,368]
    ext={str(f.relative_to(root)):sha(f) for d in [history,inputs,root/'provenance'] for f in d.rglob('*') if f.is_file()}
    import time,datetime,math
    utc=(root/'provenance/start.utc').read_text().strip()
    t0=math.floor(time.monotonic()-time.time()+datetime.datetime.fromisoformat(utc).timestamp())-30
    save(doc/'INVENTORY.json',dict(evaluation=ev,tests=tests,external=ext,cap_seconds=7200,job_cap=102,
         contingent=options,selection='first primary engine noncompletion per series in logical order else last (24 focused), low then high then odd',
         confirmation_slots=[dict(series=s,repetition=r,position=p,outer=22) for s in ['low','high','odd'] for r in [2,3] for p in range(1,2 if s=='odd' else 4)],
         fixtures={f.name:sha(f) for f in fixtures.iterdir()},recorded_start_utc=utc,start_monotonic=t0,
         deadline_monotonic=t0+14400,protected_seconds=5828,tests_maximum_seconds=976))
    print('fixed',len(ev),'test',len(tests),'inventory',sha(doc/'INVENTORY.json'))
if __name__=='__main__':main()
