# Promedas Round 28 — work baseline and scaling

**Recommendation: CLOSED at the declared observation boundary.** This round establishes the accepted engine's
operation baseline, expands the work ledger, proves a scoped query-sharing
statement, and runs scaling and regression checks. It does not change an
inference method or claim an inference speedup. The earlier easy-case preservation
milestone remains closed. The broader smoothsort milestone remains open.

## What the curves say

On 28 exposed Promedas inputs, nested questions range from one variable to all
196–1,035 available answer variables. Both states are requested. In the fixed
signed arm, all-variable questions use a median **3.58×** the whole-request
Python work of a singleton (range 2.17–7.32×). Median work per
answer variable falls to **0.0081×** the
singleton level. This is shared work within one request; there is no cache across
requests. It does not mean every added variable reduces the average: entering a
new recovery chain can produce a step.

Question size and evidence difficulty are different axes. Holding all roots in
place while retaining more finding chains preserves the signed method's
exponential subset term. The automatic engine can select a different route;
the fixed signed curve is not a lower bound for inference or an unavoidable
cost of the whole library.

| Retained findings | One-root question: Python VM instructions | All-variable question: Python VM instructions |
|---:|---:|---:|
| 1 | 3,305,328 | 6,433,823 |
| 4 | 4,599,785 | 11,245,126 |
| 8 | 13,332,805 | 36,101,636 |
| 12 | 143,459,239 | 394,788,175 |

The numerical ledger found an omitted bulk cost in the old recovery counters:
copying root-factor arrays. Actual copies match **R × c × 2^(m−1)** in all
**279/279** forced signed observations. On Promedus_30, that is 274,432 copied
references for the singleton and 2,195,456 for the full question. The old runtime
`work_touches` forecast is unchanged; this round measures the omission rather
than claiming to repair the planner. A large count of cheap C-level copies alone
does not establish that they dominate elapsed cost.

## What is counted

The ledger is a **vector of declared work units**, not one fabricated scalar:

- Executed CPython 3.12 VM instructions, broken down by opcode and code subsystem,
  across the controller, owned supervisor, and worker.
- Exact rational constructor/arithmetic/comparison calls, numeric operand/result
  widths and width histograms; common-denominator/accumulator widths supplement
  the rational observations.
- C-call boundaries and observed argument sizes, including container copy volume.
- Native contraction additions, multiplications, rows and allocation counters.
- Process starts, terminal receipts, ownership/cleanup, memory receipts and the
  original requested and achieved guarantees.

Native arithmetic is never added to Python instructions as if they were equal.
Big-integer/library interiors remain opaque below this abstraction; width
statistics are not measured bit operations. Interpreter bootstrap before the
observer is a process-start unit. The observer and external benchmark supervisor
are excluded. Forced-route totals include the existing forcing wrapper; automatic
totals use the normal CLI. The startup bucket includes entry scaffolding, including
forced-wrapper argument parsing, rather than only fixed imports. Subsystem
attribution is exclusive code ownership, not a chronological phase timer.

Every owned Python PID needs a start and terminal receipt. The expected controller,
supervisor and worker PIDs come independently from ownership receipts; a worker's
published PID is also cross-checked. A killed or missing terminal trace cannot
be a total-work success. Instruction and width-histogram sums are checked.
Polling is included, so whole-request counts can vary with execution duration.
Numerical schedule counts and amortized bounds are the stronger algorithmic
comparisons; identical wall times or identical total polling counts are not gates.

## Scoped amortized result

For a fixed admitted representation and evidence, let m be the positive findings,
R the roots, r the queried roots, g the queried accumulator variables, c their
distinct chains, and L the sum of required chain-prefix lengths. The executed
recovery visit vector has the declared aggregate

`V(Q) = r·2^m + (L + g + c + R·c)·2^(m−1) + g`.

