"""Independent structural and exact-arithmetic checks of demanded bucket work."""
from dataclasses import FrozenInstanceError
from fractions import Fraction
from itertools import product
import json

import pytest

from pgm.planning.computation import (
    PlanRefused, ancestor_closure, compile_bucket_program,
)


SCOPES = ((0, 2), (1, 2), (2, 3), (4,))
CARDS = (2, 2, 2, 2, 2)
ORDER = (0, 1, 2, 3, 4)


def make(targets=(0,), **kwargs):
    return compile_bucket_program(SCOPES, CARDS, ORDER, targets, **kwargs)


def test_forward_tape_preserves_occurrences_bucket_order_and_all_roots():
    p = make()
    assert [s.input_ids for s in p.steps] == [(0,), (1,), (2, 4, 5), (6,), (3,)]
    assert [s.output_id for s in p.steps] == [4, 5, 6, 7, 8]
    assert [s.union for s in p.steps] == [(0, 2), (1, 2), (2, 3), (3,), (4,)]
    assert p.roots == (7, 8)
    assert p.consumer_ids == (4, 5, 6, 8, 6, 6, 7, None, None)
    assert p.source_scopes == SCOPES
    assert p.needed_steps == frozenset((0, 2, 3))
    assert p.needed_message_ids == frozenset((4, 6, 7))
    assert p.requested_steps == frozenset((0,))
    assert p.required_roots == frozenset((7,))


def test_unrequested_branch_forward_work_remains_global():
    p = make()
    w = p.work_counts
    assert w["forward_buckets"] == w["full_reverse_buckets"] == 5
    assert w["forward_bag_volume"] == w["full_reverse_bag_volume"] == 16
    assert w["reverse_buckets"] == 3
    assert w["reverse_bag_volume"] == 10
    assert w["numerator_bag_volume"] == 4
    assert w["message_adjoint_count"] == 2
    assert w["message_adjoint_bag_volume"] == 6
    assert w["full_message_adjoint_count"] == 3
    assert w["root_count"] == 2 and w["required_root_count"] == 1


def test_all_queries_and_empty_queries_are_endpoints_of_same_forward_tape():
    full, empty = make(None), make(())
    assert full.steps == empty.steps
    assert full.roots == empty.roots
    assert full.needed_steps == frozenset(range(5))
    assert empty.needed_steps == empty.required_roots == frozenset()
    assert empty.work_counts["forward_bag_volume"] == full.work_counts["forward_bag_volume"]
    assert empty.work_counts["reverse_bag_volume"] == 0


@pytest.mark.parametrize("smaller,larger", [
    ((), (0,)), ((0,), (0, 1)), ((0, 4), ORDER), ((2,), (0, 2, 4)),
])
def test_fixed_tape_demand_and_nonnegative_work_are_monotone(smaller, larger):
    a, b = make(smaller), make(larger)
    assert a.steps == b.steps
    assert a.needed_steps <= b.needed_steps
    assert a.needed_message_ids <= b.needed_message_ids
    assert a.requested_steps <= b.requested_steps
    for key in a.work_counts:
        assert a.work_counts[key] <= b.work_counts[key]


def test_duplicate_factors_are_distinct_operands_and_scalars_remain_roots():
    p = compile_bucket_program(((0, 1), (0, 1), (), (1,)), (2, 3), (0, 1), (0,))
    assert p.steps[0].input_ids == (0, 1)
    assert p.steps[1].input_ids == (3, 4)
    assert p.roots == (2, 5)
    assert p.required_roots == frozenset((5,))


def test_empty_buckets_are_skipped_without_changing_message_ids():
    p = compile_bucket_program(((1,),), (2, 3, 2), (0, 1, 2), (0, 1, 2))
    assert len(p.steps) == 1
    assert (p.steps[0].index, p.steps[0].order_index, p.steps[0].var) == (0, 1, 1)
    assert p.steps[0].output_id == 1
    assert p.requested_steps == frozenset((0,))


def test_boundary_roots_are_retained_and_external_targets_are_not_invented():
    p = compile_bucket_program(((0, 2), (1, 2), (2,)), CARDS, (0, 1),
                               (0, 2, 4), retained_scope=(2,))
    assert p.roots == (2, 3, 4)
    assert all(p.steps[tid - 3].output_scope == (2,) for tid in p.roots if tid >= 3)
    assert p.targets == (0,)
    assert p.required_roots == frozenset((3,))


