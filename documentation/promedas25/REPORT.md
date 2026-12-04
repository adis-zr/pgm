# Promedas round 25: general runtime work removed; efficiency gate remains open

Date: 2026-12-04. This round is functionally qualified and preserves every answer
in the final comparison. It removes three general sources of unnecessary work.
It does not close the easy-case efficiency milestone: the required explanations
and limits for the historical latency outliers remain incomplete. New observations
are evidence, not permission to waive an old negative result.

No model names, query identities, cached answers, per-model cutoffs, fitted timing
constants, new mathematical methods or new confidence allocations were added to
production policy. The shared query → complete plan → consuming executor flow
remains intact. Main has not been changed or merged.

## What changed and why it generalizes

1. **Validate the first checkpoint once.** The first checked batch is already
   validated against the full original inventory, including bad unrequested rows,
   interval geometry, tolerance and positive mass. If there are no incumbent rows,
   the compact checkpoint reuses that checked value. Later batches still check
   their combined geometry and preserve the first published row. The parent still
   independently checks the result, source, contract, timing and ownership.
2. **Load only the selected adapter.** Worker dispatch resolves one registry
   entry when execution begins. Worker entry no longer eagerly imports all four adapters.
   The paired import measurement found no startup speed improvement; this is a
   dependency/work reduction, not a claimed timing win.
3. **Stop normal cleanup from rereading completed unrelated history.** A local
   bookmark taken before child launch lets each new supervisor parse only the
   appended registration suffix. File identity/size/boundary checks fall back to
   a full scan when unusable. A controller with an already valid terminal receipt
   skips the shared history entirely. The full journal stays available to ancestors
   and crash recovery; process-incarnation checks and deadlines are unchanged.

Optional diagnostic sidecars distinguish source/plan checking, arithmetic,
checkpointing, serialization/write, interpreter exit, observation and cleanup.
They do not participate in certificates or authoritative deadline decisions.
They are **off in both scored campaigns**. An atexit event is not an exit timestamp;
actual exit is bracketed by process observations.

The work arguments are in WORK_ARGUMENT.md and OWNERSHIP_HISTORY.md. The first
removes one full-inventory normalization, not half of all inference work. The
second removes parsing of H bytes of prelaunch history: normal cleanup parses
the S-byte suffix plus at most 128 boundary bytes across bookmark/validation.
Concurrent suffix registrations still count, and crash recovery can still read
the full history. Neither statement bounds elapsed time on an arbitrary host.

## Measured mechanisms

Six alternating pairs on five original fixed instruction streams retained the
instruction fingerprints and bit-identical answer rows: **60/60 worker replays**.
First-checkpoint medians (ms), including its writes:

| Query | Before | After |
|---|---:|---:|
| Promedus_14 all | 30.434 | 15.662 |
| Promedus_18 all | 26.304 | 13.763 |
| Promedus_18 single | 3.304 | 1.737 |
| Promedus_19 eight | 5.450 | 2.929 |
| Promedus_26 single | 4.732 | 2.630 |

This is roughly **44–49% less first-checkpoint time**, not an end-to-end speedup
of that size. The full worker-stage sums improved modestly in all five medians.
All later union/conflict validation remains; a strengthened nonvacuous regression
checks that a later exact certificate cannot replace the first, wider valid row.

Six alternating pairs at each ownership-history size used identical supervised
work and retained every completion and owned set: **36 supervised trials and
36 completed-attempt lookups**. Medians:

| Old unrelated registrations | Closed lookup wall ms, before → after | Supervisor CPU after entry ms, before → after | Registrations parsed by supervisor |
|---:|---:|---:|---:|
| 0 | 0.159 → 0.137 | 1.320 → 1.213 | 1 → 1 |
| 1,000 | 3.178 → 0.127 | 3.145 → 1.303 | 1,001 → 1 |
| 10,000 | 21.776 → 0.138 | 20.977 → 1.284 | 10,001 → 1 |

New controls include a real abandoned nested worker, supervisor death, full
recovery without a terminal receipt, partial writes, replacement/truncation,
invalid bookmarks and mixed/legacy registrations. A completed lookup now parses
zero shared-journal records. This confirms an unnecessary source of growing work;
it does not establish that it caused all of the earlier 154 ms or 259 ms gaps.

