"""Independent prospective controls for complete optional-action ownership.

Written from immutable b0 and the static accounting contract before reading the
replacement implementation.  No solver or sleep is needed: clock time advances
only in named operations.  The real dispatch, probe, prepare, terminal recovery,
typed refusal handler, stream close, and base perform wrapper are exercised.
This draft has not been imported or executed.
"""
from fractions import Fraction as F
from types import SimpleNamespace

import pytest

from pgm.algorithms.quotient import pac_actions as PA
from pgm.algorithms.quotient import unified_pac_planner as UPP


class ManualClock:
    def __init__(self):
        self.now = 10.0
        self.costs = {}
        self.errors = {}
        self.events = []

    def __call__(self):
        return self.now

    def touch(self, name):
        self.events.append(name)
        self.now += self.costs.get(name, 0.0)
        error = self.errors.pop(name, None)
        if error is not None:
            raise error


class Stream:
    """Small operation fixture; close/release uses the real stream boundary."""
    OWNED_ATTRS = ('owned_bytes',)
    _close = PA.Stream._close

    def __init__(self, clock, kind='lifted'):
        self.clock = clock
        self.kind = kind
        self.label = 'fixture-' + kind
        self.stage = 'READY'
        self.closed_reason = None
        self.mech = {}
        self.pending = {'retained': True}
        self.retained_bytes = self.owned_bytes = 16
        self.owned_ref = object()
        self.releases = []
        self.opts = {'budget_obj': SimpleNamespace(release=self.release)}
        self.allowance_end = 40.0
        self.preparations = []
        self.batch_deadlines = []
        self.action_deadlines = []
        self.draws = self.batches = self.rng_steps = 0
        self.pub = {}
        self.Kq = 2
        self.witness = True
        self.deterministic_rows = None
        self.Z = F(1)
        self.scale_to_original = F(1)
        self.next_prepare_stage = 'READY'

    def release(self, count):
        assert self.owned_ref is None
        self.releases.append(count)

    def _drop_owned(self):
        self.clock.touch('close')
        self.owned_ref = None
        return ['owned_ref']

    def live(self):
        return self.stage not in ('COMPLETE', 'CLOSED')

    def ready(self):
        return self.stage == 'READY'

    def all_published(self):
        # Stop the controlled stream after one batch/check pair.
        return len(self.pub) == self.Kq

    def batch(self, deadline, admission):
        self.batch_deadlines.append((deadline, admission))
        self.clock.touch('batch')
        self.draws += 8
        self.batches += 1
        self.rng_steps += 1
        return 'COMMITTED'

    def check(self):
        self.clock.touch('check')
        self.pub[0] = (F(1, 4), F(1, 4))
        self.pub[1] = (F(3, 4), F(3, 4))

    def max_unresolved_width(self):
        self.clock.touch('width')
        return 1.0

    def prepare(self, deadline, cdead=None, until=None):
        self.preparations.append((deadline, cdead, until))
        self.clock.touch('prepare')
        self.stage = self.next_prepare_stage
        return self.stage

    def pilot_action(self, deadline):
        self.action_deadlines.append(('pilot', deadline))
        self.clock.touch('pilot')
        return {'status': 'COMPLETE', 'draws': 8, 'batches': 1}

    def optimize_action(self, deadline, admission):
        self.action_deadlines.append(('optimize', deadline, admission))
        self.clock.touch('optimize')
        return {'status': 'KEPT_INCUMBENT', 'transaction': {}}

    def refine_action(self, deadline, admission):
        self.action_deadlines.append(('refine', deadline, admission))
        self.clock.touch('refine')
        return {'status': 'KEPT_INCUMBENT'}

    def activation_action(self, deadline):
        self.action_deadlines.append(('activate', deadline))
        self.clock.touch('activate')
        return {'status': 'COMPLETE', 'draws': 8, 'batches': 1}

    def decode_rows(self, rows, stream):
        assert stream is self and rows == {0: (F(1, 4), F(1, 4))}
        self.clock.touch('decode')
        return {(0, 0): rows[0]}

    def Z_original(self):
        self.clock.touch('mass')
        return self.Z * self.scale_to_original


