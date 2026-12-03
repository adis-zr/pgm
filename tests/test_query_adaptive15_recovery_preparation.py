"""Pinned preparation controls; operation counts are not elapsed-time claims.

The frozen integrated module and candidate use the same unchanged dependencies.
Execution belongs to the supervising test run, not to source preparation.
"""
import ast
from contextlib import contextmanager
from copy import deepcopy
from fractions import Fraction as F
import hashlib
import inspect
import math
from pathlib import Path
import subprocess
from types import ModuleType
from types import CodeType

import numpy as np
import pytest

from pgm.algorithms.block import integrated as I
from pgm.algorithms.block import recovery_plan as R
import test_query_adaptive14_recovery_inventory as inventory
import test_query_adaptive14_recovery_plan as plans
import test_query_adaptive14_recovery_wiring as wiring


ROOT = Path(__file__).resolve().parents[1]
SOURCE = 'src/pgm/algorithms/block/integrated.py'
BASE = '95fae1a759cdc1429b827fdc23d74bdd822a893b'
BASE_SHA256 = '922648bfcc74b9525268db21d18247447eea03309243adfad91b112c3263fbd7'


@pytest.fixture(scope='module')
def implementations():
    old = subprocess.check_output(['git', '-C', str(ROOT), 'show', BASE + ':' + SOURCE])
    assert hashlib.sha256(old).hexdigest() == BASE_SHA256
    baseline = ModuleType('pgm_frozen_recovery_preparation_95fae1a')
    baseline.__file__ = str(ROOT / SOURCE)
    exec(compile(old, '<frozen integrated 95fae1a>', 'exec'), baseline.__dict__)
    return ((baseline, old.decode()), (I, (ROOT / SOURCE).read_text()))


@contextmanager
def selected(monkeypatch, module):
    # recovery_plan keeps its integrated dependency in a module global. Bind
    # that dependency too, so baseline execution cannot call candidate replay.
    with monkeypatch.context() as patch:
        if 'program' not in inspect.signature(module.recover_query_table_float).parameters:
            old_replay = module.recover_query_table_float
            def reference_replay(*args, program=None, **kwargs):
                # Frozen reference predates executable plans; keep its arithmetic.
                return old_replay(*args, **kwargs)
            patch.setattr(module, 'recover_query_table_float', reference_replay)
        for helper in (R, inventory, plans, wiring):
            patch.setattr(helper, 'I', module)
        yield patch


def expression(node, **namespace):
    return eval(compile(ast.Expression(node), '<actual preparation expression>', 'eval'), namespace)


def interior_sorts(source):
    return [node for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == 'sorted' and node.args
            and isinstance(node.args[0], ast.Name) and node.args[0].id == 'interior']


@pytest.mark.parametrize('interior,ranks', [
    ([], {}), ([4], {4: 11}), ([8, 1, 6, 3], {8: 4, 1: 9, 6: 0, 3: 6}),
    ([8, 1, 6, 3], {8: 4, 1: 9, 6: 4, 3: 9}),
])
def test_both_actual_sort_keys_keep_stable_order_with_linear_rank_reads(implementations, interior, ranks):
    class Reads(dict):
        count = 0
        def __getitem__(self, key):
            self.count += 1
            return super().__getitem__(key)
    old_nodes, new_nodes = [interior_sorts(source) for _, source in implementations]
    assert len(old_nodes) == 2 and len(new_nodes) == 0
    original = list(interior)
    for old_node in old_nodes:
        old = Reads(ranks)
        a = expression(old_node, interior=interior, step_of=old)
        assert a == sorted(interior, key=ranks.__getitem__, reverse=True)
        assert old.count == 2 * len(interior) ** 2
        assert interior == original
    # PAC ordering now belongs to the shared inventory, consumed by both
    # executors. Exercise the real planner with the same stable-rank control.
    from types import SimpleNamespace
    from pgm.planning.recovery_resources import recovery_inventory
    new = Reads(ranks)
    items = recovery_inventory([SimpleNamespace(M=SimpleNamespace(size=1))],
        [SimpleNamespace(interior=interior)], {v:2 for v in interior},new)
    assert all(list(items[0].targets) == expression(node,interior=interior,step_of=Reads(ranks)) for node in old_nodes)
    assert new.count == len(interior)


