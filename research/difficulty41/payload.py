"""Isolated references and tiny setup checks. Never runs the public engine."""
import json,os,signal,sys,time
from pathlib import Path as P

sys.path.insert(0,str(P(__file__).resolve().parent))
from check import load,sha,coordinates,checked_ref
from truth import solve,selftest
from generate import doc
job,inputs,out=map(P,sys.argv[1:])
j=load(job)
signal.setitimer(signal.ITIMER_REAL,298 if j['arm']=='reference' else 118)
assert 'pgm' not in sys.modules
def tests():
    import copy,hashlib,itertools
    t=selftest(inputs/'B16-P1-K8.uai',out.parents[2]/'history/B16-P1-K8.reference.json')
    for case in ('B04-P3-K8','O04-P3-K8'):
        tiny=solve(inputs/(case+'.uai'),True)
        (out.parent/(case+'.json')).write_text(json.dumps(tiny,sort_keys=True)+'\n')
    sample=next(j for j in load(doc/'INVENTORY.json')['evaluation'] if j['arm']=='reference')
    # Reject even a self-consistent result if the raw identity differs.
    mismatch=dict(sample,binding=dict(sample['binding'],model_sha256='0'*64))
    try:checked_ref(mismatch,tiny)
    except AssertionError: t['reject_misbound']=True
    else:raise AssertionError('reference accepted wrong binding')
    rejected=[]
    q=[[0,0],[0,1]]
    from fractions import Fraction as F
    vals={(0,s):(F(1,2),)*2 for s in range(2)}
    good=dict(outcome='COMPLETE',guarantee='DETERMINISTIC',positive_mass_witness=True,published=2,
        answers=[dict(variable=0,var=0,state=s,point='1/2',lo='1/2',hi='1/2',guarantee='DETERMINISTIC') for s in range(2)])
    coordinates(good,q,vals)
    for name,change in [('duplicate',dict(state=1)),('mapping',dict(var=1)),('containment',dict(lo='1/3',point='1/3',hi='1/3')),
                        ('radius',dict(lo='0')),('guarantee',dict(guarantee='PAC')),('unknown',dict(state=2))]:
        bad=copy.deepcopy(good);bad['answers'][0].update(change)
        try:coordinates(bad,q,vals)
        except AssertionError:rejected.append(name)
        else:raise AssertionError(name)
    for name,change in [('positivity',dict(positive_mass_witness=False)),('count',dict(published=1)),('omission',dict(answers=good['answers'][:1]))]:
        try:coordinates(dict(good,**change),q,vals)
        except AssertionError:rejected.append(name)
        else:raise AssertionError(name)
    partial=copy.deepcopy(good)
    partial.update(outcome='PARTIAL',published=1,guarantee='PARTIAL')
    partial['answers'][1]['guarantee']='NOT_PUBLISHED'
    assert coordinates(partial,q,vals)[0]['missing']==[(0,1)]
    assert coordinates(good,q,None)[0]['max_error_bound'] is None
    t['checker_rejections']=rejected
    # Independent raw-byte and topology reconstruction, with no solver on evaluation inputs.
    def h(*args):
        return hashlib.sha256(json.dumps(['PGM-FM40-v1',4001,*args]).replace(', ',',').encode('utf8')).digest()
    graph={}
    for x in load(doc/'INVENTORY.json')['evaluation']:
        if x['arm']!='primary':continue
        m=x['m'];k=x['k'];p=x['p_quarters'];path=inputs/x['model']
        assert sha(path)==x['binding']['model_sha256'] and sha(inputs/(x['model']+'.evid'))==x['binding']['evidence_sha256']
        assert sha(inputs/x['query'])==x['query_sha256'] and (inputs/(x['model']+'.evid')).read_bytes()==b'0\n'
        target=range(2*m) if x['scope']=='ALL' else [0,m//2,m,m+m//2]
        assert load(inputs/x['query'])==[[v,a] for v in target for a in [0,1]]
        lines=[l for l in path.read_text().splitlines() if l]
        assert lines[:4]==['MARKOV',str(2*m),' '.join(['2']*(2*m)),str(2*m+x['edges'])]
        nf=int(lines[3]);assert len(lines)==4+3*nf
        observed={}
        for i in range(nf):
            n,*axes=map(int,lines[4+i].split())
            values=list(map(int,lines[5+nf+2*i].split()))
            assert n==len(axes) and len(values)==int(lines[4+nf+2*i])==2**n
            observed[tuple(axes)]=values
        pairs=list(itertools.product(range(m),repeat=2))
        edges={(a,b) for a,b in pairs if (a-b)%m in (0,1)}
        for a,b in sorted(pairs,key=lambda e:(h('edge',m,*e),e)):
            if len(edges)>=max(2*m,-(-p*m*m//4)):break
            edges.add((a,b))
        expected={(v,):[1+i%3 for i in h('unary',m,v)[:2]] for v in range(2*m)}
        for a,b in edges:expected[a,b+m]=[1,k,k,1] if h('pair',m,a,b)[0]%2 else [k,1,1,k]
        if x['family']=='odd':
            pair=min((a,b) for a,b in itertools.combinations(range(m),2) if any((a,c) in edges and (b,c) in edges for c in range(m)))
            expected[pair]=[k,1,1,k]
        assert expected==observed and len(expected)==nf
        graph[x['case']]=len(edges)
    assert len(graph)==12
    t['cross_edges']=graph
    t['reference_imports_engine']='pgm' in sys.modules
    assert not t['reference_imports_engine']
    return t
if j['arm']=='reference':
    result=solve(inputs/j['model'],j['crosscheck'])
    checked_ref(j,result)
elif j['id']=='TEST-reference':result=tests()
elif j['id']=='TEST-deadline':
    time.sleep(60)
    raise AssertionError('owner missed deadline')
elif j['id']=='TEST-cleanup':
    # Expose a registered, sleeping, separate-session child to the adopting owner.
    rd,wr=os.pipe()
    pid=os.fork()
    if pid==0:
        os.close(rd);os.setsid()
        with (out.parent/'registrations/groups.jsonl').open('a') as f:
            f.write(json.dumps(dict(pgid=os.getpgrp(),pid=os.getpid(),test=True))+'\n');f.flush();os.fsync(f.fileno())
        os.write(wr,b'1');os.close(wr);time.sleep(90);os._exit(8)
    os.close(wr);assert os.read(rd,1)==b'1';os.close(rd)
    result=dict(orphan=pid,expect_kill=True)
else:raise AssertionError(j)
assert 'pgm' not in sys.modules
with out.open('w') as f:
    json.dump(result,f,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
print(j['id'],'OK')
