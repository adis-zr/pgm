"""Round14 harness controls: routing, frozen comparisons and honest diagnostics.

These tests launch no workers, solvers or native builds. Synthetic scheduling
records deliberately point at nonexistent inputs, so schedules cannot inspect
model contents or select jobs from measured outcomes.
"""
from collections import Counter, defaultdict
from copy import deepcopy
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'benchmarks/external'))
import query_adaptive14 as h
import query_properties13_dense as dense


PGM = ('MAIN_AUTOMATIC', 'HELD_AUTOMATIC', 'ROUND13_AUTOMATIC', 'PGM_AUTOMATIC')
COMPARATORS = ('LIBDAI_JT', 'LIBDAI_BP')
EXPECTED = {
    'stage_a': dict(pgm={'ROUND13_AUTOMATIC', 'PGM_AUTOMATIC'}, cells=60, ceiling=1800,
                    roots={'round13', 'candidate', 'harness'}, repeats={1, 2, 3}),
    'external': dict(pgm=set(PGM), cells=1210, ceiling=12000,
                     roots={'baseline', 'held', 'round13', 'candidate', 'harness'}, repeats={1, 2}),
    'dense': dict(pgm={'ROUND13_AUTOMATIC', 'PGM_AUTOMATIC'}, cells=288, ceiling=6000,
                  roots={'round13', 'candidate', 'harness'}, repeats={1, 2}),
}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def tasks(all_count=2, query_count=2):
    out = {}
    for cohort, count in (('all_marginal', all_count), ('query', query_count)):
        records = []
        for i in range(count):
            coordinates = [[0, 0], [0, 1], [1, 0], [1, 1]] if cohort == 'all_marginal' else [[0, 0], [0, 1]]
            records.append(dict(name=f'model_{i}', model=f'/nonexistent/input_{i}.uai',
                evidence=f'/nonexistent/input_{i}.uai.evid', model_sha256=digest(['model', i]),
                evidence_sha256=digest(['evidence', i]), query_sha256=digest(coordinates),
                queries=None if cohort == 'all_marginal' else coordinates,
                requested_coordinates=coordinates, requested_variables=sorted({v for v, _ in coordinates}),
                profile='all20' if cohort == 'all_marginal' else 'single8',
                outer_seconds=20 if cohort == 'all_marginal' else 8,
                epsilon='1/200', delta='1/1000000', mode='auto'))
        out[cohort] = records
    return out


def config(panel):
    protocol = h.protocol(panel)
    return dict(panel=panel, protocol=protocol, epsilon='1/200', delta='1/1000000',
        roots={key: dict(path='/nonexistent/'+key) for key in EXPECTED[panel]['roots']})


@pytest.mark.parametrize('panel', EXPECTED)
def test_phase_protocol_has_exact_roles_inventories_and_separate_caps(panel):
    value, expected = h.protocol(panel), EXPECTED[panel]
    assert set(value['pgm_arms']) == expected['pgm']
    assert set(value['expected_roots']) == expected['roots']
    assert set(value['replicates']) == expected['repeats']
    assert value['expected_cells'] == expected['cells']
    assert value['total_ceiling_s'] == expected['ceiling']
    expected_arms = expected['pgm'] if panel == 'stage_a' else expected['pgm'] | set(COMPARATORS)
    assert set(value['arms']) == expected_arms
    assert set(value['comparisons'].values()) == expected['pgm'] - {'PGM_AUTOMATIC'}


def test_unknown_phase_is_not_silently_treated_as_a_known_campaign():
    with pytest.raises((ValueError, KeyError)): h.protocol('round13')


@pytest.mark.parametrize('panel', EXPECTED)
def test_reference_source_is_never_routed_as_a_comparator(panel):
    value = config(panel)
    assert h.root_key(value, 'ROUND13_AUTOMATIC') == 'round13'
    assert h.root_key(value, 'PGM_AUTOMATIC') == 'candidate'
    if panel == 'external':
        assert h.root_key(value, 'MAIN_AUTOMATIC') == 'baseline'
        assert h.root_key(value, 'HELD_AUTOMATIC') == 'held'
    for arm in COMPARATORS:
        if panel == 'stage_a':
            with pytest.raises(ValueError): h.root_key(value, arm)
        else:
            assert h.root_key(value, arm) == ('baseline' if panel == 'external' else 'round13')
    with pytest.raises((ValueError, KeyError)): h.root_key(value, 'ROUND13_AUTOMATC')
    with pytest.raises((ValueError, KeyError)): h.root_key(value, 'LIBDAI_UNKNOWN')


