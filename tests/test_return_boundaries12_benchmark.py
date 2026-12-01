"""Boundary controls for the prospective three-arm return-boundary experiment."""
from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'benchmarks/external'))
import return_boundaries12 as r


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
    assert len(jobs) == len({job['job'] for job in jobs}) == 968
    assert Counter(job['cohort'] for job in jobs) == dict(all_marginal=488, query=480)
    assert Counter(job['arm'] for job in jobs) == dict(MAIN_AUTOMATIC=242, HELD_AUTOMATIC=242, PGM_AUTOMATIC=242, LIBDAI_JT=121, LIBDAI_BP=121)
    assert {job['replicate'] for job in jobs if job['arm'] in r.COMPARATORS} == {1}
    assert [job['schedule_index'] for job in jobs] == list(range(968))


def test_triples_reverse_every_pair_and_keep_original_seed_derivation(inventory):
    groups = defaultdict(list)
    taskmap = {cohort: {task['name']: task for task in ts} for cohort, ts in inventory.items()}
    for job in r.build_jobs(inventory): groups[job['pair_id']].append(job)
    orders = {}
    for group in groups.values():
        trio = group[:3]
        assert {job['arm'] for job in trio} == set(r.PGM_ARMS)
        assert [job['schedule_index'] for job in trio] == list(range(trio[0]['schedule_index'], trio[0]['schedule_index']+3))
        assert len({job['seed'] for job in group}) == 1
        job = trio[0]
        assert job['seed'] == r.inherited.derived_seed(taskmap[job['cohort']][job['task']], job['cohort'], job['replicate'])
        orders[job['cohort'], job['task'], job['replicate']] = [item['arm'] for item in trio]
        assert all(item['arm'] in r.COMPARATORS for item in group[3:])
    for cohort, values in inventory.items():
        for task in values:
            assert orders[cohort, task['name'], 1] == list(reversed(orders[cohort, task['name'], 2]))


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
    assert plan['expected_cells'] == sum(plan['cohorts'].values()) * 8
    assert plan['total_ceiling_s'] == 9000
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
            for key in ('baseline', 'held', 'candidate', 'harness')}, compilers=dict(CC='/compiler/cc', CXX='/compiler/cxx'))
    job = dict(job=r.inherited.job_name(task, arm, 1, cohort), phase='setup' if cohort == 'setup' else 'primary',
        cohort=cohort, task='m', arm=arm, replicate=1, seed=17, pair_id='pair', pair_position=0, schedule_index=0)
    config['tasks_by_cohort'] = {cohort: [task]}
    ledger = (root/'setup' if cohort == 'setup' else root)/'RECEIPTS.jsonl'
    cmd, sup = r.launch_supervisor(config, task, job, folder, ledger, 'return_boundaries12_'+cohort)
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
@pytest.mark.parametrize('arm', r.PGM_ARMS)
def test_launch_reader_binds_correct_ledger_in_setup_and_scoring(tmp_path, monkeypatch, cohort, arm):
    config, task, job, folder, receipt, _ = fixture(tmp_path, monkeypatch, cohort=cohort, arm=arm)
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
    config = dict(setup_receipts=dict(path='setup/RECEIPTS.jsonl', sha256=r.sha(ledger)), pre_scoring_charged_s=10, total_ceiling_s=9000)
    issues = []
    result = r.budget_accounting(tmp_path, config, [dict(jid='b', wall_s=20)], issues)
    assert not issues and result['total_at_analysis_s'] == 30
    issues = []; r.budget_accounting(tmp_path, config, [dict(jid='a', wall_s=20)], issues)
    assert any('Duplicate' in issue for issue in issues)


def test_budget_ceiling_is_9000_not_inherited_round9_limit(tmp_path):
    setup = tmp_path/'setup'; setup.mkdir(); ledger = setup/'RECEIPTS.jsonl'
    ledger.write_text(json.dumps(dict(kind='RECEIPT', jid='a', wall_s=5))+'\n')
    config = dict(setup_receipts=dict(path='setup/RECEIPTS.jsonl', sha256=r.sha(ledger)), pre_scoring_charged_s=5, total_ceiling_s=9000)
    issues = []; r.budget_accounting(tmp_path, config, [dict(jid='b', wall_s=8996)], issues)
    assert 'Compute ceiling exceeded or changed' in issues


def test_real_exposed_input_inventory_has_exact_frozen_counts():
    inventories = {cohort: r.inherited.task_inventory(cohort) for cohort in r.COHORTS}
    assert {cohort: len(values) for cohort, values in inventories.items()} == dict(all_marginal=61, query=60)
    assert len(r.build_jobs(inventories)) == 968
    assert all(task['split'] == 'exposed_regression' for values in inventories.values() for task in values)


