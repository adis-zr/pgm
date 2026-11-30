"""Boundary controls for the frozen descriptive computation-plan regression."""
from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'benchmarks/external'))
import query_plan11 as r


def tasks(n, cohort):
    return [dict(name=f'm{i}', model=f'/models/{i}.uai', evidence=f'/models/{i}.uai.evid',
        model_sha256=f'{i:064x}', evidence_sha256='e'*64,
        profile='all20' if cohort == 'all_marginal' else 'single8',
        query_sha256=None if cohort == 'all_marginal' else f'q{i}') for i in range(n)]


@pytest.fixture
def inventory():
    return dict(all_marginal=tasks(61, 'all_marginal'), query=tasks(60, 'query'))


def test_prespecified_matrix(inventory):
    jobs = r.build_jobs(inventory)
    assert len(jobs) == len({job['job'] for job in jobs}) == 726
    assert Counter(job['cohort'] for job in jobs) == dict(all_marginal=366, query=360)
    assert Counter(job['arm'] for job in jobs) == dict(MAIN_AUTOMATIC=242, PGM_AUTOMATIC=242, LIBDAI_JT=121, LIBDAI_BP=121)
    assert {job['replicate'] for job in jobs if job['arm'] in r.COMPARATORS} == {1}
    assert [job['schedule_index'] for job in jobs] == list(range(726))


def test_pairs_reverse_order_and_keep_original_seed_derivation(inventory):
    groups = defaultdict(list)
    taskmap = {cohort: {task['name']: task for task in ts} for cohort, ts in inventory.items()}
    for job in r.build_jobs(inventory): groups[job['pair_id']].append(job)
    first = defaultdict(Counter)
    for pair in groups.values():
        assert pair[0]['arm'] in r.PGM_ARMS and pair[1]['arm'] in r.PGM_ARMS
        assert pair[0]['arm'] != pair[1]['arm']
        assert pair[1]['schedule_index'] == pair[0]['schedule_index']+1
        assert len({job['seed'] for job in pair}) == 1
        job = pair[0]
        assert job['seed'] == r.inherited.derived_seed(taskmap[job['cohort']][job['task']], job['cohort'], job['replicate'])
        first[job['cohort'], job['task']][job['arm']] += 1
    assert all(counts == dict.fromkeys(r.PGM_ARMS, 1) for counts in first.values())


def test_schedule_ignores_outcomes_and_input_list_order(inventory):
    changed = deepcopy(inventory)
    for values in changed.values():
        values.reverse()
        for task in values: task.update(past_outcome='COMPLETE', best_rate=999999)
    assert r.build_jobs(changed) == r.build_jobs(inventory)


@pytest.mark.parametrize('mutation', ['duplicate', 'missing_cohort', 'extra_cohort'])
def test_schedule_rejects_bad_inventory(inventory, mutation):
    if mutation == 'duplicate': inventory['query'].append(inventory['query'][0])
    elif mutation == 'missing_cohort': inventory.pop('query')
    else: inventory['unseen'] = []
    with pytest.raises(ValueError): r.build_jobs(inventory)


def test_protocol_counts_and_no_statistical_claim():
    plan = r.protocol()
    assert plan['expected_cells'] == sum(plan['cohorts'].values()) * 6
    assert plan['total_ceiling_s'] == 6000
    assert all(v == 'structural-portfolio-8' for v in plan['policy_versions'].values())
    assert 'No statistical' in plan['decision']


@pytest.mark.parametrize('field,value', [('expected_cells', 724), ('total_ceiling_s', 7000), ('comparator_replicates', [1, 2]), ('memory_mib', 4096)])
def test_protocol_changes_fail_closed(tmp_path, monkeypatch, field, value):
    plan = r.protocol(); plan[field] = value
    path = tmp_path/'plan.json'; path.write_text(json.dumps(plan)); monkeypatch.setattr(r, 'PLAN', path)
    with pytest.raises(ValueError): r.protocol()


