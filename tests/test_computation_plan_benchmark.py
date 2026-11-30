"""Independent mechanism-harness controls; no wall-clock inference assertions."""
from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'benchmarks/external'))
import computation_plan11_mechanism as m
import computation_plan11_campaign as campaign


def reference(case='branch_single',mode='shared'):
    spec=m.fixture(case)
    scopes=[tuple(v for v in f['scope'] if v not in spec['boundary']) if mode=='shared' else f['scope'] for f in spec['factors']]
    return m.independent_program(scopes,spec['cards'],spec['order'],spec['targets'])


def paired_records(case='branch_single',mode='shared'):
    ref=reference(case,mode); calls=3 if mode=='shared' else 1
    counts=dict(calls=calls,rows=49 if mode=='shared' else 1,forward_steps=ref['forward_steps']*calls,
        reverse_steps=ref['reverse_steps']*calls,root_seeds=ref['root_seeds']*calls,
        child_adjoints=ref['child_adjoints']*calls,numerators=ref['numerators']*calls,symbolic_rebuilds=0)
    if mode=='exact':counts['completed']=True
    work=dict(forward_buckets=ref['forward_steps'],reverse_buckets=ref['reverse_steps'],
        full_reverse_buckets=ref['forward_steps'],forward_bag_volume=ref['forward_bag_volume'],
        full_reverse_bag_volume=ref['forward_bag_volume'],reverse_bag_volume=ref['reverse_bag_volume'],
        forward_message_entries=sum(s['output_volume'] for s in ref['steps']),requested_numerators=ref['numerators'],
        root_count=len(ref['roots']),required_root_count=ref['root_seeds'],message_adjoint_count=ref['child_adjoints'],
        numerator_bag_volume=sum(ref['steps'][j]['volume'] for j in ref['requested']))
    plan=dict(schema='pgm.bucket-program/1',status='READY',construction_count=1,metadata_bytes=1000,fingerprint='a'*64,
        full_forward_retained=True,global_mass_retained=True,normalization_retained=True,
        work_counts=work,source_count=ref['source_count'],step_count=ref['forward_steps'],root_count=len(ref['roots']),execution_counts=counts)
    tape=dict(roots=ref['roots'],needed_steps=ref['needed'],needed_message_ids=ref['needed_messages'],
        requested_steps=ref['requested'],required_roots=sorted(ref['required_roots']),
        steps=[dict(var=s['var'],input_ids=s['inputs'],output_id=s['output'],union=s['union'],
            output_scope=s['output_scope'],volume=s['volume'],output_volume=s['output_volume']) for s in ref['steps']])
    numerical=dict(array_bytes='abc',rho='1/9007199254740992',root='0x1.2p+1',exponent=14,
        certificate=['0x1.0p+2'],rng_state='frozen')
    instrument=dict(shared_forward=ref['forward_steps']*calls,shared_backward=ref['reverse_steps']*calls,
        shared_root=calls,shared_rescale=20,exact_forward=ref['forward_steps'],exact_rescale=10)
    candidate=dict(schema=m.SCHEMA,case=case,mode=mode,seed=17,fixture=m.numerical_record(m.fixture(case)),
        reference_program=ref,truth_faults=[],numerical=numerical,numerical_sha256=m.fixed.digest(numerical),
        computation_plan=plan,program_tape=tape,execution_counts=counts,calls=calls,rows=49 if mode=='shared' else None,
        instrumented_counts=instrument,runtime={})
    baseline=deepcopy(candidate);baseline['computation_plan']=None;baseline['program_tape']=None
    baseline['instrumented_counts']['shared_backward']=ref['forward_steps']*calls
    baseline['instrumented_counts']['shared_rescale']=30;baseline['instrumented_counts']['exact_rescale']=20
    return baseline,candidate


def test_independent_reference_closes_consumers_not_other_branches():
    ref=reference()
    assert ref['forward_steps']==5 and ref['needed']==[0,1]
    assert ref['requested']==[0] and len(ref['roots'])==4 and ref['root_seeds']==1
    assert ref['child_adjoints']==1 and ref['numerators']==1


def test_empty_query_keeps_global_forward_and_all_roots():
    ref=reference('branch_empty')
    assert ref['forward_steps']==5 and len(ref['roots'])==4
    assert ref['needed']==ref['required_roots']==[] and ref['reverse_steps']==0


