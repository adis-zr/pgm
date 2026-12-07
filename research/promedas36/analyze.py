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
        if not natural or incomplete_spend:actual=None
        transport_failure=bool(d.get('attempts')) and all('Argument list too long' in a.get('reason','') and 'no supervisor process' in a.get('cleanup_final',{}).get('note','') for a in d['attempts'])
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
        elif job['arm'] in ('JTREE','BP'):limit=d.get('outcome',terminal.get('outcome','NO_RESULT'))
        else:limit=d.get('outcome',terminal.get('outcome','NO_RESULT'))
        published=[x for x in d.get('answers',[]) if x.get('guarantee')!='NOT_PUBLISHED']
        width=max((float(F(x['hi'])-F(x['lo'])) for x in published if 'hi' in x),default=None)
        visits=Counter()
        for a in portfolio:visits.update(a.get('visits',{}))
        row=dict(id=job['id'],model=t['name'],arm=job['arm'],profile=t['profile'],scope=t['scope'],R=t['R'],n=t['n'],S=t['S'],E=t['E'],L_Q=p['L_Q'],q=len(t['queries']),encoded_size=p['s']-1,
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
    primary=[r for r in rows if r['arm']=='candidate'];comparison=[r for r in rows if r['arm']!='candidate']
    assert len(primary)==32 and len(comparison)==12
    coverage={prof:dict(requests=8,complete=sum(r['complete'] for r in primary if r['profile']==prof),validated_complete=sum(r['validated_complete'] for r in primary if r['profile']==prof),published=sum(r['published'] for r in primary if r['profile']==prof),requested=sum(r['q'] for r in primary if r['profile']==prof)) for prof in 'ABCD'}
    savings=[]
    for m in inv['models']:
        pair={r['scope']:r for r in primary if r['model']==m['name']};a,b=pair['FOCUSED'],pair['ALL']
        savings.append(dict(model=m['name'],profile=m['profile'],R=m['R'],same_methods=a['executed_methods']==b['executed_methods'],both_complete=a['complete'] and b['complete'],both_validated=a['validated_complete'] and b['validated_complete'],
            full_to_focused_endpoints=b['actual_endpoints']/a['actual_endpoints'] if a['actual_endpoints'] and b['actual_endpoints'] else None,
            full_to_focused_time=b['owned_wall_s']/a['owned_wall_s'] if a['owned_wall_s'] and b['owned_wall_s'] else None,
            focused_methods=a['executed_methods'],all_methods=b['executed_methods'],focused_L=a['L_Q'],all_L=b['L_Q'],focused_q=a['q'],all_q=b['q']))
    reference_receipts=[json.loads(l) for l in (ROOT/'REFERENCE_RECEIPTS.jsonl').read_text().splitlines()]
    reference_errors=[];reference_spent=0
    for r in reference_receipts:
        name=r['job']['id'];launch=read(ROOT/'references'/name/'LAUNCH.json');term=r['terminal']
        if abs(launch['reservation']['prior_owned_s']-reference_spent)>1e-6 or reference_spent+110>1800:reference_errors.append(name+': reservation')
        reference_spent+=r['owned_wall_s']
        if abs(reference_spent-r['cumulative_owned_s'])>1e-6 or term['wall_s']>110:reference_errors.append(name+': accounting')
        if r['result_sha256']!=sha(ROOT/'references'/name/'result.json'):reference_errors.append(name+': hash')
    summary=dict(coverage=coverage,core_A=coverage['A']['validated_complete']==8,core_C=any(r['profile']=='C' and r['R']>64 and r['validated_complete'] for r in primary),
        core_target=coverage['A']['validated_complete']==8 and any(r['profile']=='C' and r['R']>64 and r['validated_complete'] for r in primary),
        primary_complete=sum(r['complete'] for r in primary),primary_validated_complete=sum(r['validated_complete'] for r in primary),primary_published=sum(r['published'] for r in primary),
        ordinary_owned_s=sum(r['owned_wall_s'] for r in receipts.values()),reference_owned_s=sum(r['owned_wall_s'] for r in reference_receipts),budget_errors=budget_errors,reference_errors=reference_errors,
        ordinary_closed_launches=len(receipts),ordinary_started_launches=sum((ROOT/'runs'/r['id']/'LAUNCH.json').exists() for r in rows),
        all_owned_closed=all(r['owned_closed'] for r in rows if (ROOT/'runs'/r['id']/'LAUNCH.json').exists()),
        reference_all_owned_closed=all(r['terminal'].get('group_empty_at_receipt') and not r['terminal'].get('cleanup_unresolved') for r in reference_receipts),
        invalid=[c['id'] for c in checks if c['status']=='INVALID' or c['errors']],
        prediction_completion_errors=[r['id'] for r in primary if r['owned_closed'] and (r['predicted']=='COMPLETE_EXPECTED')!=r['complete']],
        prediction_not_tested=[r['id'] for r in primary if not r['owned_closed']],
        primary_endpoints_known=sum(r['actual_endpoints'] or 0 for r in primary),actual_work_unknown=[r['id'] for r in primary if r['actual_endpoints'] is None])
    out=ROOT/'analysis';out.mkdir(exist_ok=True)
    for name,data in [('ROWS',rows),('CHECKS',checks),('ATTEMPTS',attemptrows),('QUERY_SAVINGS',savings),('SUMMARY',summary)]:save(out/(name+'.json'),data)
    fields=[k for k in rows[0] if k not in ('other_backend_units','source_tail_bounds','visits','reference_conditional_Z')]
    with (out/'RESULTS.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for r in rows:w.writerow({k:json.dumps(r[k]) if isinstance(r[k],(dict,list)) else r[k] for k in fields})
    with (out/'COMPARISONS.csv').open('w') as f:
        fs=['id','arm','model','scope','status','published','owned_wall_s','configuration']
        w=csv.DictWriter(f,fieldnames=fs);w.writeheader()
        for r in comparison:
            w.writerow(dict(id=r['id'],arm=r['arm'],model=r['model'],scope=r['scope'],status=r['limiting_mechanism'],published=r['published'],owned_wall_s=r['owned_wall_s'],configuration=cfg['algorithms'].get(r['arm'],'pinned e6b865b installed public API')))
    print(json.dumps(summary,indent=2))

if __name__=='__main__':audit()
