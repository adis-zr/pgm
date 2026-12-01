"""Control the prospective public wiring matrix and nonvacuous execution gate."""
from copy import deepcopy
from collections import Counter

import pytest

from benchmarks.external import query_recovery14 as h


def models():
    return [dict(name='core28_chain'+str(length),chain_length=length,
                 model_sha256=str(index)*64,evidence_sha256='e'*64,
                 model='/original/model'+str(length)+'.uai',evidence='/original/model'+str(length)+'.uai.evid',
                 cards=[2]*(28+length),evidence_assignments=[]) for index,length in enumerate((16,128),1)]


def test_exact_contract_matrix_and_seed_have_no_outcome_input():
    tasks=h.tasks_from_models(models());jobs=h.jobs_for(tasks)
    assert len(tasks)==6 and len(jobs)==len({j['job'] for j in jobs})==36
    assert Counter(j['arm'] for j in jobs)=={arm:18 for arm in h.ARMS}
    assert Counter(j['replicate'] for j in jobs)=={1:12,2:12,3:12}
    assert {j['seed'] for j in jobs}=={1701}
    assert h.jobs_for(list(reversed(tasks)))==jobs
    for i in range(0,36,2):
        left,right=jobs[i:i+2]
        assert left['pair_id']==right['pair_id']
        assert {left['arm'],right['arm']}==set(h.ARMS)
    assert h.protocol()['total_ceiling_s']==800
    assert h.protocol()['policy_versions']=={arm:'structural-portfolio-9' for arm in h.ARMS}
    assert all(t['outer_seconds']==20 and t['epsilon']=='1/25' and t['delta']=='1/100' and t['mode']=='auto' for t in tasks)


def test_queries_are_original_full_states_and_no_interiors_are_in_separator_request():
    tasks=h.tasks_from_models(models())
    for task in tasks:
        length=task['chain_length'];demand=task['demand']
        variables=list(range(28,28+length)) if demand=='all_interior' else [27+length] if demand=='last_interior' else [0]
        assert task['queries']==[[v,a] for v in variables for a in (0,1)]
        assert task['requested_variables']==variables
        assert task['query_sha256']==h.inherited.coordinate_hash(task['queries'])


def test_duplicate_or_changed_contract_inventory_refuses_before_io():
    tasks=h.tasks_from_models(models())
    with pytest.raises(ValueError):h.jobs_for(tasks[:-1])
    with pytest.raises(ValueError):h.jobs_for(tasks[:-1]+[tasks[0]])
    bad=deepcopy(tasks);bad[0]['chain_length']=32
    with pytest.raises(ValueError):h.jobs_for(bad)


def source_config():
    left={p:'a'*64 for p in h.SOURCE_DELTA}
    left['src/pgm/algorithms/response/spectral_witness.py']='c'*64
    left['pyproject.toml']='d'*64
    right=dict(left)
    for path in h.REQUIRED_DELTA:right[path]='b'*64
    return dict(roots=dict(baseline=dict(sources=left),candidate=dict(sources=right)))


def test_wiring_comparison_cannot_absorb_unrelated_default_or_version_edits():
    config=source_config()
    assert h.source_delta(config)['valid']
    for path in ('src/pgm/algorithms/response/spectral_witness.py','pyproject.toml','src/pgm/unreviewed.py'):
        changed=deepcopy(config);changed['roots']['candidate']['sources'][path]='e'*64
        assert h.source_delta(changed)['unexpected']==[path]
        assert not h.source_delta(changed)['valid']
    for path in h.REQUIRED_DELTA:
        changed=deepcopy(config);changed['roots']['candidate']['sources'][path]='a'*64
        assert path in h.source_delta(changed)['missing']
    changed=deepcopy(config);del changed['roots']['candidate']['sources'][next(iter(h.REQUIRED_DELTA))]
    assert not h.source_delta(changed)['valid']


