# Finite follow-up for the round-27 P11/all forced-route flag

Registered after the 936-cell campaign and before any follow-up invocation.
The scored observations remain unchanged: 721.54 ms automatic, 564.39 ms forced;
75.70 ms additional graph search and 65.13 ms additional worker adapter CPU.
The adapter CPU difference is almost entirely user CPU. The two original
numerical configurations, source bindings, query-problem identity, risk allowance
and retained signed plan match. The rationale/admission records and resulting
outer instruction fingerprints differ.

Hypothesis to discriminate: an unrecorded change in the arithmetic stream under
the two instruction packets, versus variation in executing the same arithmetic.
Replay each original complete instruction packet, preserving its own fingerprint,
source, query, seed and numerical configuration. Refresh only the expired worker
deadline and output location, using the existing isolated-worker replay procedure.
No new route selection is performed. Confirm all certified rows equal the source
cell's rows.

Exactly ten alternating packet pairs run with ordinary resource receipts and no
profiler: 20 worker calls. Exactly two further alternating pairs run with a bounded
streaming arithmetic digest: four worker calls. The digest records call counts and
hashes the actual Fraction construction/add/subtract/multiply/divide operands in
order; it retains no per-operation records. This observer is diagnostic only and
its elapsed times are excluded from the scored campaign and ordinary replay cost.
No repeat-until-clean, new production code, CPU-affinity tuning or cache policy.

Compare operand hashes/counts, certified outputs, executed schedules and ordinary
adapter wall/process/user/system CPU across the frozen 24 calls. Identical hashes
support identical observed arithmetic streams; this excludes hidden arithmetic
as a cause in these replays, not every possible interpreter or kernel operation.
Replay distributions are finite observations, not a universal host-time bound,
and do not retrospectively supply missing counters for the round-26 P36 event.
