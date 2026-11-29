# Round-7 regression source audit

This is a static audit of published prerequisite
`b26959890dcf75c1fa72f822d31482655d4dad39` and reviewed delivery
`00e3c24e82e0f2aded73a0cdc6550bf9435c6067`. It does not replace the frozen
round-7 evidence, waive its integration HOLD, or establish a timing cause.
Source references below refer to the reviewed delivery unless noted.

## What the source comparison establishes

Eight production files change between the two commits: the package version,
the structural core, its floating wrapper and native kernel, the structural
adapter, planning features, the new stream-cost helper, and automatic policy.
The block inference implementation, block adapter, attempt runner, supervisor,
publication boundary, and switchboard are unchanged.

The four models with lost full-marginal coordinates do not execute the new
query projection. In `src/pgm/planning/features.py`, nonpairwise models return
at line 293 and nonbinary free variables return at line 303. New projection
work begins at line 308. The affected full-query records also report
`explicit_subset=false` and no projected execution. On these paths,
`src/pgm/policies/automatic.py:57` adds a forecast lookup whose result is absent;
the new projection branch is not entered.

`src/pgm/backends/worker.py:29` loads the adapter registry eagerly, but adapter
algorithm imports are lazy. The block implementation is loaded by
`src/pgm/backends/block.py:16`. Registry import alone does not load or run the
changed structural native kernel in a block worker. The block adapter passes
the request seed and the established schedule, proposal, capacity, and batch
settings explicitly. The block RNG remains `np.random.default_rng(seed)` at
`src/pgm/algorithms/block/integrated.py:971`.

`src/pgm/runtime/attempts.py:227` sets OMP, OpenBLAS, MKL, and NumExpr thread
counts to one. No new seed construction, policy-dependent block arithmetic,
or represented-plan change was found for BN_13 or ObjectDetection_24. This
does not prove equal end-to-end cost or rule out environmental differences.

## What the existing raw evidence distinguishes

The original `documentation/query-adaptive-round7/REGRESSION_AUDIT.md` records
six task/repeat pairs, 55 lost coordinate-instances and 14 lost complete-variable
instances. It remains the source of the frozen numerical observations.

- **1jer:** unchanged conditional construction reaches a different prefix at
  its two-second cutoff.
- **1qt9:** the existing half-second support-closure boundary changes which
  representation reaches subsequent inference; the direction reverses across
  repeats.
- **BN_13 and ObjectDetection_24:** represented plans and PAC settings agree,
  but fewer draws are completed by the candidate. ObjectDetection_24 receives
  slightly more block time and still has lower measured draw throughput.

These observations justify separating construction-boundary variation from
sampling-throughput variation. They do not identify host noise as the cause
and do not authorize removing the failed preservation gate.

## Fixed-work diagnostic requirements

`Certificate.update_batch()` at `integrated.py:637` determines the numerical
certificate state. `Certificate.sets()` at line 643 reads that state without
mutating it. The sampling loop checks publication on wall-clock cadence
(line 1465), and the first passing interval is retained (lines 1423–1426).
Thus equal final draw counts alone do not imply byte-identical published
intervals: publication may have happened at different valid prefixes.

A nonpublishing fixed-work comparison should bind the constructed plan,
proposal, sample stream, batch sizes, certificate accumulators and final
`sets()` values. Record the draw count at each publication check separately.
Compare worker phases and cache counters, and bind interpreter, NumPy and
loaded numerical-library identities. The changed structural kernel is not
the kernel of the affected block PAC loop.

## Inherited timeout control: issue and repair

The original `tests/test_public_api.py:242` gave a replacement sleeping worker
a 0.3-second contract, then unconditionally dereferenced its supervisor
receipt. It had no handshake demonstrating that a worker had started.

The supervisor installs its signal handler at
`src/pgm/runtime/supervise.py:140`, writes START at line 141, and launches the
worker only at line 151. The attempt runner can reach its deadline and
terminate the supervisor before those events. A missing receipt is possible
before any worker exists. `src/pgm/runtime/attempts.py:270` represents that
absence explicitly. Successful publication still requires a valid terminal
receipt and resolved cleanup (lines 277–283 and 307).

This explains a flaw in the test's assertion, not the cause of every recorded
Mac failure. Establishing an individual failure's lifecycle requires its
START/SPAWNED records and cleanup result. No worker leak or late publication
is established merely by the absent receipt.

The test-only repair splits the lifecycle into three controls:

1. An already expired attempt must never invoke `Popen` and must publish
   nothing.
2. A supervisor stand-in paused before initialization creates no worker and
   no ownership records. Injecting expiry must reap that process, resolve
   cleanup, publish nothing, and tolerate the correctly absent receipt.
3. A real supervisor launches a worker which writes a candidate output and
   a PID handshake. The test waits for both that PID and the real SPAWNED
   record, then advances only the attempt runner's clock across its deadline.
   It requires zero accepted output, a terminal receipt, empty owned groups,
   resolved cleanup, and the worker's death.

The clock injection is local to the attempt-runner module; real subprocess
waits, the supervisor, and a bounded startup watchdog retain the real clock.
The change does not merely enlarge the old 0.3-second deadline. Production
runtime and inference are unchanged. Test execution and its outcome are
recorded by the investigation's qualification receipts, not asserted here.

## Transitive import qualification after timed diagnosis

The block worker import closure is not wholly byte-identical: `blockres.py`
imports structural `core.py`, one of the changed round-7 modules. Its only
use by `integrated.solve` is the unchanged `read_uai` alias, bypassed when
the public worker supplies the already validated model and binding. The
changed structural execution, verification and query-lifting functions are
not invoked by the PAC construction or loop. Layered/ancestral construction
calls unchanged `cex_executor` primitives directly.

On all 17 returned ObjectDetection_24 block attempts, the recorded recovery
uses five dense blocks, zero shared blocks, 31,413,312 recovery bytes,
379,701,000 query work, batch/chunk 1024, and no response-cache work.
The numerical-widening metadata agrees. Mini-bucket and contraction tie
orders are stable integer/scope orders; object identity is used for memo
and ownership lookup, not sorting. Dense response matrices use the same
`np.zeros` allocation paths.

The original fixed-work comparisons subsequently matched all captured
construction objects and arithmetic state. Physical allocation/alignment
and GC state are not established identical by those value fingerprints.
The added core-import crossover tests this remaining source-linked
possibility without asserting it is the cause. No production refactor is
justified merely by the existence of the import dependency.