def observed(demand='all_interior',arm='PGM_AUTOMATIC'):
    length=16
    task=dict(chain_length=length,demand=demand)
    columns=2*length if demand=='all_interior' else 2 if demand=='last_interior' else 0
    mechanism=dict(route='pac',draws=1024,interior_query_cols=columns,dense_blocks=int(columns>0),shared_blocks=0,
                   query_work=1 if demand=='last_interior' or arm=='MAIN_AUTOMATIC' and columns else 0,
                   conditional_dense_blocks=int(demand=='all_interior' and arm=='PGM_AUTOMATIC'))
    blocks=[]
    if columns and arm=='PGM_AUTOMATIC':
        selected='conditional_response_table' if demand=='all_interior' else 'aligned_numerator_table'
        blocks=[dict(status='COMPLETED' if demand=='all_interior' else 'INCUMBENT',executed=selected,decision=dict(proposed=selected),
                     incumbent_completed=demand=='last_interior',incumbent_completed_targets=1 if demand=='last_interior' else 0,incumbent_query_work=1 if demand=='last_interior' else 0)]
        if demand=='all_interior':
            blocks[0]['construction']=dict(completed=True,completed_boundary_rows=2,completed_chunks=1,selection_origin='recovery-common-core-1',experimental_explicit=False,table_entries_written=2*columns,
                execution_counts=dict(calls=1,rows=2,forward_steps=length,reverse_steps=length,numerators=length,symbolic_rebuilds=0))
    if arm=='PGM_AUTOMATIC':mechanism['recovery_lowering']=dict(policy='recovery-common-core-1',bound_query_fingerprint='a'*64,planning_window_restarts=0,blocks=blocks)
    raw=dict(query_problem=dict(fingerprint='a'*64),published=0,attempts=[dict(backend='block',accepted=True,mechanism=mechanism)])
    return raw,task,arm


@pytest.mark.parametrize('demand',h.DEMANDS)
@pytest.mark.parametrize('arm',h.ARMS)
def test_execution_gate_accepts_prescribed_nonvacuous_branch(demand,arm):
    raw,task,arm=observed(demand,arm)
    assert h.wiring_diagnostic(raw,task,arm)['reachability_pass']


@pytest.mark.parametrize('defect',['proposed_only','no_draws','wrong_route','missing_payload','wrong_query','restarted_window','wrong_rows','fake_counter','wrong_columns'])
def test_proposal_or_metadata_alone_cannot_claim_executed_recovery(defect):
    raw,task,arm=observed();mechanism=raw['attempts'][0]['mechanism']
    if defect=='proposed_only':mechanism['recovery_lowering']['blocks'][0].pop('construction')
    elif defect=='no_draws':mechanism['draws']=0
    elif defect=='wrong_route':mechanism['route']='exact'
    elif defect=='missing_payload':raw['attempts'][0]['mechanism']=None
    elif defect=='wrong_query':mechanism['recovery_lowering']['bound_query_fingerprint']='other'
    elif defect=='restarted_window':mechanism['recovery_lowering']['planning_window_restarts']=1
    elif defect=='wrong_rows':mechanism['recovery_lowering']['blocks'][0]['construction']['completed_boundary_rows']=1
    elif defect=='fake_counter':mechanism['recovery_lowering']['blocks'][0]['construction']['execution_counts']['numerators']=0
    else:mechanism['interior_query_cols']=2
    assert not h.wiring_diagnostic(raw,task,arm)['reachability_pass']


def test_no_work_gate_rejects_hidden_recovery_and_missing_payload_stays_unknown():
    raw,task,arm=observed('separator_only');raw['attempts'][0]['mechanism']['query_work']=1
    assert not h.wiring_diagnostic(raw,task,arm)['reachability_pass']
    value=h.wiring_diagnostic(dict(attempts=[dict(backend='block')]),task,arm)
    assert value['missing_payload_is_unknown']
    assert value['attempts'][0]['unknown']=='worker mechanism missing'
    assert not value['reachability_pass']


def test_preflight_is_exactly_four_all_interior_first_attempts_with_its_own_ceiling():
    tasks=h.tasks_from_models(models(),'preflight');jobs=h.jobs_for(tasks,'preflight');plan=h.protocol('preflight')
    assert len(tasks)==2 and len(jobs)==4
    assert {t['demand'] for t in tasks}=={'all_interior'}
    assert {j['replicate'] for j in jobs}=={1} and {j['seed'] for j in jobs}=={1701}
    assert {j['cohort'] for j in jobs}=={'recovery_preflight'}
    assert plan['total_ceiling_s']==160 and plan['setup_step_seconds']==60
    assert h.protocol('full')['total_ceiling_s']==800
    with pytest.raises(ValueError):h.jobs_for(tasks,'full')
    with pytest.raises(ValueError):h.jobs_for(h.tasks_from_models(models()),'preflight')
    with pytest.raises(ValueError):h.protocol('adaptive_retry')


