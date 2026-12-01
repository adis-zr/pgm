# Reconcile a late observation of already-closed work

This separate runtime change addresses a parent observation race. A parent
can poll a still-running supervisor at worker deadline W even when the worker
has finished and the supervisor is completing its receipt. Old `COMPLETED`
receipts and rounded relative `wall_s` cannot prove when owned work closed;
they are insufficient to recover an old refusal.

The parent now records that W observation as provisional and polls only until
its already-frozen return deadline A. The independent supervisor continues to
enforce the original W. Memory excess remains an immediate interrupt. A is
unchanged and still includes receipt transport, validation and final cleanup.
An attempt still alive at A is stopped and cannot publish.

Reconsideration requires new evidence from this launch:

- A fresh attempt nonce is bound into worker arguments and unique supervisor
  START/SPAWNED/RECEIPT records, with supervisor and worker process incarnation.
- The worker overwrites any backend-supplied completion field. After full
  normalization and both payload encodings, `write_result` inserts its exact
  round-tripping absolute pre-commit timestamp. Its stamp binds W, worker start,
  source, query fingerprint, backend, policy, mode, epsilon, prospective risk,
  seed, memory and structural route/compute boundary.
- The supervisor samples `owned_work_closed_monotonic` only after observing
  exit zero and every owned/nested group empty. Signals, kills, survivor
  cleanup, missing nested receipts and unresolved ownership cannot produce a
  natural-completion attestation. This is a conservative observation timestamp,
  not an inferred historical process-exit time.
- The exact order must be `attempt start <= supervisor start <= worker start
  <= publication <= owned closure <= W`. Missing, nonfinite, boolean, stale,
  cross-attempt or contradictory fields refuse reconciliation.

The parent reads a bounded, stable regular output file only after worker closure.
It uses a nonblocking, no-follow open and checks the descriptor's file type
before reading, so a FIFO or substituted final symlink cannot bypass admission.
It uses its existing immutable query descriptor, passed locally and excluded from
the CLI/diagnostic record. It validates source/contract identity, exact emitted
inventory, mass, mode/label, probability geometry and simplex before A. Missing
states of requested variables remain unknown during this check; validating a
single emitted coordinate must not falsely require that state to sum to one.
Original full-worker validation/projection diagnostics are preserved unchanged.

Regular and final cleanup must establish natural completion without any signal,
kill, identity refusal or unresolved group. The final parent sample is after
all parsing, validation, cleanup and bounded log collection. Crossing A still
rejects the staged candidate. The controller retains its outer publication
guard and independent row checks.

The optional new attestation is required only to reconsider an observed-W
refusal. Ordinary prior on-time paths retain their compatibility behavior;
direct calls without a parent-owned query descriptor cannot use reconciliation.
In particular, a poll that directly reports an exited supervisor can still use
the inherited ordinary acceptance path; this repair does not claim every
legacy accepted receipt now proves owned closure before W. Raw new timestamps
are checked before use, and nonfinite values are replaced by null only in the
public diagnostic copy, never repaired into valid acceptance evidence.
No earlier result is retroactively accepted, and no historical recovery is
claimed without a new source-bound run.

The trusted boundary remains the worker/supervisor implementation and private
invocation artifacts. A nonce prevents stale/cross-attempt confusion; it is not
a claim that arbitrary malicious executable code cannot forge its own clock.
Existing process-group/incarnation limitations are not replaced by a stronger
unproved operating-system guarantee.

Independent controls are in `test_query_adaptive14_completion_race.py`: a real
worker normalization/publication path under controlled clocks, plus malformed,
late-work, ownership, mass/geometry and final-A counterexamples. Implementation
and static review launch no tests, builds or numerical jobs; qualification is
root-supervised and must bind this new source separately from prior campaigns.
