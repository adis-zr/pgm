"""Recompute inventories, truth errors, complete verdicts and PAC algebra from retained data."""
from pathlib import Path
from fractions import Fraction as F
import csv,json,sys,hashlib,argparse,collections
import replay
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(ok,reason):
    if not ok:raise RuntimeError(reason)
def bind(z,m):return all(z.get(k)==m[k] for k in ('model_sha256','evidence_sha256'))
def assess(root,partial=False,skip=False):
    schedule=[];models={};truth={};rows=[];issues=[];replayed=[]
    for part in ('exposed','fresh'):
        models.update(read(root/'inputs'/(part+'.json')))
        schedule+=read(root/(part+'-schedule.json'))
    for name,m in models.items():
        path=Path(m['path']);check(sha(path)==m['model_sha256'] and sha(Path(str(path)+'.evid'))==m['evidence_sha256'],name)
        p=root/'refs'/(name+'.json')
        if p.exists():
            z=read(p)
            check(bind(z['binding'],m) and z['status']=='EXACT' and F(z['clamped_weight'])>0,name)
            td={int(i):list(map(F,a)) for i,a in z['points'].items()}
            check(sorted(td)==m['free'] and all(sum(a)==1 and min(a)>0 and len(a)==m['cards'][i] for i,a in td.items()),name)
            truth[name]=td
        elif m['truth'] and not partial:issues.append([name,'missing truth'])
    expected={x['id'] for x in schedule}
    check(len(expected)==len(schedule),'schedule')
    if not partial:check({p.stem for p in (root/'logs').glob('*.json')}==expected,'receipts')
    for job in schedule:
        idx=job['id'];name=job['model'];m=models[name];arm=job['arm']
        p=root/'logs'/(idx+'.json')
        if partial and not p.exists():continue
        l=read(p);r=root/'raw'/(idx+'.json')
        check(all(l[k]==v for k,v in job.items()) and sha(r)==l['raw_sha256'],idx)
        orig={(i,a) for i in l['variables'] for a in range(m['cards'][i])}
        check(len(orig)==l['K'] and set(l['variables']).issubset(m['free']),idx)
        record=read(r) if r.stat().st_size else {}
        z=record; external=arm in ('BP_FAST','JTREE');inc=arm in ('auto','support','stream','response')
        if z and not l['stopped']:check(bind(z.get('binding',z),m),idx+' binding')
        check(l['complete']==bool(not l['stopped'] and z.get('complete') and z.get('published')==l['K']),idx+' verdict')
        if l['stopped'] not in (None,'TIMEOUT','LATE','MEMORY'):issues.append([idx,l['stopped']])
        points={};boxes={};route=z.get('route',z.get('backend')); empirical={}
        if inc:
            for s in z.get('answers',[]):
                k=(s['variable'],s['state']);points[k]=F(s['point']);boxes[k]=(F(s['lo']),F(s['hi']))
            for s in z.get('enclosures',[]):
                k=(s['variable'],s['state']);boxes[k]=(F(s['lo']),F(s['hi']))
            if z:
                check(str(z['epsilon'])==l['epsilon'] and str(z['delta'])==l['delta'] and z['seed']==l['seed'],idx)
                check(z['variables']==('all' if job['scope']=='A' else l['variables']),idx)
        elif external:
            for i,a in z.get('points',{}).items():
                for j,x in enumerate(a):points[int(i),j]=F(x)
            if z.get('status')=='POINT':check(set(points)==orig,idx)
        elif z:
            req=z['request']
            check(req['epsilon']==l['epsilon'] and req['delta']==l['delta'] and req['seed']==l['seed'],idx)
            check(z['variables']==l['variables'] and z['K']==len(orig),idx)
            for i,a in z['points'].items():
                for j,x in enumerate(a):points[int(i),j]=F(x,z['scale'])
            for i,a in z.get('boxes',{}).items():
                for j,(u,v) in enumerate(a):boxes[int(i),j]=(F(u,z['scale']),F(v,z['scale']))
            for i,a in z.get('empirical',{}).items():
                for j,x in enumerate(a):empirical[int(i),j]=F(x)
            if l['complete'] and route=='pac' and not skip:
                witness=root/'gram'/(idx+'.npz')
                check(sha(witness)==l['gram_sha256'],idx)
                rp=replay.replay(Path(l['path']),r,witness);rp['id']=idx;replayed.append(rp)
        check(set(points)<=orig and set(boxes)<=orig,idx+' inventory')
        if l['complete']:
            check(set(points)==set(boxes)==orig and z['positive_mass_witness'] and l['owned_s']<=l['outer'] and z['api_s']<=l['inner']
                  and l['tree_sample_peak']<=3072*2**20,idx+' complete')
            for i in l['variables']:
                J=range(m['cards'][i])
                check(sum(boxes[i,j][0] for j in J)<=1<=sum(boxes[i,j][1] for j in J),idx+' simplex')
                if not inc:check(sum(points[i,j] for j in J)==1,idx+' normalized')
        if not external:
            for k,v in points.items():
                lo,hi=boxes[k]
                check(0<=lo<=v<=hi<=1 and max(v-lo,hi-v)<=F(job['epsilon']),idx+' endpoint')
        err=met=missing=err_emp=None
        if name in truth:
            t=truth[name]
            err=max((float(abs(v-t[i][a])) for (i,a),v in points.items()),default=None)
            err_emp=max((float(abs(v-t[i][a])) for (i,a),v in empirical.items()),default=None)
            missing=sum(not (lo<=t[i][a]<=hi) for (i,a),(lo,hi) in boxes.items())
            if missing:issues.append([idx,'interval misses',missing])
            if err is not None:met=bool(set(points)==orig and err<=float(F(l['epsilon'])))
            if not external and l['complete'] and not met:issues.append([idx,'miss',err])
        attempts=z.get('diagnostics',{}).get('attempts',[])
        peak=max(l['tree_sample_peak'],(z.get('peak_rss_kib') or 0)*1024,*[(a.get('peak_tree_rss_bytes') or 0) for a in attempts])
        rows.append(dict(id=idx,part=l['part'],model=name,n=m['n'],family=l['family'],scope=l['scope'],rep=l['rep'],arm=arm,
             K=l['K'],eps=l['epsilon'],delta=l['delta'],seed=l['seed'],outer=l['outer'],owned=l['owned_s'],cpu=l['cpu_s'],
             rss_mib=peak/2**20,complete=int(l['complete']),outcome=l['result'],reason=z.get('reason'),route=route,
             attempts=','.join(str(v.get('structural_route')) if v.get('backend')=='structural' else str(v.get('backend')) for v in attempts),
             guarantee=z.get('guarantee'),radius=z.get('worst_radius'),observed_points=len(points),boxes=len(boxes),truth=int(name in truth),
             worst_error=err,empirical_error=err_emp,point_test=met,box_misses=missing,construct=z.get('construction_s'),fit_s=z.get('fit_s'),
             margin=z.get('proof',{}).get('margin'),m0=(z.get('fit',{}).get('margin_trace') or [None])[0],
             transitions=z.get('steps'),burn=z.get('burn'),groups=z.get('n_blocks'),assignments=z.get('assignments'),leaves=z.get('leaf_visits'),
             recovery=z.get('response_visits'),features=z.get('feature_cells'),contract_s=z.get('contract_s'),api=z.get('api_s'),
             hash=l['model_sha256'],evidence_hash=l['evidence_sha256']))
    print('jobs',len(rows),'refs',len(truth),'replays',len(replayed),'issues',issues)
    for name in ('new','auto','support','stream','response','BP_FAST','JTREE'):
        s=[r for r in rows if r['arm']==name]
        print(name,dict(collections.Counter(r['outcome'] for r in s)),sum(r['complete']*r['truth']*r['K'] for r in s))
    outname='partial' if partial else 'results'
    with (root/(outname+'.csv')).open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    if not partial:
        (root/'audit.json').write_text(json.dumps(dict(receipts=len(rows),references=sorted(truth),issues=issues,replays=replayed),indent=1)+'\n')
    return rows
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('directory',type=Path);p.add_argument('--partial',action='store_true')
    a=p.parse_args();assess(a.directory,a.partial,a.partial)