def test_new_harness_in_source_manifest():
    manifest = r.source_manifest(r.REPO)
    assert manifest['benchmarks/external/return_boundaries12.py'] == r.sha(Path(r.__file__))
    assert manifest['benchmarks/external/return_boundaries12_plan.json'] == r.sha(r.PLAN)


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
    receipt.update(scope='return_boundaries12_all_marginal', timeout_s=20, mem_cap_gib=3)
    start = dict(receipt, cmd=launch['command'], cwd=config['roots']['candidate']['path'])
    assert not r.receipt_binding_faults(config, task, job, receipt, start, launch)
    receipt[field] = value
    assert r.receipt_binding_faults(config, task, job, receipt, start, launch)


@pytest.mark.parametrize('field,value', [('cmd', ['foreign']), ('cwd', '/foreign'), ('jid', 'other')])
def test_start_launch_mutation_is_rejected(tmp_path, monkeypatch, field, value):
    config, task, job, folder, receipt, launch = fixture(tmp_path, monkeypatch)
    receipt.update(scope='return_boundaries12_all_marginal', timeout_s=20, mem_cap_gib=3)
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


@pytest.mark.parametrize('arm', r.ARMS)
def test_explicit_root_and_single_thread_environment_for_every_arm(tmp_path, monkeypatch, arm):
    config, task, job, folder, receipt, launch = fixture(tmp_path, monkeypatch, arm=arm)
    key = r.ROOT_KEYS.get(arm, 'baseline')
    sup = launch['supervisor']
    assert sup[sup.index('--cwd')+1] == config['roots'][key]['path']
    assert launch['environment']['PYTHONPATH'] == str(Path(config['roots'][key]['path'])/'src')
    assert launch['environment']['PGM_NATIVE_CACHE'] == config['roots'][key]['native_cache']
    assert launch['environment']['OMP_NUM_THREADS'] == '1'
    assert launch['environment']['OPENBLAS_NUM_THREADS'] == '1'
    assert r.inherited.PGM_ARMS == ('MAIN_AUTOMATIC', 'PGM_AUTOMATIC')
    assert 'HELD_AUTOMATIC' not in r.inherited.ROOT_KEYS
    if arm in r.PGM_ARMS:
        assert launch['command'][1:3] == ['-m', 'pgm']
        assert '--policy' not in launch['command']


def test_unknown_arm_does_not_fall_back_to_main(tmp_path):
    with pytest.raises(ValueError, match='Unknown'):
        r.command({}, {}, 'TYPO_AUTOMATIC', 1, tmp_path)


def test_protocol_comparison_change_fails_closed(tmp_path, monkeypatch):
    plan = r.protocol(); plan['comparisons']['candidate_vs_held'] = 'MAIN_AUTOMATIC'
    path = tmp_path/'plan.json'; path.write_text(json.dumps(plan)); monkeypatch.setattr(r, 'PLAN', path)
    with pytest.raises(ValueError, match='Comparison'):
        r.protocol()


def test_framework_accepts_an_explicitly_skipped_choice_without_reindexing_evidence(tmp_path, monkeypatch):
    config, task, job, folder, _, _ = fixture(tmp_path, monkeypatch)
    raw = json.loads((folder/'result.json').read_text())
    block = raw['dispatch'][0]
    block['planning_evidence']['order'] = 1
    raw['attempts'][0]['planning_evidence']['order'] = 1
    skip = deepcopy(block)
    skip.update(backend='structural', attempted=False, skip_reason='no useful window')
    skip['planning_evidence'].update(order=0, prospective_delta='0', publication_guarantees=['EXACT', 'DETERMINISTIC'])
    raw['dispatch'].insert(0, skip)
    assert r.framework_faults(raw, task, job, config) == []
    raw['dispatch'][0]['attempted'] = True
    assert 'dispatch attempted inventory' in r.framework_faults(raw, task, job, config)


def test_return_diagnostic_keeps_accepted_and_rejected_attempts_separate():
    raw = dict(outcome='DEADLINE', published=0, api_hard_deadline_respected=True,
        hard_deadline_respected=False, api_wall_s=1.1, wall_s=1.6,
        attempts=[dict(backend='block', accepted=True, published=1186, wall_s=1.,
            work_deadline_s=1., return_deadline_s=1.1, return_reserve_s=.1),
            dict(backend='quotient', accepted=False, published=2000, outcome='DEADLINE')],
        return_boundaries=dict(version='nested-return-1', api_publication_reserve_s=.15,
            optional_admissions=[dict(backend='quotient', admitted=False, reason='incumbent window')]))
    result = r.return_diagnostic(raw, 0)
    assert result['max_accepted_attempt_published'] == result['maximum_count_deficit'] == 1186
    assert result['accepted_attempts'] == 1 and result['below_accepted_attempt_max']
    assert result['suppression_signals'] == ['CLI_OR_FINAL_DEADLINE']
    assert result['attempts'][0]['return_reserve_s'] == .1
    assert result['return_boundaries'] == raw['return_boundaries']
    assert result['count_deficit_is_not_unique_coordinate_loss'] is True


