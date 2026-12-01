"""Source-derived recovery arithmetic: no solver or numerical rate model."""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from pgm.algorithms.block import recovery_work as W
from pgm.planning.computation import compile_bucket_program


def factor(scope, facs):
    # Numerical mantissas are deliberately absent. The owner supplies the
    # positivity/binding proof; these helpers inspect the physical layout only.
    return SimpleNamespace(scope=tuple(scope), facs=frozenset(facs))


def chain(n=16, d=2, b=2, targets=None):
    cards = (d,) * n + (b,)
    source = [factor((0,), {0})]
    source += [factor((i, i + 1), {i + 1}) for i in range(n - 1)]
    source.append(factor((n - 1, n), {n}))
    live, trace = list(source), []
    for v in range(n):
        trace.append(list(live))
        bucket = [f for f in live if v in f.scope]
        union = set().union(*(set(f.scope) for f in bucket))
        provenance = frozenset().union(*(f.facs for f in bucket))
        live = [f for f in live if v not in f.scope]
        live.append(factor(sorted(union - {v}), provenance))
    assert len(live) == 1 and live[0].scope == (n,)
    block = SimpleNamespace(scope=(n,), interior=tuple(range(n)), facs=live[0].facs)
    chosen = tuple(range(n)) if targets is None else tuple(targets)
    program = compile_bucket_program(
        [tuple(v for v in f.scope if v != n) for f in source],
        cards, tuple(range(n)), chosen)
    return cards, block, trace, tuple(range(n)), dict(enumerate(range(n))), program


def estimates(n=16, d=2, b=2, targets=None):
    cards, block, trace, order, rank, program = chain(n, d, b, targets)
    chosen = tuple(range(n)) if targets is None else targets
    return (W.legacy_work(block, chosen, cards, trace, order, rank),
            W.shared_work(program, cards, b))


def test_nontrivial_all_query_chain_counts_actual_operation_shapes():
    legacy, shared = estimates()
    # Retained-query replays are triangular; the shared kernel still pays for
    # all source rescaling, forward mass, root seeds, reverse rebuilds and
    # derivative rescaling. These constants are independently derived from
    # the actual source's ordered broadcast expressions, not program metadata.
    assert legacy['primary_counts'] == dict(mul=1632, reduction_add=480, div=0, ldexp=152)
    assert shared['primary_counts'] == dict(mul=868, reduction_add=178, div=64, ldexp=64)
    assert legacy['auxiliary_counts']['rescale_entries'] == 544
    assert legacy['auxiliary_counts']['rescale_calls'] == 136
    assert 0 < legacy['auxiliary_counts']['replay_array_reserve_bytes'] < 1 << 16
    assert 'excludes retained trace' in legacy['replay_array_reserve_scope']
    assert shared['auxiliary_counts']['rescale_entries'] == 254
    assert shared['auxiliary_counts']['rescale_calls'] == 50
    assert shared['auxiliary_counts']['rescale_rows'] == 100
    assert shared['auxiliary_counts']['exponent_float_add_sub'] == 292
    assert shared['auxiliary_counts']['source_copy_entries'] == 128
    assert shared['auxiliary_counts']['child_adjoints'] == 15
    assert shared['auxiliary_counts']['forward_steps'] == 16
    assert shared['auxiliary_counts']['reverse_steps'] == 16
    assert shared['primary_counts']['mul'] < legacy['primary_counts']['mul']
    assert shared['primary_counts']['reduction_add'] < legacy['primary_counts']['reduction_add']
    # More construction divisions are visible, not hidden by the advantage in
    # primary value products/reductions. No complete automatic cost is claimed.
    assert shared['primary_counts']['div'] > legacy['primary_counts']['div']
    for result in (legacy, shared):
        assert result['complete_model'] is False
        assert result['unit_cost'] is None
        assert result['comparison_limits']
        assert result['declared_primary_cost'] == sum(result['primary_counts'].values())
        assert result['primary_unit_weights'] == {k: 1 for k in W.PRIMARY_CATEGORIES}


