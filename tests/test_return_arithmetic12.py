"""The fixed-work gate compares the same shared-plan family, not old full recovery."""
from copy import deepcopy
from benchmarks.external import return_arithmetic12 as h


def record():
    numerical={'value':'0x1.0000000000000p-1','empty':[]}
    return dict(schema=h.mechanism.SCHEMA,case='fixture',mode='shared',seed=17,
        fixture={'bound':True},reference_program={'forward_steps':3,'reverse_steps':1},
        runtime={key:'same' for key in ('python','numpy','machine','byteorder','thread_environment',
            'native_modules','mapped_numerical_libraries')},truth_faults=[],
        numerical=numerical,numerical_sha256=h.mechanism.fixed.digest(numerical),
        instrumented_counts={'shared_forward':9,'shared_backward':3,'shared_rescale':12})


def test_inventory_is_12_pairs_within_reserved_ceiling():
    jobs=h.jobs()
    assert len(jobs)==24 and len({j['job'] for j in jobs})==24
    assert sum(j['outer_seconds']+2 for j in jobs)<=300
    assert len({(j['mode'],j['case'],j['seed']) for j in jobs})==12
    assert {j['seed'] for j in jobs}=={17,23}


def test_identical_same_family_needs_no_new_reduction(monkeypatch):
    seen=[]
    monkeypatch.setattr(h.mechanism,'plan_faults',lambda r: seen.append(r) or [])
    left=record();right=deepcopy(left)
    result=h.compare(left,right)
    assert result['status']=='IDENTICAL' and result['counter_gate']=='PASS'
    assert len(seen)==2 and 'actual_work_reduced' not in result
    assert result['performance_claim'] is False


def test_changed_bit_is_not_identical_even_with_recomputed_digest(monkeypatch):
    monkeypatch.setattr(h.mechanism,'plan_faults',lambda r: [])
    left=record();right=deepcopy(left)
    right['numerical']['value']='0x1.0000000000001p-1'
    right['numerical_sha256']=h.mechanism.fixed.digest(right['numerical'])
    assert h.compare(left,right)['status']=='DIFFERENT'


def test_stale_digest_and_same_wrong_counters_are_rejected(monkeypatch):
    monkeypatch.setattr(h.mechanism,'plan_faults',lambda r: [])
    left=record();right=deepcopy(left);right['numerical_sha256']='0'*64
    assert h.compare(left,right)['status']=='INVALID'
    left=record();left['instrumented_counts']['shared_backward']=9
    assert h.compare(left,deepcopy(left))['status']=='INVALID'


def test_different_traffic_counters_fail_counter_gate(monkeypatch):
    monkeypatch.setattr(h.mechanism,'plan_faults',lambda r: [])
    left=record();right=deepcopy(left);right['instrumented_counts']['shared_rescale']+=1
    result=h.compare(left,right)
    assert result['status']=='IDENTICAL' and result['counter_gate']=='FAIL'


def test_both_plan_checks_and_runtime_identity_matter(monkeypatch):
    monkeypatch.setattr(h.mechanism,'plan_faults',lambda r: ['missing'] if r.get('bad') else [])
    left=record();right=deepcopy(left);left['bad']=True
    assert h.compare(left,right)['status']=='INVALID'
    left=record();right=deepcopy(left);right['runtime']['numpy']='other'
    assert h.compare(left,right)['status']=='INVALID'


def test_changed_planning_or_policy_blob_is_protected():
    manifest={'src/pgm/algorithms/a.py':'a','src/pgm/planning/computation.py':'b',
              'src/pgm/policies/automatic.py':'c','src/pgm/runtime/attempts.py':'d'}
    config={'roots':{key:{'source_manifest':deepcopy(manifest)} for key in ('baseline','candidate')}}
    config['roots']['candidate']['source_manifest']['src/pgm/runtime/attempts.py']='allowed'
    assert h.unchanged_inference(config)['status']=='IDENTICAL'
    config['roots']['candidate']['source_manifest']['src/pgm/planning/computation.py']='changed'
    assert h.unchanged_inference(config)['status']=='DIFFERENT'
