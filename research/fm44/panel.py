"""Development fixtures and the post-freeze panel. Run from repo root."""
from pathlib import Path
import hashlib, itertools, json, random, sys, shutil
from fractions import Fraction as F
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from research.campaigns.hp import dense_gen as d, hp_gen as u

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rng(tag):return random.Random(int(hashlib.sha256(('FM44|'+tag).encode()).hexdigest(),16))
def mk(k,e,unary,pair):
    return dict(cards=k,evidence=e,factors=[dict(scope=(i,),values=v) for i,v in enumerate(unary)]+
                [dict(scope=s,values=v) for s,v in pair])

def matching(tag,n,k=3,base=128):
    # Strong noisy permutations plus generic weak asymmetric rational interactions.
    r=rng(tag); v=list(range(n));r.shuffle(v);match={tuple(sorted(q)) for q in zip(v[::2],v[1::2])}
    unary=[[r.randrange(7,14) for _ in range(k)] for _ in v]
    pairs=[]
    for i,j in itertools.combinations(range(n),2):
        if (i,j) in match:
            p=list(range(k));r.shuffle(p)
            w=[r.randint(26,45) if p[a]==b else r.randint(1,2) for a in range(k) for b in range(k)]
        else:w=[r.randint(-6,6)+base for _ in range(k*k)]
        pairs.append(((i,j),w))
    return mk([k]*n,{0:1},unary,pairs)

def bgraph(tag,m,odd=False,other=None,soft=False):
    r=rng(tag);n=m+(other or m)
    unary=[[r.randint(1,4),r.randint(1,4)] for _ in range(n)]
    pairs=[]
    for i,j in itertools.product(range(m),range(m,n)):
        if soft:
            w=[r.randint(61,67)for _ in range(4)]
        else:
            if i!=(j-m)%m and (i+1)%m!=(j-m)%m and r.randrange(4)==0:continue
            w=[8,1,1,8] if r.randrange(2) else [1,8,8,1]
        pairs.append(((i,j),w))
    if odd:pairs.append(((1,0),[3,1,2,8]))
    return mk([2]*n,{},unary,pairs)

def models(part,folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    cases={}
    def add(name,fam,model=None,p=None,origin='custom',truth=None):
        if p is None:
            p=folder/(name+'.uai');u.write(str(p),model)
        p=Path(p);ev=Path(str(p)+'.evid')
        toks=p.read_bytes().split();n=int(toks[1]);cards=list(map(int,toks[2:2+n]));e=list(map(int,ev.read_bytes().split()))
        free=[i for i in range(n)if i not in e[1::2]]
        cases[name]=dict(name=name,family=fam,part=part,origin=origin,path=str(p),
                         n=n,cards=cards,evidence=e,free=free,truth=truth,
                         model_sha256=sha(p),evidence_sha256=sha(ev))
    def dense(name,tag,n,k,top,s=F(1,2)):
        add(name,'DGP',d.build(tag,n,k,top,s)[0],origin=tag,truth='small' if n<=8 else None)
    if part=='exposed':
        for name,n,k,t,s in [('C6',6,4,'clique',F(1,2)),('C64bin',64,2,'clique',F(1,2)),
            ('C32',32,4,'clique',F(1,2)),('C64',64,4,'clique',F(1,2)),('E64',64,4,'er50',F(1,2)),
            ('E96',96,4,'er50',F(1,2)),('C128',128,4,'clique',F(1,2)),('Hot64',64,4,'clique',F(2))]:
            dense(name,d.TAG_EVAL,n,k,t,s)
        for name in ['B20','B22','B24','O24']:
            add(name,'FM41',p='documentation/difficulty41/fixtures/'+name+'-P3-K8.uai',origin='FM41',truth='gmp')
        for name,tid in [('DBN_11','dfb03dd1'),('Grids_11','2982039b'),('Grids_14','161f6bc2'),('CSP_11','bf78ad2c'),('Segmentation_11','57720cff')]:
            paths=list(Path('benchmarks/external/inputs/exposed').glob(tid+'*/model.uai'))
            assert len(paths)==1
            add(name,'UAI',p=paths[0],origin='UAI2022 MAR tuning',truth='cover' if name=='DBN_11' else None)
        add('Pair10','matching',matching('dev10',10),truth='small')
        add('Pair60','matching',matching('dev60',60))
        add('Pair60m','matching',matching('dev60',60,base=256))
        add('Hub','rectangular',bgraph('devhub',8,other=48,soft=True),truth='small')
    elif part=='fresh':
        tag='FM44-SEALED-B-20261210/'
        for n,top in [(64,'er50'),(64,'clique'),(96,'er50'),(128,'clique')]:
            dense('F'+top[0].upper()+str(n),tag,n,4,top)
        dense('Fboundary',tag,64,4,'clique',F(11,20))
        dense('Fstrong',tag,64,4,'er50',F(2))
        for m,odd in [(24,False),(26,False),(26,True),(28,False),(30,False)]:
            name='F'+('O' if odd else 'B')+str(m)
            add(name,'signed',bgraph(tag+name,m,odd),truth='wide' if m<=28 else None)
        add('FT10','matching',matching(tag+'a',10),truth='small')
        add('FT60','matching',matching(tag+'b',60))
        add('FT90','matching',matching(tag+'c',90))
        add('FT60m','matching',matching(tag+'b',60,base=256))
        add('FT90m','matching',matching(tag+'c',90,base=256))
        add('FHub','rectangular',bgraph(tag+'h',9,other=55,soft=True),truth='small')
    else:raise ValueError('part')
    (folder/(part+'.json')).write_text(json.dumps(cases,indent=2)+'\n')
    return cases
if __name__=='__main__':models(sys.argv[1],sys.argv[2])
