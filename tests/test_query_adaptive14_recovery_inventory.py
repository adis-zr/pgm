"""Demand prunes inventory scans, never the full model or a kept block's work."""
from copy import deepcopy
from fractions import Fraction as F
from itertools import product
import json

import numpy as np
import pytest

from pgm.algorithms.block import integrated as I


def model(*, zero=False, duplicate=False):
    # A triangle retains three separator factors. Two attached trees contract
    # to separate unary blocks; the first contains two interior variables.
    factors = [((0, 1), [1, 2, 3, 4]), ((1, 2), [3, 5, 7, 11]),
               ((2, 0), [13, 17, 19, 23]), ((0, 3), [2, 1, 4, 3]),
               ((3, 4), [5, 2, 3, 7]), ((1, 5), [11, 5, 2, 13])]
    if duplicate: factors.append(((3, 4), [2, 3, 5, 7]))
    if zero:
        # The requested tree is positive; another retained component makes the
        # complete mass zero. Inventory selection must never hide this fact.
        factors.append(((6, 7), [0, 0, 0, 0]))
    return dict(cards=[2] * (8 if zero else 6), evidence={},
                factors=[dict(scope=sc, values=list(map(F, values))) for sc, values in factors])


def truth(source):
    """Independent complete-source rational enumeration, including source axes."""
    mass = F(0); numerators = [[F(0)] * c for c in source['cards']]
    for assignment in product(*(range(c) for c in source['cards'])):
        weight = F(1)
        for factor in source['factors']:
            offset = 0
            for v in factor['scope']:
                offset = offset * source['cards'][v] + assignment[v]
            weight *= factor['values'][offset]
        mass += weight
        for v, state in enumerate(assignment): numerators[v][state] += weight
    return mass, [[value / mass for value in row] for row in numerators] if mass else None


def frozen_inventory(live, fns, conv, trace_var, step_of, wanted):
    # Exact pre-change comprehensions. Demand did not affect this preparation.
    blockfac = {i: [conv(f) for f in fns if f.facs <= live[i].facs] for i in range(len(live))}
    iorder = {i: [trace_var[st] for st in sorted(step_of[u] for u in live[i].interior)]
              for i in range(len(live))}
    return blockfac, iorder


def prepared(monkeypatch, table_cap, *, duplicate=False):
    source = model(duplicate=duplicate); cards = source['cards']
    fns, const, scale, mult, factorless = I.BR.integerize(source)
    trace = []; order = []; stats = dict(elim_work=0, eliminations=0, query_work=0)
    monkeypatch.setattr(I.BR, 'tnow', lambda: 0.)
    live = I.BR.contract(fns, cards, table_cap, 10., stats, trace, order)
    assert const == scale == mult == 1 and not factorless
    cache = {}; conversions = []

    def conv(factor):
        if id(factor) not in cache:
            conversions.append(factor)
            cache[id(factor)] = I.ft_from_int(factor, cards)
        return cache[id(factor)]

    blocks = [conv(factor) for factor in live]
    trace_ft = [[conv(factor) for factor in snapshot] for _, snapshot in trace]
    return dict(source=source, fns=fns, live=live, blocks=blocks, trace=trace, trace_ft=trace_ft,
                trace_var={i: v for i, (v, _) in enumerate(trace)},
                step_of={v: i for i, v in enumerate(order)}, conv=conv, cache=cache,
                conversions=conversions)


