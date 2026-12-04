# Promedas round 26: account for and reduce publication work

Date: 2026-12-04. The round is functionally qualified and retains all 192 candidate completions and every reference answer. Publication work is measurably lower. The easy-case efficiency milestone is still open because one review slowdown and four forced-route comparisons lack a complete causal closeout.

The target remains justified overhead and preserved easy cases. A theoretically
optimal route is not required. Main and the remote review branch were not changed.
Production contains no new model names, per-case thresholds, graph-family tests,
cached answers, confidence changes, or tuned routing constants.

## Changes and the argument

- Full-source worker validation accumulates its exact interval-box totals while
  the endpoints are already parsed. It no longer converts the same bounds twice
  or creates Fraction(1) values for each unknown state. Missing/withheld states
  still mean [0,1], and all source rows are checked before query projection.
- A controller accepting the first checked row for a coordinate does not calculate
  a width comparison against an absent incumbent. Independent parent validation,
  later conflict checks and combined-box checks remain.
- The final radius summary parses each point once. It is recomputed from current
  rows, with no cross-call cache or trusted backend summary.

For N supplied published-label rows with string-encoded fields and P rows surviving epsilon, worker
normalization changes from **3N + 2P numeric string parses to 3N**. Controller
acceptance still parses all three fields independently. First insertion removes
two further parses per accepted row, and the radius summary removes one.
WORK_ARGUMENT.md gives the invariant and its limits. These are deterministic
work reductions, not a universal elapsed-time bound.

## Measured mechanism

Six alternating pairs, each with 20 repetitions, on four fixed saved outputs;
all old/new outputs matched. The one-coordinate case reconstructs the original
inventory before projection. Medians in milliseconds:

| Case | Stage | Before | After | Reduction |
|---|---|---:|---:|---:|
| Promedus_14--all | normalize | 12.752 | 10.076 | 21.0% |
| Promedus_14--all | controller | 19.084 | 15.076 | 21.0% |
| Promedus_19--all | normalize | 19.659 | 15.425 | 21.5% |
| Promedus_19--all | controller | 29.274 | 22.882 | 21.8% |
| Promedus_11--all | normalize | 14.215 | 11.163 | 21.5% |
| Promedus_11--all | controller | 21.868 | 16.867 | 22.9% |
| Promedus_32--single | normalize | 1.840 | 0.392 | 78.7% |
| Promedus_32--single | controller | 0.024 | 0.019 | 22.7% |

These are publication-stage measurements, not end-to-end inference speedups.
The initial harness incorrectly passed the single returned coordinate as a full
variable inventory. The unchanged review normalizer refused its impossible
simplex. The failed invocation is retained; the corrected harness uses the full
original inventory, and journals each timed observation. It ran the same fixed
four-case protocol once. This failure was in the harness input, not the library.

## Actual-process diagnosis

The new diagnostic is disabled in scored comparisons. It buffers phase CPU/wall,
user/system CPU, faults/context switches, GC and 5 ms Python stack samples. It is
bounded to 512 events, 2,000 samples and 512 collections per process; no recorded
trace was truncated. Controlled CPU work, waiting and collection were distinguished.

The prespecified 16 observer comparisons, 96 automatic/forced calls, 24 identical
forced-command controls and six fixed-instruction worker profiles all completed.
The 48 automatic/forced pairs had no threshold slow pair. This does not erase the
original three round-25 gaps. The median observed-minus-plain differences were approximately
14.6 ms on 14/all and 5.6 ms on 32/single, so its times are not scored as ordinary
production performance.

Each instruction packet was replayed twice, preserving exact answers and numeric
call counts. A subset of the counts per execution:

| Case | Fraction multiplication | Fraction construction | gcd |
|---|---:|---:|---:|
| Promedus_14--all | 215,900 | 156,409 | 447,510 |
| Promedus_19--all | 171,057 | 132,615 | 365,726 |
| Promedus_11--all | 247,217 | 178,738 | 511,851 |

The aggregate explicitly selects the worker profile by its PID and recorded role,
and requires nonzero numeric counts. A draft had selected a supervisor profile
for 11/all; that aggregation error was corrected from the same raw captures,
without rerunning an experiment. Both the original aggregate and the correction
record are retained.

This establishes the repeated work on those fixed schedules. It does not prove
identical elapsed cost, nor supply missing stack traces for the historical runs.

The first observed 14/all call captured source-to-bytecode compilation: seven
controller stack samples and two worker samples. Controller startup was 97.7 ms
CPU versus about 46.0 ms in the later warm observations; worker startup was 68.2
ms versus about 43.0 ms. That is direct evidence of cold compilation contributing
to a startup increase. Samples do not exactly allocate all excess system CPU,
and this finding does not explain older spikes occurring after warm-up.

## Frozen end-to-end comparison

Same 28 exposed models and 96 tasks; two alternating-order main/review/candidate
repetitions, one forced-route and libDAI repetition: **936 calls**. Each request
has the unchanged 8-second outer allowance, 3 GiB, epsilon and confidence contract,
and one numerical thread. Native compilation is setup; all per-request parsing,
planning, startup, execution, validation, publication and owned cleanup count.
These are previously exposed inputs, not new blind scaling evidence.

