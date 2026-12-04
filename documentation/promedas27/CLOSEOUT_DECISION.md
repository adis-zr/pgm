# Closeout decision: scoped Promedas easy-case preservation milestone

Date: 2026-12-04. Status: **CLOSED_SCOPED_PROMEDAS_EASY_CASE_PRESERVATION**.
Machine-readable record: [CLOSEOUT_DECISION.json](CLOSEOUT_DECISION.json).

This document records a subsequent acceptance decision by the program owner. It
closes the scoped Promedas easy-case preservation milestone, accepts the round-27
implementation as the next engineering baseline, and authorizes the fast-forward
of `main` to the published review history. It supersedes the earlier disposition
in [MILESTONE.json](MILESTONE.json) (`status: OPEN`,
`merge_recommendation: NOT_READY_UNDER_AGREED_PERFORMANCE_GATE`) and the
"Qualification and disposition" section of [REPORT.md](REPORT.md), which
recommended keeping the milestone open solely because individual timing findings
remained unexplained. Those records, and the HOLD/OPEN statements of rounds 23
through 26, describe earlier decisions. They are retained unchanged as history.

## What is accepted

The accepted baseline is the implementation qualified and benchmarked at commit
`28913e2f5b5f6c79d6ae365712463d17265af2bf`, carried unchanged by the published
review tip `5ae48e2645b7b528402eef848b2d4e0499bbc568` on
`research/query-adaptive-86149e1`. The closeout commit that follows that tip adds
only this decision (two files) and the README status; the annotated tag
`baseline-promedas-r27` identifies it.

| Identity | Value |
|---|---|
| Original `main` before this closeout | `8effacbba4db06de5fc7314fec25067b2b32d274` |
| Published review tip | `5ae48e2645b7b528402eef848b2d4e0499bbc568` |
| Qualified and benchmarked commit | `28913e2f5b5f6c79d6ae365712463d17265af2bf` |
| `src` tree at the qualified commit and the review tip | `1c4ee1b3773b9d34d0613b48a45c186eecf117a0` |
| `tests` tree at the qualified commit and the review tip | `aca5322e71b20b4140c673a6af58c5c8805afd47` |
| Public automatic policy version | `complete-plans-24` |
| Package version | 0.3.9 |

The review tip has 171 commits beyond the original `main`. The `src` and `tests`
trees of the qualified commit and the review tip were verified to be identical
before this decision was recorded; all commits after the qualified commit are
documentation and evidence records.

## Acceptance criterion and rationale

The criterion for this baseline is justified and controlled algorithmic work,
preserved answers and guarantees, and empirical performance evidence. It does not
require identical elapsed times, nor a retrospective explanation of every isolated
timing excursion. Under that criterion the round-27 implementation is accepted:

- The algorithmic changes since the original `main` are recorded with their work
  arguments ([WORK_ARGUMENT.md](WORK_ARGUMENT.md) and the corresponding documents
  of rounds 23 through 26). No model-name branch, per-case threshold, cached
  answer, confidence change or tuned routing constant was added to production.
- Every reference answer and guarantee is preserved in the frozen comparison
  (below). No completion, answer-set, coordinate or certificate loss was found
  against the original `main` or the preceding review.
- The functional qualification is complete and passed, and the end-to-end
  evidence is recorded with hashes, manifests and audits.

This is a subsequent acceptance decision. It is **not** a new benchmark result and
**not** a retroactive pass under the original per-pair timing rule
(more than 1.25x and more than 0.1 s slower). The measured slow pairs, initial
failures, original reports, manifests, hashes and qualification records are
retained unchanged.

## Qualification (recorded; Linux)

[QUALIFICATION.json](QUALIFICATION.json), at commit `28913e2…`, platform
Linux-6.18.64-x86_64 with Python 3.12.16: overall **PASS**. 4,135 tests plus 47
subtests passed; all 90 historical controls passed (PORTABLE, none blocked or
waived); 62 specialist checks passed; numerical parity against the original `main`
is IDENTICAL; DGP10 checks 12/12 and oracle PASS; wheel build and clean
installed-wheel relocation PASS. This is the documented Linux qualification; it is
not a new qualification on another host.

## Evidence (recorded; frozen comparison)

[BENCHMARK.json](BENCHMARK.json), 936 calls on the 28 previously exposed Promedas
models and 96 tasks, two alternating-order repetitions of `main`, the round-26
review and the candidate, plus one forced-route and libDAI repetition:

| Arm | Completed | Certified coordinates | Sum of task wall seconds |
|---|---:|---:|---:|
| MAIN (`8effacb` with its observational CPU-receipt patch) | 174/192 | 59,722 | 186.212 |
| REVIEW (round 26) | 192/192 | 61,388 | 72.953 |
| CANDIDATE (round 27) | 192/192 | 61,388 | 73.072 |

