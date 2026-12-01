"""Exact conversion work may shrink; source plans, labels and stops may not."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
import hashlib
import json
import math
import struct
import sys

import pytest

from pgm.algorithms.structural import cex_executor as CEX


def legacy_floor_log2(q, *, fraction=F):
    # Original arithmetic, independent of the new integer comparison.
    e = q.numerator.bit_length() - q.denominator.bit_length()
    if fraction(2) ** e > q: e -= 1
    assert fraction(2) ** e <= q < fraction(2) ** (e + 1)
    return e


def legacy_convert(q, shift, *, fraction=F):
    # Original conversion including its range gate and checked relative label.
    if q == 0: return 0.0, 0
    qs = q * fraction(2) ** shift
    try: x = float(qs)
    except OverflowError:
        raise CEX.Stop('RANGE', 'source conversion overflow after exact scaling (value %s * 2^%d)' %
                       (float(q) if q.denominator.bit_length() < 1000 and q.numerator.bit_length() < 1000
                        else 'huge', shift), {})
    if not math.isfinite(x) or x < 2 * sys.float_info.min or x > sys.float_info.max / 2:
        raise CEX.Stop('RANGE', 'source conversion out of the supported binary64 range after exact scaling (the dynamic range inside one factor exceeds binary64)', {})
    if fraction(x) == qs: return x, 0
    if not (CEX.A * qs <= fraction(x) <= qs / CEX.A):
        raise AssertionError('source conversion violates the one-rounding envelope')
    return x, 1


def binary64(values):
    return b''.join(struct.pack('!d', value) for value in values)


@pytest.mark.parametrize('exponent', [-8192, -2048, -1075, -1022, -53, -1, 0, 1, 53, 1023, 2048, 8192])
def test_floor_log2_matches_original_at_exact_power_boundaries(exponent):
    power = F(2) ** exponent
    for multiplier, offset in ((1-F(1, 2**80), -1), (F(1), 0),
                               (1+F(1, 2**80), 0), (F(3, 2), 0)):
        q = power * multiplier
        assert CEX.floor_log2(q) == legacy_floor_log2(q) == exponent + offset
    # Equal bit-lengths need a real integer comparison, not just their difference.
    for n, d in ((3, 7), (7, 3), (257, 255), (255, 257), (65537, 65535)):
        q = power * F(n, d)
        assert CEX.floor_log2(q) == legacy_floor_log2(q)


@pytest.mark.parametrize('q', [F(0), F(-1), F(-3, 7)])
def test_floor_log2_keeps_its_positive_input_contract(q):
    for implementation in (legacy_floor_log2, CEX.floor_log2):
        with pytest.raises(AssertionError): implementation(q)


def conversion_cases():
    low, high = 2*sys.float_info.min, sys.float_info.max/2
    return [
        pytest.param(F(0), 0, id='exact-zero'),
        pytest.param(F(0), 8192, id='zero-before-scaling'),
        pytest.param(F(3, 2), 0, id='exact-unit-scale'),
        pytest.param(F(1, 3), 0, id='rounded-unit-scale'),
        pytest.param(F(2**53+1, 2**53), 0, id='halfway-even-down'),
        pytest.param(F(2**53+3, 2**53), 0, id='halfway-even-up'),
        pytest.param(F(low), 0, id='lower-headroom-boundary'),
        pytest.param(F(math.nextafter(low, 0.)), 0, id='below-lower-headroom'),
        pytest.param(F(math.nextafter(low, math.inf)), 0, id='above-lower-headroom'),
        pytest.param(F(low)*(1-F(1, 2**54)), 0, id='rounded-near-lower-boundary'),
        pytest.param(F(sys.float_info.min), 0, id='normal-without-required-headroom'),
        pytest.param(F(math.nextafter(sys.float_info.min, 0.)), 0, id='subnormal'),
        pytest.param(F(1, 2**2048), 0, id='positive-underflow-is-not-zero'),
        pytest.param(F(high), 0, id='upper-headroom-boundary'),
        pytest.param(F(math.nextafter(high, 0.)), 0, id='below-upper-headroom'),
        pytest.param(F(math.nextafter(high, math.inf)), 0, id='above-upper-headroom'),
        pytest.param(F(sys.float_info.max), 0, id='finite-without-upper-headroom'),
        pytest.param(F(2**2048), 0, id='huge-overflow-typed'),
        pytest.param(F(2), 2048, id='scaled-overflow-typed'),
        pytest.param(F(-1), 0, id='negative-range-refusal'),
        *[pytest.param(q*F(2)**e, -e, id=f'scaled-{label}-{e}')
          for e in (-8192, -2048, 2048, 8192)
          for q, label in ((F(3, 2), 'exact'), (F(1, 3), 'rounded'))],
    ]


@pytest.mark.parametrize('q,shift', conversion_cases())
def test_conversion_preserves_float_bits_labels_exact_envelope_and_range_refusals(q, shift):
    try:
        expected = legacy_convert(q, shift)
    except CEX.Stop as old:
        with pytest.raises(CEX.Stop) as error: CEX.convert(q, shift)
        assert (error.value.kind, error.value.reason, error.value.stats) == (old.kind, old.reason, old.stats)
        assert error.value.kind == 'RANGE'
    else:
        actual = CEX.convert(q, shift)
        assert binary64([actual[0]]) == binary64([expected[0]]) and actual[1] == expected[1]
        scaled = q * F(2)**shift
        if not q:
            assert actual == (0., 0)
        else:
            exact = F(actual[0])
            assert (actual[1] == 0) is (exact == scaled)
            assert CEX.A*scaled <= exact <= scaled/CEX.A
            assert 2*sys.float_info.min <= actual[0] <= sys.float_info.max/2


def observe_fraction_calls(monkeypatch, operation):
    calls, powers = [], []
    class Observed(F):
        def __pow__(self, exponent):
            powers.append(exponent)
            return super().__pow__(exponent)
    def fraction(*args):
        calls.append(args)
        return Observed(*args)
    with monkeypatch.context() as patch:
        patch.setattr(CEX, 'F', fraction)
        result = operation(fraction)
    return result, calls, powers


@pytest.mark.parametrize('q,shift,label', [(F(0), 0, 0), (F(3, 2), 0, 0), (F(1, 3), 0, 1),
                                         (F(3, 2), -2, 0), (F(1, 3), 2, 1)])
def test_actual_fraction_constructions_and_powers_are_eliminated_without_a_cache(monkeypatch, q, shift, label):
    old = observe_fraction_calls(monkeypatch, lambda fraction: legacy_convert(q, shift, fraction=fraction))
    new = observe_fraction_calls(monkeypatch, lambda fraction: CEX.convert(q, shift))
    assert old[0] == new[0] and new[0][1] == label
    assert len(old[1]) == (0 if not q else 2+label)
    assert len(new[1]) == (0 if not q else 1+int(shift != 0))
    assert old[2] == ([] if not q else [shift])
    assert new[2] == ([] if not q or shift == 0 else [shift])
    assert sum(type(args[0]) is float for args in new[1]) == int(bool(q))
    # A second occurrence still converts independently; no retained dictionary
    # or cross-occurrence shortcut is needed to obtain the algebraic saving.
    again = observe_fraction_calls(monkeypatch, lambda fraction: CEX.convert(q, shift))
    assert again == new


def test_floor_comparison_builds_no_fraction_powers_and_shift_zero_multiplies_nothing(monkeypatch):
    for q in (F(7, 3), F(3, 7), F(2**4096+1, 3)):
        old = observe_fraction_calls(monkeypatch, lambda fraction: legacy_floor_log2(q, fraction=fraction))
        new = observe_fraction_calls(monkeypatch, lambda fraction: CEX.floor_log2(q))
        assert old[0] == new[0] and len(old[1]) == len(old[2]) == 3
        assert new[1:] == ([], [])
    multiplied = []
    class ObservedSource(F):
        def __mul__(self, other):
            multiplied.append(other)
            return super().__mul__(other)
    q = ObservedSource(3, 2)
    expected = legacy_convert(q, 0)
    assert multiplied == [F(1)]
    multiplied.clear()
    assert CEX.convert(q, 0) == expected and multiplied == []


def model_fixture():
    def factor(scope, values): return dict(scope=scope, values=list(map(F, values)))
    return dict(cards=[2, 3, 2, 2], evidence={3: 1}, factors=[
        factor([2, 0], [0, F(1, 3), 1, F(1, 8)]),
        factor([1], [0, 0, F(3, 2)]),
        factor([3, 1, 0], [0, F(1, 3), 1, F(2, 3), F(3, 2), F(1, 7)]*2),
        factor([2, 0], [F(1, 16), 1, F(3, 2), F(2, 3)]),
        factor([0, 1], [8, 12, 10, F(1, 3), 7, 16]),
        factor([2], [F(3, 2**40), F(1, 2**40)]),
        factor([], [F(7, 11)]), factor([3], [1, 2])])


def independent_plan(model, order, threshold, queries):
    """Flat-table indexing and whole JSON hash oracle; no lower() helpers."""
    cards, ev = model['cards'], model['evidence']; n = len(cards)
    selected = None if queries is None or set(queries) >= set(range(n))-set(ev) else sorted(queries)
    version = CEX.PLAN_FORMAT if selected is None else CEX.QUERY_PLAN_FORMAT
    semantic = hashlib.sha256(json.dumps(dict(cards=cards, evidence=sorted(ev.items()), order=order)).encode())
    if selected is not None: semantic.update(json.dumps(dict(query_variables=selected)).encode())
    sources, calls, shifts = [], [], []
    for factor in model['factors']:
        scope = factor['scope']; remaining = [v for v in scope if v not in ev]; values = []
        for offset, q in enumerate(factor['values']):
            states = {}; residual = offset
            for v in reversed(scope): states[v], residual = residual % cards[v], residual // cards[v]
            assert residual == 0
            if all(states[v] == a for v, a in ev.items() if v in states): values.append(q)
        semantic.update(json.dumps([remaining, [str(q) for q in values]]).encode())
        if not remaining: continue
        shift = -legacy_floor_log2(max(values)); shifts.append(shift)
        nz = sum(q != 0 for q in values); dense = nz >= threshold*len(values)
        entries = list(enumerate(values)) if dense else [(i, q) for i, q in enumerate(values) if q]
        converted = [legacy_convert(q, shift) for _, q in entries]
        calls.extend((q, shift) for _, q in entries)
        sources.append((remaining, int(not dense), [i for i, _ in entries],
                        [x for x, _ in converted], max(label for _, label in converted), -shift))
    words = [version, n]+cards+[n]+order+sorted(ev)+[len(sources)]; values = []
    for scope, mode, keys, doubles, label, scale in sources:
        words += [len(scope)]+scope+[mode, len(doubles)]
        if mode: words += keys
        words += [label, scale]; values += doubles
    if selected is not None: words += [len(selected)]+selected
    physical = hashlib.sha256(json.dumps(dict(plan_format=version, dense_fill_threshold=threshold,
        modes=[s[1] for s in sources], scales=[s[5] for s in sources],
        kernel=hashlib.sha256(CEX.SRC.read_bytes()).hexdigest())).encode()).hexdigest()
    return words, binary64(values), semantic.hexdigest(), physical, calls, shifts


@pytest.mark.parametrize('threshold', [0., .25, .75, 1.01])
@pytest.mark.parametrize('queries', [None, (0,), (2, 1), (), (2, 1, 0)])
def test_lower_preserves_semantic_and_physical_plans_bits_and_every_occurrence(monkeypatch, threshold, queries):
    model = model_fixture(); before = deepcopy(model); order = [2, 1, 0]
    original_floor, original_convert = CEX.floor_log2, CEX.convert
    def run(floor, convert):
        calls = []; accounting = {}; budget = CEX.HostBudget(64 << 20, accounting)
        def observe(q, shift):
            calls.append((q, shift)); return convert(q, shift)
        with monkeypatch.context() as patch:
            patch.setattr(CEX, 'floor_log2', floor); patch.setattr(CEX, 'convert', observe)
            words, values, meta = CEX.lower(model, order, threshold, budget=budget, query_variables=queries)
        budget.report()
        return words, binary64(values), meta, calls, accounting
    old, new = run(legacy_floor_log2, legacy_convert), run(original_floor, original_convert)
    assert old == new and model == before
    expected = independent_plan(model, order, threshold, queries)
    words, values, meta, calls, accounting = new
    assert (words, values, meta['semantic_plan_sha256'], meta['physical_schedule_sha256'],
            calls, meta['source_scale_shifts_list']) == expected
    labels = Counter(legacy_convert(q, shift)[1] for q, shift in calls)
    assert meta['conversion_exact'] == labels[0] and meta['conversion_rounded'] == labels[1]
    assert sum(labels.values()) == len(calls) and labels[0] and labels[1]
    assert len(calls) > len(set(calls))  # Repeated equal values remain distinct source occurrences.
    assert meta['scalar_factors_cancelled'] == 2
    assert 0 in meta['source_scale_shifts_list']
    assert min(meta['source_scale_shifts_list']) < 0 < max(meta['source_scale_shifts_list'])
    assert accounting['host_budget_peak_bytes'] >= accounting['host_budget_live_bytes'] > 0


@pytest.mark.parametrize('failure', ['zero-factor', 'zero-conditioned-scalar', 'range', 'memory', 'deadline'])
def test_lower_still_refuses_or_proves_zero_before_any_native_execution(monkeypatch, failure):
    model = dict(cards=[2], evidence={}, factors=[dict(scope=[0], values=[F(1), F(1, 3)])])
    if failure == 'zero-factor': model['factors'][0]['values'] = [F(0), F(0)]
    elif failure == 'zero-conditioned-scalar': model['evidence'] = {0: 1}; model['factors'][0]['values'][1] = F(0)
    elif failure == 'range': model['factors'][0]['values'][1] = F(1, 2**2048)
    elif failure == 'deadline': model['cards'] = [300]; model['factors'][0]['values'] = [F(1, 3)]*300
    before = deepcopy(model); original_floor, original_convert = CEX.floor_log2, CEX.convert
    def forbidden(*args, **kwargs): pytest.fail('lowering invoked a native build or executor')
    monkeypatch.setattr(CEX, 'build', forbidden); monkeypatch.setattr(CEX, 'load', forbidden)
    monkeypatch.setattr(CEX.time, 'monotonic', lambda: 0.)
    def run(floor, convert):
        accounting = {}; budget = CEX.HostBudget(100 if failure == 'memory' else 64 << 20, accounting)
        with monkeypatch.context() as patch:
            patch.setattr(CEX, 'floor_log2', floor); patch.setattr(CEX, 'convert', convert)
            try:
                result = CEX.lower(model, [] if model['evidence'] else [0], deadline=0. if failure == 'deadline' else None, budget=budget)
            except CEX.Stop as error: return 'STOP', error.kind, error.reason, error.stats
        return 'RETURN', result
    old, new = run(legacy_floor_log2, legacy_convert), run(original_floor, original_convert)
    assert old == new and model == before
    if failure.startswith('zero'):
        assert new[0] == 'RETURN' and new[1][:2] == (None, None) and new[1][2]['zero_evidence']
        assert new[1][2]['conversion_exact'] == new[1][2]['conversion_rounded'] == 0
    else:
        assert new[:2] == ('STOP', failure.upper())
