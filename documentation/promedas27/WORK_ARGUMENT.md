# Resource accounting without changing the computation contract

The prior rounds' work reductions remain: query-dependent signed recovery, a
shared executable plan, capped alternative search, lazy adapter imports, one
normalization at the first nonempty checkpoint, and no redundant endpoint
conversions during publication. This round adds observation of those operations;
it does not add an inference method or change their numerical implementations.

## Fixed work for a receipt

Each sample reads two process clocks, at most one getrusage record, one live-block
counter, and three garbage-collector generation counters. An inspection records
six samples delimiting exactly five adjacent phases. Controller and worker spans
record two samples at each existing phase boundary; repeated controller attempt
spans accumulate into one entry. There are no per-factor, per-token, per-sample,
per-query-coordinate or per-elimination-step callbacks, stack sampling threads,
sidecar files or new hard-deadline reads. Already-computed counts and the existing
plan fingerprint are copied into the inspection receipt without rescanning input.

Thus receipt construction/storage is constant per phase and linear in the number
of attempts whose worker records are retained. It does not depend on table size,
query size or graph density. Six batches of 1,000 empty five-phase sequences
measure its cost separately. That measurement is not a whole-request overhead
bound: the additional metadata is also copied and serialized in the actual API,
and the end-to-end campaign includes that cost.

## Separation of concerns

Resource values are diagnostic metadata. They are not used to bind the source,
form a QueryProblem, fingerprint executable instructions, allocate probability
of failure, certify a row, or authorize publication. A mutation control checks
source/problem/plan identity after replacing the recorded values. Unsupported
Unix counters are recorded as unknown; their absence does not refuse inference.
The original controller/worker publication clocks remain authoritative. The
receipt's actual elapsed and memory costs still count against ordinary request
limits, so instrumentation can affect a borderline deadline just like any work.

Inspection labels a phase before doing its work. On a typed refusal its metadata
retains the unfinished phase. The final complete phase list is source, structure,
signed candidate, alternative search, and finalization. Worker stage contexts
record completed or refused spans in their existing finally path. A process kill
cannot promise to serialize a resource receipt; existing durable checked-answer
checkpoints and phase markers retain their separate responsibilities.

## What can be inferred

Adjacent inspection spans partition the measured inspection interval. A stage's
user/system counters distinguish OS-accounted user and system CPU. Clock readings
are sequential, so small differences from the separate process CPU clock are
expected. Faults and collection counts are counts, not time attribution. Live
blocks are signed net changes, not a peak-memory bound. Entry CPU counters are
lifetime process totals before entry, not startup wall-clock durations.

Worker spans nest inside the controller's attempt interval; summing them with
controller wall time double-counts. Identical source hashes, retained plan
fingerprints and executed recovery counts establish identical planned work, not
identical machine instructions, allocations, runtime state, or elapsed cost.
Higher system CPU does not identify which syscall or kernel operation caused it.

The alternative-search argument remains conditional: if A is avoidable work in
the retained route and C is unavoidable request work, an accurate forecast and
the existing quarter-A search cap give C + 1.25A plus polling overrun for keeping
that route. With real forecast error the cap is relative to the forecast. It is
not a guarantee against the best route in hindsight or a bound on arbitrary
operating-system delay. Automatic source support checks also do real work that a
forced route omits; those are separately recorded rather than hidden inside the
search allowance.

An old event lacking these counters remains an old event lacking these counters.
Nonrecurrence or a later event with similar timing cannot retroactively supply
its cause. The frozen slow-pair rule and answer-preservation obligations are
unchanged. No model-specific branch, threshold, cache, confidence change or
production coefficient is added in this round.
