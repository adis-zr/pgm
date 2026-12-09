"""Regenerate all FM42 scientific tables solely from the saved byte records."""
from pathlib import Path as P
import sys, math, json, csv, hashlib, statistics, tempfile, shutil
from fractions import Fraction
from mechanism import audit
from freeze import here, doc, prev, files, fixtures, PINS, REFHASH, CASE, BASE
from check import load, sha, verify, checked_ref
from phases import OWNED_KEYS, API_KEYS

root, output = map(P, sys.argv[1:])
assert __debug__
inv = load(doc/'INVENTORY.json')
a, b = [load(doc/f'FREEZE_{name}.json') for name in 'AB']
jobs = inv['tests'] + inv['evaluation']
assert a['base']['commit'] == BASE and len(jobs) == 20
for key, val in a.items():
    if key != 'at_monotonic':
        assert val == b[key]
assert sha(doc/'INVENTORY.json') == b['inventory']
assert sha(doc/'CONTRACT.txt') == b['contract'] and sha(doc/'PROTOCOL.md') == b['protocol']
assert files(root/'setup') == a['setups'] and files(prev) == a['inherited']
assert all(sha(here/k) == v for k, v in a['harness'].items())
assert all(sha(fixtures/(CASE+k)) == sha(root/'accepted'/(CASE+k)) == v for k, v in PINS.items())
ref = root/inv['reference']
assert sha(ref) == REFHASH == inv['reference_sha256']
assert sha(ref.parent/'terminal.json') == inv['reference_terminal_sha256']
checked_ref(jobs[2], load(ref))
manifest = root/'provenance/PGM_FM41_MANIFEST.json'
assert sha(manifest) == a['manifest41']
accepted = {r['path']:r for r in load(manifest)['members']}
for k, v in files(root/'accepted').items():
    item = 'fm41/'+ (k if '/' in k else 'documentation/difficulty41/fixtures/'+k)
    assert v == accepted[item]['sha256']
ident = load(root/'setup/identity.json')
old = load(root/'accepted/setup/identity.json')
for k in ('files','native','wheel_sha256','package_metadata','python_sha256','pyproject_sha256','build','dependency_manifest'):
    assert ident[k] == old[k]
assert sha(here.parents[1]/'pyproject.toml') == ident['pyproject_sha256']
assert all(sha(here.parents[1]/'src/pgm'/k)==v for k,v in ident['files'].items())
assert files(root/'setup/native-cache') == ident['native']
assert sha(root/'setup/site_files.json') == ident['site_manifest']
assert sha(root/'setup/dependency_files.json') == ident['dependency_manifest']
build = load(root/'setup/build.json')
raw = (root/'ledger.jsonl').read_bytes().splitlines(keepends=True)
assert hashlib.sha256(b''.join(raw[:8])).hexdigest() == b['prefix_ledger']
ledger = [json.loads(x) for x in raw]
assert len(ledger)%4 == 0 and len(ledger) <= 80
assert all(sha(root/'runs'/k)==v for k,v in b['prefix_files'].items())
assert {p.name for p in (root/'runs').iterdir()} == {r['id'] for r in ledger[::4]}
assert [j['id'] for j in jobs[2:]] == b['order']
assert ''.join(j['label'] for j in jobs[2:]) == 'CSACSASACSACACSACS'
assert [(j['scope'],j['repetition']) for j in jobs[2::3]] == [
    ('ALL',1),('FOCUSED',1),('FOCUSED',2),('ALL',2),('ALL',3),('FOCUSED',3)]
units = dict(time='seconds',memory='bytes',relative='fraction of comparator time',
             work='Typed per field. Arithmetic operations, assignments and bag rows are distinct.')
output.mkdir(parents=True,exist_ok=False)


def save(name, data):
    (output/(name+'.json')).write_text(json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+'\n')


def tabulate(name, rows):
    with (output/(name+'.csv')).open('w', newline='') as f:
        w = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows([{k:(v if v is not None else 'null') for k,v in row.items()} for row in rows])


def validate(job, folder):
    # Verify again in a scratch copy. Never modify the original coordinates.
    with tempfile.TemporaryDirectory() as tmp:
        target = P(tmp)
        for f in ('probe.json','diagnostic.json','result.json'):
            if (folder/f).exists():
                shutil.copyfile(folder/f, target/f)
        v = verify(job,target,fixtures,root/'accepted')
        assert v == load(folder/'validation.json')
        assert sha(target/'coordinates.json') == sha(folder/'coordinates.json')
        return v


