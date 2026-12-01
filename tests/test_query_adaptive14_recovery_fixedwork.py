"""Actual recovery selection and identical full-proposal work at fixed prefixes.

This is an owner-level control, not public automatic CLI reachability.  Response
rounding/envelopes may differ; proposal, full-model weights and risk do not.
"""
from fractions import Fraction as F
from itertools import product
import hashlib
import json
import math

import numpy as np
import pytest

from pgm.algorithms.block import integrated as I
from pgm.algorithms.block import recovery_plan as RP
from pgm.algorithms.quotient import coarse_envelope as CE


BATCH = 1024
BATCHES = 8
SEED = 1701
EPSILON = F(1, 25)
DELTA = F(1, 100)


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def _bits(left, right):
    a, b = np.asarray(left, dtype=np.float64), np.asarray(right, dtype=np.float64)
    assert a.shape == b.shape
    np.testing.assert_array_equal(a.view(np.uint64), b.view(np.uint64))


def _fixture():
    cards = [2] * 19
    pairs = [((0, 1), [1, 2, 3, 5]), ((1, 2), [2, 1, 4, 3]),
             ((0, 2), [1, 3, 2, 5]), ((3,), [2, 3])]
    pairs.extend(((v, v + 1), [1, 2, 3, 5]) for v in range(3, 18))
    pairs.append(((18, 0), [1, 2, 3, 5]))
    source = dict(cards=cards, evidence={}, factors=[dict(scope=sc, values=list(map(F, vals)))
                                                  for sc, vals in pairs])
    fns, const, scale, mult, factorless = I.BR.integerize(source)
    assert const == scale == mult == 1 and factorless == []
    trace, order = [], []
    live = I.BR.contract(fns, cards, 2, math.inf,
                         dict(elim_work=0, eliminations=0), trace, order)
    assert order == list(range(3, 19))
    assert set().union(*(set(fn.scope) for fn in live)) == {0, 1, 2}
    cache = {}

    def convert(fn):
        if id(fn) not in cache:
            cache[id(fn)] = I.ft_from_int(fn, cards)
        return cache[id(fn)]

    blocks = [convert(fn) for fn in live]
    selected = [i for i, fn in enumerate(live) if fn.interior]
    assert len(selected) == 1
    block_index = selected[0]
    block = blocks[block_index]
    assert block.scope == (0,) and set(block.interior) == set(range(3, 19))
    trace_var = {i: variable for i, (variable, _) in enumerate(trace)}
    data = dict(block=block, factors=[convert(fn) for fn in fns if fn.facs <= block.facs],
                order=list(order), cards=cards,
                trace_ft=[[convert(fn) for fn in snapshot] for _, snapshot in trace],
                trace_var=trace_var, step_of={v: i for i, v in trace_var.items()},
                source_binding={'source_sha256': _digest(source)},
                reduction_fingerprint=_digest(('integer-contraction', order, sorted(block.facs))))
    return source, live, blocks, block_index, data


def _source_value(factor, assignment):
    index = 0
    for variable in factor['scope']:
        index = 2 * index + assignment[variable]
    return factor['values'][index]


def _truth(source):
    """Independent exact chain DP and eight core assignments; no recovery calls."""
    factors = source['factors']
    unary, links, tail = factors[3], factors[4:-1], factors[-1]
    assert len(links) == 15
    left = [[_source_value(unary, {3: state}) for state in range(2)]]
    for i, factor in enumerate(links):
        v = 3 + i
        left.append([sum(left[-1][a] * _source_value(factor, {v: a, v + 1: b})
                         for a in range(2)) for b in range(2)])
    mass, numerator, conditional = {}, {}, {}
    for boundary in range(2):
        right = [None] * 16
        right[-1] = [_source_value(tail, {18: a, 0: boundary}) for a in range(2)]
        for i in range(14, -1, -1):
            v = 3 + i
            right[i] = [sum(_source_value(links[i], {v: a, v + 1: b}) * right[i + 1][b]
                            for b in range(2)) for a in range(2)]
        mass[boundary] = sum(left[-1][a] * right[-1][a] for a in range(2))
        numerator[boundary] = {(i + 3, a): left[i][a] * right[i][a]
                               for i in range(16) for a in range(2)}
        for variable in range(3, 19):
            assert sum(numerator[boundary][variable, a] for a in range(2)) == mass[boundary]
        conditional[boundary] = {key: value / mass[boundary]
                                 for key, value in numerator[boundary].items()}
    totals = {(v, a): F(0) for v in range(19) for a in range(2)}
    normalizer = F(0)
    for states in product(range(2), repeat=3):
        assignment = dict(enumerate(states))
        core = math.prod(_source_value(factor, assignment) for factor in factors[:3])
        weight = core * mass[states[0]]
        normalizer += weight
        for v, state in enumerate(states):
            totals[v, state] += weight
        for coordinate, value in numerator[states[0]].items():
            totals[coordinate] += core * value
    assert normalizer > 0
    assert all(totals[v, 0] + totals[v, 1] == normalizer for v in range(19))
    return normalizer, {key: value / normalizer for key, value in totals.items()}, conditional


