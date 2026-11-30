# PAC execution, round 8

The question is whether one profile-supported implementation change can reduce
PAC execution cost while preserving fixed-work arithmetic and delivered answers.
This is an implementation round. It introduces no proposal family, theorem,
model-specific dispatch, rate tuning, risk change, or scheduling change.

The normative machine-readable declaration is `PAC_EXECUTION8_PLAN.json`.
The fuller protocol is `documentation/performance/pac_execution8/PROTOCOL.md`.
Both are committed before profiling. A concrete profile/checkpoint inventory is
frozen before its measurements, and the selected transformation is recorded
before implementation. The clean candidate and executable evaluation matrix are
frozen again before any scored benchmark cell.

## Comparators and complete matrix

All cohorts use MAIN_AUTOMATIC (published b269598), PARENT_AUTOMATIC (8d236b4,
production-identical to held Round7 00e3c24), PGM_AUTOMATIC (new candidate),
LIBDAI_JT and LIBDAI_BP. Repeat seeds are 1 and 2, with arm order reversed.

| Cohort | Tasks/contracts | Cells | Nominal maximum contract seconds |
|---|---:|---:|---:|
| All marginal | 61 | 610 | 12,200 |
| Query contracts | 60 | 600 | 4,200 |
| Former held-out queries | 10 | 100 | 800 |
| Total | 131 | 1,310 | 17,200 |

The 61 full tasks and all 60 query contracts retain their existing bindings.
The ten former held-out queries retain their bytes, questions and 8-second
contracts, but are now exposed regression inputs. There is no unseen claim.

Full tasks keep 20 seconds outer, 19.5 seconds API, 3 GiB, epsilon 1/200 and delta
1e-6. Query profiles keep the frozen 8/8/8/2/8/8-second contracts, including the
loose epsilon and deterministic-only profiles. libDAI still pays for full MAR
computation and output before query projection; BP answers remain uncertified.

## Gates and interpretation

Profile sampling, response recovery, certificate accumulation/inversion,
allocations and array/memory traffic. Separate measured CPU/wall costs from
analytical byte-traffic estimates. Freeze fixed-work checkpoints and require
identical construction, samples, weights, responses, certificate state and
intervals against the parent. Select a change only if its component occupies at
least 15% of exclusive loop CPU in both frozen seed profiles of a case and has
an avoidable owning array allocation or full-array copy of at least 1 MiB per
full batch. Count copies/allocations, not views. This screen does not itself
establish a speedup. Exclude only timing, addresses and non-arithmetic
ownership details from identity. Do not use numerical tolerance to conceal an
arithmetic change. Instrumentation is absent from scored runs.

Preserve every same-repeat completion, requested coordinate and complete
original-variable distribution against BOTH main and the parent. Any loss is a
HOLD. Gains do not cancel losses. Same-source variability and labelled diagnostic
repeats can explain uncertainty; they cannot erase primary cells. The historical
Round7 HOLD remains unchanged.

A confirmed cost flag requires candidate/comparator wall >1.25 and additive
excess >0.1 seconds in both repeats on both-repeat mutual completions. Apply it
separately to main and parent; any confirmed flag holds integration. Publish
full coverage and exact-algorithm comparisons with JT, BP diagnostics, partial
answer changes, routes, physical work and end-to-end costs. Never assign a
latency speedup to a comparator that did not finish.

Qualification, fixed-work identity, complete valid matrices, preservation and
absence of confirmed overhead all must pass for integration eligibility.
Optimization mechanism and benefit are separate findings. There is no automatic
push or merge. If the profile supports no change, report that result honestly.

## Budget and evidence

The ceiling is 24,000 supervised seconds: evaluation 17,200; profile/fixed-work
3,000; qualification/setup 2,500; analysis/packaging/restore 1,000; contingency
300. Count all first failures and superseded runs exactly once; nested receipts
are linked, not double-counted. Reallocation is declared before affected work.

Run serially from clean committed roots with separate prebuilt native caches.
Check input, query, source, harness, runtime, native and receipt identities before
and after cells. Keep every raw output and first outcome. Package the source
bundle and complete evidence, then restore and replay from an empty location.
Earlier scored files, analyzers, verdicts and manifests remain untouched.