def pilot_sources():
    roots={key:dict(commit=letter*40,sources={'src/pgm/protected.py':letter*64}) for key,letter in (('baseline','a'),('candidate','b'))}
    full=dict(roots=roots)
    frozen=dict(stage='preflight',protocol=h.protocol('preflight'),roots=deepcopy(roots))
    analysis=dict(validity='PASS',completeness='COMPLETE',reachability='PASS',recorded_cells=4)
    return full,frozen,analysis


def test_full_comparison_requires_all_four_actual_preflight_executions_on_same_sources():
    config,frozen,analysis=pilot_sources();h.preflight_gate(config,frozen,analysis)
    for field,value in (('validity','FAIL'),('completeness','INCOMPLETE'),('reachability','NOT_ESTABLISHED'),('recorded_cells',3)):
        bad=dict(analysis);bad[field]=value
        with pytest.raises(ValueError):h.preflight_gate(config,frozen,bad)
    for role in ('baseline','candidate'):
        bad=deepcopy(frozen);bad['roots'][role]['commit']='c'*40
        with pytest.raises(ValueError):h.preflight_gate(config,bad,analysis)
        bad=deepcopy(frozen);bad['roots'][role]['sources']['src/pgm/protected.py']='c'*64
        with pytest.raises(ValueError):h.preflight_gate(config,bad,analysis)
    bad=deepcopy(frozen);bad['protocol']=h.protocol('full')
    with pytest.raises(ValueError):h.preflight_gate(config,bad,analysis)


def test_two_missing_query_fingerprints_cannot_satisfy_the_binding_gate():
    raw,task,arm=observed()
    raw['query_problem'].pop('fingerprint')
    raw['attempts'][0]['mechanism']['recovery_lowering'].pop('bound_query_fingerprint')
    assert not h.wiring_diagnostic(raw,task,arm)['reachability_pass']


def test_identity_and_terminal_faults_cannot_be_promoted_to_valid_preflight():
    row={key:True for key in ('identity_before_ok','identity_after_ok','identity_ok')}
    receipt=dict(outcome='COMPLETED',returncode=0,wall_s=1.0,peak_tree_rss_bytes=1024)
    assert not h.execution_faults(row,receipt,'PGM_AUTOMATIC')
    for key in row:
        bad=dict(row);bad[key]=False
        assert 'Execution identity failed' in h.execution_faults(bad,receipt,'PGM_AUTOMATIC')
    for key,value in (('wall_s',float('nan')),('peak_tree_rss_bytes',-1),('peak_tree_rss_bytes',float('inf'))):
        bad=dict(receipt);bad[key]=value
        assert 'Invalid receipt metric' in h.execution_faults(row,bad,'PGM_AUTOMATIC')
    bad=dict(receipt,outcome='NONZERO_EXIT',returncode=7)
    assert h.execution_faults(row,bad,'PGM_AUTOMATIC')
    bad=dict(receipt,wall_s=20.1)
    assert 'Completed receipt exceeded outer deadline' in h.execution_faults(row,bad,'PGM_AUTOMATIC')


def test_public_command_environment_and_supervisor_keep_the_two_source_roles_distinct():
    from pathlib import Path
    config=dict(protocol=h.protocol('preflight'),runtime_python='/python',budget_s=20,pgm_allowance_s=19.5,
        compilers=dict(CC='/clang',CXX='/clang++'),epsilon='1/25',delta='1/100',memory_mib=3072,
        roots={key:dict(path='/sources/'+key,native_cache='/cache/'+key) for key in ('baseline','candidate','harness')})
    task=h.tasks_from_models(models(),'preflight')[0]
    planned=h.jobs_for(h.tasks_from_models(models(),'preflight'),'preflight')
    folder=Path('/evidence/runs/cell');ledger=Path('/evidence/RECEIPTS.jsonl')
    for arm,key in (('MAIN_AUTOMATIC','baseline'),('PGM_AUTOMATIC','candidate')):
        job=next(row for row in planned if row['arm']==arm and row['task']==task['name'])
        command,supervisor=h.base.launch_supervisor(config,task,job,folder,ledger,'query_adaptive14_recovery_preflight')
        assert h.base.root_key(config,arm)==key
        assert command[:3]==['/python','-m','pgm']
        assert command[command.index('--budget')+1]=='19.5'
        assert command[command.index('--seed')+1]=='1701'
        assert command[command.index('--epsilon')+1]=='1/25'
        assert command[command.index('--delta')+1]=='1/100'
        assert '--table-cap' not in command and '--mb-cap' not in command and '--backend' not in command
        assert supervisor[supervisor.index('--cwd')+1]=='/sources/'+key
        assert 'PYTHONPATH=/sources/'+key+'/src' in supervisor
        assert 'PGM_NATIVE_CACHE=/cache/'+key in supervisor
        assert h.inherited.environment(config,key)['PYTHONPATH']=='/sources/'+key+'/src'
    with pytest.raises(ValueError):h.base.root_key(config,'ROUND13_AUTOMATIC')


