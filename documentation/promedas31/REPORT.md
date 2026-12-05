# Promedas Round31 — a bounded choice closes the real-case gap

**Verdict: the research implementation is qualified. It certifies all 28 real
Promedas models at both requested scopes, up from 10/28 in Round30. Across the
entire unchanged schedule, completion rises from 38/80 to 76/80, with no losses.
The broader quadratic-scaling milestone remains open: four questions on two
strong-coupling controls still refuse, and public-engine integration is pending.**

The accepted public runtime remains byte-for-byte unchanged. This round improves
the bounded research candidate; accepted main already certified all 28 original
models. The advance is a common, explicitly priced choice between complementary
representations, while retaining the six growing controls that main could not
all complete under the frozen benchmark resources.

## What changed and why it is general

The previous candidate retained explanations with at most two active causes.
Its 18 original-model failures were diagnosed as a loose remainder bound or
substantial probability in explanations outside that retained region. Increasing
the cutoff for named failures would not solve the architectural issue.

The second representation instead sums over subsets of positive findings,
integrating **every root assignment**, including explanations with many active
causes. This is established signed-evidence/Quickscore mathematics already
present in pgm, not a newly discovered inference identity. The implementation
uses explicit outward MPFR intervals at the existing source-size precision and
streams the expansion in O(MR) workspace rather than retaining all subset
vectors. It recovers original root and internal accumulator questions through
the same shared query plan. Numerically unresolved cancellation refuses; it
never turns a tiny unresolved positive normalizer into a false certificate.

The flow is now: recognize and compile the question; price complete actions;
execute that recorded path. Prices depend on root/finding counts, incidences,
requested roots and prefix recovery, with memory checks. No model name,
benchmark answer, fitted timing constant or reference value enters the planner.
It sorts affordable routes by complete endpoint-operation bounds and reserves
any fallback before launching the first route. The executor cannot add a new
route, change its question or choose a recovery schedule independently.

Both methods are deterministic. Failed attempts are charged; no confidence
budget is spent. Checked answers survive a later refusal and the first published
coordinate stands. Atomic progress records precede each action. The recursive
finding workspace is released before a fallback; its lifetime does not depend
on garbage collection.

## Frozen acceptance results

All 80 original tasks, source/evidence hashes, epsilon .005, references and
query coordinates were reused. Every automatic task ran plain and counted in
alternating order, under 120 seconds internal / 122 seconds owned outer time,
2 GiB planned workspace and a sampled 3 GiB process-tree cap. Timings are
receipts, not the success metric or a controlled new latency comparison.

| Panel | Questions | Round30 certified | Round31 certified | Lost |
|---|---:|---:|---:|---:|
| Real models, singleton | 28 | 10 | 28 | 0 |
| Real models, all variables | 28 | 10 | 28 | 0 |
| Growing controls, singleton | 6 | 6 | 6 | 0 |
| Growing controls, all variables | 6 | 6 | 6 | 0 |
| Hidden difficulty, singleton | 6 | 3 | 4 | 0 |
| Hidden difficulty, all variables | 6 | 3 | 4 | 0 |
| **Total** | **80** | **38** | **76** | **0** |

All 80 pairs have identical answers, route decisions and arithmetic ledgers.
All 80 counted ledgers are complete, and all owned processes close cleanly.
Published intervals agree with the independent references; every published
point is within the requested tolerance of those references. All actual and
reserved numerical paths satisfy the unchanged quadratic envelope.

## The work bound and what it does not establish

Use exactly the prior encoded-size parameter: **s = source table entries +
scope references + requested coordinates + 1**. The entire numerical path,
including failed first attempts, is bounded by **4096 + 256s + 256s²** directed
endpoint operations. Precision remains 256 + 2·bit_length(S+2n+1) bits, with
the existing logarithmic input-width restriction. This round changes neither
the budget nor the accuracy to obtain its completions.

`THEORY.md` gives complete prices and a loop-count derivation for both routes.
If two routes are reserved with prices P1 ≤ P2, then a failed first followed by
a successful second spends at most P1+P2 ≤ 2P2. This bounds exploration against
the declared complete-work price. It is **not** a constant regret theorem
against the cheapest actual execution. If two individually affordable prices
do not jointly fit, only the reserved path is executable.

This is a bound on the numerical schedule of an attempt. By itself, remaining
below the dotted line is not a breakthrough: a solver that always refuses would
also stay below it. The substantive evidence is increased certified completion
under that same bound. Strict quadratic bit complexity, an end-to-end public
engine theorem and coverage of every model in the family are still unproved.
The finite growth chart is empirical evidence, not an asymptotic proof.

## Easy-case overhead, including planning and publication

On all six base growth controls, the chosen rare-cause arithmetic is exactly
unchanged. Whole-process Python work increases because the new wrapper validates
a complete plan, records checkpoints and merges checked publications. This is
real charged overhead, not measurement noise and not a free planner.