@pytest.mark.parametrize('table_cap', [0, 2])
@pytest.mark.parametrize('targets', [None, frozenset({3}), frozenset({2}), frozenset()])
def test_real_contraction_inventory_removes_only_undemanded_scans(monkeypatch, table_cap, targets):
    p = prepared(monkeypatch, table_cap)
    wanted = lambda x: targets is None or x in targets
    checks = []

    class CountProvenance(frozenset):
        def __le__(self, other):
            checks.append((tuple(sorted(self)), tuple(sorted(other))))
            return super().__le__(other)

    for factor in p['fns']: factor.facs = CountProvenance(factor.facs)
    initial = tuple(p['conversions']); cache_ids = {key: id(value) for key, value in p['cache'].items()}
    args = (p['live'], p['fns'], p['conv'], p['trace_var'], p['step_of'], wanted)
    old_factors, old_order = frozen_inventory(*args)
    old_checks = tuple(checks); checks.clear()
    factors, order = I._recovery_inventory(*args)
    selected = [i for i, block in enumerate(p['live']) if any(wanted(v) for v in block.interior)]
    assert list(factors) == list(order) == selected
    assert len(old_checks) == len(p['live']) * len(p['fns'])
    assert len(checks) == len(selected) * len(p['fns'])
    # Each retained list is the same complete ordered source list and order,
    # not a projection onto just the requested variable.
    for i in selected:
        assert factors[i] == old_factors[i] and order[i] == old_order[i]
        assert all(a is b for a, b in zip(factors[i], old_factors[i]))
        assert set(order[i]) == set(p['live'][i].interior)
    assert tuple(p['conversions']) == initial
    assert {key: id(value) for key, value in p['cache'].items()} == cache_ids
    assert all(id(factor) in p['cache'] for factor in p['fns'])
    if table_cap == 2:
        assert len(p['fns']) == 6 and len(p['live']) == 5
        assert len(p['trace']) == 3 and {v for v, _ in p['trace']} == {3, 4, 5}
        if targets == {3}:
            assert len(selected) == 1 and len(checks) == 6 < len(old_checks) == 30
            assert len(factors[selected[0]]) == 2 and set(order[selected[0]]) == {3, 4}
    else:
        assert not p['trace'] and not selected and len(old_checks) == 36 and not checks


def test_duplicate_scope_occurrences_remain_distinct_inside_a_kept_block(monkeypatch):
    p = prepared(monkeypatch, 2, duplicate=True)
    args = (p['live'], p['fns'], p['conv'], p['trace_var'], p['step_of'], lambda x: x == 3)
    full, full_order = frozen_inventory(*args)
    selected, order = I._recovery_inventory(*args)
    assert len(selected) == 1
    i = next(iter(selected))
    assert selected[i] == full[i] and order[i] == full_order[i]
    assert [tuple(sorted(f.facs)) for f in selected[i]] == [(3,), (4,), (6,)]
    assert len({id(f) for f in selected[i]}) == 3 and set(order[i]) == {3, 4}