def retained_plan(d, m):
    """Audit the observed legacy dispatch separately. Never impute missing prices."""
    from phases import _encode
    p=d['planning']
    mc=p['method_choice']
    assert mc['status']=='RETAINED' and mc['reason']=='TimeoutError optional cost deadline'
    assert mc['construction_s']>=mc['time_limit_s']==.005
    assert not {'estimated_bytes','quotes','total_api_s','selected','id'}.intersection(mc)
    assert [x['backend'] for x in d['dispatch']]==['structural','block','quotient']
    assert [x['attempted'] for x in d['dispatch']]==[True,False,False]
    assert d['dispatch'][0]['structural_route']=='stream'
    projection=p['stream_query_forecast']
    assert projection['native_admissible'] and p['stream_native_admissible']
    assert projection['query_variables']==p['native_forecast']['query_variables']==[0,11,22,33]
    plan=d['execution_plan']
    ids=[]
    charge=4096
    for i,item in enumerate(d['dispatch']):
        inst={k:v for k,v in item.items() if k not in ('attempted','skip_reason')}
        assert item['planning_evidence']['order']==i
        if i==0:
            inst['configuration']=dict(query_stream_projection=True,query_stream_forecast=projection)
            assert inst['configuration']==d['attempts'][0]['configuration']
            f=item['planning_evidence']['forecasts']
            assert f['total_seconds'] is None and f['solve_units']==projection['projected_scheduling_units']
            assert f['solve_units']==m['admission']['planned_stream_units']
        packet=_encode(dict(schema='pgm.execution-plan/1',problem=plan['problem'],
                            policy='automatic',instruction=inst)).encode()
        ids.append(hashlib.sha256(packet).hexdigest())
        charge+=8192+8*len(packet)
    assert plan['metadata_bytes']==charge and plan['attempts']==len(ids)
    assert ids[0]==d['attempts'][0]['execution_plan_fingerprint']
    assert hashlib.sha256((plan['problem']+''.join(ids)).encode()).hexdigest()==plan['fingerprint']
    m.update(instruction_sha256=ids,retained_plan_reconstructed=True)
    m['admission'].update(stream_admitted=True,contraction_admitted=None,
        query_mask=projection['query_variables'],native_order=p['native_forecast']['order'],
        reason=mc['reason'],work_only_forecast_s=f['work_only_seconds'])