def test_variable_cards_and_original_scope_order_are_bound():
    p = compile_bucket_program(((2, 0), (1, 2)), (2, 3, 4), (0, 1, 2), (0,))
    assert p.source_scopes[0] == (2, 0)
    assert p.steps[0].union == (0, 2)
    assert p.steps[0].volume == 8
    other = compile_bucket_program(((2, 0), (1, 2)), (3, 3, 4), (0, 1, 2), (0,))
    assert p.fingerprint != other.fingerprint


def test_program_immutable_and_detached_from_callers():
    scopes, order, targets = [list(s) for s in SCOPES], list(ORDER), [0]
    p = compile_bucket_program(scopes, CARDS, order, targets)
    scopes[0].append(4)
    order.reverse()
    targets.append(4)
    assert p.source_scopes == SCOPES and p.order == ORDER and p.targets == (0,)
    with pytest.raises(FrozenInstanceError):
        p.roots = ()
    with pytest.raises(TypeError):
        p.work_counts["forward_buckets"] = 0
    with pytest.raises(FrozenInstanceError):
        p.steps[0].var = 4


def test_records_are_json_serializable_and_fingerprint_stable():
    p = make()
    record = json.loads(json.dumps(p.record(include_tape=True), sort_keys=True))
    assert record["fingerprint"] == make().fingerprint
    assert record["steps"][0]["input_ids"] == [0]
    assert record["full_forward_retained"]
    assert record["global_mass_retained"] and record["normalization_retained"]
    assert make((0, 1)).fingerprint != p.fingerprint


@pytest.mark.parametrize("kwargs", [
    dict(source_scopes=((0, 0),), cards=(2,), order=(0,)),
    dict(source_scopes=((0,),), cards=(2,), order=(0, 0)),
    dict(source_scopes=((0,),), cards=(0,), order=(0,)),
    dict(source_scopes=((2,),), cards=(2,), order=(2,)),
    dict(source_scopes=((0,),), cards=(2,), order=(), retained_scope=()),
    dict(source_scopes=((0,),), cards=(2,), order=(0,), retained_scope=(0,)),
    dict(source_scopes=((True,),), cards=(2, 2), order=(1,)),
    dict(source_scopes=iter(((0,),)), cards=(2,), order=(0,)),
])
def test_invalid_tape_is_refused_before_execution(kwargs):
    with pytest.raises(PlanRefused, match="INVALID_PLAN"):
        compile_bucket_program(**kwargs)


def test_expired_entry_is_checked_before_input_traversal():
    class Poison(tuple):
        def __len__(self):
            raise AssertionError("expired construction touched input")
    with pytest.raises(PlanRefused, match="DEADLINE"):
        compile_bucket_program(Poison(), (), (), deadline=3, clock=lambda: 3)


def test_memory_is_admitted_before_copying_source_scopes():
    class Poison(tuple):
        def __iter__(self):
            raise AssertionError("unadmitted construction copied inputs")
    with pytest.raises(PlanRefused, match="MEMORY"):
        compile_bucket_program(Poison(((0,),)), (2,), (0,), byte_cap=1000)


def test_injected_clock_polls_inside_compilation_and_last_return():
    count = 0

    def clock():
        nonlocal count
        count += 1
        return 2 if count == 17 else 0

    with pytest.raises(PlanRefused, match="DEADLINE"):
        make(deadline=1, clock=clock)
    assert count == 17
    ticks = []
    make(guard=lambda: ticks.append(1))
    assert len(ticks) > len(ORDER)


def test_finite_deadline_requires_injected_time_domain():
    with pytest.raises(PlanRefused, match="INVALID_PLAN"):
        make(deadline=20)
    assert make(deadline=20, guard=lambda: None).steps
    with pytest.raises(PlanRefused, match="INVALID_PLAN"):
        make(deadline=-float("inf"))
    with pytest.raises(PlanRefused, match="DEADLINE"):
        make(deadline=-float("inf"), clock=lambda: 0)


def test_metadata_charge_is_a_hard_construction_boundary():
    p = make()
    assert make(byte_cap=p.metadata_bytes).metadata_bytes == p.metadata_bytes
    with pytest.raises(PlanRefused, match="MEMORY"):
        make(byte_cap=p.metadata_bytes - 1)