def test_all_query_keeps_every_reverse_step():
    ref=reference('branch_all')
    assert ref['needed']==list(range(5))


def test_zero_sibling_changes_requested_answer_and_normalizer():
    roots,numerators=m.exact_reference(m.fixture('branch_zero'))
    assert all(v==0 for v in roots.values())
    assert all(v==0 for row in numerators.values() for v in row.values())
    positive,_=m.exact_reference(m.fixture('branch_single'))
    assert all(v>0 for v in positive.values())


@pytest.mark.parametrize('mode',['shared','exact'])
def test_complete_comparison_needs_numerics_and_operation_reduction(mode):
    baseline,candidate=paired_records(mode=mode)
    result=m.compare(baseline,candidate)
    assert result['status']=='IDENTICAL' and result['counter_gate']=='PASS' and result['actual_work_reduced']


@pytest.mark.parametrize('field',['array_bytes','rho','root','exponent','certificate','rng_state'])
def test_numerical_change_is_never_ignored(field):
    baseline,candidate=paired_records();candidate['numerical'][field]='changed'
    candidate['numerical_sha256']=m.fixed.digest(candidate['numerical'])
    assert m.compare(baseline,candidate)['status']=='DIFFERENT'


def test_stale_numerical_digest_fails_closed():
    baseline,candidate=paired_records();candidate['numerical_sha256']='0'*64
    assert m.compare(baseline,candidate)['status']=='INVALID'


@pytest.mark.parametrize('flag',['full_forward_retained','global_mass_retained','normalization_retained'])
def test_global_obligation_mutation_invalidates_mechanism(flag):
    baseline,candidate=paired_records();candidate['computation_plan'][flag]=False
    assert m.compare(baseline,candidate)['status']=='INVALID'


@pytest.mark.parametrize('key',['forward_buckets','reverse_buckets','root_count','message_adjoint_count','forward_bag_volume'])
def test_self_reported_count_mutation_cannot_pass(key):
    baseline,candidate=paired_records();candidate['computation_plan']['work_counts'][key]+=1
    assert m.compare(baseline,candidate)['status']=='INVALID'


@pytest.mark.parametrize('key',['forward_steps','reverse_steps','root_seeds','child_adjoints','symbolic_rebuilds'])
def test_executed_count_mutation_cannot_pass(key):
    baseline,candidate=paired_records();candidate['computation_plan']['execution_counts'][key]+=1
    assert m.compare(baseline,candidate)['status']=='INVALID'


def test_instrumented_counter_must_independently_agree():
    baseline,candidate=paired_records();candidate['instrumented_counts']['shared_backward']+=1
    result=m.compare(baseline,candidate)
    assert result['status']=='IDENTICAL' and result['counter_gate']=='FAIL'


def test_tape_mutation_cannot_be_hidden_by_compact_summary():
    baseline,candidate=paired_records();candidate['program_tape']['steps'][0]['input_ids']=[4]
    assert m.compare(baseline,candidate)['status']=='INVALID'


def test_source_question_or_runtime_changes_are_incomparable():
    for key in ('fixture','case','seed','reference_program'):
        baseline,candidate=paired_records();candidate[key]='changed'
        assert m.compare(baseline,candidate)['status']=='INCOMPARABLE'
    baseline,candidate=paired_records();candidate['runtime']['numpy']='foreign'
    assert m.compare(baseline,candidate)['status']=='INCOMPARABLE'


def test_frozen_mechanism_inventory_is_bounded_and_reverses_confirmation():
    jobs=campaign.jobs()
    assert len(jobs)==len({j['job'] for j in jobs})==24
    assert sum(j['outer_seconds']+2 for j in jobs)<=400
    assert {j['case'] for j in jobs}==set(m.CASES)
    assert {j['seed'] for j in jobs}=={17,23}
    assert [j['arm'] for j in jobs[-4:]]==['candidate','baseline','candidate','baseline']


def test_diagnostics_are_not_inference_outputs():
    baseline,candidate=paired_records()
    result=m.compare(baseline,candidate)
    assert result['diagnostic_only'] is True and result['performance_claim'] is False


def test_empty_array_projection_keeps_shape_dtype_and_empty_byte_identity():
    import hashlib
    import numpy as np
    value=dict(response=np.empty((7,0),dtype=np.float64))
    encoded=m.numerical_record(value)
    array=encoded['mapping'][0][1]['array']
    assert array==dict(dtype=np.dtype(np.float64).str,shape=[7,0],sha256=hashlib.sha256(b'').hexdigest())
    assert m.numerical_record(np.empty((0,7)))!=m.numerical_record(np.empty((7,0)))


