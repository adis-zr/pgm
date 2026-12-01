"""Selected recovery keeps the global model and a simultaneous full-state family."""
from fractions import Fraction as F
from itertools import product
from types import SimpleNamespace

import numpy as np
import pytest

from pgm.algorithms.block import integrated as I
from pgm.algorithms.response import spectral_heatbath_run as R


def model(cards, factors, evidence=None):
    return dict(cards=cards, factors=[dict(scope=tuple(sc), values=list(map(F, values)))
                                    for sc, values in factors], evidence=evidence or {})


def enumerate_truth(m):
    weights = {}
    for state in product(*(range(k) for k in m['cards'])):
        if any(state[x] != value for x, value in m['evidence'].items()):
            continue
        weight = F(1)
        for factor in m['factors']:
            index = 0
            for x in factor['scope']:
                index = index * m['cards'][x] + state[x]
            weight *= factor['values'][index]
        weights[state] = weight
    z = sum(weights.values(), F(0))
    return z, ({(x, a): sum(w for state, w in weights.items() if state[x] == a) / z
                for x, k in enumerate(m['cards']) for a in range(k)} if z else {})


def solve(m, queries=None, **kwargs):
    options = dict(model=m, binding={'test': 'query_recovery'}, budget=10,
                   support_closure=False, evidence_expansion=False,
                   layered_contraction=False, ancestral_response=False,
                   table_cap=4, enum_cap=256, crosscheck=False,
                   requested_queries=queries)
    options.update(kwargs)
    return I.solve('<query-control>', **options)


def assert_truth(result, truth, variables):
    rows = {(row['var'], row['state']): row for row in result['answers']}
    assert result['positive_mass_witness'] is True, result
    for x in variables:
        for coordinate, value in truth.items():
            if coordinate[0] != x:
                continue
            row = rows[coordinate]
            assert row['guarantee'] != 'NOT_PUBLISHED', result
            assert F(row['lo']) <= value <= F(row['hi'])
            assert max(F(row['point']) - F(row['lo']), F(row['hi']) - F(row['point'])) <= F(1, 200)


def test_exact_block_recovers_only_requested_variable_and_keeps_mass(monkeypatch):
    m = model([2] * 4, [((0, 1), [1, 2, 3, 5]), ((1, 2), [2, 3, 5, 7]),
                        ((2, 3), [3, 5, 7, 11])])
    z, truth = enumerate_truth(m)
    recovered = []
    original = I.BR.recover_query_table

    def record(block, x, *args, **kwargs):
        recovered.append(x)
        return original(block, x, *args, **kwargs)

    monkeypatch.setattr(I.BR, 'recover_query_table', record)
    actual = solve(m, [(2, 1)])
    assert recovered == [2]
    assert F(actual['Z']) == z
    assert actual['K'] == 8  # full worker inventory, with missing rows explicit
    assert_truth(actual, truth, {2})
    assert actual['mechanism']['query_scope']['recovery_coordinates'] == 2


def test_explicit_all_queries_retains_legacy_answer_path():
    m = model([2, 2, 2], [((0, 1), [1, 2, 3, 4]), ((1, 2), [2, 3, 4, 5])])
    full = [(x, a) for x in range(3) for a in range(2)]
    before, after = solve(m), solve(m, full)
    for key in ('answers', 'Z', 'outcome', 'positive_mass_witness', 'K'):
        assert before[key] == after[key]
    assert 'query_scope' not in after['mechanism']


def test_alias_query_maps_to_representative_without_dropping_denominator():
    m = model([2, 2, 2], [((0, 1), [1, 0, 0, 1]), ((0,), [2, 5]),
                          ((1, 2), [1, 3, 2, 4])])
    z, truth = enumerate_truth(m)
    actual = solve(m, [(1, 1)], support_closure=True)
    assert actual['mechanism']['support_closure']['status'] == 'APPLIED'
    assert len(actual['mechanism']['query_scope']['effective_variables']) == 1
    assert F(actual['Z']) == z
    assert_truth(actual, truth, {1})


def test_observed_variables_are_not_new_response_events():
    m = model([2, 2, 2], [((0, 1), [1, 2, 3, 4]), ((1, 2), [2, 3, 4, 5])], {0: 1})
    _, truth = enumerate_truth(m)
    actual = solve(m, [(0, 1), (2, 0)])
    assert actual['K'] == 4
    assert actual['mechanism']['query_scope']['original_variables'] == [2]
    assert_truth(actual, truth, {2})


@pytest.mark.parametrize('queries', [[(0, 0)], []])
def test_disconnected_zero_mass_never_publishes_selected_or_fixed_rows(queries):
    m = model([2, 2], [((1,), [0, 0])])
    assert enumerate_truth(m)[0] == 0
    actual = solve(m, queries)
    assert not actual['positive_mass_witness']
    assert all(row['guarantee'] == 'NOT_PUBLISHED' for row in actual['answers'])


