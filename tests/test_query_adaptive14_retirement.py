"""Live arithmetic and full-model invariants under checked-prefix retirement."""
from copy import deepcopy
from fractions import Fraction as F
from itertools import product
import json

import numpy as np
import pytest

from pgm.algorithms.block import integrated as I
from pgm.validation.publication import normalize_result


MOMENTS = ('SA', 'SXXf', 'SXXff', 'A', 'B', 'Lam', 'Psi', 'P', 'Q', 'Qabs', 'R')
GLOBALS = ('t', 'SB', 'SXX', 'K', 'alpha', 'log_term', 'eps_num', 'eps', 'schedule', 'lam_max')


def _state(cert):
    return {key: value.copy() if isinstance(value, np.ndarray) else deepcopy(value)
            for key, value in vars(cert).items()}


def _bits(actual, expected):
    """Include signed zero and every binary64 bit, not just numerical equality."""
    a = np.asarray(actual, dtype=np.float64)
    b = np.asarray(expected, dtype=np.float64)
    assert a.shape == b.shape
    np.testing.assert_array_equal(a.view(np.uint64), b.view(np.uint64))


def _legacy_update(cert, X, f):
    # Independent pre-retirement update, including the duplicate reductions.
    # This oracle does not call the new update or its reduction/masking helpers.
    B = X.shape[0]; lam = cert.lam(); psi = (-np.log1p(-lam) - lam) / 4.0; t1 = cert.t + 1
    Xf = X[:, None] * f; a = Xf - (cert.SA / t1)[None, :]; b = (X - cert.SB / t1)[:, None]
    cert.A += lam * Xf.sum(axis=0); cert.B += lam * X.sum(); cert.Lam += B * lam; cert.Psi += B * psi
    cert.P += psi * (a * a).sum(axis=0); ab = a * b
    cert.Q += psi * ab.sum(axis=0); cert.Qabs += psi * np.abs(ab).sum(axis=0); cert.R += psi * (b * b).sum(axis=0)
    cert.SA += Xf.sum(axis=0); cert.SB += X.sum(); cert.SXX += (X * X).sum()
    cert.SXXf += (X[:, None] * Xf).sum(axis=0); cert.SXXff += (Xf * Xf).sum(axis=0); cert.t += B


def _same_globals(actual, reference):
    for name in GLOBALS:
        a, b = actual[name], reference[name]
        if isinstance(a, float): _bits(a, b)
        else: assert a == b, name


