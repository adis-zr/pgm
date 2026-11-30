"""Scheduling and hard-boundary controls; no timed inference campaign."""
from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'benchmarks/external'))
import run_query_performance9 as r


def tasks(count, cohort):
    return [dict(name=f'm{i}', model='/models/m'+str(i), evidence='/models/e'+str(i),
        model_sha256=f'{i:064x}', evidence_sha256='e'*64, profile='all20' if cohort == 'all_marginal' else 'single8',
        query_sha256=None if cohort == 'all_marginal' else str(i)) for i in range(count)]


@pytest.fixture
def inventory():
    result = {cohort: tasks(count, cohort) for cohort, count in zip(r.COHORTS, (61, 60, 10))}
    result['aa'] = r.select_aa(result['all_marginal'])
    return result


def test_full_prespecified_matrix_and_global_names(inventory):
    jobs = r.build_jobs(inventory)
    assert len(jobs) == len({job['job'] for job in jobs}) == 2748
    assert Counter(job['cohort'] for job in jobs) == dict(aa=128, all_marginal=1220, query=1200, former_unseen=200)
    assert all(job['cohort'] == 'aa' for job in jobs[:128])
    assert all(job['cohort'] != 'aa' for job in jobs[128:])
    assert [job['schedule_index'] for job in jobs] == list(range(2748))
    assert {job['replicate'] for job in jobs if job['arm'] in r.COMPARATORS} == {1, 5}


def test_pairs_adjacent_seed_matched_and_four_orders_each(inventory):
    jobs = r.build_jobs(inventory)
    groups = defaultdict(list)
    for job in jobs:
        groups[job['pair_id']].append(job)
    orientation = defaultdict(Counter)
    for pair in groups.values():
        assert pair[1]['schedule_index'] == pair[0]['schedule_index']+1
        assert pair[0]['seed'] == pair[1]['seed']
        assert len({job['seed'] for job in pair}) == 1
        assert [job['pair_position'] for job in pair] == list(range(len(pair)))
        orientation[pair[0]['cohort'], pair[0]['task']][pair[0]['arm']] += 1
    for (cohort, _), counts in orientation.items():
        assert counts == dict.fromkeys(r.AA_ARMS if cohort == 'aa' else r.PGM_ARMS, 4)
    assert len({pair[0]['seed'] for pair in groups.values()}) == len(groups)


def test_schedule_is_outcome_blind_order_independent_and_reproducible(inventory):
    first = r.build_jobs(inventory)
    changed = deepcopy(inventory)
    for values in changed.values():
        values.reverse()
        for task in values:
            task['past_wall_s'] = 999
            task['past_outcome'] = 'COMPLETE'
    assert r.build_jobs(changed) == first
    assert r.select_aa(changed['all_marginal']) == sorted(changed['all_marginal'], key=lambda task: r.digest(['query-performance9-aa-v1', r.input_binding(task)]))[:8]


@pytest.mark.parametrize('field,value', [('model_sha256','a'*64), ('evidence_sha256','b'*64), ('profile','all8'), ('query_sha256','q2')])
def test_sampling_seed_changes_with_binding(field, value):
    task = tasks(1, 'query')[0]
    original = r.derived_seed(task, 'query', 1)
    assert original != r.derived_seed(dict(task, **{field: value}), 'query', 1)
    assert original != r.derived_seed(task, 'query', 2)
    assert original != r.derived_seed(task, 'former_unseen', 1)
    assert 0 <= original < 2**63


@pytest.mark.parametrize('mutation', ['missing','duplicate','extra','seed','arm','phase'])
def test_explicit_job_inventory_never_fills_or_ignores_cells(inventory, mutation):
    jobs = r.build_jobs(inventory)
    rows = deepcopy(jobs)
    assert r.check_job_inventory({}, jobs, rows) == []
    if mutation == 'missing': rows.pop()
    elif mutation == 'duplicate': rows.append(deepcopy(rows[0]))
    elif mutation == 'extra': rows.append(dict(rows[0], job='unexpected'))
    elif mutation == 'seed': rows[0]['seed'] += 1
    elif mutation == 'arm': rows[0]['arm'] = 'PGM_AUTOMATIC'
    else: rows[0]['phase'] = 'primary'
    assert r.check_job_inventory({}, jobs, rows)


def config():
    return dict(runtime_python='/python', libdai_binary='/libdai', epsilon='1/200', delta='1/1000000', budget_s=20,
        protocol={'output_validation': {'claimed_publication_timestamps':'finite_within_cli_and_recorded_api_budgets',
            'late_empty_deadline_refusal':'typed_nonanswer_with_clean_outer_completion',
            'resource_killed_comparator':'censored_nonanswer',
            'nonzero_exit_comparator':'censored_nonanswer'}},
        roots={key:dict(path='/'+key,native_cache='/cache/'+key) for key in ('baseline','candidate','harness')},
        compilers={'CC':'/cc','CXX':'/cxx'})


