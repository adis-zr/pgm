"""Independent arithmetic checks and executable-plan boundaries for flow18."""
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from math import inf
from types import SimpleNamespace

import numpy as np
import pytest

from pgm.algorithms.block import integrated as I
from pgm.algorithms.block import sampler_native as N
from pgm.planning import elimination as E
from pgm.planning import retained as R
from pgm.planning.computation import PlanRefused


def factors():
    cards = [2, 3, 2]
    scopes = [(0, 1), (0, 1), (1, 2), ()]
    fs = [I.FT(sc, (np.arange(np.prod([cards[v] for v in sc]), dtype=float) + i + 1).reshape(tuple(cards[v] for v in sc)),
               0, F(0), facs={i}) for i, sc in enumerate(scopes)]
    return cards, fs


def test_optional_reverse_refusal_preserves_the_admitted_forward_inventory(monkeypatch):
    cards, fs = factors()
    q = I.MBFloat(fs, cards, 100, inf)
    retained = sum(r.M.nbytes for _, _, r in q.fwd)
    ownership = E.plan_reverse_lifetime(1000, retained, 1000+retained, fallback_possible=True)
    assert not ownership.release_forward and ownership.peak_bytes == 1000+retained
    assert E.plan_reverse_lifetime(1000,retained,999+retained,fallback_possible=True).release_forward
    assert E.plan_reverse_lifetime(1000,retained,1000+retained,fallback_possible=False).release_forward
    before = [r.M.tobytes() for _, _, r in q.fwd]
    original = I.tiled_member_derivatives; calls = []
    def refuse_second(*args, **kw):
        calls.append(1)
        if len(calls) == 2: raise I.RangeRefused('injected reverse-only range limit')
        return original(*args, **kw)
    monkeypatch.setattr(I,'tiled_member_derivatives',refuse_second)
    with pytest.raises(I.RangeRefused):
        I.backward_derivatives(q,cards,inf,release=ownership.release_forward)
    assert len(calls) == 2
    assert [r.M.tobytes() for _, _, r in q.fwd] == before
    # The next stage prepares its proposal from these same messages.
    q.prepare_sampler()
    assert q.prep


def test_ownership_journal_syncs_bytes_before_returning(tmp_path, monkeypatch):
    import json
    import os
    from pgm.runtime import supervise
    path = tmp_path/'ledger.jsonl'; synced=[]
    def sync(fd):
        synced.append(os.fstat(fd).st_size)
        assert json.loads(path.read_text()) == {'kind':'START'}
    monkeypatch.setattr(supervise.os,'fdatasync',sync,raising=False)
    monkeypatch.setattr(supervise.os,'fsync',lambda fd: pytest.fail('unnecessary metadata sync'))
    supervise.append(path,{'kind':'START'})
    assert synced == [len(path.read_bytes())]


def test_mini_bucket_executor_consumes_occurrences_and_preserves_scalar_mass(monkeypatch):
    cards, fs = factors()
    plan = E.compile_mini_bucket([f.scope for f in fs], cards, 100)
    def forbidden(*a, **k): pytest.fail('numerical execution rediscovered a plan')
    monkeypatch.setattr(E, 'compile_mini_bucket', forbidden)
    monkeypatch.setattr(I, 'mb_plan', forbidden)
    q = I.MBFloat(fs, cards, 100, inf, program=plan)
    exact = sum((np.prod([F(float(f.M[tuple(state[v] for v in f.scope)])) for f in fs])
                 for state in product(*(range(c) for c in cards))), F(0))
    z = I.ft_scalar_product(q.scalars)
    value = F(float(z.M)) * F(2) ** z.e
    assert value * (1 - z.rho) <= exact <= value * (1 + z.rho)
    assert plan.steps[0].groups[0].inputs.count(0) == 1
    assert len(q.inputs) == 4
    with pytest.raises(PlanRefused):
        I.MBFloat(fs, cards, 100, inf, program=replace(plan, roots=()))
    with pytest.raises(PlanRefused):
        I.MBFloat(fs[::-1], cards, 100, inf, program=plan)