| Arm | Completed | Certified coordinates | Sum of task wall seconds |
|---|---:|---:|---:|
| MAIN | 174/192 | 59722 | 184.607 |
| REVIEW | 192/192 | 61388 | 72.354 |
| CANDIDATE | 192/192 | 61388 | 71.787 |
| FORCED_BLOCK | 96/96 | 30694 | 40.439 |
| FORCED_STRUCTURAL | 76/96 | 24684 | 74.095 |
| LIBDAI_JT | 72/84 | point estimates | 58.829 |
| LIBDAI_BP | 84/84 | point estimates | 3.277 |

Compared with main: 0 completion losses,
0 answer-set losses,
0 slow pairs. Compared with published
round-25 review: 0 completion losses,
0 answer-set losses,
1 slow pairs.
Candidate total wall time changed by
-0.78% versus the paired review arm.
Aggregate improvement cannot excuse an individual loss.

The slow-pair rule remains **more than 1.25× AND more than 0.1 seconds slower**.
Against the cheapest completing forced route, the median cost ratio is
1.049 and the maximum is 1.562.
The forced-route flags are:

- Promedus_18--single: automatic 0.415629 s; FORCED_BLOCK 0.312775 s; 1.329×.
- Promedus_25--eight: automatic 0.611283 s; FORCED_BLOCK 0.448675 s; 1.362×.
- Promedus_36--eight: automatic 0.359434 s; FORCED_BLOCK 0.230184 s; 1.562×.
- Promedus_23--eight: automatic 0.852973 s; FORCED_BLOCK 0.674658 s; 1.264×.

The audit rehashed 5,760 artifacts and checked
149 consumed signed schedules and
43 native orders. No interval inconsistencies were found.
Decision counts: {'priced_sole_plan': 128, 'compared_two': 64}. Guarantee counts: {'DETERMINISTIC': 184, 'EXACT': 8}.

Optional alternative search remains capped at one quarter of the retained plan's
forecast avoidable cost, subject to affordability and contract checks. It is an
explicitly priced experiment. Observed maximum search: 0.104050 s;
maximum polling overrun: 1.859 ms. With exact
forecasts the conditional work argument is C + 1.25A + polling overrun. With real
forecast error, this is a forecast-relative expenditure cap, not hindsight optimality.
The coefficients and exploration fraction were not retuned to these cases.

## libDAI

The pinned libDAI binary passed all 11 comparator qualification controls again.
JT returned on 72/84 calls; BP returned on
84/84. On common JT completions, the median
PGM/JT end-to-end cost ratio is 6.738.
BP has at least one coordinate demonstrably outside epsilon=0.005 in
62/84 tasks; its worst certified lower
bound on point error is 0.382352917.
A returned/converged BP point estimate is not a certified completion under PGM's
contract. Full task-level errors, censoring and raw output are in the evidence.

## Qualification and remaining work

**4,128 tests plus 47 subtests passed**, all **90 historical controls passed**,
62 separate specialist checks passed, main parity was identical, and clean wheel
relocation passed. No blocked dependencies or failing tests were waived.

Qualified runtime commit: `60b92a7f6801b482dfd92329673e2ff89ae7db15`. Benchmark commit:
`33298c4401e68e8de1e730fd75b9a23e4eb72fae`. Their src and test trees are identical; the intervening
commit only repairs the diagnostic harness inventory and records that repair.
The final documentation commit preserves this runtime tree.

The easy-case efficiency milestone remains **OPEN**, with a specific shared-runtime
question. The scored comparison contains one slowdown versus review (36/eight)
and four versus forced block (18/single, 25/eight, 36/eight, 23/eight). These are
five comparisons across four cases, not five independent failures. There are no
completion, answer-set or numerical-validation losses.

The 36/eight review comparison is concentrated in inspection: 125.46 ms versus
29.77 ms, including 120.88 versus 29.78 ms of controller CPU. Its signed plan
and recovery counts are unchanged, and optional graph search uses only 4.56 ms.
Its full 129.30 ms end-to-end difference therefore cannot be justified merely
by the exploration cap. The newly observed publication work is not its cause.

A prespecified follow-up of eight automatic/forced pairs on each of the four
newly flagged cases completed 64/64 calls. Every pair consumed the same signed
plan. Three cases had no diagnostic slow pair; 25/eight had one. In that observed
repeat, 55.0 ms of the 129.6 ms gap was alternative search. Worker adapter CPU
was 245.0 versus 208.5 ms: **39.2 ms more system CPU but 2.7 ms less user CPU**,
with 1,705 versus 1,707 minor faults. This is direct evidence of variation in
system CPU while doing the same planned work. It is not proof of which kernel
operation caused it, or retrospective proof about each older event.

The 36/eight inspection spike did not recur in those eight pairs (maximum
inspection 30.20 ms). It stays open; disappearance is not a repair. The original
round-25 spikes also remain in the historical record. The next investigation
should capture user/system CPU and subphase work in ordinary scored inspection
and startup receipts, so a rare event has its own evidence. It should not add
model-specific routing rules or chase a theoretically optimal path. No main
merge or performance waiver is part of this checkpoint.

The evidence preserves the first failed diagnostic invocation, all successful
repetitions, the original three round-25 forced-route gaps, source/input/binary
hashes, full qualification and the raw 936-call panel. It does not relabel a
nonreproduced timing spike as repaired. Dense-graph research, cross-method optimality,
learning and a general regret theorem remain outside this round.
