"""Round-4 prospective gates; these tests never run inference or libDAI."""
import copy
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'benchmarks/external'))
import analyze_performance4 as a
import run_performance4 as runner


def test_round4_matrix_contract_and_causal_baseline():
    plan = json.loads(runner.PROTOCOL_PATH.read_text())
    assert plan['schema'] == 'PGM_UNTUNED_PERFORMANCE_PLAN_4'
    assert plan['arms'] == list(runner.ARMS)
    assert len(runner.task_inventory()) * len(runner.ARMS) * len(plan['replicates']) == 732
    assert runner.BASELINE_COMMIT == plan['baseline_commit'] == '23a1136bb9cdeca205e7444e58a4aedbb66f6a65'
    baseline = runner.contract('BASE_AUTOMATIC'); candidate = runner.contract('PGM_AUTOMATIC')
    assert baseline['policy_version'] == 'structural-portfolio-3'
    assert candidate['policy_version'] == 'structural-portfolio-5'
    archived_versions = dict(plan['policy_versions'], PGM_AUTOMATIC='structural-portfolio-4')
    assert runner.contract('PGM_AUTOMATIC', archived_versions)['policy_version'] == 'structural-portfolio-4'
    assert runner.contract('PGM_AUTOMATIC', plan['policy_versions']) == candidate
    assert {k: v for k, v in baseline.items() if k != 'policy_version'} == {k: v for k, v in candidate.items() if k != 'policy_version'}
    assert plan['contract']['pgm_seconds'] == 19.5 and plan['contract']['outer_seconds'] == 20
    assert 'replay_performance4.py' in runner.HARNESS_NAMES
    assert 'run_performance.py' not in runner.HARNESS_NAMES
    assert all((ROOT / 'benchmarks/external' / name).is_file() for name in runner.HARNESS_NAMES)
    assert plan['budget']['total_ceiling_seconds'] == sum(plan['budget'][key] for key in (
        'development_ceiling_seconds', 'qualification_ceiling_seconds', 'scored_ceiling_seconds', 'contingency_seconds')) == 18000
    assert 'previous_automatic_preservation' not in plan['release_gates']
    assert 'material_end_to_end_gain' not in plan['release_gates']


def _release():
    return dict(schema='UNTUNED_RUNTIME_ANALYSIS_V4', validity='PASS', completeness='PASS', expected_cells=732,
        recorded_cells=732, terminal_receipts=732,
        same_host_preservation={'accepted': {'decision': 'PASS'}, 'automatic': {'decision': 'PASS'}},
        previous_candidate_preservation={'decision': 'FAIL'}, partial_preservation={'decision': 'PASS'},
        material_gain={'decision': 'FAIL'}, anytime_return={'decision': 'PASS'},
        pairs={'accepted_preservation': {'cost_flags': []}, 'automatic_vs_automatic': {'cost_flags': []}})


def test_repair_gates_do_not_relabel_history_or_require_speed_win():
    result = _release()
    assert a.release_decision(result)['decision'] == 'ELIGIBLE'
    assert 'previous_automatic52' not in a.release_decision(result)['gates']
    for field in ('partial_preservation', 'anytime_return'):
        changed = copy.deepcopy(result); changed[field]['decision'] = 'FAIL'
        assert a.release_decision(changed)['decision'] == 'HOLD'
    result['pairs']['automatic_vs_automatic']['cost_flags'] = ['slower']
    assert a.release_decision(result)['decision'] == 'HOLD'


def _raw(route='pac', backend='block', label='PAC'):
    coords = [[0, 0]]
    metadata = dict(retained_checkpoint_coordinates=coords, retained_checkpoint_count=1,
        retained_checkpoint_coordinates_sha256=hashlib.sha256(json.dumps(coords, separators=(',', ':')).encode()).hexdigest())
    mechanism = dict(route=route, anytime_return=metadata)
    if route == 'exact': mechanism['exact_route'] = {'status': 'OK'}
    if route == 'structural': mechanism['stats'] = {'components': [{'route': 'dag'}]}
    return dict(backend=backend, last_attempted_backend='quotient',
        attempts=[dict(backend=backend, published=1, mechanism=mechanism), dict(backend='quotient', published=0)],
        answers=[dict(var=0, state=0, guarantee=label, source=dict(backend=backend, attempt=0))],
        publication_sources=[dict(backend=backend, attempt=0, published=1)])


