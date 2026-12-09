"""Receipt-only FM40 collation. Never import an inference or truth implementation."""
from collections import Counter,defaultdict
from fractions import Fraction
from hashlib import sha256
from pathlib import Path as P
import csv,sys,json,statistics
from phases import phases,API_KEYS,OWNED_KEYS
HERE=P(__file__).resolve().parent
DOC=HERE.parents[1]/'documentation/generalization40'
def read(f):return json.loads(f.read_text()) if f.is_file() else {}
def hashfile(f):return sha256(f.read_bytes()).hexdigest()
def write(f,x):f.write_text(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+'\n')
def flat(v):return json.dumps(v,sort_keys=True,separators=(',',':')) if isinstance(v,(list,dict)) else v
def table(f,rows):
    keys=list(dict.fromkeys(k for row in rows for k in row))
    with f.open('w',newline='') as out:
        w=csv.DictWriter(out,fieldnames=keys,lineterminator='\n');w.writeheader()
        for row in rows:w.writerow({k:flat(v) for k,v in row.items()})
def subset(d,fields):return {k:d.get(k) for k in fields.split()}
def reconcile(root,out):
    A=read(DOC/'FREEZE_A.json');B=read(DOC/'FREEZE_B.json')
    inventory=read(DOC/'INVENTORY.json')
    assert hashfile(DOC/'INVENTORY.json')==A['inventory']==B['inventory']
    for path,h in {**inventory['external'],**B['setups']}.items():assert hashfile(root/path)==h,path
    jobs=inventory['tests']+[read(p)['job'] for p in sorted(DOC.glob('AMENDMENT*.json'))]+inventory['evaluation']
    source=(root/'ledger.jsonl').read_bytes().splitlines(keepends=True)
    assert len(source)%4==0
    assert sha256(b''.join(source[:len(B['prefix'])*4])).hexdigest()==B['prefix_ledger']
    ledger=list(map(json.loads,source));used=0;observed={};owners=[];nfiles=0;previous=0
    for i in range(0,len(ledger),4):
        j=jobs[i//4];rid=j['id'];folder=root/'runs'/rid
        reserve,spawn,t,c=ledger[i:i+4]
        assert [r['kind'] for r in ledger[i:i+4]]==['RESERVE','SPAWNED','TERMINAL','CLOSE']
        assert all(r['id']==rid for r in ledger[i:i+4]) and read(folder/'job.json')==j
        assert t==dict(read(folder/'terminal.json'),kind='TERMINAL') and hashfile(folder/'terminal.json')==c['terminal_sha256']
        assert t['closed'] and t['leader_reaped'] and not any(t[k] for k in ['live_groups','live_descendants','postcheck_children','postcheck_live_groups'])
        assert t['prior_s']==reserve['prior_s']==used and c['covered'] and c['outer_ok']
        assert t['start']>previous and t['start']<spawn['at']<=t['exit_seen']<=t['cleanup_end']<=t['check_end']<=c['at']
        assert t['pid']==spawn['pid']==spawn['pgid'] and t['pid'] in t['groups']
        assert t['peak_including_owner_bytes']<=3072<<20
        assert c['through_terminal_s']<=t['debit_s'] and c['through_terminal_s']<=j['outer']==t['reserved_s']
        protected=[v for v in jobs[i//4+1:] if v['arm']!='test']
        assert reserve['protected_remaining_slots']==len(protected) and reserve['protected_remaining_s']==sum(v['outer'] for v in protected)
        assert t['config_sha256']==hashfile(folder/'job.json') and t['inventory_sha256']==A['inventory'] and t['installation_sha256']==A['installation']
        assert t['owner_sha256']==hashfile(HERE/'owner.py') and t['checker_sha256']==hashfile(HERE/'check.py')
        assert t['payload_sha256']==hashfile(HERE/('probe.py' if 'query' in j else 'payload.py'))
        assert t['cmd'][0]==read(root/'setup/identity.json')['python']
        if j['arm']!='test':assert t['commit']=='1c52a60385764b8b115aa784cf6cf94862e41f0f'
        assert t['hashes']=={str(p.relative_to(folder)):hashfile(p) for p in folder.rglob('*') if p.is_file() and p.name!='terminal.json'}
        nfiles+=len(t['hashes']);previous=c['at'];used+=t['debit_s']
        assert used==t['cumulative_s'] and used<=6000 and t['slot']<=98
        observed[rid]=(t,c)
        owners.append(dict(**subset(t,'slot id arm status prior_s reserved_s protected_remaining_s protected_remaining_slots debit_s cumulative_s start deadline utc end_utc child_tree_cpu_s owner_cpu_s peak_tree_rss_bytes peak_including_owner_bytes samples owner_pid pid groups pids killed rc closed commit'),owned_s=c['through_terminal_s'],terminal_sha256=c['terminal_sha256']))
    assert set(observed)=={p.name for p in (root/'runs').iterdir()}
    assert len(owners)<=len(jobs)<=98 and previous<=inventory['deadline_monotonic']
    table(out/'OWNERSHIP.csv',owners)
    totals={}
    for a in sorted({r['arm'] for r in owners}|{'all'}):
        group=[r for r in owners if a=='all' or r['arm']==a]
        totals[a]=dict(jobs=len(group),**{k:sum(r[k] for r in group) for k in ('owned_s','debit_s','reserved_s','child_tree_cpu_s','owner_cpu_s')},
            peak_bytes=max(r['peak_including_owner_bytes'] for r in group),peak_tree_bytes=max(r['peak_tree_rss_bytes'] for r in group))
    meta=dict(totals=totals,verified_job_files=nfiles,external_hashes=len(inventory['external']),setup_hashes=len(B['setups']),
        not_run=[j['id'] for j in jobs if j['id'] not in observed],last=owners[-1]['id'],killed=[r['id'] for r in owners if r['killed']],
        events=len(ledger),reservations=len(owners),closures=len(owners),ledger_sha256=hashfile(root/'ledger.jsonl'))
    write(out/'AUDIT.json',meta)
    return inventory['evaluation'],observed

def collect(root,out):
    jobs,observed=reconcile(root,out)
    obs=[];attempts=[];refs=[];dispatch=[];cases=[];matches=[];pres=[];cross=[]
    for j in jobs:
        rid=j['id'];folder=root/'runs'/rid
        t,cl=observed.get(rid,({},{}))
        base=dict(**subset(j,'id arm request_id case family m n p_quarters k scope repetition position sentinel requested'),slot=t.get('slot'),status=t.get('status','NOT_RUN'),owned_s=cl.get('through_terminal_s'))
        d=read(folder/'result.json')
        if j['arm']=='reference':
            refs.append(dict(**base,**subset(d,'Z Z_bits crosscheck read_and_condition_s enumeration_s work'),**j['binding'],result_sha256=t.get('result_sha256')))
            cases.append(dict(**subset(j,'case family m n p_quarters k edges cross_density density degrees degree_histogram components bipartite extra_edge source_entries model'),**j['binding']))
            continue
        w=read(folder/'work.json') or [];v=read(folder/'validation.json')
        mc=(d.get('planning') or {}).get('method_choice') or {};p=d.get('planning') or {}
        force=j.get('force');intended={'support':'native_exact','stream':'stream',None:'automatic'}[force]
        a=w[0] if w else {}
        unavail=read(folder/'unavailable.json')
        valid=v.get('status')=='VALIDATED'
        qualified=bool(valid and v['complete'] and v['api_in_time'] and cl['outer_ok'] and t['closed'] and t['status']=='COMPLETED')
        direct=qualified and len(w)==1 and (not force or a.get('route')==intended) and a.get('outcome')=='COMPLETE'
        reason=unavail.get('reason') or ('completed' if qualified else v.get('status') if v.get('complete') and not valid else
                'public deadline' if v.get('complete') and not v.get('api_in_time') else d.get('error') or d.get('outcome') or base['status'])
        row=dict(**base,**subset(j,'primary_index edges cross_density density source_entries seed inner outer query_sha256'),**j['binding'],
                 intended=intended,route=a.get('route'),instruction=a.get('instruction'),attempts=len(w),api_outcome=t.get('api_outcome'),
                 guarantee=d.get('guarantee'),complete=v.get('complete',False),validation=v.get('status'),validated_complete=qualified,
                 direct_success=direct,validated_coordinates=v.get('published',0) if valid else 0,published=d.get('published',0),
                 **subset(v,'reference_kind reference_sha256 reference_contained max_error_bound max_radius max_width api_in_time'),
                 max_error_float=float(Fraction(v['max_error_bound'])) if v.get('max_error_bound') else None,
                 max_radius_float=float(Fraction(v['max_radius'])) if v.get('max_radius') else None,
                 **subset(p,'binary_pairwise_bipartite pairwise_forest stream_native_admissible stream_work native_work stream_query_forecast_refusal forecast_refusal stream_native_memory_bytes'),
                 **subset(a,'planned_width planned_peak_bag planned_forward_rows planned_reverse_rows width peak_bag forward_rows reverse_rows numerator_rows context_only_rows configurations global_ops recovery_ops adds mults max_label source_read order_heuristic native_bytes_estimate precision_bits endpoints'),
                 instructions=[x.get('structural_route') for x in d.get('dispatch',[]) if x.get('backend')=='structural'],
                 **subset(t,'child_tree_cpu_s owner_cpu_s peak_tree_rss_bytes peak_including_owner_bytes'),
                 frontier_reason=reason,attempt_reason=a.get('reason'),all_work_checks=all(all(x['reconciled'].values()) for x in w) if w else None)
        if (folder/'probe.json').is_file():
            row.update(phases(j,folder,cl))
        row['independent_containment']='whole' if valid and row['reference_contained']==row['published'] else 'overlap_only_on_some' if valid else 'unresolved'
        row['whole_containment_unknown_coordinates']=row['published']-(row['reference_contained'] or 0)
        row['selector_eligible']=mc.get('status')=='PRICED'
        row['selector_reason']=mc.get('reason') or ('two admitted quotes' if mc.get('status')=='PRICED' else
            'odd cycle rules out bipartite streaming' if j['family']=='odd' else 'Promedas portfolio' if j['family']=='promedas' else 'outside comparison')
        if j['family'] in ('odd','bipartite') and d:
            assert p['pairwise_forest'] is False and p['hard_zero_entries']==0 and len(p['component_sizes'])==1
            native=p.get('native_forecast') or {}
            row['candidate_native_bytes']=native.get('native_bytes_estimate')
            row['candidate_order_rule']=native.get('order_heuristic')
            row['candidate_order']=native.get('order')
            row['candidate_stream_configuration_count']=sum(2**min(g) for g in p['bipartition_sizes']) if p.get('binary_pairwise_bipartite') else None
        if w and 'adds' in a:
            row['ops']=a['adds']+a['mults']
            assert row['ops']==a['global_ops']+a['recovery_ops']
            assert a['reconciled'] and all(a['reconciled'].values())
        for i,x in enumerate(w):
            attempts.append(dict(id=rid,index=i+1,**{k:val for k,val in x.items() if k not in ('schedule','stats','measured')},raw_work='runs/'+rid+'/work.json'))
        for i,x in enumerate(d.get('dispatch',[])):
            dispatch.append(dict(id=rid,index=i+1,**x))
        if j['arm']=='anchor':
            hist=v.get('fm39') or {}
            prior=read(root/'history'/(rid+'.reference.json'))
            lower=Fraction(prior['all_driver_weight'])*Fraction(prior['conditional_Z'][0]) if j['family']=='promedas' else Fraction(prior['Z'])
            assert lower>0 and prior['binding']==j['binding']
            hist['independent_mass_lower']=str(lower)
            pres.append(dict(id=rid,accepted=j['accepted_id'],qualified=qualified,**hist,reference_contained=v.get('reference_contained'),published=d.get('published')))
        if j['arm']=='primary':
            assert p.get('binary_pairwise_bipartite')==j['bipartite'] if d and p else True
            assert p.get('source_entries')==j['source_entries'] if d and p else True
        if v:
            ch=read(folder/'coordinates.json')
            assert ch['columns'][7:]==['contains_whole','point_pass','radius_pass']
            assert len(ch['rows'])==d['published']
            assert sum(r[7] is True for r in ch['rows'])==v['reference_contained']
            if valid:assert all(r[8] and r[9] for r in ch['rows'])
            if v['reference_kind']=='exact integer':assert v['reference_contained']==d['published']
        obs.append(row)
    write(out/'OBSERVATIONS.json',obs)
    for name,rows in [('OBSERVATIONS',obs),('PRIMARY',[r for r in obs if r['arm'] in ('primary','anchor')]),('DIAGNOSTICS',[r for r in obs if r['arm'] in ('forced','repeat')]),('REFERENCES',refs),('GRAPHS',cases),('ATTEMPTS',attempts),('DISPATCH',dispatch),('PRESERVATION',pres)]:
        table(out/(name+'.csv'),rows)
    return obs

def pairs(obs,out):
    pairs=[]
    for au in obs:
        if au['arm'] not in ['primary','repeat'] or au['k']!=8 or au['family']!='bipartite':continue
        arms={r['intended']:r for r in obs if (r['request_id'],r['repetition'])==(au['request_id'],au['repetition'])}
        assert set(arms)=={'automatic','stream','native_exact'}
        assert len({(c['model_sha256'],c['evidence_sha256'],c['query_sha256'],c.get('problem_fingerprint'),c['reference_sha256']) for c in arms.values() if c['validated_complete']})<=1
        row=subset(au,'request_id m p_quarters scope repetition route comparison position')
        row.update(complete_pair=all(r['direct_success'] for r in arms.values()),auto_id=au['id'])
        for intended,label in [('stream','stream'),('native_exact','contraction')]:
            c=arms[intended]
            row[label+'_id']=c['id']
            row[label+'_successful']=c['direct_success']
            row[label+'_forecast_s']=au.get(label+'_forecast_s')
            if c['direct_success'] and au.get(label+'_forecast_s') is not None:
                row[label+'_forecast_error_s']=au[label+'_forecast_s']-c['api_s']
        for clock in ('api','owned'):
            k=clock+'_s';row['auto_'+k]=au.get(k)
            candidates=[]
            for intended,label in [('stream','stream'),('native_exact','contraction')]:
                c=arms[intended];row[label+'_'+k]=c.get(k)
                if c['direct_success']:
                    candidates.append((c[k],label))
                    if au['validated_complete']:row['auto_minus_'+label+'_'+k]=au[k]-c[k]
            if candidates and au['validated_complete']:
                best,which=min(candidates)
                row['fastest_valid_'+clock]=which
                row['regret_'+k]=au[k]-best
                row['increase_'+clock]=au[k]/best-1
                row['flag_'+clock]=au[k]-best>.05 and au[k]>best*1.25
            if row['complete_pair']:
                row['stream_minus_contraction_'+k]=arms['stream'][k]-arms['native_exact'][k]
                row['selected_method_gap_'+k]=(arms[au['route']][k]-min(candidates)[0]) if au['route'] in arms else None
        pairs.append(row)
    table(out/'PAIRS.csv',pairs);write(out/'PAIRS.json',pairs)
    return pairs

def summarize(rows,pairs,out):
    fresh=[x for x in rows if x['arm']=='primary'];groups=[]
    for dim in ('family','m','p_quarters','k','scope','case'):
        for key in sorted({x[dim] for x in fresh}):
            subset_rows=[x for x in fresh if x[dim]==key]
            groups.append(dict(dimension=dim,value=key,requests=len(subset_rows),**{f:sum(x[f] for x in subset_rows) for f in ('complete','validated_complete','requested','published','validated_coordinates')},routes=dict(Counter(r.get('route') for r in subset_rows))))
    table(out/'COVERAGE.csv',groups)
    ladders=[]
    for arm,ps in [('bipartite',[1,3]),('odd',[3])]:
        for p in ps:
            for k in (2,8):
                for scope in ('ALL','FOCUSED'):
                    ladder=sorted([x for x in fresh if (x['family'],x['p_quarters'],x['k'],x['scope'])==(arm,p,k,scope)],key=lambda x:x['m'])
                    fail=next((x for x in ladder if not x['validated_complete']),None)
                    ladders.append(dict(family=arm,p_quarters=p,k=k,scope=scope,sizes=[x['n'] for x in ladder],
                        widths=[x.get('planned_width') for x in ladder],actual_routes=[x.get('route') for x in ladder],
                        first_failure=fail['request_id'] if fail else None,reason=fail['frontier_reason'] if fail else 'frontier not reached'))
    table(out/'FRONTIER.csv',ladders)
    sent=[]
    for pq in [1,3]:
        a=[x for x in pairs if x['m']==16 and x['scope']=='FOCUSED' and x['p_quarters']==pq]
        assert len(a)==3
        for arm in ('automatic','stream','native_exact'):
            z=[r for r in rows if r['sentinel'] and r['p_quarters']==pq and r['intended']==arm]
            assert sorted(x['position'] for x in z)==[1,2,3] and len({x.get('problem_fingerprint') for x in z if x['validated_complete']})<=1
            e=dict(p_quarters=pq,arm=arm,request_id=a[0]['request_id'],observations=len(z),direct_successes=sum(r['direct_success'] for r in z))
            if e['direct_successes']==3:
                for k in ('api_s','owned_s','kernel_s','adapter_host_s','stream_forecast_s','contraction_forecast_s','check_s','plan_s'):
                    e['median_'+k]=statistics.median(r[k] for r in z)
                for k in ('regret_api_s','regret_owned_s','stream_minus_contraction_api_s','stream_minus_contraction_owned_s'):
                    if arm=='automatic' and all(r['complete_pair'] for r in a):e['median_paired_'+k]=statistics.median(r[k] for r in a)
            sent.append(e)
    table(out/'SENTINELS.csv',sent)
    write(out/'CLOCKS.json',dict(owned_additive=OWNED_KEYS,api_additive=API_KEYS))
    flags={k:[r['id'] for r in rows if r.get(k) is False] for k in ('packet_ok','choice_ok','consumption_ok','dispatch_ok','api_partition_ok','owned_partition_ok','registration_ok','all_work_checks')}
    write(out/'CHECKS.json',flags)
    assert not any(flags.values()),flags
    print('Audit flags',flags)
    print('Calls',len(rows),'Primary',len(fresh),'Triplets',len(pairs),'Passed',sum(x['validated_complete'] for x in fresh))
if __name__=='__main__':
    root=P(sys.argv[1]).resolve()
    out=P(sys.argv[2]) if len(sys.argv)>2 else DOC/'analysis'
    out.mkdir(parents=True,exist_ok=True)
    rows=collect(root,out);summarize(rows,pairs(rows,out),out)