@pytest.mark.parametrize('n,d,b', [(2, 2, 2), (4, 3, 5), (9, 2, 3), (16, 3, 2)])
def test_chain_closed_forms_include_nonbinary_interiors_and_boundary(n, d, b):
    legacy, shared = estimates(n, d, b)
    t = (n - 1) * (n - 2) // 2
    assert legacy['primary_counts'] == dict(
        mul=t * (d**3 + d**2) + (n - 1) * d**2 * b + (4*n - 1) * d*b,
        reduction_add=t*d*d*(d - 1) + (n - 1)*d*b*(d - 1),
        div=0, ldexp=t + 3*n - 1)
    assert shared['primary_counts'] == dict(
        mul=b*((6*n - 7)*d*d + (2*n + 5)*d + 4),
        reduction_add=b*((3*n - 4)*d + 1)*(d - 1),
        div=n*d*b, ldexp=n*d*b)


def test_last_single_query_preserves_smaller_legacy_work():
    legacy, shared = estimates(targets=(15,))
    assert legacy['primary_counts'] == dict(mul=12, reduction_add=0, div=0, ldexp=2)
    assert shared['primary_counts'] == dict(mul=332, reduction_add=62, div=4, ldexp=4)
    assert legacy['auxiliary_counts']['replay_eliminations'] == 0
    assert shared['auxiliary_counts']['forward_steps'] == 16
    assert shared['auxiliary_counts']['reverse_steps'] == 1
    assert shared['auxiliary_counts']['child_adjoints'] == 0
    assert legacy['declared_primary_cost'] < shared['declared_primary_cost']


def test_no_interior_demand_is_no_recovery_not_an_omitted_global_mass_check():
    legacy, shared = estimates(targets=())
    for result in (legacy, shared):
        assert result['primary_counts'] == {key: 0 for key in W.PRIMARY_CATEGORIES}
        assert result['unit_cost'] == 0 and result['complete_model'] is True
        assert result['auxiliary_counts'] == {}
    # No trace is inspected to decide not to recover an interior coordinate.
    block = SimpleNamespace(interior=(0,))
    assert W.legacy_work(block, (), (2,), None, None, None)['unit_cost'] == 0


def test_broadcast_prefix_volume_is_not_full_union_times_product_count():
    cards = (2, 3, 5)
    factors = [factor((0,), {0}), factor((0, 1), {1}), factor((0, 2), {2})]
    block = SimpleNamespace(interior=(0,), scope=(1, 2), facs=frozenset(range(3)))
    actual = W.legacy_work(block, (0,), cards, [factors], [0], {0: 0})
    # The first multiplication has six entries, the second thirty; final
    # rescaling and alignment each have thirty. A full-union proxy gives120.
    assert actual['primary_counts'] == dict(mul=96, reduction_add=0, div=0, ldexp=2)


def test_disconnected_and_original_scalar_roots_still_contribute_to_mass():
    program = compile_bucket_program([(0,), (1,), ()], (2, 3), (0, 1), (0,))
    actual = W.shared_work(program, (2, 3), 7)
    assert actual['primary_counts'] == dict(mul=147, reduction_add=21, div=14, ldexp=14)
    assert actual['auxiliary_counts']['forward_steps'] == 2
    assert actual['auxiliary_counts']['reverse_steps'] == 1
    assert actual['auxiliary_counts']['root_seeds'] == 1
    assert actual['auxiliary_counts']['source_copy_entries'] == 42


def test_boundary_stripped_program_accepts_full_global_cardinality_superset():
    # SharedBlock strips boundary variables from source scopes before compiling
    # its tape. The resulting program stores only referenced cardinalities;
    # the caller still owns the complete global cardinality tuple.
    program = compile_bucket_program([(0, 1), (1,)], (2, 3, 5, 7), (0, 1), (0,))
    assert dict(program.cards) == {0: 2, 1: 3}
    projected = W.shared_work(program, {0: 2, 1: 3}, 5)
    full = W.shared_work(program, (2, 3, 5, 7), 5)
    assert projected['primary_counts'] == full['primary_counts']
    assert projected['auxiliary_counts'] == full['auxiliary_counts']
    with pytest.raises(W.WorkRefused, match='cards'):
        W.shared_work(program, (2, 4, 5, 7), 5)
    incomplete = replace(program, cards=((0, 2),))
    with pytest.raises(W.WorkRefused, match='referenced cardinality'):
        W.shared_work(incomplete, (2, 3, 5, 7), 5)