def fixture(monkeypatch, kind='lifted'):
    clock = ManualClock()
    monkeypatch.setattr(UPP, 'tnow', clock)
    monkeypatch.setattr(UPP.UP, 'tnow', clock)
    p = UPP.UPlanner.__new__(UPP.UPlanner)
    p.t_start = 0.0
    p.adm = 50.0
    p.hard = 51.0
    p.cdead = 40.0
    p.t_mark = clock.now
    p.E = 20.0
    p.E_used = 3.0
    p.force_stream = None
    p.policy8 = False
    p.lifted = True
    p.joint = 'joint' if kind == 'joint' else None
    p.glob = 'global' if kind == 'global' else None
    p.residual = 'residual_joint' if kind == 'residual' else None
    p.joint_refused = None
    p.primary = object()
    p.original_primary = p.primary
    p.streams = []
    p.actions = []
    p.risk_ledger = [('existing', 'delta/2')]
    p.out = {'actions': p.actions, 'mechanism': {'positive_mass_witness': True}}
    p.M = SimpleNamespace(fixed_rows={})
    p.inventory = [(0, 0), (0, 1)]
    p.orig_to_canon = {0: 0}
    p.retained = {}
    p.complete = False
    p.stats = {}
    p.lift_cands = []
    p.lift_discovery_tried = False
    p.fast_bits_refused = False
    p.W = lambda: p.adm - clock.now
    p.stream_forecast = lambda stream: None
    stream = Stream(clock, kind)

    def log_action(**record):
        clock.touch('log:' + record['action'])
        p.actions.append(record)
        return record

    def checkpoint():
        clock.touch('checkpoint')

    def snapshot():
        clock.touch('snapshot')
        # Real try_finish still inspects the full inventory and the witness.
        return {(0, 0): {'lo': F(1, 4), 'hi': F(1, 4),
                         'point': F(1, 4), 'guarantee': 'EXACT'}}

    def construct(*args):
        clock.touch('construct')
        p.streams.append(stream)
        p.risk_ledger.append(('optional', 'delta/4'))
        return stream

    p.log_action = log_action
    p.record_checkpoint = checkpoint
    p.snapshot = snapshot
    p.make_lifted = construct
    p.make_joint = construct
    return p, stream, clock


def decision(kind, stream=None, deadline=40.0):
    return {'kind': kind, 'stream': stream, 'deadline': deadline,
            'record': {}, 'approx': object(), 'parent': SimpleNamespace(name='parent')}


def start(p, clock):
    return p.E_used, clock.now, list(p.risk_ledger)


def assert_charge(p, clock, before, *, charged=True, risk_unchanged=True):
    old_used, old_now, old_risk = before
    elapsed = clock.now - old_now
    assert elapsed > 0, 'a zero-duration fixture cannot establish ownership'
    assert p.E_used == pytest.approx(old_used + (elapsed if charged else 0.0))
    if risk_unchanged:
        assert p.risk_ledger == old_risk
    assert p.adm == 50.0 and p.hard == 51.0 and p.cdead == 40.0


def probe_costs(clock):
    clock.costs.update(batch=0.25, check=0.125, width=0.25,
                       checkpoint=0.5, snapshot=0.75)
    clock.costs['log:probe_stream'] = 0.375


def test_probe_charges_real_success_tail_including_snapshot(monkeypatch):
    p, stream, clock = fixture(monkeypatch)
    probe_costs(clock)
    before = start(p, clock)
    assert p._probe(stream, 20.0) is None
    assert clock.now - before[1] == 2.25
    assert clock.events == ['batch', 'check', 'width', 'log:probe_stream',
                            'checkpoint', 'snapshot']
    assert_charge(p, clock, before)
    assert stream.batch_deadlines == [(20.0, 50.0)]
    assert stream.draws == 8 and stream.rng_steps == 1


@pytest.mark.parametrize('kind', ['probe', 'joint_pilot', 'joint_refine',
                                  'global_optimize', 'residual_optimize'])
@pytest.mark.parametrize('direct', [False, True])
def test_every_charged_stream_action_owns_its_dynamic_tail(monkeypatch, kind, direct):
    p, stream, clock = fixture(monkeypatch)
    probe_costs(clock)
    clock.costs.update(pilot=0.25, refine=0.25, optimize=0.25)
    clock.costs['log:' + kind] = 0.5
    before = start(p, clock)
    d = decision(kind, stream)
    if direct:
        result = p._perform_stream_action(kind, d, clock.now)
    else:
        result = p.perform(d)  # Real base wrapper must not add a second debit.
        assert p.t_mark == clock.now
    assert result is None
    assert_charge(p, clock, before)
    if kind != 'probe':
        assert clock.events[0] in ('pilot', 'refine', 'optimize')
    assert stream.stage == 'READY' and stream.owned_bytes == 16