def test_native_rows_are_bitwise_identical_to_unmaterialized_native_sampling():
    cards, fs = factors()
    q = I.MBFloat(fs, cards, 8, inf)
    q.prepare_sampler()
    pos = dict(enumerate(range(3)))
    compiled = N.SamplerTape(q.prep, cards, pos, inf, program=q.program)
    direct = N.SamplerTape(q.prep, cards, pos, inf)
    assert 0 < compiled.row_bytes <= q.program.memory['sampler_row_bytes']
    assert direct.row_bytes == 0
    a, b = np.random.default_rng(93), np.random.default_rng(93)
    for _ in range(3):
        got = compiled.sample(a, 2048, pos, inf)
        expected = direct.sample(b, 2048, pos, inf)
        for x, y in zip(got, expected): assert x.tobytes() == y.tobytes()
        assert a.bit_generator.state == b.bit_generator.state
        reference, law = q.logq_given(got[0], pos)
        np.testing.assert_allclose(got[1], reference, rtol=0, atol=2e-14)
        assert all(0 < p <= 1 for p in law)


def test_native_rows_preserve_dead_rows_zeros_and_nearest_environment():
    fs = [I.FT((0, 1), np.array([[0., 1.], [0., 0.]]), 0, F(0)),
          I.FT((1,), np.ones(2), 0, F(0))]
    q = I.MBFloat(fs, [2, 2], 4, inf); q.prepare_sampler()
    pos = {0: 0, 1: 1}
    a = N.SamplerTape(q.prep, [2, 2], pos, inf, program=q.program)
    b = N.SamplerTape(q.prep, [2, 2], pos, inf)
    for x, y in zip(a.sample(np.random.default_rng(2), 128, pos, inf),
                    b.sample(np.random.default_rng(2), 128, pos, inf)):
        assert x.tobytes() == y.tobytes()
    with pytest.raises(TimeoutError): a.sample(np.random.default_rng(2), 128, pos, -inf)


@pytest.mark.parametrize('width', [1, 2, 4, 31, 512])
def test_fused_moments_agree_with_independent_original_array_expressions(width):
    rng = np.random.default_rng(482)
    X = rng.random(1024); f = rng.random((1024, width)); center = rng.random(width)
    center_x = .27; xf = X[:, None] * f; a = xf - center; b = (X - center_x)[:, None]
    expected = np.array([xf.sum(0), (a*a).sum(0), (a*b).sum(0), np.abs(a*b).sum(0),
                         (X[:, None]*xf).sum(0), (xf*xf).sum(0)])
    got = N.batch_moments(X, f, center, center_x)
    # The one-column NumPy reduction uses pairwise summation. Both are bounded
    # by the existing t*u envelope; other widths preserve the original order.
    if width == 1:
        np.testing.assert_allclose(got, expected, rtol=1024 * 2**-53, atol=1e-13)
    else: assert got.tobytes() == expected.tobytes()


def test_native_exclusion_matches_reference_and_only_excludes_negative_polynomials():
    rng = np.random.default_rng(940)
    cases = [(0., 0., c, 0., 1.) for c in (-1., 0., 1.)]
    cases += [(a, b, c, 0., 1.) for a, b, c in zip(rng.random(500)*100, rng.normal(0, 50, 500), rng.normal(0, 10, 500))]
    for args in cases:
        got, expected = I._excluded(*args), I._excluded_reference(*args)
        assert got == expected
        if got is not None and got[1] > got[0]:
            a, b, c, _, _ = args
            for fraction in (F(1, 4), F(1, 2), F(3, 4)):
                x = F(got[0]) + fraction * (F(got[1])-F(got[0]))
                assert F(a)*x*x + F(b)*x + F(c) < 0


@pytest.mark.parametrize('schedule', ['baseline', 'targeted'])
def test_whole_native_inversion_is_bitwise_reference_with_omissions(monkeypatch, schedule):
    # Reference uses the original Python quadratic code and NumPy expressions.
    monkeypatch.setattr(I, '_excluded', I._excluded_reference)
    rng = np.random.default_rng(412)
    c = I.Certificate(31, 1e-6 / 31, 1e-12, .005, schedule)
    for prefix in range(6):
        if prefix:
            X = rng.random(1024); X[::13] = 0
            f = rng.random((1024, 31)); f[:, 0] = 0; f[:, 1] = 1
            c.update_batch(X, f)
        for omit in (None, {0, 5, 30}, set(range(31))):
            got, expected = c.sets(omit=omit), c.sets_reference(omit=omit)
            for actual, reference in zip(got, expected):
                np.testing.assert_array_equal(actual, reference)
                keep = ~np.isnan(reference)
                assert actual[keep].tobytes() == reference[keep].tobytes()


