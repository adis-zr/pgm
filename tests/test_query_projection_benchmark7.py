"""Round7 benchmark controls: contracts, physical-work evidence and strict preservation."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

HERE=Path(__file__).resolve().parents[1]/'benchmarks/external'
sys.path.insert(0,str(HERE))
import run_query_projection7 as runner
import analyze_query_projection7 as analyze
import unprojected_ablation7 as ablation


def task(tmp_path):
    model=tmp_path/'m.uai';model.write_text('MARKOV\n2\n3 2\n0\n')
    evidence=tmp_path/'m.uai.evid';evidence.write_text('0\n')
    return dict(name='m',model=str(model),evidence=str(evidence),requested_variables=[1],
        queries=[[1,0],[1,1]],requested_coordinates=[[1,0],[1,1]])


def test_inherited_panels_and_prospective_matrix():
    full=runner.task_inventory('all_marginal');query=runner.task_inventory('query')
    assert len(full)==61 and len(query)==60
    assert len(full)*len(runner.ARMS)*2==488
    assert len(query)*len(runner.QUERY_ARMS)*2==600
    assert all(t['exposure_status']=='exposed_regression' for t in full+query)
    plan=json.loads(runner.PROTOCOL_PATH.read_text())
    assert plan['baseline_commit']=='b26959890dcf75c1fa72f822d31482655d4dad39'
    assert plan['unseen_expected_cells']==80
    assert sum(v for k,v in plan['budget'].items() if k!='total_ceiling_seconds')==12000
    assert plan['policy_versions']['PGM_AUTOMATIC']=='structural-portfolio-8'


def test_commands_keep_contract_and_charge_full_comparator(tmp_path):
    plan=json.loads(runner.PROTOCOL_PATH.read_text())
    config=dict(runtime_python='/python',libdai_binary='/libdai',protocol=plan,
        epsilon='1/200',delta='1/1000000',roots={k:dict(path='/missing/'+k) for k in ['baseline','candidate']})
    selected=runner.task_inventory('query')[0]
    for arm in runner.QUERY_ARMS:
        command=runner.command(config,selected,arm,1,tmp_path)
        assert '--policy' not in command
        if arm in runner.POLICIES:
            assert command.count('--query')==len(selected['queries'])
            assert command[command.index('--budget')+1]==str(selected['outer_seconds']-.5)
            assert runner.cell_contract(config,selected,arm)['policy_version']==plan['policy_versions'][arm]
        else:
            assert command[1:3]==[selected['model'],selected['evidence']]
            assert '--query' not in command
    assert runner.command(config,selected,'PGM_UNPROJECTED',1,tmp_path)[1].endswith('/unprojected_ablation7.py')


def test_ablation_keeps_request_and_changes_private_forecast_and_execution_seam(monkeypatch):
    from pgm.policies import automatic
    seen=[]
    def original(meta,request,remaining,*,project_stream=True):
        seen.append((meta,request,remaining,project_stream))
        return [{'configuration':{'query_stream_projection':project_stream},'risk':'unchanged'}]
    monkeypatch.setattr(automatic,'candidates',original)
    monkeypatch.setattr(automatic,'record',automatic.record)
    request=SimpleNamespace(queries=((2,0),),delta='1/1000000');risk=deepcopy(automatic.RISK_SHARES)
    ablation.install();result=automatic.candidates({'known':'structure'},request,8)
    assert seen==[({'known':'structure'},request,8,False)]
    assert request.queries==((2,0),)
    assert result==[{'configuration':{'query_stream_projection':False},'risk':'unchanged'}]
    assert automatic.RISK_SHARES==risk
    assert automatic.record()['benchmark_ablation']=='unprojected_stream'


def test_query_comparator_validates_every_mar_coordinate_before_crop(tmp_path):
    selected=task(tmp_path)
    (tmp_path/'side.json').write_text(json.dumps({'converged':True,'phases_s':{'total':2.0}}))
    (tmp_path/'output.MAR').write_text('MAR\n2\n3 .2 .3 .5\n2 .25 .75\n')
    result=runner.check_libdai_query(tmp_path,selected)
    assert result['requested_points']=={'1:0':.25,'1:1':.75}
    assert result['full_mar_coordinates']==5 and result['output_coordinates']==2 and result['K']==2
    assert result['solver_wall_s']==2.0 and result['guarantee']=='POINT_ONLY'
    assert result['charged_wall']=='full_supervised_end_to_end'
    # Even an unrequested invalid distribution invalidates the raw comparator output.
    (tmp_path/'output.MAR').write_text('MAR\n2\n3 .2 .3 .6\n2 .25 .75\n')
    with pytest.raises(ValueError,match='MAR probability row'):
        runner.check_libdai_query(tmp_path,selected)


@pytest.mark.parametrize('query', [[[1,0],[1,0]],[[2,0]],[[0,3]]])
def test_query_comparator_rejects_invalid_request(tmp_path,query):
    selected=task(tmp_path);selected['queries']=query
    with pytest.raises(ValueError,match='Invalid requested'):
        runner.requested_coordinates(selected)


def coverage_records(tmp_path):
    selected=task(tmp_path);rows=[];delivered={}
    for rep in [1,2]:
        for arm in ['BASE_AUTOMATIC','PGM_AUTOMATIC']:
            key=('m',arm,rep);rows.append(dict(task='m',arm=arm,replicate=rep,complete_within_contract=True))
            delivered[key]={'1:0':{},'1:1':{}}
    return selected,rows,delivered


def test_one_repeat_coordinate_and_variable_loss_cannot_hide_behind_confirmed_summary(tmp_path):
    selected,rows,delivered=coverage_records(tmp_path)
    delivered[('m','PGM_AUTOMATIC',1)]={'1:0':{}}
    coordinate=analyze.query_coordinate_preservation(rows,delivered,{'m':selected},[1,2])
    variables=analyze.distribution_progress(rows,delivered,{'m':selected},[1,2])['baseline_comparison']
    assert coordinate['decision']==variables['decision']=='FAIL'
    assert coordinate['confirmed_losses']==variables['confirmed_variable_losses']==[]
    assert coordinate['all_per_replicate_losses']==[{'task':'m','replicate':1,'coordinates':['1:1']}]
    assert analyze.variable_coverage(selected,{'1:0':{}})==set()


def test_one_repeat_completion_loss_is_release_hold(tmp_path):
    selected,rows,_=coverage_records(tmp_path)
    for row in rows:
        if row['arm']=='PGM_AUTOMATIC' and row['replicate']==1:row['complete_within_contract']=False
    result=analyze.completion_preservation(rows,{'m':selected},[1,2])
    assert result['decision']=='FAIL'
    assert result['per_repeat_losses']==[{'task':'m','replicate':1}]


def projection_stats():
    return dict(query_projection=True,query_variables=[1,3],recovered_variables=[1,3],
        recovery_counter_scope='completed components',configurations=4,adds=30,mults=40,
        tree_updates=4,source_entries_validated=30,source_conversions_checked=30,
        recovery_adds=6,numerator_mults=8,suffix_mults=0,
        full_recovery_adds=12,full_recovery_mults=24,omitted_recovery_adds=6,omitted_recovery_mults=16)


def projection_raw(stats,arm='PGM_AUTOMATIC'):
    certificate={'components':[{'conditioned':[0,1],'independent':[2,3],'recovered_variables':[1,3],
        'configurations':4,'normalizer_float':2.0}]}
    return {('m',arm,1):dict(attempts=[dict(published=2,outcome='COMPLETE',mechanism={'stats':stats,'certificate':certificate})])}


def test_valid_projection_counters_and_source_work_are_retained():
    issues=[];records=analyze.projection_records(projection_raw(projection_stats()),issues)
    assert not issues and len(records)==1
    assert records[0]['stats']['source_entries_validated']==30
    assert records[0]['stats']['configurations']==4


@pytest.mark.parametrize('field,value', [('recovery_adds',True),('omitted_recovery_mults',-1),
    ('full_recovery_adds',11),('full_recovery_mults',13),('adds',1),('mults',1),
    ('recovered_variables',[0]),('query_variables',[1,1]),('query_variables',[[1]]),('recovery_counter_scope','all work')])
def test_projection_counter_false_claims_are_faults(field,value):
    stats=projection_stats();stats[field]=value;issues=[]
    analyze.projection_records(projection_raw(stats),issues)
    assert issues


def test_unprojected_arm_cannot_claim_projected_native_work():
    issues=[];analyze.projection_records(projection_raw(projection_stats(),'PGM_UNPROJECTED'),issues)
    assert issues


def test_mechanism_requires_native_work_and_both_repeats():
    plan=dict(mechanism={'target':['m']});rows=[];records=[]
    for rep in [1,2]:
        rows.extend([dict(task='m',arm='PGM_AUTOMATIC',replicate=rep,complete_within_contract=True,wall_s=1.),
                     dict(task='m',arm='PGM_UNPROJECTED',replicate=rep,complete_within_contract=True,wall_s=2.)])
        records.append(dict(task='m',arm='PGM_AUTOMATIC',replicate=rep,published=2,stats=projection_stats(),certificate_audit={'status':'CHECKED'}))
    result=analyze.mechanism_analysis(rows,{},[1,2],{}, {},records,plan)
    assert result['target_decision']=='SUPPORTED'
    records[1]['published']=0
    assert analyze.mechanism_analysis(rows,{},[1,2],{}, {},records,plan)['target_decision']=='NOT_SUPPORTED'
    records=[]
    assert analyze.mechanism_analysis(rows,{},[1,2],{}, {},records,plan)['target_decision']=='NOT_SUPPORTED'


def test_partial_failures_have_no_latency_denominator():
    rows=[]
    for rep in [1,2]:
        for arm in ['PGM_AUTOMATIC','LIBDAI_JT']:
            rows.append(dict(task='m',arm=arm,replicate=rep,complete_within_contract=arm!='LIBDAI_JT',wall_s=20))
    pair=analyze.prior.compare_pair(rows,{'m':{}},[1,2],'PGM_AUTOMATIC','LIBDAI_JT')
    assert pair['mutual_both']==[] and pair['median_wall_ratio'] is None


def test_component_work_audit_rejects_changed_denominator_or_mask():
    stats=projection_stats();certificate=projection_raw(stats)[('m','PGM_AUTOMATIC',1)]['attempts'][0]['mechanism']['certificate']
    assert analyze.projection_certificate_audit(stats,certificate)['status']=='CHECKED'
    for field,value in [('configurations',3),('normalizer_float',0.0),('recovered_variables',[1])]:
        broken=deepcopy(certificate);broken['components'][0][field]=value
        assert analyze.projection_certificate_audit(stats,broken)['status']=='INVALID'
    assert analyze.projection_certificate_audit(stats,None)['status']=='UNAVAILABLE'


def test_unseen_manifest_has_unique_unexposed_model_bytes_and_frozen_hash_queries():
    selected=runner.task_inventory('unseen');exposed={t['model_sha256'] for t in runner.task_inventory('all_marginal')}
    assert len(selected)==10 and len({t['model_sha256'] for t in selected})==10
    assert not ({t['model_sha256'] for t in selected}&exposed)
    assert all(t['outer_seconds']==8 and t['pgm_seconds']==7.5 and t['profile']=='single8' for t in selected)
    assert all(t['queries']==t['requested_coordinates'] and len(t['requested_variables'])==1 for t in selected)
    assert all(runner.coordinate_hash(t['queries'])==t['query_sha256'] for t in selected)


def test_descriptive_groups_keep_partial_out_of_latency_and_crop_bp_error(tmp_path):
    selected=task(tmp_path);selected['family']='fixture';rows=[]
    for rep in [1,2]:
        for arm in ['PGM_AUTOMATIC','LIBDAI_JT','LIBDAI_BP']:
            rows.append(dict(task='m',arm=arm,replicate=rep,wall_s=2 if arm=='PGM_AUTOMATIC' else 1,
                complete_within_contract=True,converged_within_contract=arm=='LIBDAI_BP'))
    pair=analyze.prior.compare_pair(rows,{'m':selected},[1,2],'PGM_AUTOMATIC','LIBDAI_JT')
    points={}
    for rep in [1,2]:
        points['m','LIBDAI_JT',rep]={(0,0):.01,(1,0):.25,(1,1):.75}
        points['m','LIBDAI_BP',rep]={(0,0):.99,(1,0):.3,(1,1):.7}
    output=analyze.descriptive_comparisons(rows,{'m':selected},[1,2],{'automatic_vs_jt':pair},points)
    assert output['scaling_by_variable_count']['automatic_vs_jt']['1-100']['median_wall_ratio']==2
    assert output['comparisons_by_family']['automatic_vs_jt']['fixture']['mutual_tasks']==1
    assert len(output['bp_vs_jt'])==2
    assert all(r['max_absolute_error']==pytest.approx(.05) and r['compared_coordinates']==2 for r in output['bp_vs_jt'])


@pytest.mark.parametrize('queries', [(0,), (2,), (4,), (0,3), ()])
def test_component_work_audit_agrees_with_genuine_production_stream(queries):
    from fractions import Fraction as F
    import time
    from pgm.algorithms.structural import stream_float
    model=dict(cards=[2]*5,evidence={},factors=[
        dict(scope=(b,a),values=[F(1+(7*j+a+3*b)%13,17) for j in range(4)])
        for a in (0,1) for b in (2,3,4)])
    result=stream_float.solve(model,deadline=time.monotonic()+30,query_variables=queries)
    assert analyze.projection_certificate_audit(result['stats'],result['certificate'])['status']=='CHECKED'
    issues=[];raw={('m','PGM_AUTOMATIC',1):dict(attempts=[dict(published=2*len(queries),outcome='COMPLETE',
        mechanism={'stats':result['stats'],'certificate':result['certificate']})])}
    assert analyze.projection_records(raw,issues) and not issues


def test_failed_native_diagnostics_do_not_claim_the_fallback_produced_projected_rows():
    stats=projection_stats()
    raw={('m','PGM_AUTOMATIC',1):dict(attempts=[dict(published=2,outcome='COMPLETE',
        mechanism={'stats':{'components':[{'route':'stream','discovery':[
            {'kind':'binary64_attempt','status':'range_refusal','stats':stats}],
            'stats':{'solver':'exact_reference'},'certificate':{'method':'exact'}}]}})])}
    issues=[];records=analyze.projection_records(raw,issues)
    assert not issues and len(records)==1
    assert records[0]['certificate_audit']['status']=='UNAVAILABLE'


def test_public_query_result_nesting_binds_projected_native_certificate(tmp_path, monkeypatch):
    from pgm import infer
    model=tmp_path/'bipartite.uai'
    scopes=[(a,b) for a in (0,1) for b in (2,3,4)]
    lines=['MARKOV','5','2 2 2 2 2',str(len(scopes))]
    lines += ['2 '+str(a)+' '+str(b) for a,b in scopes]
    for _ in scopes:lines += ['4','1 2 3 5']
    model.write_text('\n'.join(lines)+'\n');model.with_suffix('.uai.evid').write_text('0\n')
    result=infer(model,queries=((3,0),(3,1)),budget=5,delta='0').to_dict()
    assert result['outcome']=='COMPLETE' and result['published']==2
    # The ranker now prefers identity here. Check the actual query projection,
    # then exercise the same public stream audit after a typed first refusal.
    from pgm import switchboard
    attempt, = result['attempts']
    assert result['planning']['method_choice']['selected'] == attempt['structural_route'] == 'support'
    assert attempt['mechanism']['certificate']['query_variables'] == [3]
    assert attempt['mechanism']['certificate']['order'] == attempt['configuration']['native_exact']['identity']['order']
    run = switchboard.run_attempt
    def decline_identity(choice, request, deadline, directory, number):
        if number == 0:
            assert choice['structural_route'] == 'support'
            return None, dict(backend='structural', outcome='MEMORY', accepted=False, delta='0')
        return run(choice, request, deadline, directory, number)
    monkeypatch.setattr(switchboard, 'run_attempt', decline_identity)
    result=infer(model,queries=((3,0),(3,1)),budget=5,delta='0').to_dict()
    assert result['outcome']=='COMPLETE' and result['published']==2
    assert result['attempts'][1]['structural_route']=='stream'
    issues=[];records=analyze.projection_records({('m','PGM_AUTOMATIC',1):result},issues)
    assert not issues and records
    assert any(r['certificate_audit']['status']=='CHECKED' and r['published']>0 for r in records)