def test_empty_bucket_skip_matches_the_existing_program_but_cannot_invent_output():
    program = compile_bucket_program([(0,)], (2, 3), (1, 0), (0,))
    result = W.shared_work(program, (2, 3), 1)
    assert result['auxiliary_counts']['forward_steps'] == 1
    missing = compile_bucket_program([(0,)], (2, 3), (1, 0), (1,))
    with pytest.raises(W.WorkRefused, match='no physical bucket'):
        W.shared_work(missing, (2, 3), 1)


@pytest.mark.parametrize('mutation', ['operand_order', 'demand_closure', 'roots', 'cards'])
def test_inconsistent_program_is_refused_not_discounted(mutation):
    cards, _, _, _, _, program = chain(3)
    if mutation == 'operand_order':
        first = replace(program.steps[0], input_ids=tuple(reversed(program.steps[0].input_ids)))
        program = replace(program, steps=(first,) + program.steps[1:])
    elif mutation == 'demand_closure':
        program = replace(program, needed_steps=frozenset())
    elif mutation == 'roots':
        program = replace(program, roots=())
    else:
        cards = (3,) + cards[1:]
    with pytest.raises(W.WorkRefused):
        W.shared_work(program, cards, 2)


def test_source_occurrences_and_replay_provenance_are_not_collapsed():
    cards = (2, 3)
    factors = [factor((0, 1), {0}), factor((0, 1), {1}), factor((0, 1), {2})]
    block = SimpleNamespace(interior=(0,), scope=(1,), facs=frozenset({0, 1}))
    result = W.legacy_work(block, (0,), cards, [factors], [0], {0: 0})
    assert result['primary_counts']['mul'] == 18  # one product + rescale + alignment
    block.facs = frozenset({0, 1, 2})
    repeated = W.legacy_work(block, (0,), cards, [factors], [0], {0: 0})
    assert repeated['primary_counts']['mul'] == 24


def test_invalid_trace_and_count_domain_refuse_before_a_fictitious_comparison():
    cards, block, trace, order, rank, program = chain(3)
    with pytest.raises(W.WorkRefused, match='retained trace'):
        W.legacy_work(block, (0,), cards, trace, order, {0: 1, 1: 1, 2: 2})
    with pytest.raises(W.WorkRefused, match='interior variables'):
        W.legacy_work(block, (0, 0), cards, trace, order, rank)
    with pytest.raises(W.WorkRefused, match='bound program'):
        W.shared_work(None, cards, 2)
    with pytest.raises(W.WorkRefused, match='positive integer'):
        W.shared_work(program, cards, True)
    with pytest.raises(W.WorkRefused, match='count domain'):
        W.shared_work(program, cards, 1 << 63)


def test_scope_inspection_has_a_bounded_refusal(monkeypatch):
    cards, block, trace, order, rank, _ = chain(3)
    monkeypatch.setattr(W, 'MAX_INSPECTION_ITEMS', 10)
    with pytest.raises(W.WorkRefused, match='inspection limit'):
        W.legacy_work(block, (0, 1, 2), cards, trace, order, rank)


@pytest.mark.parametrize('method', ['legacy', 'shared'])
def test_supplied_inspection_poll_interrupts_inside_scope_work(method):
    cards, block, trace, order, rank, program = chain(3)
    polls = []

    class Interrupted(Exception):
        pass

    def poll():
        polls.append(True)
        if len(polls) == 5:
            raise Interrupted('same absolute preparation deadline')

    with pytest.raises(Interrupted, match='absolute preparation deadline'):
        if method == 'legacy':
            W.legacy_work(block, (0, 1, 2), cards, trace, order, rank, poll=poll)
        else:
            W.shared_work(program, cards, 2, poll=poll)
    assert len(polls) == 5


@pytest.mark.parametrize('method', ['legacy', 'shared'])
def test_inspection_poll_is_checked_even_for_empty_recovery(method):
    cards, block, trace, order, rank, program = chain(3, targets=())
    polls = []
    poll = lambda: polls.append(True)
    if method == 'legacy':
        W.legacy_work(block, (), cards, trace, order, rank, poll=poll)
    else:
        W.shared_work(program, cards, 2, poll=poll)
    assert len(polls) >= 2  # entry and final record boundary both cooperate