def test_versions_are_configured_without_modifying_inherited_constants():
    before = deepcopy(r.inherited.VERSIONS)
    config = dict(protocol=r.protocol(), epsilon='1/200', delta='1/1000000')
    assert r.cell_contract(config, {}, 'MAIN_AUTOMATIC')['policy_version'] == 'structural-portfolio-8'
    assert r.cell_contract(config, {}, 'PGM_AUTOMATIC')['policy_version'] == 'structural-portfolio-8'
    assert r.inherited.VERSIONS == before
    assert r.inherited.VERSIONS['MAIN_AUTOMATIC'] == 'structural-portfolio-7'


def fixture(tmp_path, monkeypatch, *, arm='PGM_AUTOMATIC', cohort='all_marginal'):
    model = tmp_path/'m.uai'; model.write_text('MARKOV\n1\n2\n1\n1 0\n2\n1 1\n')
    evidence = tmp_path/'m.uai.evid'; evidence.write_text('0\n')
    task = dict(name='m', model=str(model), evidence=str(evidence), model_sha256=r.sha(model), evidence_sha256=r.sha(evidence))
    root = tmp_path/'run'; folder = root/('setup' if cohort == 'setup' else 'runs')/'cell'; folder.mkdir(parents=True)
    config = dict(protocol=r.protocol(), budget_s=20, epsilon='1/200', delta='1/1000000', runtime_python=sys.executable,
        libdai_binary='/qualified/libdai', roots={key: dict(path=str(tmp_path/key), native_cache=str(tmp_path/'cache'/key))
            for key in ('baseline', 'candidate', 'harness')}, compilers=dict(CC='/compiler/cc', CXX='/compiler/cxx'))
    job = dict(job=r.inherited.job_name(task, arm, 1, cohort), phase='setup' if cohort == 'setup' else 'primary',
        cohort=cohort, task='m', arm=arm, replicate=1, seed=17, pair_id='pair', pair_position=0, schedule_index=0)
    config['tasks_by_cohort'] = {cohort: [task]}
    ledger = (root/'setup' if cohort == 'setup' else root)/'RECEIPTS.jsonl'
    cmd, sup = r.launch_supervisor(config, task, job, folder, ledger, 'query_plan11_'+cohort)
    env = r.inherited.environment(config, r.ROOT_KEYS.get(arm, 'baseline'))
    launch = dict(command=cmd, supervisor=sup, task=task, job=job, arm=arm, replicate=1, identity_before_ok=True,
        environment={key: env[key] for key in ('PYTHONPATH', 'PGM_NATIVE_CACHE', 'CC', 'CXX', 'PYTHONHASHSEED', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS')})
    (folder/'launch.json').write_text(json.dumps(launch))
    receipt = dict(job=job['job'], jid='jid', wall_s=1., peak_tree_rss_bytes=1024, outcome='COMPLETED', returncode=0,
        cleanup_unresolved=False, group_empty_at_receipt=True, nested_groups_live_at_receipt=0)
    monkeypatch.setattr(r.inherited.prior, 'check_public_output', lambda *a: dict(output_valid=True, contract_valid=True,
        all_queries_returned=True, published=2, K=2, published_rows={}, guarantee='DETERMINISTIC'))
    monkeypatch.setattr(r.inherited, 'check_libdai_query', lambda *a: dict(output_valid=True, contract_valid=True,
        all_queries_returned=True, converged=True, K=2))
    expected = r.expected_problem(task, job, config)
    plan = dict(schema='pgm.plan-evidence/1', problem_fingerprint=expected['fingerprint'], order=0,
        policy='automatic', policy_version='structural-portfolio-8', prospective_delta='1/2000000',
        publication_guarantees=['EXACT', 'DETERMINISTIC', 'PAC'], guarantees_require_execution_certificate=True)
    raw = dict(query_problem=dict(expected, descriptor_charge_bytes=100),
        dispatch=[dict(backend='block', attempted=True, planning_evidence=plan)],
        attempts=[dict(backend='block', expected_problem=expected['fingerprint'], delta='1/2000000',
            planning_evidence=plan, worker_wall_s=.2, worker_problem=expected['fingerprint'], worker_delta='1/2000000')])
    (folder/'result.json').write_text(json.dumps(raw))
    return config, task, job, folder, receipt, launch


@pytest.mark.parametrize('cohort', ['setup', 'all_marginal'])
def test_launch_reader_binds_correct_ledger_in_setup_and_scoring(tmp_path, monkeypatch, cohort):
    config, task, job, folder, receipt, _ = fixture(tmp_path, monkeypatch, cohort=cohort)
    result = r.read_cell(config, task, job, folder, receipt, True)
    assert result['complete_within_contract'], result


@pytest.mark.parametrize('field', ['command', 'supervisor', 'environment', 'job', 'task'])
def test_reader_rejects_mutated_launch(tmp_path, monkeypatch, field):
    config, task, job, folder, receipt, launch = fixture(tmp_path, monkeypatch)
    launch = deepcopy(launch)
    if field in ('command', 'supervisor'): launch[field][-1] = 'changed'
    elif field == 'environment': launch[field]['PGM_NATIVE_CACHE'] = '/foreign/cache'
    elif field == 'job': launch[field]['seed'] += 1
    else: launch[field]['model_sha256'] = '0'*64
    (folder/'launch.json').write_text(json.dumps(launch))
    result = r.read_cell(config, task, job, folder, receipt, True)
    assert not result['complete_within_contract'] and not result['output_valid']


@pytest.mark.parametrize('outcome', ['NONZERO_EXIT', 'TIMEOUT_KILL', 'MEMORY_KILL'])
@pytest.mark.parametrize('arm', ['LIBDAI_JT', 'LIBDAI_BP'])
def test_comparator_failure_is_censored_without_parsing_output(tmp_path, monkeypatch, outcome, arm):
    config, task, job, folder, receipt, _ = fixture(tmp_path, monkeypatch, arm=arm)
    receipt.update(outcome=outcome, returncode=-9)
    (folder/'output.MAR').write_text('deliberately malformed partial bytes')
    monkeypatch.setattr(r.inherited, 'check_libdai_query', lambda *a: pytest.fail('censored bytes were parsed'))
    result = r.read_cell(config, task, job, folder, receipt, True)
    assert result['censored_output'] and not result['complete_within_contract']


@pytest.mark.parametrize('outcome', ['TIMEOUT_KILL', 'MEMORY_KILL'])
def test_pgm_resource_kill_discards_any_staged_output(tmp_path, monkeypatch, outcome):
    config, task, job, folder, receipt, _ = fixture(tmp_path, monkeypatch)
    receipt.update(outcome=outcome, returncode=-9)
    monkeypatch.setattr(r.inherited.prior, 'check_public_output', lambda *a: pytest.fail('killed output parsed'))
    result = r.read_cell(config, task, job, folder, receipt, True)
    assert result['published'] == 0 and not result['complete_within_contract'] and result['resource_nonanswer']


@pytest.mark.parametrize('change', [dict(cleanup_unresolved=True), dict(group_empty_at_receipt=False), dict(nested_groups_live_at_receipt=1), dict(wall_s=21), dict(returncode=1)])
def test_no_completion_after_bad_terminal_contract(tmp_path, monkeypatch, change):
    config, task, job, folder, receipt, _ = fixture(tmp_path, monkeypatch)
    receipt.update(change)
    assert not r.read_cell(config, task, job, folder, receipt, True)['complete_within_contract']


def test_budget_charges_setup_and_scoring_and_detects_duplicate_jid(tmp_path):
    setup = tmp_path/'setup'; setup.mkdir(); ledger = setup/'RECEIPTS.jsonl'
    ledger.write_text(json.dumps(dict(kind='RECEIPT', jid='a', wall_s=10))+'\n')
    config = dict(setup_receipts=dict(path='setup/RECEIPTS.jsonl', sha256=r.sha(ledger)), pre_scoring_charged_s=10, total_ceiling_s=6000)
    issues = []
    result = r.budget_accounting(tmp_path, config, [dict(jid='b', wall_s=20)], issues)
    assert not issues and result['total_at_analysis_s'] == 30
    issues = []; r.budget_accounting(tmp_path, config, [dict(jid='a', wall_s=20)], issues)
    assert any('Duplicate' in issue for issue in issues)


def test_budget_ceiling_is_6000_not_inherited_round9_limit(tmp_path):
    setup = tmp_path/'setup'; setup.mkdir(); ledger = setup/'RECEIPTS.jsonl'
    ledger.write_text(json.dumps(dict(kind='RECEIPT', jid='a', wall_s=5))+'\n')
    config = dict(setup_receipts=dict(path='setup/RECEIPTS.jsonl', sha256=r.sha(ledger)), pre_scoring_charged_s=5, total_ceiling_s=6000)
    issues = []; r.budget_accounting(tmp_path, config, [dict(jid='b', wall_s=5996)], issues)
    assert 'Compute ceiling exceeded or changed' in issues


def test_real_exposed_input_inventory_has_exact_frozen_counts():
    inventories = {cohort: r.inherited.task_inventory(cohort) for cohort in r.COHORTS}
    assert {cohort: len(values) for cohort, values in inventories.items()} == dict(all_marginal=61, query=60)
    assert len(r.build_jobs(inventories)) == 726
    assert all(task['split'] == 'exposed_regression' for values in inventories.values() for task in values)


def test_new_harness_in_source_manifest():
    manifest = r.source_manifest(r.REPO)
    assert manifest['benchmarks/external/query_plan11.py'] == r.sha(Path(r.__file__))
    assert manifest['documentation/query-plan11/REGRESSION_PLAN.json'] == r.sha(r.PLAN)


@pytest.mark.parametrize('mutation', ['missing', 'fingerprint', 'epsilon', 'normalization', 'risk', 'worker_delta', 'worker_problem', 'plan_risk', 'plan_mode', 'duplicate'])
def test_candidate_framework_metadata_is_independently_enforced(tmp_path, monkeypatch, mutation):
    config, task, job, folder, receipt, _ = fixture(tmp_path, monkeypatch)
    raw = json.loads((folder/'result.json').read_text())
    if mutation == 'missing': raw.pop('query_problem')
    elif mutation == 'fingerprint': raw['query_problem']['fingerprint'] = '0'*64
    elif mutation == 'epsilon': raw['query_problem']['epsilon'] = '1/2'
    elif mutation == 'normalization': raw['query_problem']['normalization_scope'] = 'query_induced_subgraph'
    elif mutation == 'risk': raw['attempts'][0]['delta'] = '1/1000000'
    elif mutation == 'worker_delta': raw['attempts'][0]['worker_delta'] = '1/1000000'
    elif mutation == 'worker_problem': raw['attempts'][0]['worker_problem'] = '0'*64
    elif mutation == 'plan_risk': raw['dispatch'][0]['planning_evidence']['prospective_delta'] = '0'
    elif mutation == 'plan_mode': raw['dispatch'][0]['planning_evidence']['publication_guarantees'] = ['EXACT']
    else: raw['dispatch'].append(deepcopy(raw['dispatch'][0]))
    (folder/'result.json').write_text(json.dumps(raw))
    result = r.read_cell(config, task, job, folder, receipt, True)
    assert not result['complete_within_contract'] and result['framework_faults']


def test_typed_empty_precompile_refusal_is_allowed_but_never_success(tmp_path, monkeypatch):
    config, task, job, _, _, _ = fixture(tmp_path, monkeypatch)
    raw = dict(outcome='MEMORY', guarantee='NONE', published=0, positive_mass_witness=False,
        attempts=[], dispatch=[], answers=[dict(guarantee='NOT_PUBLISHED', lo=None, hi=None, point=None)])
    assert not r.framework_faults(raw, task, job, config)
    assert r.framework_faults(dict(raw, published=1), task, job, config)
    assert r.framework_faults(dict(raw, positive_mass_witness=True), task, job, config)
    assert r.framework_faults(dict(raw, outcome='COMPLETE'), task, job, config)


@pytest.mark.parametrize('field,value', [('timeout_s', 25), ('mem_cap_gib', 4), ('scope', 'foreign')])
def test_terminal_receipt_contract_mutation_is_rejected(tmp_path, monkeypatch, field, value):
    config, task, job, folder, receipt, launch = fixture(tmp_path, monkeypatch)
    receipt.update(scope='query_plan11_all_marginal', timeout_s=20, mem_cap_gib=3)
    start = dict(receipt, cmd=launch['command'], cwd=config['roots']['candidate']['path'])
    assert not r.receipt_binding_faults(config, task, job, receipt, start, launch)
    receipt[field] = value
    assert r.receipt_binding_faults(config, task, job, receipt, start, launch)


@pytest.mark.parametrize('field,value', [('cmd', ['foreign']), ('cwd', '/foreign'), ('jid', 'other')])
def test_start_launch_mutation_is_rejected(tmp_path, monkeypatch, field, value):
    config, task, job, folder, receipt, launch = fixture(tmp_path, monkeypatch)
    receipt.update(scope='query_plan11_all_marginal', timeout_s=20, mem_cap_gib=3)
    start = dict(receipt, cmd=launch['command'], cwd=config['roots']['candidate']['path'])
    start[field] = value
    assert r.receipt_binding_faults(config, task, job, receipt, start, launch)


def program_record():
    return dict(schema='pgm.bucket-program/1',status='READY',construction_count=1,fingerprint='a'*64,
        full_forward_retained=True,global_mass_retained=True,normalization_retained=True,
        source_count=6,step_count=5,target_count=1,root_count=4,metadata_bytes=1024,
        work_counts=dict(forward_buckets=5,forward_bag_volume=23,forward_message_entries=8,
            full_reverse_buckets=5,full_reverse_bag_volume=23,reverse_buckets=2,reverse_bag_volume=9,
            requested_numerators=1,numerator_bag_volume=6,requested_output_states=2,
            full_message_adjoint_count=2,full_message_adjoint_bag_volume=7,
            message_adjoint_count=1,message_adjoint_bag_volume=3,root_count=4,required_root_count=1),
        execution_counts=dict(calls=3,rows=49,forward_steps=15,reverse_steps=6,root_seeds=3,
            child_adjoints=3,numerators=3,symbolic_rebuilds=0))


def test_public_program_records_are_separate_from_guarantees():
    raw=dict(attempts=[dict(mechanism=dict(computation_plans=[program_record()]))])
    assert r.computation_records(raw)==[program_record()]
    assert r.computation_faults(raw)==[]
    # Routes which never invoke block recovery do not fabricate a program.
    assert r.computation_faults(dict(attempts=[]))==[]


@pytest.mark.parametrize('key,value',[('normalization_retained',False),('status','FALLBACK'),
    ('schema','foreign'),('metadata_bytes',-1),('fingerprint','broken'),('construction_count',2)])
def test_public_program_record_mutations_are_rejected(key,value):
    plan=program_record();plan[key]=value
    assert r.computation_faults(dict(mechanism=dict(computation_plans=[plan])))


@pytest.mark.parametrize('key,value',[('reverse_buckets',6),('requested_numerators',3),('required_root_count',5),
    ('message_adjoint_count',3),('forward_buckets',4),('reverse_bag_volume',24),('full_reverse_bag_volume',24)])
def test_public_program_count_relations_are_checked(key,value):
    plan=program_record();plan['work_counts'][key]=value
    assert r.computation_faults(dict(mechanism=dict(computation_plans=[plan])))


def test_typed_optional_fallback_is_visible_and_valid():
    fallback=dict(status='FALLBACK',kind='MEMORY',metadata_bytes=0,global_forward_retained=True)
    raw=dict(mechanism=dict(computation_plans=[fallback]))
    assert r.computation_records(raw)==[fallback] and not r.computation_faults(raw)


def test_program_fault_enters_public_contract_gate(tmp_path,monkeypatch):
    config,task,job,folder,receipt,_=fixture(tmp_path,monkeypatch)
    raw=json.loads((folder/'result.json').read_text());plan=program_record();plan['global_mass_retained']=False
    raw['mechanism']=dict(computation_plans=[plan]);(folder/'result.json').write_text(json.dumps(raw))
    result=r.read_cell(config,task,job,folder,receipt,True)
    assert not result['contract_valid'] and not result['complete_within_contract']
