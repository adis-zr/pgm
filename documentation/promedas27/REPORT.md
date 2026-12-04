# Promedas round 27: measure the remaining runtime cost

Date: 2026-12-04. The implementation and full qualification are complete. All 192 candidate completions and every reference answer are retained. Aggregate time is 0.16% above review, but four forced-route flags remain; 25/all is also slower than main and review. The easy-case efficiency milestone is still open.

The practical target remains preserved answers and justified overhead, not a
theoretically optimal route. This round introduces general resource accounting
at existing phase boundaries. It adds no inference method, model-name branch,
per-case threshold, cached answer, confidence change or tuned routing constant.
No remote branch or main ref was pushed or merged.

## Implementation

Ordinary production results now carry user/system/process CPU, page faults,
context switches, I/O block counts, garbage-collection counts and net live-block
changes for controller and worker phases. Inspection is divided into source
parsing, structural analysis, signed-plan construction, alternative search and
finalization. Already-known work counts and plan fingerprints accompany these
spans. No sampler, per-token callback, trace file or profiling mode is enabled
in scored comparisons.

Unknown operating-system counters remain unknown and cannot refuse a valid
request. Diagnostic values are excluded from source binding, query and execution
plan identity, confidence accounting, row certification and publication authority.
Their real time and memory cost still count against the request. Existing
durable checked-answer checkpoints and authoritative deadline clocks are retained.

Six batches of 1,000 empty five-stage sequences measured a median
**31.94 microseconds** per sequence, including receipt allocation.
This isolates six snapshots and five spans. It is not the entire per-request
cost: additional metadata copying and serialization are charged in the full
benchmark. Storage and work are constant per stage, linear in retained attempts,
with no dependence on table volume or query-coordinate count. WORK_ARGUMENT.md
states the accounting and its limits.

An initial implementation named the new module resources.py and collided with
an existing native-cache utility. Integration tests caught two failures and the
native builder refused its missing imports. The original utility was restored
byte-for-byte; the new module is cost_receipts.py. Corrected targeted checks passed
93/93, then the full qualification below passed. Both failed invocations and the
repair record are included. These were implementation failures, not waived
environment prerequisites.

## Prespecified diagnostic series

The fixed diagnostic series contains 96 alternating automatic/forced-block pairs
on 36/eight, 16 on 25/eight and 16 on 32/single, interleaved rather than run until
clean. All **256 calls completed**. All 128 pairs retained the same answer
coordinates and consumed the same recorded plan/recovery work. No pair crossed
the unchanged slowdown rule. The audit checked 3,840 resource spans.

All values in this table are milliseconds:

| Task | Arm | Calls | Median total | Median inspection | Maximum inspection |
|---|---|---:|---:|---:|---:|
| Promedus_25--eight | CANDIDATE | 16 | 542.71 | 107.52 | 116.86 |
| Promedus_25--eight | FORCED_BLOCK | 16 | 480.11 | 46.15 | 49.99 |
| Promedus_32--single | CANDIDATE | 16 | 240.96 | 29.30 | 32.11 |
| Promedus_32--single | FORCED_BLOCK | 16 | 230.15 | 22.89 | 29.71 |
| Promedus_36--eight | CANDIDATE | 96 | 240.21 | 27.96 | 37.74 |
| Promedus_36--eight | FORCED_BLOCK | 96 | 231.22 | 21.78 | 29.13 |

The original 36/eight 125.46 ms inspection spike did not recur. The maximum
inspection in its 96 automatic diagnostic calls was
37.74 ms.
That nonrecurrence does not retrospectively identify the original cause.

Automatic mode performs source support checks that the forced route omits, in
addition to bounded alternative search. Their cost is separately visible in the
source span and is not silently attributed to the search allowance. Equal
consumed plans imply equal planned work, not identical CPU instructions, garbage
collection, allocator behavior or elapsed time.

## Frozen end-to-end comparison

Same 28 previously exposed models and 96 tasks; two alternating-order repetitions
of actual main, published round-26 review and candidate; one forced-route and
libDAI repetition: **936 calls**. Contracts, inputs, seed schedule, 8-second outer
allowance, 3 GiB limit, one numerical thread and the flag rule are unchanged.
The main arm uses its prequalified observational CPU-receipt patch only; its
policy and numerical implementation remain at 8effacb. Native build is setup;
per-request parsing, planning, startup, execution, validation, publication and
owned cleanup count. These are not new blind scaling results.

