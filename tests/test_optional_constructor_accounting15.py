"""Optional construction spends its existing account before preparation.

Controlled operations advance a manual clock. These exercise the real dispatch,
preparation debit and stream-close implementation without a timed solver run.
The baseline omits positive successful constructor cost and reopens direct ends.
"""
from types import SimpleNamespace

import pytest

from pgm.algorithms.quotient import pac_actions as PA
from pgm.algorithms.quotient import unified_pac_planner as UPP


class Clock:
    def __init__(self):
        self.now = 10.0

    def __call__(self):
        return self.now

    def spend(self, duration):
        self.now += duration


class ControlledStream:
    OWNED_ATTRS = ('owned_bytes',)
    _close = PA.Stream._close

    def __init__(self, clock, kind, prep_s=0.5, close_s=0.0, close_error=None):
        self.clock = clock
        self.kind = kind
        self.label = 'controlled-' + kind
        self.stage = 'INIT'
        self.closed_reason = None
        self.retained_bytes = 16
        self.owned_bytes = 16
        self.owned_ref = object()
        self.pending = {'old': 'pending'}
        self.mech = {}
        self.prep_s = prep_s
        self.close_s = close_s
        self.close_error = close_error
        self.preparations = []
        self.releases = []
        self.opts = {'budget_obj': SimpleNamespace(release=self.release)}

    def release(self, count):
        assert self.owned_ref is None
        self.releases.append(count)

    def _drop_owned(self):
        self.clock.spend(self.close_s)
        if self.close_error is not None:
            raise self.close_error
        self.owned_ref = None
        return ['controlled-owned-ref']

    def ready(self):
        return self.stage == 'READY'

    def live(self):
        return self.stage not in ('COMPLETE', 'CLOSED')

    def prepare(self, deadline, cdead=None, until=None):
        self.preparations.append((deadline, cdead, until))
        self.clock.spend(self.prep_s)
        self.stage = 'READY'
        return self.stage


def planner(monkeypatch, kind, *, constructor_s=2.0, prep_s=0.5,
            probe_s=0.25, close_s=0.0, error=None, close_error=None,
            forced=False, alias=False):
    clock = Clock()
    monkeypatch.setattr(UPP, 'tnow', clock)
    p = UPP.UPlanner.__new__(UPP.UPlanner)
    p.force_stream = kind if forced else None
    p.t_start = 0.0
    p.adm = 20.0
    p.cdead = 10.0
    p.E = 4.0
    p.E_used = 1.0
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
    p.risk_ledger = []
    p.constructor_calls = 0
    p.probes = []
    p.stream = ControlledStream(clock, kind, prep_s, close_s, close_error)
    def log_action(**record):
        p.actions.append(record)
        return record
    p.log_action = log_action
    p.W = lambda: p.adm - clock.now

    def construct(*args):
        p.constructor_calls += 1
        clock.spend(constructor_s)
        if error is not None:
            raise error
        if not alias:
            p.streams.append(p.stream)
            p.risk_ledger.append(('stream-2', 'delta/4'))
        return p.stream

    def probe(stream, deadline):
        p.probes.append((stream, deadline))
        clock.spend(probe_s)
        # The creation action owns the elapsed work of this probe stub.
        return None

    p.make_lifted = construct
    p.make_joint = construct
    p._probe = probe
    if alias:
        p.streams.append(p.stream)
        p.risk_ledger.append(('stream-2', 'delta/4'))
        p.stream.stage = 'READY'
    decision = dict(kind='create_lifted' if kind == 'lifted' else 'create_joint',
                    approx=object(), deadline=20.0 if forced else 13.0, record={})
    return p, clock, decision


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_success_debits_constructor_then_preparation_once(monkeypatch, kind):
    p, clock, decision = planner(monkeypatch, kind)
    p._perform(decision)
    probe_s = 0.25 if kind == 'lifted' else 0.0
    assert p.E_used == pytest.approx(1.0 + 2.0 + 0.5 + probe_s)
    assert clock.now == pytest.approx(10.0 + 2.0 + 0.5 + probe_s)
    assert p.stream.preparations == [(13.0, 10.0, 13.0)]
    assert len(p.probes) == (kind == 'lifted')
    assert p.primary is p.original_primary
    assert p.risk_ledger == [('stream-2', 'delta/4')]
    charges = [a['actual_s'] for a in p.actions if a['action'] == 'stream_constructor']
    assert charges == [2.0]


