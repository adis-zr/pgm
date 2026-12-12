"""Derive every table from the immutable receipts, without executing any engine."""
import sys,csv,math,io,statistics,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from design import *
import fieldcost,commoncost

def maybe(p):
    return read(p) if p.is_file() else None
def decimal(x):
    return None if x is None else float(F(x))
def monitor(run):
    if not run:return None
    return {k:run[k] for k in ('wall_s','user_s','system_s','supervisor_cpu_s','enclosing_s',
        'status','killed','samples','residual','peak_tree_rss_bytes','single_process_peak_bytes')}
def duration(x):
    return None if not x else x['user_s']+x['system_s']
def qsum(xs):
    xs=list(xs)
    if not xs or None in xs:return None
    return sum(xs)
def sumok(xs):
    xs=[x for x in xs if x is not None]
    return sum(xs) if xs else None
def table(rows):
    buf=io.StringIO()
    columns=list(dict.fromkeys(k for r in rows for k in r))
    w=csv.DictWriter(buf,fieldnames=columns,lineterminator='\n')
    w.writeheader()
    for r in rows:
        w.writerow({k:json.dumps(v,sort_keys=True,separators=(',',':')) if isinstance(v,(dict,list,tuple)) else v for k,v in r.items()})
    return buf.getvalue().encode()
def dumps(v):
    return (json.dumps(v,allow_nan=False,indent=2,sort_keys=True)+'\n').encode()
def model_summary(root):
    out={}
    for row in schedule():
        f=root/'primary'/row['slot']
        m=(maybe(f/'audit.out') or {}).get('model_stats')
        if m:
            n=row['n']; scale=m['mixed_scale']; name=row['stem']; src=root/'inputs'/(name+'.uai')
            out[name]=dict(stem=name,n=n,key=row['key'],strength=row['strength'],
                beta=row['strength']/100/math.sqrt(n-1),model_bytes=src.stat().st_size,sha256=sha(src),
                min_contrast=m['min_mixed_ticks']/scale,mean_contrast=decimal(m['mean_mixed_ticks'])/scale,
                max_contrast=m['max_mixed_ticks']/scale,contrast_tolerance=m['mixed_abs_error_ticks']/scale,
                edge_debit_fraction=decimal(m['edge_fraction']),factor_debit_fraction=decimal(m['positive_fraction']),
                max_ratio=decimal(m['max_range']),log2_sum=decimal(m['log2_sum_hi']),
                excess_bits=decimal(m['ceiling_extra_lo']),**m)
    return out
