"""Predictable batch decisions from measured work and remaining resources.

Observations come only from completed batches and checks. They select future
work, never the validity, risk or numerical width of a certificate.
"""
from dataclasses import dataclass
from math import floor


@dataclass(slots=True)
class BatchSchedule:
    maximum: int
    seconds_per_draw: float = 0.
    check_seconds: float = 0.
    observed_batches: int = 0
    observed_checks: int = 0
    reduced_batches: int = 0

    def observe_batch(self, draws, seconds):
        if draws < 1 or seconds < 0: raise ValueError('invalid completed batch observation')
        self.seconds_per_draw=max(self.seconds_per_draw,seconds/draws)
        self.observed_batches+=1

    def observe_check(self, seconds):
        if seconds < 0: raise ValueError('invalid completed check observation')
        self.check_seconds=max(self.check_seconds,seconds)
        self.observed_checks+=1

    def next_batch(self, remaining):
        if remaining <= self.check_seconds: return 0
        if not self.observed_batches or not self.seconds_per_draw: return self.maximum
        affordable=max(0,floor((remaining-self.check_seconds)/self.seconds_per_draw))
        selected=min(self.maximum,affordable)
        if 0<selected<self.maximum:self.reduced_batches+=1
        return selected

    def record(self):
        return dict(schema='pgm.predictable-batches/1',maximum_batch=self.maximum,
            measured_seconds_per_draw=self.seconds_per_draw,measured_check_seconds=self.check_seconds,
            completed_batches=self.observed_batches,completed_checks=self.observed_checks,
            smaller_final_batches=self.reduced_batches,
            meaning='completed-work forecast, not a deadline or completion guarantee',
            risk='unchanged; each batch size chosen before its draws')
