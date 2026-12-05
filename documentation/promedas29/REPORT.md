# Promedas Round29 — counted external baseline

The external operation baseline is complete. We now have libDAI junction-tree
and belief-propagation curves on the same questions as the frozen Round28 PGM
curves. The supported inference runtime is unchanged. This is a measurement
milestone, with no new inference method or adaptive policy.

The principal finding is straightforward: on these models, both libDAI methods
perform the same inference work for a singleton question and the full question.
The extra full-query cost is mainly recovering and publishing more answers.
PGM's fixed signed route already changes its recovery work with the question.
These observations describe each engine's growth; the instruction units cannot
be divided to claim a cross-engine speedup.

## Scope and qualification

The original panel has 28 exposed Promedus models and 279 nested questions, from
one variable to all 196–1,035 unobserved variables, requesting both states.
The controlled panel adds 24 finding-prefix questions, 24 coupling questions,
and 40 accuracy/confidence/exact-mode questions. These are the same 88 derived
tasks as Round28. No fresh unseen-model or dense-graph claim is made.

Each of the 367 questions ran through both fixed libDAI arms, once plain and once
counted: **734 pairs, 1,468 new solver executions**. All 734 pairs have complete
operation ledgers. All 734 agree in return status, answer bytes, side records,
iterations and refusals. There are no censored runs or observation-parity
exceptions. Every scheduled row was reconstructed from source inputs, query
files, raw outputs, ownership receipts and counter files in an independent
post-run audit.

Validation passed: **4,166 tests plus 47 subtests**, all 90 historical controls,
62 specialist conformance tests, identical public parity, the DGP10 checks and
oracle, and clean installed-wheel relocation. The 14 new measurement controls
include hand-counted loops/branches/PHIs, exceptions, dynamic memory copies,
nonreturning calls, interrupted counters, exact input rounding, coordinate
validation and PID ownership. Both libDAI builds pass the existing 11 independent
enumeration/evidence controls. No inference source file changed.

After the full suite, one archive-path test was added. The final focused
observer/artifact subset passes 15/15, and a relocated offline replay again
audits all 734 pairs without rewriting any frozen evidence bytes. These are
supplemental artifact checks, not a second claim that the full suite ran at a
later documentation-only tip.

## Numerical outcomes belong beside the work counts

Original panel, epsilon 0.005:

| Arm | Questions returned | Within tolerance | Outside tolerance | No answer |
|---|---:|---:|---:|---:|
| PGM automatic, frozen Round28 |279/279|279 certified|0|0|
| PGM signed, frozen Round28 |279/279|279 certified|0|0|
| libDAI JTREE |199/279|199|0|80|
| libDAI BP |279/279|53|226|0|

For the full question on each original model, JTREE returns 20/28 and all 20 are
within tolerance. BP returns 28/28 but only 3/28 are within tolerance; 25 are
provably outside. Its worst certified lower bound on maximum error is
0.382352917437. This agrees with the qualitative conclusion of the earlier
unmetered 8-second comparator panel, which remains preserved separately.

`WITHIN` means the returned point is within the requested tolerance of every
possible truth allowed by PGM's independently checked reference intervals.
`OUTSIDE` means at least one coordinate is provably farther away.
`UNRESOLVED` would mean the reference is too wide to decide; none occurs here.
This empirical comparison gives libDAI no deterministic or PAC certificate.
BP convergence is not an accuracy guarantee.

Across all 367 tasks, JTREE returns 271, refuses 96 for memory, and has 268 `WITHIN`
and 3 `OUTSIDE` numerical verdicts. The three outside results are **exact-mode
requests with zero numerical tolerance**, not errors exceeding 0.005. BP returns
all 367, with 97 `WITHIN` and 270 `OUTSIDE`. All 96 refusals keep their complete spent
work. Red crosses in the plots mark inaccurate answers; brown crosses show
refusal. Work spent before refusal is never labelled work to complete inference.

## Query-size curves

Ratio of full-query work to singleton work, computed separately in each engine's
own instruction unit, among models completing both endpoints:

| Arm | Paired models | Median ratio | Range |
|---|---:|---:|---:|
| PGM signed | 28 | 3.5783× | 2.1737–7.3151× |
| PGM automatic | 28 | 2.7650× | 1.2675–4.3902× |
| libDAI JTREE | 20 | 1.0223× | 1.0024–1.0404× |
| libDAI BP | 28 | 1.0182× | 1.0048–1.0636× |

