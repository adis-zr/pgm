"""Shared ownership of construction, admitted continuations and return work."""
from dataclasses import dataclass
from ..runtime.deadlines import publication_reserve
from ..runtime.envelope import AttemptEnvelope
from .setup import SetupAllocation


def construction_deadline(soft, hard, *, fallback_admitted):
    """An optional cutoff is valid only with an admitted executable fallback."""
    return min(soft,hard) if fallback_admitted else hard


@dataclass(frozen=True, slots=True)
class AttemptPlan:
    envelope: AttemptEnvelope
    setup: SetupAllocation | None
    admitted: bool
    record: dict


def plan_attempt(*, now, deadline, backend, fraction, automatic,
                 request_budget, request_start, incumbent, choice_index):
    """Allocate the complete process path before the controller launches it.

    Unknown startup/solver time is paid inside this finite envelope. It is not
    treated as zero or advertised as an affordable completion. The prospective
    risk and structural ordering have already been bound by the request plan.
    """
    setup = SetupAllocation.create(now, deadline, fraction) if automatic and backend == 'structural' else None
    envelope = (setup.envelope if setup is not None else
        AttemptEnvelope.create(now, now+(deadline-now)*fraction, structural=backend=='structural'))
    allowance = envelope.attempt_return-now
    reserve = publication_reserve(allowance)
    useful = allowance-reserve
    floor = publication_reserve(request_budget)
    admitted = not incumbent or useful > floor
    record = dict(choice=choice_index,backend=backend,remaining_s=deadline-now,
        allowance_s=allowance,return_reserve_s=reserve,useful_window_s=useful,
        structural_compute_window_s=(max(0.,envelope.compute_deadline-now) if envelope.compute_deadline is not None else None),
        compute_share_allocation=setup.record() if setup is not None else None,
        incumbent_floor_s=floor,retained_incumbent=incumbent,admitted=admitted,
        reason='admitted' if admitted else 'insufficient_optional_work_window',
        complete_cost=dict(already_paid_s=max(0.,now-request_start),
            remaining_path_allowance_s=allowance,
            stages=['startup','input binding','planning','preparation','execution','certificate','output','cleanup'],
            unknown_seconds=['startup','input binding','planning','preparation','execution','certificate'],
            unknowns='charged to this envelope, never assumed zero',
            continuation='next query-bound attempt may use only the actual remainder after cleanup',
            completion_guarantee=False))
    return AttemptPlan(envelope,setup,admitted,record)


@dataclass(frozen=True, slots=True)
class WorkWindow:
    start: float
    work_end: float
    return_end: float
    return_allowance: float

    @classmethod
    def create(cls, now, deadline):
        reserve=publication_reserve(max(0.,deadline-now))
        return cls(now,max(now,deadline-reserve),deadline,reserve)

    def record(self):
        return dict(schema='pgm.complete-work-window/1',
            construction_execution_check_allowance_s=max(0.,self.work_end-self.start),
            output_cleanup_allowance_s=self.return_allowance,
            work_deadline_monotonic=self.work_end,return_deadline_monotonic=self.return_end,
            coverage=['planning','preparation','execution','certificate','output','cleanup'],
            setup='already paid before this window; never added back',
            forecast='unknown work time; bounded execution of a finite dependency plan',
            completion_guarantee=False)
