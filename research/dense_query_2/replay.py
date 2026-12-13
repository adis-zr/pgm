"""Standalone receipt replay without pgm, compilation, sampling or unpickling."""
import os, hashlib, importlib.util, json, subprocess, sys, tempfile, time, zipfile
from pathlib import Path
from fractions import Fraction
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
sys.path.insert(0,str(HERE))
import meter, design, controls, score
from meter import read, require, tree, sha
from campaign import PIN,PINS,git,loaded, instrument

def hashes(e):
    expected={}
    for line in (e/'SHA256SUMS').read_text().splitlines():
        digest, name=line.split('  ',1)
        require(name not in expected,'duplicate path')
        expected[name]=digest
    actual=tree(e)
    del actual['SHA256SUMS']
    require(actual==expected,'manifest mismatch')
    return len(actual)

def regenerate(d,files):
    require(tree(d)=={k:hashlib.sha256(v).hexdigest() for k,v in files.items()},'input regeneration')

def seal(e):
    require(instrument.prove()==read(e/'setup/observation.json'),'telemetry diff')
    f=read(e/'freeze.json')
    ident=f['identity']
    c=ident['commit']
    freeze=c['head']
    git('merge-base','--is-ancestor',PIN,freeze)
    git('merge-base','--is-ancestor',freeze,'HEAD')
    require(git('rev-parse',freeze+'^{tree}')==c['tree'],'freeze tree')
    require(c['pins']==PINS==(e/'pin').read_text().split(),'pins')
    require(git('rev-parse',PIN,PIN+'^{tree}',*[PIN+':'+k for k in (
        'src','tests','research/dense_query_1','documentation/dense_query_1','research/dense_scaling_1','benchmarks/certified_fields')]).split()==PINS,'objects')
    require(all(p.startswith(('research/dense_query_2/','documentation/dense_query_2/'))
          for p in git('diff','--name-only',PIN,'HEAD').splitlines()),'outside scope')
    paths=git('diff','--name-only',PIN,freeze).splitlines()
    require(c['added']=={p:sha(REPO/p) for p in paths} and
            not git('diff','--name-only',freeze,'HEAD','--',*paths),'frozen code')
    require(not git('status','--porcelain'),'review checkout must be clean')
    require(ident['setup']==tree(e/'setup') and ident['cache']==tree(e/'cache')
            and ident['contract']==sha(e/'contract.txt'),'build or contract')
    wheel,=(e/'setup').glob('*.whl')
    with zipfile.ZipFile(wheel) as z:
        files={x:hashlib.sha256(z.read(x)).hexdigest() for x in z.namelist()
               if x.startswith('pgm/') and not x.endswith('/')}
    require(files==ident['wheel'] and all(sha(REPO/'src'/k)==h for k,h in files.items()),'package vs Git')
    native=read(e/'setup/native.json')
    require(native['source_sha256']==files['pgm/algorithms/fields/native.cpp'] and
            native['binary_sha256']==ident['cache']['fields/'+native['library']]
            and native==read(e/'setup/build.json')['joint_fields'],'field identity')
    require(read(e/'schedule.json')==design.schedule()==score.schedule() and
            sha(e/'schedule.json')==f['schedule']==sha(REPO/'documentation/dense_query_2/SCHEDULE.json'),'schedule')
    for name,listing in f['validation'].items():
        require(tree(e/name)==listing,'control seal')
    root=e/('repair' if 'repair' in f['validation'] else 'initial')
    result=read(root/'result.json')
    plan=read(root/'plan.json')
    require(result['passed'] and result['seal']=={k:v for k,v in tree(root).items() if k!='result.json'}
            and plan['identity']==ident and plan['controls']==design.controls(),'validation')
    d,inv,b,end=[read(e/(s+'.json')) for s in ('draw','inventory','start','sealed')]
    require(plan['at']<result['at']<=f['at']<=d['at']<=inv['at']<=b['at']<end['at'],'order')
    require(d['freeze']==sha(e/'freeze.json') and inv['draw']==sha(e/'draw.json') and
            b['inventory']==sha(e/'inventory.json') and end['start']==sha(e/'start.json')
            and inv['files']==tree(e/'inputs') and end['slots']==tree(e/'slots'),'acquisition seal')
    for v,r in zip(inv['slots'],design.schedule(),strict=True):
        m,q=design.paths(r)
        require(v==dict(row=r,model=inv['files'][m],query=inv['files'][q],evidence=inv['files'][m+'.evid']),
                'slot binding')
    require(len(set(i['model'] for i in inv['slots']))==8 and len(set((i['model'],i['query']) for i in inv['slots']))==16,'identities')
    regenerate(root/'inputs',design.fixtures())
    regenerate(e/'inputs',design.generate(d['salt']))
    require(json.loads(json.dumps(controls.compare(root),default=str))==read(root/'truth_checks.json'),'truth')
    require(len(read(root/'mutations.json'))==13 and all(read(root/'mutations.json').values()),'tamper records')
    require(json.loads(json.dumps(controls.gate_checks(root),default=str))==read(root/'risks.json'),'gate/risk')
    require(controls.check_mutations(root,native), "tamper audit")
    return root

