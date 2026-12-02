"""Historical inversion-only controls with dynamic moment retirement disabled."""
from copy import deepcopy
from fractions import Fraction as F
from itertools import product
import json

import numpy as np
import pytest

from pgm.algorithms.block import integrated as I
from pgm.algorithms.block import sampler_native as N
from pgm.validation.publication import normalize_result


def _state(cert):
    return {key: value.copy() if isinstance(value, np.ndarray) else deepcopy(value)
            for key, value in vars(cert).items()}


def _same_state(left, right):
    assert left.keys() == right.keys()
    for key in left:
        if isinstance(left[key], np.ndarray):
            np.testing.assert_array_equal(left[key], right[key], err_msg=key)
        else:
            assert left[key] == right[key], key


def _batch():
    X = np.array([.1, .4, 0., 1., .6, .3, 0., .8])
    f = np.array([[0., 1., .2, .8], [1., 0., .3, .7], [.2, .8, 1., 0.],
                  [.6, .4, 0., 1.], [.3, .7, .2, .8], [1., 0., .7, .3],
                  [.5, .5, .5, .5], [.1, .9, .9, .1]])
    return X, f


@pytest.mark.parametrize('schedule', ['baseline', 'targeted'])
def test_selected_inversions_are_identical_and_leave_all_state_untouched(monkeypatch, schedule):
    cert = I.Certificate(4, 1e-6 / 4, 1e-12, .005, schedule)
    X, f = _batch()
    invert = N.certificate_sets
    calls = []

    def counted(*args):
        result = invert(*args)
        active = [j for j in range(len(args[-1])) if not args[-1][j] and args[0][1][j] > 0]
        assert result[2] == 2 * len(active)
        calls.extend(j for j in active for _ in range(2))
        return result

    monkeypatch.setattr(N, 'certificate_sets', counted)
    for prefix in range(1, 4):
        cert.update_batch(X, f)
        before = _state(cert)
        calls.clear()
        full = cert.sets()
        full_calls = list(calls)
        assert len(full_calls) == 8
        calls.clear()
        selected = cert.sets(omit={0, 2})
        assert calls == full_calls[2:4] + full_calls[6:8]
        for actual, expected in zip(selected, full):
            np.testing.assert_array_equal(actual[[1, 3]], expected[[1, 3]])
            assert np.isnan(actual[[0, 2]]).all()
            assert actual.shape == (4,)
        _same_state(_state(cert), before)
        assert cert.t == prefix * len(X)
        assert cert.alpha == 1e-6 / 4
        # No omitted history is frozen: every original response still updates.
        np.testing.assert_array_equal(cert.SA, before['SA'])
        calls.clear()
        none_retired = cert.sets(omit={})
        assert calls == full_calls
        for actual, expected in zip(none_retired, full):
            np.testing.assert_array_equal(actual, expected)


def test_all_retired_skips_every_inversion_without_changing_default(monkeypatch):
    cert = I.Certificate(4, 1e-6 / 4, 1e-12, .005, 'targeted')
    cert.update_batch(*_batch())
    expected = cert.sets()
    before = _state(cert)
    with monkeypatch.context() as patch:
        invert = N.certificate_sets
        def checked(*args):
            result = invert(*args)
            assert result[2] == 0, 'retired coordinate reached quadratic inversion'
            return result
        patch.setattr(N, 'certificate_sets', checked)
        lo, hi = cert.sets(omit=dict.fromkeys(range(4)))
    assert np.isnan(lo).all() and np.isnan(hi).all()
    _same_state(_state(cert), before)
    for actual, reference in zip(cert.sets(), expected):
        np.testing.assert_array_equal(actual, reference)


@pytest.mark.parametrize('omit', [{-1}, {4}, {True}, {1.0}, [1], '1'])
def test_omission_requires_original_integer_coordinate_indices(omit):
    cert = I.Certificate(4, 1e-6 / 4, 1e-12, .005, 'targeted')
    before = _state(cert)
    with pytest.raises(ValueError, match='original indices'):
        cert.sets(omit=omit)
    _same_state(_state(cert), before)