@pytest.mark.parametrize('error_type', [UPP.Refused, PA.StreamRefused])
@pytest.mark.parametrize('failure', ['pilot', 'log:joint_pilot', 'checkpoint', 'snapshot'])
def test_typed_failure_debits_prefix_tail_and_real_close_once(monkeypatch, error_type, failure):
    p, stream, clock = fixture(monkeypatch, 'joint')
    clock.costs.update(pilot=2.0, checkpoint=1.0, snapshot=1.0, close=4.0)
    clock.costs['log:joint_pilot'] = 0.5
    clock.errors[failure] = error_type('MEMORY', 'injected at ' + failure)
    before = start(p, clock)
    assert p.perform(decision('joint_pilot', stream)) is None
    assert_charge(p, clock, before)
    assert stream.stage == 'CLOSED' and stream.pending is None
    assert stream.owned_ref is None and stream.releases == [16]
    assert stream.owned_bytes == 0
    assert p.actions[-1]['status'] == 'REFUSED_MEMORY'
    assert 'close' in clock.events
    assert p.primary is p.original_primary


@pytest.mark.parametrize('failure', ['close', 'log:joint_pilot'])
def test_refusal_cleanup_exception_is_charged_and_owner_does_not_leak(monkeypatch, failure):
    p, stream, clock = fixture(monkeypatch, 'joint')
    clock.costs.update(pilot=1.0, close=0.5)
    clock.costs['log:joint_pilot'] = 0.25
    clock.errors['pilot'] = UPP.Refused('MEMORY', 'core refusal')
    error = RuntimeError('cleanup failed')
    clock.errors[failure] = error
    before = start(p, clock)
    with pytest.raises(RuntimeError, match='cleanup failed') as raised:
        p.perform(decision('joint_pilot', stream))
    assert raised.value is error
    assert_charge(p, clock, before)
    assert p.t_mark == clock.now
    # Unowned time between actions must not be swept into a leaked old owner.
    settled = p.E_used
    clock.costs['idle'] = 5.0
    clock.touch('idle')
    replacement = Stream(clock)
    probe_costs(clock)
    second = start(p, clock)
    p._probe(replacement, 40.0)
    assert second[0] == settled
    assert_charge(p, clock, second)


@pytest.mark.parametrize('failure', ['batch', 'check', 'width', 'log:probe_stream',
                                    'checkpoint', 'snapshot'])
@pytest.mark.parametrize('error_type', [UPP.Refused, RuntimeError])
def test_direct_probe_exception_keeps_whole_charge_and_propagates(monkeypatch, failure, error_type):
    p, stream, clock = fixture(monkeypatch)
    probe_costs(clock)
    error = (error_type('BITS', 'probe failure') if error_type is UPP.Refused
             else error_type('probe failure'))
    clock.errors[failure] = error
    before = start(p, clock)
    with pytest.raises(error_type) as raised:
        p._probe(stream, 30.0)
    assert raised.value is error
    assert_charge(p, clock, before)
    # A direct leaf retains its historical propagation, not dispatch-only close.
    assert stream.stage == 'READY' and stream.releases == []
    settled = p.E_used
    clock.costs['idle'] = 5.0
    clock.touch('idle')
    second = start(p, clock)
    p._probe(Stream(clock), 40.0)
    assert second[0] == settled
    assert_charge(p, clock, second)


def test_lifted_nested_probe_exception_keeps_prior_stages_and_risk(monkeypatch):
    p, stream, clock = fixture(monkeypatch)
    stream.stage = 'INIT'
    clock.costs.update(construct=0.25, prepare=0.25, batch=0.5)
    clock.costs['log:stream_constructor'] = 0.125
    clock.costs['log:prepare_stream'] = 0.125
    error = UPP.Refused('BITS', 'first probe batch')
    clock.errors['batch'] = error
    before = start(p, clock)
    with pytest.raises(UPP.Refused) as raised:
        p.perform(decision('create_lifted'))
    assert raised.value is error
    assert clock.events[-1] == 'batch'
    assert_charge(p, clock, before, risk_unchanged=False)
    assert p.risk_ledger == before[2] + [('optional', 'delta/4')]
    assert p.streams == [stream] and p.primary is p.original_primary
    assert stream.stage == 'READY' and stream.releases == []


