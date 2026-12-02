"""Indexed scope work preserves the frozen physical counts and owned bounds.

The reference below is the pre-indexed pure scope walker, preserved independently
of production. Only its test-local inspection cap is larger so the old cubic
walk can return an oracle at chain128. It imports no numerical executor and
never changes production limits, deadlines, samplers or cost weights. The
prospective indexed inspector has two separately bounded dimensions; its
combined admission is deliberately broader than the former single counter.
"""
from types import SimpleNamespace
from dataclasses import replace

import pytest

from pgm.algorithms.block import recovery_work as W
from pgm.algorithms.block import integrated as I
from pgm.algorithms.block import recovery_plan as R
from pgm.algorithms.quotient import coarse_envelope as CE
from pgm.planning import computation as C
from pgm.planning.computation import compile_bucket_program
from test_query_adaptive14_recovery_plan import fixture, prepare

REFERENCE_COMMIT = 'e8ee74bb41b55b4bf92880b2014e8dd8be205bd4'
REFERENCE_SOURCE_SHA256 = '5fc1725680b823eb44f130e95bef953f8f29b484d84be6e2a39e68657ad0eb8e'

from collections.abc import Mapping


SCHEMA = "recovery-scope-work-1"
PRIMARY_CATEGORIES = ("mul", "reduction_add", "div", "ldexp")
MAX_INSPECTION_ITEMS = 1 << 26  # TEST-ONLY frozen reference; production cap is never changed.
MAX_COUNT_BITS = 63
LIMITS = (
    "source gathering/boundary indexing and constructor copies are not fully priced",
    "value-dependent masks, checks and reduction implementations are not fully priced",
    "Python scope/tape/container work and exact error-envelope arithmetic are not priced",
    "chunk-dependent overhead and sampled lookup/division demand are not priced",
)


class WorkRefused(ValueError):
    def __init__(self, reason):
        self.kind = "WORK_COMPARISON"
        self.reason = reason
        super().__init__(reason)


class _Inspection:
    def __init__(self, cards, *, poll=None):
        self.visits = 0
        if poll is not None and not callable(poll):
            raise WorkRefused("inspection poll must be callable")
        self.poll = poll
        self.touch(0)
        self.cards = dict(cards) if isinstance(cards, Mapping) else dict(enumerate(cards))
        self.touch(len(self.cards))
        if any(type(v) is not int or v < 0 or type(c) is not int or c <= 0
               for v, c in self.cards.items()):
            raise WorkRefused("invalid cardinality map")

    def touch(self, count=1):
        if self.poll is not None:
            self.poll()
        self.visits += count
        if self.visits > MAX_INSPECTION_ITEMS:
            raise WorkRefused("scope inspection limit exceeded")

    def scope(self, raw):
        if not isinstance(raw, (tuple, list)):
            raise WorkRefused("scope must be an ordered sequence")
        self.touch(len(raw) + 1)
        scope = tuple(raw)
        if (any(type(v) is not int or v not in self.cards for v in scope)
                or tuple(sorted(set(scope))) != scope):
            raise WorkRefused("unsorted, repeated or unknown scope variable")
        return scope

    def volume(self, scope):
        self.touch(len(scope) + 1)
        value = 1
        for v in scope:
            value *= self.cards[v]
            if value.bit_length() > MAX_COUNT_BITS:
                raise WorkRefused("dense volume exceeds count domain")
        return value


def _record(method, primary, auxiliary, inspection, *, no_work=False):
    inspection.touch(0)
    primary_cost = sum(primary.values())
    if any(type(v) is not int or v < 0 or v.bit_length() > MAX_COUNT_BITS
           for v in (*primary.values(), *auxiliary.values(), primary_cost)):
        raise WorkRefused("summed work exceeds count domain")
    return dict(schema=SCHEMA, method=method, primary_counts=primary,
                auxiliary_counts=auxiliary,
                declared_primary_cost=primary_cost,
                primary_unit_weights={key: 1 for key in PRIMARY_CATEGORIES},
                unit_cost=0 if no_work else None, complete_model=no_work,
                comparison_limits=[] if no_work else list(LIMITS),
                assumptions=[] if no_work else ["completed execution", "strictly positive mantissas verified by caller"],
                inspection_visits=inspection.visits,
                meaning="derived scalar array-operation volumes, not measured instructions or seconds")


def _empty(method, inspection):
    return _record(method, {key: 0 for key in PRIMARY_CATEGORIES}, {}, inspection, no_work=True)


def _product(scopes, inspection):
    if not scopes:
        raise WorkRefused("empty numerical product is unsupported")
    union = set(scopes[0])
    count = 0
    for scope in scopes[1:]:
        inspection.touch(len(scope) + 1)
        union.update(scope)
        count += inspection.volume(union)
    return tuple(sorted(union)), count


