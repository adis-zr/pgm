"""Round-6 contract and analysis controls, independent of inference timing."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from types import SimpleNamespace

HERE=Path(__file__).resolve().parents[1]/'benchmarks/external'
sys.path.insert(0,str(HERE))
import run_conditional6 as runner
import analyze_conditional6 as analyze
import hull_ablation6 as hull


def test_exact_reused_panels_and_matrix_dimensions():
    full=runner.task_inventory('all_marginal');query=runner.task_inventory('query')
    assert len(full)==61 and len(query)==60
    assert len(full)*len(runner.ARMS)*2==488
    assert len(query)*len(runner.QUERY_ARMS)*2==360
    assert all(task['split']=='exposed_regression' for task in full+query)
    assert len({task['original_task'] for task in query})==10
    assert sum(task['outer_seconds'] for task in query)*len(runner.QUERY_ARMS)*2==2520
    plan=json.loads(runner.PROTOCOL_PATH.read_text())
    assert sum(value for key,value in plan['budget'].items() if key!='total_ceiling_seconds')==7200


def test_public_commands_do_not_probe_creator_paths_or_pass_policy(tmp_path):
    plan=json.loads(runner.PROTOCOL_PATH.read_text())
    config=dict(runtime_python='/python',protocol=plan,roots={key:dict(path='/missing/'+key) for key in ['baseline','candidate']})
    task=runner.task_inventory('query')[0]
    for arm in runner.QUERY_ARMS:
        command=runner.command(config,task,arm,1,tmp_path)
        assert '--policy' not in command
        assert command[command.index('--budget')+1]==str(task['outer_seconds']-.5)
        assert command.count('--query')==len(task['queries'])
        contract=runner.cell_contract(dict(config,epsilon='1/200',delta='1/1000000'),task,arm)
        assert contract['policy']=='automatic'
        assert contract['policy_version']==plan['policy_versions'][arm]
    assert runner.command(config,task,'PGM_HULL',1,tmp_path)[1].endswith('/hull_ablation6.py')


def test_hull_changes_only_refinement_pass_count(monkeypatch):
    import pgm.switchboard as switchboard
    from pgm.policies import automatic
    choices=[dict(backend='structural',configuration={'native_exact':{'identity':None}},allowance_fraction=.25,reason='s'),
             dict(backend='block',configuration={'batch':1024,'conditional_bounds':{'max_passes':1,'bound':'kept'}},allowance_fraction=1,reason='b')]
    monkeypatch.setattr(switchboard,'candidate_plan',lambda *args,**kwargs:deepcopy(choices))
    monkeypatch.setattr(automatic,'record',automatic.record)
    risks=deepcopy(automatic.RISK_SHARES);hull.install()
    changed=switchboard.candidate_plan({},SimpleNamespace(),8)
    assert changed[0]==choices[0]
    assert changed[1]['configuration']=={'batch':1024,'conditional_bounds':{'max_passes':0,'bound':'kept'}}
    assert changed[1]['allowance_fraction']==1
    assert choices[1]['configuration']['conditional_bounds']['max_passes']==1
    assert automatic.RISK_SHARES==risks


def _task(tmp_path):
    model=tmp_path/'m.uai';model.write_text('MARKOV\n2\n3 2\n0\n')
    evidence=model.with_suffix('.uai.evid');evidence.write_text('0\n')
    return dict(name='m',model=str(model),evidence=str(evidence),requested_variables=[0,1])


def test_rare_state_is_not_complete_variable_or_task(tmp_path):
    task=_task(tmp_path)
    assert analyze.variable_coverage(task,{'0:0':{},'1:0':{}})==set()
    assert analyze.variable_coverage(task,{'0:0':{},'1:0':{},'1:1':{}})=={1}
    rows=[];delivered={}
    for rep in [1,2]:
        for arm in ['BASE_AUTOMATIC','PGM_AUTOMATIC']:
            key=('m',arm,rep);rows.append(dict(task='m',arm=arm,replicate=rep,complete_within_contract=False))
            delivered[key]={'0:0':{}} if arm=='PGM_AUTOMATIC' else {}
    progress=analyze.distribution_progress(rows,delivered,{'m':task},[1,2])['baseline_comparison']
    assert progress['confirmed_coordinate_gains']==[{'task':'m','values':['0:0']}]
    assert progress['confirmed_variable_gains']==[]


def test_variable_loss_is_visible_even_when_both_tasks_incomplete(tmp_path):
    task=_task(tmp_path);rows=[];delivered={}
    for rep in [1,2]:
        for arm in ['BASE_AUTOMATIC','PGM_AUTOMATIC']:
            key=('m',arm,rep);rows.append(dict(task='m',arm=arm,replicate=rep,complete_within_contract=False))
            delivered[key]={'1:0':{},'1:1':{}} if arm=='BASE_AUTOMATIC' else {'1:0':{}}
    progress=analyze.distribution_progress(rows,delivered,{'m':task},[1,2])['baseline_comparison']
    assert progress['decision']=='FAIL'
    assert progress['confirmed_variable_losses']==[{'task':'m','values':[1]}]
    assert analyze.query_coordinate_preservation(rows,delivered,{'m':task},[1,2])['decision']=='FAIL'


def test_conditional_route_is_not_exact_algorithm_and_pac_remains_pac():
    attempt=dict(backend='block',mechanism=dict(route='conditional_bounds'))
    assert analyze.conditional_algorithm_class(attempt,'DETERMINISTIC')=='DETERMINISTIC_APPROXIMATION'
    assert analyze.conditional_algorithm_class(attempt,'EXACT')=='DETERMINISTIC_APPROXIMATION'
    assert analyze.conditional_algorithm_class(attempt,'PAC')=='PAC'
    assert analyze.conditional_algorithm_class(dict(backend='block',mechanism={}), 'DETERMINISTIC')=='UNKNOWN'


def _conditional():
    return dict(primary_outcome='NUMERIC_RANGE_REFUSED',max_passes=1,produced_coordinates=1,
        stats=dict(ledger_identity=True,workspace_live_bytes=0,workspace_peak_bytes=1024,retained_output_bytes=100))


def test_conditional_resource_and_ablation_negative_controls():
    for mutate in [lambda x:x['stats'].update(ledger_identity=False),lambda x:x['stats'].pop('ledger_identity'),
                   lambda x:x['stats'].update(workspace_live_bytes=1),lambda x:x['stats'].update(workspace_peak_bytes=-1),
                   lambda x:x.update(primary_outcome='DEADLINE'),lambda x:x.update(max_passes=0)]:
        record=_conditional();mutate(record);issues=[]
        raw={('m','PGM_AUTOMATIC',1):dict(attempts=[dict(published=1,mechanism=dict(route='conditional_bounds',conditional_bounds=record))])}
        analyze.conditional_records(raw,issues)
        assert issues
    issues=[];record=_conditional();raw={('m','PGM_AUTOMATIC',1):dict(attempts=[dict(published=1,mechanism=dict(route='conditional_bounds',conditional_bounds=record))])}
    assert len(analyze.conditional_records(raw,issues))==1 and not issues
    record['max_passes']=0;issues=[]
    assert analyze.conditional_records({('m','PGM_HULL',1):next(iter(raw.values()))},issues) and not issues


def test_not_started_requires_zero_work_and_no_rows():
    record=dict(status='NOT_STARTED',allowance_s=0,wall_s=0,produced_coordinates=0,
                primary_outcome='NUMERIC_RANGE_REFUSED',max_passes=1)
    raw={('m','PGM_AUTOMATIC',1):dict(attempts=[dict(published=0,mechanism=dict(conditional_bounds=record))])}
    issues=[];analyze.conditional_records(raw,issues);assert not issues
    record['allowance_s']=.1;issues=[];analyze.conditional_records(raw,issues);assert issues


def test_new_block_provenance_has_no_stale_primary_checkpoint(monkeypatch):
    row=dict(variable=0,state=0,lo='1/4',hi='1/4',point='1/4',guarantee='DETERMINISTIC',source=dict(backend='block',attempt=0))
    raw=dict(answers=[row],backend='block',publication_sources=[dict(backend='block',attempt=0,published=1)],
             attempts=[dict(backend='block',published=1,mechanism=dict(route='conditional_bounds',
                primary_mechanism=dict(route='pac',anytime_return=dict(retained_checkpoint_coordinates=[],retained_checkpoint_count=0)),
                conditional_bounds=_conditional()))])
    key=('m','PGM_AUTOMATIC',1);issues=[]
    monkeypatch.setattr(analyze.prior,'_algorithm_class',analyze.conditional_algorithm_class)
    provenance=analyze.prior.publication_provenance({key:raw},{key:{'0:0':dict(lo='1/4',hi='1/4',point='1/4',label='DETERMINISTIC')}},issues)
    assert not issues
    assert provenance['m__PGM_AUTOMATIC__r1']['original_model_algorithm_class']=='DETERMINISTIC_APPROXIMATION'


def test_propagation_requires_a_gain_in_each_matched_repeat():
    targets=['1jer--single8','1jer--single8_deterministic']
    rows=[]
    for name in targets:
        for repeat in [1,2]:
            rows.append(dict(task=name,arm='PGM_AUTOMATIC',replicate=repeat,complete_within_contract=True))
            rows.append(dict(task=name,arm='PGM_HULL',replicate=repeat,complete_within_contract=repeat==1))
    sets={'PGM_AUTOMATIC':targets,'PGM_HULL':[]}
    distribution={'hull_comparison':{'confirmed_variable_gains':[]}}
    result=analyze.mechanism_analysis(rows,{},[1,2],sets,distribution,[])
    assert result['propagation_decision']=='NO_CONFIRMED_COMPLETE_VARIABLE_GAIN'
    # A full-contract gain in both matched repetitions is sufficient.
    for row in rows:
        if row['arm']=='PGM_HULL':row['complete_within_contract']=False
    result=analyze.mechanism_analysis(rows,{},[1,2],sets,distribution,[])
    assert result['propagation_decision']=='SUPPORTED'


def test_conditional_route_requires_checked_record_and_integer_count():
    key=('m','PGM_AUTOMATIC',1)
    issues=[]
    analyze.conditional_records({key:dict(attempts=[dict(published=1,mechanism=dict(route='conditional_bounds'))])},issues)
    assert issues
    for count in ['1',True,-1,[],None]:
        record=_conditional();record['produced_coordinates']=count;issues=[]
        raw={key:dict(attempts=[dict(published=1,mechanism=dict(route='conditional_bounds',conditional_bounds=record))])}
        analyze.conditional_records(raw,issues)
        assert issues


def test_conditional_attempt_count_precedes_query_crop_and_can_be_suppressed():
    key=('m','PGM_AUTOMATIC',1);record=_conditional();record['produced_coordinates']=3
    attempt=dict(published=3,outcome='PARTIAL',mechanism=dict(route='conditional_bounds',conditional_bounds=record))
    # Public cropping/selection can choose fewer rows than the worker returned.
    raw={key:dict(published=1,attempts=[attempt])};issues=[]
    analyze.conditional_records(raw,issues);assert not issues
    attempt['published']=2;issues=[]
    analyze.conditional_records(raw,issues);assert issues
    # Only the authenticated worker deadline-suppression shape can lower this count.
    attempt.update(published=0,outcome='DEADLINE')
    attempt['mechanism'].update(adapter_refusal={'kind':'DEADLINE'},suppressed_rows=3)
    issues=[];analyze.conditional_records(raw,issues);assert not issues
    attempt['mechanism']['suppressed_rows']=2
    issues=[];analyze.conditional_records(raw,issues);assert issues
