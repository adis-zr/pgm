"""Independent seed-law checks and executable-plan ownership controls."""
from fractions import Fraction as F
import itertools
import math
import time
from unittest.mock import patch

import numpy as np
import pytest

from pgm.algorithms.quotient import coarse_envelope as CE
from pgm.algorithms.quotient import joint_proposal as JP
from pgm.algorithms.quotient.seed_plan import compile_seed_plan


def model(cards=(2, 3, 2), *, duplicate=False, zero=False, reversed_axes=False):
    m = CE.Canon()
    m.cards = list(cards)
    m.psi = [[F(a + 1, k + 1) for a in range(k)] for k in cards]
    m.orig_of = list(range(len(cards)))
    m.factors = []
    for v in range(len(cards) - 1):
        axes = (v + 1, v) if reversed_axes else (v, v + 1)
        values = [F((i * 7 + v) % 13 + 1, 13) for i in range(cards[v] * cards[v + 1])]
        m.factors.append((axes, values))
    if duplicate and m.factors:
        sc, values = m.factors[0]
        m.factors.append((tuple(sc), list(values)))
    if zero:
        m.psi[-1] = [F(0)] * cards[-1]
    return m


def clock():
    return CE.Clock(time.monotonic() + 60, {})


def target(m, assignment):
    value = math.prod(m.psi[v][a] for v, a in enumerate(assignment))
    for axes, values in m.factors:
        index = 0
        for v in axes:
            index = index * m.cards[v] + assignment[v]
        value *= values[index]
    return value


@pytest.mark.parametrize('duplicate,reversed_axes,zero', tuple(itertools.product((False, True), repeat=3)))
@pytest.mark.parametrize('fanin', [1, 2, 16])
def test_planned_seed_has_exact_normalized_law_and_dominates_original(duplicate, reversed_axes, zero, fanin):
    m = model(duplicate=duplicate, reversed_axes=reversed_axes, zero=zero)
    budget = CE.Budget(16 << 20)
    profile = dict(JP.PROFILE_PRODUCTION, fanin=fanin, V_seed=24)
    order = [1, 0, 2]
    plan = compile_seed_plan(m, order, profile, budget, clock())
    record = plan.record()
    try:
        # Execution must consume the schedule even when recognition is disabled.
        with patch.object(JP.JointCompile, '_groups', side_effect=AssertionError('executor regrouped')):
            prop, rec, owned = JP.compile_seed(m, order, profile, budget, clock(), plan=plan)
        cap = JP.to_fraction(prop.B)
        mass = F(0)
        for assignment in itertools.product(*map(range, m.cards)):
            q = prop.q_exact(assignment)
            mass += q
            assert q > 0
            assert target(m, assignment) <= cap * q
        assert mass == 1
        assert rec['zero_U'] == zero
        assert rec['executed_plan_fingerprint'] == record['fingerprint']
        assert rec['grouping_recognitions_during_execution'] == 0
        assert rec['checker']['cells_checked'] == (record['work']['group_checker_entries'] + record['work']['seed_checker_entries'])
        assert owned == record['retained_conditionals_bytes']
        assert rec['peak_owned_bytes'] == record['peak_execution_bytes']
        assert budget.live == owned + plan.metadata_bytes
        prop = None
        budget.release(owned)
    finally:
        plan.close()
    assert budget.live == 0


def test_plan_keeps_equal_factor_occurrences_and_source_layout():
    m = model(duplicate=True, reversed_axes=True)
    b = CE.Budget(16 << 20)
    p = compile_seed_plan(m, [1, 0, 2], JP.PROFILE_PRODUCTION, b, clock())
    assert len(p.sources) == len(m.cards) + len(m.factors)
    assert p.sources[3].layout == (1, 0)
    assert p.sources[3].axes == (0, 1)
    assert p.sources[3].tid != p.sources[-1].tid
    p.close()
    assert b.live == 0


@pytest.mark.parametrize('change', ['owner', 'scope', 'profile', 'order', 'closed', 'schedule'])
def test_stale_or_tampered_plan_refuses_before_source_conversion(change):
    m = model()
    b = CE.Budget(16 << 20)
    profile = dict(JP.PROFILE_PRODUCTION)
    order = [1, 0, 2]
    p = compile_seed_plan(m, order, profile, b, clock())
    try:
        if change == 'owner': m = model()
        elif change == 'scope': m.factors[0] = ((1, 0), m.factors[0][1])
        elif change == 'profile': profile['fanin'] = 2
        elif change == 'order': order = [0, 1, 2]
        elif change == 'closed': p.close()
        else: p.peak_execution_bytes -= 1
        with patch.object(JP, 'source_tables', side_effect=AssertionError('converted before binding')):
            with pytest.raises(CE.Defect):
                JP.compile_seed(m, order, profile, b, clock(), plan=p)
    finally:
        p.close()
    assert b.live == 0