The libDAI inference-phase count itself is **exactly unchanged** between the
singleton and full endpoints on all 20 completed JTREE models and all 28 BP
models. Whole-request growth is 2.23% median for JTREE and 1.82% for BP, from
query parsing, answer extraction, publication and associated housekeeping.
The wrapper requests only the desired coordinates; it does not make the
underlying libDAI methods skip global message computation.

The PGM primary fixed-route curve grows 3.5783× median from singleton to full
question; its numerical VM component grows 2.2095× median. This is evidence that
smaller questions remove work within that route. It is not evidence that PGM
is 3.5783 times faster than another engine. The all endpoint varies by model;
the overview is categorical, and the per-model plots retain actual query sizes.

The automatic PGM curves are the already-frozen Round28 observations. Their
Python observer changed 49/279 route choices relative to unmetered production.
They are shown as context, with the fixed signed curve as the stable primary
reference. This round does not silently replace or remeasure those old curves.

## Structural and hidden-difficulty scaling

For finding-prefix models derived from Promedus_30, all roots remain present.
Whole-request counts for all requested variables are below. **PGM columns are
Python VM instructions; libDAI columns are LLVM IR instructions.** Compare growth
within a column, not the absolute cost of one column against another.

| Retained findings | PGM signed VM | PGM automatic VM | JTREE IR | BP IR | BP numerical verdict |
|---:|---:|---:|---:|---:|---|
| 1 | 6,433,823 | 5,737,616 | 7,429,072 | 1,783,404 | WITHIN |
| 4 | 11,245,126 | 9,681,259 | 31,290,734 | 8,855,897 | OUTSIDE |
| 8 | 36,101,636 | 13,125,732 | 67,558,316 | 38,415,370 | OUTSIDE |
| 12 | 394,788,175 | 13,806,615 | 74,476,202 | 38,268,223 | OUTSIDE |

The fixed signed route has the previously established subset-enumeration
growth. PGM's automatic route switches representation and flattens the
recorded Python curve on this controlled chain; its native contraction counts
remain separate in the data. JTREE's curve also flattens after the structural
elimination burden stops increasing. BP's smaller work total must be read with
its accuracy failures. None of these is a universal ordering of methods.

With graph and singleton question fixed, changing inhibition power 1→2→4 changes
BP's iteration count. This is a measurable response to numerical difficulty,
but does not ensure correct answers:

| Original model | BP iterations at powers 1/2/4 | Numerical verdicts |
|---|---|---|
| Promedus_20 | 43 / 33 / 33 | WITHIN / WITHIN / WITHIN |
| Promedus_27 | 82 / 57 / 49 | OUTSIDE / OUTSIDE / OUTSIDE |
| Promedus_32 | 19 / 26 / 27 | WITHIN / WITHIN / WITHIN |
| Promedus_37 | 23 / 22 / 23 | WITHIN / WITHIN / OUTSIDE |

PGM's fixed signed numerical VM counts remain unchanged in these coupling
contrasts, while exact rational operand widths can grow. That remains an open
adaptation opportunity, as documented in Round28. The work ledger retains
operand widths rather than pretending every rational multiplication costs the
same amount of machine work.

The accuracy/confidence curves use the same frozen JTREE/BP settings for every
requested contract. Their work stays flat because neither arm is retuned by
this harness. The plots show numerical error against the changing requested
epsilon. Neither a flat curve nor a small error on one task implements PGM's
confidence contract. Choosing the cheapest sufficient computation remains
future engine work.

## What an operation means here

The libDAI observer counts **executed optimized LLVM IR instructions**, scalar
floating operations by kind, opaque external-call boundaries, and dynamic
bulk-memory byte extents. It covers parsing, graph construction, initialization,
inference, recovery, publication, the existing logZ diagnostic, and cleanup.
Numerical inference uses binary64. Four static binary32 arithmetic sites in
standard-library hash bookkeeping also contribute to the pooled floating
operation count; the plots label it accordingly.

