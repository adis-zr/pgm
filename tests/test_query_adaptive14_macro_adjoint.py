"""Demanded adjoints on the actual tape retain arithmetic and global mass."""
from copy import deepcopy
from fractions import Fraction as F
from itertools import product
import gc
import math
from types import SimpleNamespace
import weakref

import numpy as np
import pytest

from pgm.algorithms.block import integrated as I
from pgm.algorithms.block import macro_adjoint as M


def star(*, mixed=False, duplicate=False, zeros=False, disconnected=False, zero_component=False, large=False):
    cards = [2, 3, 2, 2, 3] if mixed else [2]*5
    factors = []
    for v in range(4):
        values = [F(1+(3*j+v) % 7) for j in range(cards[v]*cards[4])]
        if large: values = [F((1 << 26)+3*j+v) for j in range(cards[v]*cards[4])]
        if zeros: values[0] = F(0)
        factors.append(dict(scope=(v, 4), values=values))
    if duplicate: factors.append(factors[0])  # Equal values and actual repeated occurrence.
    if disconnected or zero_component:
        cards.append(2)
        factors.append(dict(scope=(5,), values=list(map(F, [0, 0] if zero_component else [3, 5]))))
    return dict(cards=cards, evidence={}, factors=factors)


def tape(model):
    cards = model['cards']; blocks = []
    for factor in model['factors']:
        array = np.array(list(map(float, factor['values']))).reshape([cards[v] for v in factor['scope']])
        array, exponent = I._rescale(array, 0)
        blocks.append(I.FT(factor['scope'], array, exponent, F(0)))
    return I.MBFloat(blocks, cards, 1 << 16, math.inf)


def ft_bits(value):
    return value.scope, value.M.shape, value.M.tobytes(), value.e, value.rho, value.R


def source_truth(model):
    """Full source enumeration; also occurrence derivatives without division."""
    cards = model['cards']; factors = model['factors']
    mass = F(0); rows = [[F(0)]*k for k in cards]
    derivatives = [dict() for _ in factors]
    for assignment in product(*(range(k) for k in cards)):
        entries, keys = [], []
        for factor in factors:
            offset = 0
            for v in factor['scope']: offset = offset*cards[v]+assignment[v]
            entries.append(factor['values'][offset])
            keys.append(tuple(assignment[v] for v in factor['scope']))
        weight = math.prod(entries); mass += weight
        for v, state in enumerate(assignment): rows[v][state] += weight
        for i, key in enumerate(keys):
            other = math.prod(entries[:i]+entries[i+1:])
            derivatives[i][key] = derivatives[i].get(key, F(0))+other
    return mass, ([[p/mass for p in row] for row in rows] if mass else None), derivatives