Its components are reported separately because their physical costs differ.
Each question requires a union of fixed work sets. Consequently V is monotone
and submodular: adding a target to a larger existing question cannot increase
its marginal *scheduled visit* cost. Joint questions pay shared evidence and
prefix work once. The proof and assumptions are in `WORK_MODEL.md`; independent
tests enumerate all 64 questions on a small model and check the identities and
submodularity. This is not a theorem about total VM work, arbitrary-precision
runtime, cross-request reuse, route optimality or selector regret.

## Hidden difficulty and guarantees

The same graph and query were tested with inhibition powers 1, 2 and 4. Four
models were selected by source hash from the frozen subset with at most eight
findings. Increasing numeric difficulty can enlarge integers even when the
control-flow work is similar:

| Model | Numerical Python instructions, power 1 → 4 | Common-denominator bits, power 1 → 4 |
|---|---:|---:|
| Promedus_20 | 3,599,000 → 3,599,000 | 3,799 → 5,663 |
| Promedus_27 | 1,992,295 → 1,992,295 | 2,809 → 3,886 |
| Promedus_32 | 416,842 → 416,842 | 3,995 → 5,798 |
| Promedus_37 | 2,429,989 → 2,429,989 | 9,471 → 13,203 |

The 3×3 accuracy/confidence grid uses epsilon 1/20, 1/200, 1/2000 and delta
10^-3, 10^-6, 10^-9; each model also gets an exact-mode query. For the fixed
signed arm, the numerical instruction ranges below cover the nine approximate
contracts. Exact mass computation can satisfy all of them using essentially
the same schedule. This is a baseline observation, **not demonstrated PAC
adaptation to looser demand**.

| Model | Numerical VM range across the nine contracts | Exact-mode query |
|---|---:|---|
| Promedus_20 | 3,599,000–3,599,000 | Complete |
| Promedus_27 | 1,992,295–1,992,295 | Complete |
| Promedus_32 | 416,842–416,842 | Complete |
| Promedus_37 | 2,429,989–2,429,989 | Complete |

All controlled finding-prefix and coupling variants are explicitly labelled
derived models. They are not evidence reversals on an unavailable full network,
new external holdouts, or a demonstration on arbitrary dense graphs.

## Qualification and comparisons

Scaling uses a uniform 60-second request / 62-second outer allowance and 3 GiB.
Optional planner cutoffs are unchanged. Production preservation is a separate
unmetered, alternating-order 7.5-second request / 8-second outer experiment.

| Campaign | Scheduled | Complete inference | Complete process ledgers |
|---|---:|---:|---:|
| baseline-unmetered | 279 | 279 | Unmetered |
| baseline-work | 558 | 558 | 558 |
| candidate-unmetered | 279 | 279 | Unmetered |
| candidate-work | 168 | 168 | 168 |
| derived-unmetered | 176 | 176 | Unmetered |
| derived-work | 176 | 176 | 176 |
| native-work | 84 | 54 | 84 |

native-work: 30 incomplete inference attempts (30 FORECAST).
Forcing structural execution produced 30 forecast refusals, all with complete
spent-work ledgers. The automatic engine answered those questions through its
available routes; these are counterfactual route limitations, not answer losses.
Incomplete accounting cells by campaign: `{}`.
Raw spent-work traces and all scheduled outcomes are retained; unfinished points
are gaps/crosses, never zero-cost completions.

Accepted main and candidate preserve the same answer coordinates and compatible
certified intervals on their unmetered comparison. In production pairs, main
completed **168/168**, candidate **168/168**;
there were **0 answer/completion losses** and
**0 interval conflicts**. Across 84 independent forced
signed confirmations, all plan fingerprints agree. The numerical VM ratio has
median 1.000000, range 1.000000–1.000000; variation in
controller/polling work is retained rather than treated as a new regression.

Full qualification: **4,152 tests plus 47 subtests passed**, **90/90 historical
controls passed**, the separate specialist rerun passed **62/62**, parity was
**IDENTICAL**, and clean installed-wheel relocation **PASS**. The specialist
rerun overlaps the full suite and is not an additional 62 unique tests. The
17 new controls exercise counted loops, exceptions/generators, rational widths,
copy volume, recovery identities, source/contract checks, ownership and killed
worker handling. Their valid fixtures are checked before negative mutations.

