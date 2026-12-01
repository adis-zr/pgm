"""Pure report-summary controls; no solver, worker or native execution."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'benchmarks/external'))
import query_adaptive14 as h
import query_adaptive14_analysis as analysis

PGM = h.PGM_ARMS
COMPARATORS = h.COMPARATORS


def _summary_fixture(panel):
    task = dict(name='model_0', model='/nonexistent/m.uai', evidence='/nonexistent/m.uai.evid',
        model_sha256='a'*64, evidence_sha256='b'*64, query_sha256='c'*64, queries=None,
        requested_coordinates=[[0, 0], [0, 1], [1, 0], [1, 1]], requested_variables=[0, 1],
        profile='all20', outer_seconds=20, epsilon='1/200', delta='1/1000000', mode='auto')
    jobs = h.build_jobs(dict(all_marginal=[task], query=[]), panel)
    rows = [dict(job, complete_within_contract=True, converged_within_contract=True,
        wall_s=1.0, receipt_outcome='COMPLETED', published=4, K=4) for job in jobs]
    metrics = {job['job']: dict(coordinate_coverage=1.0, complete_variable_coverage=1.0,
        published_coordinates=['0:0', '0:1', '1:0', '1:1'], complete_variables=[0, 1],
        requested_coordinates=4, requested_variables=2) for job in jobs if job['arm'] in PGM}
    pairs = {'candidate_vs_round13': [dict(task='model_0', replicate=rep,
        differences={'completion': 0}, coordinate_gains=[], coordinate_losses=[],
        variable_gains=[], variable_losses=[]) for rep in h.protocol(panel)['replicates']]}
    return jobs, rows, metrics, pairs


def test_summary_requires_all_three_planned_diagnosis_repeats():
    jobs, rows, metrics, pairs = _summary_fixture('stage_a')
    rows = [row for row in rows if not (row['arm'] == 'PGM_AUTOMATIC' and row['replicate'] == 3)]
    pairs['candidate_vs_round13'].pop()
    result = analysis._summary(rows, jobs, pairs, h.protocol('stage_a'), metrics)
    candidate = result['arms']['PGM_AUTOMATIC']
    assert candidate['complete'] == 2 and candidate['planned_cells'] == 3
    assert candidate['complete_every_repeat'] == 0 and candidate['complete_every_repeat_tasks'] == []
    assert result['arms']['ROUND13_AUTOMATIC']['complete_every_repeat'] == 1
    task = candidate['task_repeats'][0]
    assert task['required_replicates'] == [1, 2, 3]
    assert task['repeats'][2]['recorded'] is False and task['repeats'][2]['complete'] is None
    assert result['comparisons']['candidate_vs_round13']['missing_pairs'] == 1


def test_summary_keeps_comparator_points_separate_from_certified_publications():
    jobs, rows, metrics, pairs = _summary_fixture('dense')
    result = analysis._summary(rows, jobs, pairs, h.protocol('dense'), metrics)
    for arm in COMPARATORS:
        value = result['arms'][arm]
        assert value['published'] is None and value['point_coordinates'] == 4
        assert value['task_repeats'][0]['required_replicates'] == [1]
        repeat = value['task_repeats'][0]['repeats'][0]
        assert repeat['point_output_only'] is True and repeat['point_coverage'] == 1.0
        assert repeat['coverage'] is None
    candidate = result['arms']['PGM_AUTOMATIC']
    assert candidate['published'] == 8 and candidate['point_coordinates'] == 0
    assert candidate['complete_every_repeat_tasks'] == [dict(cohort='all_marginal', task='model_0')]


def test_summary_records_partial_repeat_without_calling_it_all_repeat_completion():
    jobs, rows, metrics, pairs = _summary_fixture('dense')
    row = next(row for row in rows if row['arm'] == 'PGM_AUTOMATIC' and row['replicate'] == 2)
    row.update(complete_within_contract=False, converged_within_contract=False, published=1)
    metrics[row['job']].update(coordinate_coverage=0.25, complete_variable_coverage=0.0,
        published_coordinates=['0:0'], complete_variables=[])
    pair = pairs['candidate_vs_round13'][1]
    pair.update(differences={'completion': -1}, coordinate_losses=['0:1', '1:0', '1:1'], variable_losses=[0, 1])
    result = analysis._summary(rows, jobs, pairs, h.protocol('dense'), metrics)
    candidate = result['arms']['PGM_AUTOMATIC']
    assert candidate['complete_every_repeat'] == 0 and candidate['missing_cells'] == 0
    assert candidate['by_replicate']['2']['complete'] == 0
    assert candidate['task_repeats'][0]['repeats'][1]['coverage']['published_coordinates'] == ['0:0']
    comparison = result['comparisons']['candidate_vs_round13']
    assert comparison['missing_pairs'] == 0 and len(comparison['completion_losses']) == 1
    assert comparison['coordinate_losses'] == 3 and comparison['variable_losses'] == 2
    costs = {value['reference']: value for value in result['costs']}
    assert costs['ROUND13_AUTOMATIC']['mutual_completions'] == 1