def frozen_backward(mbp, cards, deadline, release=False, tile_budget=None):
    """Pre-demand reverse implementation, copied before this slice."""
    roots = mbp.scalars; m = len(roots)
    if any(float(r.M) == 0.0 for r in roots): raise I.RangeRefused('zero scalar root')
    pre = [None]*m; suf = [None]*m; acc = None
    for i in range(m): pre[i] = acc; acc = roots[i] if acc is None else I.ft_scalar_product([acc, roots[i]])
    acc = None
    for i in range(m-1, -1, -1): suf[i] = acc; acc = roots[i] if acc is None else I.ft_scalar_product([acc, roots[i]])
    D = {}; inputs = {id(f) for f in mbp.inputs}
    for i, root in enumerate(roots):
        parts = [x for x in (pre[i], suf[i]) if x is not None]
        D[id(root)] = I.ft_scalar_product(parts) if parts else I.FT((), np.array(1.), 0, F(0))
    for _, bucket, output in reversed(mbp.fwd):
        if I.tnow() >= deadline: raise I.Deadline('frozen_backward')
        derivative = D[id(output)]
        union = tuple(sorted(set().union(*(set(f.scope) for f in bucket)))); k = len(bucket)
        if sum(f.R for f in bucket)+derivative.R > I.RANGE_BUDGET: raise I.RangeRefused('frozen range')
        arrays = [f.M.reshape([cards[u] if u in f.scope else 1 for u in union]) for f in bucket]
        da = derivative.M.reshape([cards[u] if u in derivative.scope else 1 for u in union])
        out = I.tiled_member_derivatives(da, arrays, union, cards, [f.scope for f in bucket],
                                        list(range(k)), tile_budget or I.TILE_BUDGET, deadline)
        for i, factor in enumerate(bucket):
            exponent = derivative.e+sum(g.e for j, g in enumerate(bucket) if j != i)
            rho = I.comb(derivative.rho, *[g.rho for j, g in enumerate(bucket) if j != i], I.pow1pu(k))
            axes = tuple(j for j, v in enumerate(union) if v not in factor.scope)
            nsum = math.prod(cards[union[j]] for j in axes) if axes else 1
            rho = I.comb(rho, I.pow1pu(nsum-1))
            raw = out.pop(i)
            value = np.asarray(raw, dtype=float).reshape([cards[u] for u in factor.scope]) if factor.scope else np.asarray(raw, dtype=float).reshape(())
            value, exponent = I._rescale(np.ascontiguousarray(value), exponent); del raw
            D[id(factor)] = I.FT(factor.scope, value, exponent, rho); del value
        del arrays, da, out
        if release:
            for factor in bucket:
                if id(factor) not in inputs and factor.scope: factor.M = None
        if id(output) not in inputs: D.pop(id(output), None)
    return D


def trace_reverse(monkeypatch, implementation, mbp, cards, **kwargs):
    calls = []; actual = I.tiled_member_derivatives
    def observe(DR, arrays, union, cards, scopes, want, tile_budget, deadline, *args, **opts):
        result = actual(DR, arrays, union, cards, scopes, want, tile_budget, deadline, *args, **opts)
        calls.append(dict(union=tuple(union), scopes=tuple(map(tuple, scopes)), want=tuple(want),
                          tile_budget=tile_budget, output_shapes={i: a.shape for i, a in result.items()}))
        return result
    with monkeypatch.context() as patch:
        patch.setattr(I, 'tiled_member_derivatives', observe)
        result = implementation(mbp, cards, math.inf, **kwargs)
    return result, calls


def assert_derivative_truth(model, mbp, derivatives, targets):
    mass, _, expected = source_truth(model)
    normalizer = I.ft_scalar_product(mbp.scalars)
    z = F(float(normalizer.M))*F(2)**normalizer.e
    assert z*(1-normalizer.rho) <= mass <= z*(1+normalizer.rho)
    for i in targets:
        value = derivatives[id(mbp.inputs[i])]
        for coordinate, truth in expected[i].items():
            center = F(float(value.M[coordinate]))*F(2)**value.e
            assert center*(1-value.rho) <= truth <= center*(1+value.rho)


@pytest.mark.parametrize('tile_budget', [1 << 20, 176, 8])
def test_connected_four_leaf_star_really_skips_three_steps_and_six_member_outputs(monkeypatch, tile_budget):
    model = star(); old, new = tape(model), tape(model)
    assert old.order == new.order == [0, 1, 2, 3, 4]
    before = ft_bits(I.ft_scalar_product(old.scalars))
    reference, full = trace_reverse(monkeypatch, frozen_backward, old, model['cards'], tile_budget=tile_budget)
    record = {}
    actual, selected = trace_reverse(monkeypatch, I.backward_derivatives, new, model['cards'],
                                    target_inputs=(0,), plan_record=record, tile_budget=tile_budget)
    assert len(full) == 5 and sum(len(c['want']) for c in full) == 8
    assert len(selected) == 2 and sum(len(c['want']) for c in selected) == 2
    counts = record['execution_counts']
    assert counts['completed'] and counts['reverse_steps'] == counts['member_adjoints'] == 2
    assert counts['skipped_steps'] == 3 and counts['skipped_member_adjoints'] == 6
    assert counts['root_seeds'] == 1
    assert selected[0]['union'] == (4,) and selected[0]['want'] == (0,)
    assert selected[1]['union'] == (0, 4) and selected[1]['want'] == (0,)
    assert set(actual) == {id(new.inputs[0])}
    assert ft_bits(actual[id(new.inputs[0])]) == ft_bits(reference[id(old.inputs[0])])
    assert before == ft_bits(I.ft_scalar_product(new.scalars))
    assert_derivative_truth(model, new, actual, (0,))
    if tile_budget >= 176:
        # All arrays at these calls have their complete union shape. Prefix
        # and suffix products each use k-1 arrays; an edge/middle member uses
        # one/two sibling products; every output adds once and rescales once.
        def volumes(calls):
            mul = add = 0
            for call in calls:
                k = len(call['scopes']); volume = math.prod(model['cards'][v] for v in call['union'])
                mul += 2*(k-1)*volume
                for i in call['want']:
                    output = math.prod(call['output_shapes'][i])
                    mul += (int(i > 0)+int(i < k-1))*volume+output
                    add += output
            return mul, add
        assert volumes(full) == (48, 24) and volumes(selected) == (20, 6)