The PGM ledger counts Python VM instructions, exact rational arithmetic calls
and operand widths, C-call boundaries, and the existing native contraction
add/multiply counters. Python VM instructions and LLVM IR instructions are
different abstract-machine units. Neither is a retired hardware-instruction
total. Shared-library internals are opaque in both ledgers. Rational operations
and floating operations have different precision and bit costs. There is no
fitted conversion to one invented cross-engine work score.

The shared figures therefore use separate axes for absolute instruction
totals, explicitly labelled arithmetic, and dimensionless within-engine growth.
Complete per-phase/type counts and opaque boundaries are in the evidence;
`PROMEDAS_R29_CURVES.csv` supplies the compact plotted rows. A smaller operation
count on an inaccurate or refused attempt is not a successful inference result.

The compiler is Clang 21.1.5 on Linux, with -O2 optimization before observation,
floating contraction and vectorization disabled, followed by the same -O0
backend for both IR versions. The counter is not instrumented. This is a
measurement build; its elapsed time is not compared to the old -O3 production
binary as a performance claim. Both paired arms use a 60-second diagnostic BP
allowance, 62-second outer cap and 3 GiB process-tree limit. All finished without
censoring. Runtime timing noise is not a closeout gate.

Original decimal models are read directly. Derived rational-token inputs are
parsed exactly with GMP, then rounded to nearest binary64, ties to even, within
the counted parse phase. Numerical comparisons still use PGM intervals for the
original rational inputs, so observed error includes input rounding. All input,
query, compiler, binary and source identities are recorded.

## Evidence and source identities

| Item | Identity |
|---|---|
| Accepted main prerequisite | `46379545caa7bcb6cd6fbff7fbb8b220008ea538` |
| Prior frozen Round28 tip | `1cd14ff55e54b3137711bd7a76b85f8cf2858d39` |
| External measurement source | `64764274e7b5131070e95b1b5b96c83dac5f0dfa` |
| Qualification/auditor source | `204dbd6f5dbeb5db31c02357732fa7532c90b098` |
| Unchanged runtime src tree | `1c4ee1b3773b9d34d0613b48a45c186eecf117a0` |
| Counted libDAI binary SHA256 | `a4665a441d8be3ee449a267cd23d9ddc708e3a48fab8024405122cad9fe13642` |
| Plain libDAI binary SHA256 | `e833ae5ea6e2c851112ef72aaf40b7c4df24f66181d94c85631d1e35dbd2d446` |
| External frozen rows SHA256 | `d403e55382d03b77ff587c32e32f170c04a60b313bba0a37be69a56b89c93ad7` |

The preliminary protocol prose incorrectly named Clang 23; the actual frozen
BUILD.json has always recorded Clang 21.1.5 and its compiler hash. This was a
documentation correction, with no rebuilt binary or changed measurements.
The later source commits add auditing, figure labels and this report; the
qualified inference and observer implementations are unchanged.

The first relocated audit had a summary-variable shadowing bug: it printed
expected=7 (command argument count), although its original schedule checks
validated 734 rows. That diagnostic is retained as PORTABLE_AUDIT_initial.json
and is not the qualified replay receipt. After the repair, the final
PORTABLE_AUDIT.json records expected=734, rows=734, 734 parity matches and 734
complete ledgers. No solver measurement or numerical result changed.

Deliverables are the six-page `PROMEDAS_R29_PLOTS.pdf`, individual PNG/SVG/PDF
figures plus CSV/JSON in `PROMEDAS_R29_PLOTS.zip`, this report, a compact git
bundle, and `PROMEDAS_R29_EVIDENCE.tar.xz`. The evidence includes raw paired
outputs, counter files, ownership receipts, exact inputs, IR/build identities,
qualification logs and the prior reference results used for numerical checking.
The final bundle tip, hashes, prerequisite and import instructions are in the
separate identity file and Claude prompt. No branch was pushed or merged here.

## Done and remaining

**Closed:** the requested external operation baseline, complete counted panel,
independent accuracy assessment, observer parity, plots, and regression
qualification. The earlier easy-case preservation milestone stays closed.

**Still open:** improving these frozen curves through general, bounded
computation choices, and the broader smoothsort adaptation claim. This round
establishes the external comparison needed to judge that work. It does not
require equal wall-clock numbers, a theoretically optimal chooser, or reopening
the deferred dense-graph program.