def test_overlapping_accepted_counts_are_never_summed_into_a_loss():
    raw = dict(outcome='COMPLETE', published=2,
        attempts=[dict(accepted=True, published=2), dict(accepted=True, published=2)])
    result = r.return_diagnostic(raw, 2)
    assert result['max_accepted_attempt_published'] == 2
    assert result['maximum_count_deficit'] == 0 and not result['below_accepted_attempt_max']


def test_main_and_held_comparisons_are_not_collapsed():
    inventory = {cohort: tasks(1, cohort) for cohort in r.COHORTS}
    jobs = r.build_jobs(inventory)
    rows, metrics = [], {}
    for job in jobs:
        complete = job['arm'] == 'HELD_AUTOMATIC'
        row = dict(job, complete_within_contract=complete, wall_s=1., published=0)
        rows.append(row)
        if job['arm'] not in r.PGM_ARMS:
            continue
        coordinates = [] if job['arm'] == 'MAIN_AUTOMATIC' else ['0:0', '0:1'] if complete else ['0:0']
        metrics[job['job']] = dict(completion=float(complete), coordinate_coverage=len(coordinates)/2,
            complete_variable_coverage=float(complete), time_utility=float(complete)/2,
            published_coordinates=coordinates, complete_variables=[0] if complete else [])
    result, pairs = r.summarize(rows, metrics, jobs,
        {cohort: {task['name']: task for task in values} for cohort, values in inventory.items()})
    for cohort in r.COHORTS:
        a, b = result[cohort]['comparisons']['candidate_vs_main'], result[cohort]['comparisons']['candidate_vs_held']
        assert a['coordinate_gains'] == 2 and a['coordinate_losses'] == 0
        assert b['coordinate_losses'] == 2 and b['coordinate_gains'] == 0
        assert len(b['completion_losses']) == 2 and not a['completion_losses']
        assert all(p['baseline'] == 'HELD_AUTOMATIC' for p in pairs['candidate_vs_held'][cohort])


def git_sources(tmp_path):
    import subprocess
    root = tmp_path/'source'; root.mkdir()
    def run(*args):
        return subprocess.check_output(['git', '-C', str(root), *args], text=True).strip()
    run('init', '-q')
    payload = root/'proof.txt'; payload.write_text('immutable source closure\n')
    run('add', 'proof.txt')
    run('-c', 'user.name=Harness Control', '-c', 'user.email=harness@example.invalid', 'commit', '-qm', 'fixture')
    commit = run('rev-parse', 'HEAD')
    frozen = dict(roots={key: dict(commit=commit, path='/removed/'+key,
        sources={'proof.txt': r.sha(payload)}, natives={}) for key in r.ROOTS})
    return root, frozen


def test_source_authentication_checks_four_roots_without_original_paths(tmp_path):
    repo, frozen = git_sources(tmp_path)
    issues = []
    result = r.identity.source_objects(frozen, issues, repo)
    assert not issues and result['status'] == 'CHECKED'
    assert set(result['roots']) == set(r.ROOTS)
    assert all(item['checked_files'] == 1 for item in result['roots'].values())


@pytest.mark.parametrize('mutation', ['held_hash', 'held_missing', 'extra_root', 'held_commit'])
def test_source_authentication_rejects_held_or_root_set_mutations(tmp_path, mutation):
    repo, frozen = git_sources(tmp_path)
    if mutation == 'held_hash': frozen['roots']['held']['sources']['proof.txt'] = '0'*64
    elif mutation == 'held_missing': frozen['roots'].pop('held')
    elif mutation == 'extra_root': frozen['roots']['foreign'] = deepcopy(frozen['roots']['held'])
    else: frozen['roots']['held']['commit'] = '0'*40
    issues = []
    result = r.identity.source_objects(frozen, issues, repo)
    assert issues and result['status'] == 'FAIL'


def test_four_root_archive_authentication_relocates_artifacts(tmp_path, monkeypatch):
    repo, frozen = git_sources(tmp_path)
    packet = tmp_path/'packet'; packet.mkdir()
    binary = packet/'binary'; binary.write_bytes(b'executed binary bytes')
    qualification = packet/'qualification.json'; qualification.write_text('{"fixture":true}\n')
    frozen.update(libdai_binary='/removed/libdai', libdai_sha256=r.sha(binary),
        libdai_qualification_path='/removed/qualification', libdai_qualification_sha256=r.sha(qualification),
        archived_artifacts={'/removed/libdai':dict(path='binary', sha256=r.sha(binary)),
            '/removed/qualification':dict(path='qualification.json', sha256=r.sha(qualification))}, input_manifests={})
    monkeypatch.setattr(r.identity.runner, 'REPO', repo)
    issues = []
    result = r.identity.archived_identity(packet, frozen, issues)
    assert not issues and result['source_objects']['status'] == 'CHECKED'
    assert result['required_artifacts'] == 2