@pytest.mark.parametrize('arm', PGM)
def test_each_pgm_reference_has_the_public_automatic_certificate_contract(arm):
    task = dict(epsilon='1/400', delta='1/10000000', mode='deterministic')
    contract = h.cell_contract(config('external'), task, arm)
    assert contract is not None and contract['reader'] == 'public'
    assert contract['policy'] == 'automatic'
    assert contract['policy_version'] == ('structural-portfolio-9' if arm == 'PGM_AUTOMATIC' else 'structural-portfolio-8')
    assert contract['epsilon'] == task['epsilon'] and contract['delta'] == task['delta']
    assert contract['mode'] == 'deterministic'
    assert set(contract['backends_allowed']) == {'structural', 'block', 'quotient', 'response'}


@pytest.mark.parametrize('arm', COMPARATORS)
def test_libdai_points_never_receive_a_pgm_certificate_contract(arm):
    assert h.cell_contract(config('external'), {}, arm) is None


@pytest.mark.parametrize('panel,counts,arms', [
    ('external', (61, 60), {'MAIN_AUTOMATIC': 242, 'HELD_AUTOMATIC': 242,
        'ROUND13_AUTOMATIC': 242, 'PGM_AUTOMATIC': 242, 'LIBDAI_JT': 121, 'LIBDAI_BP': 121}),
    ('dense', (24, 24), {'ROUND13_AUTOMATIC': 96, 'PGM_AUTOMATIC': 96, 'LIBDAI_JT': 48, 'LIBDAI_BP': 48}),
    ('stage_a', (4, 6), {'ROUND13_AUTOMATIC': 30, 'PGM_AUTOMATIC': 30}),
])
def test_complete_prespecified_matrix_includes_every_reference(panel, counts, arms):
    jobs = h.build_jobs(tasks(*counts), panel)
    assert len(jobs) == len({j['job'] for j in jobs}) == EXPECTED[panel]['cells']
    assert Counter(j['arm'] for j in jobs) == arms
    assert [j['schedule_index'] for j in jobs] == list(range(len(jobs)))
    assert {j['replicate'] for j in jobs if j['arm'] in EXPECTED[panel]['pgm']} == EXPECTED[panel]['repeats']
    if panel != 'stage_a':
        assert {j['replicate'] for j in jobs if j['arm'] in COMPARATORS} == {1}


@pytest.mark.parametrize('panel', EXPECTED)
def test_scheduler_accepts_small_control_inventories_without_reading_files(panel, monkeypatch):
    inventory = tasks(1, 1)
    def forbidden(*args, **kwargs):
        raise AssertionError('Scheduling must not read source/model/output files')
    with monkeypatch.context() as patch:
        patch.setattr(Path, 'open', forbidden)
        patch.setattr(Path, 'read_text', forbidden)
        patch.setattr(Path, 'read_bytes', forbidden)
        jobs = h.build_jobs(inventory, panel)
    per_task = 10 if panel == 'external' else 6
    assert len(jobs) == 2*per_task


@pytest.mark.parametrize('panel', EXPECTED)
def test_schedule_is_outcome_blind_and_input_order_independent(panel):
    inventory = tasks(); expected = h.build_jobs(inventory, panel)
    changed = deepcopy(inventory)
    for values in changed.values():
        values.reverse()
        for task in values:
            task.update(prior_wall_s=999, prior_outcome='FAILED', published=0)
    assert h.build_jobs(changed, panel) == expected


@pytest.mark.parametrize('panel', EXPECTED)
def test_all_pgm_references_share_paired_seed_and_task_identity(panel):
    jobs = h.build_jobs(tasks(), panel); groups = defaultdict(list)
    for job in jobs:
        groups[job['cohort'], job['task'], job['replicate']].append(job)
    for records in groups.values():
        pgm = [j for j in records if j['arm'] in EXPECTED[panel]['pgm']]
        assert {j['arm'] for j in pgm} == EXPECTED[panel]['pgm']
        assert len({j['seed'] for j in pgm}) == len({j['pair_id'] for j in pgm}) == 1
        assert all(type(j['seed']) is int and 0 <= j['seed'] < 2**63 for j in pgm)
        assert len({j['pair_position'] for j in pgm}) == len(pgm)


def test_model_content_change_rebinds_sampling_seed():
    inventory = tasks(1, 0); original = h.build_jobs(inventory, 'dense')
    inventory['all_marginal'][0]['model_sha256'] = 'f'*64
    changed = h.build_jobs(inventory, 'dense')
    assert {j['job'] for j in original} == {j['job'] for j in changed}
    before = {j['job']: j['seed'] for j in original}
    assert all(j['seed'] != before[j['job']] for j in changed)