@pytest.mark.parametrize('options', [dict(), dict(mixed=True), dict(duplicate=True), dict(zeros=True),
                                    dict(disconnected=True), dict(large=True)])
@pytest.mark.parametrize('targets', [None, (0,), (0, 2), ()])
def test_retained_occurrence_arrays_exponents_rhos_and_order_match_frozen_reverse(monkeypatch, options, targets):
    model = star(**options); before = deepcopy(model); old, new = tape(model), tape(model)
    source_arrays = [ft_bits(f) for f in new.inputs]
    expected, old_calls = trace_reverse(monkeypatch, frozen_backward, old, model['cards'], tile_budget=8)
    got, calls = trace_reverse(monkeypatch, I.backward_derivatives, new, model['cards'],
                              target_inputs=targets, tile_budget=8, plan_record={})
    wanted = range(len(new.inputs)) if targets is None else targets
    for i in wanted: assert ft_bits(got[id(new.inputs[i])]) == ft_bits(expected[id(old.inputs[i])])
    assert_derivative_truth(model, new, got, wanted)
    assert ft_bits(I.ft_scalar_product(new.scalars)) == ft_bits(I.ft_scalar_product(old.scalars))
    assert [ft_bits(f) for f in new.inputs] == source_arrays and model == before
    for call in calls:
        baseline = next(c for c in old_calls if c['union'] == call['union'] and c['scopes'] == call['scopes'])
        assert call['tile_budget'] == baseline['tile_budget'] and tuple(sorted(call['want'])) == call['want']
    if targets == (): assert got == {} and calls == []


def test_small_tiles_accumulate_multiple_leading_states_for_a_retained_output(monkeypatch):
    cards = [2, 3, 2]
    model = dict(cards=cards, evidence={}, factors=[dict(scope=sc,
        values=[F(1+(5*i+j) % 13) for i in range(math.prod(cards[v] for v in sc))])
        for j, sc in enumerate(((0, 1), (0, 2), (1, 2)))])
    old, new = tape(model), tape(model)
    expected, _ = trace_reverse(monkeypatch, frozen_backward, old, cards, tile_budget=8)
    actual, calls = trace_reverse(monkeypatch, I.backward_derivatives, new, cards,
                                  tile_budget=8, target_inputs=(0,), plan_record={})
    assert ft_bits(actual[id(new.inputs[0])]) == ft_bits(expected[id(old.inputs[0])])
    # At8 bytes every leading assignment is a separate tile. An omitted
    # scope axis therefore contributes several += operations to one output.
    assert any(math.prod(cards[v] for v in call['union'] if v not in call['scopes'][i]) > 1
               for call in calls for i in call['want'])
    assert_derivative_truth(model, new, actual, (0,))


