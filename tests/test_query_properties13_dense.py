"""Dense protocol/source/oracle checks; no inference or native compilation."""
from collections import Counter, defaultdict
from copy import deepcopy
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'benchmarks/external'))
import query_properties13_dense as dense


def model():
    # Reversed scope distinguishes UAI row-major order from variable-id order.
    return dict(cards=[2, 3], factors=[dict(scope=(1, 0), values=list(map(F, (1, 2, 3, 4, 5, 6)))),
        dict(scope=(), values=[F(1, 8)])], evidence={1: 1})


@pytest.mark.parametrize('value', [F(0), F(1), F(7, 8), F(1, 2**80), F(2**80+1, 2**80)])
def test_exact_decimal_has_no_binary64_roundtrip(value):
    token = dense.decimal(value)
    assert '/' not in token and 'e' not in token.lower()
    assert F(token) == value


@pytest.mark.parametrize('value', [F(-1), F(1, 3), F(7, 10)])
def test_decimal_refuses_non_dyadic_or_negative_source(value):
    with pytest.raises(ValueError): dense.decimal(value)


def test_serialized_source_roundtrips_and_never_replaces(tmp_path):
    path = tmp_path/'model.uai'
    dense.write_model(path, model())
    assert dense.read_model(path) == model()
    before = path.read_bytes()
    with pytest.raises(FileExistsError): dense.write_model(path, model())
    assert path.read_bytes() == before


def test_oracle_reads_scope_order_scalar_factors_and_evidence(tmp_path):
    path = tmp_path/'model.uai'; dense.write_model(path, model())
    result = dense.exact_truth(dense.read_model(path))
    assert result == dict(positive_mass=True, normalizer='7/8', enumerated_states=2,
        rows={'0:0': '3/7', '0:1': '4/7'})


def test_exact_oracle_zero_mass_and_enumeration_cap():
    zero = dict(cards=[2], factors=[dict(scope=(0,), values=[F(0), F(0)])], evidence={})
    assert dense.exact_truth(zero) == dict(positive_mass=False, normalizer='0', enumerated_states=2, rows={})
    large = dict(cards=[2]*11, factors=[], evidence={})
    with pytest.raises(ValueError, match='state cap'): dense.exact_truth(large)
    large['evidence'] = {0: 0}
    assert dense.exact_truth(large)['enumerated_states'] == 1024


@pytest.mark.parametrize('source,evidence', [
    ('MARKOV 1 2 -1', '0'), ('MARKOV 1 2 1 -1 1 1', '0'),
    ('MARKOV 1 2 1 1 0 1 1', '0'), ('MARKOV 1 2 1 1 0 2 1 -1', '0'),
    ('MARKOV 1 2 1 2 0 0 4 1 1 1 1', '0'), ('MARKOV 1 2 0 tail', '0'),
    ('MARKOV 1 2 0', '-1'), ('MARKOV 1 2 0', '2 0 0 0 1'),
    ('MARKOV 1 2 0', '1 0 2'), ('MARKOV 1 2 0', '0 tail'),
    ('MARKOV 1 2 1 1', '0'),
])
def test_independent_parser_rejects_malformed_sources(tmp_path, source, evidence):
    path = tmp_path/'model.uai'; path.write_text(source)
    Path(str(path)+'.evid').write_text(evidence)
    with pytest.raises(ValueError): dense.read_model(path)


def test_support_is_not_rank_and_tiny_positive_is_not_zero():
    def props(values):
        return dense.properties(dict(cards=[2, 2], factors=[dict(scope=(0, 1), values=list(map(F, values)))], evidence={}))
    assert props([2, 3, 4, 6])['rank_one_pair_factors'] == 1
    sparse = props([1, 0, 0, 2])
    assert sparse['source_zero_entries'] == 2 and sparse['rank_one_pair_factors'] == 0
    near = props([2, 3, 4, F(6)+F(1, 2**80)])
    assert near['source_zero_entries'] == 0 and near['rank_one_pair_factors'] == 0
    assert props([0, 0, 0, 0])['rank_one_pair_factors'] == 0
    assert props([F(1, 2**80), 1, 1, 1])['source_zero_entries'] == 0
    assert sparse['population_claim'] is False