def test_adding_fourth_reference_does_not_mutate_legacy_campaign_roles():
    h.build_jobs(tasks(1, 1), 'external')
    assert h.r12.PGM_ARMS == ('MAIN_AUTOMATIC', 'HELD_AUTOMATIC', 'PGM_AUTOMATIC')
    assert h.r12.ROOT_KEYS == {'MAIN_AUTOMATIC': 'baseline', 'HELD_AUTOMATIC': 'held', 'PGM_AUTOMATIC': 'candidate'}
    assert dense.PGM_ARMS == ('HELD_AUTOMATIC', 'PGM_AUTOMATIC')
    assert h.PGM_ARMS == PGM


@pytest.mark.parametrize('panel', EXPECTED)
def test_duplicate_task_identity_is_rejected_before_a_schedule_exists(panel):
    inventory = tasks(1, 1)
    inventory['query'].append(deepcopy(inventory['query'][0]))
    with pytest.raises(ValueError, match='Duplicate'): h.build_jobs(inventory, panel)


def test_projection_audit_preserves_distinct_validation_and_emission_counts():
    projection = dict(schema='query-publication-1', validated_inventory_count=128,
        validated_published=128, emitted_inventory_count=4, emitted_published=4,
        omitted_states='unknown, not zero', validation_scope='full original nonobserved inventory',
        risk_obligations={'allocated_delta': '1/1000000', 'coordinates': 128})
    raw = dict(published=4, attempts=[dict(accepted=True, published=128,
        worker_publication_projection=projection)], risk_allocations={'block': '1/2000000'})
    original = deepcopy(raw)
    result = h.projection_diagnostic(raw, [(8, 0), (8, 1), (8, 2), (8, 3), (8, 0)])
    assert result['requested_coordinate_count'] == 4 and result['raw_published'] == 4
    assert result['attempt_projections'] == [dict(index=0, accepted=True, worker_publication_projection=projection)]
    assert result['count_deficit_is_not_unique_coordinate_loss'] is True
    assert result['erasure_inferred_from_counts'] is False
    assert 'delivered_requested_coordinates' not in result
    assert isinstance(result['count_meanings'], (str, dict)) and result['count_meanings']
    assert raw == original


def test_missing_projection_and_large_attempt_count_do_not_prove_erasure():
    raw = dict(published=0, attempts=[dict(accepted=True, published=100),
        dict(accepted=False, published=200, worker_publication_projection=None)])
    result = h.projection_diagnostic(raw, [(1, 0)])
    assert result['requested_coordinate_count'] == 1 and result['raw_published'] == 0
    assert result['count_deficit_is_not_unique_coordinate_loss'] is True
    assert result['erasure_inferred_from_counts'] is False
    assert 'delivered_requested_coordinates' not in result
    assert all(p['worker_publication_projection'] is None for p in result['attempt_projections'])


def test_reused_dense_properties_never_equate_support_with_rank():
    def model(values):
        return dict(cards=[2, 2], factors=[dict(scope=(0, 1), values=list(map(F, values)))], evidence={})
    full_rank1 = dense.properties(model([2, 3, 4, 6]))
    sparse_rank2 = dense.properties(model([1, 0, 0, 2]))
    near_rank1 = dense.properties(model([2, 3, 4, F(6)+F(1, 2**80)]))
    assert full_rank1['source_zero_entries'] == 0 and full_rank1['rank_one_pair_factors'] == 1
    assert sparse_rank2['source_zero_entries'] == 2 and sparse_rank2['rank_one_pair_factors'] == 0
    assert near_rank1['source_zero_entries'] == 0 and near_rank1['rank_one_pair_factors'] == 0
    assert not any(p['population_claim'] for p in (full_rank1, sparse_rank2, near_rank1))


def test_stored_oracle_helper_preserves_evidence_scope_order_and_exact_mass(tmp_path):
    model = dict(cards=[2, 3], factors=[dict(scope=(1, 0), values=list(map(F, (1, 2, 3, 4, 5, 6)))),
        dict(scope=(), values=[F(1, 2**80)])], evidence={1: 1})
    path = tmp_path/'oracle.uai'; dense.write_model(path, model)
    parsed = dense.read_model(path)
    assert parsed == model
    truth = dense.exact_truth(parsed)
    assert truth['positive_mass'] is True and truth['enumerated_states'] == 2
    assert F(truth['normalizer']) == F(7, 2**80)
    assert truth['rows'] == {'0:0': '3/7', '0:1': '4/7'}
