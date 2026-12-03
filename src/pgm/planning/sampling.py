"""Predictable batch decisions from measured work and remaining resources.

Observations come only from completed batches and checks. They select future
work, never the validity, risk or numerical width of a certificate.
"""
from dataclasses import dataclass


@dataclass(slots=True)
class BatchSchedule:
    maximum: int
    batch_seconds: float = 0.
    check_seconds: float = 0.
    observed_batches: int = 0
    observed_checks: int = 0

    def observe_batch(self, draws, seconds):
        if draws < 1 or seconds < 0: raise ValueError('invalid completed batch observation')
        if draws != self.maximum:
            raise ValueError('observation does not match the planned batch')
        self.batch_seconds=max(self.batch_seconds,seconds)
        self.observed_batches+=1

    def observe_check(self, seconds):
        if seconds < 0: raise ValueError('invalid completed check observation')
        self.check_seconds=max(self.check_seconds,seconds)
        self.observed_checks+=1

    def next_batch(self, remaining):
        # A single batch observation cannot identify its fixed and per-draw
        # costs. In particular it cannot justify a cheaper, shorter final batch.
        # Admit only the same complete unit of work plus its measured check.
        if remaining <= self.batch_seconds+self.check_seconds: return 0
        return self.maximum

    def record(self):
        return dict(schema='pgm.predictable-batches/1',maximum_batch=self.maximum,
            measured_batch_seconds=self.batch_seconds,measured_check_seconds=self.check_seconds,
            completed_batches=self.observed_batches,completed_checks=self.observed_checks,
            cost_model='maximum observed whole batch plus maximum observed check; fixed overhead retained',
            meaning='completed-work forecast, not a deadline or completion guarantee',
            risk='unchanged; each batch size chosen before its draws')