def solve(monkeypatch, queries, *, reference=False, route='exact', table_cap=2,
          zero=False, reject_source=None, shared=False):
    source = model(zero=zero); inventories = []; conversions = []; samples = []; updates = []; zstates = []; scalars = []; forwards = []
    original_inventory = I._recovery_inventory
    convert, sample, update, zupdate = I.ft_from_int, I.MBFloat.sample_batch, I.Certificate.update_batch, I.ZCertificate.update_batch
    scalar_product = I.ft_scalar_product
    construct = I.MBFloat.__init__

    def ft_state(factor):
        return (factor.scope, factor.M.shape, factor.M.dtype.str, factor.M.tobytes(),
                factor.e, factor.rho, factor.R, tuple(factor.interior), tuple(sorted(factor.facs)))

    def construction(self, *args, **kwargs):
        construct(self, *args, **kwargs)
        forwards.append((tuple(ft_state(f) for f in self.inputs),
                         tuple((v, tuple(ft_state(f) for f in bucket), ft_state(output))
                               for v, bucket, output in self.fwd),
                         tuple(ft_state(f) for f in self.scalars)))

    def inventory(live, fns, conv, trace_var, step_of, wanted):
        fn = frozen_inventory if reference else original_inventory
        result = fn(live, fns, conv, trace_var, step_of, wanted)
        inventories.append(dict(keys=tuple(result[0]),
            factors={i: tuple(tuple(sorted(f.facs)) for f in fs) for i, fs in result[0].items()},
            order={i: tuple(vs) for i, vs in result[1].items()},
            wanted=tuple(i for i, b in enumerate(live) if any(wanted(x) for x in b.interior))))
        return result

    def conversion(factor, cards):
        conversions.append((factor.scope, tuple(sorted(factor.facs)), tuple(factor.interior)))
        if reject_source is not None and factor.facs == {reject_source} and not factor.interior:
            raise I.RangeRefused('controlled unrequested source conversion refusal')
        return convert(factor, cards)

    def sampling(self, rng, *args, **kwargs):
        if samples: raise I.Deadline('controlled cutoff after one complete batch')
        answer = sample(self, rng, *args, **kwargs)
        samples.append((tuple((a.shape, a.dtype.str, a.tobytes()) for a in answer), deepcopy(rng.bit_generator.state)))
        return answer

    def updating(self, X, f):
        answer = update(self, X, f)
        updates.append((X.shape, X.tobytes(), f.shape, f.tobytes(), deepcopy(vars(self))))
        return answer

    def z_updating(self, X):
        answer = zupdate(self, X); zstates.append(deepcopy(vars(self))); return answer

    def scalar(fts):
        answer = scalar_product(fts)
        scalars.append((F(float(answer.M)) * F(2) ** answer.e, answer.rho))
        return answer

    with monkeypatch.context() as patch:
        patch.setattr(I, 'tnow', lambda: 100.); patch.setattr(I.BR, 'tnow', lambda: 100.)
        patch.setattr(I, '_recovery_inventory', inventory)
        patch.setattr(I, 'ft_from_int', conversion)
        patch.setattr(I.MBFloat, '__init__', construction)
        patch.setattr(I.MBFloat, 'sample_batch', sampling)
        patch.setattr(I.Certificate, 'update_batch', updating)
        patch.setattr(I.ZCertificate, 'update_batch', z_updating)
        patch.setattr(I, 'ft_scalar_product', scalar)
        if shared: patch.setattr(I, 'recover_query_table_float', lambda *a, **k: None)
        result = I.solve('<inventory>', 10., model=source, binding={'test': 'inventory'},
            requested_queries=queries, route=route, table_cap=table_cap, enum_cap=0,
            mb_cap=16 if route == 'exact' else 4, batch=64, check_s=0., seed=17,
            eps=F(1, 200), delta=F(1, 10**6), crosscheck=False, recovery_policy='legacy',
            compute_deadline=109., return_deadline=110., support_closure=False,
            evidence_expansion=False, layered_contraction=False, ancestral_response=False)
    if result['outcome'] != 'ZERO_EVIDENCE': json.dumps(result, default=str, allow_nan=False)
    return dict(result=result, inventories=inventories, conversions=conversions, samples=samples,
                updates=updates, zstates=zstates, scalars=scalars, forwards=forwards, source=source)


def same_array_state(actual, expected):
    assert actual.keys() == expected.keys()
    for key in actual:
        a, b = actual[key], expected[key]
        if isinstance(a, np.ndarray):
            assert a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes(), key
        else: assert a == b, key