| Arm | Completed | Certified coordinates | Sum of task wall seconds |
|---|---:|---:|---:|
| MAIN | 174/192 | 59722 | 186.212 |
| REVIEW | 192/192 | 61388 | 72.953 |
| CANDIDATE | 192/192 | 61388 | 73.072 |
| FORCED_BLOCK | 96/96 | 30694 | 41.223 |
| FORCED_STRUCTURAL | 76/96 | 24684 | 74.643 |
| LIBDAI_JT | 72/84 | point estimates | 59.302 |
| LIBDAI_BP | 84/84 | point estimates | 3.216 |

Against main: 0 completion losses,
0 answer-set losses,
1 slow pairs. Against round-26 review:
0 completion losses,
0 answer-set losses,
1 slow pairs.
Candidate aggregate wall time changed by
+0.16% versus review.
Aggregate averages do not excuse individual answer losses or flagged comparisons.

The slow-pair rule remains **more than 1.25x AND more than 0.1 seconds slower**.
Against the cheapest completing forced route, the median ratio is
1.051 and the maximum is 1.433.
Flagged comparisons:

- Promedus_25--all, repetition 1, versus MAIN: 385.18 ms extra (1.374x).
- Promedus_25--all, repetition 1, versus REVIEW: 319.85 ms extra (1.292x).
- Promedus_14--single--tight, repetition 1, versus FORCED_BLOCK: 120.23 ms extra (1.426x).
- Promedus_33--single--exact, repetition 1, versus FORCED_BLOCK: 101.27 ms extra (1.417x).
- Promedus_25--all, repetition 1, versus FORCED_BLOCK: 427.39 ms extra (1.433x).
- Promedus_11--all, repetition 1, versus FORCED_BLOCK: 157.15 ms extra (1.278x).

The raw audit rehashed 5,760 artifacts, verified
149 consumed signed schedules and
43 native orders, and found no interval inconsistencies.
Decision counts: {'priced_sole_plan': 128, 'compared_two': 64}. Guarantees: {'DETERMINISTIC': 184, 'EXACT': 8}.
Optional search used at most 104.04 ms, with maximum
polling overrun 5.698 ms.
Its existing cap remains one quarter of forecast avoidable retained-route work.
It is a forecast-relative expenditure cap, not a best-in-hindsight theorem or a
universal wall-time bound.

## What the runtime evidence establishes

The new scored records distinguish four cases. All comparisons below refer to
repetition 1, and all retain the same signed numerical configuration as their
forced-block counterpart:

| Task | Automatic ms | Forced ms | Additional search ms | Observed residual |
|---|---:|---:|---:|---|
| 14/single/tight | 402.45 | 282.22 | 23.73 | Worker source parsing: 30.08 vs 7.55 ms; worker entry CPU: 73.10 vs 50.11 ms. |
| 33/single/exact | 344.26 | 242.99 | <0.01 | Inspection: 70.60 vs 17.78 ms; inspection system CPU: 16.62 vs 0.38 ms. Search was vetoed by the exact contract. |
| 25/all | 1,414.66 | 987.27 | 104.04 | Worker adapter CPU: 746.11 vs 625.02 ms; controller attempt CPU: 187.03 vs 34.19 ms. |
| 11/all | 721.54 | 564.39 | 75.70 | Worker adapter CPU: 361.21 vs 296.08 ms, almost entirely additional user CPU. |

These nested measurements cannot be added into a wall-time total. In 25/all,
inspection matches review closely; the 319.85 ms review gap is concentrated in
execution and controller processing. The second candidate repetition consumed
the same recorded work and completed in 1,055.71 ms. Neither repetition replaces
the other. The analogous second candidate totals for 14/tight, 33/exact and
11/all are 313.21, 219.79 and 670.79 ms.