@pytest.mark.parametrize('stage,expected', [('preflight',4),('full',36)])
def test_actual_freeze_writes_the_new_phase_job_inventory_without_historical_whitelist(tmp_path,monkeypatch,stage,expected):
    """Exercise the real freeze/JOBS writer; solver setup is deliberately replaced."""
    import argparse
    import json
    root=tmp_path/stage;setup=root/'setup';setup.mkdir(parents=True)
    config=dict(stage=stage,protocol=h.protocol(stage),smoke_all_valid=True,prior_charge_receipts=[])
    h.write(setup/'SETUP.json',config)
    (setup/'RECEIPTS.jsonl').write_text('')
    h.write(root/'INPUTS.json',dict(schema='fixture-only'))
    if stage=='full':h.write(root/'PREFLIGHT_VERIFICATION.json',dict(status='fixture-only'))
    tasks=h.tasks_from_models(models(),stage)
    monkeypatch.setattr(h,'live_identity',lambda config:None)
    monkeypatch.setattr(h,'supervised_step',lambda root,config,name:None)
    monkeypatch.setattr(h,'inputs',lambda root,config:({},tasks))
    monkeypatch.setattr(h,'archive_artifacts',lambda root,config:None)
    monkeypatch.setattr(h,'archived_identity',lambda root,config,issues:{})
    assert h.freeze(argparse.Namespace(run_dir=root))==0
    frozen=json.loads((root/'FREEZE.json').read_text())
    written=json.loads((root/'JOBS.json').read_text())['jobs']
    assert len(written)==expected and written==h.jobs_for(tasks,stage)
    assert frozen['jobs_sha256']==h.sha(root/'JOBS.json')
    assert frozen['expected_cells']==expected
    assert {job['cohort'] for job in written}=={h.protocol(stage)['cohort']}
    assert all(job['phase']==job['cohort'] and job['job'].startswith(job['cohort']+'--') for job in written)
    assert all(h.recovery_job_name({'name':job['task']},job['arm'],job['replicate'],job['cohort'])==job['job'] for job in written)
    # Historical callers keep their original declared cohort boundary.
    with pytest.raises(ValueError):h.inherited.job_name(tasks[0],h.ARMS[0],1,h.protocol(stage)['cohort'])


@pytest.mark.parametrize('name',['','..','../escape','a/b','a\\b','a__b','a\nline'])
def test_own_recovery_job_identity_rejects_path_or_separator_injection(name):
    with pytest.raises(ValueError):h.recovery_job_name({'name':name},h.ARMS[0],1,'recovery_preflight')


def test_own_recovery_job_identity_rejects_unplanned_phase_arm_and_repeat():
    for arm,repeat,cohort in ((h.ARMS[0],1,'query'),('HELD_AUTOMATIC',1,'recovery_wiring'),
                            (h.ARMS[0],2,'recovery_preflight'),(h.ARMS[0],True,'recovery_wiring')):
        with pytest.raises(ValueError):h.recovery_job_name({'name':'safe'},arm,repeat,cohort)