| Causes = findings | Encoded size s | Endpoints, both rounds | Round30 VM | Round31 VM | VM increase |
|---:|---:|---:|---:|---:|---:|
| 8 | 817 | 19,350 | 2,270,427 | 2,764,824 | 21.78% |
| 16 | 3,297 | 135,966 | 8,961,497 | 10,722,636 | 19.65% |
| 24 | 7,441 | 438,950 | 24,807,861 | 28,668,649 | 15.56% |
| 32 | 13,249 | 1,017,390 | 53,662,481 | 60,465,801 | 12.68% |
| 48 | 29,857 | 3,356,990 | 165,778,147 | 180,951,020 | 9.15% |
| 64 | 53,121 | 7,867,470 | 376,184,887 | 403,103,456 | 7.16% |

The extra wrapper performs a fixed number of source/query passes and
serializations; it has two candidate methods, not an unbounded search ladder.
Its container work is O(S+q+R log R) under the stated unit-cost model. In these
six observations, added VM work per encoded unit declines from 605 to 507;
that is a measured description, not a fitted theorem. The relative overhead
falls from 21.78% to 7.16% as the numerical work grows. The normalized chart
therefore retains the growth shape, while this table exposes the absolute cost.

Across all 38 previously certified tasks, all remain certified. Median VM ratio
is 1.0022×; the largest is
1.2178×. On every original model, the singleton
question performs less whole-process VM work than the full question; the ratios
range from 0.275× to 0.481×, with unchanged global positive-mass obligations.

Original-model arithmetic spent in aggregate falls from 57,265,854 to
30,667,090 endpoints. This is not a same-coverage speedup claim: 18 of the old
full-question attempts refused. P30 is the clearest counterexample to a blanket
improvement claim: the old refusal spent 332,064 endpoints; completing it now
costs 13,428,638, including that failed first attempt. Its counted Python work
is about 46× the old refusal. The report retains that cost explicitly.

## Forced arms and decisions

All 80 forced-finding requests were run: **64 completed, 1 hit its deadline,
15 were refused by the price check before numerical execution**. The timed-out
24-cause singleton spent 191,531,520 endpoints before a clean 120-second refusal;
it is not counted as a cheap completed alternative. The automatic plan chose
the much cheaper rare route and completed that task. At 16 causes/full scope,
the forced finding route completed with 147,199,554 endpoints versus the rare
route's 135,966. Pricing avoided that expensive expansion.

The unchanged Round30 rare-arm records supply the other forced comparison.
For every route actually executed automatically, arithmetic and outcomes agree
with its forced record. The recorded first publication is also independently
replayed across fallbacks.

There are **65 cost-decided questions and 15 with one route after a work veto**;
no priced experiment and no default-order decision. Reserved paths are findings
then rare in 53 questions, rare then findings in 12, and rare alone in 15.
Execution actually uses findings alone 53 times, rare alone 23 times, and both
in four questions. All four extra attempts were funded in advance.

Among 76 certified questions, 72 use exactly the endpoint work of the cheapest
certifying admitted forced arm. The median chooser/best ratio is 1.0000× and
the maximum is **1.5719×**. The four overhead cases are:

| Question | Chooser / best certifying forced arm |
|---|---:|
| P30 singleton | 1.0643× |
| P30 full | 1.0254× |
| 8-cause 16× coupling, singleton | 1.5719× |
| 8-cause 16× coupling, full | 1.1220× |

These are measured endpoint ratios. The worst case spends 11,300 endpoints on
the unsuccessful rare route and 19,760 on the successful finding route, for
31,060 total. We claim neither optimal choice nor a general 1.5719 bound.

## External comparison: frozen main and libDAI

The plots retain the same qualified external operation records, rather than
moving the baseline. Their raw source/reference/ownership audits were replayed
this round. Python VM, directed MPFR endpoints, native additions/multiplications
and LLVM IR are distinct units. Cross-language ratios of their absolute counts
are not speedups. Growth series normalize within each engine and unit.

| Full-question panel | Round31 certified | Accepted main certified | libDAI JTREE returned / within tolerance | libDAI BP returned / within tolerance |
|---|---:|---:|---:|---:|
| Original real models | 28/28 | 28/28 | 20/28; 20 within | 28/28; 3 within |
| Base growing controls | 6/6 | 2/6 | 2/6; 2 within | 6/6; 6 within |
| Hidden-difficulty controls | 4/6 | 2/6 | 2/6; 2 within | 6/6; 4 within |

JTREE is an exact inference algorithm, but these libDAI floating-point outputs
are not independently outward-certified intervals. BP's observed numerical
accuracy is not a guarantee. On the 24 synthetic questions across both scopes,
JTREE completes 8/24, with 16 complete counters and 8 censored counters; BP
completes 24/24, of which 20 are within tolerance and 4 outside. Two inherited
JTREE plain/count parity mismatches are refusal/censoring differences, not new
candidate parity failures. All statuses remain visible in the CSV and archive.

Accepted main still has advantages on particular inputs, including P30; this
research route is not a universally cheaper substitute. Its public integration
needs its own cost and fallback qualification.

## Remaining frontier — exactly why the milestone stays open

Only these two models, at both singleton and full scope, remain uncertified:

* **32 causes/findings at 16× ordinary-cause prior.** The unchanged rare-cause
  enclosure has width about 0.04449, exceeding the 0.01 width needed for a
  midpoint error of .005. The full finding price is 36,859,409,798,654 endpoints,
  against a 44,940,612,096 envelope. It is correctly refused before expansion.
* **64 causes/findings at 16× prior.** The rare enclosure is about 0.04801.
  The finding expansion is rejected by its exponent/bit-length work check
  before constructing exponential metadata. It cannot be a funded fallback.

The same graph, query and source encoding complete at the lower prior
multipliers. At 8 causes, the 16× case now completes via the pre-reserved
finding fallback. This is a concrete response to hidden difficulty. At 32 and
64, the two existing representations do not span the needed regime. It is not
a proved theoretical impossibility and not a newly introduced correctness bug.

The next algorithmic step should be **bounded conditional decomposition or
aggregation** that represents many active causes without enumerating every
finding subset. It must be selected from model/query properties, priced as a
complete path, and include every omitted branch in a checked certificate.
Keep the two failing controls and all 76 completions fixed while testing it;
then add larger and held-out cases. Raising a cutoff for these two model names,
changing epsilon or hiding the refusals would not meet the goal.

Separately, the production planner has not adopted this research route.
Full-engine integration and an explicit completion-regime theorem remain
obligations before declaring the broader smoothsort milestone complete.

## Regression qualification and identities

Full qualification is **PASS**: **4,377 tests plus 47 subtests**, all **90/90
historical controls**, the **62-test specialist rerun**, identical parity,
DGP10 checks/oracle, wheel build and clean wheel relocation. No tests are
waived or blocked. The 98 new tests include independent original-variable
enumeration, three-to-six mandatory active causes, repeated/observed/fixed
roots, hard zeros, cancellation, ambient rounding, query reduction, self-hashed
plan tampering, complete fallback reservation and interruption/partial-answer
preservation. Specialist tests overlap the full suite and are not added again
to its total.

Qualification ran at `03bc551410e39b39ac760e3621039c7b10a897c6`; automatic runs
at `cad8ac8`; forced runs at `7d20219`. Numerical code and tests are identical
at those commits and delivery. The accepted main prerequisite is
`46379545caa7bcb6cd6fbff7fbb8b220008ea538`. The unchanged `src/` tree is
`1c4ee1b3773b9d34d0613b48a45c186eecf117a0`. No remote branch or main was moved.

The delivery includes five plots (PNG/SVG/PDF), 304 raw curve rows, 80
forced-choice rows, both numerical kernels and plan, tests, mathematical note,
portable replay commands, an evidence archive and a main-relative git bundle.
The earlier development probe is retained separately and excluded from these
final counts.

## Original full-question ledger

Every Round31 row below is certified. “Round30” denotes whether the former
rare-only attempt certified; its refusal cost is never treated as a successful
baseline.

| Model | Round30 certified? | Executed path | Round31 endpoints | Chooser / best certifying arm |
|---|---|---|---:|---:|
| Promedus_11 | no | findings | 1,219,346 | 1.0000× |
| Promedus_12 | yes | findings | 55,088 | 1.0000× |
| Promedus_13 | no | findings | 170,022 | 1.0000× |
| Promedus_14 | no | findings | 1,066,460 | 1.0000× |
| Promedus_15 | yes | findings | 39,672 | 1.0000× |
| Promedus_16 | no | findings | 261,452 | 1.0000× |
| Promedus_17 | no | findings | 5,029,030 | 1.0000× |
| Promedus_18 | yes | rare | 748,862 | 1.0000× |
| Promedus_19 | no | findings | 842,860 | 1.0000× |
| Promedus_20 | no | findings | 375,394 | 1.0000× |
| Promedus_21 | no | findings | 48,908 | 1.0000× |
| Promedus_22 | yes | findings | 41,968 | 1.0000× |
| Promedus_23 | no | findings | 3,686,006 | 1.0000× |
| Promedus_24 | no | findings | 38,562 | 1.0000× |
| Promedus_25 | no | findings | 1,386,928 | 1.0000× |
| Promedus_26 | no | findings | 225,826 | 1.0000× |
| Promedus_27 | no | findings | 145,404 | 1.0000× |
| Promedus_28 | no | findings | 632,534 | 1.0000× |
| Promedus_29 | no | findings | 608,778 | 1.0000× |
| Promedus_30 | no | rare → findings | 13,428,638 | 1.0254× |
| Promedus_31 | yes | findings | 28,660 | 1.0000× |
| Promedus_32 | yes | findings | 31,918 | 1.0000× |
| Promedus_33 | yes | findings | 23,728 | 1.0000× |
| Promedus_34 | yes | findings | 42,880 | 1.0000× |
| Promedus_35 | yes | findings | 28,714 | 1.0000× |
| Promedus_36 | yes | findings | 28,714 | 1.0000× |
| Promedus_37 | no | findings | 198,162 | 1.0000× |
| Promedus_38 | no | findings | 232,576 | 1.0000× |