def records():
    out = []
    for panel, count in dense.PANELS.items():
        for i in range(count):
            name = f'{panel}_{i}'; digest = dense.inherited.digest(name)
            selected = min((0, 2), key=lambda v: dense.inherited.digest(['dense13-query-v1', digest, v]))
            out.append(dict(name=name, panel=panel, model='/frozen/'+name+'.uai', evidence='/frozen/'+name+'.evid',
                model_relative='inputs/'+name+'.uai', evidence_relative='inputs/'+name+'.evid',
                model_sha256=digest, evidence_sha256='e'*64, cards=[2, 3, 2], evidence_assignments=[[1, 1]],
                selected_variable=selected, properties={}, truth=None, metadata={}))
    return out


def test_frozen_queries_exclude_evidence_and_preserve_full_variable_states():
    inputs = records(); tasks = dense.tasks_from_models(inputs)
    assert {k: len(v) for k, v in tasks.items()} == dict(all_marginal=24, query=24)
    for all_task, query in zip(tasks['all_marginal'], tasks['query']):
        assert all_task['queries'] is None
        assert set(map(tuple, query['queries'])) < set(map(tuple, all_task['requested_coordinates']))
        assert {a for v, a in query['queries']} == {0, 1}
        assert all(v != 1 for v, _ in all_task['requested_coordinates'])
        assert all_task['outer_seconds'] == query['outer_seconds'] == (20 if query['panel'] == 'generic' else 4)
    inputs[0]['selected_variable'] = 2-inputs[0]['selected_variable']
    with pytest.raises(ValueError, match='hash rule'): dense.tasks_from_models(inputs)


def test_288_inventory_pairs_match_seeds_reverse_order_and_count_every_arm():
    tasks = dense.tasks_from_models(records()); jobs = dense.build_jobs(tasks)
    assert len(jobs) == len({j['job'] for j in jobs}) == 288
    assert Counter(j['arm'] for j in jobs) == dict(HELD_AUTOMATIC=96, PGM_AUTOMATIC=96, LIBDAI_JT=48, LIBDAI_BP=48)
    assert Counter(j['cohort'] for j in jobs) == dict(all_marginal=144, query=144)
    assert {j['replicate'] for j in jobs if j['arm'] in dense.run12.COMPARATORS} == {1}
    pairs = defaultdict(list)
    for job in jobs: pairs[job['pair_id']].append(job)
    orders = defaultdict(dict)
    for pair in pairs.values():
        assert len({j['seed'] for j in pair}) == 1
        assert pair[1]['schedule_index'] == pair[0]['schedule_index']+1
        orders[pair[0]['cohort'], pair[0]['task']][pair[0]['replicate']] = [j['arm'] for j in pair[:2]]
    assert all(pair[1] == list(reversed(pair[2])) for pair in orders.values())
    changed = deepcopy(tasks)
    for values in changed.values():
        values.reverse()
        for task in values: task['prior_outcome'] = 'COMPLETE'
    assert dense.build_jobs(changed) == jobs


