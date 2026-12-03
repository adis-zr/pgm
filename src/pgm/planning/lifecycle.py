"""Shared ownership of construction, admitted continuations and return work."""
from dataclasses import dataclass
from ..runtime.deadlines import publication_reserve


def construction_deadline(soft, hard, *, fallback_admitted):
    """An optional cutoff is valid only with an admitted executable fallback."""
    return min(soft,hard) if fallback_admitted else hard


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