## Final frozen comparison

Same 28 exposed Promedas models and 96 tasks as round 24; 8-second outer allowance,
3 GiB, one numerical thread, unchanged evidence/query/accuracy/confidence hashes.
Two alternating-order repetitions for main/review/candidate; one for forced routes
and libDAI. Native compilation occurred before timing. These are exposed inputs,
not new blind scaling evidence. All end-to-end inspection, planning, startup,
execution, checking, publication and owned cleanup count.

| Arm | Completed | Published certified coordinates | Sum of task wall seconds |
|---|---:|---:|---:|
| MAIN | 174/192 | 59722 | 188.177 |
| REVIEW | 192/192 | 61388 | 77.408 |
| CANDIDATE | 192/192 | 61388 | 72.440 |
| FORCED_BLOCK | 96/96 | 30694 | 40.407 |
| FORCED_STRUCTURAL | 76/96 | 24684 | 73.391 |
| LIBDAI_JT | 72/84 | point estimates | 57.359 |
| LIBDAI_BP | 84/84 | point estimates | 3.083 |

Candidate preserves all main and review answer sets. The improvement from main's
174 completions to 192 was already present in round 24; it is not a new gain from
this round. Candidate's total wall time is 6.42% lower than
the paired review arm. Median candidate/reference cost ratios on common complete
tasks are 0.824 against main and
0.935 against review. Aggregate speed does
not override individual regressions.

Against the cheapest completing forced route, the chooser's median cost ratio
is 1.065, maximum 1.388.
There are 3 forced comparisons beyond the frozen slow-pair rule.
The final plan audit checked 149 consumed signed schedules
and 43 native orders, rehashed 5,760 raw artifacts,
and found no answer-interval inconsistencies. Decision counts: {'priced_sole_plan': 128, 'compared_two': 64}.
All candidate outputs retained explicit guarantees: {'DETERMINISTIC': 184, 'EXACT': 8}.

## Latency acceptance: open

The frozen threshold is **more than 1.25× AND more than 0.1 seconds slower**.
Final observations: 0 slow comparisons against main,
0 against review, plus the forced comparisons below.
The table lists comparisons; a task can occur more than once.

| Task | Repetition | Reference | Cost ratio | Additional ms |
|---|---:|---|---:|---:|
| Promedus_14--all | 1 | FORCED_BLOCK | 1.388 | 206.8 |
| Promedus_19--all | 1 | FORCED_BLOCK | 1.312 | 165.9 |
| Promedus_11--all | 1 | FORCED_BLOCK | 1.305 | 177.9 |

For the three final forced-route findings, recorded alternative search accounts
for 78.53 ms (Promedus_14 all), 63.46 ms (Promedus_19 all), and 84.83 ms
(Promedus_11 all). Their unchanged prospective search budgets were 78.46,
63.38 and 90.20 ms respectively; deadline polling can overshoot a budget.
After subtracting the search-time difference, 128.29, 102.48 and 93.05 ms
respectively remain unexplained. In all three pairs the consumed signed
fingerprints and recovery work counts are identical. Promedus_14 has about
84 ms extra adapter CPU, Promedus_19 has about 41 ms extra adapter CPU and
24 ms extra checkpoint CPU, and Promedus_11 has about 25 ms extra controller
publication CPU. These observations do not yet identify why that work cost more.

LATENCY_FINDINGS.json retains the actual controller/worker CPU and wall boundaries,
post-publication-to-closure spans, ownership work counts and executed work for
each final flagged comparison. These nested spans overlap and must not be added
as an additive decomposition. A slower boundary localizes an observation; it
does not by itself identify the ultimate cause. No exception is marked accepted.

The first scored source, 7c2ef5d, is also retained (paired1): main 174/192,
review 192/192, candidate 192/192; respective total times 188.812, 78.135 and
77.431 seconds. It had four slow comparisons against main, six against review,
and six against forced routes. It motivated the general ownership-history repair,
followed by a new source freeze and complete requalification. This is not the
same source rerun until green.

Other bounded diagnostics remain in the evidence:

- Six alternating repeats of round 24's 21 flagged comparisons: 252/252 complete,
  no new threshold violation in that diagnostic. This does not erase the originals.