@pytest.mark.parametrize('kind', ['joint', 'global', 'residual'])
@pytest.mark.parametrize('case,expected', [
    ('account', 13.0), ('decision', 12.0), ('admission', 11.5),
    ('fraction', 13.0), ('maximum', 14.0), ('policy8', 18.0),
])
def test_direct_cutoff_precedes_constructor_and_respects_every_bound(monkeypatch, kind, case, expected):
    p, _, decision = planner(monkeypatch, kind, constructor_s=0.25, prep_s=0.25)
    decision['deadline'] = 30.0
    if case == 'decision':
        decision['deadline'] = 12.0
    elif case == 'admission':
        p.adm = 11.5
    elif case == 'fraction':
        p.adm = 15.0
        p.E = 21.0
    elif case == 'maximum':
        p.adm = 100.0
        p.E = 21.0
    elif case == 'policy8':
        p.policy8 = True
        p.E = 21.0
    p._perform(decision)
    assert p.stream.preparations == [(expected, min(10.0, expected), expected)]
    creation = next(a for a in p.actions if a['action'] == 'create_joint')
    assert creation['absolute_allowance_end_offset_s'] == expected
    assert p.E_used == pytest.approx(1.5)


@pytest.mark.parametrize('kind', ['joint', 'global', 'residual'])
def test_direct_preconstructor_setup_is_charged_without_shifting_end(monkeypatch, kind):
    p, clock, decision = planner(monkeypatch, kind)
    def allowance():
        clock.spend(0.25)
        return 3.0
    p.joint_allowance = allowance
    p._perform(decision)
    assert p.E_used == 3.75
    assert p.stream.preparations == [(13.0, 10.0, 13.0)]
    charges = [a['actual_s'] for a in p.actions if a['action'] == 'stream_constructor']
    assert charges == [2.25]


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_constructor_expiry_closes_new_optional_stream_and_charges_cleanup(monkeypatch, kind):
    p, clock, decision = planner(monkeypatch, kind, constructor_s=3.0, close_s=0.5)
    decision['deadline'] = 12.0
    p._perform(decision)
    assert p.constructor_calls == 1
    assert p.E_used == pytest.approx(4.5)
    assert clock.now == 13.5
    assert p.stream.stage == 'CLOSED' and not p.stream.live()
    assert 'ALLOWANCE' in p.stream.closed_reason
    assert p.stream.preparations == [] and p.probes == []
    assert p.stream.pending is None and p.stream.owned_ref is None
    assert p.stream.owned_bytes == 0 and p.stream.releases == [16]
    assert p.streams == [p.stream]
    assert p.risk_ledger == [('stream-2', 'delta/4')]
    assert p.primary is p.original_primary
    # The late constructor cannot remain INIT/YIELD and be prepared later under adm.
    assert not [s for s in p.streams if s.live() and not s.ready()]


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_expired_offer_never_constructs(monkeypatch, kind):
    p, _, decision = planner(monkeypatch, kind)
    decision['deadline'] = 9.0
    p._perform(decision)
    assert p.constructor_calls == 0
    assert p.E_used == 1.0
    assert p.streams == [] and p.risk_ledger == []
    assert p.primary is p.original_primary


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_refused_constructor_charged_once(monkeypatch, kind):
    p, _, decision = planner(monkeypatch, kind, error=UPP.Refused('MEMORY', 'controlled'))
    p._perform(decision)
    assert p.E_used == 3.0
    assert p.constructor_calls == 1
    assert p.streams == [] and p.risk_ledger == []
    assert p.primary is p.original_primary


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
@pytest.mark.parametrize('forced', [False, True])
def test_refusal_record_cost_is_charged_once_for_ordinary_and_forced(monkeypatch, kind, forced):
    p, clock, decision = planner(monkeypatch, kind, forced=forced, error=UPP.Refused('MEMORY', 'controlled'))
    original_log = p.log_action
    def log(**record):
        result = original_log(**record)
        if record['action'] == ('create_lifted' if kind == 'lifted' else 'create_joint'):
            clock.spend(0.5)
        return result
    p.log_action = log
    p._perform(decision)
    assert p.E_used == 3.5
    assert clock.now == 12.5
    assert p.streams == [] and p.risk_ledger == []
    assert p.primary is p.original_primary


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_unexpected_constructor_exception_keeps_exact_debit(monkeypatch, kind):
    error = OverflowError('controlled constructor failure')
    p, _, decision = planner(monkeypatch, kind, error=error)
    with pytest.raises(OverflowError, match='controlled constructor failure') as raised:
        p._perform(decision)
    assert raised.value is error
    assert p.E_used == 3.0
    assert p.streams == [] and p.risk_ledger == []
    assert p.primary is p.original_primary


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_close_exception_is_still_charged_without_double_debit(monkeypatch, kind):
    error = RuntimeError('controlled close failure')
    p, _, decision = planner(monkeypatch, kind, constructor_s=3.0, close_s=0.5, close_error=error)
    decision['deadline'] = 12.0
    with pytest.raises(RuntimeError, match='controlled close failure') as raised:
        p._perform(decision)
    assert raised.value is error
    assert p.E_used == 4.5
    assert p.stream.preparations == [] and p.probes == []
    assert p.primary is p.original_primary


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_expired_semantic_alias_does_not_close_existing_incumbent(monkeypatch, kind):
    p, _, decision = planner(monkeypatch, kind, constructor_s=3.0, alias=True)
    decision['deadline'] = 12.0
    p._perform(decision)
    assert p.E_used == 4.0
    assert p.stream.stage == 'READY' and p.stream.closed_reason is None
    assert p.stream.preparations == [] and p.stream.releases == []
    assert p.streams == [p.stream] and p.risk_ledger == [('stream-2', 'delta/4')]
    assert p.primary is p.original_primary


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_complete_alias_retains_its_terminal_path(monkeypatch, kind):
    p, _, decision = planner(monkeypatch, kind, constructor_s=0.25, alias=True)
    p.stream.stage = 'COMPLETE'
    terminal = object()
    def prepare(deadline, cdead=None, until=None):
        assert p.stream.stage == 'COMPLETE'
        p.stream.preparations.append((deadline, cdead, until))
        return 'COMPLETE'
    p.stream.prepare = prepare
    p._stream_terminal = lambda stream: terminal if stream is p.stream else None
    assert p._perform(decision) is terminal
    assert p.E_used == 1.25
    assert len(p.stream.preparations) == 1
    assert p.stream.closed_reason is None and p.stream.releases == []
    assert p.streams == [p.stream] and p.risk_ledger == [('stream-2', 'delta/4')]


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_forced_success_keeps_primary_exemption_with_constructor_in_direct_window(monkeypatch, kind):
    p, _, decision = planner(monkeypatch, kind, forced=True)
    p._perform(decision)
    expected = 20.0 if kind == 'lifted' else 14.0
    assert p.E_used == 1.0
    assert p.primary is p.stream
    assert p.stream.preparations == [(expected, 10.0, expected)]
    assert len([a for a in p.actions if a['action'] == 'stream_constructor']) == (kind != 'lifted')


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_forced_refusal_retains_existing_diagnostic_debit(monkeypatch, kind):
    p, _, decision = planner(monkeypatch, kind, forced=True, error=UPP.Refused('MEMORY', 'controlled'))
    p._perform(decision)
    assert p.E_used == 3.0
    assert p.primary is p.original_primary
    assert p.streams == []


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_forced_unexpected_exception_keeps_legacy_behavior(monkeypatch, kind):
    p, _, decision = planner(monkeypatch, kind, forced=True, error=OverflowError('controlled'))
    with pytest.raises(OverflowError, match='controlled'):
        p._perform(decision)
    assert p.E_used == 1.0
    assert p.primary is p.original_primary