libDAI was independently qualified before the comparison. At 8 seconds / 3 GiB,
JTREE returned **20/28** full outputs; BP returned
**28/28**. BP was demonstrably more than epsilon=0.005 away
from a certified interval on **25** models (worst proven
error lower bound 0.382353). These are output/error
comparisons, not equivalent certificate contracts or an operation-count ranking:
libDAI's internal operations were not instrumented by the Python observer.

## Measurement qualifications and excluded pilots

The observer changed **49/279** automatic choices relative to the correctly
configured unmetered reference. The qualified original unmetered routes were
215 signed / 64 structural; counted routes were 264 signed / 15 structural.
This is why the figures include both automatic observations and controlled
fixed-route curves. Source equality does not make a time-sensitive automatic
decision invariant to instrumentation.
One additional signed-plan fingerprint differs because one path enumerates a
full question in canonical variable order and the other retains the explicit
nested-query order. Reconstructing both orders reproduced the two fingerprints;
source identity, recovery counts and answer sets agree. It is not labelled an
identical plan in the comparison ledger.

The original exploratory 30-second panel completed 279 tasks but had 62
structural compiler-path refusals before signed fallback. It was initially
misread by inspecting final backends. It and its original plot are preserved
as **excluded setup diagnostics**, not qualified automatic evidence. The
corrected 279-cell reference has no failed attempts. An earlier slow-observer
pilot stopped after 134 recorded cells when observation exhausted an optional
recognition allowance; its interrupted cell is also preserved. These amendments
are recorded in `MEASUREMENT_AMENDMENT.md`. No inference deadline was falsified
or removed to make the counter run pass.
An environment replacement interrupted the first final-test rerun near its end.
That log is retained without a pass claim; the fresh completed rerun and its
terminal receipt are identified by `FINAL_VALIDATION.json`.

## Identity, deliverables and next decision

Accepted main: `46379545caa7bcb6cd6fbff7fbb8b220008ea538`.
Qualified implementation commit: `d1dbf73491c692385c8a0faf70700dacc58e1c94`.
Final full-suite validation commit: `9f34aff4eb0c66f4dd250a79acd9f1fad3f5733e`.
Final runtime tree: `1c4ee1b3773b9d34d0613b48a45c186eecf117a0` — identical to accepted main.
Final tests tree: `52a9d9bd50c23d199756ee0894a70c00966647f8` — identical to the final full-suite validation tree.
Later commits add reporting/analysis only. No runtime algorithm, switchboard,
certificate or public API changed. No branch was pushed or merged by this run.

`automatic_scope` is the observed automatic baseline; `scope_work` isolates
query growth on the fixed signed route; `evidence_scaling` separates increasing
finding burden; `coupling_contracts` exposes numeric width and contract demand;
`native_comparison` keeps unlike units separate; `all_models` preserves every
original case. PNG, SVG, PDF and source CSV/JSON are supplied. The evidence archive
contains frozen inputs, inventories, raw receipts, tests, excluded pilots and
reproduction scripts. The small incremental bundle requires accepted main and
contains code, compact results, this report and evidence hashes.

**What is closed:** a qualified, reproducible baseline and complete accounting
at the declared process/VM boundary, with measured native work kept separate.
**What remains:** improving the curve, operation-based route selection and
bounded exploration, approximate adaptation, and transfer to harder unseen
Promedas cases. A universal machine/bit-operation trace is not claimed.

The next round should choose one general, costed improvement against these frozen
curves, state its work bound before measurement, and retain both original and new
curves. Query-dependent repeated materialization is now visible, but eliminating
cheap bulk copies could increase Python bookkeeping; it is a hypothesis to price,
not an automatic optimization. Success should be saved certified work with a
justified overhead bound and preserved answers, not winning every noisy time pair
or selecting the theoretical optimum on every request.