@pytest.mark.parametrize('inventory', ['implicit', 'tuple', 'set'])
def test_all_input_demand_uses_no_optional_compiler(monkeypatch, inventory):
    model = star(); old, new = tape(model), tape(model)
    expected = frozen_backward(old, model['cards'], math.inf)
    monkeypatch.setattr(M, 'compile_demand', lambda *a, **k: pytest.fail('full demand constructed a graph'))
    record = {}
    targets = None if inventory == 'implicit' else tuple(range(len(new.inputs)))
    if inventory == 'set': targets = set(targets)
    actual = I.backward_derivatives(new, model['cards'], math.inf,
        target_inputs=targets, plan_record=record)
    assert record['status'] == ('FULL_QUERY_FAST_PATH' if inventory == 'implicit' else 'FULL_INPUT_FAST_PATH')
    assert record['execution_counts']['reverse_steps'] == 5
    for i in range(len(new.inputs)):
        assert ft_bits(actual[id(new.inputs[i])]) == ft_bits(expected[id(old.inputs[i])])


def test_explicit_all_variable_set_selects_all_inputs_without_compiling_a_macro_graph(monkeypatch):
    model = star(); old, new = tape(model), tape(model)
    expected = frozen_backward(old, model['cards'], math.inf)
    monkeypatch.setattr(M, 'compile_demand', lambda *a, **k: pytest.fail('all-variable set compiled a graph'))
    actual, owners, record = I._macro_backward_for_queries(new, new.inputs, new.inputs,
        set(range(5)), set(range(5)), model['cards'], math.inf, 1 << 20, {}, None, None)
    assert record['status'] == 'FULL_INPUT_FAST_PATH'
    assert owners == {0: 0, 1: 1, 2: 2, 3: 3, 4: 0}
    assert record['execution_counts']['reverse_steps'] == 5
    for i in range(4): assert ft_bits(actual[id(new.inputs[i])]) == ft_bits(expected[id(old.inputs[i])])


@pytest.mark.parametrize('headroom', ['complete', 'owners_only', 'one_byte_short'])
def test_macro_helper_separately_owns_live_selector_binding_record_and_compiler(monkeypatch, headroom):
    model = star(); old, new = tape(model), tape(model)
    expected = frozen_backward(old, model['cards'], math.inf)
    before = [ft_bits(output) for _, _, output in new.fwd]
    binding = {'model_sha256': 'a'*64, 'evidence_sha256': 'b'*64}
    problem = SimpleNamespace(fingerprint='c'*64)
    binding_bytes = I._computation_record_bytes(binding)+512
    selection_bytes = 4096+256*(5+4)+binding_bytes
    record_reserve = 16384; optional_bytes = selection_bytes+record_reserve
    cap = (1 << 20) if headroom == 'complete' else optional_bytes-int(headroom == 'one_byte_short')
    compiler = M.compile_demand; tiled = I.tiled_member_derivatives; compiled_caps = []; calls = []
    def compile_observer(*args, **kwargs):
        assert headroom == 'complete', 'owner-only capacity must not start a compiler'
        compiled_caps.append(kwargs['byte_cap']); return compiler(*args, **kwargs)
    def arithmetic_observer(*args, **kwargs):
        if not calls: assert [ft_bits(output) for _, _, output in new.fwd] == before
        calls.append(True); return tiled(*args, **kwargs)
    monkeypatch.setattr(M, 'compile_demand', compile_observer)
    monkeypatch.setattr(I, 'tiled_member_derivatives', arithmetic_observer)
    actual, owners, record = I._macro_backward_for_queries(new, new.inputs, new.inputs,
        set(range(5)), {0}, model['cards'], math.inf, cap, binding, problem, None)
    # The returned owner map is still live while the compact record is charged.
    assert owners == (None if headroom == 'one_byte_short' else {0: 0})
    assert record['optional_reservation_request_bytes'] == optional_bytes
    assert record['record_reservation_bytes'] == (0 if headroom == 'one_byte_short' else record_reserve)
    assert record['owner_binding_reservation_bytes'] == (0 if headroom == 'one_byte_short' else binding_bytes)
    assert I._computation_record_bytes(record) <= record_reserve
    if headroom == 'complete':
        assert compiled_caps == [cap-optional_bytes]
        assert record['status'] == 'READY' and len(calls) == 2
        assert record['metadata_peak_bytes'] == optional_bytes+record['metadata_bytes'] <= cap
        wanted = (0,)
    else:
        assert compiled_caps == [] and record['status'] == 'FALLBACK'
        assert record['refusal_kind'] == 'MEMORY' and len(calls) == 5
        assert record['metadata_bytes'] == 0
        if headroom == 'owners_only': assert record['metadata_peak_bytes'] == optional_bytes == cap
        else: assert record['selection_metadata_bytes'] == 0
        wanted = range(4)
    for i in wanted: assert ft_bits(actual[id(new.inputs[i])]) == ft_bits(expected[id(old.inputs[i])])