def _integer_normalizer(live):
    """Check the actual full-model contraction, retaining every residual factor."""
    total = 0
    for states in product(range(2), repeat=3):
        total += math.prod(int(fn.arr[tuple(states[v] for v in fn.scope)]) for fn in live)
    return F(total)


def _values(artifact):
    return artifact.values(source_binding=dict(artifact.demand.source_binding),
                           query_fingerprint=artifact.demand.query_fingerprint,
                           demand_fingerprint=artifact.demand.fingerprint,
                           representation=artifact.representation)


def _legacy_artifact(parameters):
    plan = RP.prepare_recovery(**parameters)
    try:
        decision = RP.common_core_decision(plan)
        artifact = plan.materialize(source_binding=parameters['source_binding'],
            query_fingerprint=parameters['query_fingerprint'],
            demand_fingerprint=plan.demand.fingerprint,
            deadline=parameters['execution_deadline'], lowering=RP.ALIGNED)
        return artifact, decision
    finally:
        plan.close()


def _arm(data, blocks, targets, columns, *, adaptive):
    budget = CE.Budget(64 << 20)
    proposal = I.MBFloat(blocks, data['cards'], 4, 2000.)
    assert proposal.splits > 0
    exponent = sum(block.e for block in blocks) - proposal.E_U
    base = I.numerical_widening(blocks, proposal, [], 3, 2, exponent)['eps_num']
    parameters = dict(data, targets=targets, output_columns=columns,
        query_fingerprint=_digest(('full-state-family', columns)),
        budget=budget, deadline=1000., execution_deadline=2000.,
        retained_byte_cap=8 << 20, max_response_error=F(1, 10**6))
    artifact = attempt = None
    if not targets:
        decision = dict(proposed=RP.NONE, reason='no interior recovery required')
        executed = RP.NONE
    elif adaptive:
        attempt = RP.attempt_conditional(numerical_base=base, previous_rho=F(0),
            epsilon=EPSILON, outer_deadline=3000., **parameters)
        decision = attempt.record['decision']
        artifact = attempt.artifact
        if artifact is None:
            assert decision['proposed'] == RP.ALIGNED
            artifact, repeated_decision = _legacy_artifact(parameters)
            # The private path still obtains both exact forecasts. The named
            # attempt can retain the same incumbent before shared construction:
            # exact legacy14 <= source-bound shared minimum64. Keep each form
            # of evidence explicit; the missing shared forecast is not zero.
            comparison = attempt.record['comparison']
            lower = comparison['legacy_lower_bound']
            shared_lower = comparison['shared_lower_bound']
            assert lower['kind'] == shared_lower['kind'] == 'LOWER_BOUND'
            assert lower['input_fingerprint'] == shared_lower['input_fingerprint'] == artifact.demand.input_fingerprint
            assert shared_lower['demand_fingerprint'] == artifact.demand.fingerprint
            assert lower['guaranteed_replay_eliminations'] == 0
            assert comparison['exact_legacy_inspection'] == 'COMPLETED'
            assert comparison['exact_shared_inspection'] == 'SKIPPED_INCUMBENT_BOUND'
            assert comparison['shared'] is None
            assert decision['legacy_score_lower_bound'] == lower['declared_primary_lower_bound'] == 10
            assert decision['shared_score_lower_bound'] == shared_lower['declared_primary_lower_bound'] == 64
            assert decision['legacy_score'] == repeated_decision['legacy_score'] == 14
            assert decision['shared_score'] is None and repeated_decision['shared_score'] == 402
            assert repeated_decision['legacy_score_lower_bound'] is None
            assert repeated_decision['shared_score_lower_bound'] is None
            assert decision['reason'] and repeated_decision['reason'] and decision['reason'] != repeated_decision['reason']
            evidence = {'legacy_score_lower_bound', 'shared_score_lower_bound', 'shared_score', 'reason'}
            assert {key:value for key,value in decision.items() if key not in evidence} == {
                key:value for key,value in repeated_decision.items() if key not in evidence}
        executed = artifact.representation
    else:
        artifact, decision = _legacy_artifact(parameters)
        executed = artifact.representation
    if artifact is not None:
        assert artifact.demand.columns == tuple(columns)
        assert artifact.record['completed']
    rhos = artifact.rhos if artifact is not None else ()
    widening = I.numerical_widening(blocks, proposal, rhos, 3, 2, exponent)
    assert F(I.fup(widening['eps_num'])) < EPSILON
    rho_x, rho_cap = I.fup(widening['rho_X']), I.fup(widening['rho_cap'])
    log_cap = I.up(proposal.logU_f + I.up(math.log2(1.0 + rho_cap)) + 2**-40)
    cap_tolerance = I.up(math.log2(1.0 + 2 * rho_x)) + 2**-40
    proposal.prepare_sampler(release_forward=True)
    family = columns if columns else [(0, 0), (0, 1)]
    certificate = I.Certificate(len(family), float(DELTA) / len(family),
                                I.fup(widening['eps_num']), float(EPSILON), 'targeted')
    assert certificate.enable_retirement(certificate.retirement_bytes(len(family)))
    return dict(budget=budget, proposal=proposal, artifact=artifact, attempt=attempt,
                decision=decision, executed=executed, widening=widening,
                exponent=exponent, log_cap=log_cap, cap_tolerance=cap_tolerance,
                family=tuple(family), certificate=certificate,
                zcertificate=I.ZCertificate(float(DELTA)),
                rng=np.random.default_rng(SEED), publications={}, checkpoints=[])