def test_provenance_uses_actual_producer_and_authenticates_checkpoint():
    key = ('t', 'PGM_AUTOMATIC', 1)
    raw = _raw(); delivered = {key: {'0:0': {}}}; issues = []
    result = a.publication_provenance({key: raw}, delivered, issues)
    assert not issues
    rec = result[a._cell_key(key)]
    assert rec['algorithm_class'] == 'PAC' and rec['producer_counts'][0]['backend'] == 'block'
    assert rec['last_attempted_backend'] == 'quotient'
    for mutation in ('source', 'hash', 'summary', 'backend', 'checkpoint'):
        changed = copy.deepcopy(raw)
        if mutation == 'source': changed['answers'][0]['source']['attempt'] = 1
        if mutation == 'hash': changed['attempts'][0]['mechanism']['anytime_return']['retained_checkpoint_coordinates_sha256'] = 'bad'
        if mutation == 'summary': changed['publication_sources'][0]['published'] = 2
        if mutation == 'backend': changed['backend'] = 'quotient'
        if mutation == 'checkpoint': changed['attempts'][0]['mechanism'].pop('anytime_return')
        faults = []; a.publication_provenance({key: changed}, delivered, faults)
        assert faults, mutation


def test_old_ambiguous_provenance_is_unknown_not_last_attempt():
    raw = _raw(route='structural', backend='structural', label='DETERMINISTIC')
    raw['answers'][0].pop('source')
    source, error = a._source_attempt(raw, raw['answers'][0])
    assert not error and source['backend'] == 'structural' and source['inferred']
    raw['attempts'][1]['published'] = 1
    source, error = a._source_attempt(raw, raw['answers'][0])
    assert source is None and 'ambiguous' in error
    key = ('t', 'BASE_AUTOMATIC', 1); issues = []
    record = a.publication_provenance({key: raw}, {key: {'0:0': {}}}, issues)[a._cell_key(key)]
    assert not issues and record['algorithm_class'] == 'UNKNOWN'


def test_det_label_alone_does_not_establish_exact_algorithm():
    assert a._algorithm_class({'backend': 'unknown', 'mechanism': {}}, 'DETERMINISTIC') == 'UNKNOWN'
    assert a._algorithm_class(_raw('structural', 'structural', 'DETERMINISTIC')['attempts'][0], 'DETERMINISTIC') == 'EXACT_ALGORITHM_ENCLOSURE'
    assert a._algorithm_class(_raw('exact', 'block', 'DETERMINISTIC')['attempts'][0], 'DETERMINISTIC') == 'EXACT_ALGORITHM_ENCLOSURE'
    assert a._algorithm_class(_raw()['attempts'][0], 'EXACT') == 'PAC'


def test_bn13_gate_is_positive_valid_delivery_every_candidate_policy_repeat():
    plan = json.loads(runner.PROTOCOL_PATH.read_text()); frozen = dict(protocol=plan, replicates=[1, 2])
    rows = [dict(task='BN_13', arm=arm, replicate=rep, complete_within_contract=False)
            for arm in ('PGM_ACCEPTED', 'PGM_AUTOMATIC') for rep in (1, 2)]
    delivered = {(r['task'], r['arm'], r['replicate']): {'0:0': {}} for r in rows}
    assert a.anytime_return_gate(frozen, rows, {}, delivered)['decision'] == 'PASS'
    delivered['BN_13', 'PGM_AUTOMATIC', 2] = {}
    assert a.anytime_return_gate(frozen, rows, {}, delivered)['decision'] == 'FAIL'
    assert a.anytime_return_gate(frozen, rows, {}, delivered, ['missing'])['decision'] == 'INCOMPLETE'


def test_jt_same_order_direction_and_guarantee_cohort_are_correct():
    tasks = {'exact': {}, 'pac': {}}
    rows = []; provenance = {}
    for task, cls in [('exact', 'EXACT_ALGORITHM_ENCLOSURE'), ('pac', 'PAC')]:
        for rep in (1, 2):
            for arm in ('PGM_ACCEPTED', 'PGM_AUTOMATIC', 'BASE_ACCEPTED', 'BASE_AUTOMATIC', 'LIBDAI_JT'):
                wall = 1 if arm == 'LIBDAI_JT' else 9 if task == 'exact' else 0.01
                rows.append(dict(task=task, arm=arm, replicate=rep, complete_within_contract=True, wall_s=wall))
                provenance[a._cell_key((task, arm, rep))] = dict(algorithm_class=cls)
    result = a.jt_algorithm_comparison(rows, tasks, [1, 2], provenance)['PGM_AUTOMATIC']
    assert result['typical_same_order'] == 'SUPPORTED'
    assert result['exact_algorithm']['tasks'] == ['exact']
    assert result['exact_algorithm']['by_repeat']['1']['median_ratio'] == 9
    assert result['excluded_from_exact'] == [dict(task='pac', classes=['PAC', 'PAC'])]
    next(row for row in rows if row['task'] == 'exact' and row['arm'] == 'PGM_AUTOMATIC' and row['replicate'] == 2)['wall_s'] = 11
    assert a.jt_algorithm_comparison(rows, tasks, [1, 2], provenance)['PGM_AUTOMATIC']['typical_same_order'] == 'NOT_SUPPORTED'