def reference_legacy_work(block, targets, cards, trace_ft, trace_var, step_of, *, poll=None):
    """Count current per-target replay through aligned numerator storage.

    ``trace_ft`` is the actual retained FT snapshot sequence; provenance and
    input order follow recover_query_table_float exactly. Its numerical arrays
    are not inspected here. Unsupported layouts refuse rather than guessing.
    """
    inspect = _Inspection(cards, poll=poll)
    interior = tuple(block.interior)
    inspect.touch(len(interior))
    if len(set(interior)) != len(interior):
        raise WorkRefused("aliased or repeated interior variables")
    chosen = interior if targets is None else tuple(targets)
    if (any(type(v) is not int or v not in interior for v in chosen)
            or len(set(chosen)) != len(chosen)):
        raise WorkRefused("targets must be distinct block interior variables")
    if not chosen:
        return _empty("legacy_aligned_numerators", inspect)
    boundary = inspect.scope(block.scope)
    if set(boundary).intersection(interior):
        raise WorkRefused("boundary and interior overlap")
    indices = {}
    for v in interior:
        index = step_of.get(v)
        if (type(index) is not int or index < 0 or index >= len(trace_ft)
                or index >= len(trace_var) or trace_var[index] != v):
            raise WorkRefused("interior does not bind to the retained trace")
        indices[v] = index
    if len(set(indices.values())) != len(indices):
        raise WorkRefused("multiple interior variables share a trace step")
    p = {key: 0 for key in PRIMARY_CATEGORIES}
    a = dict(rescale_entries=0, rescale_rows=0, rescale_calls=0,
             max_scan_entries=0, min_scan_entries=0, ft_range_scan_entries=0,
             frexp=0, exponent_integer_add=0, output_writes=0,
             replay_eliminations=0, requested_variables=len(chosen),
             replay_peak_array_entries=0)

    def rescale(scope):
        volume = inspect.volume(scope)
        p["mul"] += volume
        p["ldexp"] += 1
        a["rescale_entries"] += volume
        a["max_scan_entries"] += volume
        a["min_scan_entries"] += volume
        a["ft_range_scan_entries"] += volume
        a["rescale_rows"] += 1
        a["rescale_calls"] += 1
        a["frexp"] += 1
        a["exponent_integer_add"] += 1

    for x in chosen:
        inspect.touch(len(trace_ft[indices[x]]))
        live = [inspect.scope(f.scope) for f in trace_ft[indices[x]] if f.facs <= block.facs]
        for index in sorted(indices[u] for u in interior if indices[u] > indices[x]):
            v = trace_var[index]
            inspect.touch(sum(len(scope) + 1 for scope in live))
            bucket = [scope for scope in live if v in scope]
            if not bucket:
                continue
            live_entries = sum(inspect.volume(scope) for scope in live)
            live = [scope for scope in live if v not in scope]
            union, products = _product(bucket, inspect)
            output = tuple(u for u in union if u != v)
            # Conservative ndarray payload reserve: retain all current inputs,
            # four full product buffers and four reduced/rescaled buffers.
            # Boolean masks are overcharged as floats. This does not price
            # retained traces, the Q output, Python objects or NumPy internals.
            a["replay_peak_array_entries"] = max(a["replay_peak_array_entries"],
                live_entries + 4 * inspect.volume(union) + 4 * inspect.volume(output))
            p["mul"] += products
            p["reduction_add"] += inspect.volume(union) - inspect.volume(output)
            a["exponent_integer_add"] += len(bucket)
            a["replay_eliminations"] += 1
            rescale(output)
            live.append(output)
        union, products = _product(live, inspect)
        if set(union) != set(boundary) | {x}:
            raise WorkRefused("replay output does not match boundary plus target")
        a["replay_peak_array_entries"] = max(a["replay_peak_array_entries"],
            sum(inspect.volume(scope) for scope in live) + 8 * inspect.volume(union))
        p["mul"] += products
        a["exponent_integer_add"] += len(live)
        rescale(union)
        entries = inspect.volume(union)
        p["mul"] += entries                 # exponent alignment into Q
        p["ldexp"] += 1                     # one scalar alignment scale
        a["output_writes"] += entries
    a["replay_array_reserve_bytes"] = 8 * a["replay_peak_array_entries"]
    record = _record("legacy_aligned_numerators", p, a, inspect)
    record["replay_array_reserve_scope"] = (
        "conservative live-input/product/sum/rescale/mask payload; excludes retained "
        "trace, final output table, Python metadata and NumPy internal workspace")
    return record