def _batch(arm, blocks, block_index):
    samples, logq, zero_row = arm['proposal'].sample_batch(arm['rng'], BATCH, {0: 0, 1: 1, 2: 2})
    logz = np.zeros(BATCH)
    masses = []
    indices = []
    for block in blocks:
        index = np.zeros(BATCH, dtype=np.int64)
        for variable in block.scope:
            index = index * 2 + samples[:, variable]
        with np.errstate(divide='ignore'):
            logarithms = np.where(block.M > 0, np.log2(np.maximum(block.M, 1e-300)), -math.inf).reshape(-1)
        logz += logarithms[index]
        masses.append(block.M.reshape(-1)[index])
        indices.append(index)
    zero = ~np.isfinite(logz) | zero_row
    log_weight = np.where(zero, -2000., (logz - logq - arm['log_cap']) + float(arm['exponent']))
    assert float(log_weight[~zero].max()) <= arm['cap_tolerance']
    weights = np.where(zero, 0., np.minimum(1., np.exp2(log_weight)))
    artifact = arm['artifact']
    if artifact is None:
        responses = (samples[:, [0]] == np.array([0, 1])[None, :]).astype(float)
    elif artifact.representation == RP.CONDITIONAL:
        responses = _values(artifact)[indices[block_index]].copy()
    else:
        denominator = masses[block_index]
        with np.errstate(divide='ignore', invalid='ignore'):
            responses = np.where(denominator[:, None] > 0,
                _values(artifact)[indices[block_index]] /
                np.where(denominator > 0, denominator, 1.)[:, None], 0.)
        responses = np.clip(responses, 0., 1.)
    assert responses.shape == (BATCH, len(arm['family'])) and responses.flags.c_contiguous
    assert np.isfinite(responses).all() and ((0 <= responses) & (responses <= 1)).all()
    return samples, logq, logz, masses, weights, responses


def _checkpoint(arm, truth, witness):
    certificate, published = arm['certificate'], arm['publications']
    lo, hi = certificate.sets(omit=published) if published else certificate.sets()
    for j, coordinate in enumerate(arm['family']):
        if j in published:
            assert np.isnan(lo[j]) and np.isnan(hi[j])
            continue
        if not np.isfinite(lo[j]) or not np.isfinite(hi[j]):
            continue
        low, high = F(float(lo[j])), F(float(hi[j]))
        # Test the actual confidence sequence against independent exact truth;
        # equality of the two implementations' endpoints is not assumed.
        assert low <= truth[coordinate] <= high
        if I.valid_publication(low, high, EPSILON):
            assert witness
            published[j] = (low, high, certificate.t)
            certificate.retire(j)
    arm['checkpoints'].append(dict(draws=certificate.t,
        published=[f'{arm["family"][j][0]}:{arm["family"][j][1]}' for j in sorted(published)],
        intervals={f'{arm["family"][j][0]}:{arm["family"][j][1]}':
                   [str(low), str(high), prefix] for j, (low, high, prefix) in published.items()}))