def test_public_command_uses_frozen_seed_and_preserves_query_contract(tmp_path):
    cfg = config(); task = dict(tasks(1, 'query')[0], queries=[[1,0],[1,1]], outer_seconds=8)
    job = dict(seed=34567890, cohort='query', job='query--m0__PGM_AUTOMATIC__r1')
    for arm in r.PGM_ARMS + r.AA_ARMS:
        cmd = r.command(cfg, task, arm, 1, tmp_path, job=job)
        assert cmd[:3] == ['/python','-m','pgm']
        assert cmd[cmd.index('--seed')+1] == '34567890'
        assert cmd[cmd.index('--budget')+1] == '7.5'
        assert cmd.count('--query') == 2 and '--policy' not in cmd
        assert r.cell_contract(cfg, task, arm)['policy_version'] == r.VERSIONS[arm]
    with pytest.raises(ValueError, match='seed'):
        r.command(cfg, task, 'PGM_AUTOMATIC', 1, tmp_path)


def test_supervisor_harness_and_engine_roots_are_separate(tmp_path):
    cfg = config(); task = dict(name='m', outer_seconds=8)
    job = dict(cohort='query', job='query--m__PGM_AUTOMATIC__r1', seed=1)
    cmd = ['/python','-m','pgm']
    sup = r.launch_supervisor(cfg, task, 'PGM_AUTOMATIC', 1, tmp_path/'runs'/'cell', cmd, job)
    assert sup[1] == '/harness/benchmarks/external/strict_supervisor.py'
    assert sup[sup.index('--cwd')+1] == '/candidate'
    assert 'PYTHONPATH=/candidate/src' in sup
    assert 'PGM_NATIVE_CACHE=/cache/candidate' in sup
    assert r.launch_environment(cfg, 'MAIN_B')['PYTHONPATH'] == '/baseline/src'


def make_cell(tmp_path):
    cfg = config()
    model = tmp_path/'m.uai'; model.write_text('MARKOV\n1\n2\n0\n')
    evidence = tmp_path/'m.evid'; evidence.write_text('0\n')
    task = dict(name='m', model=str(model), evidence=str(evidence), model_sha256=r.sha(model), evidence_sha256=r.sha(evidence))
    job = dict(job='all_marginal--m__MAIN_AUTOMATIC__r1', phase='primary', cohort='all_marginal',
        task='m', arm='MAIN_AUTOMATIC', replicate=1, seed=123, pair_id='p', pair_position=0, schedule_index=0)
    receipt = dict(job=job['job'], jid='receipt-1', wall_s=1., outcome='COMPLETED', returncode=0,
        peak_tree_rss_bytes=100, cleanup_unresolved=False, group_empty_at_receipt=True, nested_groups_live_at_receipt=0)
    raw = dict(answers=[dict(variable=0,state=state,lo='1/2',hi='1/2',point='1/2',guarantee='EXACT') for state in (0,1)],
        K=2, published=2, positive_mass_witness=True, guarantee='EXACT', mode='auto',
        binding={k:task[k] for k in ('model_sha256','evidence_sha256')}, policy='automatic',
        policy_version=r.VERSIONS['MAIN_AUTOMATIC'], epsilon='1/200', delta='1/1000000', hard_deadline_respected=True,
        outcome='COMPLETE', wall_s=.9, attempts=[])
    # Use the reader's real prospective risk allocation contract.
    contract = r.cell_contract(cfg, task, 'MAIN_AUTOMATIC')
    if 'risk_shares' in contract:
        from fractions import Fraction as F
        raw['risk_allocations'] = {k:str(F(v)*F(raw['delta'])) for k,v in contract['risk_shares'].items()}
    launch = dict(job=job, task=task, arm=job['arm'], replicate=1, identity_before_ok=True,
        command=r.command(cfg,task,job['arm'],1,tmp_path,job=job))
    r.atomic_json(tmp_path/'launch.json', launch); r.atomic_json(tmp_path/'result.json', raw)
    return cfg, task, job, receipt, raw


def test_completed_output_real_geometry_and_identity_reader(tmp_path):
    cfg, task, job, receipt, raw = make_cell(tmp_path)
    row = r.read_cell(cfg,task,job['arm'],1,tmp_path,receipt,True,job)
    assert row['output_valid'] and row['contract_valid'] and row['complete_within_contract']
    assert row['published'] == 2 and row['identity_before_ok'] and row['identity_after_ok']