def test_nonempty_array_projection_is_identical_to_existing_checker():
    import numpy as np
    value=dict(response=np.arange(12,dtype=np.float64).reshape(3,4)[:,::2],tuple=(1,2.5),fraction=m.F(1,3))
    assert m.numerical_record(value)==m.fixed.canonical(value)


def freeze_arguments(tmp_path,monkeypatch):
    baseline=tmp_path/'baseline';candidate=tmp_path/'candidate'
    monkeypatch.setattr(campaign.inherited,'git',lambda root,*args: campaign.BASELINE if Path(root)==baseline else 'c'*40)
    monkeypatch.setattr(campaign.inherited,'source_manifest',lambda root: {})
    monkeypatch.setattr(campaign,'identity',lambda config: None)
    return ['freeze','--run-dir',str(tmp_path/'run'),'--baseline-root',str(baseline),
            '--candidate-root',str(candidate),'--candidate-commit','c'*40]


def test_actual_main_freeze_accepts_own_lock_but_rejects_repeated_freeze(tmp_path,monkeypatch):
    args=freeze_arguments(tmp_path,monkeypatch)
    assert campaign.main(args)==0
    folder=tmp_path/'run';frozen=(folder/'FREEZE.json').read_bytes()
    assert (folder/'.runner.lock').is_file()
    assert json.loads(frozen)['jobs']==campaign.jobs()
    with pytest.raises(RuntimeError,match='empty apart from'):
        campaign.main(args)
    assert (folder/'FREEZE.json').read_bytes()==frozen


def test_actual_main_freeze_rejects_other_existing_content(tmp_path,monkeypatch):
    args=freeze_arguments(tmp_path,monkeypatch);folder=tmp_path/'run';folder.mkdir()
    (folder/'unexpected').write_text('preserve me')
    with pytest.raises(RuntimeError,match='empty apart from'):
        campaign.main(args)
    assert not (folder/'FREEZE.json').exists() and (folder/'unexpected').read_text()=='preserve me'


@pytest.mark.parametrize('kind',['directory','symlink'])
def test_freeze_exception_is_only_for_a_regular_lock(tmp_path,monkeypatch,kind):
    from types import SimpleNamespace
    freeze_arguments(tmp_path,monkeypatch);folder=tmp_path/'run';folder.mkdir();lock=folder/'.runner.lock'
    if kind=='directory':lock.mkdir()
    else:
        target=tmp_path/'target';target.write_text('');lock.symlink_to(target)
    with pytest.raises(RuntimeError,match='empty apart from'):
        campaign.freeze(SimpleNamespace(run_dir=folder))


def test_real_tiny_git_repository_freezes_with_actual_identity_helpers(tmp_path,monkeypatch):
    import subprocess
    repo=tmp_path/'tiny';repo.mkdir();package=repo/'src/pgm';package.mkdir(parents=True)
    (package/'__init__.py').write_text("__version__='test'\n")
    subprocess.run(['git','init','-q',str(repo)],check=True)
    subprocess.run(['git','-C',str(repo),'add','src'],check=True)
    subprocess.run(['git','-C',str(repo),'-c','user.name=Harness control','-c','user.email=harness@example.invalid',
                    'commit','-q','-m','Tiny source identity'],check=True)
    head=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
    monkeypatch.setattr(campaign,'BASELINE',head)
    run=tmp_path/'run'
    args=['freeze','--run-dir',str(run),'--baseline-root',str(repo),'--candidate-root',str(repo),'--candidate-commit',head]
    assert campaign.main(args)==0
    config=json.loads((run/'FREEZE.json').read_text())
    expected=campaign.inherited.source_manifest(repo)
    assert expected['src/pgm/__init__.py']==campaign.sha(package/'__init__.py')
    assert all(root['source_manifest']==expected and root['commit']==head for root in config['roots'].values())
    campaign.identity(config)
    before=(run/'FREEZE.json').read_bytes()
    with pytest.raises(RuntimeError,match='empty apart from'):campaign.main(args)
    assert (run/'FREEZE.json').read_bytes()==before
    (package/'__init__.py').write_text("__version__='changed'\n")
    with pytest.raises(RuntimeError,match='Commit all source'):campaign.identity(config)