A fixed follow-up replayed the two original worker instruction packets on all
four cases: 80 ordinary worker calls and 16 valid arithmetic-digest calls. All
answers matched. Each case had an identical, nonempty ordered operand digest
across its four observed replays. The digest covers Fraction construction and
addition, subtraction, multiplication and division; it does not count every
integer or interpreter operation. The ordinary automatic-minus-forced median
adapter CPU differences were +1.67 ms, +0.23 ms, +10.16 ms and -1.56 ms for the
four cases in the table. Their full finite ranges are in FOLLOWUP_AUDIT.json.
This rules out a hidden difference in the observed arithmetic stream in those
replays. It does not identify the runtime cause of each scored outlier.

The first digest implementation mistakenly matched a nested worker command in
the supervisor's argv. The supervisor overwrote the real worker file with an
empty digest. This was caught by inspecting the zero operation counts before
using the result. The corrected observer matches the module position exactly
and the acceptance guard requires positive construction and multiplication
counts. Only the 16 digest workers were rerun; the 80 ordinary observations were
retained. The invalid captures and first source hashes remain in the archive.

Four controller-only profiles of 25/all also completed. They show 70-79 child-tree
enumerations taking 14.36-17.54 ms cumulatively under profiling, and exactly 1,996
parent accepted-row checks per request. These results do not establish redundant
validation or tree enumeration as the explanation of the original 187.03 ms
controller-attempt CPU. Profile timing is not scored performance.

An interim progress message incorrectly stated that only one forced-route flag
remained and none existed against main/review, before the completed audit was
read. It was corrected promptly. The audited six comparisons across four cases
above, not that preliminary statement, are the final record.

Inspection, signed execution and optional observer source files are identical
between rounds 25 and 26. Only switchboard and publication source changed.
This excludes newly added inspection logic as the explanation of that historical
inspection increase. It does not identify a particular kernel or interpreter
operation. Historical source identities and the original raw slow cells are
preserved alongside the new observations.

User/system CPU is OS accounting, not a syscall trace. Collection counts and
fault counts are not elapsed-time attribution. Worker spans nest inside
controller attempt spans and cannot be added to them. Entry CPU is a lifetime
total before entry, not startup wall duration. No absent historical counter has
been reconstructed from a later run.

## libDAI

The pinned libDAI 0.3.2 binary passed all 11 qualification controls again.
JT completed 72/84 calls and BP returned
84/84. The median PGM/JT end-to-end ratio on
common JT completions is 7.158.
BP was demonstrably outside epsilon=0.005 on at least one coordinate in
62/84 tasks; the largest certified lower
bound on point error was 0.382352917.
Returned or converged BP points do not supply PGM's certified accuracy contract.
Task-level errors, censoring, binary identity and raw outputs are retained.

## Qualification and disposition

**4,135 tests plus 47 subtests**, all **90 historical controls**, and 62 separate
specialist checks passed. Main parity is identical and clean installed-wheel
relocation passed. There are no blocked or waived controls.

Diagnostic runtime commit: a2af342e374a0b66ce5f52debdc76a683432aab9.
Qualified and benchmarked commit: `28913e2f5b5f6c79d6ae365712463d17265af2bf`.
These have the same src and test trees. The final evidence/documentation commit
also preserves those trees. The incremental bundle requires published review
e69368d58235db55f1c7383e80ba4f9e8168ae21 and only advertises the new review-work ref.

The milestone remains OPEN under the agreed performance gate. This is a qualified
development checkpoint, not a merge recommendation. No answer, completion or
certificate defect was found, and the library has no newly introduced routing
special case. The remaining obligation is a defensible account of the observed
runtime-cost bursts, including the original round-26 36/eight inspection event.
Its missing counters cannot be recovered by clean later runs.

The new evidence narrows the investigation: bounded search explains only part of
the gaps; the retained numerical packets and observed arithmetic streams agree;
large excess cost appears in common source/startup/execution/controller work.
It does not justify four model-specific fixes, changing the confidence contract,
calling every gap host noise, or relaxing the frozen threshold after the run.
A future diagnostic should capture the actual slow request's execution-rate and
controller processing evidence together. No additional algorithm rewrite is
supported by this round's observations.

Dense graphs, cross-method optimization, learning, blind external scaling and a
general regret theorem are outside this round. They are not newly imposed gates.