observations, closures = [], []
prior, last, nfiles = 0, a['at_monotonic'], 0
stop_reason = None
for i, j in enumerate(jobs):
    folder = root/'runs'/j['id']
    obs = dict(id=j['id'], slot=j.get('slot'), scope=j.get('scope'), repetition=j.get('repetition'),
               arm=j.get('label'), position=j.get('position'), job=j, eligible=False, direct=False,
               valid=False, actual_route=None, API=None, owned=None, published=None, quotes=None,comparison=None,dispatch_first=None,comparison_reason=None,
               automatic_winner=None, selected=None, priced_both=False, reason=None, phases={}, work=[])
    if 4*i >= len(ledger):
        assert stop_reason
        if i >= 2:
            observations.append(dict(obs,status='NOT_RUN',reason=stop_reason))
        continue
    assert not stop_reason
    rs, sp, t, c = ledger[4*i:4*i+4]
    assert [x['kind'] for x in (rs,sp,t,c)] == ['RESERVE','SPAWNED','TERMINAL','CLOSE']
    assert all(x['id']==j['id'] for x in (rs,sp,t,c))
    assert t == dict(kind='TERMINAL',**load(folder/'terminal.json'))
    assert all(t[k]==v for k,v in rs.items() if k!='kind')
    assert c['terminal_sha256'] == sha(folder/'terminal.json')
    assert load(folder/'job.json') == j and sha(folder/'job.json') == t['config_sha256']
    assert files(folder) == dict(t['hashes'], **{'terminal.json':c['terminal_sha256']})
    nfiles += len(t['hashes'])+1
    assert t['closed'] and t['leader_reaped'] and not any(t[k] for k in
        ('live_groups','live_descendants','postcheck_live_groups','postcheck_children'))
    assert t['pid']==sp['pid']==sp['pgid'] and t['pid'] in t['groups']
    assert last <= t['start'] <= t['launch_at'] <= sp['at'] <= t['exit_seen'] <= t['cleanup_end'] <= t['check_end'] <= t['end'] <= c['at']
    assert c['at'] < inv['deadline_monotonic'] and c['at'] <= t['deadline'] == t['start']+j['outer']
    assert t['owned_s'] == t['end']-t['start'] and c['through_terminal_s']==c['at']-t['start']
    assert c['covered'] and c['outer_ok'] and t['within_cap'] and t['peak_including_owner_bytes']<=3072<<20
    assert t['debit_s']==math.ceil(t['owned_s'])+1 >= c['through_terminal_s']
    assert t['prior_s']==prior and t['slot']==i+1 and t['reserved_s']==j['outer']+1
    assert t['protected_remaining_s']==sum(q['outer']+1 for q in jobs[i+1:])
    assert t['prospective_s']==prior+t['reserved_s'] and t['prospective_s']+t['protected_remaining_s']<=432
    prior += t['debit_s']
    assert prior == t['cumulative_s']
    last = c['at']
    e = load(folder/'environment.json')
    assert e['host']==load(root/'setup/host.json') and e['source']==a['base'] and e['freeze_A']==sha(doc/'FREEZE_A.json')
    assert e['harness']==a['harness'] and e['inherited']==a['inherited']
    assert e['observer_python_hash']==ident['python_sha256'] and e['observer']==ident['package_metadata']['psutil']
    assert e['api_s']==j.get('inner') and e['owned_s']==j['outer'] and e['rss_cap_bytes']==3072<<20
    assert t['owner_sha256']==a['harness']['owner.py'] and t['checker_sha256']==a['inherited']['check.py']
    assert t['inventory_sha256']==a['inventory'] and t['installation_sha256']==a['setups']['identity.json']
    assert t['env_sha256']==ident['env'] and t['cmd'][:3]==[ident['python'],'-I','-B']
    assert e['environment']['GBIDI_PARENT_JID']==j['id']
    fixed={k:v for k,v in e['environment'].items() if not k.startswith('GBIDI_')}
    if not i:
        observer=fixed
    assert fixed==observer and all(fixed[k]==v for k,v in load(root/'setup/env.json').items())
    closures.append(dict(id=j['id'],terminal=c['terminal_sha256'],debit_s=t['debit_s'],owned_s=c['through_terminal_s'],
                         peak_rss=t['peak_including_owner_bytes'],samples=t['samples'],status=t['status'],killed=t['killed']))
    if t['stop']:
        stop_reason=t['status']+' at '+t['id']
    if i < 2:
        assert t['commit']==b['freeze_a'] and t['payload_sha256']==a['harness']['payload.py']
        assert c['at']<=b['at_monotonic'] and t['status']=='COMPLETED' and len(t['killed'])==1
        if i==0:
            orphan=load(folder/'result.json')['orphan']
            assert orphan in t['killed'] and orphan==load(folder/'registrations/groups.jsonl')['pgid']!=t['pid']
        else:
            assert t['expected_deadline_exit'] and t['pid'] in t['killed'] and t['rc']==-9
        continue
    assert t['commit']==ledger[8]['commit'] and t['start']>=b['at_monotonic']
    assert t['payload_sha256']==a['inherited']['probe.py'] and t['cmd'][-1]==ident['installed']
    obs.update(status=t.get('api_outcome',t['status']), owned_elapsed_s=c['through_terminal_s'],
               terminal_sha256=c['terminal_sha256'],installation_sha256=t['installation_sha256'],
               environment_sha256=t['hashes']['environment.json'],commit=t['commit'],source=a['base'],
               probe_sha256=t['payload_sha256'], observer=closures[-1], units=units)
    if t['status']!='COMPLETED' or (folder/'unavailable.json').exists():
        if (folder/'unavailable.json').exists():
            un=load(folder/'unavailable.json')
            assert j.get('force') and not un['attempts'] and not (folder/'result.json').exists()
            obs.update(guard=un,reason=un['reason'])
        else:
            obs.update(reason=t['status'])
    else:
        d=load(folder/'result.json')
        assert sha(folder/'result.json')==t['result_sha256']
        v=validate(j,folder)
        assert v['reference_sha256']==REFHASH and v['published']==t['published']
        assert v['complete']==t['complete'] and v['status']==t['validation']
        m=audit(j,d,folder,c,fixtures,build)
        p=m['phases']
        mc=(d.get('planning') or {}).get('method_choice') or {}
        if mc.get('status')=='RETAINED':
            retained_plan(d,m)
        valid=bool(v['complete'] and v['status']=='VALIDATED' and v['api_in_time'] and v['ordered_inventory'])
        eligible=valid and (j['label']=='A' or m['direct'])
        obs.update(**m,valid=valid,eligible=eligible,validation=v,positive_mass=d['positive_mass_witness'],
                   guarantee=d['guarantee'],published=v['published'],quotes=mc,comparison=mc.get('status'),comparison_reason=mc.get('reason'),
                   dispatch_first=d['dispatch'][0]['structural_route'] if d['dispatch'] else None,
                   automatic_winner=p.get('ordinary_price_winner'),
                   selected=mc.get('selected'),API=p['api_s'],owned=p['owned_s'],result_sha256=t['result_sha256'],
                   attempts=[dict(route=x.get('structural_route'),outcome=x.get('outcome'),reason=x.get('reason'),
                                  accepted=x.get('accepted'),published=x.get('published')) for x in d['attempts']],
                   reason=None if eligible else ('fallback' if valid else d['outcome'] if not v['complete'] else 'late or unvalidated'))
    observations.append(obs)