def test_retained_executor_uses_priced_tape_and_rejects_stale_binding(monkeypatch):
    from pgm.planning import recovery_work as W
    cards = [2, 2, 2]
    fs = [I.FT((0, 1), np.array([[1., 2.], [3., 4.]]), 0, F(0), facs={0}),
          I.FT((1, 2), np.array([[2., 3.], [4., 7.]]), 0, F(0), facs={1})]
    mid = I.ft_eliminate([fs[0]], 0, cards)
    block = I.ft_eliminate([fs[1], mid], 1, cards)
    trace = [fs, [fs[1], mid]]; order = [0, 1]; ranks = {0: 0, 1: 1}
    tapes = []; work = W.legacy_work(block, (0,), cards, trace, order, ranks, capture=tapes)
    monkeypatch.setattr(R, 'compile_replay', lambda *a, **k: pytest.fail('supplied replay was replanned'))
    stats = {'query_work': 0}
    got = I.recover_query_table_float(block, 0, cards, trace, order, ranks, inf, stats, program=tapes[0])
    expected = np.einsum('ab,bc->ca', fs[0].M, fs[1].M)
    np.testing.assert_allclose(got.M * 2.**got.e, expected, rtol=0, atol=0)
    assert stats['query_work'] > 0 and work['auxiliary_counts']['replay_eliminations'] == 1
    with pytest.raises(PlanRefused):
        I.recover_query_table_float(block, 0, [3, 2, 2], trace, order, ranks, inf, stats, program=tapes[0])
    with pytest.raises(PlanRefused):
        tapes[0].bind(block, 0, cards, [fs + [fs[0]], trace[1]], ranks)
    fs[0].facs = frozenset()
    with pytest.raises(PlanRefused): tapes[0].bind(block, 0, cards, trace, ranks)


def test_dense_response_tape_matches_independent_array_execution():
    from pgm.planning.responses import compile_indicators
    rng = np.random.default_rng(910)
    states = np.array(list(product(range(2), range(3))) * 41, dtype=np.int64)
    mass = [np.array([1., 2., 0., 3., 2., 4.]), np.array([1., 2., 3.])]
    with np.errstate(divide='ignore'): logs = [np.log2(a) for a in mass]
    Q = rng.random((6, 4)) * mass[0][:, None]
    plan = compile_indicators([(1, a) for a in range(3)], [2, 3], {0: 0, 1: 1})
    tape = N.DenseResponseTape(logs, mass, [(0, 1), (1,)], [{0: 3, 1: 1}, {1: 1}],
        {0: 0, 1: 1}, [(0, Q, [], None), (1, None, [], None)], plan, 7)
    logq = np.full(len(states), -3.); dead = np.zeros(len(states), dtype=bool); dead[::7] = True
    idx = states[:, 0]*3 + states[:, 1]; logz = logs[0][idx] + logs[1][states[:, 1]]
    zero = ~np.isfinite(logz) | dead
    expected_X = np.where(zero, 0., np.exp2(logz - logq - 10.))
    expected_f = np.zeros((len(states), 7))
    expected_f[:, :3] = states[:, 1, None] == np.arange(3)
    np.divide(Q[idx], mass[0][idx, None], out=expected_f[:, 3:], where=mass[0][idx, None] > 0)
    X, f, zeros, mx = tape.execute(states, logq, dead, 10., 0, 0.)
    np.testing.assert_allclose(X, expected_X, rtol=2**-50, atol=0)
    assert f.tobytes() == expected_f.tobytes()
    np.testing.assert_array_equal(zeros, zero)
    assert mx == float((logz - logq - 10.)[~zero].max())
    with pytest.raises(AssertionError): tape.execute(states, logq, dead, -10., 0, 0.)
    with pytest.raises(TimeoutError): tape.execute(states, logq, dead, 10., 0, 0., remaining=0.)


