"""Pure, frozen attempt boundaries; no clocks, inference or rate calibration."""
from __future__ import annotations

from dataclasses import dataclass
import math

from .deadlines import PUBLICATION_RESERVE_SECONDS, publication_reserve


SCHEMA = 'pgm.attempt-envelope/1'


def finite_time(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False  # An integer outside the timestamp representation is not usable.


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


def structural_attempt_allowance(compute):
    """Algebraic inverse of the two return reserves, before the parent cap.

    This is a scheduling allowance, not a forecast of kernel or startup time.
    The two breakpoints follow from the same reserve cap used by the owners.
    """
    if not finite_time(compute) or compute < 0:
        raise ValueError('compute allowance must be finite and nonnegative')
    cap = PUBLICATION_RESERVE_SECONDS
    if compute <= cap * 81 / 10:
        allowance = compute * (100 / 81)
    elif compute <= cap * 9:
        allowance = compute * (10 / 9) + cap
    else:
        allowance = compute + 2 * cap
    # A single outward correction, not an iterative inversion or fitted margin.
    # The absolute envelope below remains the authoritative check.
    if structural_compute_allowance(allowance) < compute:
        allowance = math.nextafter(allowance, math.inf)
    return allowance


@dataclass(frozen=True)
class StructuralAllocation:
    """One automatic structural compute share and its frozen return owners."""
    envelope: AttemptEnvelope
    remaining_s: float
    fraction: float
    requested_compute_s: float
    rounded_target_s: float
    legacy_allowance_s: float
    rounding_adjustment_s: float
    capped: bool

    @classmethod
    def create(cls, start, deadline, fraction):
        if (not finite_time(start) or not finite_time(deadline) or deadline < start
                or not finite_time(deadline-start)):
            raise ValueError('allocation needs finite ordered timestamps and remaining time')
        if not finite_time(fraction) or not 0 <= fraction <= 1:
            raise ValueError('compute share must be finite and in [0,1]')
        remaining = deadline-start
        requested = remaining*fraction
        full = AttemptEnvelope.create(start, deadline, structural=True)
        target = min(start+requested, full.compute_deadline)
        capped = fraction == 1 or requested >= full.compute_deadline-start
        if capped:
            envelope, adjustment = full, 0.0
        else:
            allowance = structural_attempt_allowance(requested)
            attempt_return = min(deadline, start+allowance)
            envelope = AttemptEnvelope.create(start, attempt_return, structural=True)
            original_return = attempt_return
            if envelope.compute_deadline < target:
                attempt_return = math.nextafter(attempt_return, deadline)
                envelope = AttemptEnvelope.create(start, attempt_return, structural=True)
            adjustment = attempt_return-original_return
            # Adjacent timestamps can yield the same C. The target is a
            # scheduling desire, not a certificate obligation: retain this
            # bounded envelope, price its actual C and report any shortfall.
        if not start <= envelope.compute_deadline <= envelope.worker_return <= envelope.attempt_return <= deadline:
            raise ValueError('compute-share envelope has unordered represented timestamps')
        return cls(envelope, remaining, fraction, requested, target-start,
                   requested, adjustment, capped)

    @property
    def compute_allowance(self):
        return self.envelope.compute_deadline-self.envelope.selected_at

    def record(self):
        allowance = self.envelope.attempt_return-self.envelope.selected_at
        return dict(schema='pgm.structural-compute-share/1', fraction=self.fraction,
                    requested_compute_s=self.requested_compute_s,
                    represented_target_s=self.rounded_target_s,
                    effective_compute_s=self.compute_allowance,
                    requested_compute_shortfall_s=max(0.0, self.requested_compute_s-self.compute_allowance),
                    represented_target_shortfall_s=max(0.0, self.rounded_target_s-self.compute_allowance),
                    legacy_wall_allowance_s=self.legacy_allowance_s,
                    allocated_wall_s=allowance,
                    additional_wall_s=max(0.0, allowance-self.legacy_allowance_s),
                    downstream_remaining_if_exhausted_s=max(0.0, self.remaining_s-allowance),
                    legacy_downstream_remaining_if_exhausted_s=max(0.0, self.remaining_s-self.legacy_allowance_s),
                    absolute_rounding_adjustment_s=self.rounding_adjustment_s,
                    capped_by_remaining=self.capped)


def native_forecast_fits(forecast, *, allowance, memory_bytes, rows_per_second):
    """Scheduling admission only; the worker still checks the complete order/model."""
    if not isinstance(forecast, dict):
        return False
    work, memory, order = (forecast.get(k) for k in ('sum_product', 'native_bytes_estimate', 'order'))
    return (type(work) is int and work >= 0 and type(memory) is int and memory >= 0
            and isinstance(order, list) and memory <= memory_bytes
            and work <= rows_per_second*max(0.0, allowance))
