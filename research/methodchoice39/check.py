"""Owner-side checks. Original integer transfer used only for new calibration jobs."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'transfer38'))
from schedule import plan,stream
from oracle import solve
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
        same_precision=d.get('planning',{}).get('promedas_portfolio',{}).get('precision_bits')==h['planning']['promedas_portfolio']['precision_bits'])
def work(d,j,root):
    """Reconstructions are checks on delivered schedules. Public counters remain primary."""
    attempts=[];build=load(root/"setup"/j["installation"]/"build.json")
    target={0,1,j.get('W',0),j.get('W',0)+1}
    if j['arm']!='preservation' and j['scope']=='ALL':target=set(range(j['n']))-set(j['observed'])
    for a in d['attempts']:
        m=a.get('mechanism') or {};route=m.get('structural_route') or m.get('route',a['backend'])
        x=dict(backend=a['backend'],route=route,outcome=a['outcome'],elapsed_s=a.get('wall_s'),worker=a.get('worker_timings'),transport=a.get('query_transport'))
        attempts.append(x);s=m.get('stats') or {};cs=s.get('components') or []
        if route=='native_exact' and cs and m.get('certificate'):
            cert=m['certificate'];stats=cs[0]['stats'];ct=stats['counters']
            assert cert['kernel']['binary_sha256']==build['contraction']['binary_sha256']
            assert cert['kernel']['source_sha256']==build['contraction']['source_sha256']
            given=cert['order'];ob=set(j['observed'])
            assert sorted(given)==sorted(set(range(j['n']))-ob)
            p=plan(j['H'],j['W'],ob,target,given)
            forecast=s['native_exact']['physical_forecast']
            comparisons={k:ct[k]==p[f] for k,f in [('forward_rows','forward'),('reverse_rows','reverse'),
                 ('numerator_rows','numerator_rows'),('context_only_rows','context_only_rows'),('multiplications','mults'),('additions','adds')]}
            comparisons.update(order_bound=given==forecast['order'],effective_volume=forecast['max_product']==p['peak_bag'],
                query_mask=(cert.get('query_variables')==(None if j['scope']=='ALL' else sorted(target))),
                source_reads=stats['source_entries_read']==2*j['n']+4*j['edges'],
                cancelled=stats['scalar_factors_cancelled']==(2*j['H']-1 if ob else 0),
                conversion_exact=stats['conversion_rounded']==0,cleared=ct['logical_bytes_at_exit']==0)
            comparisons['worker_identity']=given==a['configuration']['native_exact']['identity']['order']
            x.update(measured=ct,schedule=p,reconciled=comparisons,order_heuristic=forecast['order_heuristic'],
                native_bytes_estimate=forecast['native_bytes_estimate'],max_label=stats['max_label_K'],phase_s={k:v for k,v in stats.items() if k.endswith('_s')},
                physical=cert['physical_schedule_sha256'],semantic=cert['semantic_plan_sha256'],source_read=stats['source_entries_read'],
                cancelled=stats['scalar_factors_cancelled'],selected=s['native_exact']['selected'])
        elif route=='stream' and cs and all((c.get('stats') or {}).get('solver')=='certified_binary64_product_tree_stream' for c in cs):
            records=[];comparisons={}
            free=sorted(set(range(j['n']))-set(j['observed']))
            maps=stream(j['H'],j['W'],j['observed'],target)
            assert len(cs)==len(maps)
            x['source_read']=s['reduction']['source_entries_read']
            x['cancelled']=s['reduction']['scalar_factors_cancelled']
            comparisons['source']=x['source_read']==2*j['n']+4*j['edges']
            comparisons['scalars']=x['cancelled']==(2*j['H']-1 if j['observed'] else 0)
            for i,c in enumerate(cs):
                a1=c['stats'];cert=c['certificate'];assert cert['build']['binary_sha256']==build['bipartite_stream']['binary_sha256']
                assert cert['build']['source_sha256']==build['bipartite_stream']['source_sha256']
                sub=cert['components'][0];m1,n=len(sub['conditioned']),len(sub['independent']);L=1<<m1
                full=(m1*L//2+4*n*L)
                recovered=(a1['recovery_adds']+a1['numerator_mults']+a1['suffix_mults']) if a1.get('query_projection') else full
                tree=(1<<(m1-1).bit_length())-1+2*n*((1<<m1.bit_length())-1)+(L-1)*((m1-1).bit_length()+2*n*m1.bit_length())
                global_ops=tree+L*(2*n+1)-a1.get('omitted_tree_mults',0)
                comparisons[f'component_{i}']=a1['configurations']==L and sub['normalizer_float']>0 and a1['adds']+a1['mults']==recovered+global_ops
                var=[free[v] for v in c['variables']]
                aa=[var[v] for v in sub['conditioned']];bb=[var[v] for v in sub['independent']]
                z=next(z for z in maps if z['A']==aa and z['B']==bb)
                adds=L*(n+1)+len(target.intersection(aa))*L//2+len(target.intersection(bb))*L
                comparisons[f'split_{i}']=(a1['adds']==adds and a1['mults']==global_ops+recovered-adds and recovered==z['recovery'])
                records.append(dict(A=aa,B=bb,m=m1,n=n,global_ops=global_ops,recovery_ops=recovered,full_recovery_ops=full,
                    recovered_variables=len(a1.get('recovered_variables',c['variables'])),positive=sub['normalizer_float']>0,
                    max_label=sub['normalizer_exponent']+max(sub['numerator_exponents']),
                    **{k:a1.get(k) for k in ['adds','mults','configurations','tree_updates','omitted_tree_mults','native_allocation_bound_bytes',
                                      'recovery_adds','numerator_mults','suffix_mults','source_entries_validated','source_conversions_checked']},
                    phase_s={k:v for k,v in a1.items() if k.endswith('_s')}))
            comparisons['mass_components']=len(cs)==(2 if j['evidence']=='CUT' else 1)
            comparisons['demand']=sum(c['recovered_variables'] for c in records)==len(target)
            x.update(components=records,reconciled=comparisons)
        elif route=='promedas_portfolio':
            x.update(endpoints=m.get('work',{}).get('endpoint_operations'),methods=[p['method'] for p in m['portfolio_attempts']])
    return attempts

def verify(j,folder,inputs,root):
    d=load(folder/'result.json');probe=load(folder/'probe.json');qs=load(inputs/j['query'])
    fp,nf,free=digest(j,inputs/j['model'],qs)
    required=set(map(tuple,qs)); complete=probe['complete']
    assert len(required)==len(qs)==j['requested']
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
    for a in d['attempts']:
        assert a.get('outcome') not in ['CERTIFICATE_DEFECT','BINDING','ZERO_EVIDENCE']
        if a.get('worker_problem') or a.get('published'):
            assert a['worker_problem']==a['expected_problem']==fp and a['execution_plan_fingerprint']
            q=a['query_transport'];assert q['coordinates']==len(qs) and q['bytes']==trans and q['kind']=='owned-file'
            proj=a.get('worker_publication_projection')
            if proj:assert proj['validated_inventory_count']==free and proj['emitted_inventory_count']==len(qs)
            if a.get('worker_commit'):assert a['worker_commit']['binding']==d['binding'] and a['worker_commit']['query_problem']==fp
        assert not (a.get('cleanup_final') or {}).get('unresolved')
    primary=j['arm']!='preservation'
    if primary:
        if j['arm']=='calibration':
            rf=folder/'integer.json'
            ref=solve(j,inputs,False)
            rf.write_text(json.dumps(ref,sort_keys=True)+'\n')
        else:
            rf=root/'references'/('REF-'+j['case'])/'result.json';ref=load(rf)
            assert sha(rf)==load(rf.parent/'terminal.json')['result_sha256']
        assert ref['Z']>0 and ref['case']==j['case'] and all(sum(z)==ref['Z'] for z in ref['numerators'])
        truth={(v,s):(F(z,ref['Z']),)*2 for v,pair in enumerate(ref['numerators']) for s,z in enumerate(pair)}
    else:
        rf=root/'history'/(j['id']+'.reference.json');ref=load(rf)
        assert ref['outcome']=='ENCLOSED'
        truth={(a['variable'],a['state']):(F(a['lo']),F(a['hi'])) for a in ref['answers']}
    assert ref['binding']==d['binding'] and required<=truth.keys()
    eps=F('1/200');seen=set();pub=set();maxerr=F(0);maxwidth=F(0);maxrad=F(0);contained=0;labels=set();uncertain=[];bad=[]
    coordinates=[]
    for row in d['answers']:
        q=(row['variable'],row['state'])
        assert q[0]==row['var'] and all(type(x) is int for x in q) and q in required and q not in seen
        seen.add(q);label=row['guarantee']
        if label=='NOT_PUBLISHED':continue
        labels.add(label);pub.add(q)
        assert label in ('EXACT','DETERMINISTIC') and all(type(row[k]) is str for k in ('point','hi','lo'))
        lo,p,hi=(F(row[k]) for k in ('lo','point','hi'));rl,rh=truth[q]
        assert 0<=lo<=p<=hi<=1 and (label!='EXACT' or lo==hi)
        radius=max(p-lo,hi-p);err=max(abs(p-rl),abs(p-rh))
        maxerr=max(err,maxerr);maxwidth=max(maxwidth,hi-lo);maxrad=max(maxrad,radius)
        coordinates.append([*q,label,str(rl),str(rh),str(err),str(radius),lo<=rl<=rh<=hi,err<=eps,radius<=eps])
        if lo<=rl<=rh<=hi:contained+=1
        if err>eps:uncertain.append(q)
        if hi<rl or lo>rh or radius>eps or (primary and err>eps) or max(rl-p,p-rh)>eps:bad.append(q)
    (folder/'coordinates.json').write_text(json.dumps(dict(columns=['variable','state','guarantee','truth_lo','truth_hi','error_bound','radius','contains_whole','point_pass','radius_pass'],rows=coordinates),separators=(',',':'))+'\n')
    assert not bad and seen==required and len(pub)==d['published'] and complete==(pub==required)
    if pub:assert d['positive_mass_witness'] is True
    if primary:assert contained==len(pub)
    assert d['guarantee']==(('EXACT' if labels=={'EXACT'} else 'DETERMINISTIC') if complete else ('PARTIAL' if pub else 'NONE'))
    result=dict(status='UNRESOLVED' if uncertain else 'VALIDATED' if pub else 'NO_PUBLICATION',outcome=d['outcome'],complete=complete,
        requested=len(qs),published=len(pub),missing=sorted(required-pub),unresolved=uncertain,
        reference_kind='exact' if primary else 'independent FM36 interval',reference_sha256=sha(rf),reference_contained=contained,
        max_error_bound=str(maxerr),max_width=str(maxwidth),max_radius=str(maxrad),problem=fp,transport_bytes=trans,
        api_in_time=d['hard_deadline_respected'] and d['wall_s']<=j['inner'] and probe['api_call_s']<=j['inner'],
        ordered_inventory=[[r['variable'],r['state']] for r in d['answers']]==qs,execution=ex.get('fingerprint'))
    if not primary:
        assert 'method_choice' not in d['planning']
        result['fm38']=historical(d,load(root/'history'/(j['id']+'.fm38.json')))
        result['historical']=historical(d,load(root/'history'/(j['id']+'.candidate.json')))
        if j['id']=='A032-FOCUSED':result['repair']=historical(d,load(root/'history'/(j['id']+'.repair.json')))
    if complete:assert result['ordered_inventory']
    return result
