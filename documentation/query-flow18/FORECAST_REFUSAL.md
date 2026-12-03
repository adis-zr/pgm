# Construction forecasts and independent fallback

The b419c96 external replay exposed partial-publication losses on `1jer`.
The candidate had memory-feasible mini-bucket plans, but their paid construction
forecasts did not fit the local construction window. The engine reported
`MEMORY_POLICY_REFUSED`, so the adapter never offered the already available
conditional-bounds method. The baseline reached that method after a different
typed refusal and published 31 requested coordinates in the loose single-query
case (both repetitions); the candidate published zero.

The repair reports `CONSTRUCTION_FORECAST_REFUSED` when at least one cap fits
memory and is declined for forecast time. Actual hard expiry remains `DEADLINE`;
failure of every memory admission remains `MEMORY_POLICY_REFUSED`. No refused
mini-bucket plan executes. The existing conditional fallback owns the single
applicability check, including the typed forecast record, absence of primary
publication, automatic policy, and non-exact mode.

The fallback independently computes rational enclosures on the original bound
model. Its unchanged allowance is at most one quarter of actual remaining
compute time, capped at two seconds. The original hard deadlines, memory
headroom, positive-mass witness, requested coordinates and common publication
checks remain authoritative. A planning forecast is neither a probability
certificate nor permission to publish a pending exact row.

Controls exercise the actual engine refusal boundary with separate time,
memory and hard-expiry cases; the block adapter's original-model fallback;
malformed or admitted plan records; exact/accepted-mode exclusions; stale
remaining-time diagnostics; and disconnected zero mass. The b419c96 observations
remain evidence and are not replaced by the repaired run.