@pytest.mark.parametrize('defect', ['aliased_input', 'unknown_member', 'self_cycle', 'multiple_consumers'])
def test_inconsistent_occurrence_tape_refuses_before_releasing_forward_values(monkeypatch, defect):
    model = star(); mbp = tape(model)
    if defect == 'aliased_input': mbp.inputs[1] = mbp.inputs[0]
    elif defect == 'unknown_member':
        mbp.fwd[0][1][0] = I.FT((0, 4), mbp.inputs[0].M.copy(), 0, F(0))
    elif defect == 'self_cycle': mbp.fwd[0][1][0] = mbp.fwd[0][2]
    else: mbp.fwd[-1][1].append(mbp.inputs[0])
    before = [ft_bits(r) for _, _, r in mbp.fwd]
    monkeypatch.setattr(I, 'tiled_member_derivatives', lambda *a, **k: pytest.fail('invalid tape reached arithmetic'))
    with pytest.raises(ValueError):
        I.backward_derivatives(mbp, model['cards'], math.inf, release=True, target_inputs=(0,), plan_record={})
    assert [ft_bits(r) for _, _, r in mbp.fwd] == before


@pytest.mark.parametrize('targets', [(-1,), (4,), (True,), (0, 0)])
def test_invalid_input_demand_is_a_defect_not_a_full_work_fallback(targets):
    model = star(); mbp = tape(model)
    with pytest.raises(ValueError):
        I.backward_derivatives(mbp, model['cards'], math.inf, target_inputs=targets, plan_record={})


def test_already_expired_demanded_entry_is_terminal_before_compiler_or_release(monkeypatch):
    model = star(); mbp = tape(model); before = [ft_bits(output) for _, _, output in mbp.fwd]; record = {}
    monkeypatch.setattr(I, 'tnow', lambda: 11.)
    monkeypatch.setattr(M, 'compile_demand', lambda *a, **k: pytest.fail('expired entry compiled a plan'))
    monkeypatch.setattr(I, 'tiled_member_derivatives', lambda *a, **k: pytest.fail('expired entry performed arithmetic'))
    with pytest.raises(I.Deadline):
        I.backward_derivatives(mbp, model['cards'], 10., target_inputs=(0,), release=True, plan_record=record)
    assert record == {} and [ft_bits(output) for _, _, output in mbp.fwd] == before


@pytest.mark.parametrize('cutoff', [True, math.nan, math.inf, 11.])
def test_explicit_invalid_construction_cutoff_is_still_a_defect(monkeypatch, cutoff):
    model = star(); mbp = tape(model); before = [ft_bits(output) for _, _, output in mbp.fwd]
    monkeypatch.setattr(I, 'tnow', lambda: 0.)
    monkeypatch.setattr(M, 'compile_demand', lambda *a, **k: pytest.fail('invalid cutoff compiled a plan'))
    monkeypatch.setattr(I, 'tiled_member_derivatives', lambda *a, **k: pytest.fail('invalid cutoff performed arithmetic'))
    with pytest.raises(ValueError):
        I.backward_derivatives(mbp, model['cards'], 10., target_inputs=(0,), release=True,
                               construction_deadline=cutoff, plan_record={})
    assert [ft_bits(output) for _, _, output in mbp.fwd] == before


