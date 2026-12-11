"""Predeclared supplemental stress test. No change to the R1 engine or main endpoints.

After seeing R1, check whether the apparent gain at higher scales survives holding
the unaries, edges, random interactions and request seed fixed along each curve.
Use 3 previously unseen base draws each of clique and ER50, 64 sites of 4 states.
All four arms, full marginals, five scales, same R1 owner and thresholds.
Report completions within each scale and by base draw. Do not pool with R1.
"""
import sys,math,random,json,hashlib
from pathlib import Path
from research.fm45 import campaign45 as c
from research.campaigns.hp import dense_gen as d
def prepare(root):
    for f in ['raw','logs','gram','refs','inputs']:(root/f).mkdir(parents=True)
    models={}
    for typ,top in [('C','clique'),('E','er50')]:
        for rep in range(1,4):
            prefix=f'L{typ}{rep}'
            tag='FM45-LADDER-R2-20261210/'+prefix+'/'
            rng=random.Random(int(hashlib.sha256(tag.encode()).hexdigest(),16))
            edges=d.graph(rng,top,64)[0]
            unary=[[d.round_pos(math.exp(float(d.UNARY_SCALE*d.raw(rng)))) for j in range(4)] for i in range(64)]
            centered=[d.double_center([[d.raw(rng) for _ in range(4)]for _ in range(4)]) for e in edges]
            for s in [50,60,70,75,80]:
                beta=(s/100)/math.sqrt(len(edges)/32)
                tables=[[d.round_pos(math.exp(beta*float(x)))for row in A for x in row]for A in centered]
                model=c.panel.mk([4]*64,{},unary,list(zip(edges,tables)))
                key=prefix+'s'+str(s)
                path=root/'inputs'/(key+'.uai');c.panel.u.write(str(path),model)
                models[key]=dict(part='ladder',origin=tag,name=key,path=str(path),n=64,
                    family='matched'+typ,truth=None,scale=s,cards=[4]*64,evidence=[0],
                    free=list(range(64)),edges=len(edges),beta=beta,model_sha256=c.hashfile(path),
                    evidence_sha256=c.hashfile(str(path)+'.evid'))
    work=[]
    for row in c.schedule({},models):
        if row['arm'] in ['fm45','fm44','auto','response']:
            seed=int(hashlib.sha256((row['model'][:3]+'-SAMPLE-R2').encode()).hexdigest()[:12],16)%2147483646+1
            work.append(row|dict(part='ladder',seed=seed))
    assert len(work)==120 and len(set(x['id'] for x in work))==120
    random.Random(445366).shuffle(work)
    (root/'inputs'/'ladder.json').write_text(json.dumps(models,indent=1)+'\n')
    (root/'schedule.json').write_text(json.dumps(work,indent=1)+'\n')
    print(len(work),c.hashfile(root/'schedule.json'))
if __name__=='__main__':prepare(Path(sys.argv[1]))