def test_freeze_authenticates_query_recipe_and_job_order(tmp_path):
    inputs = records(); tasks = dense.tasks_from_models(inputs)
    dense.atomic_json(tmp_path/'INPUTS.json', dict(schema='PGM_DENSE_INPUTS_13', models=inputs))
    dense.atomic_json(tmp_path/'JOBS.json', dict(schema='PGM_DENSE_JOBS_13', jobs=dense.build_jobs(tasks)))
    config = dict(schema='PGM_QUERY_PROPERTIES_DENSE_13', protocol=dense.protocol(), tasks_by_cohort=tasks,
        inputs_sha256=dense.sha(tmp_path/'INPUTS.json'), jobs_sha256=dense.sha(tmp_path/'JOBS.json'))
    assert len(dense.load_jobs(tmp_path, config)) == 288
    changed = deepcopy(config); changed['tasks_by_cohort']['query'][0]['queries'] = [[1, 0]]
    with pytest.raises(ValueError, match='questions differ'): dense.load_jobs(tmp_path, changed)
    payload = json.loads((tmp_path/'JOBS.json').read_text()); payload['jobs'].reverse()
    dense.atomic_json(tmp_path/'JOBS.json', payload); config['jobs_sha256'] = dense.sha(tmp_path/'JOBS.json')
    with pytest.raises(ValueError, match='frozen recipe'): dense.load_jobs(tmp_path, config)


def test_actual_input_bytes_are_checked_and_relocation_cannot_escape(tmp_path):
    path = tmp_path/'model.uai'; dense.write_model(path, model())
    task = dict(name='input', model=str(path), evidence=str(path)+'.evid', model_sha256=dense.sha(path),
        evidence_sha256=dense.sha(str(path)+'.evid'), model_relative='model.uai', evidence_relative='model.uai.evid')
    dense.inherited.verify_input(task)
    assert dense.relocated(dict(task, model='/old/model.uai'), tmp_path)['model'] == str(path)
    with pytest.raises(ValueError): dense.relocated(dict(task, model_relative='../outside'), tmp_path)
    path.write_text(path.read_text()+'\n')
    with pytest.raises((RuntimeError, ValueError)): dense.inherited.verify_input(task)


def test_charge_audit_checks_prospective_budget_not_only_final_charge():
    receipt = lambda job, wall, timeout: dict(job=job, wall_s=wall, timeout_s=timeout)
    assert dense.charge_audit([receipt('setup', 10, 600), receipt('cell', 2, 20)]) == (12, [])
    total, issues = dense.charge_audit([receipt('prior', 4980, 1), receipt('cell', 1, 20)])
    assert total == 4981 and issues == ['Prospective compute admission exceeded:cell']
    assert dense.charge_audit([receipt('bad', float('nan'), 20)])[1]
    assert dense.charge_audit([receipt('bad', 1, -1)])[1]


@pytest.mark.parametrize('changed', ['native', 'harness', 'runtime', 'source'])
def test_per_cell_identity_rejects_actual_execution_changes(tmp_path, monkeypatch, changed):
    for name in ('native', 'harness', 'runtime', 'qualification', 'compiler', 'note', 'source'):
        (tmp_path/name).write_text(name)
    digest = lambda name: dense.sha(tmp_path/name)
    monkeypatch.setattr(dense, 'HERE', tmp_path); monkeypatch.setattr(dense, 'REPO', tmp_path)
    monkeypatch.setattr(dense.common, 'clean_tree', lambda path: None)
    monkeypatch.setattr(dense, 'git', lambda *args: 'a'*40)
    monkeypatch.setattr(dense, 'source_manifest', lambda path: {'source': digest('source')})
    config = dict(roots={'held': dict(path=str(tmp_path), commit='a'*40, sources={'source': digest('source')},
        natives={str(tmp_path/'native'): digest('native')})}, harness_files={'harness': digest('harness')},
        normative_documents={'note': digest('note')}, runtime_python=str(tmp_path/'runtime'), python_sha256=digest('runtime'),
        libdai_binary=str(tmp_path/'runtime'), libdai_sha256=digest('runtime'),
        libdai_qualification_path=str(tmp_path/'qualification'), libdai_qualification_sha256=digest('qualification'),
        compilers={'CC': str(tmp_path/'compiler'), 'CXX': str(tmp_path/'compiler'),
            'CC_sha256': digest('compiler'), 'CXX_sha256': digest('compiler')})
    dense.verify_identity(config)
    (tmp_path/changed).write_text('changed bytes')
    with pytest.raises(RuntimeError, match='changed'): dense.verify_identity(config)