@pytest.mark.parametrize('failure', ['memory', 'deadline', 'checker', 'execution_deadline'])
def test_failed_construction_releases_all_local_ownership(failure):
    m = model(duplicate=True)
    b = CE.Budget(16 << 20)
    b.charge(731, 'unrelated retained owner')
    c = clock()
    kwargs = {}
    if failure == 'memory': b.cap = 732
    elif failure == 'deadline': c.deadline = time.monotonic() - 1
    elif failure == 'execution_deadline': kwargs['deadline_fn'] = lambda: True
    from pgm.algorithms.quotient import check_joint
    if failure == 'checker':
        with patch.object(check_joint, 'check_stage', return_value=dict(ok=False, why='injected')):
            with pytest.raises(CE.Defect):
                JP.compile_seed(m, [1, 0, 2], JP.PROFILE_PRODUCTION, b, c, **kwargs)
    else:
        with pytest.raises((CE.Refused, JP.RefusedJoint)):
            JP.compile_seed(m, [1, 0, 2], JP.PROFILE_PRODUCTION, b, c, **kwargs)
    assert b.live == 731


def test_disconnected_zero_component_remains_a_global_obligation():
    m = model(cards=(2, 3, 2, 2), zero=True)
    m.factors = m.factors[:2]
    b = CE.Budget(16 << 20)
    prop, rec, owned = JP.compile_seed(m, [1, 0, 2, 3], JP.PROFILE_PRODUCTION, b, clock())
    assert prop.B[1] == 0
    assert rec['zero_U']
    assert rec['execution_plan']['work']['terminal_scalar_messages'] >= 2
    b.release(owned)
    assert b.live == 0


@pytest.mark.parametrize('kind', ['joint', 'global', 'residual'])
def test_planner_order_and_schedule_are_consumed_by_direct_stream(kind):
    from types import SimpleNamespace
    from pgm.algorithms.quotient.joint_stream import JointStream
    from pgm.algorithms.quotient.global_stream import GlobalStream
    from pgm.algorithms.quotient.residual_stream import ResidualStream
    from pgm.algorithms.quotient.unified_pac_planner import UPlanner, PAC_OPTS
    m = model(duplicate=True, reversed_axes=True)
    b = CE.Budget(16 << 20)
    parent = SimpleNamespace(kind='identity', M1=m, cards=m.cards,
        scopes=[sc for sc, _ in m.factors], order=[1, 0, 2], vol={'max_product': 12}, name='identity')
    received = []

    mode = {'joint': 'seed', 'global': 'global', 'residual': 'residual_joint'}[kind]
    def new_stream(kind, **kw):
        received.append(kw['seed_plan'].fingerprint)
        constructor = {'joint': JointStream, 'global': GlobalStream, 'residual': ResidualStream}[kind]
        return constructor(2, m, m, [], 1, F(1, 200), F(1, 1000000),
            dict(PAC_OPTS, budget_obj=b, seed_plan=kw['seed_plan'],
                 seed_order_max_volume=kw['seed_order_max_volume']), mode=mode)

    planner = SimpleNamespace(M=m, budget=b, adm=time.monotonic() + 30,
        joint_parent=lambda: parent, direct_kind=lambda: kind, direct_mode=lambda: mode,
        headroom=lambda: 16 << 20, new_stream=new_stream)
    stream = UPlanner.make_joint(planner)
    assert b.live == sum(getattr(stream, attr, 0) for attr in stream.OWNED_ATTRS)
    with patch.object(CE, 'elimination_order', side_effect=AssertionError('executor reordered')):
        with patch.object(JP.JointCompile, '_groups', side_effect=AssertionError('executor regrouped')):
            stream._j_order(time.monotonic() + 30)
            stream._j_seed(time.monotonic() + 30)
    assert stream.order == parent.order
    assert stream.mech['seed']['executed_plan_fingerprint'] == received[0]
    assert stream.seed_plan is None and stream.seed_plan_bytes == 0
    stream._close('test complete')
    assert b.live == 0
