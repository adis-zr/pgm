"""Prospective benchmark-contract controls; no performance inference is run."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sys
from fractions import Fraction as F
import pytest

HERE=Path(__file__).resolve().parents[1]/'benchmarks/external'
sys.path.insert(0,str(HERE))
import query_reader5 as reader
import run_performance5 as runner
import force_backend5 as forcing


def fixture(tmp_path,epsilon='1/200',delta='1/1000000',mode='auto'):
    model=tmp_path/'model.uai';model.write_text('MARKOV\n2\n2 2\n0\n')
    evidence=model.with_suffix('.uai.evid');evidence.write_text('0\n')
    task=dict(name='test',model=str(model),evidence=str(evidence),model_sha256=runner.sha(model),evidence_sha256=runner.sha(evidence),queries=[[0,0],[0,1]])
    contract=dict(reader='public',policy='automatic',policy_version='test/1',epsilon=epsilon,delta=delta,mode=mode,backends_allowed=['structural'],risk_shares={'structural':'0','block':'1/2','quotient':'1/4','response':'1/4'})
    raw=dict(policy='automatic',policy_version='test/1',epsilon=epsilon,delta=delta,mode=mode,K=2,published=2,outcome='COMPLETE',guarantee='EXACT',positive_mass_witness=True,hard_deadline_respected=True,wall_s=.2,
             binding={key:task[key] for key in ('model_sha256','evidence_sha256')},risk_allocations={key:str(F(value)*F(delta)) for key,value in contract['risk_shares'].items()},
             answers=[dict(variable=0,state=a,lo='1/2',hi='1/2',point='1/2',guarantee='EXACT') for a in range(2)],attempts=[])
    path=tmp_path/'result.json';path.write_text(json.dumps(raw))
    return task,contract,raw,path


def test_selected_inventory_is_exact_not_all_marginals(tmp_path):
    task,contract,raw,path=fixture(tmp_path)
    checked=reader.check_pgm(path,task,contract,8)
    assert checked['output_valid'] and checked['contract_valid'] and checked['all_queries_returned']
    raw['answers'].append(dict(variable=1,state=0,guarantee='NOT_PUBLISHED'));path.write_text(json.dumps(raw))
    checked=reader.check_pgm(path,task,contract,8)
    assert not checked['output_valid'] and 'unexpected coordinate' in checked['validation_faults']


def test_epsilon_is_per_contract(tmp_path):
    task,contract,raw,path=fixture(tmp_path,epsilon='1/20')
    for row in raw['answers']:row.update(lo='9/20',hi='11/20',guarantee='DETERMINISTIC')
    raw['guarantee']='DETERMINISTIC';path.write_text(json.dumps(raw))
    assert reader.check_pgm(path,task,contract,8)['output_valid']
    contract['epsilon']='1/200'
    assert not reader.check_pgm(path,task,contract,8)['output_valid']


def test_deterministic_mode_and_zero_risk_are_not_relaxed(tmp_path):
    task,contract,raw,path=fixture(tmp_path,delta='0',mode='deterministic')
    assert reader.check_pgm(path,task,contract,8)['contract_valid']
    raw['mode']='auto';raw['guarantee']='PAC'
    for row in raw['answers']:row['guarantee']='PAC'
    path.write_text(json.dumps(raw));checked=reader.check_pgm(path,task,contract,8)
    assert not checked['contract_valid']
    assert 'requested mode mismatch' in checked['contract_faults']
    assert 'PAC publication with zero requested risk' in checked['contract_faults']


def test_late_query_result_cannot_claim_completion(tmp_path):
    task,contract,raw,path=fixture(tmp_path);raw.update(wall_s=7.6,api_wall_s=.1,requested_budget_s=7.4,api_hard_deadline_respected=True);path.write_text(json.dumps(raw))
    frozen=dict(budget_s=8,pgm_allowance_s=7.5,protocol=dict(output_validation=dict(claimed_publication_timestamps='finite_within_cli_and_recorded_api_budgets')))
    receipt=dict(wall_s=7.7,outcome='COMPLETED',returncode=0,cleanup_unresolved=False,group_empty_at_receipt=True,nested_groups_live_at_receipt=0)
    assert not reader.check_public_output(frozen,path,task,contract,receipt)['contract_valid']


def test_frozen_query_panel_is_balanced_nested_and_bounded():
    protocol=json.loads((HERE/'PERFORMANCE_ROUND5_PLAN.json').read_text());tasks=runner.task_inventory('query',protocol)
    assert len(tasks)==60 and len({t['original_task'] for t in tasks})==10
    assert sum(t['outer_seconds'] for t in tasks)*len(runner.QUERY_ARMS)*2==5040
    assert all(t['pgm_seconds']==t['outer_seconds']-.5 for t in tasks)
    for name in {task['original_task'] for task in tasks}:
        profiles={task['profile']:task for task in tasks if task['original_task']==name}
        assert set(map(tuple,profiles['single8']['queries']))<=set(map(tuple,profiles['small8']['queries']))
        assert profiles['all8']['queries'] is None
        assert profiles['single8_deterministic']['delta']=='0' and profiles['single8_deterministic']['mode']=='deterministic'
        for task in profiles.values():assert runner.coordinate_hash(task['requested_coordinates'])==task['query_sha256']


def test_forcing_preserves_configuration_and_risk(monkeypatch):
    import pgm.switchboard as switchboard
    from pgm.policies import automatic
    original_record=automatic.record
    choices=[dict(backend='structural',allowance_fraction=.25,structural_route='support',configuration={'checked':True},reason='checked native')]
    monkeypatch.setattr(switchboard,'candidate_plan',lambda *args,**kwargs:deepcopy(choices))
    # Record original so monkeypatch teardown restores both dynamic replacements.
    monkeypatch.setattr(automatic,'record',original_record)
    risks=deepcopy(automatic.RISK_SHARES);forcing.install('structural')
    from types import SimpleNamespace
    selected=switchboard.candidate_plan({},SimpleNamespace(mode='exact'),8)
    assert len(selected)==1 and selected[0]['allowance_fraction']==1
    assert selected[0]['configuration']=={'checked':True} and selected[0]['structural_route']=='support'
    assert automatic.RISK_SHARES==risks
    assert automatic.record()['benchmark_forced_backend']=='structural'


def test_reader_rejects_policy_risk_and_unresolved_cleanup_mutations(tmp_path):
    task,contract,raw,path=fixture(tmp_path)
    for mutate, expected in [(lambda d:d.update(policy='accepted'),'policy'),
                             (lambda d:d.update(risk_allocations={'block':'1'}),'risk'),
                             (lambda d:d.update(attempts=[dict(backend='structural',outcome='CLEANUP_UNRESOLVED')]),'cleanup')]:
        changed=deepcopy(raw);mutate(changed);path.write_text(json.dumps(changed))
        checked=reader.check_pgm(path,task,contract,8)
        assert not checked['contract_valid'], expected


def test_forced_selection_miss_is_not_a_failed_latency_ratio():
    import analyze_performance5 as analyze
    task=dict(name='x--single8',original_task='x',profile='single8',family='fixture',requested_coordinates=[[0,0],[0,1]],requested_variables=[0],outer_seconds=8,epsilon='1/200',delta='1/1000000',mode='auto')
    rows=[]
    for repeat in (1,2):
        rows.append(dict(task=task['name'],arm='PGM_AUTOMATIC',replicate=repeat,complete_within_contract=False,published=0,K=2,wall_s=8,job='auto'+str(repeat)))
        rows.append(dict(task=task['name'],arm='FORCE_STRUCTURAL',replicate=repeat,complete_within_contract=True,published=2,K=2,wall_s=.3,job='force'+str(repeat)))
    result=analyze.query_analysis(rows,{task['name']:task},[1,2],{'PGM_AUTOMATIC':[],'FORCE_STRUCTURAL':[task['name']]},{},{})
    assert result['selection_misses']==[task['name']]
    assert result['records'][0]['automatic_over_fastest_forced_per_repeat'] is None
    assert result['unresolved_tested_contracts']==[]


def test_forced_candidate_provenance_requires_source():
    import analyze_performance5 as analyze
    key=('x','PGM_FORCE_STRUCTURAL',1)
    row=dict(variable=0,state=0,lo='1/2',hi='1/2',point='1/2',guarantee='EXACT')
    raw=dict(answers=[row],backend='structural',publication_sources=[dict(backend='structural',attempt=0,published=1)],attempts=[dict(backend='structural',published=1,mechanism={})])
    delivered={key:{'0:0':dict(lo='1/2',hi='1/2',point='1/2',label='EXACT')}}
    issues=[];analyze.prior.publication_provenance({key:raw},delivered,issues)
    assert issues
    raw['answers'][0]['source']=dict(backend='structural',attempt=0)
    issues=[];analyze.prior.publication_provenance({key:raw},delivered,issues)
    assert not issues


def test_candidate_radius_remains_nonpublishing_diagnostic():
    import analyze_performance5 as analyze
    raw=dict(answers=[],attempts=[dict(backend='block',mechanism=dict(query_scope=dict(original_variables=[0],candidate_worst_radius_before_publication=.25,candidate_radius_note='diagnostic only')))])
    record=analyze.work_record(raw)
    assert record['actual_producers']=={}
    assert record['nonpublishing_candidate_radii'][0]['radius']==.25
    assert record['nonpublishing_candidate_radii'][0]['published_answer'] is False


def test_forced_structural_reprices_quarter_refusal_for_full_allowance(monkeypatch):
    from types import SimpleNamespace
    import pgm.switchboard as switchboard
    from pgm.policies import automatic
    request=SimpleNamespace(mode='auto',memory_mib=3072)
    forecast=dict(order=[0],sum_product=automatic.NATIVE_ROWS_PER_SECOND*4,native_bytes_estimate=1024)
    meta=dict(native_forecast=forecast,pairwise_forest=False)
    assert automatic._admitted_identity(meta,request,2) is None
    original_record=automatic.record
    monkeypatch.setattr(switchboard,'candidate_plan',lambda *args,**kwargs:[dict(backend='structural',allowance_fraction=.25,structural_route='support',configuration={'native_exact':{'identity':None}})])
    monkeypatch.setattr(automatic,'record',original_record)
    forcing.install('structural')
    choice=switchboard.candidate_plan(meta,request,8)[0]
    assert choice['configuration']['native_exact']['identity']==forecast
    assert choice['configuration']['native_exact']['source_dag_fallback'] is True
    assert choice['allowance_fraction']==1


def test_one_repeat_completion_not_labelled_failure_in_both():
    import analyze_performance5 as analyze
    task=dict(name='x--single8',original_task='x',profile='single8',family='fixture',requested_coordinates=[[0,0],[0,1]],requested_variables=[0],outer_seconds=8,epsilon='1/200',delta='1/1000000',mode='auto')
    rows=[]
    for repeat in (1,2):
        rows.append(dict(task=task['name'],arm='PGM_AUTOMATIC',replicate=repeat,complete_within_contract=(repeat==1),published=2 if repeat==1 else 0,K=2,wall_s=1 if repeat==1 else 8,job='auto'+str(repeat)))
        rows.append(dict(task=task['name'],arm='FORCE_STRUCTURAL',replicate=repeat,complete_within_contract=True,published=2,K=2,wall_s=.3,job='force'+str(repeat)))
    result=analyze.query_analysis(rows,{task['name']:task},[1,2],{'PGM_AUTOMATIC':[],'FORCE_STRUCTURAL':[task['name']]},{},{})
    assert result['selection_misses']==[]
    assert result['one_repeat_selection_misses']==[task['name']]


def test_archived_native_tampering_is_rejected(tmp_path,monkeypatch):
    import analyze_performance5 as analyze
    repository=tmp_path/'repo';repository.mkdir();harness=repository/'benchmarks/external';harness.mkdir(parents=True)
    source=repository/'src.py';source.write_text('source')
    manifest=harness/'INPUT.json';manifest.write_text('{}')
    packet=tmp_path/'packet';packet.mkdir();native=packet/'native.bin';native.write_bytes(b'checked bytes');digest=runner.sha(native)
    monkeypatch.setattr(analyze.runner,'REPO',repository);monkeypatch.setattr(analyze.runner,'HERE',harness)
    frozen=dict(libdai_binary='/creator/jt',libdai_sha256=digest,libdai_qualification_path='/creator/qualification',libdai_qualification_sha256=digest,
        roots=dict(candidate=dict(natives={'/creator/kernel':digest},sources={'src.py':runner.sha(source)})),
        input_manifests={'INPUT.json':runner.sha(manifest)},archived_artifacts={name:dict(path='native.bin',sha256=digest) for name in ('/creator/jt','/creator/qualification','/creator/kernel')})
    issues=[];analyze.check_archived_identity(packet,frozen,issues);assert not issues
    native.write_bytes(b'tampered')
    issues=[];analyze.check_archived_identity(packet,frozen,issues);assert any('hash differs' in issue for issue in issues)


def test_query_coordinate_loss_cannot_hide_behind_one_seed_completion():
    import analyze_performance5 as analyze
    rows=[dict(task='x',arm=arm,replicate=r,complete_within_contract=(arm=='BASE_AUTOMATIC' and r==1)) for arm in ('BASE_AUTOMATIC','PGM_AUTOMATIC') for r in (1,2)]
    delivered={('x','BASE_AUTOMATIC',r):{'0:0':{}} for r in (1,2)}
    result=analyze.query_coordinate_preservation(rows,delivered,{'x':{}},[1,2])
    assert result['decision']=='FAIL'
    assert result['confirmed_losses'][0]['coordinates']==['0:0']


def test_launch_identity_distinguishes_baseline_and_candidate():
    import analyze_performance5 as analyze
    frozen=dict(roots={'baseline':dict(path='/baseline',native_cache='/base-cache'),'candidate':dict(path='/candidate',native_cache='/candidate-cache')},compilers=dict(CC='/cc',CXX='/cxx'))
    assert analyze.launch_environment(frozen,'BASE_AUTOMATIC')['PYTHONPATH']=='/baseline/src'
    assert analyze.launch_environment(frozen,'PGM_AUTOMATIC')['PYTHONPATH']=='/candidate/src'
    assert analyze.launch_environment(frozen,'FORCE_BLOCK')['PGM_NATIVE_CACHE']=='/candidate-cache'
