"""Exact initial envelopes with counted work and independent flat-source truth."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
from itertools import product
import sys
import weakref

import pytest

from pgm.algorithms.structural import conditional_bounds as C


def factor(scope, values):
    return dict(scope=tuple(scope), values=list(map(F, values)))


def star(k, neighbor_cards):
    cards = [k, *neighbor_cards]
    factors = [factor((0,), [F(2*a + 3, a + 1) for a in range(k)])]
    for u, card in enumerate(neighbor_cards, 1):
        # Alternating source axes; a second occurrence must multiply, not
        # replace, the edge. Neighbor unaries cancel from conditional odds.
        scope = (u, 0) if u % 2 else (0, u)
        factors.append(factor(scope, [F(i + 2, i % 3 + 1)
                                      for i in range(k*card)]))
        factors.append(factor((0, u), [F(i % 5 + 1, i % 2 + 1)
                                       for i in range(k*card)]))
        factors.append(factor((u,), [a + 2 for a in range(card)]))
    return dict(cards=cards, evidence={}, factors=factors)


def mixed_source():
    model = star(3, [2, 3])
    model['cards'] += [2, 2]
    model['evidence'] = {3: 1}
    model['factors'] += [factor((0,), [1, 0, 1]),
                         factor((3, 2, 0), range(1, 19)),
                         factor((), [F(7, 13)])]
    # Variable4 is an unrelated factorless component.
    return model


def weight(model, assignment):
    if any(assignment[v] != a for v, a in model['evidence'].items()):
        return F(0)
    out = F(1)
    for occurrence in model['factors']:
        offset = 0
        for v in occurrence['scope']:
            offset = offset * model['cards'][v] + assignment[v]
        out *= occurrence['values'][offset]
    return out


def independent_initial(model, v):
    """Optimize odds over complete source assignments, without prepared edges."""
    assignments = list(product(*(range(k) for k in model['cards'])))
    joint = {x: weight(model, x) for x in assignments}
    mass = sum(joint.values(), F(0))
    assert mass > 0
    support = [a for a in range(model['cards'][v])
               if any(x[v] == a and w > 0 for x, w in joint.items())]
    lower, upper, truth = [], [], []
    for a in support:
        min_sum = max_sum = F(0)
        for c in support:
            ratios = []
            for x, denominator in joint.items():
                if x[v] != a or not denominator:
                    continue
                y = list(x); y[v] = c
                ratios.append(joint[tuple(y)] / denominator)
            assert ratios and min(ratios) > 0
            min_sum += min(ratios); max_sum += max(ratios)
        lower.append(1 / max_sum); upper.append(1 / min_sum)
        truth.append(sum((w for x, w in joint.items() if x[v] == a), F(0)) / mass)
    return support, (lower, upper), truth


class CountedBudget(C._Budget):
    def __init__(self, *, max_entries=C.MAX_ENTRIES, max_bits=C.MAX_BITS):
        super().__init__(None, 64 << 20, max_bits, max_entries)
        self.counts = Counter()
        self.matrices = []

    def _admit(self, a, b, kind):
        super()._admit(a, b, kind)
        self.counts[kind] += 1

    def matrix(self, n, m):
        self.matrices.append((n, m))
        return super().matrix(n, m)


def prepare(model):
    return C._prepare(model, CountedBudget())


def previous_initial(m, v, budget):
    # The cheap-extrema implementation immediately preceding symmetry reuse.
    lower, upper, discarded = C._products(m, v, budget, collect_extremes=False)
    assert discarded == {}
    budget.allocate(128 + 16 * len(lower))
    return ([budget.hold(budget.div(C.ONE, budget.sum(row))) for row in upper],
            [budget.hold(budget.div(C.ONE, budget.sum(row))) for row in lower])


@pytest.mark.parametrize('k,neighbor_cards', [
    (1, [2]), (2, [1]), (2, [2, 3]), (3, [2, 3]), (4, [3, 2, 2]),
])
def test_actual_admitted_primitives_match_declared_counts(k, neighbor_cards):
    model = star(k, neighbor_cards); m = prepare(model)
    old, new = CountedBudget(), CountedBudget()
    expected = previous_initial(m, 0, old)
    actual = C._initial(m, 0, new)
    degree, total, pairs = len(neighbor_cards), sum(neighbor_cards), k*(k-1)//2
    assert old.counts == Counter(div=k*k*(1+total) + 2*k,
                                 cmp=2*k*k*(total-degree), mul=2*degree*k*k, add=2*k*k)
    assert new.counts == Counter(div=pairs*(3+total) + 2*k,
                                 cmp=2*pairs*(total-degree), mul=2*degree*pairs, add=2*k*k)
    assert old.operations == 3*k*k*(1+total) + 2*k
    assert new.operations == 3*pairs*(1+total) + 2*k*k + 2*k
    assert new.operations < old.operations
    assert old.matrices == new.matrices == [(k, k), (k, k)]
    support, oracle, truth = independent_initial(model, 0)
    assert support == m[3][0] and actual == expected == oracle
    assert all(lo <= p <= hi for lo, p, hi in zip(actual[0], truth, actual[1]))


@pytest.mark.parametrize('values', [[1], [2, 3], [2, 0, 5, 7], [F(1, 7), F(9, 11), F(3, 5)]])
def test_isolated_unary_normalizes_once_without_quadratic_storage(values):
    model = dict(cards=[len(values), 2], evidence={},
                 factors=[factor((0,), values), factor((1,), [3, 5])])
    m = prepare(model); k = len(m[3][0])
    old, new = CountedBudget(), CountedBudget(max_entries=0)
    expected, actual = previous_initial(m, 0, old), C._initial(m, 0, new)
    support, oracle, truth = independent_initial(model, 0)
    assert support == m[3][0] and actual == expected == oracle == (truth, truth)
    assert actual[0] is not actual[1]
    assert new.counts == dict(add=k, div=k)
    assert new.operations == 2*k < old.operations == 3*k*k + 2*k
    assert new.matrices == [] and new.entries == 0
    assert old.matrices == [(k, k), (k, k)]


def test_changed_intermediate_bits_fall_back_to_the_original_exact_quarters():
    model = dict(cards=[4], evidence={}, factors=[factor((0,), [31]*4)])
    m = prepare(model)
    # The old first ratio admits 31/31 at six bits; the conservative add
    # admission for 0+31 needs seven. Exact endpoint equality does not imply
    # equality of fast-path refusal sets, so the bounded original path is used.
    old = previous_initial(m, 0, CountedBudget(max_bits=6))
    assert old == ([F(1, 4)]*4, [F(1, 4)]*4)
    with pytest.raises(C.Refused) as error:
        C._initial_reciprocal(m, 0, CountedBudget(max_bits=6))
    assert error.value.kind == 'BITS'
    assert C._initial(m, 0, CountedBudget(max_bits=6)) == old
    assert C._initial(m, 0, CountedBudget()) == old


@pytest.mark.parametrize('v', [0, 1, 2, 4])
def test_mixed_axes_duplicate_edges_evidence_and_support_match_flat_oracle(v):
    model = mixed_source(); before = deepcopy(model); m = prepare(model)
    old, new = CountedBudget(), CountedBudget()
    actual = C._initial(m, v, new)
    support, expected, truth = independent_initial(model, v)
    assert model == before and support == m[3][v]
    assert actual == previous_initial(m, v, old) == expected
    assert new.operations < old.operations
    assert all(lo <= p <= hi for lo, p, hi in zip(actual[0], truth, actual[1]))


@pytest.mark.parametrize('kind', ['BITS', 'MEMORY', 'DEADLINE'])
def test_reverse_reciprocals_use_the_same_rational_resource_guards(kind):
    m = prepare(star(2, [2]))
    class StopAtReverse(CountedBudget):
        reached = False
        def _admit(self, a, b, operation):
            # Unary and two pair ratios have already completed, as have both
            # accumulated products. The next division is a reverse odds entry.
            if not self.reached and operation == 'div' and self.counts['div'] == 3:
                self.reached = True
                assert a == C.ONE and self.counts['mul'] == 2
                if kind == 'BITS': self.max_bits = 0
                elif kind == 'MEMORY': self.cap = self.live
                else: self.deadline = 0.
            return super()._admit(a, b, operation)
    budget = StopAtReverse()
    with pytest.raises(C.Refused) as error:
        C._initial(m, 0, budget)
    assert budget.reached and error.value.kind == kind


@pytest.mark.parametrize('kind', ['BITS', 'MEMORY', 'DEADLINE'])
def test_later_arithmetic_refusal_retains_only_completed_owned_rows(monkeypatch, kind):
    model = star(3, [2]); before = deepcopy(model)
    reference = C.solve(model, [(1, 0)], max_passes=0, epsilon=F(1, 10**12))
    original = C._initial; reached = []
    def guarded(m, v, budget):
        reached.append(v)
        if len(reached) == 2:
            if kind == 'BITS': budget.max_bits = 0
            elif kind == 'MEMORY': budget.cap = budget.live
            else: budget.deadline = 0.
        return original(m, v, budget)
    monkeypatch.setattr(C, '_initial', guarded)
    result = C.solve(model, max_passes=0, epsilon=F(1, 10**12))
    assert reached == [1, 0] and result['status'] == kind
    assert result['bounds'] == reference['bounds'] and set(result['bounds']) == {1}
    assert result['positive_mass_witness'] and model == before
    assert result['stats']['ledger_identity'] and result['stats']['workspace_live_bytes'] == 0
    assert result['stats']['ledger_live_bytes'] == result['stats']['retained_output_bytes'] > 0


@pytest.mark.parametrize('kind', ['BITS', 'MEMORY', 'DEADLINE'])
def test_isolated_normalization_refusal_cannot_commit_a_partial_row(monkeypatch, kind):
    model = dict(cards=[2, 3], evidence={},
                 factors=[factor((0,), [2, 3]), factor((1,), [5, 7, 11])])
    original = C._initial; calls = []; divided = []
    def guarded(m, v, budget):
        calls.append(v)
        if v == 1:
            divide = budget.div
            def stop_division(a, mass):
                if not divided:
                    divided.append((a, mass))
                    assert mass == 23  # The complete unary sum was admitted first.
                    if kind == 'BITS': budget.max_bits = 0
                    elif kind == 'MEMORY': budget.cap = budget.live
                    else: budget.deadline = 0.
                return divide(a, mass)
            monkeypatch.setattr(budget, 'div', stop_division)
        return original(m, v, budget)
    monkeypatch.setattr(C, '_initial', guarded)
    result = C.solve(model, max_passes=0, epsilon=F(1, 10**12))
    assert calls == [0, 1] and divided == [(F(5), F(23))]
    assert result['status'] == kind
    assert result['bounds'] == {0: [(F(2, 5), F(2, 5)), (F(3, 5), F(3, 5))]}
    assert result['stats']['initial_variables'] == 1
    assert result['positive_mass_witness'] and result['stats']['ledger_identity']
    assert result['stats']['workspace_live_bytes'] == 0
    assert result['stats']['ledger_live_bytes'] == result['stats']['retained_output_bytes'] > 0


def test_bits_retry_releases_dead_fast_frame_but_keeps_work_and_peak_charges(monkeypatch):
    m = prepare(star(2, [2])); sentinel = []
    class Matrix(list):
        pass
    class FailedReverse(CountedBudget):
        failed = False
        rollback = None
        def matrix(self, n, size):
            matrix = Matrix(super().matrix(n, size))
            if not self.failed:
                sentinel.append(weakref.ref(matrix))
            return matrix
        def _admit(self, a, b, operation):
            if not self.failed and operation == 'div' and self.counts['div'] == 3:
                self.failed = True
                assert a == C.ONE and self.counts['mul'] == 2
                self.trial = self.operations, self.polls, self.peak, self.peak_entries
                raise C.Refused('BITS', 'controlled reciprocal admission refusal')
            return super()._admit(a, b, operation)
        def release_to(self, mark):
            assert self.failed and sys.exc_info() == (None, None, None)
            assert len(sentinel) == 2 and all(ref() is None for ref in sentinel)
            super().release_to(mark)
            self.rollback = self.live, self.entries
            assert self.operations == self.trial[0]
            assert self.polls >= self.trial[1]
            assert (self.peak, self.peak_entries) == self.trial[2:]
    budget = FailedReverse(); budget.allocate(4096, 3); mark = budget.mark()
    original = C._products; retries = []
    def observe(m, v, b, *, collect_extremes=True):
        retries.append(v)
        assert not collect_extremes and b is budget
        assert b.rollback == mark == b.mark()
        assert b.polls > b.trial[1] and b.deadline is None
        return original(m, v, b, collect_extremes=collect_extremes)
    monkeypatch.setattr(C, '_products', observe)
    actual = C._initial(m, 0, budget)
    reference = CountedBudget(); reference.allocate(4096, 3)
    # Bypass the observer only for the independent legacy cost/ownership run.
    monkeypatch.setattr(C, '_products', original)
    expected = previous_initial(m, 0, reference)
    assert actual == expected and retries == [0]
    assert budget.mark() == reference.mark()
    assert budget.operations == budget.trial[0] + reference.operations
    assert budget.peak >= budget.trial[2] and budget.peak >= reference.peak
    assert budget.peak_entries >= budget.trial[3]


@pytest.mark.parametrize('kind', ['MEMORY', 'DEADLINE'])
def test_nonbit_initial_refusals_never_retry_products(monkeypatch, kind):
    m = prepare(star(2, [2])); budget = CountedBudget()
    if kind == 'MEMORY': budget.cap = 0
    else: budget.deadline = 0.
    monkeypatch.setattr(C, '_products', lambda *a, **k: pytest.fail('nonbit retry'))
    with pytest.raises(C.Refused) as error:
        C._initial(m, 0, budget)
    assert error.value.kind == kind


def test_bit_retry_polls_the_same_deadline_before_legacy_allocation(monkeypatch):
    model = dict(cards=[4], evidence={}, factors=[factor((0,), [31]*4)])
    m = prepare(model); clock = [0.]
    monkeypatch.setattr(C.time, 'monotonic', lambda: clock[0])
    budget = CountedBudget(max_bits=6); budget.deadline = 5.
    release = budget.release_to; marks = []
    def expire(mark):
        marks.append(mark); release(mark); clock[0] = 5.
    monkeypatch.setattr(budget, 'release_to', expire)
    monkeypatch.setattr(C, '_products', lambda *a, **k: pytest.fail('expired retry'))
    with pytest.raises(C.Refused) as error:
        C._initial(m, 0, budget)
    assert error.value.kind == 'DEADLINE' and budget.deadline == 5.
    assert marks == [(0, 0)] and budget.mark() == (0, 0)
    assert budget.peak > 0 and budget.polls > 0


@pytest.mark.parametrize('expire', [False, True])
def test_real_bits_fallback_preserves_an_earlier_owned_row(monkeypatch, expire):
    model = dict(cards=[2, 4], evidence={},
                 factors=[factor((0,), [1, 1]), factor((1,), [31]*4)])
    clock = [0.]; retries = []; rollbacks = []
    monkeypatch.setattr(C.time, 'monotonic', lambda: clock[0])
    release, products = C._Budget.release_to, C._products
    def observe_release(budget, mark):
        release(budget, mark)
        rollbacks.append(mark)
        assert mark[0] > 0 and mark[1] > 0
        if expire: clock[0] = 5.
    def observe_products(m, v, budget, *, collect_extremes=True):
        retries.append(v)
        assert v == 1 and not collect_extremes and budget.deadline == 5.
        return products(m, v, budget, collect_extremes=collect_extremes)
    monkeypatch.setattr(C._Budget, 'release_to', observe_release)
    monkeypatch.setattr(C, '_products', observe_products)
    result = C.solve(model, deadline=5., max_passes=0, max_bits=6, epsilon=F(1, 4))
    expected = {0: [(F(1, 2), F(1, 2))]*2}
    if not expire: expected[1] = [(F(1, 4), F(1, 4))]*4
    assert len(rollbacks) == 1 and retries == ([] if expire else [1])
    assert result['bounds'] == expected
    assert result['status'] == ('DEADLINE' if expire else 'BOUNDS')
    assert result['stats']['initial_variables'] == (1 if expire else 2)
    assert result['positive_mass_witness'] and result['stats']['ledger_identity']
    assert result['stats']['workspace_live_bytes'] == 0
    assert result['stats']['ledger_live_bytes'] == result['stats']['retained_output_bytes'] > 0


@pytest.mark.parametrize('extra,status', [
    (factor((2,), [0, 0]), 'ZERO_EVIDENCE'),
    (factor((), [0]), 'ZERO_EVIDENCE'),
    (factor((0, 2), [1, 0, 1, 1]), 'INELIGIBLE'),
])
def test_unrelated_global_support_refusals_precede_isolated_normalization(monkeypatch, extra, status):
    model = dict(cards=[2, 2, 2], evidence={},
                 factors=[factor((1,), [2, 3]), extra])
    monkeypatch.setattr(C, '_initial', lambda *a: pytest.fail('global support was not proved'))
    result = C.solve(model, [(1, 0)], max_passes=0)
    assert result['status'] == status and result['bounds'] == {}
    assert not result['positive_mass_witness'] and result['stats']['ledger_identity']