assert len(observations)==18


def phase_delta(u, v):
    x, y = u['phases'], v['phases']
    keys = OWNED_KEYS+API_KEYS+('optional_cost_s','paid_controller_s')
    return {k:x[k]-y[k] if x.get(k) is not None and y.get(k) is not None else None for k in keys}


def compare(arms, clock, selection):
    times = {k:(v[clock] if v['eligible'] else None) for k,v in arms.items()}
    aa, ss, cc = [times[k] for k in 'ASC']
    choices = {k:times[k] for k in 'SC' if times[k] is not None}
    best = min(choices.values(),default=None)
    fastest = [k for k in choices if choices[k]==best]
    loss = aa-best if aa is not None and best is not None else None
    gap = aa-cc if aa is not None and cc is not None else None
    ordering = cc<ss if cc is not None and ss is not None else None
    relative = aa/cc-1 if gap is not None else None
    complete = None not in times.values()
    exceeds = gap>.050 and relative>.25 if gap is not None else None
    return {**times,'fastest':fastest or None,'best_s':best,'loss_s':loss,
            'relative_loss':aa/best-1 if loss is not None else None,
            'gap_s':gap,'relative':relative,'ratio':aa/cc if gap is not None else None,
            'C_faster_than_S':ordering,'strict_thresholds':exceeds,
            'pass':bool(complete and selection and ordering and exceeds) if complete else None}


pairs = []
for k in range(0,18,3):
    arms={o['arm']:o for o in observations[k:k+3]}
    auto=arms['A']
    scope,rep=auto['scope'],auto['repetition']
    assert all((x['scope'],x['repetition'])==(scope,rep) for x in arms.values())
    assert [x['position'] for x in arms.values()]==[1,2,3]
    assert set(arms)==set('ASC')
    q=(auto['quotes'] or {}).get('total_api_s') or {}
    sel=bool(auto['priced_both'] and auto['selected']==auto['automatic_winner']=='stream'
             and q['stream']<q['support'] and auto['actual_route']=='stream' and auto['direct']
             and all(auto['admission']['remaining_price_fits'].values()))
    comparable=all(x['eligible'] for x in arms.values())
    rescue = []
    if (auto.get('validation') or {}).get('complete') is False:
        rescue=[x for x in 'SC' if arms[x]['eligible']]
    if (auto['priced_both'] or auto.get('retained_plan_reconstructed')) and arms['C']['direct']:
        assert auto['admission']['native_order']==arms['C']['work'][0]['order']
        assert auto['admission']['query_mask']==arms['C']['admission']['query_mask']
    pairs.append(dict(scope=scope,repetition=rep,order=''.join(arms),
        ids={k:v['id'] for k,v in arms.items()},eligible={k:v['eligible'] for k,v in arms.items()},
        reasons={k:v['reason'] for k,v in arms.items()},comparable=comparable,
        automatic_priced_stream=sel,ordinary_quotes=auto['quotes'],ordinary_total_api_s={k:q.get(k) for k in ('stream','support')},
        ordinary_comparison=auto['comparison'],ordinary_reason=auto['comparison_reason'],
        ordinary_first=auto['dispatch_first'],
        automatic_selection=auto['selected'],automatic_execution=auto['actual_route'],
        rescue=rescue,API=compare(arms,'API',sel),owned=compare(arms,'owned',sel),
        phase_differences_s={x+'-'+y:phase_delta(arms[x],arms[y]) for x,y in ('AC','SC','AS')}))