def _checked_tape(program, inspect):
    if program is None:
        raise WorkRefused("shared kernel has no completed bound program")
    program_cards = dict(program.cards)
    if (len(program_cards) != len(program.cards) or program.retained_scope
            or any(type(v) is not int or type(c) is not int
                   or v not in inspect.cards or inspect.cards[v] != c
                   for v, c in program_cards.items())):
        raise WorkRefused("shared program cards or retained scope disagree")
    scopes = [inspect.scope(s) for s in program.source_scopes]
    referenced = set(program.order) | set(program.targets)
    referenced.update(v for scope in scopes for v in scope)
    if not referenced.issubset(program_cards):
        raise WorkRefused("program omits a referenced cardinality")
    nsource = len(scopes)
    live = list(range(nsource))
    steps = list(program.steps)
    inspect.touch(len(steps) + nsource)
    consumers = [None] * nsource
    next_step = 0
    if len(set(program.order)) != len(program.order):
        raise WorkRefused("repeated elimination variable")
    for oi, v in enumerate(program.order):
        if type(v) is not int or v not in inspect.cards:
            raise WorkRefused("invalid elimination variable")
        inspect.touch(sum(len(scopes[i]) + 1 for i in live))
        bucket = tuple(i for i in live if v in scopes[i])
        if not bucket:
            continue
        if next_step >= len(steps):
            raise WorkRefused("program omits a forward bucket")
        step = steps[next_step]
        union, _ = _product([scopes[i] for i in bucket], inspect)
        output = tuple(u for u in union if u != v)
        outid = nsource + next_step
        if (step.index != next_step or step.order_index != oi or step.var != v
                or step.input_ids != bucket or step.output_id != outid
                or step.union != union or step.output_scope != output
                or step.volume != inspect.volume(union)
                or step.output_volume != inspect.volume(output)):
            raise WorkRefused("program differs from ordered physical buckets")
        for i in bucket:
            consumers[i] = outid
        consumers.append(None)
        scopes.append(output)
        live = [i for i in live if i not in bucket] + [outid]
        next_step += 1
    if (next_step != len(steps) or tuple(live) != program.roots
            or any(scopes[i] for i in live) or tuple(consumers) != program.consumer_ids):
        raise WorkRefused("program has incomplete steps, non-scalar roots or wrong consumers")
    if (len(set(program.targets)) != len(program.targets)
            or any(type(v) is not int or v not in program.order for v in program.targets)):
        raise WorkRefused("program targets do not belong to its order")
    requested = frozenset(s.index for s in steps if s.var in program.targets)
    if len(requested) != len(program.targets):
        raise WorkRefused("requested variable has no physical bucket")
    needed = set()
    for index in requested:
        node = steps[index].output_id
        while node is not None and node not in needed:
            inspect.touch()
            needed.add(node)
            node = consumers[node]
    if (program.requested_steps != requested or program.needed_message_ids != needed
            or program.needed_steps != {i - nsource for i in needed}
            or program.required_roots != set(live).intersection(needed)):
        raise WorkRefused("program demand closure is inconsistent")
    return scopes, steps, nsource


def reference_shared_work(program, cards, boundary_rows, *, poll=None):
    """Count one complete boundary-materialized SharedBlock execution.

    Source scopes are the program's *boundary-restricted* scopes. Empty demand
    means the caller skips response recovery entirely, not that an empty query
    sent to SharedBlock.responses would itself skip its forward mass work.
    """
    inspect = _Inspection(cards, poll=poll)
    if type(boundary_rows) is not int or boundary_rows <= 0:
        raise WorkRefused("boundary row count must be a positive integer")
    if program is None:
        raise WorkRefused("shared kernel has no completed bound program")
    if not program.targets:
        return _empty("shared_conditional_responses", inspect)
    scopes, steps, nsource = _checked_tape(program, inspect)
    p = {key: 0 for key in PRIMARY_CATEGORIES}
    a = dict(rescale_entries=0, rescale_rows=0, rescale_calls=0,
             max_scan_entries=0, min_scan_entries=0, log2=0, exp2=0,
             floor=0, ceil=0, exponent_float_add_sub=0, range_integer_add=0,
             source_copy_entries=0, output_writes=0, forward_steps=len(steps),
             reverse_steps=len(program.needed_steps), requested_variables=len(program.targets),
             root_seeds=len(program.required_roots), child_adjoints=0)

    def rescale(scope):
        volume = inspect.volume(scope)
        p["mul"] += volume
        a["rescale_entries"] += volume
        a["max_scan_entries"] += volume
        a["min_scan_entries"] += volume
        a["rescale_rows"] += 1
        a["rescale_calls"] += 1
        a["log2"] += 2
        a["exp2"] += 1
        a["floor"] += 1
        a["ceil"] += 1
        a["range_integer_add"] += 1
        a["exponent_float_add_sub"] += 1

    for scope in scopes[:nsource]:
        a["source_copy_entries"] += inspect.volume(scope)
        rescale(scope)
    for step in steps:
        _, products = _product([scopes[i] for i in step.input_ids], inspect)
        p["mul"] += products
        p["reduction_add"] += step.volume - step.output_volume
        a["range_integer_add"] += len(step.input_ids) - 1
        a["exponent_float_add_sub"] += len(step.input_ids)
        rescale(step.output_scope)
    roots = program.roots
    k = len(roots)
    p["mul"] += k + 2 * max(0, k - 1)  # root from ones, both prefix/suffix chains
    a["range_integer_add"] += max(0, k - 1)
    a["exponent_float_add_sub"] += k
    rescale(())
    for i, root in enumerate(roots):
        if root in program.required_roots:
            p["mul"] += int(i > 0) + int(i + 1 < k)
            a["exponent_float_add_sub"] += 1
            rescale(())
    for step in reversed(steps):
        if step.index not in program.needed_steps:
            continue
        inputs = [scopes[i] for i in step.input_ids]
        _, prefix = _product(inputs, inspect)
        _, suffix = _product(list(reversed(inputs)), inspect)
        p["mul"] += prefix + suffix
        a["range_integer_add"] += len(inputs)  # bucket ranges plus derivative
        if step.index in program.requested_steps:
            states = inspect.cards[step.var]
            p["mul"] += step.volume
            p["reduction_add"] += step.volume - states
            p["div"] += states
            p["ldexp"] += states
            a["exponent_float_add_sub"] += 2
            a["output_writes"] += states
        for i, tid in enumerate(step.input_ids):
            if tid not in program.needed_message_ids or not scopes[tid]:
                continue
            terms = [step.output_scope]
            if i:
                terms.append(tuple(sorted(set().union(*map(set, inputs[:i])))))
            if i + 1 < len(inputs):
                terms.append(tuple(sorted(set().union(*map(set, inputs[i + 1:])))))
            _, products = _product(terms, inspect)
            p["mul"] += products
            p["reduction_add"] += step.volume - inspect.volume(scopes[tid])
            a["exponent_float_add_sub"] += 2
            a["child_adjoints"] += 1
            rescale(scopes[tid])
    # Calls/steps are execution structure, not per-row scalar volumes.
    structural = {key: a[key] for key in ("rescale_calls", "forward_steps", "reverse_steps",
                                        "requested_variables", "root_seeds", "child_adjoints")}
    p = {key: value * boundary_rows for key, value in p.items()}
    a = {key: value * boundary_rows for key, value in a.items()}
    a.update(structural)
    a["boundary_rows"] = boundary_rows
    return _record("shared_conditional_responses", p, a, inspect)