def test_mocked_setup_then_real_prepare_and_freeze_preserve_smoke_inputs(tmp_path,monkeypatch):
    """Mock process execution, not smoke copying, prepare, input binding or jobs."""
    import argparse
    import json
    from pathlib import Path
    root=tmp_path/'run';root.mkdir()
    baseline=tmp_path/'baseline';candidate=tmp_path/'candidate'
    manifests=source_config()['roots']
    monkeypatch.setattr(h.common,'clean_tree',lambda root:None)
    def fake_git(path,*args):
        if args==('rev-parse','HEAD'):
            return 'a'*40 if Path(path)==baseline else 'b'*40 if Path(path)==candidate else 'c'*40
        if args[:2]==('merge-base','--is-ancestor'):return ''
        raise AssertionError(('Unexpected Git call',path,args))
    monkeypatch.setattr(h,'git',fake_git)
    monkeypatch.setattr(h,'source_manifest',lambda path:deepcopy(manifests['candidate' if Path(path)==candidate else 'baseline']['sources']))
    monkeypatch.setattr(h.checks,'resolve_compilers',lambda:dict(CC='/unused/cc',CXX='/unused/cxx'))
    monkeypatch.setattr(h,'live_identity',lambda config:None)
    monkeypatch.setattr(h,'archived_identity',lambda root,config,issues:{})
    def receipt(ledger,job):
        record=dict(kind='RECEIPT',job=job,jid=job,wall_s=0.01,outcome='COMPLETED',returncode=0,
                    cleanup_unresolved=False,group_empty_at_receipt=True,nested_groups_live_at_receipt=0)
        with ledger.open('a') as stream:stream.write(json.dumps(record)+'\n')
    def fake_step(run,config,name):
        folder=run/'setup'/name;folder.mkdir()
        if name.endswith('_build'):
            artifact=folder/'native-fixture.bin';artifact.write_bytes(b'nonexecuted test fixture')
            h.write(folder/'NATIVE.json',{str(artifact):h.sha(artifact)})
        elif name=='prepare':
            # This is the real generator/oracle path after the real smoke copier.
            assert (run/'inputs/setup').is_dir()
            assert h.prepare(argparse.Namespace(run_dir=run))==0
        else:raise AssertionError(name)
        receipt(run/'setup/RECEIPTS.jsonl','query-recovery14-'+name)
    monkeypatch.setattr(h,'supervised_step',fake_step)
    def fake_public(config,task,arm,replicate,folder,ledger,scope,job):receipt(ledger,job['job'])
    monkeypatch.setattr(h.base,'supervised',fake_public)
    monkeypatch.setattr(h.base,'read_cell',lambda config,task,job,folder,receipt,identity_ok:dict(job,complete_within_contract=True))
    args=argparse.Namespace(run_dir=root,stage='preflight',baseline_root=baseline,baseline_commit='a'*40,
        candidate_root=candidate,candidate_commit='b'*40,prior_charge_ledger=[],preflight_run=None)
    assert h.setup(args)==0
    smoke={str(path.relative_to(root)):path.read_bytes() for path in (root/'inputs/setup').iterdir()}
    assert len(smoke)==2 and not (root/'inputs/recovery').exists()
    assert h.freeze(argparse.Namespace(run_dir=root))==0
    frozen=json.loads((root/'FREEZE.json').read_text())
    payload=json.loads((root/'INPUTS.json').read_text())
    assert len(payload['models'])==2
    assert all(model['model_relative'].startswith('inputs/recovery/') for model in payload['models'])
    assert all((root/name).read_bytes()==before for name,before in smoke.items())
    assert h.sha(root/'INPUTS.json')==frozen['inputs_sha256']
    assert len(json.loads((root/'JOBS.json').read_text())['jobs'])==4
    before={str(path.relative_to(root)):path.read_bytes() for path in (root/'inputs/recovery').iterdir()}
    with pytest.raises(RuntimeError,match='No repeated source generation'):
        h.prepare(argparse.Namespace(run_dir=root))
    assert all((root/name).read_bytes()==data for name,data in before.items())


def observed_last_zero(length,arm):
    """Authentic-shaped completed last-target tables, distinct from proposals."""
    task=next(t for t in h.tasks_from_models(models()) if t['chain_length']==length and t['demand']=='last_interior')
    raw,_,_=observed('last_interior',arm)
    raw['binding']={key:task[key] for key in ('model_sha256','evidence_sha256')}
    raw['query_problem'].update(schema='query-problem-1',query_kind='explicit',requested_coordinate_count=2,requested_variable_count=1)
    mechanism=raw['attempts'][0]['mechanism']
    mechanism.update(query_work=0,interior_queries_recovered=1,response_representation='dense',
                     recovery_program_bytes_retained=0,recovery_bytes_retained=32)
    if arm=='PGM_AUTOMATIC':
        mechanism['recovery_bytes_retained']=65568
        record=mechanism['recovery_lowering']['blocks'][0]
        record.update(incumbent_query_work=0,diagnostic_retained_bytes=65536,retained_bytes=65536)
        record['decision'].update(legacy_score=14,legacy_score_lower_bound=10,shared_score=24*length+18)
        record['comparison']=dict(exact_legacy_inspection='COMPLETED',operation_counts_admissible=True,strictly_positive_inputs=True,
            legacy=dict(schema='recovery-scope-work-2',method='legacy_aligned_numerators',declared_primary_cost=14,
                primary_counts=dict(mul=12,reduction_add=0,div=0,ldexp=2),
                auxiliary_counts=dict(replay_eliminations=0,requested_variables=1,output_writes=4)))
    else:
        # This field is absent in the genuine incumbent-only baseline.
        mechanism.pop('conditional_dense_blocks')
    return raw,task,arm


