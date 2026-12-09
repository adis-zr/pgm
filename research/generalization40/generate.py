"""Byte-only preparation. No numerical inference, reference or planner imports."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
from pathlib import Path as P
import json, shutil

repo = P(__file__).resolve().parents[2]
doc = repo/'documentation/generalization40'
root = repo.parent/'evidence'
original = repo.parent/'prior/fm39'
fixtures = doc/'fixtures'
inputs = root/'inputs'
history = root/'history'
def load(f): return json.loads(f.read_bytes())
def sha(f): return sha256(f.read_bytes()).hexdigest()
def save(f,x): f.write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
def packed(x): return json.dumps(x,separators=(',',':')).encode()
def H(tag,*args): return sha256(packed(['PGM-FM40-v1',4001,tag,*args])).digest()
def old():
    audit=[]
    for manifest,folder,archive_digest in [
        (repo.parent/'accepted/PGM_FM39Q_MANIFEST.json',repo.parent/'old','438757e8da25c8b8e7943d0def7ee17d81f37d95912153fcdcaa024a0cc30841'),
        (repo.parent/'old/fm39q/original/PGM_FM39_MANIFEST.json',repo.parent/'prior',None)]:
        if archive_digest: assert sha(manifest)=='a6c481cdb0d82eb48000a847c5f3eadffb0664a1a016763b92ebd3f9eeb6fe29'
        a=load(manifest)
        assert sha(manifest.parent/a['archive']['name'])==a['archive']['sha256']==(archive_digest or a['archive']['sha256'])
        members=a['members']
        assert len({r['path'] for r in members})==len(members)==a['member_count']
        for r in members:
            f=folder/r['path']
            assert f.stat().st_size==r['bytes'] and sha(f)==r['sha256'],f
        audit.append(dict(manifest=sha(manifest),archive=a['archive'],verified_files=len(members)))
    save(root/'provenance/accepted.json',audit)
    out=[]
    for i,rid in enumerate(['A032-FOCUSED','A128-ALL','B064-FOCUSED','C096-FOCUSED','G8x8-K8-CUT-ALL','G8x8-K8-CUT-FOCUSED']):
        grid=i>=4
        orig='R1-'+rid+'-candidate' if grid else rid
        run=original/'runs'/orig
        j=load(run/'job.json')
        assert j['installation']=='candidate' and j['request_id']==rid
        source=original/('documentation/transfer38/fixtures' if grid else 'controls')
        for key in [j['model'],j['model']+'.evid',j['query']]:
            shutil.copyfile(source/key,inputs/key)
        assert sha(inputs/j['model'])==j['binding']['model_sha256'] and sha(inputs/(j['model']+'.evid'))==j['binding']['evidence_sha256']
        assert sha(inputs/j['query'])==j['query_sha256']
        ref=original/'references'/('REF-'+j['case'])/'result.json' if grid else original/'history'/(rid+'.reference.json')
        assert sha(ref)==load(run/'validation.json')['reference_sha256']
        assert sha(run/'result.json')==load(run/'terminal.json')['result_sha256']
        for f,suffix in [(ref,'reference'),(run/'result.json','accepted'),(run/'validation.json','validation'),(run/'work.json','work'),(run/'job.json','job')]:
            shutil.copyfile(f,history/(rid+'.'+suffix+'.json'))
        for k in ['historical','first','primary_index','target','installation']:j.pop(k,None)
        j.update(arm='anchor',family='grid' if grid else 'promedas',id=rid,accepted_id=orig,repetition=1)
        out.append(j)
    return out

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

def main():
    anchors=old()
    fixtures.mkdir(exist_ok=True)
    jobs=[];refs=[];idx=0
    for odd in (False,True):
        for m in ([12,16] if odd else [8,12,16]):
            for p in ([3] if odd else [1,3]):
                for k in (2,8):
                    model,requests=make(m,p,k,odd,fixtures)
                    refs.append(dict(model,id='REF-'+model['case'],arm='reference',inner=118,outer=122,
                                     crosscheck=not refs))
                    for j in requests:
                        idx+=1
                        strong=not odd and k==8
                        sentinel=strong and m==16 and j['scope']=='FOCUSED'
                        arms=['auto']
                        if strong:arms+=['stream','support'][::1 if idx%2 else -1]
                        if sentinel:arms=['auto','stream','support'][::1 if p==1 else -1]
                        for rep in range(1,4 if sentinel else 2):
                            for pos,a in enumerate(arms):
                                row=dict(j,id=f"R{rep}-{j['request_id']}-{a}",arm=('primary' if rep==1 else 'repeat') if a=='auto' else 'forced',
                                         repetition=rep,primary_index=idx,sentinel=sentinel,position=pos+1)
                                if a!='auto':row['force']=a
                                jobs.append(row)
                            arms=arms[1:]+arms[:1]
    tests=[dict(arm='test',id='TEST-reference',inner=118,outer=122),dict(arm='test',id='TEST-cleanup',inner=118,outer=122)]
    for odd,scope,a in [(False,0,'auto'),(False,1,'stream'),(False,1,'support'),(True,1,'auto')]:
        _,requests=make(4,3,8,odd,fixtures)
        j=dict(requests[scope],id='TEST-'+('odd' if odd else a),arm='test',outer=122,repetition=1,internal_limit=118)
        if a!='auto': j['force']=a
        tests.append(j)
    ev=anchors+refs+jobs
    assert len(ev)==len({j['id'] for j in ev})==90 and sum(x['outer'] for x in ev)==3980
    assert Counter(x['arm'] for x in ev)==dict(anchor=6,reference=16,primary=32,forced=32,repeat=4)
    ext={str(f.relative_to(root)):sha(f) for d in [history,inputs,root/'provenance'] for f in d.rglob('*') if f.is_file()}
    save(doc/'INVENTORY.json',dict(evaluation=ev,tests=tests,external=ext,cap_seconds=6000,job_cap=98,
         start_monotonic=2250,deadline_monotonic=16650,protected_seconds=3980,tests_maximum_seconds=976))
    print('fixed',len(ev),'test',len(tests),'inventory',sha(doc/'INVENTORY.json'))
if __name__=='__main__':main()