def snapshot_expression(source):
    nodes = [node for node in ast.walk(ast.parse(source))
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
             and node.func.attr == 'append' and isinstance(node.func.value, ast.Name)
             and node.func.value.id == 'trace_ft']
    assert len(nodes) == 1
    return nodes[0]


def test_snapshot_preparation_still_adds_no_per_snapshot_closure_or_generator(implementations):
    # Round 21 makes execution a nested stage so a worker can consume successive
    # plans. Whole-solve closure-set identity is no longer the invariant. The
    # snapshot operation itself must still borrow without a per-snapshot closure.
    node = snapshot_expression(implementations[1][1])
    assert not any(isinstance(child, (ast.GeneratorExp, ast.ListComp, ast.Lambda))
                   for child in ast.walk(node))
    call=node.args[0]
    assert isinstance(call,ast.Call) and isinstance(call.func,ast.Name) and call.func.id=='tuple'
    mapped=call.args[0]
    assert isinstance(mapped,ast.Call) and isinstance(mapped.func,ast.Name) and mapped.func.id=='map'
    assert [arg.id for arg in mapped.args]==['conv','snap']


def test_actual_snapshot_construction_reuses_inner_containers_but_revalidates_values(monkeypatch, implementations):
    data = plans.fixture(3)
    results = []
    for module, source in implementations:
        snapshots, conversions = [], []
        def conv(factor):
            conversions.append(factor)
            return factor
        for snapshot in data['trace_ft']:
            expression(snapshot_expression(source), trace_ft=snapshots, conv=conv, snap=snapshot)
        assert conversions == [factor for snap in data['trace_ft'] for factor in snap]
        assert all(a is b for snap, old in zip(snapshots, data['trace_ft']) for a, b in zip(snap, old))
        copied_containers = copied_references = 0
        artifacts, bindings, charges = [], [], []
        with selected(monkeypatch, module) as patch:
            patch.setattr(module, 'tnow', lambda: 0.)
            for _ in range(3):
                plan, budget = plans.prepare(dict(data, trace_ft=snapshots), deadline=100.)
                try:
                    assert plan.trace_ft is not snapshots
                    for borrowed, retained in zip(snapshots, plan.trace_ft):
                        assert type(retained) is tuple
                        assert len(retained) == len(borrowed)
                        assert all(a is b for a, b in zip(borrowed, retained))
                        if retained is not borrowed:
                            copied_containers += 1
                            copied_references += len(borrowed)
                    bindings.append((plan.demand.input_fingerprint, plan.demand.fingerprint, deepcopy(plan.comparison)))
                    charges.append(budget.live)
                    with plans.materialize(plan, R.ALIGNED) as artifact:
                        values = plans.values(artifact)
                        artifacts.append((values.shape, values.tobytes(), tuple(artifact.rhos)))
                    # Tuples freeze reference membership, never FT values. A
                    # changed borrowed value must still fail fresh binding.
                    table = data['factors'][0].M
                    before = float(table.flat[0])
                    table.flat[0] = np.nextafter(before, math.inf)
                    try:
                        with pytest.raises(R.RecoveryRefused, match='BINDING'):
                            plans.materialize(plan, R.ALIGNED)
                    finally:
                        table.flat[0] = before
                finally:
                    plan.close()
                assert budget.live == 0
        results.append((artifacts, bindings, charges, copied_containers, copied_references, snapshots))
    old, new = results
    assert old[:3] == new[:3]
    assert all(type(snap) is list for snap in old[5])
    assert all(type(snap) is tuple for snap in new[5])
    assert old[3] == 3 * len(data['trace_ft']) > 0 and new[3] == 0
    assert old[4] == 3 * sum(map(len, data['trace_ft'])) > 0 and new[4] == 0


def dense_allocation_line(source):
    nodes = [node for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == 'Q' for t in node.targets)
             and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute)
             and node.value.func.attr == 'zeros']
    assert len(nodes) == 1
    return nodes[0].lineno