def test_compiler_binds_occurrence_topology_and_owner_identity_without_reading_payloads():
    model = star(); mbp = tape(model)
    class Unreadable:
        def __init__(self, original):
            self.shape, self.strides, self.dtype = original.shape, original.strides, original.dtype
        def __array__(self, *a, **k): raise AssertionError('compiler scanned a mantissa')
        def __float__(self): raise AssertionError('compiler scanned a scalar')
        def __getitem__(self, key): raise AssertionError('compiler indexed a numerical table')
        def __iter__(self): raise AssertionError('compiler traversed a numerical table')
    mapped = {}
    def clone(f):
        if id(f) not in mapped: mapped[id(f)] = SimpleNamespace(scope=f.scope, M=Unreadable(f.M))
        return mapped[id(f)]
    symbolic = SimpleNamespace(splits=0, inputs=[clone(f) for f in mbp.inputs],
        fwd=[(v, [clone(f) for f in bucket], clone(output)) for v, bucket, output in mbp.fwd],
        scalars=[clone(f) for f in mbp.scalars])
    def compile(source, binding):
        return M.compile_demand(source, model['cards'], (0,), byte_cap=1 << 20,
                                guard=lambda: None, source_binding=binding)
    plan, original = compile(symbolic, {'query': 'a'*64}), compile(mbp, {'query': 'a'*64})
    assert plan.fingerprint == original.fingerprint
    assert plan.needed_steps == frozenset((0, 4))
    assert plan.member_indices == ((0,), (), (), (), (0,))
    assert plan.fingerprint != compile(mbp, {'query': 'b'*64}).fingerprint


@pytest.mark.parametrize('defect', ['input_occurrence', 'input_buffer', 'member_order',
                                  'cards', 'source_query', 'reduction_owner'])
def test_plan_rejects_stale_physical_or_owner_bindings_before_reverse(defect):
    model = star(); mbp = tape(model); owner = object(); binding = {'query': 'a'*64}
    plan = M.compile_demand(mbp, model['cards'], (0,), byte_cap=1 << 20,
                            guard=lambda: None, source_binding=binding, reduction_owner=owner)
    cards, check_owner = list(model['cards']), owner
    if defect == 'input_occurrence':
        old = mbp.inputs[0]
        mbp.inputs[0] = I.FT(old.scope, old.M.copy(), old.e, old.rho)
    elif defect == 'input_buffer': mbp.inputs[0].M = mbp.inputs[0].M.copy()
    elif defect == 'member_order': mbp.fwd[-1][1][0], mbp.fwd[-1][1][1] = mbp.fwd[-1][1][1], mbp.fwd[-1][1][0]
    elif defect == 'cards': cards[0] += 1
    elif defect == 'source_query': binding = {'query': 'b'*64}
    else: check_owner = object()
    with pytest.raises(ValueError):
        plan.check(mbp, cards, guard=lambda: None, source_binding=binding, reduction_owner=check_owner)
    assert all(output.M is not None for _, _, output in mbp.fwd)


def test_distinct_cloned_occurrences_are_not_merged_by_value_scope_or_tag(monkeypatch):
    model = star(duplicate=True); mbp = tape(model)
    assert mbp.inputs[0] is not mbp.inputs[4]
    mbp.inputs[4].tag = mbp.inputs[0].tag
    got, calls = trace_reverse(monkeypatch, I.backward_derivatives, mbp, model['cards'], target_inputs=(4,), plan_record={})
    assert id(mbp.inputs[4]) in got and id(mbp.inputs[0]) not in got
    assert any(call['want'] == (1,) for call in calls)
    assert_derivative_truth(model, mbp, got, (4,))