def test_prior_reference_remains_exact_hash_bound_historical52():
    directory = ROOT / 'documentation/performance/round2/results'
    analysis_path, freeze_path = directory / 'ANALYSIS.json', directory / 'FREEZE.json'
    old = json.loads(freeze_path.read_text()); analysis = json.loads(analysis_path.read_text())
    reference = dict(analysis_path=str(analysis_path), analysis_sha256=a.h.sha(analysis_path), freeze_path=str(freeze_path),
        freeze_sha256=a.h.sha(freeze_path), arm='PGM_AUTOMATIC', engine_commit=old['roots']['candidate']['commit'])
    frozen = dict(protocol={'schema': 'PGM_UNTUNED_PERFORMANCE_PLAN_4'}, tasks=old['tasks'], previous_candidate_reference=reference)
    result = a.previous_candidate_target(frozen, dict(PGM_AUTOMATIC=analysis['complete_both']['PGM_AUTOMATIC']), [], [])
    assert result['decision'] == 'PASS' and result['previous_count'] == 52
    changed = copy.deepcopy(frozen); changed['previous_candidate_reference']['engine_commit'] = 'changed'
    assert a.previous_candidate_target(changed, dict(PGM_AUTOMATIC=[]), [], [])['decision'] == 'FAIL'


def test_development4_executes_declared_26_distinct_cells_only():
    import run_development4 as development
    plan = json.loads(development.PLAN.read_text()); cells = development.scheduled_cells(plan)
    assert len(cells) == 26
    assert len([cell for cell in cells if cell['cohort'] == 'bn13']) == 8
    assert len([cell for cell in cells if cell['cohort'] == 'routing']) == 18
    assert all(cell['replicate'] == 1 for cell in cells if cell['cohort'] == 'routing')
    for policy in ('accepted', 'automatic'):
        arms = {'BASE_' + policy.upper(), 'PGM_' + policy.upper()}
        first = [cell['arm'] for cell in cells if cell['task'] == 'BN_13' and cell['arm'] in arms and cell['replicate'] == 1]
        second = [cell['arm'] for cell in cells if cell['task'] == 'BN_13' and cell['arm'] in arms and cell['replicate'] == 2]
        assert first == list(reversed(second))
    assert 'run_development4.py' in runner.HARNESS_NAMES



def test_repair_development_has_all_nine_cost_flags_and_bn13_seeds_within_280s():
    import run_development4 as development
    path = ROOT / 'documentation/performance/round4/DEVELOPMENT_REPAIR1_PLAN.json'
    plan = json.loads(path.read_text()); cells = development.scheduled_cells(plan)
    assert len(cells) == 14 and plan['external_probes']['ceiling_seconds'] == 280
    assert {cell['arm'] for cell in cells} == {'PGM_ACCEPTED', 'PGM_AUTOMATIC'}
    assert len([cell for cell in cells if cell['cohort'] == 'overhead']) == 9
    assert [cell['task'] for cell in cells if cell['cohort'] == 'capability'] == ['MUNIN1']
    assert {(cell['arm'], cell['replicate']) for cell in cells if cell['task'] == 'BN_13'} == {
        ('PGM_ACCEPTED', 1), ('PGM_ACCEPTED', 2), ('PGM_AUTOMATIC', 1), ('PGM_AUTOMATIC', 2)}
    assert all(cell['arm'].startswith('PGM_') for cell in cells)



def test_primary2_debits_prior_receipts_without_extending_the_shared_ceiling(tmp_path, monkeypatch):
    tasks = [dict(name='task%d' % index, model_sha256='m%d' % index, evidence_sha256='e%d' % index) for index in range(61)]
    old_commit = '259b8ac46177fcd49839f644727da4c04a2417fb'
    old = dict(expected_cells=732, arms=list(runner.ARMS), replicates=[1, 2], tasks=tasks,
               roots={'candidate': {'commit': old_commit}, 'baseline': {'commit': runner.BASELINE_COMMIT}})
    (tmp_path / 'FREEZE.json').write_text(json.dumps(old))
    (tmp_path / 'RECEIPTS.jsonl').write_text('bound receipt fixture\n')
    receipts = [dict(job=runner.job_name(task, arm, repeat), wall_s=1.0)
                for task in tasks for arm in runner.ARMS for repeat in (1, 2)]
    monkeypatch.setattr(runner.checks, 'receipts', lambda path: receipts)
    config = dict(tasks=tasks, protocol={'prior_primary': {'candidate_commit': old_commit},
                                       'budget': {'scored_ceiling_seconds': 14640}})
    runner.bind_prior_primary(config, tmp_path)
    assert config['primary_charge_before_s'] == 732
    assert config['scored_ceiling_s'] == 14640 - 732
    assert config['primary_total_ceiling_s'] == 14640
    assert config['prior_primary_reference']['freeze_packet_relative'] == 'prior_primary/FREEZE.json'
    assert config['prior_primary_reference']['receipts_packet_relative'] == 'prior_primary/RECEIPTS.jsonl'
    receipts[0]['wall_s'] = float('nan')
    import pytest
    with pytest.raises(RuntimeError): runner.bind_prior_primary(config, tmp_path)