@contextmanager
def allocations(monkeypatch, module, source, *, refuse=False):
    calls = []
    original = np.zeros
    line = dense_allocation_line(source)
    def zeros(*args, **kwargs):
        caller = inspect.currentframe().f_back
        if (caller.f_code.co_filename == module.solve.__code__.co_filename
                and caller.f_code.co_name in ('solve','execute_table_stage') and caller.f_lineno == line):
            calls.append(args[0])
            if refuse: raise MemoryError('controlled dense Q allocation')
        return original(*args, **kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(np, 'zeros', zeros)
        yield calls


def wiring_run(monkeypatch, implementation, **kwargs):
    module, source = implementation
    snapshots = []
    prepare = R.prepare_recovery
    def preparation(**inputs):
        plan = prepare(**inputs)
        borrowed = inputs['trace_ft']
        snapshots.append(dict(types=tuple(type(snap) for snap in borrowed),
            copies=sum(a is not b for a, b in zip(borrowed, plan.trace_ft)),
            copied_references=sum(len(a) for a, b in zip(borrowed, plan.trace_ft) if a is not b),
            entries=sum(map(len, borrowed)), digest=plan.demand.input_fingerprint,
            reference_identity=all(x is y for a, b in zip(borrowed, plan.trace_ft) for x, y in zip(a, b))))
        return plan
    with selected(monkeypatch, module) as patch, allocations(monkeypatch, module, source) as calls:
        patch.setattr(R, 'prepare_recovery', preparation)
        result = wiring.run(monkeypatch, **kwargs)
    result['dense_allocations'] = calls
    result['snapshots'] = snapshots
    return result


def same_prefix(a, b):
    assert a['result']['answers'] == b['result']['answers']
    assert a['result']['outcome'] == b['result']['outcome']
    assert a['result']['positive_mass_witness'] == b['result']['positive_mass_witness']
    assert a['replays'] == b['replays']
    assert len(a['samples']) == len(b['samples'])
    assert len(a['batches']) == len(b['batches'])
    for (arrays_a, rng_a), (arrays_b, rng_b) in zip(a['samples'], b['samples']):
        assert rng_a == rng_b
        for x, y in zip(arrays_a, arrays_b): wiring.bits(x, y)
    for batch_a, batch_b in zip(a['batches'], b['batches']):
        for key in ('X', 'f', 'SB', 'SXX'): wiring.bits(batch_a[key], batch_b[key])
        for key in ('t', 'K', 'alpha', 'eps'): assert batch_a[key] == batch_b[key]
    assert len(a['responses']) == len(b['responses'])
    for (columns_a, rows_a), (columns_b, rows_b) in zip(a['responses'], b['responses']):
        assert columns_a == columns_b
        wiring.bits(rows_a, rows_b)
    for key in ('draws', 'Kq', 'sum_X', 'sum_X2', 'max_X', 'eps_num', 'rho_f', 'rho_X',
                'rho_cap', 'dense_blocks', 'shared_blocks', 'Z_over_Ucap_EB_interval'):
        assert a['result']['mechanism'].get(key) == b['result']['mechanism'].get(key), key


@pytest.mark.parametrize('demand', ['all', 'last', 'separator'])
@pytest.mark.parametrize('policy', ['legacy', 'common-core-1'])
def test_real_optional_and_incumbent_paths_keep_fixed_draws_columns_and_certificates(monkeypatch, implementations, demand, policy):
    old, new = [wiring_run(monkeypatch, impl, demand=demand, policy=policy) for impl in implementations]
    same_prefix(old, new)
    assert len(new['batches']) == 2
    assert old['dense_allocations'] == new['dense_allocations']
    assert len(old['snapshots']) == len(new['snapshots'])
    if policy == 'common-core-1' and demand != 'separator':
        assert len(new['snapshots']) == 1
        a, b = old['snapshots'][0], new['snapshots'][0]
        assert a['digest'] == b['digest'] and a['reference_identity'] and b['reference_identity']
        assert all(kind is list for kind in a['types']) and all(kind is tuple for kind in b['types'])
        assert a['copies'] == len(a['types']) > 0 and b['copies'] == 0
        assert a['copied_references'] == a['entries'] == b['entries'] > 0
        assert b['copied_references'] == 0


@pytest.mark.parametrize('fault', ['memory', 'planning', 'margin', 'chunk', 'global', 'rss'])
def test_optional_refusals_and_global_expiry_preserve_fallback_and_ownership(monkeypatch, implementations, fault):
    old, new = [wiring_run(monkeypatch, impl, fault=fault) for impl in implementations]
    same_prefix(old, new)
    # The existing harness also checks all plan/attempt reservations are closed.
    if fault == 'chunk':
        assert len(old['dense_allocations']) == 1 and new['dense_allocations'] == []
        assert new['result']['mechanism']['blocks_window_to_shared'] == 1
        assert not new['replays'] and len(new['batches']) == 2
    else:
        assert old['dense_allocations'] == new['dense_allocations']
    if fault in ('global', 'rss'):
        assert new['result']['published'] == 0 and not new['samples']


def cutoff_run(monkeypatch, implementation, cutoff, *, fail_dense=False):
    module, source = implementation
    clock = {'now': 100., 'reads': 0}
    samples, batches, replays, shared, inventories = [], [], [], [], []
    inv, sample, update = module._recovery_inventory, module.MBFloat.sample_batch, module.Certificate.update_batch
    replay, construct = module.recover_query_table_float, module.SharedBlock.__init__
    def recover_inventory(*args):
        result = inv(*args)
        inventories.append((tuple(result[0]), deepcopy(result[1])))
        clock['now'] = cutoff
        return result
    def sampling(self, rng, *args, **kwargs):
        if samples: raise module.Deadline('controlled stop after one complete batch')
        result = sample(self, rng, *args, **kwargs)
        samples.append((tuple(a.copy() for a in result), deepcopy(rng.bit_generator.state)))
        return result
    def updating(self, X, f):
        result = update(self, X, f)
        batches.append((X.tobytes(), f.tobytes(), self.t, self.alpha, self.eps))
        return result
    def recovering(*args):
        replays.append(args[1])
        return replay(*args)
    def constructing(self, *args, **kwargs):
        shared.append((tuple(args[2]), kwargs.get('target_variables')))
        return construct(self, *args, **kwargs)
    def now():
        clock['reads'] += 1
        return clock['now']
    with selected(monkeypatch, module) as patch, allocations(monkeypatch, module, source, refuse=fail_dense) as calls:
        patch.setattr(module, 'tnow', now)
        patch.setattr(module.BR, 'tnow', now)
        patch.setattr(module, '_recovery_inventory', recover_inventory)
        patch.setattr(module.MBFloat, 'sample_batch', sampling)
        patch.setattr(module.Certificate, 'update_batch', updating)
        patch.setattr(module, 'recover_query_table_float', recovering)
        patch.setattr(module.SharedBlock, '__init__', constructing)
        result = module.solve('<cutoff-control>', 10., model=inventory.model(), binding={'test': 'cutoff'},
            requested_queries=((3, 0),), route='pac', recovery_policy='legacy',
            table_cap=2, enum_cap=0, mb_cap=4, batch=64, check_s=0., seed=17,
            eps=F(1, 200), delta=F(1, 10**6), compute_deadline=109., return_deadline=110.,
            support_closure=False, evidence_expansion=False, layered_contraction=False,
            ancestral_response=False, crosscheck=False)
    return dict(result=result, samples=samples, batches=batches, replays=replays,
                shared=shared, inventories=inventories, allocations=calls, clock_reads=clock['reads'])


@pytest.mark.parametrize('cutoff', [104.5, 105., 105.5, 109.])
def test_preallocation_guard_omits_only_unusable_dense_table_and_keeps_hard_deadline(monkeypatch, implementations, cutoff):
    old, new = [cutoff_run(monkeypatch, impl, cutoff) for impl in implementations]
    for key in ('batches', 'replays', 'inventories'): assert old[key] == new[key]
    if cutoff < 109.: assert old['shared'] == new['shared']
    else: assert old['shared'] and not new['shared']  # admission precedes allocation
    assert old['result']['answers'] == new['result']['answers']
    assert old['result']['outcome'] == new['result']['outcome']
    assert old['result']['positive_mass_witness'] == new['result']['positive_mass_witness']
    assert len(old['samples']) == len(new['samples'])
    for (a, ra), (b, rb) in zip(old['samples'], new['samples']):
        assert ra == rb
        for x, y in zip(a, b): wiring.bits(x, y)
    assert len(old['allocations']) == 1
    if cutoff < 105.:
        assert new['clock_reads'] >= old['clock_reads'] + 1  # mandatory planning polls are charged
        assert new['allocations'] == old['allocations']
        assert new['replays'] == [3] and not new['shared']
    else:
        # The new guard replaces the old first-target expired-window read.
        assert new['clock_reads'] >= old['clock_reads']  # mandatory planning also polls
        assert not new['allocations'] and not new['replays']
        if cutoff < 109.: assert new['shared'] and new['shared'][0][1] == {3}
    if cutoff >= 109.:
        assert new['result']['outcome'] == 'DEADLINE'
        assert new['result']['published'] == 0 and not new['samples']
        assert old['result']['deadline_phase'] == 'shared_plan_entry'
        assert new['result']['deadline_phase'] == 'shared_computation_plan'
    else:
        assert len(new['batches']) == 1 and new['result']['positive_mass_witness'] is True


def test_only_expired_dense_allocation_failure_is_intentionally_avoided(monkeypatch, implementations):
    for impl in implementations:
        with pytest.raises(MemoryError, match='controlled dense Q allocation'):
            cutoff_run(monkeypatch, impl, 104.5, fail_dense=True)
    with pytest.raises(MemoryError, match='controlled dense Q allocation'):
        cutoff_run(monkeypatch, implementations[0], 105., fail_dense=True)
    new = cutoff_run(monkeypatch, implementations[1], 105., fail_dense=True)
    assert not new['allocations'] and not new['replays'] and new['shared']
    assert len(new['batches']) == 1 and new['result']['positive_mass_witness'] is True


@pytest.mark.parametrize('queries', [None, ((3, 0),), ((2, 0),), ()])
def test_all_source_forward_work_and_exact_global_mass_stay_unchanged(monkeypatch, implementations, queries):
    outcomes = []
    for module, _ in implementations:
        with selected(monkeypatch, module):
            outcomes.append(inventory.solve(monkeypatch, queries))
    old, new = outcomes
    for key in ('conversions', 'forwards', 'scalars', 'inventories'): assert old[key] == new[key]
    assert old['result']['answers'] == new['result']['answers']
    assert old['result']['positive_mass_witness'] is new['result']['positive_mass_witness'] is True
    mass, rows = inventory.truth(new['source'])
    z, rho = new['scalars'][0]
    assert z * (1 - rho) <= mass <= z * (1 + rho)
    for row in new['result']['answers']:
        if row['guarantee'] != 'NOT_PUBLISHED':
            assert F(row['lo']) <= rows[row['var']][row['state']] <= F(row['hi'])


@pytest.mark.parametrize('fault', ['unrequested_zero', 'unrequested_range'])
def test_unrequested_component_cannot_hide_invalid_source_or_zero_global_mass(monkeypatch, implementations, fault):
    outcomes = []
    for module, _ in implementations:
        with selected(monkeypatch, module):
            outcomes.append(inventory.solve(monkeypatch, ((3, 0),), route='pac',
                zero=fault == 'unrequested_zero', reject_source=5 if fault == 'unrequested_range' else None))
    old, new = outcomes
    assert old['conversions'] == new['conversions']
    assert old['result']['answers'] == new['result']['answers']
    expected = 'ZERO_EVIDENCE' if fault == 'unrequested_zero' else 'NUMERIC_RANGE_REFUSED'
    assert old['result']['outcome'] == new['result']['outcome'] == expected
    assert not new['samples'] and not new['inventories'] and new['result']['published'] == 0


def test_binding_fault_and_retained_byte_refusal_remain_typed(monkeypatch, implementations):
    for impl in implementations:
        with pytest.raises(R.RecoveryRefused, match='controlled source mismatch'):
            wiring_run(monkeypatch, impl, fault='binding')
    old, new = [wiring_run(monkeypatch, impl, recovery_cap=65536) for impl in implementations]
    assert old['result']['outcome'] == 'DEADLINE_PARTIAL'
    assert new['result']['outcome'] == 'DEADLINE_PARTIAL'
    assert new['result']['published'] == 0
    assert old['dense_allocations'] == []
    assert len(new['dense_allocations']) == 1
    record = new['result']['mechanism']['recovery_resource_plan']['decisions'][0]
    assert record['dense_required'] and not record['shared_admitted']
    assert 'MEMORY' in record['shared_refusal']
    assert new['result']['mechanism']['recovery_bytes_retained'] <= 65536