def median(values):
    return statistics.median(values) if values and None not in values else None


summary={}
for scope in ('ALL','FOCUSED'):
    ps=[x for x in pairs if x['scope']==scope]
    assert [x['repetition'] for x in ps]==[1,2,3]
    comparable=all(x['comparable'] for x in ps)
    s={}
    for clock in ('API','owned'):
        data=[p[clock] for p in ps]
        passes=sum(r['pass'] is True for r in data)
        verdict='REPLICATED_CONSEQUENTIAL' if passes==3 else 'NOT_REPLICATED' if comparable else 'INCONCLUSIVE'
        s[clock]=dict(passes=passes,verdict=verdict,triplets=data,
            medians={k:median([r[k] for r in data]) for k in
                     ('A','S','C','gap_s','relative','ratio','loss_s','relative_loss')})
    count=sum(s[x]['passes']==3 for x in ('API','owned'))
    s['scope_verdict']=('BLOCKED' if stop_reason else 'INCONCLUSIVE' if not comparable else
                        ['NOT_REPLICATED','CLOCK_SPECIFIC','CONFIRMED_ON_BOTH_CLOCKS'][count])
    s['rescues']=[p['rescue'] for p in ps]
    s['median_phase_differences_s']={k:{phase:median([x['phase_differences_s'][k][phase] for x in ps])
        for phase in ps[0]['phase_differences_s'][k]} for k in ('A-C','S-C','A-S')}
    s['route_medians']={}
    for arm in 'ASC':
        group=[o for o in observations if o['scope']==scope and o['arm']==arm]
        s['route_medians'][arm]={k:median([o['phases'].get(k) for o in group]) for k in
            OWNED_KEYS+API_KEYS+('stream_forecast_s','contraction_forecast_s','optional_cost_s','paid_controller_s')}
    summary[scope]=s
save('observations',observations)
save('pairs',pairs)
save('summary',summary)
save('ownership',dict(closures=closures,events=len(ledger),files=nfiles,charged_s=prior,
    owned_s=sum(x['owned_s'] for x in closures),evaluation_owned_s=sum(x['owned_s'] for x in closures[2:]),
    setup_owned_s=sum(x['owned_s'] for x in closures[:2]),api_s=sum(x['API'] for x in observations if x['API'] is not None),
    peak_rss_bytes=max(x['peak_rss'] for x in closures),last_close=last,stop_reason=stop_reason,
    verified_publications=sum(o['published'] for o in observations if o['published'] is not None),
    ordinary_publications=sum(o['published'] for o in observations if o['arm']=='A' and o['published'] is not None),
    max_point_error=max((float(Fraction(o['validation']['max_error_bound'])) for o in observations if o['published']),default=None),
    max_radius=max((float(Fraction(o['validation']['max_radius'])) for o in observations if o['published']),default=None)))
tabulate('observations',[{**{k:o[k] for k in ('slot','id','scope','repetition','position','arm','status','valid',
    'eligible','reason','direct','published','comparison','comparison_reason','dispatch_first','automatic_winner','selected','actual_route','API','owned')},
    **{k:o['phases'].get(k) for k in ('stream_forecast_s','contraction_forecast_s','optional_cost_s','paid_controller_s',
            'choice_id','problem_fingerprint','plan_fingerprint')+OWNED_KEYS+API_KEYS},
    **{k:(o['work'] or [{}])[0].get(k) for k in ('configurations','forward_rows','reverse_rows','context_only_rows',
        'numerator_rows','global_ops','recovery_ops','adds','mults')},'terminal_sha256':o.get('terminal_sha256')} for o in observations])
tabulate('pairs',[{**{k:p[k] for k in ('scope','repetition','order','comparable','automatic_priced_stream','ordinary_comparison','ordinary_reason','ordinary_first')},
    'quote_S_s':p['ordinary_total_api_s'].get('stream'),'quote_C_s':p['ordinary_total_api_s'].get('support'),
    **{clock+'_'+key:val if key!='fastest' or val is None else '|'.join(val) for clock in ('API','owned')
       for key,val in p[clock].items()}} for p in pairs])
for scope,s in summary.items():
    print(scope,s['scope_verdict'],*(s[c]['passes'] for c in ('API','owned')))
print(len(closures),'closures,',prior,'charged seconds,',nfiles,'job files')
