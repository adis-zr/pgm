"""Owner-side independent verification after the candidate process is gone. No pgm imports."""
import json,hashlib
from pathlib import Path
from fractions import Fraction as F
def load(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(j,path,queries):
    lines=path.read_text().splitlines()
    assert lines[0]=='MARKOV'
    cards=list(map(int,lines[2].split()));nf=int(lines[3])
    ev=list(map(int,Path(str(path)+'.evid').read_text().split()))
    h=hashlib.sha256(b'query-problem-1')
    def number(x):
        payload=x.to_bytes(max(1,(x.bit_length()+7)//8),'big')
        h.update(b'+'+len(payload).to_bytes(8,'big')+payload)
    def seq(s):
        number(len(s))
        for x in s:number(x)
    for key,value in sorted(j['binding'].items()):h.update((key+value).encode())
    seq(cards);number(ev[0])
    for q in sorted(zip(ev[1::2],ev[2::2])):seq(q)
    number(nf)
    for l in lines[4:4+nf]:seq(list(map(int,l.split()))[1:])
    h.update(b'explicit');number(len(queries))
    for q in queries:seq(q)
    for x in [1,200,0,1,j['seed'],3072<<20]:number(x)
    h.update(b'deterministic')
    return h.hexdigest(),nf,2*(len(cards)-ev[0])
def historical(d,h):
    def bykey(z):return {(a['variable'],a['state']):a for a in z['answers'] if a['guarantee']!='NOT_PUBLISHED'}
    a=bykey(d);b=bykey(h)
    def ledger(z):
        return [(v['backend'],m.get('route'),[(p['method'],p['outcome'],p['arithmetic'],p['visits'],p['endpoint_operations'])
            for p in m.get('portfolio_attempts',[])]) for v in z['attempts'] for m in [v.get('mechanism') or {}]]
    diff=[k for k in a.keys()&b.keys() if any(a[k][f]!=b[k][f] for f in ('point','lo','hi'))]
    return dict(prior_count=len(b),same_set=a.keys()==b.keys(),missing=sorted(b.keys()-a.keys()),
        same_guarantees=d['guarantee']==h['guarantee'] and a.keys()==b.keys() and all(a[k]['guarantee']==b[k]['guarantee'] for k in b),
        different_numbers=sorted(diff),same_descriptor=d['query_problem']==h['query_problem'],
        same_path_and_work=ledger(d)==ledger(h),same_answers=d['answers']==h['answers'],prior_wall_s=h['wall_s'],
        same_precision=d.get('planning',{}).get('promedas_portfolio',{}).get('precision_bits')==h['planning'].get('promedas_portfolio',{}).get('precision_bits'))

def checked_ref(j,r):
    assert r['sha256']==j['binding']['model_sha256'] and r['evidence_sha256']==j['binding']['evidence_sha256']
    assert type(r['Z']) is int and r['Z']>0 and len(r['nums'])==j['n']
    assert all(len(ns)==2 and all(type(t) is int and t>0 for t in ns) and sum(ns)==r['Z'] for ns in r['nums'])
    assert r['work']['within_left_edges']==int(j['family']=='odd')
    assert r['work']['cross_edges']+r['work']['within_left_edges']==j['edges']
    if j.get('crosscheck'):
        assert r['crosscheck'] and all(r[k]==r['enumeration'][k] for k in ('Z','nums'))

def reference(j,folder,inputs,root):
    if j.get('sentinel'):
        f=root/'history'/(j['case']+'.reference.json')
        ref=load(f)
        assert sha(f)==load(root/'history'/('R1-'+j['request_id']+'-auto.fm40.validation.json'))['reference_sha256']
        checked_ref(j,ref)
        nums=ref['nums']
    elif j['arm']=='anchor':
        f=root/'history'/(j['id']+'.reference.json')
        ref=load(f)
        assert ref['binding']==j['binding'] and sha(f)==load(root/'history'/(j['id']+'.validation.json'))['reference_sha256']
        if j['family']=='promedas':
            assert ref['outcome']=='ENCLOSED'
            q={(a['variable'],a['state']):(F(a['lo']),F(a['hi'])) for a in ref['answers']}
            assert len(q)==len(ref['answers']) and all(0<=lo<=hi<=1 for lo,hi in q.values())
            return q,sha(f),'independent interval'
        assert ref['Z']>0 and ref['case']==j['case'] and all(sum(ns)==ref['Z'] for ns in ref['numerators'])
        nums=ref['numerators']
    else:
        if j['arm']=='test':
            f=root/'runs/TEST-reference'/(j['case']+'.json')
            assert sha(f)==load(f.parent/'terminal.json')['hashes'][f.name]
            ref=load(f)
        else:
            f=root/'runs'/('REF-'+j['case'])/'result.json'
            t=load(f.parent/'terminal.json')
            if t['status']=='REFERENCE_UNRESOLVED':return None,None,'unresolved'
            assert t['status']=='COMPLETED' and sha(f)==t['result_sha256']
            ref=load(f)
        checked_ref(j,ref)
        nums=ref['nums']
    return {(v,s):(F(x,ref['Z']),)*2 for v,pair in enumerate(nums) for s,x in enumerate(pair)},sha(f),'exact integer'

def coordinates(d,qs,truth):
    required=set(map(tuple,qs))
    assert len(required)==len(qs)
    if truth is not None:assert required<=truth.keys()
    seen=set();pub=set();labels=set();rows=[]
    maxerr=maxwidth=maxrad=F(0);eps=F(1,200);contained=0
    for a in d['answers']:
        q=(a['variable'],a['state'])
        assert all(type(x) is int for x in q) and q[0]==a['var'] and q in required and q not in seen
        seen.add(q)
        label=a['guarantee']
        if label=='NOT_PUBLISHED':continue
        pub.add(q);labels.add(label)
        assert label in ('EXACT','DETERMINISTIC') and all(type(a[k]) is str for k in ('lo','point','hi'))
        lo,p,hi=(F(a[k]) for k in ('lo','point','hi'))
        assert 0<=lo<=p<=hi<=1 and (label!='EXACT' or lo==hi)
        radius=max(p-lo,hi-p)
        assert radius<=eps
        maxwidth=max(maxwidth,hi-lo);maxrad=max(maxrad,radius)
        if truth is None:
            rows.append([*q,label,None,None,None,str(radius),None,None,True])
            continue
        rl,rh=truth[q];err=max(abs(p-rl),abs(p-rh))
        assert lo<=rh and hi>=rl and err<=eps,(q,'truth/error')
        inside=lo<=rl<=rh<=hi
        contained+=inside;maxerr=max(maxerr,err)
        rows.append([*q,label,str(rl),str(rh),str(err),str(radius),inside,err<=eps,radius<=eps])
    complete=d['outcome']=='COMPLETE'
    assert (seen==required or not pub and not seen) and len(pub)==d['published'] and complete==(pub==required)
    if pub:assert d['positive_mass_witness'] is True
    assert d['guarantee']==(('EXACT' if labels=={'EXACT'} else 'DETERMINISTIC') if complete else ('PARTIAL' if pub else 'NONE'))
    return dict(reference_contained=contained,missing=sorted(required-pub),max_radius=str(maxrad),max_width=str(maxwidth),
        max_error_bound=str(maxerr) if truth is not None else None),rows

def verify(j,folder,inputs,root):
    d=load(folder/'result.json');probe=load(folder/'probe.json');qs=load(inputs/j['query'])
    fp,nf,free=digest(j,inputs/j['model'],qs)
    complete=probe['complete']
    assert len(set(map(tuple,qs)))==len(qs)==j['requested']
    assert d['binding']==j['binding'] and d['policy']==probe['policy']=='automatic'
    assert all(d[k]==j[k] for k in ('seed','epsilon','delta','mode','memory_mib')) and d['requested_budget_s']==j['inner']
    assert d['outcome'] not in ('CERTIFICATE_DEFECT','ZERO_EVIDENCE','BINDING','INVALID_TASK')
    assert d['K']==len(qs) and complete==(d['outcome']=='COMPLETE')
    problem=d.get('query_problem') or {};ex=d.get('execution_plan') or {}
    if problem or d['published']:
        assert problem['fingerprint']==fp and problem['global_positive_mass_required'] and problem['retained_factor_count']==nf
        assert problem['query_kind']=='explicit' and problem['requested_coordinate_count']==len(qs)
    if ex or d['published']:assert ex['problem']==fp and ex['flow']==['filter','plan','execute']
    trans=len(json.dumps(qs,separators=(',',':')).encode())
    mc=(d.get('planning') or {}).get('method_choice') or {}
    if j['family']=='odd':assert not mc
    if mc.get('status')=='PRICED':
        quotes=mc['quotes']
        cheapest=min(('stream','support'),key=lambda k:quotes[k]['remaining_seconds'])
        assert mc['selected']==j.get('force',cheapest)
        if 'force' in j:assert load(folder/'diagnostic.json')['automatic_winner']==cheapest
    for i,a in enumerate(d['attempts']):
        assert a.get('outcome') not in ['CERTIFICATE_DEFECT','BINDING','ZERO_EVIDENCE']
        if a.get('worker_problem') or a.get('published'):
            assert a['worker_problem']==a['expected_problem']==fp and a['execution_plan_fingerprint']
            q=a['query_transport'];assert q['coordinates']==len(qs) and q['bytes']==trans and q['kind']=='owned-file'
            proj=a.get('worker_publication_projection')
            if proj:assert proj['validated_inventory_count']==free and proj['emitted_inventory_count']==len(qs)
            if a.get('worker_commit'):
                c=a['worker_commit']
                assert c['binding']==d['binding'] and c['query_problem']==fp
                if a['backend']=='structural':assert c['structural_route']==a['structural_route']
        if mc.get('status')=='PRICED' and a['backend']=='structural':
            assert a['configuration']['choice_id']==mc['id']
            if i==0 and d['dispatch'][0]['attempted']:assert a['structural_route']==mc['selected']
        assert not (a.get('cleanup_final') or {}).get('unresolved')
    truth,refsha,kind=reference(j,folder,inputs,root)
    metrics,rows=coordinates(d,qs,truth)
    (folder/'coordinates.json').write_text(json.dumps(dict(columns=['variable','state','guarantee','truth_lo','truth_hi','error_bound','radius','contains_whole','point_pass','radius_pass'],rows=rows),separators=(',',':'))+'\n')
    status='VALIDATED' if rows and truth is not None else ('COMPLETE_UNVALIDATED' if complete else 'PARTIAL_UNVALIDATED') if rows else 'NO_PUBLICATION'
    result=dict(status=status,outcome=d['outcome'],complete=complete,requested=len(qs),published=len(rows),
        reference_kind=kind,reference_sha256=refsha,problem=fp,transport_bytes=trans,
        api_in_time=d['hard_deadline_respected'] and d['wall_s']<=j['inner'] and probe['api_call_s']<=j['inner'],
        ordered_inventory=[[a['variable'],a['state']] for a in d['answers']]==qs,execution=ex.get('fingerprint'),**metrics)
    if j['arm']=='anchor':
        h=load(root/'history'/(j['id']+'.fm40.result.json'))
        result['fm40']=historical(d,h)
        if j['family']!='promedas':
            def signature(data):
                return [(a.get('structural_route'),a['outcome'],
                         (a.get('mechanism') or {}).get('structural_route'),
                         [tuple((sub.get('stats') or {}).get(k) for k in ('adds','mults','configurations'))+
                          tuple(((sub.get('stats') or {}).get('counters') or {}).get(k) for k in ('additions','multiplications'))
                          for sub in (((a.get('mechanism') or {}).get('stats') or {}).get('components') or [])])
                        for a in data['attempts']]
            result['fm40']['same_path_and_work']=signature(d)==signature(h)
    if j['arm']=='anchor' and not j.get('sentinel'):
        h=load(root/'history'/(j['id']+'.accepted.json'))
        result['fm39']=historical(d,h)
        if j['family']=='grid':
            def ledger(z):
                return [(a['structural_route'],a['outcome'],(c.get('stats') or {}).get('counters',{}).get('additions'),
                  (c.get('stats') or {}).get('counters',{}).get('multiplications')) for a in z['attempts']
                  for c in ((a.get('mechanism') or {}).get('stats') or {}).get('components',[])]
            result['fm39']['same_path_and_work']=ledger(h)==ledger(d)
    if complete:assert result['ordered_inventory']
    if j['arm']=='anchor':
        assert complete and result['api_in_time'] and status=='VALIDATED'
        assert result['fm40']['same_set'] and result['fm40']['same_guarantees'] and result['fm40']['same_descriptor']
        assert result['reference_sha256']==load(root/'history'/(j['id']+'.fm40.validation.json'))['reference_sha256']
    if kind=='exact integer':assert metrics['reference_contained']==len(rows)
    if j['arm']=='test':
        assert d['attempts'] and all(a.get('worker_problem')==fp and a.get('execution_plan_fingerprint') and a.get('worker_commit') for a in d['attempts'])
        assert probe['no_research_import'] and probe['force']==j.get('force')
    return result
