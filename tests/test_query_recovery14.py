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