def scope_fixture(cards, scopes, order, *, boundary=(), targets=None,
                  duplicate_occurrence=False, excluded=False):
    """Make real ordered trace snapshots using scopes, without any arrays."""
    factors = [SimpleNamespace(scope=tuple(scope), facs=frozenset({i}))
               for i, scope in enumerate(scopes)]
    if duplicate_occurrence:
        # One Python object appears twice: identity/scope deduplication would
        # silently erase a physical product operand.
        factors.insert(1, factors[0])
    live, trace = list(factors), []
    for v in order:
        trace.append(list(live))
        bucket = [f for f in live if v in f.scope]
        if not bucket:
            continue
        scope = tuple(sorted(set().union(*(set(f.scope) for f in bucket)) - {v}))
        provenance = frozenset().union(*(f.facs for f in bucket))
        live = [f for f in live if v not in f.scope]
        live.append(SimpleNamespace(scope=scope, facs=provenance))
    provenance = frozenset().union(*(f.facs for f in factors))
    block = SimpleNamespace(scope=tuple(boundary), interior=tuple(order), facs=provenance)
    if excluded:
        alien = SimpleNamespace(scope=(len(cards) - 1,), facs=frozenset({len(scopes) + 100}))
        for snapshot in trace:
            snapshot.insert(len(snapshot) // 2, alien)
    chosen = tuple(order) if targets is None else tuple(targets)
    return block, chosen, tuple(cards), trace, tuple(order), {v: i for i, v in enumerate(order)}


def assert_same_work(actual, expected):
    # Schema2 discloses the two-dimensional admission policy. All physical
    # counts, replay-memory reserves and incomplete-cost disclaimers remain.
    assert expected['schema'] == 'recovery-scope-work-1'
    assert actual['schema'] == 'recovery-scope-work-2'
    for key, value in expected.items():
        if key not in {'schema', 'inspection_visits'}:
            assert actual[key] == value, key
    assert_inspection_bounds(actual)


def assert_inspection_bounds(record):
    cap = W.MAX_INSPECTION_ITEMS
    assert record['inspection_limits'] == dict(references=cap, scopes=cap, combined=2 * cap)
    assert 0 <= record['inspection_reference_visits'] <= cap
    assert 0 <= record['inspection_scope_visits'] <= cap
    assert record['inspection_visits'] == (
        record['inspection_reference_visits'] + record['inspection_scope_visits'])


@pytest.mark.parametrize('permutation', ['original', 'reverse', 'rotate'])
@pytest.mark.parametrize('targets', [None, (0,), (2,), (2, 0), ()])
@pytest.mark.parametrize('duplicate,excluded', [(False, False), (True, False), (True, True)])
def test_indexed_legacy_matches_frozen_counts_with_occurrences_and_scalar_roots(
        permutation, targets, duplicate, excluded):
    # Nonbinary branching with two independent components and three original
    # scalar factors. Sequential broadcast order changes products, so ordering
    # is observable independently of the final union scope.
    scopes = [(), (0,), (0, 1), (1, 3), (), (2,), (2, 3), (0, 3), ()]
    if permutation == 'reverse':
        scopes.reverse()
    elif permutation == 'rotate':
        scopes = scopes[3:] + scopes[:3]
    args = scope_fixture((2, 3, 5, 7), scopes, (1, 0, 2), boundary=(3,),
                         targets=targets, duplicate_occurrence=duplicate, excluded=excluded)
    assert_same_work(W.legacy_work(*args), reference_legacy_work(*args))


@pytest.mark.parametrize('scopes,order,targets', [
    ([(), (0,), (), (1,), ()], (0, 1), (0,)),
    ([(0,), (1,), (2,), ()], (2, 0, 1), (2, 1)),
    ([(0,), (0, 1), (0, 2), (), (1,), (2,)], (1, 2, 0), (0, 1, 2)),
    ([(), (0,), (0,), (1,), (1,), ()], (0, 1), (0, 1)),
])
def test_indexed_shared_tape_counts_keep_multiple_roots_and_physical_input_order(scopes, order, targets):
    cards = (2, 3, 5)
    program = compile_bucket_program(scopes, cards, order, targets)
    assert_same_work(W.shared_work(program, cards, 7), reference_shared_work(program, cards, 7))


def chain_scope_fixture(n):
    scopes = [(0,)] + [(i, i + 1) for i in range(n - 1)] + [(n - 1, n)]
    return scope_fixture((2,) * (n + 1), scopes, tuple(range(n)), boundary=(n,))


def test_chain128_uses_two_bounded_inspection_dimensions_and_exact_old_counts():
    assert W.MAX_INSPECTION_ITEMS == 1 << 16
    args = chain_scope_fixture(128)
    old = reference_legacy_work(*args)
    current = W.legacy_work(*args)
    assert_same_work(current, old)
    assert 0 < current['inspection_visits'] <= 2 * W.MAX_INSPECTION_ITEMS
    assert old['inspection_visits'] > W.MAX_INSPECTION_ITEMS
    n, d, b = 128, 2, 2
    triangular = (n - 1) * (n - 2) // 2
    assert current['primary_counts'] == dict(
        mul=triangular * (d**3 + d**2) + (n - 1) * d**2 * b + (4*n - 1) * d*b,
        reduction_add=triangular*d*d*(d - 1) + (n - 1)*d*b*(d - 1),
        div=0, ldexp=triangular + 3*n - 1)


def test_chain128_shared_tape_retains_requested_and_mass_counts_with_cached_volumes():
    n = 128
    cards = (2,) * (n + 1)
    sources = [(0,)] + [(i, i + 1) for i in range(n - 1)] + [(n - 1,)]
    program = compile_bucket_program(sources, cards, tuple(range(n)), tuple(range(n)))
    old = reference_shared_work(program, cards, 2)
    current = W.shared_work(program, cards, 2)
    assert_same_work(current, old)
    assert 0 < current['inspection_visits'] < old['inspection_visits']
    assert current['inspection_visits'] <= 2 * W.MAX_INSPECTION_ITEMS


@pytest.mark.parametrize('method', ['legacy', 'shared'])
def test_indexed_inspection_still_refuses_an_actual_small_work_limit(monkeypatch, method):
    monkeypatch.setattr(W, 'MAX_INSPECTION_ITEMS', 10)
    args = chain_scope_fixture(8)
    with pytest.raises(W.WorkRefused, match='inspection limit'):
        if method == 'legacy':
            W.legacy_work(*args)
        else:
            program = compile_bucket_program([(0,), (0, 1), (1,)], (2, 2), (0, 1), (0, 1))
            W.shared_work(program, (2, 2), 2)


@pytest.mark.parametrize('dimension', ['references', 'scopes'])
def test_each_inspection_dimension_admits_its_boundary_and_refuses_one_more(dimension):
    inspect = W._Inspection(())
    take = inspect.touch_reference if dimension == 'references' else inspect.touch
    take(W.MAX_INSPECTION_ITEMS)
    with pytest.raises(W.WorkRefused, match='limit'):
        take(1)


def test_combined_admission_is_explicitly_two_caps_not_the_old_single_cap():
    inspect = W._Inspection(())
    inspect.touch_reference(W.MAX_INSPECTION_ITEMS)
    inspect.touch(W.MAX_INSPECTION_ITEMS)
    record = W._record('boundary-control', {key: 0 for key in W.PRIMARY_CATEGORIES}, {}, inspect)
    assert_inspection_bounds(record)
    assert record['inspection_visits'] == 2 * W.MAX_INSPECTION_ITEMS


class OversizedBeforeIteration(list):
    """A bounded input must be rejected from size before a copied iterator."""
    def __len__(self):
        return W.MAX_INSPECTION_ITEMS + 1

    def __iter__(self):
        pytest.fail('oversized input was iterated/copied before admission')


@pytest.mark.parametrize('where', ['cards', 'trace', 'snapshot'])
def test_workspace_rejects_uncapped_raw_collections_before_iteration(where):
    cards, trace = (2,), [[SimpleNamespace(scope=(0,), facs=frozenset({0}))]]
    if where == 'cards':
        cards = OversizedBeforeIteration([2])
    elif where == 'trace':
        trace = OversizedBeforeIteration(trace)
    else:
        trace = [OversizedBeforeIteration(trace[0])]
    with pytest.raises(W.WorkRefused, match='limit|bound'):
        W.inspection_workspace_bytes(cards, trace)


def test_scope_is_admitted_before_validation_copies_its_sequence():
    inspect = W._Inspection((2,))
    with pytest.raises(W.WorkRefused, match='limit'):
        inspect.scope(OversizedBeforeIteration([0]))


def test_requested_target_length_is_checked_before_copying():
    args = list(chain_scope_fixture(3))
    args[1] = OversizedBeforeIteration([0])
    with pytest.raises(W.WorkRefused):
        W.legacy_work(*args)


@pytest.mark.parametrize('field', ['cards', 'source_scopes', 'order', 'targets', 'steps'])
def test_bound_program_lengths_are_checked_before_copying_fields(field):
    program = compile_bucket_program([(0,), (0, 1), (1,)], (2, 2), (0, 1), (0, 1))
    changed = replace(program, **{field: OversizedBeforeIteration(getattr(program, field))})
    with pytest.raises(W.WorkRefused):
        W.shared_work(changed, (2, 2), 2)


def test_workspace_charges_scope_incidence_not_only_factor_occurrences():
    cards = (2,) * 32
    narrow = [[SimpleNamespace(scope=(0,), facs=frozenset({0}))]]
    wide = [[SimpleNamespace(scope=tuple(range(32)), facs=frozenset({0}))]]
    # Same cards, factors and trace references; wide adjacency needs more
    # storage. A per-factor-only bound cannot pass this control.
    assert W.inspection_workspace_bytes(cards, wide) > W.inspection_workspace_bytes(cards, narrow)


def test_workspace_poll_can_interrupt_before_index_or_numerical_construction():
    class Expired(Exception):
        pass

    def poll():
        raise Expired('same owner cutoff')

    with pytest.raises(Expired, match='owner cutoff'):
        W.inspection_workspace_bytes((2,), [[SimpleNamespace(scope=(0,), facs=frozenset({0}))]], poll=poll)


def test_original_aggregate_live_volume_overflow_still_refuses_in_both_walkers():
    # Each individual table fits 63 bits; their simultaneous live sum does not.
    # No array is allocated: this is a control of the symbolic count domain.
    args = scope_fixture((1 << 61,), [(0,)] * 4, (0,))
    with pytest.raises(WorkRefused, match='count domain'):
        reference_legacy_work(*args)
    with pytest.raises(W.WorkRefused, match='count domain'):
        W.legacy_work(*args)


def test_workspace_reference_cap_applies_to_the_sum_of_snapshots_before_second_copy():
    factor = SimpleNamespace(scope=(0,), facs=frozenset({0}))
    half = W.MAX_INSPECTION_ITEMS // 2 + 1

    class SecondSnapshot(list):
        def __iter__(self):
            pytest.fail('aggregate reference limit was checked after iterating second snapshot')

    first = [factor] * half
    second = SecondSnapshot([factor] * half)
    with pytest.raises(W.WorkRefused, match='reference limit'):
        W.inspection_workspace_bytes((2,), [first, second])


class RecordingBudget(CE.Budget):
    def __init__(self, cap):
        super().__init__(cap)
        self.events = []

    def charge(self, n, what):
        result = super().charge(n, what)
        self.events.append(('charge', int(n), what, self.live))
        return result

    def release(self, n):
        assert 0 <= n <= self.live, 'inspection cleanup must not clamp an underflow'
        super().release(n)
        self.events.append(('release', int(n), None, self.live))


@pytest.mark.parametrize('refuse', [False, True])
def test_owner_charges_inspection_scratch_and_releases_it_before_shared_construction(monkeypatch, refuse):
    data = fixture(3)
    budget = RecordingBudget(64 << 20)
    budget.charge(4096, 'already owned caller state')
    scratch = W.inspection_workspace_bytes(data['cards'], data['trace_ft'])
    assert type(scratch) is int and scratch > 0
    original, shared = W.legacy_work, I.SharedBlock
    observations = []

    def inspected(*args, **kwargs):
        assert any(event[0] == 'charge' and event[1] == scratch for event in budget.events)
        assert budget.live >= 4096 + scratch
        observations.append(('inside', budget.live))
        if refuse:
            raise W.WorkRefused('controlled scope admission refusal')
        return original(*args, **kwargs)

    def construct(*args, **kwargs):
        assert observations
        assert any(event[0] == 'release' and event[1] == scratch for event in budget.events)
        observations.append(('released_before_shared', budget.live))
        return shared(*args, **kwargs)

    monkeypatch.setattr(W, 'legacy_work', inspected)
    monkeypatch.setattr(I, 'SharedBlock', construct)
    plan, _ = prepare(data, budget=budget)
    try:
        assert [row[0] for row in observations] == ['inside', 'released_before_shared']
        assert (plan.comparison['legacy'] is None) is refuse
        if refuse:
            assert plan.comparison['operation_counts_admissible'] is False
    finally:
        plan.close()
    assert budget.live == 4096


def test_inspection_scratch_admission_failure_precedes_index_build_and_releases_owner_state(monkeypatch):
    data = fixture(3)
    budget = RecordingBudget(64 << 20)
    budget.charge(4096, 'already owned caller state')
    workspace = W.inspection_workspace_bytes
    observed = []

    def constrained(*args, **kwargs):
        amount = workspace(*args, **kwargs)
        observed.append(amount)
        budget.cap = budget.live + amount - 1
        return amount

    monkeypatch.setattr(W, 'inspection_workspace_bytes', constrained)
    monkeypatch.setattr(W, 'legacy_work', lambda *a, **k: pytest.fail('index allocated before scratch admission'))
    with pytest.raises(CE.Refused) as refused:
        prepare(data, budget=budget)
    assert refused.value.kind == 'MEMORY'
    assert len(observed) == 1 and observed[0] > 0
    assert budget.live == 4096


def test_deadline_during_indexed_inspection_releases_scratch_and_metadata(monkeypatch):
    data = fixture(3)
    budget = RecordingBudget(64 << 20)
    budget.charge(4096, 'already owned caller state')
    clock = {'now': 100.0}
    original = W.legacy_work
    hits = []
    scratch = W.inspection_workspace_bytes(data['cards'], data['trace_ft'])

    def expired(*args, **kwargs):
        hits.append(budget.live)
        assert budget.live >= 4096 + scratch
        clock['now'] = 101.0
        return original(*args, **kwargs)

    monkeypatch.setattr(I, 'tnow', lambda: clock['now'])
    monkeypatch.setattr(W, 'legacy_work', expired)
    monkeypatch.setattr(I, 'SharedBlock', lambda *a, **k: pytest.fail('expired planner started another construction'))
    with pytest.raises(R.RecoveryRefused) as refused:
        prepare(data, budget=budget, deadline=101.0)
    assert refused.value.kind == 'DEADLINE'
    assert len(hits) == 1
    assert budget.live == 4096
    assert any(event[0] == 'release' and event[1] == scratch for event in budget.events)


def test_shared_inspection_workspace_tracks_shape_without_a_full_cap_floor():
    small = compile_bucket_program([(0,)], (2,), (0,), (0,))
    n = 16
    large = compile_bucket_program([(0,)] + [(v, v + 1) for v in range(n - 1)] + [(n - 1,)],
                                   (2,) * n, tuple(range(n)), tuple(range(n)))
    small_bytes = W.shared_inspection_workspace_bytes(small)
    large_bytes = W.shared_inspection_workspace_bytes(large)
    assert 0 < small_bytes < large_bytes
    assert small_bytes < 65536 + 512 * W.MAX_INSPECTION_ITEMS


def test_shared_inspection_workspace_charges_the_full_global_cardinality_superset():
    program = compile_bucket_program([(0,)], (2,), (0,), (0,))
    local = W.shared_inspection_workspace_bytes(program, (2,))
    global_cards = W.shared_inspection_workspace_bytes(program, (2,) * 64)
    assert global_cards > local
    with pytest.raises(W.WorkRefused, match='limit'):
        W.shared_inspection_workspace_bytes(program, OversizedBeforeIteration([2]))


@pytest.mark.parametrize('fault', ['none', 'scope', 'deadline'])
def test_separate_shared_inspection_scratch_is_released_on_every_exit(monkeypatch, fault):
    data = fixture(3)
    budget = RecordingBudget(64 << 20)
    budget.charge(4096, 'already owned caller state')
    clock = {'now': 100.0}
    original = W.shared_work
    amounts = []

    def inspect(program, *args, **kwargs):
        amount = W.shared_inspection_workspace_bytes(program, args[0])
        amounts.append(amount)
        assert any(event[0] == 'charge' and event[1] == amount for event in budget.events)
        assert budget.live >= 4096 + amount
        if fault == 'scope':
            raise W.WorkRefused('controlled shared scope refusal')
        if fault == 'deadline':
            clock['now'] = 101.0
        return original(program, *args, **kwargs)

    monkeypatch.setattr(I, 'tnow', lambda: clock['now'])
    monkeypatch.setattr(W, 'shared_work', inspect)
    if fault == 'deadline':
        with pytest.raises(R.RecoveryRefused) as refused:
            prepare(data, budget=budget, deadline=101.0)
        assert refused.value.kind == 'DEADLINE'
    else:
        plan, _ = prepare(data, budget=budget, deadline=101.0)
        try:
            assert (plan.shared is None) is (fault == 'scope')
            if fault == 'scope':
                assert plan.comparison['shared_refusal'] == 'controlled shared scope refusal'
        finally:
            plan.close()
    assert len(amounts) == 1
    assert any(event[0] == 'release' and event[1] == amounts[0] for event in budget.events)
    assert budget.live == 4096


@pytest.mark.parametrize('phase_owned', [False, True])
def test_phase_owned_compiler_window_is_not_restarted_or_divided_again(monkeypatch, phase_owned):
    clock = {'now': 100.0}
    monkeypatch.setattr(I, 'tnow', lambda: clock['now'])
    original = C.compile_bucket_program
    deadlines = []

    def consume(*args, **kwargs):
        deadlines.append(kwargs['deadline'])
        clock['now'] = 100.05  # after nested .015s, before original .15s phase
        return original(*args, **kwargs)

    monkeypatch.setattr(C, 'compile_bucket_program', consume)
    kwargs = dict(construction_deadline=100.15) if phase_owned else {}
    program, record = I._recovery_program(
        [SimpleNamespace(scope=(0, 1)), SimpleNamespace(scope=(1,))],
        (2, 2), (0,), {0}, (1,), 100.15, 1 << 20, **kwargs)
    assert deadlines == [100.15]
    if phase_owned:
        assert program is not None and record['status'] == 'READY'
    else:
        assert program is None and record['status'] == 'FALLBACK'
        assert record['kind'] == 'CONSTRUCTION_ALLOWANCE'


def test_phase_owned_compiler_still_refuses_at_the_original_absolute_deadline(monkeypatch):
    clock = {'now': 100.0}
    monkeypatch.setattr(I, 'tnow', lambda: clock['now'])
    original = C.compile_bucket_program

    def expire(*args, **kwargs):
        clock['now'] = 100.15
        return original(*args, **kwargs)

    monkeypatch.setattr(C, 'compile_bucket_program', expire)
    with pytest.raises(I.Deadline, match='shared_computation_plan'):
        I._recovery_program([SimpleNamespace(scope=(0,))], (2,), (0,), {0}, (),
                            100.15, 1 << 20, construction_deadline=100.15)


@pytest.mark.parametrize('cutoff', [True, float('nan'), float('inf'), 100.16])
def test_explicit_compiler_cutoff_cannot_escape_the_owner_contract(monkeypatch, cutoff):
    monkeypatch.setattr(I, 'tnow', lambda: 100.0)
    monkeypatch.setattr(C, 'compile_bucket_program', lambda *a, **k: pytest.fail('invalid cutoff reached compiler'))
    with pytest.raises(ValueError, match='cutoff'):
        I._recovery_program([SimpleNamespace(scope=(0,))], (2,), (0,), {0}, (),
                            100.15, 1 << 20, construction_deadline=cutoff)


def test_already_expired_phase_owned_cutoff_refuses_without_restarting_compilation(monkeypatch):
    monkeypatch.setattr(I, 'tnow', lambda: 100.0)
    monkeypatch.setattr(C, 'compile_bucket_program', lambda *a, **k: pytest.fail('expired cutoff restarted compiler'))
    program, record = I._recovery_program([SimpleNamespace(scope=(0,))], (2,), (0,), {0}, (),
                                        100.15, 1 << 20, construction_deadline=99.0)
    assert program is None
    assert record['kind'] == 'CONSTRUCTION_ALLOWANCE'


def test_owner_forwards_its_cutoff_and_preserves_bounded_typed_compiler_refusal(monkeypatch):
    data = fixture(3)
    budget = RecordingBudget(64 << 20)
    budget.charge(4096, 'already owned caller state')
    detail = dict(status='FALLBACK', kind='CONSTRUCTION_ALLOWANCE',
                  reason='controlled compiler admission', metadata_bytes=0,
                  construction_count=1, global_forward_retained=True)
    seen = []

    def refused(*args, **kwargs):
        assert kwargs['construction_deadline'] == args[5]
        seen.append(kwargs['construction_deadline'])
        return None, dict(detail, unbounded_test_only=object())

    monkeypatch.setattr(I, '_recovery_program', refused)
    plan, _ = prepare(data, budget=budget)
    try:
        assert len(seen) == 1
        assert plan.shared is None and plan.comparison['shared'] is None
        assert plan.comparison['legacy'] is not None
        assert plan.comparison['shared_compiler_refusal'] == detail
        assert plan.comparison['shared_refusal'] == 'shared compiler did not return a bound tape: CONSTRUCTION_ALLOWANCE'
    finally:
        plan.close()
    assert budget.live == 4096