def collect(root,preview=False):
    if not preview:
        require(sha(root/'manifest.json')==read(root/'sealed.json')['manifest'] and
                tree(root/'primary')==read(root/'sealed.json')['files'],'raw seal')
    models=model_summary(root); summary=[]; ledgers={}; looks=[]; attempts=[]; warnings=[]; waterfalls=[]
    for item in schedule():
        n,k,arm=item['n'],item['K']//4,item['arm']
        slot=item['slot']; f=root/'primary'/slot
        m,q=[root/'inputs'/x for x in paths(item)]
        r=maybe(f/'call.json'); ar=maybe(f/'audit.json')
        a=maybe(f/'answer.json'); audit=maybe(f/'audit.out') or {}
        if not (f/'score.json').exists():
            summary.append(dict(**item,classification='interrupted' if (f/'start.json').exists() else 'unlaunched',automatic=False,field=False,coordinates=0))
            continue
        s=score(item,r,a,ar,audit)
        require(s==read(f/'score.json'),'score '+slot)
        model=models.get(item['stem'])
        x=commoncost.ledger(a,n,k,arm,m.stat().st_size,3,q.stat().st_size,
                (f/'answer.json').stat().st_size if a else None)
        w=fieldcost.ledger(n,k,a,arm=='current',stats=dict(audit,model_stats=model))
        z=fieldcost.audit_work(n,k,audit)
        a=a or {}
        wf=next(iter(w['attempts']),{}); fc=x['forecast']
        ans=a.get('answers',[])
        if audit.get('problem') and a.get('query_problem'):
            require(a['query_problem']['fingerprint']==audit['problem'],'problem hash')
        if fc['matches'] is False:warnings.append([slot,'opening formula'])
        if wf.get('discrepancies'):warnings.append([slot,wf['discrepancies']])
        if s['field']:
            va=audit['field_stats']
            require(wf['status']=='CERTIFIED' and wf['core']==4*n*wf['U']+(36*n*n+16*n*k)*wf['M']
                    and wf['words']==wf['U']+8*n*wf['M'] and wf['M_star']==va['proxy_M']
                    and wf['core_star']==va['proxy_products'] and wf['proxy']==va['proxy_continuous'],'cross-check '+slot)
        for look in wf.get('looks',[]):
            looks.append(dict(slot=slot,**look))
        if 'radius_waterfall' in wf:
            vals=wf['radius_waterfall']
            waterfalls.append(dict(slot=slot,n=n,k=k,key=item['key'],strength=item['strength'],
                                    **{x:decimal(y) for x,y in vals.items()}))
        cold=r['wall_s']; wall=a.get('wall_s'); body=x['totals']
        outer=cold-wall if wall is not None else None
        disjoint={'cold_outside_api':outer}
        for p in x['phases']:
            if p['name']!='attempts_s':disjoint[p['name']]=p['wall_s']
        disjoint.update(api_other=body['residual_s'],between_attempts=body['attempts_residual_s'])
        for t in x['attempts'] or []:disjoint[str(t['index'])+'_'+t['backend']]=t['wall_s']
        recon=qsum(disjoint.values())
        if recon is not None:require(abs(recon-cold)<1e-8,'time balance')
        combined=qsum([cold,(ar or {}).get('wall_s')])
        timings=dict(cold_partition_s=disjoint,reconciled_s=recon,cold_plus_audit_s=combined,
                     call=monitor(r),audit=monitor(ar))
        ledgers[slot]=dict(question=item,score=s,monitors=timings,common=x,field=w,offline=z,
                risk=a.get('risk_allocations'),producers=a.get('publication_sources'),
                problem=audit.get('problem'),answer_sha256=audit.get('answer_sha256'))
        bl=lg=None; js={}; reasons=[]; phases=[]
        for t,t0 in zip(x['attempts'] or [],a.get('attempts',[]),strict=True):
            backend=t['backend']; mech=t0.get('mechanism') or {}
            ref=mech.get('refusal') or {}
            j=mech.get('joint_field') or {}
            if j:js=j
            if t.get('block'):bl=t['block']
            if t.get('legacy'):lg=t['legacy']
            reason=(ref.get('reason') if isinstance(ref,dict) else str(ref)) or mech.get('termination') or t0.get('staged_candidate_rejected')
            if j.get('reason'):reasons.append(j['reason'])
            if reason:reasons.append(str(reason))
            phase=(t.get('last_phase') or {}).get('phase')
            if phase:phases.append(backend+'/'+phase)
            attempts.append(dict(slot=slot,attempt=t['index'],backend=backend,outcome=t['outcome'],
                accepted=t['accepted'],launched=t['launched'],phase=phase,wall_s=t['wall_s'],rss=t['rss_bytes'],
                risk=t['risk'],published=t['published'],field_status=j.get('status'),field_reason=j.get('reason'),
                reason=reason,controller_reason=t['reason'],supervisor=t['supervisor']['outcome'],
                worker_s=t['timing']['worker_wall_s'],worker_residual_s=t['timing']['worker_other_s'],
                outer_residual_s=t['timing']['outer_other_s'],checkpoint=t['checkpoint_recovery'],
                block_draws=(t.get('block') or {}).get('total_draws')))
        lim=wf.get('limiter') or {}; history=js.get('history') or []; mem=r['peak_tree_rss_bytes']
        lower=upper=None
        if s['field']:lower=upper=wf['core']
        elif js.get('refusal_kind')=='DEADLINE' and wf.get('U') and wf.get('M') and not js.get('radius_ticks'):
            # Unobserved future success only on continuation of this same trajectory.
            # No claim that the time window or precision would ever admit it.
            lower=next((v['cumulative_core'] for v in wf['looks'] if v['M']>=wf['M']
                       and (not history or v['M']>history[-1][0]) and v['positive_numerator']),None)
        prefix={key:wf.get(key) for key in ('branch','solves','B','ell','U','U_done','M','M_star','words','refill_bytes',
            'core','core_lower','core_upper','core_star','burn_share','native_state','opening_ratio','per_snapshot_core')}
        subtotal=(wf.get('measured_s') or {}).get('breakdown') or {}
        row=dict(**item,**s,outcome=a.get('outcome'),grade=a.get('guarantee'),published=a.get('published'),
            **(audit.get('grades') or {}),risk=a.get('risk_allocations'),audit=audit.get('status'),
            route=a.get('backend'),fallback=js.get('legacy_attempted'),field_status=js.get('status'),
            field_reason=js.get('reason'),attempts=[t['backend']+'/'+t['outcome'] for t in a.get('attempts',[])],
            last_phase=phases[-1] if phases else None,reasons=reasons,error=a.get('error'),
            planned=fc['planned'],launched=fc['launched'],forecast_matches=fc['matches'],
            opening_s=fc['opening_s'],available_s=fc['available_s'],workspace=fc['workspace_bytes'],
            combined=fc['combined_bytes'],n_values=x['source']['entries'],input_bytes=m.stat().st_size,
            margin=decimal(wf.get('margin')),support=decimal(wf.get('support')),eta=decimal(wf.get('eta')),
            local_cost=lim['cost_ticks']/2**40 if lim else None,diameter_quarter=lim['diameter_ticks']/2**42 if lim else None,
            proxy=decimal(wf.get('proxy')),success_core_lower=lower,success_core_upper=upper,**prefix,
            radius=decimal(audit.get('radius')),last_look=history[-1][0] if history else None,
            last_look_radius=history[-1][1]/2**40 if history else None,
            field_s=js.get('total_inside_s'),fold_s=subtotal.get('folding_and_coefficients'),
            gap_s=subtotal.get('gap_and_setup'),chain_s=subtotal.get('burn_integration_inversion'),
            legacy_method=((lg or {}).get('preflight') or {}).get('observed'),legacy_refusal=(lg or {}).get('refusal'),
            block_draws=(bl or {}).get('total_draws'),owned_s=wall,cold_s=cold,cpu_s=duration(r),
            cold_residual_s=outer,tree_bytes=mem,process_bytes=r['single_process_peak_bytes'],samples=r['samples'],
            supervisor_cpu_s=r['supervisor_cpu_s'],exit=r['status'],kill=r['killed'],residual=r['residual'],
            audit_s=(ar or {}).get('wall_s'),audit_cpu_s=duration(ar),audit_tree_bytes=(ar or {}).get('peak_tree_rss_bytes'),
            audit_process_bytes=(ar or {}).get('single_process_peak_bytes'),acquisition_plus_audit_s=combined)
        row.update(legacy_fallback_attempted=bool(js.get('legacy_attempted')) if js else None,
            field_delta=js.get('allocated_delta'),legacy_delta=js.get('legacy_delta'),
            burn_exponent=js.get('burn_exponent'),last_attempt=a['attempts'][-1]['backend'] if a.get('attempts') else None,
            last_attempt_phase=phase if a.get('attempts') else None,problem_digest=audit.get('problem'),
            model_sha256=sha(m),evidence_sha256=sha(Path(str(m)+'.evid')),query_sha256=sha(q),
            answer_sha256=sha(f/'answer.json') if a else None)
        if js:
            row['fallback']=row['legacy_fallback_attempted']
            row['margin_evidence']='verified publication' if s['field'] else 'runtime report'
            if not s['field'] and (root/'reconstruction_plan.json').exists():
                rf=root/'reconstruction'/('r'+item['stem'])/'audit.out'
                if rf.is_file():
                    matches=read(rf)['matches'][slot]
                    require(all(matches.values()),'reconstruction mismatch')
                    row['margin_evidence']='matched separate construction'
                elif item['scope']=='ALL':
                    partner=next(t for t in summary if t['arm']==arm and t['stem']==item['stem'] and t['scope']=='SINGLE')
                    if partner['field']:
                        other=read(root/'primary'/partner['slot']/'answer.json')['attempts'][0]['mechanism']['joint_field']
                        require(other['proof']==js['proof'] and partner['model_sha256']==row['model_sha256'],'shared witness summary')
                        row['margin_evidence']='matches verified same-model SINGLE proof summary'
        summary.append(row)
    return summary,models,ledgers,looks,attempts,warnings,waterfalls