@pytest.mark.parametrize('kind', ['joint', 'global', 'residual'])
@pytest.mark.parametrize('decision_end', [20.0, 12.0])
def test_forced_direct_constructor_cannot_reopen_or_exceed_earlier_end(monkeypatch, kind, decision_end):
    p, _, decision = planner(monkeypatch, kind, forced=True, constructor_s=4.0, close_s=0.5)
    decision['deadline'] = decision_end
    p._perform(decision)
    assert p.E_used == 1.0
    assert p.primary is p.stream
    assert p.stream.stage == 'CLOSED' and 'ALLOWANCE' in p.stream.closed_reason
    assert p.stream.preparations == [] and p.stream.releases == [16]
    creation = next(a for a in p.actions if a['action'] == 'create_joint')
    assert creation['absolute_allowance_end_offset_s'] == min(14.0, decision_end)


def yielding(stream, clock, duration=0.25):
    def prepare(deadline, cdead=None, until=None):
        stream.preparations.append((deadline, cdead, until))
        clock.spend(duration)
        stream.stage = 'INTEGERIZED'
        return 'YIELD'
    stream.prepare = prepare


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_optional_prepare_yields_pause_and_later_calls_only_tighten_first_end(monkeypatch, kind):
    p, clock, _ = planner(monkeypatch, kind, close_s=0.5)
    yielding(p.stream, clock)
    for requested, effective in [(12.0, 12.0), (15.0, 12.0), (11.0, 11.0)]:
        p._prepare(p.stream, requested, charge=True)
        assert p.stream._preparation_deadline == effective
        assert p.stream.preparations[-1] == (effective, 10.0, effective)
        assert p.stream.stage == 'INTEGERIZED'
    clock.spend(0.5)  # Primary work or a pause is not optional preparation time.
    p._prepare(p.stream, 20.0, charge=True)
    assert p.stream._preparation_deadline == 11.0
    assert len(p.stream.preparations) == 3
    assert p.stream.stage == 'CLOSED' and p.stream.releases == [16]
    assert p.E_used == 2.25


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_optional_prepare_closes_unfinished_yield_at_its_exit_cutoff(monkeypatch, kind):
    p, clock, _ = planner(monkeypatch, kind, close_s=0.5)
    yielding(p.stream, clock)
    p._prepare(p.stream, 10.25, charge=True)
    assert p.stream.stage == 'CLOSED' and p.stream._preparation_deadline == 10.25
    assert p.stream.releases == [16]
    assert p.E_used == 1.75
    record = next(a for a in p.actions if a['action'] == 'prepare_stream')
    assert record['result'] == record['stage'] == 'CLOSED'
    assert record['actual_s'] == 0.75


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_optional_prepare_logging_cannot_leave_an_expired_yield_live(monkeypatch, kind):
    p, clock, _ = planner(monkeypatch, kind, close_s=0.5)
    yielding(p.stream, clock)
    original_log = p.log_action
    def log(**record):
        result = original_log(**record)
        if record['action'] == 'prepare_stream':
            clock.spend(0.25)
        return result
    p.log_action = log
    p._prepare(p.stream, 10.5, charge=True)
    assert p.stream.stage == 'CLOSED' and p.stream.releases == [16]
    assert p.E_used == 2.0
    record = next(a for a in p.actions if a['action'] == 'prepare_stream')
    assert record['result'] == record['stage'] == 'CLOSED'
    assert record['actual_s'] == 1.0


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_constructor_logging_expiry_is_caught_before_any_preparation(monkeypatch, kind):
    p, clock, decision = planner(monkeypatch, kind, constructor_s=0.25, close_s=0.5)
    decision['deadline'] = 10.5
    original_log = p.log_action
    def log(**record):
        result = original_log(**record)
        if record['action'] == 'stream_constructor':
            clock.spend(0.5)
        return result
    p.log_action = log
    p._perform(decision)
    assert p.stream.stage == 'CLOSED'
    assert p.stream.preparations == [] and p.probes == []
    assert p.stream.releases == [16]
    assert p.E_used == 2.25