def _stream_model():
    # Triangle 0,1,2 remains a separator at table_cap=2. Leaf 3 contracts
    # into a real recovery block and is fixed to state 0; variable 1 is uniform.
    return dict(cards=[2] * 4, evidence={}, factors=[
        dict(scope=scope, values=list(map(F, values)))
        for scope, values in [((0, 1), [1, 1, 1, 1]),
                              ((1, 2), [1, 1, 1, 1]),
                              ((0, 2), [1, 1, 1, 1]),
                              ((0, 3), [1, 0, 1, 0])]])


def _truth(model):
    mass = F(0)
    nums = {(v, a): F(0) for v in range(4) for a in range(2)}
    for state in product(range(2), repeat=4):
        weight = F(1)
        for factor in model['factors']:
            x, y = factor['scope']
            weight *= factor['values'][2 * state[x] + state[y]]
        mass += weight
        for v, a in enumerate(state): nums[v, a] += weight
    return {query: value / mass for query, value in nums.items()}


def _run_stream(monkeypatch, representation, *, full_reference=False, epsilon=F(1, 25)):
    clock = {'now': 100.}
    samples = []; batches = []; checks = []; shared_calls = []
    original_sample = I.MBFloat.sample_batch
    original_update = I.Certificate.update_batch
    original_sets = I.Certificate.sets
    original_invert = N.certificate_sets
    original_shared = I.evaluate_shared
    exclusions = []

    def sample(self, *args, **kwargs):
        result = original_sample(self, *args, **kwargs)
        samples.append(tuple(part.copy() for part in result))
        if len(samples) == 3:
            clock['now'] = 100.51
            raise I.Deadline('controlled incomplete batch after two checked prefixes')
        clock['now'] += .1
        return result

    def update(self, X, f):
        result = original_update(self, X, f)
        batches.append(dict(X=X.copy(), f=f.copy(), state=_state(self)))
        return result

    def inverted(*args):
        result = original_invert(*args)
        active = [j for j in range(len(args[-1])) if not args[-1][j] and args[0][1][j] > 0]
        assert result[2] == 2 * len(active)
        exclusions.extend(j for j in active for _ in range(2))
        return result

    def sets(self, *, omit=None):
        start = len(exclusions)
        actual = original_sets(self, omit=None if full_reference else omit)
        checks.append(dict(draws=self.t, omit=tuple(sorted(omit or ())),
            lo=actual[0].copy(), hi=actual[1].copy(),
            exclusions=list(exclusions[start:]), state=_state(self)))
        return actual

    def shared(*args, **kwargs):
        shared_calls.append(True)
        return original_shared(*args, **kwargs)

    with monkeypatch.context() as patch:
        # Keep the original round13 full-response/full-statistics reference
        # contract explicit. Round14 has separate stopped-prefix/live controls.
        patch.setattr(I.Certificate, 'enable_retirement', lambda self, byte_cap: False)
        patch.setattr(I, 'tnow', lambda: clock['now'])
        patch.setattr(I.BR, 'tnow', lambda: clock['now'])
        patch.setattr(I.MBFloat, 'sample_batch', sample)
        patch.setattr(I.Certificate, 'update_batch', update)
        patch.setattr(I.Certificate, 'sets', sets)
        patch.setattr(N, 'certificate_sets', inverted)
        patch.setattr(I, 'evaluate_shared', shared)
        patch.setattr(I, 'RESPONSE_CACHE_BUDGET', 0)
        if representation == 'shared': patch.setattr(I, 'recover_query_table_float', lambda *a, **k: None)
        result = I.solve('<retirement-stream>', budget=1., model=_stream_model(),
            binding={'test': 'retirement13'}, seed=1, table_cap=2, enum_cap=0,
            mb_cap=4, route='pac', batch=2048, check_s=.01, schedule='targeted',
            eps=epsilon, support_closure=False, evidence_expansion=False,
            layered_contraction=False, ancestral_response=False, crosscheck=False,
            requested_queries=[(1, 0), (3, 0)],
            compute_deadline=100.5, return_deadline=101.)
    return result, samples, batches, checks, shared_calls