def tables(root,preview=False):
    rows,models,ledgers,looks,attempts,warnings,water=collect(root,preview)
    index={(r['n'],r['key'],r['strength'],r['scope'],r['arm']):r for r in rows}
    pairs=[]; tests=[]; growth=[]; series=[]; subgroups=[]; ctrl=[]; recon={}
    for r in controls():
        f=root/'controls'/r['slot']; acq=read(f/'call.json'); au=maybe(f/'audit.out') or {}
        ctrl.append(dict(**r,call=monitor(acq),audit=monitor(maybe(f/'audit.json')),
                         work=fieldcost.audit_work(r['n'],1 if r['scope']=='SINGLE' else r['n'],au) if au else None,
                         trace=au.get('trace_audit'),tamper=au.get('tamper'),status=au.get('status'),
                         exact_max_error=(au.get('exact') or {}).get('max_error')))
    for r in (maybe(root/'reconstruction_plan.json') or {}).get('targets',[]):
        f=root/'reconstruction'/r['slot']
        a=maybe(f/'answer.json'); au=maybe(f/'audit.out') or {}
        rec=fieldcost.reconstruction(r['n'],r['n'],a,stats=dict(au.get('verified',{}),
                model_stats=models.get(r['stem']))) if a else None
        recon[r['stem']]=dict(score=maybe(f/'score.json'),call=monitor(maybe(f/'call.json')),
            audit=monitor(maybe(f/'audit.json')),replay=au,analytical_only=rec,
            audit_work=fieldcost.audit_work(r['n'],r['n'],dict(valid=True,field_stats=au.get('verified'))
                if au.get('verified',{}).get('eligible_edges') is not None else {}))
    def coords(x):
        if not x['coordinates']:return {}
        ans=read(root/'primary'/x['slot']/'answer.json')
        return {str(a['variable'])+'.'+str(a['state']):a['guarantee'] for a in ans['answers']
                if a['guarantee'] in dense.RANK}
    for r in rows:
        if r['arm']!='current':continue
        n,key,t,scope=r['n'],r['key'],r['strength'],r['scope']
        b=index[n,key,t,scope,'previous']; old=coords(b); new=coords(r)
        require(len(new)==r['coordinates'] and len(old)==b['coordinates'],'coordinate score')
        common=old.keys()&new.keys()
        matched=b['automatic'] and r['automatic']
        pairs.append(dict(n=n,key=key,strength=t,scope=scope,current=r['slot'],previous=b['slot'],
            first='current' if r['slot']<b['slot'] else 'previous',K=r['K'],current_status=r['classification'],
            previous_status=b['classification'],gain=r['automatic'] and not b['automatic'],
            loss=b['automatic'] and not r['automatic'],both=matched,coordinate_gains=len(new.keys()-old.keys()),
            coordinate_losses=len(old.keys()-new.keys()),weaker=sorted(z for z in common if dense.RANK[old[z]]<dense.RANK[new[z]]),
            stronger=sorted(z for z in common if dense.RANK[old[z]]>dense.RANK[new[z]]),
            grade_changes={z:old[z]+' -> '+new[z] for z in sorted(common) if old[z]!=new[z]},
            matched_wall_ratio=r['cold_s']/b['cold_s'] if matched else None))
        if t==75:
            h=index[n,key,80,scope,'current']
            p=order(r.get('core_star'),r.get('core_star'),h.get('core_star'),h.get('core_star'))
            obs=order(r.get('success_core_lower'),r.get('success_core_upper'),h.get('success_core_lower'),h.get('success_core_upper'))
            both=r['field'] and h['field']
            factor={}
            if r.get('proxy') and h.get('proxy'):
                factor=dict(eta_effect=r['eta']/h['eta'],support_effect=(1.5+2*h['support'])/(1.5+2*r['support']),
                            ell_effect=h['ell']/r['ell'],continuous_ratio=h['proxy']/r['proxy'])
                require(math.isclose(factor['eta_effect']*factor['support_effect']*factor['ell_effect'],factor['continuous_ratio']),'proxy decomposition')
            tests.append(dict(n=n,key=key,scope=scope,slot75=r['slot'],slot80=h['slot'],verified_pair=both,
                M_star75=r.get('M_star'),M_star80=h.get('M_star'),attained75=r.get('M') if r['field'] else None,
                attained80=h.get('M') if h['field'] else None,core_pred_75=r.get('core_star'),core_pred_80=h.get('core_star'),
                observed75=r.get('success_core_lower'),observed80=h.get('success_core_lower'),
                predicted=p,observed=obs,score=concord(p,obs),size_only=concord(0,obs),**factor))
        if n>32:
            low=index[n//2,key,t,scope,'current']
            both=low['field'] and r['field']
            data={}
            if both:
                for var in ('n_values','input_bytes','core','M','U','per_snapshot_core','tree_bytes','words','cold_s'):
                    data[var+'_ratio']=r[var]/low[var]
            growth.append(dict(key=key,strength=t,scope=scope,from_n=n//2,to_n=n,matched=both,
                    branch_from=low.get('branch'),branch_to=r.get('branch'),**data))
    for t,scope in itertools.product((75,80),('SINGLE','ALL')):
        d={'strength':t,'scope':scope};prefix=0;ok=True
        for n in (32,64,128):
            rr=[index[n,key,t,scope,'current'] for key in 'AB']
            d['field_'+str(n)]=sum(x['field'] for x in rr)
            ok=ok and d['field_'+str(n)]==2
            if ok:prefix=n
        series.append(dict(**d,prefix_through=prefix,all_six_verified=prefix==128))
    for n,arm,scope in itertools.product((32,64,128),PINS,('SINGLE','ALL')):
        g=[r for r in rows if r['n']==n and r['arm']==arm and r['scope']==scope]
        won=[r for r in g if r['field']]
        subgroups.append(dict(n=n,arm=arm,scope=scope,scheduled=len(g),requested=sum(r['K'] for r in g),
            automatic=sum(r['automatic'] for r in g),coordinates=sum(r['coordinates'] for r in g),
            field=len(won),median_success_core=statistics.median(x['core'] for x in won) if won else None,
            success_core_sum=qsum(x['core'] for x in won),
            **{z:qsum(r.get(z) for r in g) for z in ('cold_s','cpu_s','audit_s','acquisition_plus_audit_s')},
            peak_sampled_tree=max((r['tree_bytes'] for r in g if 'tree_bytes' in r),default=None)))
    result=dict(warnings=warnings,
                eligible_pairs=dict(collections.Counter(x['score'] for x in tests if x['verified_pair'])),
                all_pairs=dict(collections.Counter(x['score'] for x in tests)),series=series,
                pairs=len(pairs),gains=sum(p['gain'] for p in pairs),losses=sum(p['loss'] for p in pairs))
    for arm in PINS:
        rr=[r for r in rows if r['arm']==arm]; ww=[r for r in rr if r['field']]
        result[arm]=dict(automatic=sum(x['automatic'] for x in rr),field=len(ww),
            coordinates=sum(x['coordinates'] for x in rr),reported=sumok(x.get('published') for x in rr),
            classifications=dict(collections.Counter(x['classification'] for x in rr)),
            peak_tree=max((x['tree_bytes'] for x in rr if 'tree_bytes' in x),default=None),
            looks_exact=sum(x['M_star']==x['M'] for x in ww),
            **{name:qsum(x.get(name) for x in rr) for name in ('cold_s','owned_s','cpu_s','audit_s','audit_cpu_s','supervisor_cpu_s','acquisition_plus_audit_s')})
    from typed import unpack
    typed=[unpack(root,r,ledgers[r["slot"]]) for r in rows if r["slot"] in ledgers and (root/"primary"/r["slot"]/"answer.json").exists()]
    tab={'typed_work':typed,'calls':rows,'pairs':pairs,'growth':growth,'strength_test':tests,'series':series,
         'models':list(models.values()),'attempts':attempts,'looks':looks,'radius':water,'coverage':subgroups}
    return {k+'.csv':table(v) for k,v in tab.items()}|{'summary.json':dumps(result),'ledger.json':dumps(ledgers),
        'controls.json':dumps(ctrl),'reconstructions.json':dumps(recon)}
if __name__=='__main__':
    root,out=map(Path,sys.argv[1:3])
    files=tables(root,'--preview' in sys.argv)
    if '--check' in sys.argv:
        require(set(files)==set(tree(out)) and all((out/k).read_bytes()==v for k,v in files.items()),'table mismatch')
        print('Tables and ledgers match raw receipts')
    else:
        out.mkdir(exist_ok=True)
        for k,v in files.items():(out/k).write_bytes(v)
        print(files['summary.json'].decode())