def terminal(stream):
    stream.stage = 'INIT'
    stream.next_prepare_stage = 'COMPLETE'
    stream.mech['terminal'] = 'EXACT'
    stream.deterministic_rows = {0: {'lo': F(1, 4), 'hi': F(1, 4)}}


@pytest.mark.parametrize('charge', [False, True])
@pytest.mark.parametrize('dispatch', [False, True])
def test_terminal_recovery_is_inside_preparation_scope(monkeypatch, charge, dispatch):
    p, stream, clock = fixture(monkeypatch)
    terminal(stream)
    if not charge:
        p.primary = stream
    clock.costs.update(prepare=0.25, decode=0.5, mass=0.125, snapshot=0.75)
    clock.costs['log:prepare_stream'] = 0.125
    clock.costs['log:stream_deterministic_rows'] = 0.25
    before = start(p, clock)
    result = (p.perform(decision('prepare', stream, 30.0)) if dispatch
              else p._prepare(stream, 30.0, charge=charge))
    assert result is None
    assert_charge(p, clock, before, charged=charge)
    assert clock.events == ['prepare', 'log:prepare_stream', 'decode', 'mass',
                            'log:stream_deterministic_rows', 'snapshot']
    assert p.retained == {(0, 0): (F(1, 4), F(1, 4))}
    assert p.out['mechanism']['positive_mass_witness'] is True
    assert p.out['Z_enclosure']['lo'] == p.out['Z_enclosure']['hi'] == '1'
    assert stream.stage == 'COMPLETE' and stream.releases == []


@pytest.mark.parametrize('failure', ['decode', 'mass', 'log:stream_deterministic_rows', 'snapshot'])
def test_terminal_exception_keeps_preparation_and_terminal_charge(monkeypatch, failure):
    p, stream, clock = fixture(monkeypatch)
    terminal(stream)
    clock.costs.update(prepare=0.25, decode=0.5, mass=0.125, snapshot=0.75)
    clock.costs['log:stream_deterministic_rows'] = 0.25
    error = OverflowError('terminal failure')
    clock.errors[failure] = error
    before = start(p, clock)
    with pytest.raises(OverflowError, match='terminal failure') as raised:
        p._prepare(stream, 30.0, charge=True)
    assert raised.value is error
    assert_charge(p, clock, before)
    assert stream.stage == 'COMPLETE' and stream.releases == []


@pytest.mark.parametrize('error_type', [None, UPP.Refused, RuntimeError])
def test_fast_lift_discovery_and_refusal_record_are_owned(monkeypatch, error_type):
    p, stream, clock = fixture(monkeypatch)
    candidate = SimpleNamespace(name='lift', cards=[2], R_bits_discarded=None, charged=8)
    def discover(parent, guard):
        clock.touch('discovery')
        return candidate
    p.discover_fast_lift_only = discover
    clock.costs['discovery'] = 0.5
    clock.costs['log:discover_fast_lift'] = 0.25
    if error_type is not None:
        error = (error_type('MEMORY', 'discovery failed') if error_type is UPP.Refused
                 else error_type('discovery failed'))
        clock.errors['discovery'] = error
    before = start(p, clock)
    if error_type is RuntimeError:
        with pytest.raises(RuntimeError, match='discovery failed') as raised:
            p.perform(decision('discover_fast_lift'))
        assert raised.value is error
    else:
        assert p.perform(decision('discover_fast_lift')) is None
    assert_charge(p, clock, before)
    assert p.lift_discovery_tried is True
    assert p.lift_cands == ([candidate] if error_type is None else [])