@pytest.mark.parametrize('representation', ['dense', 'shared'])
@pytest.mark.parametrize('epsilon,retirement', [(F(1, 25), True), (F(1, 10**7), False)])
def test_integrated_partial_stream_keeps_responses_updates_rng_and_frozen_answers(
        monkeypatch, representation, epsilon, retirement):
    baseline = _run_stream(monkeypatch, representation, full_reference=True, epsilon=epsilon)
    candidate = _run_stream(monkeypatch, representation, epsilon=epsilon)
    expected, old_samples, old_batches, old_checks, old_shared = baseline
    actual, samples, batches, checks, shared_calls = candidate
    assert len(samples) == len(old_samples) == 3
    assert len(batches) == len(old_batches) == len(checks) == len(old_checks) == 2
    assert [check['draws'] for check in checks] == [2048, 4096]
    assert checks[0]['omit'] == ()
    assert bool(checks[1]['omit']) is retirement
    assert shared_calls == old_shared == ([True, True] if representation == 'shared' else [])
    assert actual['mechanism']['response_representation'] == representation
    assert actual['mechanism'][representation + '_blocks'] == 1
    for sample, reference in zip(samples, old_samples):
        for part, original in zip(sample, reference):
            np.testing.assert_array_equal(part, original)
    for batch, reference in zip(batches, old_batches):
        np.testing.assert_array_equal(batch['X'], reference['X'])
        np.testing.assert_array_equal(batch['f'], reference['f'])
        _same_state(batch['state'], reference['state'])
        assert batch['state']['K'] == 4
        assert batch['state']['alpha'] == float(F(1, 10**6)) / 4
    for check, reference in zip(checks, old_checks):
        active = [j for j in range(4) if j not in check['omit']]
        _same_state(check['state'], reference['state'])
        for key in ('lo', 'hi'):
            np.testing.assert_array_equal(check[key][active], reference[key][active])
            assert np.isnan(check[key][list(check['omit'])]).all()
        assert check['exclusions'] == [call for j in active for call in reference['exclusions'][2*j:2*j+2]]
    counts = actual['mechanism']['certificate_coordinate_inversions']
    skipped = sum(len(check['omit']) for check in checks)
    assert counts == dict(evaluated=8-skipped, skipped_already_published=skipped)
    assert (skipped > 0) is retirement
    assert actual['answers'] == expected['answers']
    assert actual['positive_mass_witness'] is True
    assert actual['mechanism']['abandoned_batches'] == 1
    for key in ('draws', 'sum_X', 'sum_X2', 'max_X', 'zero_draws', 'eps_num',
                'Z_over_Ucap_EB_interval', 'lam_last_median', 'shared_rows'):
        assert actual['mechanism'][key] == expected['mechanism'][key]
    first = checks[0]
    columns = [(1, 0), (1, 1), (3, 0), (3, 1)]
    initially_sealed = {columns[j]: (F(float(first['lo'][j])), F(float(first['hi'][j])))
        for j in range(4) if I.valid_publication(F(float(first['lo'][j])), F(float(first['hi'][j])), epsilon)}
    rows = {(row['var'], row['state']): row for row in actual['answers']}
    truth = _truth(_stream_model())
    for query, interval in initially_sealed.items():
        assert (F(rows[query]['lo']), F(rows[query]['hi'])) == interval
        assert interval[0] <= truth[query] <= interval[1]
    scope = actual['mechanism']['query_scope']
    if retirement:
        assert 0 < len(initially_sealed) < 4
        assert scope['candidate_worst_radius_before_publication'] is None
        assert scope['candidate_current_radius_coordinates'] == 4-len(checks[-1]['omit'])
        assert scope['candidate_radius_unavailable_reason']
    else:
        assert initially_sealed == {}
        assert scope['candidate_worst_radius_before_publication'] == expected['mechanism']['query_scope']['candidate_worst_radius_before_publication']
        assert scope['candidate_radius_unavailable_reason'] is None
    inventory = [(v, a) for v in range(4) for a in range(2)]
    normalized = normalize_result(actual, inventory, actual['binding'], epsilon)
    assert normalized['published'] == actual['published']
    # Omitted NaNs remain internal sentinels, never JSON probability/diagnostic data.
    json.dumps(actual, default=str, allow_nan=False)
    json.dumps(normalized, default=str, allow_nan=False)
