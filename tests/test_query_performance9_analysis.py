"""Small deterministic controls for the new experiment's decision boundary."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess

import pytest
from benchmarks.external import analyze_query_performance9 as a
from benchmarks.external import run_query_performance9 as runner
from benchmarks.external import replay_query_performance9 as replay


def task(name='tiny', queries=None):
    return dict(name=name, model='/old/repo/tiny.uai', evidence='/old/repo/tiny.evid',
                model_sha256='a'*64, evidence_sha256='b'*64, queries=queries, outer_seconds=20)


@pytest.fixture
def metadata(monkeypatch):
    monkeypatch.setattr(a.h, 'metadata', lambda _: ([2, 3], {}))
    return None


def inventory():
    tasks = {cohort: [task(cohort + '_model')] for cohort in ('aa', 'all_marginal', 'query', 'former_unseen')}
    jobs = runner.build_jobs(tasks)
    return dict(tasks_by_cohort=tasks), jobs


def test_explicit_inventory_handles_comparator_repeats():
    frozen, jobs = inventory()
    checked = a.validate_jobs(frozen, jobs, deepcopy(jobs))
    assert checked['issues'] == []
    assert not checked['missing'] and not checked['extra']
    assert len(jobs) == 76
    assert {j['replicate'] for j in jobs if j['arm'] == 'LIBDAI_JT'} == {1, 5}


@pytest.mark.parametrize('field,value', [('seed', 99), ('phase', 'notprimary'), ('pair_id', 'other'), ('schedule_index', 999), ('pair_position', 7)])
def test_changed_job_binding_rejected(field, value):
    frozen, jobs = inventory()
    rows = deepcopy(jobs)
    rows[0][field] = value
    assert a.validate_jobs(frozen, jobs, rows)['issues']


def test_missing_planned_cell_is_not_cartesian_error():
    frozen, jobs = inventory()
    checked = a.validate_jobs(frozen, jobs, jobs[:-1])
    assert checked['missing'] == [jobs[-1]['job']]
    assert not checked['extra']


def test_duplicate_and_unplanned_cells_rejected():
    frozen, jobs = inventory()
    assert a.validate_jobs(frozen, jobs, jobs + [jobs[0]])['issues']
    extra = dict(jobs[0], job='unexpected')
    assert a.validate_jobs(frozen, jobs, jobs + [extra])['extra'] == ['unexpected']


def test_pair_seed_mismatch_rejected():
    frozen, jobs = inventory()
    jobs[1]['seed'] += 1
    assert any('seed' in error.lower() for error in a.validate_jobs(frozen, jobs, jobs)['issues'])


def test_seed_reuse_between_pairs_rejected():
    frozen, jobs = inventory()
    for j in jobs[2:4]:
        j['seed'] = jobs[0]['seed']
    assert a.validate_jobs(frozen, jobs, jobs)['issues']


def test_same_order_all_repeats_rejected():
    frozen, jobs = inventory()
    for j in jobs:
        if j['arm'] == 'MAIN_A':
            j['pair_position'] = 0
        elif j['arm'] == 'MAIN_B':
            j['pair_position'] = 1
    assert 'Unbalanced AB/BA order' in a.validate_jobs(frozen, jobs, jobs)['issues']


def events(jobs):
    return [event for i, job in enumerate(jobs) for event in
            [dict(kind='START', job=job['job'], jid=str(i)), dict(kind='SPAWNED', job=job['job'], jid=str(i)), dict(kind='RECEIPT', job=job['job'], jid=str(i))]]


def test_serial_exact_prefix_valid():
    _, jobs = inventory()
    assert a.validate_execution_order(jobs, events(jobs)) == []
    assert a.validate_execution_order(jobs, events(jobs[:3])) == []


def test_reordered_receipts_and_overlap_rejected():
    _, jobs = inventory()
    assert a.validate_execution_order(jobs, events([jobs[1], jobs[0]]))
    ev = events(jobs[:2]); ev[1], ev[3] = ev[3], ev[1]
    assert a.validate_execution_order(jobs, ev)


@pytest.mark.parametrize('kind', ['UNKNOWN', 'RECEIPT'])
def test_unmatched_ledger_events_rejected(kind):
    _, jobs = inventory()
    assert a.validate_execution_order(jobs, [dict(kind=kind, job=jobs[0]['job'], jid='0')])


def test_unclosed_start_rejected():
    _, jobs = inventory()
    assert a.validate_execution_order(jobs, events(jobs[:1])[:1])


def test_nonanswer_earliness_does_not_earn_speed(metadata):
    result = a.metric_record(task(), {'complete_within_contract': False}, {}, .01)
    assert result['time_utility'] == 0
    assert result['restricted_time_s'] == 20
    assert result['observed_completion_time_s'] is None


def test_complete_metric_uses_full_end_to_end_wall(metadata):
    pubs = {f'{v}:{s}': {} for v, k in enumerate([2, 3]) for s in range(k)}
    result = a.metric_record(task(), {'complete_within_contract': True}, pubs, 5)
    assert [result[k] for k in a.METRICS] == [1., 1., 1., .75]
    assert result['observed_completion_time_s'] == 5


def test_partial_coordinates_are_not_complete_distributions(metadata):
    pubs = {'0:0': {}, '1:0': {}, '1:1': {}}
    result = a.metric_record(task(), {'complete_within_contract': False}, pubs, 20.1)
    assert result['coordinate_coverage'] == .6
    assert result['complete_variable_coverage'] == 0


def test_subset_state_query_still_requires_original_all_states(metadata):
    result = a.metric_record(task(queries=[[0, 0]]), {'complete_within_contract': True}, {'0:0': {}}, 1)
    assert result['completion'] == 1
    assert result['coordinate_coverage'] == 1
    assert result['complete_variable_coverage'] == 0


def test_query_fraction_is_macro_not_raw_count(metadata):
    one = a.metric_record(task(queries=[[0, 0], [0, 1]]), {'complete_within_contract': False}, {'0:0': {}}, 20)
    all_ = a.metric_record(task(), {'complete_within_contract': False}, {'0:0': {}}, 20)
    assert one['coordinate_coverage'] == .5
    assert all_['coordinate_coverage'] == .2


def test_late_complete_cannot_receive_utility(metadata):
    with pytest.raises(ValueError, match='Late completion'):
        a.metric_record(task(), {'complete_within_contract': True}, {}, 20.1)


@pytest.mark.parametrize('clock', [-1., float('nan'), float('inf')])
def test_invalid_clock_rejected(metadata, clock):
    with pytest.raises(ValueError):
        a.metric_record(task(), {}, {}, clock)


def test_safe_relocation_never_falls_back_to_creator(tmp_path):
    original = task()
    frozen = {'roots': {'harness': {'path': '/old/repo'}}}
    relocated = a.relocate_task(original, frozen, tmp_path)
    assert relocated['model'] == str(tmp_path / 'tiny.uai')
    assert not Path(relocated['model']).exists()


@pytest.mark.parametrize('relative', ['../escape', '/absolute', 'a\nb', ''])
def test_unsafe_relocation_rejected(tmp_path, relative):
    original = dict(task(), model_relative=relative)
    with pytest.raises(ValueError):
        a.relocate_task(original, {'roots': {}}, tmp_path)


def test_unknown_absolute_input_refuses_instead_of_reading_creator(tmp_path):
    with pytest.raises(ValueError, match='relative input'):
        a.relocate_task(task(), {'roots': {}}, tmp_path)


def test_all_three_git_source_roots_checked(tmp_path):
    subprocess.run(['git', 'init', '-q', str(tmp_path)], check=True)
    (tmp_path / 'source.txt').write_text('source\n')
    subprocess.run(['git', '-C', str(tmp_path), 'add', 'source.txt'], check=True)
    subprocess.run(['git', '-C', str(tmp_path), '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'fixture'], check=True)
    commit = subprocess.check_output(['git', '-C', str(tmp_path), 'rev-parse', 'HEAD'], text=True).strip()
    frozen = {'roots': {key: dict(commit=commit, sources={'source.txt': hashlib.sha256(b'source\n').hexdigest()}) for key in ('baseline', 'candidate', 'harness')}}
    issues = []
    result = a.source_objects(frozen, issues, tmp_path)
    assert not issues and result['status'] == 'CHECKED'
    replay.require_source_objects({'archived_identity': {'source_objects': result}})
    frozen['roots']['candidate']['sources']['source.txt'] = '0'*64
    assert a.source_objects(frozen, [], tmp_path)['status'] == 'FAIL'


def test_replay_requires_every_source_root():
    with pytest.raises(ValueError):
        replay.require_source_objects({'archived_identity': {'source_objects': {'status': 'CHECKED', 'roots': {'baseline': {'status': 'CHECKED'}}}}})


def test_pair_metric_seed_binding(metadata):
    _, jobs = inventory()
    cells = {j['job']: a.metric_record(task(), {'complete_within_contract': False}, {}, .1) for j in jobs}
    pairs = a.paired_metrics(jobs, cells, 'all_marginal')
    assert len(pairs) == 8
    assert all(p['differences'] == dict.fromkeys(a.METRICS, 0.) for p in pairs)
    selected = next(j for j in jobs if j['arm'] == 'PGM_AUTOMATIC')
    selected['seed'] += 1
    with pytest.raises(ValueError, match='identical frozen seed'):
        a.paired_metrics(jobs, cells, selected['cohort'])


def test_missing_pair_cannot_be_filled_with_zero(metadata):
    _, jobs = inventory()
    cells = {j['job']: a.metric_record(task(), {'complete_within_contract': False}, {}, .1) for j in jobs}
    target = next(j for j in jobs if j['cohort'] == 'all_marginal')
    del cells[target['job']]
    assert len(a.paired_metrics(jobs, cells, 'all_marginal')) == 7


def test_hard_receipt_cleanup_and_deadline_preserved():
    receipt = dict(wall_s=1., outcome='COMPLETED', returncode=0, cleanup_unresolved=False, group_empty_at_receipt=True, nested_groups_live_at_receipt=0)
    assert a.old.checked_receipt(receipt, 2)
    for change in ({'cleanup_unresolved': True}, {'group_empty_at_receipt': False}, {'nested_groups_live_at_receipt': 1}, {'wall_s': 3}, {'outcome': 'DEADLINE'}):
        assert not a.old.checked_receipt(dict(receipt, **change), 2)


def budget_fixture(tmp_path):
    (tmp_path / 'setup').mkdir()
    path = tmp_path / 'setup/RECEIPTS.jsonl'
    path.write_text(json.dumps(dict(kind='RECEIPT', jid='prior', wall_s=1.)) + '\n')
    frozen = dict(archived_charge_ledgers={}, external_charge_ledgers=[],
                  setup_receipts=dict(path='setup/RECEIPTS.jsonl', sha256=a.h.sha(path)),
                  pre_scoring_charged_s=1., total_ceiling_s=24000, scored_ceiling_s=21000)
    return path, frozen


def test_portable_budget_never_reads_original_path(tmp_path):
    path, frozen = budget_fixture(tmp_path)
    frozen['setup_receipts']['original_path'] = '/nonexistent/creator/ledger'
    issues = []
    result = a.budget_accounting(tmp_path, frozen, [dict(jid='scored', wall_s=2.)], issues)
    assert not issues and result['total_at_analysis_s'] == 3


def test_duplicate_jid_across_phase_is_hard_failure(tmp_path):
    _, frozen = budget_fixture(tmp_path)
    issues = []
    a.budget_accounting(tmp_path, frozen, [dict(jid='prior', wall_s=2.)], issues)
    assert any('Duplicate' in issue for issue in issues)


def test_tampered_charge_archive_rejected(tmp_path):
    path, frozen = budget_fixture(tmp_path)
    path.write_text(path.read_text() + '\n')
    issues = []
    a.budget_accounting(tmp_path, frozen, [], issues)
    assert any('changed' in issue for issue in issues)


def test_total_budget_includes_prior_work(tmp_path):
    _, frozen = budget_fixture(tmp_path)
    issues = []
    a.budget_accounting(tmp_path, frozen, [dict(jid='scored', wall_s=24000.)], issues)
    assert 'Total compute ceiling exceeded' in issues


@pytest.mark.parametrize('outcome', ['NONZERO_EXIT', 'LAUNCH_FAILED', 'SUPERVISOR_ERROR_AFTER_LAUNCH', 'CLEANUP_UNRESOLVED', 'COMPLETED_LEADER_EXIT_SURVIVORS_KILLED'])
def test_unexpected_outer_failure_not_censored_performance(outcome):
    assert a.receipt_outcome_fault(dict(outcome=outcome, returncode=1))


@pytest.mark.parametrize('outcome', ['TIMEOUT_KILL', 'MEMORY_KILL'])
def test_resource_refusals_remain_legitimate_nonanswers(outcome):
    assert a.receipt_outcome_fault(dict(outcome=outcome, returncode=-9)) is None


def test_completed_outer_nonzero_exit_is_invalid():
    assert a.receipt_outcome_fault(dict(outcome='COMPLETED', returncode=1))


def test_libdai_internal_failure_is_retained_nonanswer_not_invalid_campaign():
    assert a.receipt_outcome_fault(dict(outcome='NONZERO_EXIT', returncode=-6), 'LIBDAI_JT') is None
    assert a.receipt_outcome_fault(dict(outcome='NONZERO_EXIT', returncode=1), 'PGM_AUTOMATIC')
    assert a.receipt_outcome_fault(dict(outcome='LAUNCH_FAILED', returncode=None), 'LIBDAI_JT')
