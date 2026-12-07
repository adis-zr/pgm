"""Post-freeze reporting only; never supplies inputs to inference."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import csv,json,math,statistics,hashlib,sys

ROOT=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parent

def read(p):return json.loads(Path(p).read_text())
def save(p,x):Path(p).write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def validate(t,d,ref,external=False):
    errors=[];unresolved=[];outside=[];disjoint=[];contained=0;pub={};maxerr=F(0)
    requested=set(map(tuple,t['queries']));refs={(r['variable'],r['state']):(F(r['lo']),F(r['hi'])) for r in ref.get('answers',[])}
    if d and d.get('binding')!=t['binding']:errors.append('source binding')
    if ref and ref.get('binding')!=t['binding']:errors.append('reference binding')
    if d.get('hard_deadline_respected') is False:errors.append('public late return')
    for r in d.get('answers',[]):
        if r.get('guarantee')=='NOT_PUBLISHED':continue
        q=(r['variable'],r['state'])
        if q not in requested or q in pub:errors.append('foreign/duplicate coordinate');continue
        pub[q]=r;p=F(r['point']);eps=F(t['epsilon'])
        if not external:
            lo,hi=F(r['lo']),F(r['hi'])
            if not 0<=lo<=p<=hi<=1 or max(p-lo,hi-p)>eps:errors.append('geometry')
            if r['guarantee'] not in ('EXACT','DETERMINISTIC'):errors.append('guarantee')
            if r['guarantee']=='EXACT' and lo!=hi:errors.append('false exact')
        if q not in refs:unresolved.append(q);continue
        rl,rh=refs[q];err=max(abs(p-rl),abs(p-rh));maxerr=max(maxerr,err)
        if not external:
            if lo>rh or hi<rl:disjoint.append(q)
            if lo<=rl<=rh<=hi:contained+=1
        if max(rl-p,p-rh,F(0))>eps:outside.append(q)
        elif err>eps:unresolved.append(q)
    if pub and not external and not d.get('positive_mass_witness'):errors.append('global positive mass')
    status='INVALID' if errors or (not external and (disjoint or outside)) else 'OUTSIDE' if outside else 'REFERENCE_UNRESOLVED' if unresolved else 'VALIDATED' if pub else 'NO_PUBLICATION'
    return dict(status=status,errors=sorted(set(errors)),published=len(pub),requested=len(requested),all_coordinates=set(pub)==requested,
                reference_unresolved=len(unresolved),outside=len(outside),disjoint=len(disjoint),reference_contained=contained,
                max_point_error_upper=str(maxerr),max_point_error_upper_float=float(maxerr),
                affected_coordinates={'unresolved':unresolved,'outside':outside,'disjoint':disjoint})

def audit():
    cfg=read(ROOT/'FREEZE.json');preds={r['id']:r for r in read(ROOT/'PREDICTIONS.json')};inv=read(ROOT/'INVENTORY.json')
    tasks={t['id']:t for t in inv['tasks']};receipts={r['job']['id']:r for r in map(json.loads,(ROOT/'LAUNCH_RECEIPTS.jsonl').read_text().splitlines())}
    rows=[];checks=[];attemptrows=[];last=0;budget_errors=[]
    for job in cfg['jobs']:
        folder=ROOT/'runs'/job['id'];t=tasks[job['task']];p=preds[job['task']];rec=receipts.get(job['id'],{});terminal=rec.get('terminal') or {}
        d=read(folder/'result.json') if (folder/'result.json').exists() else {}
        refpath=ROOT/'references'/t['name']/'result.json';ref=read(refpath) if refpath.exists() else {}
        refreceipts=ROOT/'references'/t['name']/'OWNED.jsonl'
        if refreceipts.exists():
            rs=[json.loads(x) for x in refreceipts.read_text().splitlines()];rr=next((x for x in reversed(rs) if x.get('kind')=='RECEIPT'),{})
            if not rr.get('natural_completion') or rr.get('cleanup_unresolved'):ref={}
        check=validate(t,d,ref,job['arm'] in ('JTREE','BP'));check['id']=job['id'];checks.append(check)
        if rec:
            launch=read(folder/'LAUNCH.json');reserve=launch['reservation']
            if abs(reserve['prior_owned_s']-last)>1e-6 or last+122>5400:budget_errors.append(job['id'])
            last+=rec['owned_wall_s']
            if abs(last-rec['cumulative_owned_s'])>1e-6:budget_errors.append(job['id'])
            if rec['result_sha256']!=(sha(folder/'result.json') if d else None):budget_errors.append(job['id']+': raw hash')
        closed=bool(terminal.get('group_empty_at_receipt') and not terminal.get('cleanup_unresolved') and not terminal.get('nested_groups_live_at_receipt'))
        natural=bool(terminal.get('natural_completion'))
        complete=(d.get('outcome')=='COMPLETE' and check['all_coordinates'] and natural and closed and d.get('wall_s',0)<=120 and terminal.get('wall_s',1e9)<=122)
        plan=d.get('planning',{}).get('promedas_portfolio',{});portfolio=[];work=[];methods=[];quoted=0;peakworkspace=0
        other=[]
        for a in d.get('attempts',[]):
            m=a.get('mechanism') or {}
            if m.get('route')=='promedas_portfolio':
                work.append(m.get('work',{}));portfolio+=m.get('portfolio_attempts',[])
                for v in m.get('portfolio_attempts',[]):
                    methods.append(v['method']);quoted+=v['declared_endpoints']
                    if sum(v['arithmetic'].values())!=v['endpoint_operations'] or v['endpoint_operations']>v['declared_endpoints']:check['errors'].append('endpoint ledger')
                    attemptrows.append(dict(id=job['id'],**v))
                peakworkspace=max(peakworkspace,m.get('projected_peak_bytes',0))
            else:
                other.append(dict(backend=a.get('backend'),outcome=a.get('outcome'),mechanism=m))
        actual=sum(w.get('endpoint_operations',0) for w in work) if work else None
        known=actual
        incomplete_spend=any(a.get('configuration',{}).get('promedas_portfolio') and not (a.get('mechanism') or {}).get('work') for a in d.get('attempts',[]))
        other_unquantified=any((a.get('mechanism') or {}).get('route')!='promedas_portfolio' and a.get('supervisor_create_time') is not None and not (a.get('mechanism') or {}).get('work') for a in d.get('attempts',[]))
        if not natural or incomplete_spend or other_unquantified:actual=None
        transport_failure=bool(d.get('attempts')) and all('Argument list too long' in (a.get('reason') or '') and 'no supervisor process' in a.get('cleanup_final',{}).get('note','') for a in d['attempts'])
        if transport_failure:actual=known=0
        quotes=plan.get('quotes',[]);q3=next((x for x in quotes if x['method']=='three'),{})
        if complete:limit='NONE'
        elif not rec:limit='INTERRUPTED_NO_CLOSURE' if (folder/'LAUNCH.json').exists() else 'UNRUN_OWNERSHIP_BLOCKED'
        elif transport_failure:limit='QUERY_TRANSPORT_E2BIG'
        elif not natural:limit='MEMORY_CENSORED' if 'MEM' in terminal.get('outcome','') else 'TIMEOUT_CENSORED'
        elif any(x.get('outcome')=='NUMERIC' for x in portfolio):limit='NUMERIC'
        elif q3.get('reason')=='MEMORY':limit='THREE_WORKSPACE_AFTER_RARE_WIDTH'
        elif portfolio and all(x.get('outcome') in ('UNCERTIFIED','PARTIAL') for x in portfolio):limit='CERTIFICATE_WIDTH'
        elif any(x.get('outcome')=='DEADLINE' for x in portfolio) or d.get('wall_s',0)>119:limit='EXECUTION_DEADLINE'
        elif job['arm'] in ('JTREE','BP') and d.get('outcome')=='REFUSED' and 'memory' in d.get('side',{}).get('reason','').lower():limit='MEMORY_REFUSED'
        elif job['arm'] in ('JTREE','BP'):limit=d.get('outcome',terminal.get('outcome','NO_RESULT'))
        else:limit=d.get('outcome',terminal.get('outcome','NO_RESULT'))
        published=[x for x in d.get('answers',[]) if x.get('guarantee')!='NOT_PUBLISHED']
        width=max((float(F(x['hi'])-F(x['lo'])) for x in published if 'hi' in x),default=None)
        visits=Counter()
        for a in portfolio:visits.update(a.get('visits',{}))
        row=dict(id=job['id'],cohort=job['cohort'],task=job['task'],model=t['name'],arm=job['arm'],profile=t['profile'],scope=t['scope'],R=t['R'],n=t['n'],S=t['S'],E=t['E'],L_Q=p['L_Q'],q=len(t['queries']),encoded_size=p['s']-1,
          predicted=p['category'],predicted_limit=p['first_limit_forecast'],forecast_s=p['timing_forecast_s'],raw_outcome=d.get('outcome'),complete=complete,
          validated_complete=complete and check['status']=='VALIDATED',accuracy_status=check['status'],published=len(published),limiting_mechanism=limit,
          planned_actions=plan.get('actions'),executed_methods=methods,actual_endpoints=actual,known_endpoint_subtotal=known,numerical_execution_started=False if transport_failure else bool(work),attempt_quote=quoted if portfolio else None,
          reserved_endpoints=plan.get('reserved_endpoints'),B=plan.get('endpoint_operation_bound'),failed_attempt_endpoints=sum(a['endpoint_operations'] for a in portfolio if a['outcome']!='COMPLETE'),
          planned_precision_bits=p['precision_bits'],actual_precision_bits=plan.get('precision_bits'),max_width=width,numerical_width_margin=None if width is None else .01-width,
          workspace_allowance_bytes=plan.get('workspace_bytes'),three_workspace_bytes=q3.get('workspace_bytes'),predicted_three_workspace_bytes=p['quotes']['three']['workspace_bytes'],three_admission=q3.get('reason'),projected_peak_bytes=peakworkspace or None,
          peak_rss_bytes=terminal.get('peak_tree_rss_bytes'),api_wall_s=d.get('wall_s'),owned_wall_s=rec.get('owned_wall_s'),closure=terminal.get('outcome'),natural=natural,owned_closed=closed,
          max_reference_error_upper=check['max_point_error_upper_float'],reference_unresolved=check['reference_unresolved'],reference_contained=check['reference_contained'],
          reference_conditional_Z=ref.get('conditional_Z'),source_retained_mass_lower=p['retained_mass_lower'],source_tail_bounds=p['tails'],visits=dict(visits),other_backend_units=other,
          raw_sha256=sha(folder/'result.json') if (folder/'result.json').exists() else None)
        rows.append(row)
    primary=[r for r in rows if r['cohort']=='primary']
    controls=[r for r in rows if r['cohort']=='control']
    comparisons=[r for r in rows if r['cohort']=='comparison']
    assert len(primary)==10 and len(controls)==4 and len(comparisons)==12
    oldroot=ROOT.parent/'fm36'
    if not oldroot.exists():oldroot=ROOT/'original'/'FM36'
    parity=[];transport=[];identity_errors=[]
    for job in cfg['jobs']:
        t=tasks[job['task']];folder=ROOT/'runs'/job['id']
        raw=read(folder/'result.json') if (folder/'result.json').exists() else {}
        oldtask=read(oldroot/'tasks'/(job['task']+'.json'))
        if {k:v for k,v in t.items() if k not in ('model','semantic')}!={k:v for k,v in oldtask.items() if k not in ('model','semantic')}:identity_errors.append(job['id']+': task')
        if sha(ROOT/'inputs'/Path(t['model']).name)!=t['binding']['model_sha256'] or sha(ROOT/'inputs'/(Path(t['model']).name+'.evid'))!=t['binding']['evidence_sha256']:identity_errors.append(job['id']+': source')
        if sha(ROOT/'inputs'/Path(t['semantic']).name)!=sha(oldroot/'inputs'/Path(oldtask['semantic']).name):identity_errors.append(job['id']+': semantic')
        if job['arm']=='candidate':
            payload=len(json.dumps(t['queries'],separators=(',',':')).encode())
            ats=[]
            for a in raw.get('attempts',[]):
                q=a.get('query_transport');launched=a.get('supervisor_create_time') is not None
                validated=a.get('worker_problem')==a.get('expected_problem') and a.get('worker_problem') is not None
                accepted=bool(a.get('accepted'))
                errors=[]
                if launched and (not q or q.get('kind')!='owned-file' or q.get('coordinates')!=len(t['queries']) or q.get('bytes')!=payload):errors.append('transport record')
                if accepted and not validated:errors.append('accepted without query binding')
                if 'Argument list too long' in (a.get('reason') or ''):errors.append('E2BIG')
                ats.append(dict(backend=a.get('backend'),outcome=a.get('outcome'),launched=launched,accepted=accepted,worker_query_binding=validated,transport=q,errors=errors))
            transport.append(dict(id=job['id'],payload_bytes=payload,queries=len(t['queries']),attempts=ats,errors=[e for a in ats for e in a['errors']],worker_binding_seen=any(a['worker_query_binding'] for a in ats)))
        if job['cohort']=='control':
            old=read(oldroot/'runs'/job['task']/'result.json')
            def numeric(d):
                return [dict(work=a['mechanism']['work'],attempts=a['mechanism']['portfolio_attempts']) for a in d.get('attempts',[]) if (a.get('mechanism') or {}).get('route')=='promedas_portfolio']
            equality={k:old.get(k)==raw.get(k) for k in ['outcome','answers','binding','query_problem','guarantee','positive_mass_witness','published','epsilon','delta','mode','seed','memory_mib','requested_budget_s']}
            equality['numerical_work_and_methods']=numeric(old)==numeric(raw)
            parity.append(dict(id=job['id'],original=job['task'],checks=equality,passed=all(equality.values())))
    frozen_errors=[name for name,h in cfg['files'].items() if sha(ROOT/name)!=h]
    prospective=read(ROOT/'PROSPECTIVE_SAVE.json')
    first_launch=read(ROOT/'runs'/cfg['jobs'][0]['id']/'LAUNCH.json')
    if not cfg['epoch']<prospective['epoch']<first_launch['epoch']:identity_errors.append('prospective save ordering')
    if prospective['freeze_sha256']!=sha(ROOT/'FREEZE.json'):identity_errors.append('prospective freeze identity')
    oldrows=read(oldroot/'analysis/ROWS.json')
    combined=[];replacements={r['task']:r for r in primary}
    for r in oldrows:
        if r['arm']!='candidate':continue
        selected=replacements.get(r['id'],r)
        combined.append(dict(task=r['id'],profile=r['profile'],R=r['R'],scope=r['scope'],source='FM36-R' if r['id'] in replacements else 'FM36 original',complete=selected['complete'],validated_complete=selected['validated_complete'],published=selected['published'],accuracy_status=selected['accuracy_status']))
    coverage={p:dict(requests=8,complete=sum(r['complete'] for r in combined if r['profile']==p),validated=sum(r['validated_complete'] for r in combined if r['profile']==p)) for p in 'ABCD'}
    joined={r['id']:r for r in oldrows if r['arm']=='candidate'}
    joined.update(replacements)
    savings=[]
    for name in ['A096','A128']:
        a,b=joined[name+'-FOCUSED'],joined[name+'-ALL']
        savings.append(dict(model=name,focused_source='original FM36',all_source='FM36-R',both_validated=a['validated_complete'] and b['validated_complete'],same_methods=a['executed_methods']==b['executed_methods'],focused_endpoints=a['actual_endpoints'],all_endpoints=b['actual_endpoints'],full_to_focused_endpoints=b['actual_endpoints']/a['actual_endpoints'] if a['actual_endpoints'] and b['actual_endpoints'] else None,focused_owned_s=a['owned_wall_s'],all_owned_s=b['owned_wall_s'],timing_caveat='Different campaigns and transport; not a matched timing intervention.'))
    summary=dict(primary_complete=sum(r['complete'] for r in primary),primary_validated_complete=sum(r['validated_complete'] for r in primary),primary_published=sum(r['published'] for r in primary),
        controls_complete=sum(r['complete'] for r in controls),controls_parity=all(r['passed'] for r in parity),comparisons_complete=sum(r['complete'] for r in comparisons),
        comparisons_validated_complete=sum(r['validated_complete'] for r in comparisons),comparison_outside=[r['id'] for r in comparisons if r['accuracy_status']=='OUTSIDE'],
        ordinary_owned_s=last,ordinary_closed_launches=len(receipts),all_owned_closed=all(r['owned_closed'] for r in rows),
        new_reference_calls=0,B32_reference_gap='OPEN',numerical_proof_gap='OPEN',
        budget_errors=budget_errors,identity_errors=identity_errors,frozen_errors=frozen_errors,
        transport_errors=[r['id'] for r in transport if r['errors']],transport_worker_binding_seen=sum(r['worker_binding_seen'] for r in transport),
        invalid=[c['id'] for c in checks if c['status']=='INVALID' or c['errors']],
        primary_endpoints_known=sum(r['known_endpoint_subtotal'] or 0 for r in primary),actual_work_unknown=[r['id'] for r in primary if r['actual_endpoints'] is None],
        combined_complete=sum(r['complete'] for r in combined),combined_validated_complete=sum(r['validated_complete'] for r in combined),combined_published=sum(r['published'] for r in combined),combined_coverage=coverage,
        combined_core_A_target=coverage['A']['validated']==8,combined_split_driver_above64=any(r['profile']=='C' and r['R']>64 and r['validated_complete'] for r in combined))
    out=ROOT/'analysis';out.mkdir(exist_ok=True)
    for name,data in [('ROWS',rows),('CHECKS',checks),('ATTEMPTS',attemptrows),('SUMMARY',summary),('CONTROL_PARITY',parity),('TRANSPORT',transport),('COMBINED',combined),('QUERY_SAVINGS',savings)]:save(out/(name+'.json'),data)
    fields=[k for k in rows[0] if k not in ('other_backend_units','source_tail_bounds','visits','reference_conditional_Z')]
    with (out/'RESULTS.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for r in rows:w.writerow({k:json.dumps(r[k]) if isinstance(r[k],(dict,list)) else r[k] for k in fields})
    with (out/'COMPARISONS.csv').open('w') as f:
        fs=['id','arm','model','status','accuracy_status','published','owned_wall_s','configuration'];w=csv.DictWriter(f,fieldnames=fs);w.writeheader()
        for r in comparisons:w.writerow(dict(id=r['id'],arm=r['arm'],model=r['model'],status='COMPLETE' if r['complete'] else r['limiting_mechanism'],accuracy_status=r['accuracy_status'],published=r['published'],owned_wall_s=r['owned_wall_s'],configuration=cfg['algorithms'].get(r['arm'],'pinned e6b865b public API')))
    print(json.dumps(summary,indent=2))

if __name__=='__main__':audit()
