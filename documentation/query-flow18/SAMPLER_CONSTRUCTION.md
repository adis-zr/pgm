# Paid construction and optional sampler rows

The first cost probe used a fixed one-million-entry array. D26 exposed an
admitted sixteen-million-entry construction whose actual forward time exceeded
that forecast. The probe now uses the largest admitted product footprint,
capped by separately admitted scratch at 32 bytes per entry. Its measured
time is charged before cap selection. The record states when scratch capacity
prevented probing the full footprint. This remains a scheduling forecast, not
a runtime or soundness bound.

D15 also exposed a separate failure: optional precomputed conditional rows
could exhaust preparation and close a valid direct sampler. The shared planner
now records a bounded optional materialization stage and its direct-law
continuation. This uses the existing common construction allowance
`publication_reserve(remaining)`; it introduces no model-specific allowance.
An incomplete row table is discarded, complete earlier tables remain usable,
and all other steps consume the existing log-table sampler. The recorded
elimination order, groups, source log tables, uniform draws, truncation and
confidence allocation stay fixed. A hard deadline or a numerical/layout error
still refuses the sampler.

The cached and direct branches compute the same conditional rows with the same
binary64 operations. Representation selection occurs before any draws. Thus a
resource refusal of row materialization changes work, not the sampled law or
the certificate's probability argument. The admitted full row allocation still
upper-bounds every complete prefix and its one in-flight row.

Controls compare exact sample bytes, log probabilities, zero flags and RNG
state after zero or one completed row table followed by an injected optional
cut. Separate controls retain hard-expiry and numerical-defect refusals. The
new plan footprint probe has independent workspace and shape controls.

Qualification5 (f5ca944) failed D15, D26 and D33 and is retained. A five-repetition
diagnostic with the footprint probe alone failed D15 three times; adding the
planned optional-row continuation passed D15 and D26 in all five repetitions.
D33 passed four and failed one in that diagnostic. These in-process diagnostic
repetitions do not supersede isolated historical qualification or establish
D33 closure.