- 21 injected-delay lifecycle controls: all retained the checked answers and
  attributed the injected startup/compute/serialization/write/exit/observation delay.
- 60 fixed-work exit traces: write-to-closure median 13.147 ms, maximum 23.753 ms.
  The old 154.1 ms event did not recur; its exact cause remains unidentified.
- 72 fresh import comparisons showed no startup benefit from lazy dispatch.
- A separate, predeclared 300-process import threshold probe caught no >80 ms
  import-CPU event. Pure imports do not reproduce the full CLI startup path and
  cannot explain its larger observed CPU entries.

Startup tails, old same-work arithmetic slowdowns, and unlocalized historical
publication/closure gaps are still open findings. The known work removals are
proved/tested locally; measured ranges are not a universal runtime guarantee.

## libDAI comparison

libDAI 0.3.2 was rebuilt from the pinned official source with Boost 1.83.0 and
passed a fresh 11/11 qualification. The exact binary and build/source identities
are in the evidence. JT completed 72/84 ordinary tasks;
PGM completed all 84 corresponding tasks. On common completions, PGM/JT median
wall ratio is 6.556; JT remains substantially faster there.
Its largest error lower bound against PGM's certified intervals was
4.99e-11, below 0.005.

BP completed 84/84, but
62/84 tasks had at least one estimate demonstrably
outside the 0.005 tolerance; worst error lower bound
0.382352917. BP completion is not certified completion.
JT's exact algorithm in floating-point likewise does not provide PGM's rigorous
numerical enclosure certificate. Twelve special-contract tasks were excluded
from the libDAI comparison by the unchanged protocol.

## Regression and reproducibility

Final qualification: **4,120 tests + 47 subtests, all 90 historical controls,
62 separately rerun specialist tests, identical parity against actual main,
DGP10 checks/oracle, wheel build and clean relocated-wheel test: PASS**.
No final historical control is blocked or waived. The specialist tests are a
separate rerun, not 62 additional distinct full-suite tests.

The first qualification's three crossover fixture errors came from using the
wrong historical roots; the pinned b269598 and 00e3c24 checkouts were restored.
D33's missing old absolute path was relocated to the same hash-verified input in
a copied manifest. All first logs are retained; the complete final qualification
was rerun with the repaired setup. The initial fixed-replay harness supported
only signed paths; its failed native-path trial remains, and the corrected full
replay preserved the original native instruction identity too.

Tested production commit: `c7b57583a914bf38cafd722cf64c9fa90796460e`.
Tested src tree: `e98373eb8841ef82cd44a48c014b9dd8857b4ebf`.
Published review parent: `00389dd1b4f622384e17d3028e7cbba1644f2452`.
Actual main: `8effacbba4db06de5fc7314fec25067b2b32d274`; the paired main arm adds
only the previously qualified CPU-receipt patch, SHA-256
`9f7296fb5679be49a6d5f485ef6173ac17ba26cc0f242bd7a081069615ab47ef`.
The final bundle adds report/evidence identities to the tested source without
changing its src tree. It is an incremental review-branch bundle, not a main merge.

REPRODUCTION.md specifies paths, dependencies and commands. The evidence contains
both scored campaigns, all first failures, diagnostic raw records, protocols,
input files, historical-control records, comparator qualification and per-member
hashes. The whole prior round 24 archive and all 21,021 members were verified;
the prior round 20 reproduction archive and all 6,125 members were also verified.

## Milestone decision and next boundary

Shared query compilation and executable, priced complete-plan competition remain
in place. Easy-case efficiency is advanced by general, measurable work removal,
but **not complete and not approved for main**. The final panel passes preservation
against main and review; three forced-route comparisons and the historical
unexplained events prevent the broader efficiency closeout. The next bounded
question is the remaining cost of identical work on the actual CLI/worker path,
including cold startup and final publication. A probe must identify a slow event
while it happens, distinguish instructions/allocations from CPU elapsed time, and
declare a maximum sampling scope before running. Repeating whole panels without
a new falsifiable intervention would not resolve that question. No per-Promedas
route rule is warranted.

Dense graphs, new inference methods, learning, cross-family scaling and a general
regret theorem were not part of this round.
