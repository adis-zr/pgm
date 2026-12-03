"""A paid setup stage followed by an already selected compute allowance.

Startup is not a calibrated constant. It consumes the original request's
remaining wall budget before the numerical allowance begins. All hard return
bounds are frozen at selection; the numerical cutoff can only be earlier.
"""
from dataclasses import dataclass

from ..runtime.envelope import AttemptEnvelope, StructuralAllocation, finite_time


@dataclass(frozen=True)
class SetupAllocation:
    envelope: AttemptEnvelope
    fraction: float
    compute_seconds: float

    @classmethod
    def create(cls, start, deadline, fraction):
        selected = StructuralAllocation.create(start, deadline, fraction)
        return cls(AttemptEnvelope.create(start, deadline, structural=True),
                   fraction, selected.compute_allowance)

    def packet(self):
        return dict(schema='pgm.setup-allocation/1', envelope=self.envelope.packet(),
                    fraction=self.fraction, compute_seconds=self.compute_seconds)

    @classmethod
    def from_packet(cls, packet, *, envelope, now):
        if not isinstance(packet, dict) or not isinstance(packet.get('envelope'), dict):
            raise ValueError('missing setup allocation')
        expected = cls.create(envelope.selected_at, envelope.attempt_return, packet.get('fraction'))
        if (packet != expected.packet() or envelope != expected.envelope
                or not finite_time(now) or now < envelope.selected_at):
            raise ValueError('setup allocation differs from its selected envelope')
        return expected

    def begin_compute(self, ready):
        if not finite_time(ready) or ready < self.envelope.selected_at:
            raise ValueError('invalid setup completion time')
        hard = self.envelope.compute_deadline
        cutoff = min(hard, ready+self.compute_seconds)
        return dict(schema='pgm.compute-stage/1', allocation=self.packet(),
                    ready_monotonic=ready, paid_setup_s=ready-self.envelope.selected_at,
                    planned_compute_s=self.compute_seconds,
                    compute_deadline_monotonic=cutoff,
                    available_compute_s=max(0.0, cutoff-ready),
                    capped_by_request=ready+self.compute_seconds > hard)

    def check_stage(self, record, observed):
        if (not isinstance(record, dict) or not finite_time(record.get('ready_monotonic'))
                or record['ready_monotonic'] > observed
                or record != self.begin_compute(record['ready_monotonic'])):
            raise ValueError('worker compute stage differs from selected setup allocation')

    def record(self):
        legacy = StructuralAllocation.create(self.envelope.selected_at,
            self.envelope.attempt_return, self.fraction).record()
        wall = self.envelope.attempt_return-self.envelope.selected_at
        legacy.update(schema='pgm.setup-allocation/1', planned_compute_s=self.compute_seconds,
            allocated_wall_s=wall, additional_wall_s=wall-legacy['legacy_wall_allowance_s'],
            downstream_remaining_if_exhausted_s=0.0,
            setup_cost='paid actual elapsed before numerical admission; no fixed startup forecast',
            outer_envelope=self.envelope.packet())
        return legacy