def test_skipped_consumers_release_messages_but_never_inputs_or_scalar_roots(monkeypatch):
    scopes = [(0, 4), (1, 2), (2, 3), (3, 4), (4, 5), (4, 6)]
    model = dict(cards=[2]*7, evidence={}, factors=[dict(scope=sc, values=list(map(F, [1, 2, 3, 5]))) for sc in scopes])
    old, new = tape(model), tape(model); inputs = [ft_bits(f) for f in new.inputs]
    expected = frozen_backward(old, model['cards'], math.inf)
    assert all(isinstance(output.M, np.ndarray) for _, _, output in new.fwd if output.scope)
    assert all(isinstance(value.M, np.ndarray) for value in new.inputs)
    message_refs = [weakref.ref(output.M) for _, _, output in new.fwd if output.scope]
    input_refs = [weakref.ref(value.M) for value in new.inputs]
    # A scalar reduction may store numpy.float64, which is not weak-referenceable.
    # Roots must remain owned by the tape; compare their identity and exact bits.
    roots = [(value, value.M, ft_bits(value)) for value in new.scalars]
    assert message_refs and input_refs and roots
    plans = []; compile_demand = M.compile_demand
    def capture(*args, **kwargs):
        plan = compile_demand(*args, **kwargs); plans.append(plan); return plan
    monkeypatch.setattr(M, 'compile_demand', capture)
    actual, calls = trace_reverse(monkeypatch, I.backward_derivatives, new, model['cards'],
                                  target_inputs=(0,), release=True, plan_record={})
    assert ft_bits(actual[id(new.inputs[0])]) == ft_bits(expected[id(old.inputs[0])])
    visited = {call['union'] for call in calls}
    assert any(tuple(sorted(set().union(*(set(f.scope) for f in bucket)))) not in visited
               and any(f.tag.startswith('msg:') for f in bucket) for _, bucket, _ in new.fwd)
    assert all(message.M is None for _, _, message in new.fwd if message.scope)
    assert all(root.M is not None for root in new.scalars)
    assert [ft_bits(f) for f in new.inputs] == inputs
    assert any(message.M is None for _, _, message in new.fwd), 'the existing PAC rebuild trigger must stay truthful'
    gc.collect()
    assert len(plans) == 1, 'the occurrence plan stays strongly held during the lifetime check'
    assert all(ref() is None for ref in message_refs), 'identity metadata must not retain released buffers'
    assert all(ref() is not None for ref in input_refs)
    assert len(new.scalars) == len(roots)
    for root, (owned, payload, bits) in zip(new.scalars, roots):
        assert root is owned and root.M is payload
        assert ft_bits(root) == bits


def test_optional_compiler_memory_refusal_happens_before_any_forward_release(monkeypatch):
    model = star(); old, new = tape(model), tape(model); before = [ft_bits(r) for _, _, r in new.fwd]
    reference = frozen_backward(old, model['cards'], math.inf)
    tiled = I.tiled_member_derivatives; entry = []; record = {}
    def observe(*args, **kwargs):
        if not entry: assert [ft_bits(r) for _, _, r in new.fwd] == before
        entry.append(True); return tiled(*args, **kwargs)
    monkeypatch.setattr(I, 'tiled_member_derivatives', observe)
    actual = I.backward_derivatives(new, model['cards'], math.inf, release=True,
                                   target_inputs=(0,), plan_byte_cap=0, plan_record=record)
    assert len(entry) == 5
    for i in range(4): assert ft_bits(actual[id(new.inputs[i])]) == ft_bits(reference[id(old.inputs[i])])
    assert record['status'] == 'FALLBACK' and record['refusal_kind'] == 'MEMORY'