@pytest.mark.parametrize('schedule', ['baseline', 'targeted'])
@pytest.mark.parametrize('K,B', [(1, 1), (2, 7), (3, 33), (7, 257), (17, 1025)])
@pytest.mark.parametrize('kernel', ['masked', 'vectorized'])
def test_live_bits_and_stopped_prefixes_match_original_full_width_arithmetic(schedule, K, B, kernel):
    current = I.Certificate(K, 1e-6 / K, 1e-12, .04, schedule, retirement_kernel=kernel)
    reference = I.Certificate(K, 1e-6 / K, 1e-12, .04, schedule)
    assert current.enable_retirement(current.retirement_bytes(K))
    rng = np.random.Generator(np.random.PCG64(48 + K))
    stopped = {}
    work = skipped = reductions = matrix = matrix_skipped = 0
    for prefix in range(4):
        X = rng.random(B); X[::5] = 0.; X[1::7] = 2.**-900; X[2::11] = 1.
        f = rng.random((B, K)); f[::3] = 0.; f[1::7] = 1.
        before = K-current.retired_count
        current.update_batch(X, f); _legacy_update(reference, X, f)
        work += B*before; skipped += B*(K-before)
        reductions += 6*B*K if before else 0
        evaluated = before if kernel == 'masked' else (K if before else 0)
        matrix += 7*B*evaluated; matrix_skipped += 7*B*(K-evaluated)
        _same_globals(_state(current), _state(reference))
        for name in MOMENTS:
            _bits(getattr(current, name)[current._live], getattr(reference, name)[current._live])
            for j, frozen in stopped.items(): _bits(getattr(current, name)[j], frozen[name])
        for actual, expected in zip(current.sets(), reference.sets()):
            _bits(actual[current._live], expected[current._live])
            assert np.isnan(actual[~current._live]).all()
        if prefix in (0, 2):
            for j in range(prefix // 2, K, 2):
                if not current._live[j]: continue
                stopped[j] = {name: getattr(current, name)[j].copy() for name in MOMENTS}
                assert current.retire(j)
                assert not current.retire(j)
                assert current.retired_at[j] == (prefix+1)*B
        var, mu = current.variance(); lam = current.lam()
        rv, rm = reference.variance()
        for actual, expected in ((var, rv), (mu, rm), (lam, reference.lam())):
            _bits(actual[current._live], expected[current._live])
            assert np.isnan(actual[~current._live]).all()
    assert current.coordinate_updates == work
    assert current.coordinate_updates_skipped == skipped
    assert current.full_width_reduction_entries == reductions
    assert current.matrix_elementwise_entries == matrix
    assert current.matrix_elementwise_entries_skipped == matrix_skipped
    assert current.first_retirement_draws == B
    assert current.last_retirement_draws == (3*B if K > 1 else B)


@pytest.mark.parametrize('schedule', ['baseline', 'targeted'])
def test_unretired_default_contract_and_cached_common_sums_match_legacy(schedule):
    current = I.Certificate(7, 1e-6/7, 1e-12, .04, schedule)
    reference = I.Certificate(7, 1e-6/7, 1e-12, .04, schedule)
    rng = np.random.Generator(np.random.PCG64(86))
    for _ in range(3):
        X, f = rng.random(37), rng.random((37, 7))
        current.update_batch(X, f); _legacy_update(reference, X, f)
        _same_globals(_state(current), _state(reference))
        for name in MOMENTS: _bits(getattr(current, name), getattr(reference, name))
        for a, b in zip(current.sets(), reference.sets()): _bits(a, b)
    assert current._live is None
    assert current.retired_count == current.coordinate_updates_skipped == 0


@pytest.mark.parametrize('kernel', ['masked', 'vectorized'])
def test_all_stopped_skips_coordinate_math_but_continues_exact_global_updates(monkeypatch, kernel):
    cert = I.Certificate(3, 1e-6/3, 1e-12, .04, 'targeted', retirement_kernel=kernel)
    assert cert.enable_retirement(cert.retirement_bytes(3))
    X = np.array([0., .2, .8, 1.]); f = np.arange(12, dtype=float).reshape(4, 3)/12
    cert.update_batch(X, f)
    for j in range(3): assert cert.retire(j)
    before = _state(cert)
    monkeypatch.setattr(cert, '_lam', lambda: pytest.fail('all-stopped update computed coordinate bets'))
    # f is deliberately unusable: no response data is needed by global moments.
    cert.update_batch(X, None)
    for name in MOMENTS: _bits(getattr(cert, name), before[name])
    _bits(cert.SB, before['SB'] + X.sum()); _bits(cert.SXX, before['SXX'] + (X*X).sum())
    assert cert.t == 8
    assert cert.full_width_reduction_entries == before['full_width_reduction_entries']
    assert cert.coordinate_updates_skipped == 12
    assert cert.matrix_elementwise_entries == before['matrix_elementwise_entries']
    assert cert.matrix_elementwise_entries_skipped == 7*12


@pytest.mark.parametrize('kernel', ['masked', 'vectorized'])
def test_retirement_admission_and_indices_fail_closed_before_state_changes(kernel):
    cert = I.Certificate(3, 1e-6/3, 1e-12, .04, 'targeted', retirement_kernel=kernel)
    assert not cert.enable_retirement(cert.retirement_bytes(3)-1)
    assert not cert.retire(0)
    assert cert.has_live(0, 3)
    assert cert.enable_retirement(cert.retirement_bytes(3))
    with pytest.raises(ValueError, match='complete sampled prefix'): cert.retire(0)
    for bad in (-1, 3, True, 1.0):
        with pytest.raises(ValueError, match='coordinate'): cert.retire(bad)
    cert.update_batch(np.array([1., .3]), np.full((2, 3), .5))
    cert.retire(0); before = _state(cert)
    with pytest.raises(ValueError, match='original float64'):
        cert.update_batch(np.array([1., .3]), np.asfortranarray(np.full((2, 3), .5)))
    for name in MOMENTS: _bits(getattr(cert, name), before[name])
    _same_globals(_state(cert), before)
    with pytest.raises(ValueError, match='precede sampling'):
        cert.enable_retirement(10**9)


def _model(partial_block=False, zero_mass=False):
    # The triangle survives table_cap=2. Leaf 3 is constant; 4 and 5 track
    # separator 0, so their conditional responses have nonzero stream variance.
    # In the partial case 3 and 5 share a single recovery block.
    factors = [((0, 1), [1]*4), ((1, 2), [1]*4), ((0, 2), [1]*4),
               ((0, 4), [1, 0, 0, 1]), ((0, 5), [1, 0, 0, 1])]
    factors.append(((3, 5), [1, 2, 0, 0]) if partial_block else ((0, 3), [1, 0, 2, 0]))
    if zero_mass: factors.append(((), [0]))
    return dict(cards=[2]*6, evidence={}, factors=[dict(scope=s, values=list(map(F, v))) for s, v in factors])


def _truth(model):
    mass = F(0); nums = {(v, a): F(0) for v in range(6) for a in range(2)}
    for state in product(range(2), repeat=6):
        weight = F(1)
        for factor in model['factors']:
            index = 0
            for v in factor['scope']: index = 2*index + state[v]
            weight *= factor['values'][index]
        mass += weight
        for v, a in enumerate(state): nums[v, a] += weight
    assert mass > 0
    return {query: value/mass for query, value in nums.items()}


def _exact_fixed_block_weights(model, partial_block):
    interior = (3, 5) if partial_block else (3,)
    factors = [f for f in model['factors'] if set(interior).intersection(f['scope'])]
    weights = []
    for boundary in range(2):
        total = F(0)
        for assignment in product(range(2), repeat=len(interior)):
            state = dict(zip(interior, assignment)); state[0] = boundary
            weight = F(1)
            for factor in factors:
                index = 0
                for v in factor['scope']: index = 2*index + state[v]
                weight *= factor['values'][index]
            total += weight
        weights.append(total)
    return weights


def _run(monkeypatch, *, reference=False, cache=True, partial_block=False, epsilon=F(1, 25), zero_mass=False, kernel=None):
    clock = {'now': 100.}; samples = []; batches = []; checks = []; shared = []; roots = []; zstates = []; certs = []
    init, sample, update, sets = I.Certificate.__init__, I.MBFloat.sample_batch, I.Certificate.update_batch, I.Certificate.sets
    zupdate, evaluate, recover = I.ZCertificate.update_batch, I.evaluate_shared, I.recover_query_table_float
    responses = I.SharedBlock.responses

    def init_cert(self, *args):
        if kernel is None: init(self, *args)
        else: init(self, *args, retirement_kernel=kernel)
        certs.append(self)

    def sample_batch(self, rng, *args, **kwargs):
        result = sample(self, rng, *args, **kwargs)
        samples.append(dict(parts=tuple(p.copy() for p in result), rng=deepcopy(rng.bit_generator.state)))
        if len(samples) == 3:
            clock['now'] = 100.51
            raise I.Deadline('controlled incomplete third batch after actual sampling')
        clock['now'] += .1
        return result

    def update_batch(self, X, f):
        before = _state(self); result = update(self, X, f)
        batches.append(dict(X=X.copy(), f=f.copy(), before=before, after=_state(self)))
        return result

    def current_sets(self, *, omit=None):
        actual = sets(self, omit=omit)
        checks.append(dict(prefix=self.t, omit=tuple(sorted(omit or ())), state=_state(self),
                           lo=actual[0].copy(), hi=actual[1].copy()))
        return actual

    def z_update(self, X):
        result = zupdate(self, X); zstates.append(deepcopy(vars(self))); return result

    def shared_response(sb, Sb, act, chunk, deadline, response_cache):
        result = evaluate(sb, Sb, act, chunk, deadline, response_cache)
        shared.append(dict(cols=tuple(sb.cols), stats=deepcopy(result[1]),
            rows={key: row.copy() for key, row in response_cache['entries'].get(id(sb), {}).items()},
            program=sb.program))
        return result

    def block_response(self, *args, **kwargs):
        result = responses(self, *args, **kwargs)
        if (3, 0) in self.cols:
            roots.extend(F(float(m))*F(2)**int(e) for m, e in zip(result[1], result[2]))
        return result

    def representation(block, x, *args):
        # Exercise the real shared and dense paths together. Only representation
        # admission is controlled; all responses, sampling and inversion are real.
        return None if x in (3, 5) else recover(block, x, *args)

    with monkeypatch.context() as patch:
        patch.setattr(I, 'tnow', lambda: clock['now']); patch.setattr(I.BR, 'tnow', lambda: clock['now'])
        patch.setattr(I.Certificate, '__init__', init_cert)
        patch.setattr(I.MBFloat, 'sample_batch', sample_batch)
        patch.setattr(I.Certificate, 'update_batch', update_batch)
        patch.setattr(I.Certificate, 'sets', current_sets)
        patch.setattr(I.ZCertificate, 'update_batch', z_update)
        patch.setattr(I, 'evaluate_shared', shared_response)
        patch.setattr(I.SharedBlock, 'responses', block_response)
        patch.setattr(I, 'recover_query_table_float', representation)
        if reference: patch.setattr(I.Certificate, 'enable_retirement', lambda self, byte_cap: False)
        if not cache: patch.setattr(I, 'RESPONSE_CACHE_BUDGET', 0)
        result = I.solve('<adaptive-retirement>', budget=1., model=_model(partial_block, zero_mass),
            binding={'test': 'adaptive14'}, seed=1, table_cap=2, enum_cap=0, mb_cap=4,
            route='pac', batch=2048, check_s=.01, schedule='targeted', eps=epsilon,
            support_closure=False, evidence_expansion=False, layered_contraction=False,
            ancestral_response=False, crosscheck=False, requested_queries=[(v, 0) for v in (1, 3, 4, 5)],
            compute_deadline=100.5, return_deadline=101.)
    return dict(result=result, samples=samples, batches=batches, checks=checks,
                shared=shared, roots=roots, zstates=zstates, final=(_state(certs[0]) if certs else None))


@pytest.mark.parametrize('cache', [False, True])
@pytest.mark.parametrize('partial_block', [False, True])
@pytest.mark.parametrize('kernel', ['masked', 'vectorized'])
def test_mixed_stream_retires_only_dead_work_preserving_live_bits_rng_mass_and_rows(monkeypatch, cache, partial_block, kernel):
    reference = _run(monkeypatch, reference=True, cache=cache, partial_block=partial_block)
    candidate = _run(monkeypatch, cache=cache, partial_block=partial_block, kernel=kernel)
    actual, expected = candidate['result'], reference['result']
    assert len(candidate['samples']) == len(reference['samples']) == 3
    assert len(candidate['batches']) == len(candidate['checks']) == 2
    assert len(reference['batches']) == len(reference['checks']) == 2
    assert actual['mechanism']['response_representation'] == 'mixed'
    assert actual['mechanism']['dense_blocks'] == 1
    assert actual['mechanism']['shared_blocks'] == (1 if partial_block else 2)
    # The retired block has a nonconstant denominator. Its global weight must
    # survive response retirement even when proposal weighting makes X constant.
    assert _exact_fixed_block_weights(_model(partial_block), partial_block) == [F(1), F(2)]
    assert set(candidate['roots']) == set(reference['roots']) == {F(1), F(2)}
    assert candidate['checks'][0]['omit'] == ()
    retired = candidate['checks'][1]['omit']; assert len(retired) == 2
    live = [j for j in range(8) if j not in retired]
    for current, old in zip(candidate['samples'], reference['samples']):
        assert current['rng'] == old['rng']
        for a, b in zip(current['parts'], old['parts']): np.testing.assert_array_equal(a, b)
    assert candidate['zstates'] == reference['zstates']
    for batch_no, (current, old) in enumerate(zip(candidate['batches'], reference['batches'])):
        _bits(current['X'], old['X']); assert current['f'].shape == old['f'].shape == (2048, 8)
        assert current['f'].flags.c_contiguous and old['f'].flags.c_contiguous
        _bits(current['f'][:, live], old['f'][:, live])
        _same_globals(current['after'], old['after'])
        for name in MOMENTS:
            _bits(current['after'][name][live], old['after'][name][live])
            frozen = reference['batches'][0]['after'][name]
            _bits(current['after'][name][list(retired)], frozen[list(retired)])
        if batch_no and not partial_block:
            assert not current['f'][:, list(retired)].any()
            assert old['f'][:, list(retired)].any()
        else: _bits(current['f'], old['f'])
    for current, old in zip(candidate['checks'], reference['checks']):
        for name in ('lo', 'hi'): _bits(current[name][live], old[name][live])
    assert candidate['final']['retired_count'] == 2
    np.testing.assert_array_equal(candidate['final']['retired_at'][list(retired)], [2048, 2048])
    for name in GLOBALS:
        assert candidate['final'][name] == reference['final'][name]
    for name in ('batch_used', 'shared_chunk', 'response_cache_budget_bytes', 'Kq', 'eps_num',
                 'rho_f', 'rho_X', 'rho_cap', 'E_tot', 'draws', 'sum_X', 'sum_X2', 'max_X',
                 'zero_draws', 'Z_over_Ucap_EB_interval'):
        assert actual['mechanism'][name] == expected['mechanism'][name], name
    assert actual['mechanism']['abandoned_batches'] == 1
    assert actual['positive_mass_witness'] is expected['positive_mass_witness'] is True
    assert actual['answers'] == expected['answers']
    first = candidate['checks'][0]
    sealed_intervals = {(F(float(first['lo'][j])), F(float(first['hi'][j]))) for j in retired}
    truth = _truth(_model(partial_block))
    all_rows = {(r['var'], r['state']): r for r in actual['answers']}
    inventory = {(v, a) for v in range(6) for a in range(2)}
    assert len(actual['answers']) == len(all_rows) == 12
    assert set(all_rows) == inventory
    rows = {query: row for query, row in all_rows.items() if row['guarantee'] != 'NOT_PUBLISHED'}
    assert set(rows) == {(3, 0), (3, 1)}
    for v, a in inventory-set(rows):
        assert all_rows[v, a] == dict(var=v, state=a, guarantee='NOT_PUBLISHED')
    for query, row in rows.items():
        lo, hi = F(row['lo']), F(row['hi'])
        assert (lo, hi) in sealed_intervals
        assert lo <= truth[query] <= hi
    # A partially retired block still returns its original complete payload;
    # a fully retired block is absent only from later response calls.
    old_calls = reference['shared']; calls = candidate['shared']
    assert len(calls) == (2 if partial_block else 3)
    assert len(old_calls) == (2 if partial_block else 4)
    for call in calls:
        assert all(row.shape == (len(call['cols']),) for row in call['rows'].values())
        matching = [old for old in old_calls if old['cols'] == call['cols']]
        assert matching
        for key, row in call['rows'].items(): _bits(row, matching[0]['rows'][key])
    continuing = [call for call in calls if (5, 0) in call['cols']]
    assert len(continuing) == 2
    assert continuing[0]['cols'] == continuing[1]['cols']
    assert continuing[0]['program'] is continuing[1]['program']
    assert continuing[1]['stats']['hits'] == (2 if cache else 0)
    assert continuing[1]['stats']['misses'] == (0 if cache else 2)
    audit = actual['mechanism']['pac_retirement']
    assert audit['enabled'] is True and audit['metadata_bytes'] <= audit['metadata_allowance_bytes']
    assert audit['coordinate_updates'] == 2048*(8+6)
    assert audit['coordinate_updates_skipped'] == 2048*2
    assert audit['full_width_reduction_entries'] == 6*4096*8
    assert audit['retirement_kernel'] == kernel
    assert audit['matrix_elementwise_entries'] == 7*2048*(14 if kernel == 'masked' else 16)
    assert audit['matrix_elementwise_entries_skipped'] == (7*2048*2 if kernel == 'masked' else 0)
    assert 'logical' in audit['coordinate_update_meaning']
    assert audit['skipped_block_responses'] == dict(dense=0, shared=0 if partial_block else 1)
    assert actual['mechanism']['lam_last_median'] is None
    assert actual['mechanism']['response_residual_variance_median'] is None
    diagnostic = actual['mechanism']['current_coordinate_moments']
    assert diagnostic['coordinates'] == 6 and diagnostic['total_coordinates'] == 8
    assert diagnostic['all_coordinate_unavailable_reason']
    assert diagnostic['lam_median'] is not None
    normalized = normalize_result(actual, [(v, a) for v in range(6) for a in range(2)], actual['binding'], F(1, 25))
    assert normalized['published'] == actual['published']
    json.dumps(actual, default=str, allow_nan=False)
    json.dumps(normalized, default=str, allow_nan=False)


def test_integrated_no_retirement_keeps_all_responses_and_current_diagnostics(monkeypatch):
    old = _run(monkeypatch, reference=True, epsilon=F(1, 10**7))
    new = _run(monkeypatch, epsilon=F(1, 10**7))
    assert len(new['shared']) == len(old['shared']) == 4
    assert new['result']['mechanism']['pac_retirement']['retired_coordinates'] == 0
    for actual, reference in zip(new['batches'], old['batches']):
        _bits(actual['f'], reference['f']); _bits(actual['X'], reference['X'])
        for name in MOMENTS: _bits(actual['after'][name], reference['after'][name])
        _same_globals(actual['after'], reference['after'])
    assert new['result']['answers'] == old['result']['answers'] == [
        dict(var=v, state=a, guarantee='NOT_PUBLISHED') for v in range(6) for a in range(2)]
    diagnostic = new['result']['mechanism']['current_coordinate_moments']
    assert diagnostic['coordinates'] == diagnostic['total_coordinates'] == 8
    assert diagnostic['all_coordinate_unavailable_reason'] is None
    assert new['result']['mechanism']['lam_last_median'] == old['result']['mechanism']['lam_last_median']
    json.dumps(new['result'], default=str, allow_nan=False)


def test_integrated_all_published_stops_sampling_without_changing_completion(monkeypatch):
    old = _run(monkeypatch, reference=True, epsilon=F(1, 2))
    new = _run(monkeypatch, epsilon=F(1, 2))
    assert len(new['samples']) == len(old['samples']) == 1
    assert new['result']['answers'] == old['result']['answers']
    assert new['result']['outcome'] == old['result']['outcome']
    assert new['final']['retired_count'] == 8
    audit = new['result']['mechanism']['pac_retirement']
    assert audit['live_coordinates'] == audit['coordinate_updates_skipped'] == 0
    diagnostic = new['result']['mechanism']['current_coordinate_moments']
    assert diagnostic['coordinates'] == 0
    assert diagnostic['residual_variance_median'] is diagnostic['lam_median'] is None
    json.dumps(new['result'], default=str, allow_nan=False)


def test_unrequested_zero_component_still_prevents_any_normalized_publication(monkeypatch):
    old = _run(monkeypatch, reference=True, zero_mass=True)
    new = _run(monkeypatch, zero_mass=True)
    assert new['result']['outcome'] == old['result']['outcome'] == 'ZERO_EVIDENCE'
    assert new['result']['answers'] == old['result']['answers'] == [
        dict(var=v, state=a, guarantee='NOT_PUBLISHED') for v in range(6) for a in range(2)]
    assert not new['result'].get('positive_mass_witness', False)
    assert new['final'] is old['final'] is None
    assert new['samples'] == old['samples'] == []


@pytest.mark.parametrize('schedule', ['baseline', 'targeted'])
@pytest.mark.parametrize('retirement', ['none', 'partial', 'all'])
def test_both_kernels_preserve_bits_rng_and_stopped_histories_as_batch_size_changes(schedule, retirement):
    K = 16
    certs = [I.Certificate(K, 1e-6/K, 1e-12, .04, schedule, retirement_kernel=kernel)
             for kernel in ('masked', 'vectorized')]
    rngs = [np.random.Generator(np.random.PCG64(183)) for _ in certs]
    reference = I.Certificate(K, 1e-6/K, 1e-12, .04, schedule)
    for cert in certs: assert cert.enable_retirement(cert.retirement_bytes(K))
    frozen = {}; counts = [dict(logical=0, logical_skipped=0, matrix=0, matrix_skipped=0, reductions=0) for _ in certs]
    for batch_no, B in enumerate((1, 33, 257, 7, 1025)):
        generated = []
        for rng in rngs:
            X, f = rng.random(B), rng.random((B, K))
            X[::5] = 0.; X[1::7] = 1.; f[::3] = 0.; f[1::5] = 1.
            generated.append((X, f))
        for a, b in zip(generated[0], generated[1]): _bits(a, b)
        assert rngs[0].bit_generator.state == rngs[1].bit_generator.state
        _legacy_update(reference, *generated[0])
        for cert, (X, f), count in zip(certs, generated, counts):
            live = K-cert.retired_count
            matrix = live if cert.retirement_kernel == 'masked' else (K if live else 0)
            count['logical'] += B*live; count['logical_skipped'] += B*(K-live)
            count['matrix'] += 7*B*matrix; count['matrix_skipped'] += 7*B*(K-matrix)
            count['reductions'] += 6*B*K if live else 0
            cert.update_batch(X, f)
            _same_globals(_state(cert), _state(reference))
            for name in MOMENTS:
                _bits(getattr(cert, name)[cert._live], getattr(reference, name)[cert._live])
                for j in frozen: _bits(getattr(cert, name)[j], frozen[j][name])
            assert cert.coordinate_updates == count['logical']
            assert cert.coordinate_updates_skipped == count['logical_skipped']
            assert cert.matrix_elementwise_entries == count['matrix']
            assert cert.matrix_elementwise_entries_skipped == count['matrix_skipped']
            assert cert.full_width_reduction_entries == count['reductions']
        for name in MOMENTS: _bits(getattr(certs[0], name), getattr(certs[1], name))
        if batch_no == 0:
            selected = [] if retirement == 'none' else list(range(K)) if retirement == 'all' else list(range(0, K, 2))
            for j in selected:
                frozen[j] = {name: getattr(reference, name)[j].copy() for name in MOMENTS}
                for cert in certs: assert cert.retire(j)
        for a, b in zip(certs[0].sets(), certs[1].sets()):
            _bits(a[certs[0]._live], b[certs[0]._live])
            assert np.isnan(a[~certs[0]._live]).all() and np.isnan(b[~certs[0]._live]).all()


@pytest.mark.parametrize('partial_block', [False, True])
def test_kernel_choice_preserves_complete_mixed_stream_rng_globals_and_frozen_answers(monkeypatch, partial_block):
    masked = _run(monkeypatch, partial_block=partial_block, kernel='masked')
    vectorized = _run(monkeypatch, partial_block=partial_block, kernel='vectorized')
    assert masked['result']['answers'] == vectorized['result']['answers']
    assert masked['zstates'] == vectorized['zstates']
    for left, right in zip(masked['samples'], vectorized['samples']):
        assert left['rng'] == right['rng']
        for a, b in zip(left['parts'], right['parts']): np.testing.assert_array_equal(a, b)
    assert len(masked['batches']) == len(vectorized['batches']) == 2
    for left, right in zip(masked['batches'], vectorized['batches']):
        _bits(left['X'], right['X']); _bits(left['f'], right['f'])
        _same_globals(left['after'], right['after'])
        for name in MOMENTS: _bits(left['after'][name], right['after'][name])
    assert masked['final']['retired_count'] == vectorized['final']['retired_count'] == 2
    left = masked['result']['mechanism']['pac_retirement']
    right = vectorized['result']['mechanism']['pac_retirement']
    assert left['skipped_block_responses'] == right['skipped_block_responses']
    assert left['coordinate_updates_skipped'] == right['coordinate_updates_skipped'] > 0
    assert left['matrix_elementwise_entries_skipped'] > right['matrix_elementwise_entries_skipped'] == 0
    assert left['matrix_elementwise_entries'] < right['matrix_elementwise_entries']
    for result in (masked['result'], vectorized['result']): json.dumps(result, default=str, allow_nan=False)


def test_default_partial_retirement_uses_vectorized_matrix_work_and_preserves_block_skip(monkeypatch):
    default = _run(monkeypatch)
    explicit = _run(monkeypatch, kernel='vectorized')
    assert default['final']['retirement_kernel'] == 'vectorized'
    assert default['result']['answers'] == explicit['result']['answers']
    assert default['zstates'] == explicit['zstates']
    assert len(default['batches']) == len(explicit['batches']) == 2
    for left, right in zip(default['samples'], explicit['samples']):
        assert left['rng'] == right['rng']
        for a, b in zip(left['parts'], right['parts']): np.testing.assert_array_equal(a, b)
    for left, right in zip(default['batches'], explicit['batches']):
        _bits(left['X'], right['X']); _bits(left['f'], right['f'])
        _same_globals(left['after'], right['after'])
        for name in MOMENTS: _bits(left['after'][name], right['after'][name])
    audit = default['result']['mechanism']['pac_retirement']
    assert audit == explicit['result']['mechanism']['pac_retirement']
    assert audit['retired_coordinates'] == 2 and audit['live_coordinates'] == 6
    assert audit['coordinate_updates_skipped'] == 2048*2
    assert audit['matrix_elementwise_entries'] == 7*4096*8
    assert audit['matrix_elementwise_entries_skipped'] == 0
    assert audit['skipped_block_responses'] == dict(dense=0, shared=1)
    json.dumps(default['result'], default=str, allow_nan=False)


@pytest.mark.parametrize('kernel', ['unknown', None, True, []])
def test_optional_retirement_kernel_is_explicit_and_validated(kernel):
    with pytest.raises(ValueError, match='retirement kernel'):
        I.Certificate(2, 1e-6/2, 1e-12, .04, 'targeted', retirement_kernel=kernel)