@pytest.mark.parametrize('demand', ['all_interior', 'last_interior', 'separator_only'])
def test_selected_recovery_preserves_fixed_full_model_work_and_checked_prefixes(monkeypatch, record_property, demand):
    # The owner-level test's frozen clock removes timing-dependent fallbacks;
    # root's outer supervisor still owns the real numerical-execution ceiling.
    monkeypatch.setattr(I, 'tnow', lambda: 0.)
    source, integer_blocks, blocks, block_index, data = _fixture()
    normalizer, truth, conditional = _truth(source)
    assert _integer_normalizer(integer_blocks) == normalizer
    original_blocks = [(block.scope, block.M.copy(), block.e, block.rho, block.R)
                       for block in blocks]
    targets = list(range(3, 19)) if demand == 'all_interior' else [18] if demand == 'last_interior' else []
    output_targets = sorted(targets, key=data['step_of'].__getitem__, reverse=True)
    columns = [(v, state) for v in output_targets for state in range(2)]
    active = {'arm': None}
    counters = {name: dict(prepares=0, replays=[], shared=[]) for name in ('legacy', 'adaptive')}
    prepare, replay, shared = RP.prepare_recovery, I.recover_query_table_float, I.SharedBlock.responses

    def counted_prepare(*args, **kwargs):
        counters[active['arm']]['prepares'] += 1
        return prepare(*args, **kwargs)

    def counted_replay(*args, **kwargs):
        result = replay(*args, **kwargs)
        counters[active['arm']]['replays'].append(args[1])
        return result

    def counted_shared(self, boundary, deadline):
        result = shared(self, boundary, deadline)
        counters[active['arm']]['shared'].append(dict(self.last_execution_counts))
        return result

    monkeypatch.setattr(RP, 'prepare_recovery', counted_prepare)
    monkeypatch.setattr(I, 'recover_query_table_float', counted_replay)
    monkeypatch.setattr(I.SharedBlock, 'responses', counted_shared)
    arms = {}
    try:
        for name in counters:
            active['arm'] = name
            arms[name] = _arm(data, blocks, targets, columns, adaptive=name == 'adaptive')
            for block, (scope, mantissa, exponent, rho, range_bits) in zip(blocks, original_blocks):
                _bits(block.M, mantissa)
                assert (block.scope, block.e, block.rho, block.R) == (scope, exponent, rho, range_bits)
        old, new = arms['legacy'], arms['adaptive']
        assert old['family'] == new['family'] == tuple(columns or [(0, 0), (0, 1)])
        assert old['proposal'].order == new['proposal'].order
        assert old['proposal'].group_record == new['proposal'].group_record
        assert old['proposal'].step_ranges == new['proposal'].step_ranges
        assert old['exponent'] == new['exponent']
        _bits(old['log_cap'], new['log_cap'])
        _bits(old['cap_tolerance'], new['cap_tolerance'])
        for key in old['widening']:
            if key not in {'rho_f', 'eps_num'}:
                assert old['widening'][key] == new['widening'][key], key
        if demand == 'all_interior':
            assert old['executed'] == RP.ALIGNED and new['executed'] == RP.CONDITIONAL
            decision = new['decision']
            assert decision['legacy_score'] == 2264 and decision['shared_score'] == 1174
            assert decision['legacy_score_lower_bound'] == 520
            assert decision['legacy_score_lower_bound'] < decision['shared_score'] < decision['legacy_score']
            assert decision['complete_model'] is False
            comparison = new['attempt'].record['comparison']
            assert comparison['exact_legacy_inspection'] == 'COMPLETED'
            assert comparison['legacy_lower_bound']['input_fingerprint'] == new['artifact'].demand.input_fingerprint
            assert comparison['legacy']['primary_counts'] == dict(mul=1632, reduction_add=480, div=0, ldexp=152)
            assert comparison['shared']['primary_counts'] == dict(mul=868, reduction_add=178, div=64, ldexp=64)
            assert sorted(counters['legacy']['replays']) == list(range(3, 19))
            assert not counters['adaptive']['replays'] and not counters['legacy']['shared']
            assert len(counters['adaptive']['shared']) == 1
            count = counters['adaptive']['shared'][0]
            assert count['completed'] and count['rows'] == 2
            assert count['forward_steps'] == count['reverse_steps'] == count['numerators'] == 16
            assert new['artifact'].demand.kernel_columns != new['artifact'].demand.columns
        elif demand == 'last_interior':
            assert old['executed'] == new['executed'] == RP.ALIGNED
            assert old['decision']['legacy_score'] == new['decision']['legacy_score'] == 14
            assert old['decision']['shared_score'] == 402 and new['decision']['shared_score'] is None
            assert old['decision']['shared_score_lower_bound'] is None
            assert new['decision']['shared_score_lower_bound'] == 64
            assert old['decision']['legacy_score_lower_bound'] is None
            assert new['decision']['legacy_score_lower_bound'] == 10
            assert new['attempt'].record['comparison']['exact_shared_inspection'] == 'SKIPPED_INCUMBENT_BOUND'
            assert counters['legacy']['replays'] == counters['adaptive']['replays'] == [18]
            assert not counters['legacy']['shared'] and not counters['adaptive']['shared']
        else:
            assert old['executed'] == new['executed'] == RP.NONE
            assert all(value == dict(prepares=0, replays=[], shared=[]) for value in counters.values())
        for arm in arms.values():
            artifact = arm['artifact']
            if artifact is not None:
                allowance = F(artifact.record['response_error_bound'])
                table = _values(artifact)
                for boundary in range(2):
                    for j, coordinate in enumerate(arm['family']):
                        value = float(table[boundary, j])
                        if artifact.representation == RP.ALIGNED:
                            value /= float(data['block'].M.reshape(-1)[boundary])
                        assert abs(F(value) - conditional[boundary][coordinate]) <= allowance
                table = None
        for batch_number in range(BATCHES):
            values = {name: _batch(arm, blocks, block_index) for name, arm in arms.items()}
            a, b = values['legacy'], values['adaptive']
            np.testing.assert_array_equal(a[0], b[0])
            for left, right in ((a[1], b[1]), (a[2], b[2]), (a[4], b[4])):
                _bits(left, right)
            for left, right in zip(a[3], b[3]):
                _bits(left, right)
            assert old['rng'].bit_generator.state == new['rng'].bit_generator.state
            assert (a[4] > 0).any()
            for name, arm in arms.items():
                samples, _, _, _, weights, responses = values[name]
                allowance = (F(arm['artifact'].record['response_error_bound'])
                             if arm['artifact'] is not None else F(0))
                # Every sampled boundary/state case is checked once; duplicate
                # rows do not inflate the exact-rational work of this control.
                for boundary in np.unique(samples[:, 0]):
                    row = int(np.flatnonzero(samples[:, 0] == boundary)[0])
                    for j, coordinate in enumerate(arm['family']):
                        expected = conditional[int(boundary)][coordinate] if targets else F(int(coordinate[1] == boundary))
                        assert abs(F(float(responses[row, j])) - expected) <= allowance
                arm['certificate'].update_batch(weights, responses)
                arm['zcertificate'].update_batch(weights)
                _checkpoint(arm, truth, bool((weights > 0).any()))
            assert old['certificate'].t == new['certificate'].t == (batch_number + 1) * BATCH
            _bits(old['certificate'].SB, new['certificate'].SB)
            _bits(old['certificate'].SXX, new['certificate'].SXX)
            for field in ('K', 'alpha', 'eps', 'schedule'):
                assert getattr(old['certificate'], field) == getattr(new['certificate'], field)
            for field, value in vars(old['zcertificate']).items():
                if isinstance(value, float):
                    _bits(value, getattr(new['zcertificate'], field))
                else:
                    assert value == getattr(new['zcertificate'], field)
            for left, right in zip(old['zcertificate'].interval(), new['zcertificate'].interval()):
                _bits(left, right)
        assert all(arm['certificate'].t == BATCH * BATCHES for arm in arms.values())
        assert all(arm['publications'] for arm in arms.values())
        differences = []
        for left, right in zip(old['checkpoints'], new['checkpoints']):
            removed = sorted(set(left['published']) - set(right['published']))
            added = sorted(set(right['published']) - set(left['published']))
            differences.append(dict(draws=left['draws'], legacy_only=removed, adaptive_only=added))
        record = dict(demand=demand, original_draws=BATCH * BATCHES, batch=BATCH,
                      family=[list(coordinate) for coordinate in old['family']],
                      exact_normalizer=str(normalizer), execution=counters,
                      selection={name: arm['executed'] for name, arm in arms.items()},
                      checkpoints={name: arm['checkpoints'] for name, arm in arms.items()},
                      fixed_prefix_publication_differences=differences)
        record_property('recovery_fixedwork', json.dumps(record, allow_nan=False, sort_keys=True))
    finally:
        for arm in arms.values():
            artifact, attempt = arm['artifact'], arm['attempt']
            if artifact is not None and (attempt is None or artifact is not attempt.artifact):
                artifact.close()
            if attempt is not None:
                attempt.close()
            assert arm['budget'].live == 0