def envelope(s,limit,watch):
    require(s['cpu']==8 and s['memory_bytes']==3<<30 and s['limit_s']==limit
            and s['watchdog_s']==watch and s['cold_s']==s['end']-s['start']
            and all(s['threads'][k]=='1' for k in meter.THREADS),'budget')
    good=(s['violation'] is None and s['exit']==0 and not s['residual_reaped'] and
          s['cold_s']<=limit and max(s['peak_rss'],s['hwm_bytes'])<=3<<30
          and all(v['affinity']==[8] for v in s['processes'].values()))
    require(good==s['ok'],'supervision score')

def one(e,root,r,last):
    slot=root/'slots'/r['slot']
    m,q=design.paths(r)
    require(read(slot/'start.json')['row']==r,'assignment')
    for p,h in read(slot/'acquired.json').items():
        require(sha(slot/p)==h,'call seal')
    for p,v in zip([m,m+'.evid',q],['model.uai','model.uai.evid','query.json']):
        require(sha(root/'inputs'/p)==sha(slot/v),'slot input')
    if (slot/'isolation.json').exists(): loaded(slot,r)
    s=read(slot/'supervision.json')
    a=read(slot/'audit_supervision.json')
    envelope(s,19.5,20.)
    envelope(a,180.,180.)
    require(s['start']>=last and a['start']>=s['end'] and a['ok'],'seriality or audit')
    require(s['budget_s']==(.001 if r.get('kind')=='budget' else 19.5) and
            s['command'][-3]==r['arm'] and float(s['command'][-2])==s['start']
            and float(s['command'][-1])==s['start']+s['budget_s'],'phase binding')
    with tempfile.TemporaryDirectory() as td:
        target=Path(td)
        audit=meter.monitor([sys.executable,'-I','-B',HERE/'audit_one.py',slot,r['arm'],
                             e/'setup/native.json'],target,audit=True)
        require(audit['ok'],(target/'audit.err').read_text()[-1500:] or 'replay deadline')
        for name in ('audit.json','cost.json'):
            require(read(slot/name)==read(target/name),'replay mismatch '+r['slot']+' '+name)
        costs=read(slot/'cost.json')
        for sub in costs['subcalls']:
            if sub.get('core_products') is None or sub.get('observations') is None: continue
            n,k=sub['n'],sub['k']
            obs=sub['observations']
            require(sub['core_products']==4*n*sub['updates']+4*n*(n+4*k)*obs,'core decomposition')
            if sub.get('words') is not None:
                require(sub['words']==sub['updates']+sub['rejected_words'] and
                        (sub['words']+8191)//8192==sub['refills'],'word count')
        print(json.dumps(dict(slot=r['slot'],review_s=audit['cold_s'],cpu=audit['cpu_s'],
                              rss=audit['peak_rss'],valid=True)),flush=True)
    return a['end']

def main():
    e=Path(sys.argv[1]).resolve()
    require(sys.flags.isolated and not sys.flags.optimize and importlib.util.find_spec('pgm') is None,
            'isolated verifier environment without pgm required')
    meter.CPU=min(os.sched_getaffinity(0))
    start=time.monotonic()
    n=hashes(e)
    controls_root=seal(e)
    if '--hash-only' in sys.argv:
        print(json.dumps(dict(phase='identity and input verification',files=n,ok=True)))
        return
    last=0
    total=0
    for root,rows in [(controls_root,design.controls()),(e,design.schedule())]:
        count=len(list((root/'slots').iterdir()))
        require(len(rows)==count or (root==e and read(e/'sealed.json')['problem']),'missing slots')
        for r in rows[:count]:
            last=one(e,root,r,last)
            total+=1
    print(json.dumps(dict(identical=True,files=n,reviewed=total,wall_s=time.monotonic()-start,
                          unlaunched=48+len(design.controls())-total)))

if __name__=='__main__': main()