@pytest.mark.parametrize('queries', [None, ((3, 0),), ((2, 0),), ()])
@pytest.mark.parametrize('table_cap', [0, 2])
def test_exact_solve_matches_frozen_inventory_and_independent_full_mass(monkeypatch, queries, table_cap):
    old = solve(monkeypatch, queries, reference=True, table_cap=table_cap)
    new = solve(monkeypatch, queries, table_cap=table_cap)
    a, b = new['result'], old['result']
    assert a['answers'] == b['answers'] and a['outcome'] == b['outcome']
    assert a['positive_mass_witness'] is b['positive_mass_witness'] is True
    assert a['mechanism']['exact_route'] == b['mechanism']['exact_route']
    assert a['mechanism']['memory_policy'] == b['mechanism']['memory_policy']
    assert new['conversions'] == old['conversions']
    assert new['forwards'] == old['forwards'] and len(new['forwards']) == 1
    assert len(new['inventories']) == len(old['inventories']) == 1
    assert new['inventories'][0]['keys'] == new['inventories'][0]['wanted']
    mass, marginals = truth(new['source']); assert mass > 0
    assert new['scalars'] == old['scalars'] and new['scalars']
    # The first scalar product is the complete global normalizer, before any
    # reverse seed products. The source has integer values and unit scale.
    z, rho = new['scalars'][0]
    assert z * (1 - rho) <= mass <= z * (1 + rho)
    rows = [row for row in a['answers'] if row['guarantee'] != 'NOT_PUBLISHED']
    assert rows
    for row in rows: assert F(row['lo']) <= marginals[row['var']][row['state']] <= F(row['hi'])
    if queries == ():
        assert a['mechanism']['query_scope']['fallback'].startswith('global recovery retained')


@pytest.mark.parametrize('shared', [False, True])
@pytest.mark.parametrize('queries', [None, ((3, 0),), ((2, 0),), ()])
def test_fixed_complete_pac_batch_keeps_rng_responses_global_mass_and_risk(monkeypatch, queries, shared):
    old = solve(monkeypatch, queries, reference=True, route='pac', shared=shared)
    new = solve(monkeypatch, queries, route='pac', shared=shared)
    assert new['samples'] == old['samples'] and len(new['samples']) == 1
    assert len(new['updates']) == len(old['updates']) == len(new['zstates']) == len(old['zstates']) == 1
    assert new['updates'][0][:4] == old['updates'][0][:4]
    same_array_state(new['updates'][0][4], old['updates'][0][4])
    same_array_state(new['zstates'][0], old['zstates'][0])
    assert new['conversions'] == old['conversions']
    assert new['forwards'] == old['forwards'] and len(new['forwards']) == 1
    a, b = new['result'], old['result']
    assert a['answers'] == b['answers'] and a['positive_mass_witness'] is b['positive_mass_witness'] is True
    for key in ('draws', 'Kq', 'sum_X', 'sum_X2', 'max_X', 'eps_num', 'rho_f', 'rho_X', 'rho_cap',
                'dense_blocks', 'shared_blocks', 'E_tot', 'batch_used', 'Z_over_Ucap_EB_interval'):
        assert a['mechanism'][key] == b['mechanism'][key], key
    assert a['mechanism']['draws'] == 64
    if queries != ((2, 0),):
        assert a['mechanism']['shared_blocks' if shared else 'dense_blocks'] > 0


@pytest.mark.parametrize('route', ['exact', 'pac'])
def test_unrequested_disconnected_zero_keeps_global_refusal(monkeypatch, route):
    old = solve(monkeypatch, ((3, 0),), reference=True, route=route, zero=True)
    new = solve(monkeypatch, ((3, 0),), route=route, zero=True)
    for run in (old, new):
        assert run['result']['outcome'] == 'ZERO_EVIDENCE'
        assert run['result']['published'] == 0 and not run['result']['positive_mass_witness']
        assert not run['inventories'] and not run['samples']
    assert new['result']['answers'] == old['result']['answers']


@pytest.mark.parametrize('table_cap', [0, 2])
@pytest.mark.parametrize('source_index', [1, 5])
def test_unused_source_conversion_refusal_precedes_inventory_unchanged(monkeypatch, table_cap, source_index):
    old = solve(monkeypatch, ((3, 0),), reference=True, table_cap=table_cap, reject_source=source_index)
    new = solve(monkeypatch, ((3, 0),), table_cap=table_cap, reject_source=source_index)
    assert new['conversions'] == old['conversions']
    for run in (old, new):
        assert run['result']['outcome'] == 'NUMERIC_RANGE_REFUSED'
        assert run['result']['published'] == 0 and not run['inventories']
        assert run['result']['refusal'] == 'controlled unrequested source conversion refusal'