def test_volume_growth_is_refused_before_oversized_multiply():
    with pytest.raises(PlanRefused, match="FORECAST"):
        compile_bucket_program(((0, 1),), (1 << 40, 1 << 40), (0, 1), (0,))


def test_ancestor_helper_checks_unknown_nodes_cycles_and_polling():
    polls = []
    assert ancestor_closure({0: 2, 1: 2, 2: None}, (0,), poll=lambda: polls.append(1)) == frozenset((0, 2))
    assert len(polls) >= 3
    with pytest.raises(ValueError, match="unknown"):
        ancestor_closure({0: None}, (1,))
    with pytest.raises(ValueError, match="unknown"):
        ancestor_closure({0: 1}, (0,))
    with pytest.raises(ValueError, match="cyclic"):
        ancestor_closure({0: 1, 1: 0}, (0,))


def _states(scope):
    return product(*(range(CARDS[v]) for v in scope))


def _value(table, assignment):
    scope, data = table
    return data[tuple(assignment[v] for v in scope)]


def _exact_reference(program, zero_isolated=False):
    """Independent scalar-rational tape execution; no production tensor code."""
    tensors = {}
    for tid, scope in enumerate(program.source_scopes):
        tensors[tid] = (scope, {state: Fraction(0 if zero_isolated and scope == (4,)
                                               else (tid + 1) + sum(state))
                               for state in _states(scope)})
    for step in program.steps:
        data = {state: Fraction(0) for state in _states(step.output_scope)}
        for state in _states(step.union):
            a = dict(zip(step.union, state))
            val = Fraction(1)
            for tid in step.input_ids:
                val *= _value(tensors[tid], a)
            data[tuple(a[v] for v in step.output_scope)] += val
        tensors[step.output_id] = (step.output_scope, data)
    z = Fraction(1)
    for root in program.roots:
        z *= tensors[root][1][()]
    adjoints = {}
    for root in program.required_roots:
        value = Fraction(1)
        for other in program.roots:
            if other != root:
                value *= tensors[other][1][()]
        adjoints[root] = ((), {(): value})
    numerators = {}
    for step in reversed(program.steps):
        if step.index not in program.needed_steps:
            continue
        if step.index in program.requested_steps:
            numerators[step.var] = [Fraction(0)] * CARDS[step.var]
        children = [tid for tid in step.input_ids if tid in program.needed_message_ids]
        for child in children:
            scope = tensors[child][0]
            adjoints[child] = (scope, {state: Fraction(0) for state in _states(scope)})
        for state in _states(step.union):
            a = dict(zip(step.union, state))
            d = _value(adjoints[step.output_id], a)
            factors = [_value(tensors[tid], a) for tid in step.input_ids]
            if step.var in numerators:
                value = d
                for f in factors:
                    value *= f
                numerators[step.var][a[step.var]] += value
            for child in children:
                value = d
                for tid, f in zip(step.input_ids, factors):
                    if tid != child:
                        value *= f
                scope, data = adjoints[child]
                data[tuple(a[v] for v in scope)] += value
    return z, numerators


@pytest.mark.parametrize("targets", [(), (0,), (1,), (0, 1), (2,), (4,), (0, 4), ORDER])
@pytest.mark.parametrize("zero_isolated", [False, True])
def test_exact_adjoint_identity_including_zero_disconnected_mass(targets, zero_isolated):
    z, subset = _exact_reference(make(targets), zero_isolated)
    full_z, full = _exact_reference(make(None), zero_isolated)
    assert z == full_z
    assert subset == {v: full[v] for v in targets}
    # Direct original-factor enumeration, independent of the compiler's tape.
    truth_z = Fraction(0)
    truth = {v: [Fraction(0)] * CARDS[v] for v in targets}
    for state in _states(ORDER):
        value = Fraction(1)
        for tid, scope in enumerate(SCOPES):
            value *= Fraction(0 if zero_isolated and scope == (4,)
                              else tid + 1 + sum(state[v] for v in scope))
        truth_z += value
        for v in targets:
            truth[v][state[v]] += value
    assert z == truth_z and subset == truth
    for values in subset.values():
        assert sum(values) == z
    if zero_isolated:
        assert z == 0
    else:
        assert z > 0