@pytest.mark.parametrize('kind', ['joint', 'global', 'residual'])
@pytest.mark.parametrize('forced', [False, True])
def test_direct_creation_record_cost_and_expiry_do_not_escape_account(monkeypatch, kind, forced):
    p, clock, decision = planner(monkeypatch, kind, forced=forced, constructor_s=0.25, close_s=0.5)
    decision['deadline'] = 10.5
    original_log = p.log_action
    def log(**record):
        result = original_log(**record)
        if record['action'] == 'create_joint':
            clock.spend(0.5)
        return result
    p.log_action = log
    p._perform(decision)
    assert p.stream.stage == 'CLOSED' and p.stream.preparations == []
    assert p.stream.releases == [16]
    assert p.E_used == (1.0 if forced else 2.25)
    record = next(a for a in p.actions if a['action'] == 'create_joint')
    assert record['actual_s'] == 0.5
    assert record['absolute_allowance_end_offset_s'] == 10.5


@pytest.mark.parametrize('kind', ['joint', 'global', 'residual'])
def test_existing_direct_allowance_is_an_additional_persistent_prepare_bound(monkeypatch, kind):
    p, clock, _ = planner(monkeypatch, kind)
    p.stream.allowance_end = 11.0
    yielding(p.stream, clock)
    p._prepare(p.stream, 15.0, charge=True)
    assert p.stream._preparation_deadline == 11.0
    assert p.stream.preparations == [(11.0, 10.0, 11.0)]
    assert p.stream.allowance_end == 11.0


