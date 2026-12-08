"""Post-run collation only. Read immutable evidence, perform no inference."""
from pathlib import Path as P
import json,hashlib,csv,sys,collections,math
from fractions import Fraction as F
repo=P(__file__).resolve().parents[2]
doc=repo/'documentation/transfer38';out=doc/'analysis';out.mkdir(exist_ok=True)
root=P(sys.argv[1]).resolve()
def get(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(name,data):(out/name).write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')
def table(name,rows):
    with (out/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def hashobj(o):return hashlib.sha256(json.dumps(o,separators=(',',':'),sort_keys=True).encode()).hexdigest()
inv=get(doc/'INVENTORY.json');pred={p['id']:p for p in get(doc/'PREDICTIONS.json')}
events=[json.loads(l)for l in (root/'ledger.jsonl').read_text().splitlines()]
assert all(sha(root/k)==h for k,h in inv['external'].items())
assert len(events)==4*len(inv['jobs'])
clock=[];reference=[];grid=[];controls=[];phases=[];bindings=[];details=[];checks=[];prior=0;end=-1;groups=0;previous=None
for i,j in enumerate(inv['jobs']):
    key=j['id'];arm=j['arm'];folder=root/'runs'/key
    r=get(folder/'terminal.json');a,b,t,c=events[i*4:i*4+4]
    assert [u['kind'] for u in [a,b,t,c]]==['RESERVE','SPAWNED','TERMINAL','CLOSE'] and all(u['id']==key for u in [a,b,t,c])
    assert all(t[k]==v for k,v in r.items()) and all(t[k]==v for k,v in a.items() if k!='kind')
    assert r['commit']=='a8ff3c337f4b9ad4a795259f045af790d1a11755' and r['start']>end
    end=c['at'];assert c['terminal_sha256']==sha(folder/'terminal.json') and c['covered']
    assert c['through_terminal_s']<=j['outer'] and r['debit_s']==math.ceil(r['owned_s'])+1
    assert r['prior_s']==prior and r['reserved_s']==j['outer'] and prior+j['outer']+r['all_remaining_caps_s']<=3600
    prior+=r['debit_s'];assert prior==r['cumulative_s']
    assert r['closed'] and not r['killed'] and r['within_cap'] and r['rc']==0 and r['status']=='COMPLETED' and not r['stop']
    assert not any(r[z] for z in ['live_groups','live_descendants','postcheck_live_groups','postcheck_children'])
    assert sha(folder/'result.json')==r['result_sha256'] and get(folder/'job.json')==j
    assert all(sha(folder/k)==v for k,v in r['hashes'].items())
    assert r['inventory_sha256']==sha(doc/'INVENTORY.json') and r['payload_sha256']==sha(repo/'research/transfer38'/P(r['cmd'][3]).name)
    d=get(folder/'result.json')
    base=dict(slot=i+1,id=key,arm=arm,utc=r['utc'],status=r['status'],inner_s=j['inner'],outer_s=j['outer'],prior_s=r['prior_s'],
        protected_future_s=r['protected_remaining_s'],projected_with_all_remaining_s=r['prospective_s']+r['all_remaining_caps_s'],
        payload_and_close_s=r['cleanup_end']-r['start'],owned_s=c['through_terminal_s'],debit_s=r['debit_s'],cumulative_s=prior,
        peak_tree_bytes=r['peak_tree_rss_bytes'],peak_with_owner_bytes=r['peak_including_owner_bytes'],samples=r['samples'],
        groups=len(r['groups']),absent=r['closed'],result_sha256=r['result_sha256'],terminal_sha256=c['terminal_sha256'])
    clock.append(base)
    if arm=='diagnostic':
        put('TINY.json',d);continue
    if arm=='reference':
        reference.append(dict(case=j['case'],exact_Z=d['Z'],Z_bits=d['Z_bits'],transform_bits=d['max_transform_bits'],
            integer_transform_mults=d['transform_mults'],integer_transform_adds=d['transform_adds'],states=d['column_states'],
            original_coordinates=2*j['n'],owned_s=base['owned_s'],peak_tree_bytes=base['peak_tree_bytes'],sha256=r['result_sha256']))
        continue
    probe=get(folder/'probe.json');ch=get(folder/'validation.json');w=get(folder/'work.json');checks.append(dict(id=key,**ch))
    assert ch['ordered_inventory'] and ch['api_in_time'] and ch['complete'] and ch['status']=='VALIDATED'
    assert len(w)==len(d['attempts'])==1
    a=d['attempts'][0];m=a['mechanism'];u=w[0];receipt=a['supervisor_receipt']
    regs=list(map(json.loads,(folder/'registrations/groups.jsonl').read_text().splitlines()))
    assert len(regs)==1 and regs[0]['pgid'] in r['groups'] and regs[0]['parent_jid']==key
    assert receipt['natural_completion'] and receipt['group_empty_at_receipt'] and not receipt['cleanup_unresolved']
    assert not receipt['nested_groups_live_at_receipt'] and a['cleanup_final']['receipt_established']
    assert receipt['pgid']==regs[0]['pgid'] and a['accepted'] and a['outcome']=='COMPLETE'
    groups+=1
    bind=dict(id=key,**j['binding'],query_sha256=j['query_sha256'],query_problem=ch['problem'],plan=ch['execution'],
        attempt_plan=a['execution_plan_fingerprint'],worker=a['worker_problem'],transport_bytes=ch['transport_bytes'],
        full_checked=a['worker_publication_projection']['validated_inventory_count'],published=ch['published'],
        installed=probe['installation'],receipt=receipt['outcome'],ordered=ch['ordered_inventory'],result_sha256=r['result_sha256'])
    bindings.append(bind)
    ph=dict(id=key,owned_s=base['owned_s'],to_launch_s=r['launch_at']-r['start'],startup_and_bind_s=probe['api_start']-r['launch_at'],
          api_call_s=probe['api_call_s'],api_record_s=d['wall_s'],copy_s=probe['copy_s'],json_output_s=probe['serialization_s'],
          exit_and_reap_s=r['cleanup_end']-probe['output_written'],check_s=r['check_end']-r['cleanup_end'],
          hash_and_receipt_s=c['at']-r['check_end'],probe_output_bytes=(folder/'result.json').stat().st_size,
          **{'api_'+k:v for k,v in d['phase_timings'].items()},
          **{'inspection_'+k+'_s':v['wall_s'] for k,v in d['planning'].get('inspection_resources',{}).get('stages',{}).items()},
          **{'worker_'+k:v for k,v in a['worker_timings'].items()},attempt_s=a['wall_s'],worker_wall_s=a['worker_wall_s'],
          supervisor_s=receipt['wall_s'],worker_rss_bytes=receipt['peak_tree_rss_bytes'],tree_rss_bytes=base['peak_tree_bytes'])
    assert abs(sum(ph[z] for z in ('to_launch_s','startup_and_bind_s','api_call_s','copy_s','json_output_s','exit_and_reap_s','check_s','hash_and_receipt_s'))-ph['owned_s'])<1e-7
    phases.append(ph)
    row=dict(slot=i+1,id=key,scope=j['scope'],outcome=d['outcome'],complete=ch['complete'],accuracy=ch['status'],validated=ch['published']-len(ch['unresolved']),
        requested=j['requested'],reference_contained=ch['reference_contained'],max_error_upper=float(F(ch['max_error_bound'])),max_width=float(F(ch['max_width'])),
        guarantee=d['guarantee'],positive=d['positive_mass_witness'],attempts=len(w),route=u['route'],api_s=probe['api_call_s'],owned_s=base['owned_s'],
        peak_tree_bytes=base['peak_tree_bytes'],peak_with_owner_bytes=base['peak_with_owner_bytes'],query_bytes=ch['transport_bytes'],
        source_bytes=d['planning']['source_bytes'],source_entries=d['planning']['source_entries'],descriptor_bytes=d['query_problem']['descriptor_charge_bytes'],
        executable_metadata_bytes=d['execution_plan']['metadata_bytes'])
    if arm=='preservation':
        hist=ch['historical'];assert not hist['different_numbers'] and all(hist[k] for k in ['same_set','same_guarantees','same_answers','same_descriptor','same_precision','same_path_and_work'])
        if 'repair' in ch:assert ch['repair']['same_answers'] and ch['repair']['same_path_and_work']
        controls.append(dict(**row,historical=j['historical']['source'],precision_bits=d['planning']['promedas_portfolio']['precision_bits'],
            endpoints=u['endpoints'],methods=' then '.join(u['methods']),prior_identical_answers=hist['same_answers'],same_work=hist['same_path_and_work'],
            baseline_sha256=sha(root/'history'/(key+'.candidate.json')),reference_sha256=ch['reference_sha256']));continue
    assert u['reconciled'] and all(u['reconciled'].values())
    pre=pred[key];meta=d['planning'];forecast=meta['physical_volume'];stats=m['stats']
    row.update(shape=str(j['H'])+'x'+str(j['W']),n=j['n'],kappa=j['k'],evidence=j['evidence'],case=j['case'],free=j['n']-len(j['observed']),
        actual_components=len(meta['component_sizes']),component_sizes='+'.join(map(str,meta['component_sizes'])),pair_edges=meta['simple_edges'],
        predicted_route=pre['expected_first'],projected_contraction_F=forecast.get('full_sum_product',forecast['sum_product']),
        projected_contraction_units=forecast['sum_product'],projected_native_bytes=forecast['native_bytes_estimate'],
        projected_stream_units=pre['projected_stream_units'] if meta['stream_native_admissible'] else None,
        refinement=forecast['order_refinement']['status'],refinement_reason=forecast['order_refinement'].get('kind'),
        max_reference_bits=next(z['Z_bits'] for z in reference if z['case']==j['case']))
    assert row['predicted_route']==row['route'] and row['reference_contained']==row['requested']
    if 'schedule' in u:
        z=u['schedule'];ct=u['measured'];p=pre['contraction']['min' if u['order_heuristic']=='min_product' else 'fill']
        assert all(z[k]==v for k,v in p.items())
        row.update(order=u['order_heuristic'],order_sha256=hashobj(z['order']),width=z['width'],max_bag=z['peak_bag'],forward_rows=ct['forward_rows'],
            reverse_rows=ct['reverse_rows'],numerator_rows=ct['numerator_rows'],context_rows=ct['context_only_rows'],root_count=z['roots'],
            context_roots=z['demanded_roots'],global_ops=z['forward_add']+z['forward_mul']+z['root_mul'],recovery_ops=z['reverse_add']+z['reverse_mul'],
            adds=ct['additions'],mults=ct['multiplications'],heap_peak_bytes=ct['peak_logical_bytes'],heap_exit_bytes=ct['logical_bytes_at_exit'],
            kernel_label_K=u['max_label'],scalar_checks=u['cancelled'],read_entries=u['source_read'],semantic_sha256=u['semantic'],physical_sha256=u['physical'])
        ph.update({'native_'+k:v for k,v in u['phase_s'].items()})
        row.update(global_adds=z['forward_add'],global_mults=z['forward_mul']+z['root_mul'],
            recovery_adds=z['reverse_add'],recovery_mults=z['reverse_mul'])
        if j['evidence']=='CUT':
            for side,cmp in [('left',lambda c:c<j['W']//2),('right',lambda c:c>j['W']//2)]:
                items=[it for it in z['buckets'] if cmp(it['v']%j['W'])]
                row[side+'_forward']=sum(x['B'] for x in items);row[side+'_reverse']=sum(x['B'] for x in items if x['reverse'])
    else:
        comp=u['components'];sums=lambda k:sum(x[k] for x in comp)
        assert all(x['configs']==y['configurations'] and x['recovery']==y['recovery_ops'] and x['global_legacy']==y['global_ops']+y['omitted_tree_mults'] for x,y in zip(pre['stream'],comp,strict=True))
        row.update(configurations=sums('configurations'),global_ops=sums('global_ops'),recovery_ops=sums('recovery_ops'),
            adds=sums('adds'),mults=sums('mults'),tree_updates=sums('tree_updates'),omitted_tree_mults=sums('omitted_tree_mults'),
            kernel_label_K=max(x['max_label'] for x in comp),scalar_checks=stats['reduction']['scalar_factors_cancelled'],
            read_entries=stats['reduction']['source_entries_read'],stream_working_bound_bytes=max(x['native_allocation_bound_bytes']for x in comp))
        # Partition already reported arithmetic, independently by operation type.
        # A selected conditioned bit is one on half the configurations.
        # Every independent sum and Z needs one global add per configuration.
        ga=gm=ra=rm=0
        selected={v for v,s in get(doc/'fixtures'/j['query'])}
        for projected,observed in zip(pre['stream'],comp,strict=True):
            L=observed['configurations']
            gadd=(observed['n']+1)*L
            radd=len(selected.intersection(projected['A']))*(L//2)+len(selected.intersection(projected['B']))*L
            gmul=observed['global_ops']-gadd
            rmul=projected['recovery']-radd
            assert gadd+radd==observed['adds'] and gmul+rmul==observed['mults']
            if observed['recovery_adds'] is not None:
                assert radd==observed['recovery_adds'] and rmul==observed['numerator_mults']+observed['suffix_mults']
            ga+=gadd;gm+=gmul;ra+=radd;rm+=rmul
        row.update(global_adds=ga,global_mults=gm,recovery_adds=ra,recovery_mults=rm)
        ph.update(stream_split_inclusive_s=stats['split_s'],stream_reduction_s=stats['reduction']['elapsed_s'])
        for k in comp[0]['phase_s']:ph['stream_components_'+k]=sum(x['phase_s'][k] for x in comp)
    assert row['adds']==row['global_adds']+row['recovery_adds']
    assert row['mults']==row['global_mults']+row['recovery_mults']
    row['native_ops']=row['adds']+row['mults']
    assert row['read_entries']==row['source_entries'] and row['global_ops']+row['recovery_ops']==row['native_ops']
    assert row['scalar_checks']==(2*j['H']-1 if j['observed'] else 0)
    grid.append(row)
    details.append(dict(id=key,chosen=a['reason'],dispatch=d['dispatch'],costs=ph,observed=u,forecast=forecast,stream=meta.get('stream_query_forecast')))
query=[];condition=[]
for case in inv['cases']:
    a,b=[next(x for x in grid if x['case']==case['case'] and x['scope']==scope) for scope in ('ALL','FOCUSED')]
    assert a['global_ops']==b['global_ops'] and a.get('order_sha256')==b.get('order_sha256')
    query.append(dict(case=case['case'],route=a['route'],same_order=a.get('order_sha256')==b.get('order_sha256') if a.get('order') else None,
        global_ops=a['global_ops'],all_recovery=a['recovery_ops'],focused_recovery=b['recovery_ops'],saved_recovery=a['recovery_ops']-b['recovery_ops'],
        all_reverse_rows=a.get('reverse_rows'),focused_reverse_rows=b.get('reverse_rows'),forward_rows=a.get('forward_rows'),
        stream_configurations=a.get('configurations'),all_native=a['native_ops'],focused_native=b['native_ops']))
for a in grid:
    if a['evidence']!='NONE':continue
    b=next(x for x in grid if x['evidence']=='CUT' and all(x[k]==a[k] for k in ('scope','n','kappa')))
    condition.append(dict(shape=a['shape'],kappa=a['kappa'],scope=a['scope'],none_route=a['route'],cut_route=b['route'],
        none_configs=a.get('configurations'),cut_configs=b.get('configurations'),none_max_bag=a.get('max_bag'),cut_max_bag=b.get('max_bag'),
        none_forward=a.get('forward_rows'),cut_forward=b.get('forward_rows'),none_ops=a['native_ops'],cut_ops=b['native_ops'],change_ops=b['native_ops']-a['native_ops']))
assert len(grid)==24 and len(query)==len(condition)==12 and len(controls)==4 and all(q['saved_recovery']>0 for q in query)
for name,rows in [('OBSERVATORY',grid),('QUERY_PAIRS',query),('EVIDENCE_PAIRS',condition),('PRESERVATION',controls),('OWNERSHIP',clock),('REFERENCES',reference),('PHASES',phases),('BINDING',bindings)]:
    table(name+'.csv',rows)
put('CHECKS.json',checks);put('PLANS.json',details)
summary=dict(freeze=t['commit'],jobs=len(clock),registered_workers=groups,closed=sum(x['absent'] for x in clock),reserved_s=sum(x['outer_s'] for x in clock),
    debit_s=prior,actual_s=sum(x['owned_s']for x in clock),peak_tree_bytes=max(x['peak_tree_bytes']for x in clock),peak_including_owner=max(x['peak_with_owner_bytes']for x in clock),
    arm={k:dict(count=len(g),actual_s=sum(x['owned_s']for x in g),debit_s=sum(x['debit_s'] for x in g))for k in ['diagnostic','reference','primary','preservation']for g in [[x for x in clock if x['arm']==k]]},
    grid={k:dict(requests=len(g),validated=sum(x['validated']for x in g),max_error=max(x['max_error_upper']for x in g),max_width=max(x['max_width']for x in g),
        min_api=min(x['api_s']for x in g),max_api=max(x['api_s']for x in g),min_owned=min(x['owned_s']for x in g),max_owned=max(x['owned_s']for x in g),max_tree=max(x['peak_tree_bytes']for x in g))
        for k in ['NONE','CUT','both'] for g in [[x for x in grid if x['evidence']==k or k=='both']]},
    validation_failures=[],unrun=[],unresolved_grid=[],refusals=[],amendments=[],other_attempts=0,
    controls=sum(x['validated'] for x in controls),control_intervals_contained=sum(x['reference_contained'] for x in controls),
    refinements=dict(collections.Counter(x['refinement'] for x in grid)),predicted_routes=sum(x['route']==x['predicted_route'] for x in grid),
    verdicts=dict(VALIDITY='PASS',PRESERVATION='PASS',PUBLIC_COVERAGE='PASS',CONDITIONING_TRANSFER='PASS',QUERY_WORK_TRANSFER='PASS',THEORY_SCOPE='CONDITIONAL_FINITE_REGIME'))
put('SUMMARY.json',summary);print(json.dumps(summary,indent=2))