@pytest.mark.parametrize('global_expiry', [False, True])
def test_optional_recognition_cutoff_is_local_but_outer_expiry_is_terminal(monkeypatch, global_expiry):
    model = star(); old, new = tape(model), tape(model)
    reference = frozen_backward(old, model['cards'], math.inf)
    before = [ft_bits(output) for _, _, output in new.fwd]
    clock = [0.]; visits = []; calls = []; compiler = M.compile_demand; tiled = I.tiled_member_derivatives
    record = {}
    def delayed_compile(*args, **kwargs):
        guard = kwargs['guard']
        def poll():
            visits.append(True)
            if len(visits) == 12: clock[0] = 10. if global_expiry else .2
            guard()
        return compiler(*args, **dict(kwargs, guard=poll))
    def observe(*args, **kwargs):
        if not calls: assert [ft_bits(output) for _, _, output in new.fwd] == before
        calls.append(True); return tiled(*args, **kwargs)
    monkeypatch.setattr(I, 'tnow', lambda: clock[0])
    monkeypatch.setattr(M, 'compile_demand', delayed_compile)
    monkeypatch.setattr(I, 'tiled_member_derivatives', observe)
    if global_expiry:
        with pytest.raises(I.Deadline):
            I.backward_derivatives(new, model['cards'], 10., release=True,
                                   target_inputs=(0,), plan_record=record)
        assert calls == [] and [ft_bits(output) for _, _, output in new.fwd] == before
    else:
        actual = I.backward_derivatives(new, model['cards'], 10., release=True,
                                       target_inputs=(0,), plan_record=record)
        assert record['status'] == 'FALLBACK' and record['refusal_kind'] == 'CONSTRUCTION_ALLOWANCE'
        assert len(calls) == 5
        for i in range(4): assert ft_bits(actual[id(new.inputs[i])]) == ft_bits(reference[id(old.inputs[i])])
    assert len(visits) == 12


def test_expiry_after_first_visited_step_does_not_leave_consumed_values_live(monkeypatch):
    model = star(); mbp = tape(model); calls = []; tiled = I.tiled_member_derivatives; record = {}
    # Expiry becomes visible only after the center consumer has completed its
    # final value read and released the leaf messages, not during a raw tile.
    monkeypatch.setattr(I, 'tnow', lambda: 10. if any(
        output.M is None for _, _, output in mbp.fwd if output.scope) else 0.)
    def observe(*args, **kwargs):
        result = tiled(*args, **kwargs); calls.append(True); return result
    monkeypatch.setattr(I, 'tiled_member_derivatives', observe)
    with pytest.raises(I.Deadline):
        I.backward_derivatives(mbp, model['cards'], 10., target_inputs=(0,), release=True, plan_record=record)
    assert calls == [True]
    assert all(message.M is None for _, _, message in mbp.fwd if message.scope)
    assert all(source.M is not None for source in mbp.inputs)
    assert all(root.M is not None for root in mbp.scalars)
    assert record['execution_counts'] == dict(reverse_steps=1, member_adjoints=1, root_seeds=1,
        skipped_steps=0, skipped_member_adjoints=3, completed=False)


def test_expiry_inside_a_visited_raw_tile_claims_no_completed_member_or_release(monkeypatch):
    model = star(); mbp = tape(model); before = [ft_bits(output) for _, _, output in mbp.fwd]
    inside = [False]; polls = []; clock = [0.]; record = {}; tiled = I.tiled_member_derivatives
    def now():
        if inside[0]:
            polls.append(True)
            if len(polls) == 2: clock[0] = 10.
        return clock[0]
    def observe(*args, **kwargs):
        inside[0] = True
        try: return tiled(*args, **kwargs)
        finally: inside[0] = False
    monkeypatch.setattr(I, 'tnow', now)
    monkeypatch.setattr(I, 'tiled_member_derivatives', observe)
    with pytest.raises(I.Deadline):
        I.backward_derivatives(mbp, model['cards'], 10., target_inputs=(0,), release=True,
                               tile_budget=8, plan_record=record)
    assert polls == [True, True] and [ft_bits(output) for _, _, output in mbp.fwd] == before
    assert record['execution_counts'] == dict(reverse_steps=0, member_adjoints=0, root_seeds=1,
        skipped_steps=0, skipped_member_adjoints=0, completed=False)


def test_unrequested_zero_component_is_still_a_global_zero_mass_refusal(monkeypatch):
    model = star(zero_component=True); mbp = tape(model)
    assert source_truth(model)[0] == 0 and float(I.ft_scalar_product(mbp.scalars).M) == 0.
    monkeypatch.setattr(I, 'tiled_member_derivatives', lambda *a, **k: pytest.fail('zero mass reached reverse arithmetic'))
    with pytest.raises(I.RangeRefused):
        I.backward_derivatives(mbp, model['cards'], math.inf, target_inputs=(0,), plan_record={})