@pytest.mark.parametrize('fault', ['geometry','duplicate','late','cleanup','seed','receipt','identity'])
def test_hard_validity_cannot_be_waived_by_performance_rule(tmp_path, fault):
    cfg, task, job, receipt, raw = make_cell(tmp_path)
    identity = True
    if fault == 'geometry': raw['answers'][0]['point'] = '1/3'
    elif fault == 'duplicate': raw['answers'][1]['state'] = 0
    elif fault == 'late': raw['wall_s'] = 19.6
    elif fault == 'cleanup': receipt['cleanup_unresolved'] = True
    elif fault == 'seed':
        launch = json.loads((tmp_path/'launch.json').read_text()); launch['job']['seed'] += 1
        r.atomic_json(tmp_path/'launch.json', launch)
    elif fault == 'receipt': receipt['job'] = 'other'
    else: identity = False
    r.atomic_json(tmp_path/'result.json', raw)
    row = r.read_cell(cfg,task,job['arm'],1,tmp_path,receipt,identity,job)
    assert not row['complete_within_contract']
    if fault == 'late': assert not row['contract_valid']
    if fault in ('geometry','duplicate'): assert not row['output_valid']


def test_typed_refusal_is_nonanswer_not_fake_fast_completion(tmp_path):
    cfg, task, job, receipt, raw = make_cell(tmp_path)
    raw.update(outcome='DEADLINE', guarantee='NONE', published=0, hard_deadline_respected=False, max_published_radius=None)
    for answer in raw['answers']:
        answer.update(lo=None, hi=None, point=None, guarantee='NOT_PUBLISHED')
    r.atomic_json(tmp_path/'result.json', raw)
    row = r.read_cell(cfg,task,job['arm'],1,tmp_path,receipt,True,job)
    assert row['output_valid'] and row['contract_valid'] and row['late_empty_deadline_refusal']
    assert not row['complete_within_contract'] and row['published'] == 0


def test_reader_relocates_without_rewriting_archived_launch(tmp_path):
    old = tmp_path/'old'; old.mkdir()
    cfg, task, job, receipt, raw = make_cell(old)
    new = tmp_path/'restored'; new.mkdir()
    import shutil
    for path in old.iterdir(): shutil.copyfile(path,new/path.name)
    cfg['tasks_by_cohort'] = {'all_marginal':[task]}
    moved = dict(task, model=str(new/'m.uai'), evidence=str(new/'m.evid'))
    shutil.rmtree(old)
    row = r.read_cell(cfg,moved,job['arm'],1,new,receipt,True,job)
    assert row['complete_within_contract']


def test_unique_actual_receipt_charges_reject_duplicates(tmp_path):
    path = tmp_path/'receipts.jsonl'
    path.write_text(json.dumps(dict(kind='RECEIPT',jid='a',wall_s=1.25))+'\n')
    assert r.charged_seconds([path,path]) == 1.25
    with path.open('a') as stream: stream.write(json.dumps(dict(kind='RECEIPT',jid='a',wall_s=1.25))+'\n')
    with pytest.raises(ValueError,match='Duplicate'):
        r.charged_seconds([path])


@pytest.mark.parametrize('key', ['baseline','candidate','harness'])
def test_all_source_roots_checked_before_and_after(monkeypatch,key):
    roots={name:dict(path='/'+name,commit=name,sources={'src/x.py':name},natives={}) for name in ('baseline','candidate','harness')}
    cfg=dict(roots=roots,harness_files={},input_manifests={})
    monkeypatch.setattr(r.common,'clean_tree',lambda path:None)
    monkeypatch.setattr(r,'git',lambda path,*args:Path(path).name)
    monkeypatch.setattr(r,'source_manifest',lambda path:{'src/x.py':'MUTATED' if path.name==key else path.name})
    with pytest.raises(RuntimeError,match='Source changed:'+key): r.verify_identity(cfg)


def test_frozen_job_manifest_mutation_rejected(tmp_path,inventory):
    jobs = r.build_jobs(inventory)
    r.atomic_json(tmp_path/'JOBS.json',dict(schema='PGM_QUERY_PERFORMANCE_JOBS_9',jobs=jobs))
    cfg = dict(tasks_by_cohort=inventory,jobs_sha256=r.sha(tmp_path/'JOBS.json'))
    assert r.load_jobs(tmp_path,cfg) == jobs
    jobs[0]['seed'] += 1
    r.atomic_json(tmp_path/'JOBS.json',dict(schema='PGM_QUERY_PERFORMANCE_JOBS_9',jobs=jobs))
    with pytest.raises(RuntimeError,match='jobs changed'):r.load_jobs(tmp_path,cfg)
    cfg['jobs_sha256'] = r.sha(tmp_path/'JOBS.json')
    with pytest.raises(RuntimeError,match='deterministic recipe'):r.load_jobs(tmp_path,cfg)


@pytest.mark.parametrize('completed,receipts', [(['b'], ['b']), (['a','c'], ['a','c']),
    (['a','b'],['b','a']), (['a','a'], ['a','a']), ([],['a','b'])])
