"""Additional challenge generators. Seed strings are supplied by the panel owner."""
from fractions import Fraction as F
import random,hashlib,itertools
from research.campaigns.hp import dense_gen as d,hp_gen
from research.fm44.panel import mk,matching,bgraph

def rng(tag):
    return random.Random(int.from_bytes(hashlib.sha256(tag.encode()).digest(),'big'))

def dense(tag,n,t,s,k=4):
    return d.build(tag,n,k,t,F(s,100))[0]

def anti(tag,n,ratio=(9,10)):
    r=rng(tag)
    bits=[r.randrange(2) for i in range(n)]
    unary=[[r.randint(3,12) for _ in range(2)] for i in range(n)]
    x,y=ratio
    pairs=[((i,j),[x,y,y,x] if bits[i]==bits[j] else [y,x,x,y])
           for i,j in itertools.combinations(range(n),2)]
    return mk([2]*n,{n//3:0},unary,pairs)

def islands(tag,n,strong=12,base=256):
    # Triangles in a complete binary graph. Local signs are not all ferromagnetic.
    r=rng(tag)
    ids=list(range(n));r.shuffle(ids);pos={i:t//3 for t,i in enumerate(ids)}
    unary=[[r.randint(8,14) for _ in range(2)]for i in ids]
    edges=[]
    for i,j in itertools.combinations(range(n),2):
        if pos[i]==pos[j]:
            w=[strong,1,1,strong]
            if r.randrange(2):w=[1,strong,strong,1]
        else:w=[base+r.randint(-4,4)for _ in range(4)]
        edges.append(((i,j),w))
    return mk([2]*n,{},unary,edges)

def fringe(tag,n,s=50):
    # A dense core. Each variable gets a triangle, plus bridges with two boundary sites.
    m=dense(tag,n,'clique',s)
    r=rng(tag+'fringe')
    def add(scope,w):
        m['factors'].append(dict(scope=tuple(scope),values=w))
    def site(k):
        key=len(m['cards']);m['cards'].append(k)
        add([key],[r.randint(7,14)for _ in range(k)])
        return key
    for i in range(n):
        u=site(3);v=site(3)
        add([i,u],[12 if a%3==b else 1 for a in range(4)for b in range(3)])
        add([v,i],[7 if a==(b+1)%3 else 2 for a in range(3)for b in range(4)])
        add([u,v],[10 if a==b else 1 for a in range(3)for b in range(3)])
    for i in range(0,n,2):
        u=site(2)
        add([i,u],[15 if a%2==b else 1 for a in range(4)for b in range(2)])
        add([u,(i+1)%n],[r.randint(120,136) for _ in range(8)])
    m['evidence']={n+1:0,2*n:1}
    return m

def bipartite(tag,n,base=80):
    r=rng(tag)
    unary=[[r.randint(5,9),r.randint(5,9)]for _ in range(n)]
    edges=[((i,j),[r.randint(base-5,base+5)for _ in range(4)])
           for i in range(n//2)for j in range(n//2,n)]
    return mk([2]*n,{},unary,edges)

