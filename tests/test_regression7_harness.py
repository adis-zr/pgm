"""Diagnostic-only harness controls; no inference or benchmark launches."""
from copy import deepcopy
from fractions import Fraction
import json
from pathlib import Path
import sys

import pytest

HERE = Path(__file__).resolve().parents[1] / 'benchmarks/external'
sys.path.insert(0, str(HERE))
import run_regression7 as runner
import analyze_regression7 as analyze


def plan():
    return json.loads(runner.PLAN.read_text())


def inventory(monkeypatch):
    bindings = plan()['input_bindings']
    full = [dict(b, model='/m', evidence='/e') for b in bindings['all_marginal']]
    query = []
    for binding in bindings['query']:
        coordinates = [[v, state] for v in binding['requested_variables'] for state in range(2)]
        query.append(dict(binding, model='/m', evidence='/e', queries=coordinates, requested_coordinates=coordinates))
    monkeypatch.setattr(runner.inherited, 'task_inventory', lambda cohort: deepcopy(full if cohort == 'all_marginal' else query))


def test_authoritative_matrix_has_balance_and_explicit_ids(monkeypatch):
    inventory(monkeypatch); declared = plan(); tasks, jobs = runner.build_inventory(declared)
    assert len(tasks) == 9 and len(jobs) == 106
    assert [j['job'] for j in jobs] == [j['id'] for j in declared['timed_diagnostic']['jobs']]
    assert sum(j['outer_seconds'] for j in jobs) == 1604
    for seed in (1, 2):
        for name in declared['timed_diagnostic']['loss_models']:
            for arm in runner.ARMS:
                assert sorted(j['position'] for j in jobs if j['task'] == name and j['seed'] == seed and j['arm'] == arm) == [1, 2, 3]


@pytest.mark.parametrize('field,value', [('arm', 'C'), ('seed', 7), ('slot', 3), ('outer_seconds', 19), ('pgm_seconds', 20), ('sequence', 2)])
def test_declared_job_contract_or_order_mutation_refused(monkeypatch, field, value):
    inventory(monkeypatch); declared = plan(); declared['timed_diagnostic']['jobs'][0][field] = value
    with pytest.raises(ValueError, match='order/contract'): runner.build_inventory(declared)


def test_duplicate_declared_job_identity_refused(monkeypatch):
    inventory(monkeypatch); declared = plan(); jobs = declared['timed_diagnostic']['jobs']; jobs[1]['id'] = jobs[0]['id']
    with pytest.raises(ValueError, match='Duplicate declared job'): runner.build_inventory(declared)


@pytest.mark.parametrize('key,value', [('epsilon', '1/2'), ('delta', '1/2'), ('mode', 'exact'),
    ('model_sha256', 'wrong'), ('coordinates_sha256', 'wrong')])
def test_normative_query_binding_mutation_refused(monkeypatch, key, value):
    inventory(monkeypatch); declared = plan(); declared['input_bindings']['query'][0][key] = value
    with pytest.raises(ValueError, match='input/query binding'): runner.build_inventory(declared)


def test_normative_binding_source_mutation_refused(monkeypatch):
    inventory(monkeypatch); declared = plan(); declared['input_bindings']['source_sha256'] = 'wrong'
    with pytest.raises(ValueError, match='binding source'): runner.build_inventory(declared)


def test_public_command_keeps_automatic_and_query_contract(monkeypatch, tmp_path):
    inventory(monkeypatch); tasks, jobs = runner.build_inventory(plan()); tasks = {t['name']: t for t in tasks}
    for job in jobs:
        task = tasks[job['task']]; cmd = runner.command({'runtime_python': '/python'}, task, job, tmp_path)
        assert cmd[:3] == ['/python', '-m', 'pgm'] and '--policy' not in cmd
        assert cmd[cmd.index('--budget') + 1] == str(task['pgm_seconds'])
        assert cmd[cmd.index('--seed') + 1] == str(job['seed'])
        assert cmd[cmd.index('--delta') + 1] == task['delta']
        assert cmd.count('--query') == len(task.get('queries') or [])
        assert runner.contract(task, job['arm'])['policy_version'] == runner.VERSIONS[job['arm']]


def receipt():
    return dict(wall_s=.2, outcome='COMPLETED', returncode=0, peak_tree_rss_bytes=100,
        cleanup_unresolved=False, group_empty_at_receipt=True, nested_groups_live_at_receipt=0, jid='one')


@pytest.mark.parametrize('changes', [{'cleanup_unresolved': True}, {'group_empty_at_receipt': False},
    {'nested_groups_live_at_receipt': 1}, {'wall_s': float('nan')}, {'wall_s': True},
    {'returncode': 1}, {'wall_s': 21}, {'outcome': 'TIMEOUT_KILL'}])
def test_outer_receipt_not_relaxed(changes):
    assert runner.receipt_ok(receipt(), 20)
    assert not runner.receipt_ok(dict(receipt(), **changes), 20)


def model(tmp_path):
    path = tmp_path / 'tiny.uai'; path.write_text('MARKOV\n2\n2 2\n0\n')
    ev = tmp_path / 'tiny.uai.evid'; ev.write_text('0\n')
    return dict(name='tiny', model=str(path), evidence=str(ev), model_sha256=runner.sha(path), evidence_sha256=runner.sha(ev),
        outer_seconds=20, pgm_seconds=19.5, epsilon='1/200', delta='1/1000000', mode='auto')