@pytest.mark.parametrize('length',[16,128])
@pytest.mark.parametrize('arm',h.ARMS)
def test_verified_last_target_dense_completion_has_no_later_elimination(length,arm):
    raw,task,arm=observed_last_zero(length,arm)
    assert h.wiring_diagnostic(raw,task,arm,verified_source=True)['reachability_pass']
    assert not h.wiring_diagnostic(raw,task,arm)['reachability_pass']
    assert not h.wiring_diagnostic(raw,task,arm,verified_source=True,allow_last_zero=False)['reachability_pass']


@pytest.mark.parametrize('arm',h.ARMS)
@pytest.mark.parametrize('defect',['all_interior','coordinate','query_hash','model_hash','evidence_hash','cards','evidence','query_count','query_kind','unverified'])
def test_zero_replay_requires_the_verified_original_last_variable_contract(arm,defect):
    raw,task,arm=observed_last_zero(16,arm);verified=True
    if defect=='all_interior':task['demand']='all_interior'
    elif defect=='coordinate':task['requested_coordinates']=[[42,0],[42,1]]
    elif defect=='query_hash':task['query_sha256']='0'*64
    elif defect=='model_hash':raw['binding']['model_sha256']='0'*64
    elif defect=='evidence_hash':raw['binding']['evidence_sha256']='0'*64
    elif defect=='cards':task['cards'][-1]=3
    elif defect=='evidence':task['evidence_assignments']=[[0,1]]
    elif defect=='query_count':raw['query_problem']['requested_coordinate_count']=1
    elif defect=='query_kind':raw['query_problem']['query_kind']='all_marginal'
    else:verified=False
    assert not h.wiring_diagnostic(raw,task,arm,verified_source=verified)['reachability_pass']


@pytest.mark.parametrize('arm',h.ARMS)
@pytest.mark.parametrize('key',['query_work','interior_queries_recovered','interior_query_cols','dense_blocks',
    'shared_blocks','recovery_program_bytes_retained','recovery_bytes_retained'])
@pytest.mark.parametrize('defect',['missing','none','bool','float'])
def test_zero_replay_requires_typed_actual_counters(arm,key,defect):
    raw,task,arm=observed_last_zero(16,arm);mechanism=raw['attempts'][0]['mechanism']
    original=mechanism[key]
    if defect=='missing':mechanism.pop(key)
    elif defect=='none':mechanism[key]=None
    elif defect=='bool':mechanism[key]=bool(original)
    else:mechanism[key]=float(original)
    assert not h.wiring_diagnostic(raw,task,arm,verified_source=True)['reachability_pass']


@pytest.mark.parametrize('arm',h.ARMS)
@pytest.mark.parametrize('key,value',[('interior_queries_recovered',0),('interior_query_cols',1),('shared_blocks',1),
    ('recovery_program_bytes_retained',8),('response_representation','on_demand_shared'),('conditional_dense_blocks',1),
    ('conditional_dense_blocks',False),('conditional_dense_blocks',0.0),('dense_blocks',0),('draws',0)])
def test_zero_replay_cannot_hide_partial_or_fallback_execution(arm,key,value):
    raw,task,arm=observed_last_zero(16,arm);raw['attempts'][0]['mechanism'][key]=value
    assert not h.wiring_diagnostic(raw,task,arm,verified_source=True)['reachability_pass']


@pytest.mark.parametrize('defect',['proposal_only','not_completed','wrong_target_count','work_missing','work_nonzero','work_bool','work_float',
    'no_exact','no_legacy','lower_only','bad_primary','bad_auxiliary','bad_score','no_diagnostic_retention',
    'diagnostic_only','duplicate_record','unbound_query','retention_float','missing_conditional_counter'])