def test_discovery_refusal_log_exception_keeps_both_costs(monkeypatch):
    p, stream, clock = fixture(monkeypatch)
    def discover(parent, guard):
        clock.touch('discovery')
        raise UPP.Refused('MEMORY', 'controlled discovery refusal')
    p.discover_fast_lift_only = discover
    clock.costs['discovery'] = 0.5
    clock.costs['log:discover_fast_lift'] = 0.25
    error = RuntimeError('refusal record failed')
    clock.errors['log:discover_fast_lift'] = error
    before = start(p, clock)
    with pytest.raises(RuntimeError, match='refusal record failed') as raised:
        p.perform(decision('discover_fast_lift'))
    assert raised.value is error
    assert_charge(p, clock, before)
    assert p.lift_cands == []


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
@pytest.mark.parametrize('forced', [False, True])
def test_creation_nested_helpers_account_once_with_primary_exemptions(monkeypatch, kind, forced):
    p, stream, clock = fixture(monkeypatch, kind)
    p.force_stream = kind if forced else None
    stream.stage = 'INIT'
    clock.costs.update(construct=0.25, prepare=0.25)
    probe_costs(clock)
    for name in ('stream_constructor', 'create_joint', 'prepare_stream'):
        clock.costs['log:' + name] = 0.125
    before = start(p, clock)
    p.perform(decision('create_lifted' if kind == 'lifted' else 'create_joint'))
    assert_charge(p, clock, before, charged=not forced, risk_unchanged=False)
    assert p.risk_ledger == before[2] + [('optional', 'delta/4')]
    assert p.streams == [stream]
    assert p.primary is (stream if forced else p.original_primary)
    assert ('batch' in clock.events) == (kind == 'lifted' and not forced)
    assert stream.stage == 'READY' and stream.releases == []


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_forced_constructor_typed_refusal_retains_legacy_whole_debit(monkeypatch, kind):
    p, stream, clock = fixture(monkeypatch, kind)
    p.force_stream = kind
    clock.costs['construct'] = 0.5
    clock.costs['log:stream_constructor'] = 0.125
    action = 'create_lifted' if kind == 'lifted' else 'create_joint'
    clock.costs['log:' + action] = 0.25
    clock.errors['construct'] = UPP.Refused('MEMORY', 'forced constructor refused')
    before = start(p, clock)
    assert p.perform(decision(action)) is None
    assert_charge(p, clock, before)
    assert p.streams == [] and stream.preparations == []
    assert p.primary is p.original_primary


@pytest.mark.parametrize('kind', ['joint', 'global', 'residual'])
def test_positive_dispatch_gap_is_inside_original_entry_anchored_window(monkeypatch, kind):
    p, stream, clock = fixture(monkeypatch, kind)
    p.E, p.E_used = 6.0, 3.0
    original_allowance = p.joint_allowance
    def allowance():
        clock.touch('dispatch')
        return original_allowance()
    p.joint_allowance = allowance
    clock.costs.update(dispatch=0.25, construct=0.25, prepare=0.25)
    stream.stage = 'INIT'
    before = start(p, clock)
    p.perform(decision('create_joint', deadline=30.0))
    assert 'dispatch' in clock.events
    assert_charge(p, clock, before, risk_unchanged=False)
    # 10 + min(E_remaining=3, initial-work fraction, max) = 13.
    # Charging the .25 prefix must not produce 12.75 or 13.25.
    assert stream.preparations == [(13.0, 13.0, 13.0)]
    record = next(r for r in p.actions if r['action'] == 'create_joint')
    assert record['absolute_allowance_end_offset_s'] == 13.0
    assert p.E_used == 3.75


def test_constructor_direct_owner_and_expiry_release_do_not_refund_risk(monkeypatch):
    p, stream, clock = fixture(monkeypatch)
    stream.stage = 'INIT'
    clock.costs.update(construct=1.0, close=0.5)
    clock.costs['log:stream_constructor'] = 0.25
    before = start(p, clock)
    assert p._construct_optional_stream(p.make_lifted, 10.5, 10.0, object()) is stream
    assert_charge(p, clock, before, risk_unchanged=False)
    assert p.risk_ledger == before[2] + [('optional', 'delta/4')]
    assert stream.stage == 'CLOSED' and stream.owned_ref is None
    assert stream.releases == [16] and stream.preparations == []
    assert p.primary is p.original_primary