def test_continuation_cannot_reorder_or_retry_frozen_schedule(completed,receipts):
    jobs = [dict(job=name) for name in ['a','b','c']]
    with pytest.raises(RuntimeError):
        r.check_execution_prefix(jobs,completed,[dict(job=name) for name in receipts])


def test_valid_prefix_allows_only_explicit_forward_continuation():
    jobs = [dict(job=name) for name in ['a','b','c']]
    r.check_execution_prefix(jobs,['b','a'],[dict(job='a'),dict(job='b')])
    r.check_execution_prefix(jobs,['a'],[dict(job='a'),dict(job='b')])


def test_pre_scoring_receipts_are_hash_bound_and_portable(tmp_path):
    source = tmp_path/'external.jsonl'
    source.write_text(json.dumps(dict(kind='RECEIPT',jid='outside',wall_s=2.5))+'\n')
    run = tmp_path/'run'; (run/'setup').mkdir(parents=True)
    (run/'setup/RECEIPTS.jsonl').write_text(json.dumps(dict(kind='RECEIPT',jid='setup',wall_s=1.25))+'\n')
    cfg = dict(external_charge_ledgers=[str(source)],total_ceiling_s=24000)
    r.archive_charge_ledgers(cfg,run)
    record = cfg['archived_charge_ledgers'][str(source)]
    assert (run/record['path']).read_bytes() == source.read_bytes()
    assert r.sha(run/record['path']) == record['sha256']
    assert cfg['setup_receipts']['sha256'] == r.sha(run/'setup/RECEIPTS.jsonl')
    assert cfg['pre_scoring_charged_s'] == 3.75
    source.unlink()
    assert r.charged_seconds([run/record['path'],run/cfg['setup_receipts']['path']]) == 3.75


def test_setup_fixture_matches_the_public_adjacent_evidence_boundary(tmp_path):
    from pgm.model.uai import read_uai
    task = r.prepare_setup_task(tmp_path)
    assert Path(task['evidence']) == Path(task['model']+'.evid')
    assert Path(task['model']).parent == tmp_path/'fixture'
    model, binding = read_uai(task['model'])
    assert model['evidence'] == {}
    assert binding == {key:task[key] for key in ('model_sha256','evidence_sha256')}
    assert Path(task['model']).read_bytes() == (r.REPO/'tests/parity/fixtures/asym2.uai').read_bytes()


@pytest.mark.parametrize('arm', r.COMPARATORS)
def test_nonzero_comparator_keeps_bytes_but_never_reads_an_answer(tmp_path,monkeypatch,arm):
    cfg, task, job, receipt, _ = make_cell(tmp_path)
    job.update(arm=arm,job=f'all_marginal--m__{arm}__r1')
    receipt.update(job=job['job'],outcome='NONZERO_EXIT',returncode=1)
    r.atomic_json(tmp_path/'launch.json',dict(job=job,task=task,arm=arm,replicate=1,identity_before_ok=True,
        command=r.command(cfg,task,arm,1,tmp_path,job=job)))
    (tmp_path/'output.MAR').write_text('partial or malformed bytes preserved\n')
    (tmp_path/'stderr.log').write_text('algorithm failed\n')
    def never_parse(*args):
        raise AssertionError('An unsuccessful comparator output must not be parsed')
    monkeypatch.setattr(r,'check_libdai_query',never_parse)
    row = r.read_cell(cfg,task,arm,1,tmp_path,receipt,True,job)
    assert row['censored_output'] and row['censored_reason'] == 'NONZERO_EXIT'
    assert not row['complete_within_contract'] and not row['output_valid']
    assert row['contract_valid'] and not row.get('published_rows')
    assert row['artifact_sha256']['output.MAR'] == r.sha(tmp_path/'output.MAR')
    assert row['artifact_sha256']['stderr.log'] == r.sha(tmp_path/'stderr.log')


@pytest.mark.parametrize('changes', [dict(outcome='COMPLETED'),dict(returncode=0),dict(returncode=None),
    dict(returncode=True),dict(cleanup_unresolved=True),dict(group_empty_at_receipt=False),dict(nested_groups_live_at_receipt=1)])
def test_runtime_failure_censor_never_hides_invalid_receipts(changes):
    receipt=dict(outcome='NONZERO_EXIT',returncode=1,cleanup_unresolved=False,group_empty_at_receipt=True,nested_groups_live_at_receipt=0)
    assert r.censored_runtime_failure(config(),'LIBDAI_JT',receipt)
    assert not r.censored_runtime_failure(config(),'PGM_AUTOMATIC',receipt)
    assert not r.censored_runtime_failure(config(),'LIBDAI_JT',dict(receipt,**changes))
    cfg=config(); del cfg['protocol']['output_validation']['nonzero_exit_comparator']
    assert not r.censored_runtime_failure(cfg,'LIBDAI_JT',receipt)
