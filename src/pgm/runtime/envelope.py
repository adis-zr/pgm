"""Pure, frozen attempt boundaries; no clocks, inference or rate calibration."""
from __future__ import annotations

from dataclasses import dataclass
import math

from .deadlines import publication_reserve


SCHEMA = 'pgm.attempt-envelope/1'


def finite_time(value):
    return type(value) in (int, float) and math.isfinite(value)


def structural_compute_deadline(start, worker_return):
    if not finite_time(start) or not finite_time(worker_return):
        raise ValueError('envelope timestamps must be finite numbers')
    return worker_return-publication_reserve(worker_return-start)


@dataclass(frozen=True)
class AttemptEnvelope:
    selected_at: float
    attempt_return: float
    worker_return: float
    compute_deadline: float | None

    @classmethod
    def create(cls, start, deadline, *, structural=False):
        if not finite_time(start) or not finite_time(deadline):
            raise ValueError('envelope timestamps must be finite numbers')
        worker_return = deadline-publication_reserve(deadline-start)
        compute = structural_compute_deadline(start, worker_return) if structural else None
        return cls(start, deadline, worker_return, compute)

    def packet(self):
        return dict(schema=SCHEMA, selected_at=self.selected_at,
                    attempt_return=self.attempt_return, worker_return=self.worker_return,
                    compute_deadline=self.compute_deadline)

    @classmethod
    def from_packet(cls, packet, *, deadline, now, structural=False):
        if not isinstance(packet, dict) or packet.get('schema') != SCHEMA:
            raise ValueError('invalid attempt envelope schema')
        start = packet.get('selected_at')
        if not finite_time(now) or not finite_time(start) or start > now:
            raise ValueError('attempt envelope cannot start in the future')
        if (not finite_time(packet.get('attempt_return')) or not finite_time(packet.get('worker_return'))
                or (structural and not finite_time(packet.get('compute_deadline')))):
            raise ValueError('attempt envelope timestamps must be finite numbers')
        expected = cls.create(start, deadline, structural=structural)
        # Recompute solely to validate the originating values, never rebase to
        # the later runtime clock. Extra/missing fields also refuse closed.
        if packet != expected.packet():
            raise ValueError('attempt envelope disagrees with its owning deadline or reserves')
        return expected


def structural_compute_allowance(allowance):
    if not finite_time(allowance):
        raise ValueError('attempt allowance must be finite')
    return max(0.0, AttemptEnvelope.create(0.0, max(0.0, allowance), structural=True).compute_deadline)


def native_forecast_fits(forecast, *, allowance, memory_bytes, rows_per_second):
    """Scheduling admission only; the worker still checks the complete order/model."""
    if not isinstance(forecast, dict):
        return False
    work, memory, order = (forecast.get(k) for k in ('sum_product', 'native_bytes_estimate', 'order'))
    return (type(work) is int and work >= 0 and type(memory) is int and memory >= 0
            and isinstance(order, list) and memory <= memory_bytes
            and work <= rows_per_second*max(0.0, allowance))