- Candidate: 192/192 completions and 61,388 certified coordinates.
- No completion or answer-set losses against `main` or review; 0 coordinate losses.
- Candidate aggregate wall time 73.071649 s versus review 72.952671 s,
  approximately +0.16%.
- Guarantees: 184 DETERMINISTIC and 8 EXACT. The audit rehashed 5,760 raw
  artifacts, verified 149 consumed signed schedules and 43 native orders, and
  found no interval inconsistencies.

These are previously exposed inputs. They are not blind scaling evidence.

## Retained limitations (open observations, not fixed defects)

- Four forced-route timing findings against the cheapest completing forced route:
  Promedus_14 single tight (1.426x, +120.2 ms), Promedus_33 single exact
  (1.417x, +101.3 ms), Promedus_25 all (1.433x, +427.4 ms) and Promedus_11 all
  (1.278x, +157.1 ms), all repetition 1.
- Promedus_25 all, repetition 1, is also slower than `main` (1.374x, +385.2 ms)
  and than review (1.292x, +319.8 ms). Its second repetition completed in
  1,055.71 ms with the same recorded work; neither repetition replaces the other.
- The round-26 Promedus_36 eight inspection event (125.46 ms versus 29.77 ms;
  [../promedas26/REPORT.md](../promedas26/REPORT.md)) remains causally
  unexplained. It did not recur in 96 diagnostic pairs
  ([DIAGNOSTICS.json](DIAGNOSTICS.json)); nonrecurrence does not identify its
  cause, and its missing counters cannot be recovered by later runs.

These observations are retained as recorded in [RESOURCE_AUDIT.json](RESOURCE_AUDIT.json)
and [MILESTONE.json](MILESTONE.json). This decision does not claim that they
were repaired, that they are host noise, or that they are harmless in every
environment.

## What the controlled arithmetic audit does and does not show

[FOLLOWUP_AUDIT.json](FOLLOWUP_AUDIT.json) replayed the original worker
instruction packets on the four flagged cases (80 ordinary worker calls and 16
corrected arithmetic-digest calls; all answers matched). Each case produced an
identical, nonempty ordered Fraction operand stream across its observed replays.
This supports matching observed Fraction operand streams for the same planned
work. It does not establish identical machine execution, allocation or
interpreter behavior, and it does not explain every elapsed-time difference. The
first digest implementation was invalid and is retained as
[DIGEST_FAILURE.json](DIGEST_FAILURE.json).

## Exploration cap

The optional alternative search remains capped at one quarter of the forecast
avoidable retained-route work. With an exact forecast the conditional argument is
C + 1.25A plus polling overrun. The cap is relative to a cost forecast. It is not
a universal wall-time bound, not a best-in-hindsight guarantee, and not a general
amortized-regret theorem.

## libDAI comparison (retained)

The libDAI comparison in [REPORT.md](REPORT.md) and the `libdai` section of
[BENCHMARK.json](BENCHMARK.json) is retained with its distinctions: junction tree
completed 72/84 ordinary tasks with checked outputs within epsilon and a median
PGM/JT end-to-end ratio of 7.158 on common completions, so JT remains faster
where it completes; belief propagation returned 84/84 but was demonstrably
outside epsilon = 0.005 on at least one coordinate in 62/84 tasks (worst
certified lower bound 0.382352917). Returned or converged BP points do not
satisfy PGM's certified accuracy contract, and JT's floating-point exact algorithm
does not provide PGM's rigorous enclosure certificate. Comparator identity and
qualification: [../../benchmarks/external/provenance/LIBDAI_QUALIFICATION.json](../../benchmarks/external/provenance/LIBDAI_QUALIFICATION.json)
and the `libdai` block of [QUALIFICATION.json](QUALIFICATION.json).

## Evidence archive identity

[EVIDENCE.json](EVIDENCE.json): `PGM_PROMEDAS27_EVIDENCE.zip`, 86,320,434 bytes,
SHA-256 `0388cfbb07cb52892c63c9e19e6fdf207f57a4bd14551b98338b0a07f64d1807`,
11,650 verified members, qualification and campaign commit `28913e2…`, parent
review `e69368d…`. The archive is not stored in this repository and was neither
rebuilt nor modified for this decision.

## Next objective

Demonstrate smoothsort-style adaptation within Promedas through general
properties, explicit work accounting and preserved guarantees, without model-name
special cases. The research branch for this objective is
`research/promedas-smoothsort`, created at the closeout commit with no research
changes. No claim is made that this objective is already achieved. The broader
smoothsort claim, unseen-model scaling, exact-to-certified-approximate adaptation,
dense graphs and learning remain research; their resolution was not a requirement
for this baseline.

## Requirements for future round reports

Each future round report must state:

1. what closed;
2. what remains;
3. what changed since the preceding round;
4. the next decisive test and its stopping rule;
5. the close/open recommendation with its exact reason.