def public_result(task):
    return dict(answers=[dict(variable=v, state=s, point='1/2', lo='1/2', hi='1/2', guarantee='EXACT') for v in range(2) for s in range(2)],
        K=4, published=4, positive_mass_witness=True, outcome='COMPLETE', guarantee='EXACT',
        binding={key: task[key] for key in ('model_sha256', 'evidence_sha256')}, policy='automatic',
        policy_version='structural-portfolio-8', epsilon=task['epsilon'], delta=task['delta'], mode='auto',
        wall_s=.1, hard_deadline_respected=True, attempts=[],
        risk_allocations={key: str(Fraction(value) * Fraction(task['delta'])) for key, value in runner.contract(task, 'C')['risk_shares'].items()})


@pytest.mark.parametrize('mutation', ['duplicate', 'late', 'policy', 'geometry', 'binding', 'risk'])
def test_public_reader_reuses_strict_boundary(tmp_path, mutation):
    task = model(tmp_path); raw = public_result(task)
    config = {'protocol': {'output_validation': {'claimed_publication_timestamps': 'finite_within_cli_and_recorded_api_budgets'}}}
    job = dict(job='test', task='tiny', arm='C', block=1, seed=1, cohort='loss_models')
    runner.atomic_json(tmp_path / 'result.json', raw)
    assert runner.read_cell(config, task, job, tmp_path, receipt(), True)['complete_within_contract']
    if mutation == 'duplicate': raw['answers'][1] = deepcopy(raw['answers'][0])
    elif mutation == 'late': raw['wall_s'] = 19.6
    elif mutation == 'policy': raw['policy_version'] = 'structural-portfolio-7'
    elif mutation == 'geometry': raw['answers'][0]['lo'] = '3/4'
    elif mutation == 'binding': raw['binding']['model_sha256'] = 'wrong'
    elif mutation == 'risk': raw['risk_allocations']['block'] = '1'
    runner.atomic_json(tmp_path / 'result.json', raw)
    assert not runner.read_cell(config, task, job, tmp_path, receipt(), True)['complete_within_contract']


def pair_row(arm, pubs, complete=False):
    return dict(arm=arm, job=arm, task='tiny', block=1, seed=1, cohort='loss_models', published_rows={p: {} for p in pubs},
        complete_within_contract=complete, wall_s=1 if arm == 'A' else 2)


def test_losses_not_netted_and_partial_latency_not_a_speed_win(tmp_path):
    task = model(tmp_path)
    pair = analyze.pair_record(pair_row('A', ['0:0', '0:1']), pair_row('C', ['0:1', '1:1']), task)
    assert pair['lost_coordinates'] == ['0:0'] and pair['gained_coordinates'] == ['1:1']
    assert pair['lost_complete_variables'] == [0] and pair['gained_complete_variables'] == []
    assert pair['wall_ratio'] is None and pair['candidate_wall_s'] == 2
    pair = analyze.pair_record(pair_row('A', [], True), pair_row('C', [], True), task)
    assert pair['wall_ratio'] == 2


def stream(rate, split=1):
    return analyze.work_record({'attempts': [{'backend': 'block', 'wall_s': 1024 / rate if rate else None, 'mechanism': dict(route='pac', draws=1024,
        draws_per_s=rate, mb_cap=4096, mb_splits=split, Kq=4, cert_evals=2,
        anytime_return={'last_checked_draws': 1024, 'completed_checkpoint_count': 2})}]})


def test_reported_signature_ratios_and_missing_checkpoints():
    rows = {arm: pair_row(arm, []) for arm in runner.ARMS}
    work = {'A': stream(4), 'B': stream(9), 'C': stream(12)}
    row = analyze.throughput_block(rows, work)
    assert row['status'] == 'RECORDED_SIGNATURE_MATCHED' and row['ratio'] == 2 and row['aa_ratio'] == 2.25
    assert work['A']['streams'][0]['checkpoint_prefixes'] is None
    work['C'] = stream(12, split=2)
    row = analyze.throughput_block(rows, work)
    assert row['status'] == 'DIFFERENT_RECORDED_SIGNATURE' and row['ratio'] is None
    assert len(row['construction_sha256']) == 3


def test_missing_rate_or_stream_not_imputed():
    rows = {arm: pair_row(arm, []) for arm in runner.ARMS}
    work = {'A': stream(4), 'B': stream(9), 'C': stream(None)}
    assert analyze.throughput_block(rows, work)['status'] == 'RATE_UNAVAILABLE'
    work['C'] = {'streams': []}
    assert analyze.throughput_block(rows, work)['status'] == 'UNAVAILABLE_OR_MULTIPLE_STREAMS'


def test_archived_native_corruption_detected(tmp_path):
    path = tmp_path / 'native.so'; path.write_bytes(b'native')
    record = {'archived_artifacts': {'/old/native.so': {'path': path.name, 'sha256': runner.sha(path)}}}
    issues = []; analyze.verify_artifacts(tmp_path, record, issues); assert issues == []
    path.write_bytes(b'changed'); analyze.verify_artifacts(tmp_path, record, issues)
    assert issues == ['Archived artifact missing/changed: /old/native.so']


def test_replay_refuses_output_inside_protected_evidence(tmp_path):
    with pytest.raises(SystemExit) as error:
        analyze.main([str(tmp_path), '--replay', '--output-dir', str(tmp_path / 'overwrite')])
    assert error.value.code == 2