@pytest.mark.parametrize('kind', ['joint', 'global', 'residual'])
def test_forced_direct_prepare_pause_does_not_reopen_end_or_debit_primary(monkeypatch, kind):
    p, clock, _ = planner(monkeypatch, kind, forced=True, close_s=0.5)
    yielding(p.stream, clock)
    p._prepare(p.stream, 11.0, charge=False)
    clock.spend(1.0)
    p._prepare(p.stream, 20.0, charge=False)
    assert p.stream.stage == 'CLOSED' and p.stream._preparation_deadline == 11.0
    assert p.stream.preparations == [(11.0, 10.0, 11.0)]
    assert p.E_used == 1.0


@pytest.mark.parametrize('kind', ['original', 'lifted'])
def test_ordinary_and_forced_lifted_primaries_keep_original_yield_policy(monkeypatch, kind):
    p, clock, _ = planner(monkeypatch, kind, forced=(kind == 'lifted'))
    yielding(p.stream, clock)
    p._prepare(p.stream, 11.0, charge=False)
    clock.spend(1.0)
    p._prepare(p.stream, 20.0, charge=False)
    assert p.stream.stage == 'INTEGERIZED'
    assert not hasattr(p.stream, '_preparation_deadline')
    assert p.stream.preparations == [(20.0, 10.0, 11.0), (20.0, 10.0, 20.0)]
    assert p.E_used == 1.0


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
@pytest.mark.parametrize('stage', ['READY', 'COMPLETE'])
def test_preparation_expiry_does_not_erase_ready_or_complete_incumbent(monkeypatch, kind, stage):
    p, clock, _ = planner(monkeypatch, kind)
    p.stream.stage = stage
    p.stream._preparation_deadline = 9.0
    p.stream.allowance_end = 9.0
    def already_done(deadline, cdead=None, until=None):
        assert p.stream.stage == stage
        return stage
    p.stream.prepare = already_done
    terminal = object()
    p._stream_terminal = lambda stream: terminal
    result = p._prepare(p.stream, 20.0, charge=True)
    assert result is (terminal if stage == 'COMPLETE' else None)
    assert p.stream.stage == stage and p.stream.closed_reason is None
    assert p.stream.releases == [] and p.E_used == 1.0


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_optional_preparation_exception_keeps_exact_debit(monkeypatch, kind):
    p, clock, _ = planner(monkeypatch, kind)
    error = OverflowError('controlled preparation failure')
    def fail(*args, **kwargs):
        clock.spend(0.5)
        raise error
    p.stream.prepare = fail
    with pytest.raises(OverflowError, match='controlled preparation failure') as raised:
        p._prepare(p.stream, 13.0, charge=True)
    assert raised.value is error and p.E_used == 1.5


@pytest.mark.parametrize('kind', ['lifted', 'joint', 'global', 'residual'])
def test_pending_prepare_close_exception_is_charged_once(monkeypatch, kind):
    error = RuntimeError('controlled preparation close failure')
    p, clock, _ = planner(monkeypatch, kind, close_s=0.5, close_error=error)
    yielding(p.stream, clock)
    decision = dict(kind='prepare', stream=p.stream, deadline=10.25, record={})
    with pytest.raises(RuntimeError, match='controlled preparation close failure') as raised:
        p._perform(decision)
    assert raised.value is error and p.E_used == 1.75
    assert p.stream.stage == 'CLOSED' and len(p.stream.preparations) == 1
