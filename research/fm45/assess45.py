"""Recompute inventories, truth errors, complete verdicts and PAC algebra from retained data."""
from pathlib import Path
from fractions import Fraction as F
import csv,json,sys,hashlib,argparse,collections
from research.fm44 import replay
from research.fm45 import replay45
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(ok,reason):
    if not ok:raise RuntimeError(reason)
def bind(z,m):return all(z.get(k)==m[k] for k in ('model_sha256','evidence_sha256'))
def assess(root,partial=False,skip=False):
    schedule=[];models={};truth={};rows=[];issues=[];replayed=[]
    ladder=(root/'inputs'/'ladder.json').exists()
    for part in (('ladder',) if ladder else ('exposed','fresh','fresh45')):
        models.update(read(root/'inputs'/(part+'.json')))
    schedule=read(root/'schedule.json')
    if sha(root/'schedule.json')!=(root/'schedule.sha').read_text().split()[-1]:raise ValueError('schedule hash')
    previous={} if ladder else {r['id']:r for p in ['exposed','fresh'] for r in read(root/(p+'-schedule.json'))}
    base={} if ladder else {r['id']:r for r in csv.DictReader((root/'baseline.csv').open())}
    for r in schedule:
        if r['part'] in ('fresh45','ladder') or r['arm']!='fm45':continue
        for label in ('new','auto'):
            i=r['id'][:-4]+label
            check(all(r[k]==v for k,v in previous[i].items() if k not in ('path','id','arm')),i+' contract')
            check(base[i]['hash']==r['model_sha256'] and base[i]['evidence_hash']==r['evidence_sha256'],i+' baseline')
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
    if not partial:
        check({p.stem for p in (root/'raw').glob('*.json')}==expected,'inventory')
    by_request={}
    for job in schedule:
        fixed={k:v for k,v in job.items() if k not in ('arm','id')}
        key=(job['model'],job['scope'],job['rep'])
        check(by_request.setdefault(key,fixed)==fixed,'unmatched '+str(key))
        idx=job['id'];name=job['model'];m=models[name];arm=job['arm']
        p=root/'logs'/(idx+'.json')
        if partial and not p.exists():continue
        l=read(p);r=root/'raw'/(idx+'.json')
        check(all(l[k]==v for k,v in job.items()) and sha(r)==l['raw_sha256'],idx)
        if l['gram_sha256']:
            check(sha(root/'gram'/(idx+'.npz'))==l['gram_sha256'],idx+' witness')
        orig={(i,a) for i in l['variables'] for a in range(m['cards'][i])}
        check(len(orig)==l['K'] and set(l['variables']).issubset(m['free']),idx)
        try:record=read(r) if r.stat().st_size else {}
        except ValueError:
            check(l['stopped'],idx+' payload')
            record={}
        z=record; external=arm in ('BP_FAST','JTREE');inc=arm in ('auto','support','stream','response')
        if z and not l['stopped']:check(bind(z.get('binding',z),m),idx+' binding')
        check(l['complete']==bool(not l['stopped'] and z.get('complete') and z.get('published')==l['K']),idx+' verdict')
        if l['stopped'] not in (None,'TIMEOUT','LATE','MEMORY'):issues.append([idx,l['stopped']])
        points={};boxes={};route=z.get('route',z.get('backend')); empirical={}
        if l['complete']:
            check(l['returncode']==0 and not l['stopped'] and l['result']=='COMPLETE' and
                  max(0,z.get('peak_rss_kib',0))*1024<=l['mib']*2**20,idx+' owner')
        if route=='public':
            check(arm=='fm45' and z['public_result']['complete']==z['complete'],idx+' handoff')
            req=z['request']
            check(all(req[t]==l[t] for t in ('epsilon','delta','seed')) and z['variables']==l['variables'],idx+' handoff request')
            check(z['public_result']['budget_s']==z['continuation_budget'] and
                  z['continuation_budget']+z['construction_s']<=l['inner'] and
                  z['public_result']['api_s']<=z['continuation_budget']+.05,idx+' handoff time')
            if l['complete']:check(z['answers']==z['public_result']['answers'],idx+' inherited answers')
            z=z['public_result']
            inc=True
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
                rp=(replay if arm=='fm44' else replay45).replay(Path(l['path']),r,witness);rp['id']=idx;replayed.append(rp)
        check(set(points)<=orig and set(boxes)<=orig,idx+' inventory')
        if l['complete']:
            check(set(points)==set(boxes)==orig and z['positive_mass_witness'] and l['owned_s']<=l['outer'] and z['api_s']<=l['inner']
                  and l['tree_sample_peak']<=3072*2**20,idx+' complete')
            check(record['api_s']<=l['inner'] and len(z.get('answers',orig))==len(orig),idx+' publication')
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
        plans=record.get('plans',[])
        selected=record.get('selected')
        winner=plans[selected] if selected is not None else {}
        for plan in plans:
            if plan.get('kind')=='pac':
                check(plan.get('pilot_steps',0)==0 or (plan['pilot_steps']==5120*len(plan['groups']) and
                      l['seed']!=0xbadf1a45bb79c0de),idx+' pilot')
        peak=max(l['tree_sample_peak'],(z.get('peak_rss_kib') or 0)*1024,*[(a.get('peak_tree_rss_bytes') or 0) for a in attempts])
        rows.append(dict(id=idx,part=l['part'],model=name,n=m['n'],family=l['family'],scope=l['scope'],rep=l['rep'],arm=arm,
             K=l['K'],eps=l['epsilon'],delta=l['delta'],seed=l['seed'],outer=l['outer'],owned=l['owned_s'],cpu=l['cpu_s'],
             rss_mib=peak/2**20,complete=int(l['complete']),outcome=l['result'],reason=z.get('reason'),route=route,
             attempts=','.join(str(v.get('structural_route')) if v.get('backend')=='structural' else str(v.get('backend')) for v in attempts),
             guarantee=z.get('guarantee'),radius=z.get('worst_radius'),observed_points=len(points),boxes=len(boxes),truth=int(name in truth),
             worst_error=err,empirical_error=err_emp,point_test=met,box_misses=missing,construct=record.get('construction_s'),fit_s=z.get('fit_s'),
             margin=z.get('proof',{}).get('margin'),m0=(z.get('fit',{}).get('margin_trace') or [None])[0],
             transitions=z.get('steps'),burn=z.get('burn'),groups=z.get('n_blocks'),assignments=z.get('assignments'),leaves=z.get('leaf_visits'),
             recovery=z.get('response_visits'),features=z.get('feature_cells'),contract_s=z.get('contract_s'),api=record.get('api_s'),
             handoff=record.get('continuation_budget'),internal_route=z.get('backend'),plan=record.get('plan_s'),parse=record.get('parse_s'),
             reduced=record.get('preflight_eliminated'),reduce_s=record.get('reduce_s'),
             candidates=len(plans),unsuccessful=sum(t.get('wall',0) for t in plans if t.get('reason')),
             discarded=sum(t.get('wall',0) for h,t in enumerate(plans) if h!=selected),
             method=winner.get('method'),pred=winner.get('pred_s'),pred_count=winner.get('forecast_visits'),
             pilot_steps=sum(t.get('pilot_steps',0) for t in plans),burn_s=z.get('burn_s'),stream_s=z.get('stream_s'),
             score_s=z.get('score_s'),last_count=(z.get('history') or [{}])[-1].get('M'),
             maxblock=max(map(len,z.get('groups',[])),default=0),
             hash=l['model_sha256'],evidence_hash=l['evidence_sha256']))
    print('jobs',len(rows),'refs',len(truth),'replays',len(replayed),'issues',issues)
    for name in ('fm45','fm44','auto','response','BP_FAST','JTREE'):
        s=[r for r in rows if r['arm']==name]
        print(name,dict(collections.Counter(r['outcome'] for r in s)),sum(r['complete']*r['truth']*r['K'] for r in s))
    outname='partial' if partial else 'results'
    with (root/(outname+'.csv')).open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    if not partial:
        (root/'audit.json').write_text(json.dumps(dict(receipts=len(rows),references=sorted(truth),issues=issues,replays=replayed),indent=1)+'\n')
    if not partial:check(not issues,"audit issues")
    return rows
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('directory',type=Path);p.add_argument('--partial',action='store_true')
    a=p.parse_args();assess(a.directory,a.partial,a.partial)