def test_shared_recovery_propagates_through_unrequested_variable():
    cards = [2, 2, 2]
    arrays = [np.array([[1., 2.], [3., 5.]]), np.array([[2., 3.], [5., 7.]])]
    factors = [I.FT((0, 1), arrays[0], 0, F(0)), I.FT((1, 2), arrays[1], 0, F(0))]
    block = SimpleNamespace(scope=(2,))
    full = I.SharedBlock(block, factors, [0, 1], cards, {2: 0})
    subset = I.SharedBlock(block, factors, [0, 1], cards, {2: 0}, target_variables={0})
    states = np.array([[0], [1]], dtype=np.int64)
    actual, root, exponent = subset.responses(states)
    baseline = full.responses(states)[0]
    assert subset.cols == [(0, 0), (0, 1)]
    np.testing.assert_array_equal(actual, baseline[:, :2])
    assert subset.bytes_per_sample < full.bytes_per_sample
    for boundary in range(2):
        numerator = [sum(F(int(arrays[0][a, b])) * F(int(arrays[1][b, boundary])) for b in range(2)) for a in range(2)]
        for a in range(2):
            assert abs(F(float(actual[boundary, a])) - numerator[a] / sum(numerator)) <= subset.rho_f


def test_exact_backward_recovery_keeps_unrequested_message_derivatives():
    cards = [2, 2, 2]
    arrays = [np.array([[1., 2.], [3., 5.]]), np.array([[2., 3.], [5., 7.]])]
    factors = [I.FT((0, 1), arrays[0], 0, F(0)), I.FT((1, 2), arrays[1], 0, F(0))]
    boundary = I.FT((2,), np.array([2., 3.]), 0, F(0))
    selected = I.block_numerators_exact(factors, [0, 1], boundary, cards, float('inf'), {0})
    full = I.block_numerators_exact(factors, [0, 1], boundary, cards, float('inf'))
    assert set(selected) == {0}
    np.testing.assert_array_equal(selected[0].M, full[0].M)
    assert selected[0].e == full[0].e and selected[0].rho == full[0].rho
    for a in range(2):
        truth = sum(F(int(arrays[0][a, b])) * F(int(arrays[1][b, c])) * (c + 2)
                    for b, c in product(range(2), repeat=2))
        estimate = F(float(selected[0].M[a])) * F(2) ** selected[0].e
        assert estimate * (1 - selected[0].rho) <= truth <= estimate * (1 + selected[0].rho)


@pytest.mark.parametrize('anytime_return', [False, True])
def test_pac_family_is_frozen_to_selected_full_states(monkeypatch, anytime_return):
    m = model([2] * 3, [((0, 1), [10, 11, 11, 10]), ((1, 2), [10, 11, 11, 10]),
                        ((0, 2), [10, 11, 11, 10])])
    _, truth = enumerate_truth(m)
    allocations = []
    original = I.Certificate

    def certificate(k, alpha, *args):
        allocations.append((k, alpha))
        return original(k, alpha, *args)

    monkeypatch.setattr(I, 'Certificate', certificate)
    return_options = {'return_deadline': I.tnow() + 10} if anytime_return else {}
    result = solve(m, [(1, 0)], route='pac', enum_cap=0, force_approx=True,
                   table_cap=1, mb_cap=4, eps=F(1, 4), delta=F(1, 100), batch=128, check_s=0,
                   **return_options)
    assert allocations == [(2, float(F(1, 100)) / 2)], result
    assert result['positive_mass_witness']
    assert result['mechanism']['Kq'] == 2
    published = {(r['var'], r['state']): r for r in result['answers'] if r['guarantee'] != 'NOT_PUBLISHED'}
    assert set(published) == {(1, 0), (1, 1)}
    for coordinate, row in published.items():
        assert F(row['lo']) <= truth[coordinate] <= F(row['hi'])
        assert max(F(row['point']) - F(row['lo']), F(row['hi']) - F(row['point'])) <= F(1, 4)
    scope = result['mechanism']['query_scope']
    if anytime_return:
        # The same-prefix final check is reused, retaining its current inversions.
        assert scope['candidate_worst_radius_before_publication'] <= .25
        assert scope['candidate_current_radius_coordinates'] == 2
        assert scope['candidate_radius_unavailable_reason'] is None
    else:
        # The legacy final check still occurs, but both accepted rows are retired.
        # Their frozen valid intervals above are not fresh diagnostic inversions.
        assert scope['candidate_worst_radius_before_publication'] is None
        assert scope['candidate_current_radius_coordinates'] == 0
        assert scope['candidate_radius_unavailable_reason']