@pytest.mark.parametrize('kind', ['advance', 'global_activate', 'residual_activate', 'primary_probe'])
def test_sampling_and_primary_probe_stay_exempt(monkeypatch, kind):
    p, stream, clock = fixture(monkeypatch)
    p.primary = stream
    probe_costs(clock)
    clock.costs['activate'] = 0.25
    for name in (kind, 'advance_stream', 'primary_probe'):
        clock.costs['log:' + name] = 0.25
    before = start(p, clock)
    assert p.perform(decision(kind, stream, 20.0)) is None
    assert_charge(p, clock, before, charged=False)
    assert p.primary is stream and stream.stage == 'READY'
    if kind == 'primary_probe':
        assert p.primary_probe['charged_to'] == 'total wall time (not the exploration account)'


def test_primary_creation_remains_exempt_through_real_prepare_and_terminal(monkeypatch):
    p, stream, clock = fixture(monkeypatch, 'original')
    terminal(stream)
    def make_primary():
        clock.touch('construct')
        return stream
    p.make_primary = make_primary
    clock.costs.update(construct=0.5, prepare=0.25, decode=0.25, mass=0.125, snapshot=0.25)
    clock.costs['log:prepare_stream'] = 0.125
    clock.costs['log:stream_deterministic_rows'] = 0.125
    before = start(p, clock)
    assert p.perform(decision('create_primary')) is None
    assert_charge(p, clock, before, charged=False)
    assert p.primary is stream and p.retained[(0, 0)] == (F(1, 4), F(1, 4))


@pytest.mark.parametrize('optional', [False, True])
def test_ordinary_solve_exempt_but_nested_unknown_solve_owned(monkeypatch, optional):
    p, stream, clock = fixture(monkeypatch)
    original = UPP.UP.Planner._perform
    entered = []
    def base_perform(self, d):
        entered.append(d['kind'])
        if d['kind'] == 'solve':
            clock.touch('native-and-recovery')
            return None
        # Preserve the real base optional -> self.perform(solve) nesting.
        return original(self, d)
    monkeypatch.setattr(UPP.UP.Planner, '_perform', base_perform)
    clock.costs['native-and-recovery'] = 0.75
    before = start(p, clock)
    d = decision('optional' if optional else 'solve')
    d['cand'] = object()
    d['side'] = 'lower'
    d['act'] = {'name': 'solve_lower_unknown', 'cand': d['cand'], 'D': 0.5}
    assert p.perform(d) is None
    assert entered == (['optional', 'solve'] if optional else ['solve'])
    assert_charge(p, clock, before, charged=optional)
    assert p.t_mark == clock.now


def test_optional_postprocessing_after_base_call_is_charged(monkeypatch):
    p, stream, clock = fixture(monkeypatch)
    class ObservedActions(list):
        def __getitem__(self, key):
            if key == -1:
                clock.touch('optional-tail')
            return super().__getitem__(key)
    p.actions = ObservedActions()
    p.out['actions'] = p.actions
    def base_perform(self, d):
        assert d['kind'] == 'optional'
        clock.touch('optional-core')
        self.out['actions'].append({'action': 'discover_fast', 'status': 'REFUSED_BITS'})
        return None
    monkeypatch.setattr(UPP.UP.Planner, '_perform', base_perform)
    clock.costs.update({'optional-core': 0.5, 'optional-tail': 0.25})
    before = start(p, clock)
    d = decision('optional')
    d['act'] = {'name': 'discover_fast'}
    assert p.perform(d) is None
    assert p.fast_bits_refused is True
    assert clock.events == ['optional-core', 'optional-tail', 'optional-tail']
    assert_charge(p, clock, before)


def test_completed_stage_charge_is_additive_across_idle_and_multiple_yields(monkeypatch):
    p, stream, clock = fixture(monkeypatch)
    stream.stage = 'INIT'
    stream.next_prepare_stage = 'INTEGERIZED'
    clock.costs['prepare'] = 0.25
    first = start(p, clock)
    p._prepare(stream, 20.0, charge=True)
    assert_charge(p, clock, first)
    assert stream._preparation_deadline == 20.0
    p.E_used += 0.5  # An independent prior charge must never be overwritten.
    settled = p.E_used
    clock.costs['idle'] = 2.0
    clock.touch('idle')
    stream.next_prepare_stage = 'READY'
    second = start(p, clock)
    p._prepare(stream, 30.0, charge=True)
    assert_charge(p, clock, second)
    assert p.E_used == settled + 0.25
    assert stream.preparations == [(20.0, 20.0, 20.0), (20.0, 20.0, 20.0)]
    assert stream._preparation_deadline == 20.0