def test_candidate_zero_replay_requires_completed_incumbent_and_exact_retention(defect):
    raw,task,arm=observed_last_zero(128,'PGM_AUTOMATIC');mechanism=raw['attempts'][0]['mechanism']
    record=mechanism['recovery_lowering']['blocks'][0]
    if defect=='proposal_only':record['executed']=None
    elif defect=='not_completed':record.pop('incumbent_completed')
    elif defect=='wrong_target_count':record['incumbent_completed_targets']=0
    elif defect=='work_missing':record.pop('incumbent_query_work')
    elif defect=='work_nonzero':record['incumbent_query_work']=1
    elif defect=='work_bool':record['incumbent_query_work']=False
    elif defect=='work_float':record['incumbent_query_work']=0.0
    elif defect=='no_exact':record['comparison']['exact_legacy_inspection']='SKIPPED_STRICT_BOUND'
    elif defect=='no_legacy':record['comparison']['legacy']=None
    elif defect=='lower_only':record['comparison']=dict(legacy_lower_bound=dict(declared_primary_lower_bound=10))
    elif defect=='bad_primary':record['comparison']['legacy']['primary_counts']['mul']=0
    elif defect=='bad_auxiliary':record['comparison']['legacy']['auxiliary_counts']['output_writes']=0
    elif defect=='bad_score':record['decision']['legacy_score']=10
    elif defect=='no_diagnostic_retention':record.pop('diagnostic_retained_bytes')
    elif defect=='diagnostic_only':mechanism['recovery_bytes_retained']=65536
    elif defect=='duplicate_record':mechanism['recovery_lowering']['blocks'].append(deepcopy(record))
    elif defect=='unbound_query':mechanism['recovery_lowering']['bound_query_fingerprint']='b'*64
    elif defect=='missing_conditional_counter':mechanism.pop('conditional_dense_blocks')
    else:record['retained_bytes']=65536.0
    assert not h.wiring_diagnostic(raw,task,arm,verified_source=True)['reachability_pass']


def correction_fixture(tmp_path,monkeypatch):
    """Exercise real review inventory/artifact/diagnostic logic without solvers."""
    import json
    root=tmp_path/'frozen';(root/'runs').mkdir(parents=True)
    tasks=h.tasks_from_models(models());jobs=h.jobs_for(tasks);bytask={t['name']:t for t in tasks}
    config=dict(stage='full',protocol=h.protocol(),source_delta={'valid':True},roots={'original_source_identity':'preserved'})
    old_cells=[];diagnostics={};events=[];receipts=[]
    for job in jobs:
        task=bytask[job['task']];folder=root/'runs'/job['job'];folder.mkdir()
        if task['demand']=='last_interior':raw,_,_=observed_last_zero(task['chain_length'],job['arm'])
        else:
            raw,_,_=observed(task['demand'],job['arm'])
            m=raw['attempts'][0]['mechanism']
            m['interior_query_cols']=2*task['chain_length'] if task['demand']=='all_interior' else 0
            if task['demand']=='all_interior' and job['arm']=='PGM_AUTOMATIC':
                build=m['recovery_lowering']['blocks'][0]['construction']
                build['table_entries_written']=4*task['chain_length']
                for key in ('forward_steps','reverse_steps','numerators'):build['execution_counts'][key]=task['chain_length']
        h.write(folder/'result.json',raw);h.write(folder/'launch.json',{})
        for name in ('stdout.log','stderr.log','supervisor.log'):(folder/name).write_text('retained\n')
        row=dict(job,output_valid=True,contract_valid=True,identity_before_ok=True,identity_after_ok=True,identity_ok=True,
                 artifact_sha256={path.name:h.sha(path) for path in folder.iterdir()})
        h.write(folder/'cell.json',row);old_cells.append(row)
        diagnostics[job['job']]=h.wiring_diagnostic(raw,task,job['arm'],allow_last_zero=False)
        events.append(dict(kind='START',job=job['job']))
        receipts.append(dict(job=job['job'],outcome='COMPLETED',returncode=0,wall_s=1.0,peak_tree_rss_bytes=1024))
    archive={'status':'CHECKED','roots':{'baseline':'original','candidate':'original','harness':'original'}}
    original=dict(schema='PGM_QUERY_RECOVERY_WIRING_ANALYSIS_14',validity='PASS',completeness='COMPLETE',reachability='NOT_ESTABLISHED',
        recorded_cells=36,expected_cells=36,issues=[],missing=[],pending=[],oracle_violations=[],deterministic_conflicts=[],pac_conflicts=[],
        cells=old_cells,diagnostics=diagnostics,source_delta=config['source_delta'],archive_identity=archive,preflight={},budget={})
    h.write(root/'ANALYSIS.json',original);(root/'REPORT.md').write_text('Original NOT_ESTABLISHED\n')
    for name in ('FREEZE.json','INPUTS.json','JOBS.json'):h.write(root/name,{'immutable_fixture':name})
    (root/'RECEIPTS.jsonl').write_text('original fixture ledger\n')
    monkeypatch.setattr(h,'load',lambda root:(config,{'models':models()},tasks,jobs))
    def identity(root,config,issues,*,correction_review=False):
        assert correction_review is True
        return archive
    monkeypatch.setattr(h,'archived_identity',identity)
    monkeypatch.setattr(h,'check_preflight',lambda root,config:{})
    monkeypatch.setattr(h.base,'_relocated',lambda task,root:task)
    monkeypatch.setattr(h.oracle,'_read_model',lambda path:dict(cards=[2]*(44 if '16' in str(path) else 156)))
    monkeypatch.setattr(h.oracle,'_verify',lambda parsed:dict(chain_length=len(parsed['cards'])-28))
    def forbidden(*args,**kwargs):raise AssertionError('A correction must never execute original analysis, inference, or the exact oracle')
    monkeypatch.setattr(h.oracle,'oracle',forbidden);monkeypatch.setattr(h,'analyze',forbidden)
    monkeypatch.setattr(h.base,'_events',lambda path:events)
    monkeypatch.setattr(h.checks,'receipts',lambda path:receipts)
    monkeypatch.setattr(h.validation,'validate_execution_order',lambda jobs,events:[])
    monkeypatch.setattr(h,'budget_accounting',lambda root,config,receipts,issues:{})
    monkeypatch.setattr(h.base,'receipt_binding_faults',lambda *args:[])
    monkeypatch.setattr(h.base,'read_cell',lambda config,task,job,folder,receipt,identity:json.loads((folder/'cell.json').read_text()))
    monkeypatch.setattr(h,'source_manifest',lambda repo:{h.SELF:h.sha(h.REPO/h.SELF)})
    monkeypatch.setattr(h,'git',lambda *args:'f'*40)
    monkeypatch.setattr(h.common,'clean_tree',lambda repo:None)
    return root,original