def test_actual_signed_route_runs_inside_switchboard_and_contains_rational_truth():
    from pgm.algorithms.quotient.unified_pac_planner import UPlanner
    from pgm.algorithms.quotient import pac_actions as PA
    neg = [F(1), F(2, 5), F(1, 3), F(2, 15)]
    model = dict(cards=[2]*4, evidence={3: 1}, factors=[
        dict(scope=(0,), values=[F(4, 5), F(1, 5)]),
        dict(scope=(1,), values=[F(3, 4), F(1, 4)]),
        dict(scope=(2, 0, 1), values=neg + [1-x for x in neg]),
        dict(scope=(3, 2), values=[F(9, 10), F(0), F(1, 10), F(1)])])
    binding = {'test': 'actual-signed-flow18'}
    outputs = [I.solve('<signed>', 10., model=model, binding=binding, seed=1),
        UPlanner(model, binding, 10., admission_stop_s=9., t_start=PA.tnow(), seed=1, pac=True, lifted=True).run()]
    mass = F(0); nums = {(v, a): F(0) for v in range(3) for a in range(2)}
    for state in product(range(2), repeat=4):
        if state[3] != 1: continue
        weight = F(1)
        for factor in model['factors']:
            ix = 0
            for v in factor['scope']: ix = 2*ix + state[v]
            weight *= factor['values'][ix]
        mass += weight
        for v in range(3): nums[v, state[v]] += weight
    for out in outputs:
        assert out['outcome'] == 'COMPLETE'
        assert out['mechanism']['route'] == 'signed_evidence_expansion'
        for row in out['answers']:
            assert F(row['lo']) <= nums[row['var'], row['state']]/mass <= F(row['hi'])


@pytest.mark.parametrize('stage', ['prepare', 'pilot', 'refine'])
def test_joint_internal_injections_execute_real_branches_and_release(monkeypatch, stage):
    from research.campaigns.hp import check_dgp as D
    M, _, _, outer = D._jstage(D._four_cycle())
    B = D.CE.Budget(D.CE.CONSTRUCTOR_BYTES); before = B.live; hits = []
    def boom(*args, **kwargs):
        hits.append(True)
        raise AttributeError('flow18 actual optional branch injection')
    if stage == 'prepare': monkeypatch.setattr(D.JP, 'compile_seed', boom)
    S, _, status = D._jstream(M, budget=B, allow=30.)
    if stage == 'prepare':
        assert status == 'CLOSED' and 'INTERNAL' in S.closed_reason and S.mech['internal_error']
    else:
        assert status == 'READY'
        if stage == 'pilot':
            monkeypatch.setattr(S, 'batch', boom)
            assert S.pilot_action(D.PA.tnow()+20)['status'] == 'INTERNAL'
            assert S.stage == 'CLOSED' and S.mech['internal_error']
        else:
            assert S.pilot_action(D.PA.tnow()+20)['status'] == 'COMPLETE'
            incumbent = S.epoch; draws = S.draws; witness = S.witness
            monkeypatch.setattr(D.JW, 'build_packet', boom)
            result = S.refine_action(D.PA.tnow()+20, D.PA.tnow()+25)
            assert result['status'] == 'INTERNAL'
            assert S.stage == 'READY' and S.epoch is incumbent and S.draws == draws
            assert witness and S.witness
    assert hits, 'the injected branch must execute'
    S._close('test complete')
    assert B.live == before


def test_wide_shared_products_keep_positive_mass_and_exact_zero_obligations():
    cards = [2, 2]
    tiny = 2.**-600
    fs = [I.FT((0, 1), np.array([[1., tiny], [tiny, tiny]]), 0, F(0)),
          I.FT((0, 1), np.array([[1., tiny], [tiny, 1.]]), 0, F(0))]
    from pgm.planning.arithmetic import recovery_arithmetic
    arith = recovery_arithmetic([f.R for f in fs], cards, [0])
    if not arith.wider:
        with pytest.raises(I.RangeRefused): I.SharedBlock(SimpleNamespace(scope=(1,)), fs, [0], cards, {1: 0})
        return
    sb = I.SharedBlock(SimpleNamespace(scope=(1,)), fs, [0], cards, {1: 0})
    response, root, _ = sb.responses(np.array([[0], [1]], dtype=np.int64))
    assert np.all(root > 0)
    for row, boundary in enumerate((0, 1)):
        nums = [F(float(fs[0].M[x, boundary])) * F(float(fs[1].M[x, boundary])) for x in (0, 1)]
        mass = sum(nums)
        for x in (0, 1): assert abs(F(float(response[row, x])) - nums[x]/mass) <= sb.rho_f
    zero = I.FT((), np.array(0.), 0, F(0))
    sb = I.SharedBlock(SimpleNamespace(scope=(1,)), fs + [zero], [0], cards, {1: 0})
    response, root, _ = sb.responses(np.array([[1]], dtype=np.int64))
    assert not root.any() and not response.any()
