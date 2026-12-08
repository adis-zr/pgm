"""Read-only collation of frozen receipts, no production or inference imports.
Usage: python research/methodchoice39/analyze.py /path/to/extracted/fm39
"""
from pathlib import Path
from fractions import Fraction as F
from statistics import median,mean
from collections import Counter
import zipfile
import csv,sys,hashlib,json,math,xml.etree.ElementTree as ET

root=Path(sys.argv[1]).resolve()
repo=Path(__file__).resolve().parents[2]
doc=repo/'documentation/methodchoice39'
out=doc/'analysis';out.mkdir(exist_ok=True)
def read(p):return json.loads(p.read_text())
def lines(p):return [json.loads(x) for x in p.read_text().splitlines()]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def put(name,obj):(out/(name+'.json')).write_text(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n')
def table(name,rows):
    with (out/(name+'.csv')).open('w',newline='') as f:
        w=csv.DictWriter(f,list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def same(x,y):return math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-7)
def ms(t):return t*1000
def choice_key(g):return (g['request_id'],g['rep'],g['side'])
def test_results():
    def collect(k):
        p=root/'runs'/k/'tests.xml';x=ET.parse(p)
        return {(n.get('classname'),n.get('name')):next((t for t in ('error','failure','skipped') if n.find(t) is not None),'pass') for n in x.iter('testcase')}
    main=collect('TEST-repository')
    combined=dict(main)
    optional={(r['classname'],r['name']) for r in read(repo/'documentation/promedas35/OPTIONAL_EXCLUSIONS.json')}
    extra=collect('TEST-supplement');prior=collect('TEST-base-attribution')
    for k,v in extra.items():
        if k in combined and combined[k]=='pass':assert v=='pass'
        combined[k]=v
    rows=[dict(classname=k[0],test=k[1],repository=main.get(k),supplement=extra.get(k),base_probe=prior.get(k),
                applicable=k not in optional,final=combined[k]) for k in sorted(combined)]
    table('TEST_NODES',rows)
    assert {k for k,v in combined.items() if v=='skipped'}==optional
    return dict(full=dict(Counter(main.values())),supplement=dict(Counter(extra.values())),union=dict(Counter(combined.values())),
        base_attribution=dict(Counter(prior.values())),remaining=[r for r in rows if r['applicable'] and r['final']!='pass'])
def envelope(j,f,r,c):
    ch=read(f/'validation.json');d=read(f/'result.json');p=read(f/'probe.json');w=read(f/'work.json')
    assert ch['published']==d['published'] and ch['requested']==j['requested']
    assert len(read(f/'coordinates.json')['rows'])==d['published']
    owned=c['through_terminal_s']
    phases=dict(bind_s=r['launch_at']-r['start'],start_s=p['api_start']-r['launch_at'],api_s=p['api_call_s'],
        copy_s=p['copy_s'],write_s=p['serialization_s'],exit_reap_s=r['cleanup_end']-p['output_written'],
        check_s=r['check_end']-r['cleanup_end'],hash_terminal_s=c['at']-r['check_end'])
    assert same(sum(phases.values()),owned) and min(phases.values())>=0
    nested=d['phase_timings']
    a=d['attempts'][0];t=a['worker_timings'];u=w[0]
    kernel=u.get('phase_s',{}).get('kernel_s',sum(x['phase_s']['execution_s'] for x in u.get('components',[])))
    other=sum(v for k,v in t.items() if k not in ('adapter_s','source_parse_s'))
    inner=dict(api_shell_s=p['api_call_s']-d['wall_s'],inspect_s=nested['inspection_s'],problem_s=nested['query_problem_s'],
               plan_s=nested['planning_s'],startup_supervise_cleanup_s=nested['attempts_s']-sum(t.values()),
               worker_parse_s=t['source_parse_s'],adapter_non_kernel_s=t['adapter_s']-kernel,kernel_s=kernel,
               transport_checkpoint_normalization_s=other,controller_publication_s=nested['publication_s'],
               controller_other_s=d['wall_s']-sum(nested.values()))
    assert same(sum(inner.values()),p['api_call_s']) and min(inner.values())>=-1e-7
    assert len(d['attempts'])==len(w)==1
    receipt=a['supervisor_receipt'];reg,=lines(f/'registrations/groups.jsonl')
    assert reg['parent_jid']==j['id'] and reg['pgid']==receipt['pgid'] and reg['pgid'] in r['groups']
    assert receipt['natural_completion'] and receipt['group_empty_at_receipt'] and not receipt['cleanup_unresolved']
    assert not receipt['nested_groups_live_at_receipt'] and a['cleanup_final']['receipt_established']
    assert a['worker_commit']['worker_pid']==reg['pid'] and a['worker_commit']['structural_route']==a['structural_route']
    assert d['query_problem']['fingerprint']==a['worker_problem']==ch['problem']
    assert a['expected_problem']==ch['problem'] and a['accepted'] and a['delta']=='0'
    assert ch['transport_bytes']==a['query_transport']['bytes']
    assert ch['ordered_inventory'] and ch['reference_sha256']
    meta=d['planning'];mc=meta.get('method_choice',{})
    assert len(d['dispatch'])==d['execution_plan']['attempts']
    assert [x['attempted'] for x in d['dispatch']]==[True]+[False]*(len(d['dispatch'])-1)
    assert d['dispatch'][0]['planning_evidence']==a['planning_evidence']
    for i,x in enumerate(d['dispatch']):
        ev=x['planning_evidence']
        assert ev['problem_fingerprint']==ch['problem']
        routes.append(dict(id=j['id'],position=i,backend=x['backend'],instruction=x['structural_route'],
            reason=x['reason'],prospective_delta=ev['prospective_delta'],attempted=x['attempted'],
            skip_reason=x['skip_reason'],allowance_fraction=x['allowance_fraction'],plan=ch['execution'],
            attempt=a['execution_plan_fingerprint'] if i==0 else None))
    if mc:
        assert [x['structural_route'] for x in d['dispatch'][:2]]==[mc['selected'],'stream' if mc['selected']=='support' else 'support']
        assert [x['backend'] for x in d['dispatch']]==['structural','structural','block','quotient']
        for x in d['dispatch'][:2]:
            ev=x['planning_evidence'];q=mc['quotes'][x['structural_route']]
            assert ev['prospective_delta']=='0' and all(ev['forecasts'][k]==v for k,v in q.items())
    valid=all([ch['complete'],ch['api_in_time'],ch['status']=='VALIDATED',r['within_cap'],c['outer_ok'],ch['published']==j['requested']])
    base=dict(slot=r['slot'],id=j['id'],request_id=j.get('request_id',j['id']),arm=j['arm'],side=j['installation'],
              rep=j.get('repetition'),first=j.get('first'),target=j.get('target'),scope=j['scope'],route=u['route'],
              outcome=d['outcome'],guarantee=d['guarantee'],requested=j['requested'],published=d['published'],valid=valid,
              positive=d['positive_mass_witness'],whole=ch['reference_contained'],max_point_error=float(F(ch['max_error_bound'])),
              max_radius=float(F(ch['max_radius'])),max_width=float(F(ch['max_width'])),api_s=p['api_call_s'],owned_s=owned,
              tree_cpu_s=r['child_tree_cpu_s'],owner_cpu_s=r['owner_cpu_s'],tree_peak_bytes=r['peak_tree_rss_bytes'],
              peak_with_owner_bytes=r['peak_including_owner_bytes'],source_entries=meta['source_entries'],source_bytes=meta['source_bytes'],
              problem_bytes=d['query_problem']['descriptor_charge_bytes'],plan_bytes=d['execution_plan']['metadata_bytes'],
              output_bytes=(f/'result.json').stat().st_size,query_bytes=ch['transport_bytes'],attempts=len(w),
              comparison=mc.get('status','OUTSIDE'),optional_cost_s=mc.get('construction_s',0))
    clock=dict(id=j['id'],owned_s=owned,**phases)
    inside=dict(id=j['id'],api_s=p['api_call_s'],**inner)
    bind=dict(id=j['id'],**j['binding'],queries=j['query_sha256'],truth=ch['reference_sha256'],coordinates=sha(f/'coordinates.json'),
              answers=sha(f/'result.json'),inventory_ordered=ch['ordered_inventory'],problem=ch['problem'],plan=ch['execution'],
              attempt=a['execution_plan_fingerprint'],worker_problem=a['worker_problem'],worker_pid=reg['pid'],choice=mc.get('id'),
              full_checked=a['worker_publication_projection']['validated_inventory_count'],installed=p['installation'])
    return base,clock,inside,bind,d,a,u,mc,ch

def packet(j,f,a,bind):
    instruction={k:a[k] for k in ('backend','reason','allowance_fraction','structural_route','configuration','planning_evidence') if k in a}
    expected=dict(schema='pgm.execution-plan/1',problem=bind['problem'],policy='automatic',instruction=instruction)
    assert digest(expected)==bind['attempt'],j['id']
    registration,=(f/'registrations').glob('api-*.jsonl')
    cmd=lines(registration)[0]['cmd']
    assert cmd[cmd.index('--expected-problem')+1]==bind['problem']
    assert cmd[cmd.index('--structural-route')+1]==a['structural_route']
    assert cmd[cmd.index('--attempt-nonce')+1]==a['attempt_nonce']==a['worker_commit']['attempt_nonce']
    if '--execution-plan' in cmd:
        raw=json.loads(cmd[cmd.index('--execution-plan')+1])
        assert raw['fingerprint']==bind['attempt'] and json.loads(raw['body'])==expected
        bind['packet']='inline verified'
    else:
        assert '--execution-plan-file' in cmd
        bind['packet']='file, reconstructed digest'
    inputs={'primary':repo/'documentation/transfer38/fixtures','preservation':root/'controls','calibration':doc/'calibration'}[j['arm']]
    model=inputs/j['model']
    assert sha(model)==bind['model_sha256'] and sha(Path(str(model)+'.evid'))==bind['evidence_sha256']
    assert sha(inputs/j['query'])==j['query_sha256']
    rf=(root/'references'/('REF-'+j['case'])/'result.json' if j['arm']=='primary' else
        root/'history'/(j['id']+'.reference.json') if j['arm']=='preservation' else f/'integer.json')
    assert sha(rf)==bind['truth']
    assert all(x[8] and x[9] and (j['arm']=='preservation' or x[7]) for x in read(f/'coordinates.json')['rows'])

def work(j,g,u,cs):
    assert u['reconciled'] and all(u['reconciled'].values())
    g.update(H=j['H'],W=j['W'],k=j['k'],evidence=j['evidence'],source_read=u['source_read'],cancelled=u['cancelled'])
    assert g['source_read']==g['source_entries']
    if u['route']=='stream':
        components=u['components']
        for i,c in enumerate(components):
            cs.append(dict(id=j['id'],component=i,method='stream',variables=len(c['A'])+len(c['B']),
                configurations=c['configurations'],global_ops=c['global_ops'],recovery_ops=c['recovery_ops'],
                positive=c['positive'],skipped_tree_mults=c['omitted_tree_mults'],kernel_s=c['phase_s']['execution_s']))
        g.update({k:sum(c[k] for c in components) for k in ['adds','mults','configurations','global_ops','recovery_ops','omitted_tree_mults']})
        g['stream_allocation_bound_max']=max(c['native_allocation_bound_bytes'] for c in components)
    else:
        assert u['route']=='native_exact' and u['selected']=='identity_native'
        s=u['schedule'];ct=u['measured']
        g.update({k:s[k] for k in ['adds','mults','forward','reverse','numerator_rows','context_only_rows','width','peak_bag']})
        g.update(global_ops=s['forward_add']+s['forward_mul']+s['root_mul'],recovery_ops=s['reverse_add']+s['reverse_mul'],
            peak_logical_bytes=ct['peak_logical_bytes'],native_bytes_estimate=u['native_bytes_estimate'],physical=u['physical'],
            semantic=u['semantic'],order_hash=digest(s['order']))
        for side in (['left','right'] if j['evidence']=='CUT' else ['whole']):
            bags=[x for x in s['buckets'] if side=='whole' or ('left' if x['v']%j['W']<j['W']//2 else 'right')==side]
            partial=dict(forward=sum(x['B'] for x in bags),reverse=sum(x['B'] for x in bags if x['reverse']))
            cs.append(dict(id=j['id'],component=side,method='contraction',variables=len(bags),**partial))
            g.update({side+'_'+k:v for k,v in partial.items()})
        assert sum(x['B'] for x in s['buckets'])==s['forward']
    g.update(ops=g['adds']+g['mults'])
    assert g['ops']==g['global_ops']+g['recovery_ops']

def price(j,g,d,a,u,mc):
    if not mc:return
    assert mc['status']=='PRICED' and mc['construction_s']<=mc['time_limit_s'] and mc['estimated_bytes']<=mc['byte_limit']
    assert j['installation']=='candidate' and j['arm']=='primary'
    n=d['planning']['native_forecast'];chosen=mc['selected'];qs=mc['quotes']
    assert digest(dict(selected=chosen,order=n['order'],mask=n.get('query_variables'),quotes=qs))==mc['id']==a['configuration']['choice_id']
    assert chosen==min(('stream','support'),key=lambda k:qs[k]['remaining_seconds'])==a['structural_route']
    assert a['configuration']['complete_cost']==qs[chosen] and d['execution_plan']['attempts']>=2
    if chosen=='support':
        assert u['route']=='native_exact' and a['configuration']['native_exact']['identity']==n
        assert n['order']==u['schedule']['order'] and n.get('query_variables')==a['mechanism']['certificate'].get('query_variables')
        assert [qs[chosen][k] for k in ('global_units','recovery_units')]==[g['forward'],g['reverse']]
    else:assert u['route']=='stream'
    for key,q in qs.items():
        assert q['calibration']==frozen['fit'] and q['fixed_overhead_included']
        assert same(q['remaining_seconds'],sum(q['phases_seconds'].values()))
        assert same(mc['total_api_s'][key],mc['paid_controller_s']+mc['api_shell_estimate_s']+q['remaining_seconds'])
    g.update(choice_id=mc['id'],choice=chosen,estimate_bytes=mc['estimated_bytes'],forecast_api_s=mc['total_api_s'][chosen],
             stream_forecast_s=mc['total_api_s']['stream'],contraction_forecast_s=mc['total_api_s']['support'])

def collate():
    ledger=root/'ledger.jsonl';log=lines(ledger)
    order=(inv['calibration']+inv['tests']+[read(doc/('AMENDMENT-0%d.json'%i))['job'] for i in [1,2]]+inv['evaluation'])
    assert len(log)==len(order)*4 and len(order)<=100
    assert [j['id'] for j in order[13:]]==frozen['order']
    assert hashlib.sha256(b''.join(ledger.read_bytes().splitlines(keepends=True)[:52])).hexdigest()==frozen['ledger_prefix_sha256']
    assert all(sha(root/k)==v for k,v in inv['external'].items())
    for name in ['base','candidate','tests']:
        workdir=root/'setup'/name;ident=read(workdir/'identity.json')
        assert sha(workdir/'deps.json')==ident['dependencies'] and sha(workdir/'env.json')==ident['env']
        assert sha(workdir/'build.json')==ident['build']
        assert all(sha(workdir/'native-cache'/k)==v for k,v in ident['native'].items())
        if name!='tests':assert sha(workdir/'identity.json')==frozen['installs'][name]
        wheel,=workdir.glob('*.whl')
        assert sha(wheel)==ident['wheel_sha256']
        with zipfile.ZipFile(wheel) as z:
            assert {k[4:]:hashlib.sha256(z.read(k)).hexdigest() for k in z.namelist() if k.startswith('pgm/')}==ident['files']
        if name=='candidate':
            assert all(sha(repo/'src/pgm'/k)==h for k,h in ident['files'].items())
    for k in ('protocol','contract'):
        assert sha(doc/('PROTOCOL.md' if k=='protocol' else 'CONTRACT.txt'))==frozen[k]
    assert sha(doc/'INVENTORY.json')==frozen['inventory'] and sha(doc/'FIT.json')==frozen['fit']
    firstB=(root/'setup/freezeB').read_text().splitlines()[0]
    paid=0;last=0;hashed=0
    for slot,j in enumerate(order,1):
        res,sp,term,c=events=log[4*(slot-1):4*slot]
        assert [x['kind'] for x in events]==['RESERVE','SPAWNED','TERMINAL','CLOSE']
        assert all(x['id']==j['id'] for x in events)
        f=root/'runs'/j['id'];r=read(f/'terminal.json')
        assert j==read(f/'job.json') and r=={k:v for k,v in term.items() if k!='kind'}
        assert sha(f/'terminal.json')==c['terminal_sha256'] and sha(f/'job.json')==r['config_sha256']
        assert r['inventory_sha256']==frozen['inventory']
        assert r['checker_sha256']==sha(repo/'research/methodchoice39/check.py')
        assert r['installation_sha256']==sha(root/'setup'/j['installation']/'identity.json')
        assert r['env_sha256']==sha(root/'setup'/j['installation']/'env.json')
        if slot>13:assert r['owner_sha256']==sha(repo/'research/methodchoice39/owner.py')
        if slot==9:assert r['fit_sha256']==frozen['fit']
        assert all(r[k]==v for k,v in res.items() if k!='kind')
        for k,v in r['hashes'].items():assert sha(f/k)==v,(f,k)
        hashed+=len(r['hashes'])
        assert r['closed'] and r['leader_reaped'] and not r['stop'] and r['within_cap'] and c['outer_ok'] and c['covered']
        assert not any(r[k] for k in ('killed','live_descendants','live_groups','postcheck_children','postcheck_live_groups'))
        assert r['slot']==slot and res['prior_s']==paid and res['reserved_s']==j['outer']
        assert res['prospective_s']==paid+j['outer'] and res['prospective_s']+res['protected_remaining_s']<=4800
        assert slot+res['protected_remaining_slots']<=100 and r['peak_including_owner_bytes']<=3072<<20
        assert last<=r['start']<=r['launch_at']<=sp['at']<=r['cleanup_end']<=r['check_end']<=r['end']<=c['at']<=r['deadline']
        assert same(c['at']-r['start'],c['through_terminal_s']) and r['pid']==sp['pid'] and sp['pgid'] in r['groups']
        assert c['through_terminal_s']<=r['debit_s'] and r['debit_s']==math.ceil(r['owned_s'])+1
        paid+=r['debit_s'];last=c['at'];assert r['cumulative_s']==paid
        if slot>13:
            assert r['commit']==firstB and r['installation_sha256']==frozen['installs'][j['installation']]
            assert r['payload_sha256']==sha(repo/'research/transfer38/probe.py')
        if slot<=8:assert r['commit']==frozen['freeze_A'][0] and r['payload_sha256']==read(doc/'FIT.json')['diagnostic_sha256']
        jobs.append(dict(**{k:r[k] for k in ('slot','id','arm','status','rc','prior_s','reserved_s','protected_remaining_s',
            'debit_s','cumulative_s','start','pid','samples','child_tree_cpu_s','owner_cpu_s','peak_tree_rss_bytes','peak_including_owner_bytes',
            'closed','commit','payload_sha256','owner_sha256','installation_sha256')},through_terminal_s=c['through_terminal_s'],finish=c['at'],
            groups=len(r['groups']),registered_pids=len(r['pids']),terminal_sha256=c['terminal_sha256']))
        if j['arm'] not in ('primary','preservation','calibration'):continue
        g,clock,inside,bind,d,a,u,mc,ch=envelope(j,f,r,c)
        assert g['valid'] and g['positive'] and not ch['unresolved'] and not ch['missing']
        packet(j,f,a,bind);clocks.append(clock);internals.append(inside);bindings.append(bind)
        if j['arm']=='preservation':
            # No separate kernel timer is available in these portfolios.
            inside['adapter_unsplit_s']=inside.pop('adapter_non_kernel_s')
            del inside['kernel_s']
        if j['arm']=='preservation':
            assert not mc and u['route']=='promedas_portfolio'
            g.update(methods='/'.join(u['methods']),endpoints=u['endpoints'],precision=d['planning']['promedas_portfolio']['precision_bits'])
            for key in ('fm38','historical','repair'):
                if key in ch:
                    for k,v in ch[key].items():
                        if k.startswith('same_'):assert v;g[key+'_'+k]=v
            controls.append(g)
        else:
            work(j,g,u,components);price(j,g,d,a,u,mc)
            g['kernel_s']=inside['kernel_s'];g['adapter_host_s']=inside['adapter_non_kernel_s']
            g['full_checked']=bind['full_checked']
            if j['arm']=='calibration':cal.append(g)
            else:
                grid.append(g)
                if mc:decisions[g['id']]=mc
    for rec in read(doc/'FIT.json')['receipts']:
        for key in ('result','work','probe'):
            assert sha(root/'runs'/rec['id']/(key+'.json'))==rec[key+'_sha256']
    return hashed

inv=read(doc/'INVENTORY.json');frozen=read(doc/'FREEZE_B.json')
routes=[];jobs=[];grid=[];cal=[];controls=[];clocks=[];internals=[];bindings=[];components=[];decisions={}
hashed=collate()
tests=test_results();put('TESTS',tests)
for name,data in [('OWNERSHIP',jobs),('BINDINGS',bindings),('OBSERVATORY',grid),('CALIBRATION',cal),
                  ('CONTROLS',controls),('API_PHASES',internals),('OWNED_PHASES',clocks),('COMPONENTS',components),('DISPATCH',routes)]:table(name,data)
print(tests)

# The tested installations do not share a controller. Only the chosen-route error
# is direct. The rejected route has the candidate's common price and the
# separately observed incumbent call, never a second run in the candidate.
def pair_rows():
    lookup={choice_key(g):g for g in grid}
    ins={k['id']:k for k in internals};outer={k['id']:k for k in clocks}
    for b in sorted((g for g in grid if g['side']=='base'),key=lambda z:z['slot']):
        c=lookup[b['request_id'],b['rep'],'candidate'];key=c['request_id']
        assert b['first']==c['first']==('base' if b['slot']<c['slot'] else 'candidate')
        assert abs(b['slot']-c['slot'])==1 and b['requested']==c['requested']
        assert all(b[k]==c[k] for k in ('requested','published','positive','scope','guarantee','source_read','cancelled'))
        tb=ins[b['id']];tc=ins[c['id']]
        row=dict(request_id=key,rep=c['rep'],target=c['target'],first=c['first'],base_id=b['id'],candidate_id=c['id'],
                 base_slot=b['slot'],candidate_slot=c['slot'],requested=c['requested'],base_answers=b['published'],candidate_answers=c['published'],
                 both_valid=b['valid'] and c['valid'],base_route=b['route'],candidate_route=c['route'],changed=b['route']!=c['route'],
                 base_ops=b['ops'],candidate_ops=c['ops'],base_global=b['global_ops'],candidate_global=c['global_ops'],
                 base_recovery=b['recovery_ops'],candidate_recovery=c['recovery_ops'],source_read=c['source_read'],
                 comparison=c['comparison'],construction_ms=ms(c['optional_cost_s']))
        for col in ['api','owned','kernel','adapter_host']:
            x,y=b[col+'_s'],c[col+'_s']
            row.update({'base_'+col+'_ms':ms(x),'candidate_'+col+'_ms':ms(y),'delta_'+col+'_ms':ms(x-y)})
        row.update(owned_growth_pct=100*(c['owned_s']/b['owned_s']-1),
                off_target_flag=not b['target'] and c['owned_s']>1.25*b['owned_s'] and c['owned_s']-b['owned_s']>.05)
        phase=dict(request_id=key,rep=c['rep'],first=c['first'],target=c['target'])
        for t in tb:
            if t not in ('id','api_s'):phase['delta_'+t[:-2]+'_ms']=ms(tb[t]-tc[t])
        for t in outer[b['id']]:
            if t not in ('id','owned_s','api_s'):phase['delta_outer_'+t[:-2]+'_ms']=ms(outer[b['id']][t]-outer[c['id']][t])
        assert same(sum(v for k,v in phase.items() if k.startswith('delta_')),row['delta_owned_ms'])
        deltas.append(phase);pairs.append(row)
        if c['id'] not in decisions:
            assert not row['changed'] and b['ops']==c['ops']
            continue
        mc=decisions[c['id']]
        for name,q in mc['quotes'].items():
            selected=(name==mc['selected']);obs=c if selected else b
            assert obs['route']==({'stream':'stream','support':'native_exact'}[name])
            if name=='stream':
                assert q['global_units']==obs['global_ops']+obs['omitted_tree_mults'] and q['recovery_units']==obs['recovery_ops']
            p=q['phases_seconds'];pred=mc['total_api_s'][name]
            kernel=p['global_kernel']+p['recovery_kernel']
            t=ins[obs['id']]
            host=p['preparation_enclosure'];io=t['transport_checkpoint_normalization_s']+t['controller_publication_s']
            observed_adapter=obs['adapter_host_s']+obs['kernel_s']
            common=obs['api_s']-t['api_shell_s']-observed_adapter-io-t['worker_parse_s']
            prices.append(dict(request_id=key,rep=c['rep'],target=c['target'],first=c['first'],candidate_id=c['id'],
                  comparison=mc['id'],quote=name,selected=selected,observed_id=obs['id'],direct_call=selected,
                  basis='candidate' if selected else 'paired baseline proxy',unit=q['unit_kind'],global_units=q['global_units'],
                  recovery_units=q['recovery_units'],native_estimate_bytes=q['memory_bytes'],workspace_bytes=mc['estimated_bytes'],
                  construction_s=mc['construction_s'],paid_controller_s=mc['paid_controller_s'],api_shell_estimate_s=mc['api_shell_estimate_s'],
                  remaining_forecast_s=q['remaining_seconds'],**{'forecast_'+k+'_s':v for k,v in p.items()},
                  total_forecast_s=pred,actual_api_s=obs['api_s'],error_s=pred-obs['api_s'],relative_error=pred/obs['api_s']-1,
                  kernel_forecast_s=kernel,kernel_actual_s=obs['kernel_s'],kernel_error_s=kernel-obs['kernel_s'],
                  host_actual_s=obs['adapter_host_s'],host_error_s=host-obs['adapter_host_s'],adapter_error_s=kernel+host-observed_adapter,
                  api_shell_actual_s=t['api_shell_s'],parse_actual_s=t['worker_parse_s'],transport_check_output_actual_s=io,
                  paid_plus_startup_plan_cleanup_actual_s=common,actual_ops=obs['ops']))
def stats(group,**labels):
    return dict(**labels,n=len(group),valid=sum(p['both_valid'] for p in group),changed=sum(p['changed'] for p in group),
        **{col+'_'+key:fn(p[key] for p in group) for col,fn in [('median',median),('mean',mean)]
            for key in ['base_api_ms','candidate_api_ms','delta_api_ms','base_owned_ms','candidate_owned_ms','delta_owned_ms',
                        'delta_kernel_ms','delta_adapter_host_ms','construction_ms']},
        api_wins=sum(p['delta_api_ms']>0 for p in group),owned_wins=sum(p['delta_owned_ms']>0 for p in group))
def errors(group,**labels):
    return dict(**labels,n=len(group),**{x+'_'+col[:-2]+'_ms':ms(func([p[col] for p in group]))
        for x,func in [('mean',mean),('median',median),('mae',lambda v:mean(map(abs,v))),('max_abs',lambda v:max(map(abs,v)))]
        for col in ['error_s','kernel_error_s','adapter_error_s','host_error_s']},
        mean_forecast_ms=ms(mean(p['total_forecast_s'] for p in group)),mean_actual_ms=ms(mean(p['actual_api_s'] for p in group)))
pairs=[];deltas=[];prices=[]
pair_rows()
primary=[p for p in pairs if p['rep']==1];targets=[p for p in pairs if p['target']];other=[p for p in pairs if not p['target']]
assert (len(grid),len(pairs),len(targets),len(primary),len(other),len(controls))==(80,40,20,24,20,4)
keys=sorted({p['request_id'] for p in targets});summaries=[];orders=[]
for key in keys+['pooled']:
    group=[p for p in targets if p['request_id']==key or key=='pooled']
    s=stats(group,request_id=key)
    if key!='pooled':
        s['pass_gate']=(s['valid']==s['n']==s['changed']==5 and s['owned_wins']>=4 and min(s['median_delta_api_ms'],s['median_delta_owned_ms'])>0)
        summaries.append(s)
    for order in ('base','candidate'):
        orders.append(stats([p for p in group if p['first']==order],request_id=key,first=order))
for rep in range(1,6):
    assert Counter(p['first'] for p in targets if p['rep']==rep)==dict(base=2,candidate=2)
forecasts=[errors([r for r in prices if r['selected']==selected and (pop=='all' or r['target']==(pop=='targets'))],
    panel=pop,observed='candidate' if selected else 'paired baseline proxy') for pop in ('all','targets','other') for selected in [True,False]]
phases=[]
for key in keys+['pooled']:
    group=[r for r in deltas if r['target'] and (r['request_id']==key or key=='pooled')]
    phases.append(dict(request_id=key,n=len(group),**{k:mean(r[k] for r in group) for k in group[0] if k.startswith('delta_')}))
for name,rows in [('PRIMARY',primary),('TARGET_PAIRS',targets),('TARGET_SUMMARY',summaries),('ORDER',orders),
    ('FORECASTS',prices),('FORECAST_ERRORS',forecasts),('PAIRED_PHASES',deltas),('MEAN_PHASES',phases)]:table(name,rows)
for k in (2,8):
    a,b=[next(x for x in grid if x['side']=='candidate' and x['request_id']==f'G8x16-K{k}-CUT-{s}') for s in ('ALL','FOCUSED')]
    assert a['global_ops']==b['global_ops']==58956 and b['recovery_ops']==38439<a['recovery_ops']==200718
    assert a['right_forward']==b['right_forward']==7902 and b['right_reverse']==0
    assert a['forward']==b['forward']==a['reverse']==17596 and b['reverse']==5382
def agg(group):
    return dict(n=len(group),valid=sum(x['valid'] for x in group),published=sum(x['published'] for x in group),
        whole=sum(x['whole'] for x in group),max_point_error=max(x['max_point_error'] for x in group),
        max_radius=max(x['max_radius'] for x in group),max_width=max(x['max_width'] for x in group),
        max_api_s=max(x['api_s'] for x in group),max_owned_s=max(x['owned_s'] for x in group),
        routes=dict(Counter(x['route'] for x in group)),peak_tree_bytes=max(x['tree_peak_bytes'] for x in group),
        max_including_owner_bytes=max(x['peak_with_owner_bytes'] for x in group))
limited=[p['request_id'] for p in other if p['off_target_flag']]
v=all(s['pass_gate'] for s in summaries) and len(summaries)==4
gap=bool(tests['remaining'])
checkpoints=[x for x in grid if x['comparison']=='PRICED']
summary=dict(verdicts=dict(VALIDITY='PASS',PRESERVATION='PASS',PLAN_SELECTION='PASS',COMPLETE_COST_VALUE='PASS' if v else 'FAIL',
                REGRESSION_CHECKS='GAP' if gap else 'PASS',RELEASE_RECOMMENDATION='RETAIN EXISTING' if gap or limited or not v else 'REVIEW FOR RELEASE'),
        jobs=len(jobs),not_run=[],charged_s=jobs[-1]['cumulative_s'],total_caps_s=sum(j['reserved_s'] for j in jobs),
        through_terminal_s=sum(j['through_terminal_s'] for j in jobs),statuses=dict(Counter(j['status'] for j in jobs)),receipts_hashed=hashed,
        total_child_cpu_s=sum(j['child_tree_cpu_s'] for j in jobs),total_owner_cpu_s=sum(j['owner_cpu_s'] for j in jobs),
        campaign_peak_including_owner_bytes=max(j['peak_including_owner_bytes'] for j in jobs),grid=agg(grid),controls=agg(controls),
        calibration=agg(cal),primary={side:agg([g for g in grid if g['rep']==1 and g['side']==side]) for side in ('base','candidate')},
        priced=agg(checkpoints),construction_ms={k:ms(f(g['optional_cost_s'] for g in checkpoints)) for k,f in [('max',max),('median',median),('min',min)]},
        max_workspace_bytes=max(x['estimate_bytes'] for x in checkpoints),target_pooled=stats(targets),target_summary=summaries,
        off_target=stats(other),off_target_flags=limited,worst_off_target_ms=min(other,key=lambda x:x['delta_owned_ms']),
        largest_growth_pct=max(p['owned_growth_pct'] for p in other),test_union=tests['union'])
put('SUMMARY',summary)
print(json.dumps({k:v for k,v in summary.items() if k not in ('target_summary','worst_off_target_ms')},indent=2))