def test_supplemental_review_reproduces_old_gate_and_preserves_original_evidence(tmp_path,monkeypatch):
    import argparse
    import json
    root,original=correction_fixture(tmp_path,monkeypatch);before=h.preflight_manifest(root)
    destination=tmp_path/'supplemental-correction'
    assert h.review_correction(argparse.Namespace(run_dir=root,review_dir=destination,
        original_analysis_sha256=h.sha(root/'ANALYSIS.json')))==0
    output=json.loads((destination/'CORRECTION.json').read_text())
    assert output['original_verdict']['reachability']=='NOT_ESTABLISHED'
    assert output['corrected_reachability']=='PASS' and output['corrected_cells']==12 and output['reviewed_cells']==36
    assert output['original_archive_identity']==original['archive_identity']
    assert output['original_source_roots']=={'original_source_identity':'preserved'}
    assert h.preflight_manifest(root)==before==output['original_evidence_sha256']
    assert sum(c['correction_applied'] for c in output['cells'])==12
    assert all(c['demand']=='last_interior' for c in output['cells'] if c['correction_applied'])
    with pytest.raises(ValueError,match='new directory'):
        h.review_correction(argparse.Namespace(run_dir=root,review_dir=destination,original_analysis_sha256=h.sha(root/'ANALYSIS.json')))
    with pytest.raises(ValueError,match='separate'):
        h.review_correction(argparse.Namespace(run_dir=root,review_dir=root/'correction',original_analysis_sha256=h.sha(root/'ANALYSIS.json')))


@pytest.mark.parametrize('defect',['wrong_anchor','original_failed','old_diagnostic','raw_changed','identity','source_identity','receipt'])
def test_correction_refuses_unbound_or_changed_original_evidence(tmp_path,monkeypatch,defect):
    import json
    root,original=correction_fixture(tmp_path,monkeypatch)
    name=original['cells'][0]['job'];folder=root/'runs'/name
    if defect=='original_failed':original['validity']='FAIL'
    elif defect=='old_diagnostic':original['diagnostics'][name]['reachability_pass']=not original['diagnostics'][name]['reachability_pass']
    elif defect=='raw_changed':(folder/'result.json').write_text('{}')
    elif defect=='identity':
        original['cells'][0]['identity_ok']=False;h.write(folder/'cell.json',original['cells'][0])
    elif defect=='source_identity':original['archive_identity']={'status':'unbound'}
    elif defect=='receipt':monkeypatch.setattr(h.base,'receipt_binding_faults',lambda *args:['Receipt binding differs'])
    h.write(root/'ANALYSIS.json',original)
    anchor='0'*64 if defect=='wrong_anchor' else h.sha(root/'ANALYSIS.json')
    before=h.preflight_manifest(root)
    with pytest.raises(ValueError):h.correction_review(root,anchor)
    assert h.preflight_manifest(root)==before