def test_pac_aliases_share_one_effective_simultaneous_family(monkeypatch):
    m = model([2] * 4, [((0, 1), [1, 0, 0, 1]), ((0, 2), [10, 11, 11, 10]),
                        ((2, 3), [10, 11, 11, 10]), ((0, 3), [10, 11, 11, 10])])
    _, truth = enumerate_truth(m)
    allocations = []
    original = I.Certificate

    def certificate(k, alpha, *args):
        allocations.append((k, alpha))
        return original(k, alpha, *args)

    monkeypatch.setattr(I, 'Certificate', certificate)
    result = solve(m, [(0, 0), (1, 1)], route='pac', support_closure=True,
                   enum_cap=0, force_approx=True, table_cap=1, mb_cap=4,
                   eps=F(1, 4), delta=F(1, 100), batch=128, check_s=0)
    assert allocations == [(2, float(F(1, 100)) / 2)], result
    scope = result['mechanism']['query_scope']
    assert scope['original_variables'] == [0, 1]
    assert len(scope['effective_variables']) == 1
    assert scope['certificate_coordinates'] == 2
    assert result['positive_mass_witness']
    rows = {(r['var'], r['state']): r for r in result['answers'] if r['guarantee'] != 'NOT_PUBLISHED'}
    assert set(rows) == {(0, 0), (0, 1), (1, 0), (1, 1)}
    for coordinate, row in rows.items():
        assert F(row['lo']) <= truth[coordinate] <= F(row['hi'])
        assert row['lo'] == rows[(1 - coordinate[0], coordinate[1])]['lo']
        assert row['hi'] == rows[(1 - coordinate[0], coordinate[1])]['hi']


def test_response_observer_selection_preserves_global_gap_and_raw_risk(monkeypatch):
    # Stop after real canonicalization, spectral proof and positive-mass setup;
    # capture the native boundary before sampling. No mocked numerical proof.
    m = model([2, 2, 2], [((0, 1), [10, 11, 11, 10]), ((1, 2), [10, 11, 11, 10])])
    captured = {}

    def capture(hbm, x0, seed, clock, budget=None, observer=None):
        captured.update(n=hbm.n, observer=observer)
        raise R.CE.Refused('CONTROL_STOP', 'observer configuration captured before sampling')

    monkeypatch.setattr(R.HN, 'NativeChain', capture)
    result = R.solve_response(m, {'test': 'selected_response'}, 10, 9, 1, F(1, 200), F(1, 10**6),
                              requested_queries=[(2, 1)])
    assert result['positive_mass_witness']
    assert captured['n'] == 3
    assert captured['observer']['sites'] == [2]
    assert len(captured['observer']['centers']) == 1
    response = result['mechanism']['response']
    assert response['n_active'] == 3 and response['n_q'] == 1 and response['Q'] == 2
    assert result['mechanism']['query_scope']['raw_certificate_coordinates'] == 6
    assert F(response['risks']['declared_total']) <= F(1, 10**6)
    g = F(result['mechanism']['witness']['g_exact'])
    assert F(response['eta']) == R.RC.eta_lower(g, 3)


def test_native_response_observes_nonconsecutive_mixed_cardinality_sites():
    m = model([2, 2, 3, 2], [((0, 1), [10, 11, 11, 10]),
                             ((1, 2), [10, 11, 10, 11, 10, 11]),
                             ((2, 3), [10, 11, 11, 10, 10, 11])])
    _, truth = enumerate_truth(m)
    result = R.solve_response(m, {'test': 'native_selected_response'}, 5, 4.5, 7,
                              F(1, 10), F(1, 10**6), requested_queries=[(0, 1), (2, 2)])
    assert result['positive_mass_witness'], result
    mechanism = result['mechanism']
    assert mechanism['chain'] == 'native', result
    response = mechanism['response']
    assert response.get('executed'), result
    assert response['n_active'] == 4 and response['n_q'] == 2 and response['Q'] == 5
    snapshots = {row['site']: row for row in response['snapshots']}
    assert set(snapshots) == {0, 2}
    assert snapshots[0]['center'] == R.HN.center_for(2)
    assert snapshots[2]['center'] == R.HN.center_for(3)
    assert all(row['j'] is not None for row in snapshots.values())
    assert {row['var'] for row in response['per_coordinate']} == {0, 2}
    assert response['variables_with_response'] == 2
    assert mechanism['sampling_stop'] == 'selected full-state variables certified at a declared raw checkpoint'
    rows = {(r['var'], r['state']): r for r in result['answers']}
    for coordinate, value in truth.items():
        if coordinate[0] in {0, 2}:
            row = rows[coordinate]
            assert row['guarantee'] != 'NOT_PUBLISHED', result
            assert F(row['lo']) <= value <= F(row['hi'])
            assert max(F(row['point']) - F(row['lo']), F(row['hi']) - F(row['point'])) <= F(1, 10)


@pytest.mark.parametrize('queries', [[], [(2, 1)]])
def test_response_fixed_only_or_empty_query_still_proves_global_positive_mass(queries):
    m = model([2, 2, 2], [((0, 1), [10, 11, 11, 10]), ((2,), [2, 3])])
    result = R.solve_response(m, {'test': 'fixed_selected_response'}, 5, 4.5, 7,
                              F(1, 200), F(1, 10**6), requested_queries=queries)
    assert result['positive_mass_witness'], result
    assert result['mechanism']['query_scope']['observer_sites'] == []
    assert 'chain' not in result['mechanism']
    rows = {(r['var'], r['state']): r for r in result['answers']}
    assert F(rows[2, 1]['point']) == F(3, 5)
    assert all(rows[x, a]['guarantee'] == 'NOT_PUBLISHED' for x in (0, 1) for a in (0, 1))

