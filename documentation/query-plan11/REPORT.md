# Shared query computation plan — round 11

**Decision: retain as a review implementation; do not promote to main.** The shared plan is executable and its fixed-work mechanism passes. The external run is valid, but partial coverage regresses, including a large repeated retained-answer loss. This is architectural progress, not a demonstrated end-to-end improvement.

## What changed

Package 0.3.4, unchanged structural-portfolio-8 policy. A guarded immutable bucket program is consumed by deterministic block numerator recovery and PAC conditional-response recovery. It retains every forward message and root factor, closes requested reverse contexts through their consumers, and records cardinality-sensitive physical work. PAC batches reuse the compiled structure. Optional construction refusal retains the legacy path. No model-name dispatch, fitted rates, sampling law, error envelope, or risk allocation changed.

The fixed-tape theorem preserves requested numerators and proves monotone selected reverse work as query variables are removed. It is not a runtime, minimum-width, minimum-cost, or dense-inference theorem. The native forecast shares the closure primitive, while its executor and other backends retain their existing plans. Demand remains variable-level, with full state recovery within each requested variable. Block time conversion remains explicitly unknown; no invented runtime price drives scheduling.

## Qualification and mechanism

- Qualified and scored source: `af2405fc875a73d570694e266044f40db5f391ac`; published prerequisite: `8effacbba4db06de5fc7314fec25067b2b32d274`. Final delivery adds documentation only.
- Final serial Linux qualification passed on its first chain: 1,328 tests, six private-fixture skips, 47 subtests, identical same-host parity, DGP10 12/12, oracle PASS, 39 portable inherited controls and 51 explicitly blocked private inputs; specialist and enforcing wheel gates passed.
- Installed-wheel mechanism check passed outside the repository under Python isolated mode. Host-built native qualification and the frozen libDAI binary identities are recorded. This is not Mac qualification.
- Fresh supervised mechanism: 24/24 cells, validity PASS, requested fixed-work arithmetic IDENTICAL, mechanism SUPPORTED. Branching PAC recovery performs 6 rather than 15 reverse steps over three batches, with all 15 forward steps unchanged. Deterministic branching recovery reduces rescale calls 17 to 8 with all five forward eliminations retained. The chain PAC control correctly saves no reverse steps.
- Packet controls: 31 tests and 46 subtests passed. Earlier first outcomes and repaired diagnostic probes remain in the evidence.

## Frozen external experiment

All 726 cells completed with identity and contract validation: 61 exposed all-marginal models and 60 exposed query contracts, PGM baseline/candidate twice with reversed pair order, libDAI JT/BP once. No unseen or statistical noninferiority claim. Validity PASS, zero deterministic or PAC conflicts, 80,198 JT-coordinate comparisons with zero outside the existing allowance. The two PGM arms publish 281,116 coordinate instances in total.

| Cohort | Baseline complete | Candidate complete | Every-repeat baseline / candidate | Coordinates gained / lost | Complete-variable instances gained / lost |
|---|---:|---:|---:|---:|---:|
| all_marginal | 96/122 | 96/122 | 48 / 48 | 25 / 2382 | 16 / 60 |
| query | 86/120 | 86/120 | 43 / 42 | 93 / 148 | 15 / 12 |

All-marginal whole-request completion sets are the same 48/61 tasks in both repeats. Query totals tie, but the sets do not: candidate gains `CSP_12--single2` in repeat 2 and loses `Pedigree_13--single2` in repeat 2. Coordinate and variable counts above are paired task/repeat instances, not unique new models.

| Cohort | Candidate / main median paired wall | Candidate / JT median paired wall | JT completions | BP point-output completions |
|---|---:|---:|---:|---:|
| all_marginal | 1.0021 | 2.5696 | 31/61 | 61/61 |
| query | 1.0038 | 1.6452 | 23/60 | 60/60 |

Ratios use mutual completions and are descriptive. JT has 30 matched candidate pairs in all-marginal and 22 in query; its nonzero exits and timeouts remain censored. BP produces point estimates, not certificates, so its completed-output counts do not imply the same guarantee. No libDAI speed dominance follows.

## Why promotion is not supported

`ObjectDetection_24` loses 1,186 and 1,185 published coordinates in the two repeats (26 complete-variable distributions each). The candidate block worker actually returns an accepted 1,186-coordinate partial certificate in both repeats. A final optional quotient attempt and publication work consume the remaining tail; the deadline guards suppress publication. In repeat 1 the API finishes within its own allowance but the CLI guard crosses; in repeat 2 the API itself crosses. Baseline retains 1,186/1,185 coordinates.

This is a real repeated end-to-end loss. These cells used five dense recovery blocks, zero shared blocks, zero retained program bytes, and no new compiled-plan record. The immediate loss is at final publication, not an observed shared-plan compiler refusal. The cause of the changed tail timing is unresolved; two repeats do not identify it, and it must not be dismissed as noise. The next engineering target exposed by these traces is reserving publication/cleanup work and admitting optional final attempts without losing an already-certified incumbent. No such policy repair was applied after scoring.

The new compiled plan is recorded in only four candidate cells: both all-marginal `1qt9` repeats, `fs-07--all8` repeat 1, and `fs-07--small8` repeat 2. All use the PAC consumer. This is limited production exposure, not universal switchboard execution. The strict-subset fs-07 record uses 4/7 and 1/7 reverse buckets on two plans over 43 completed calls each: 215 recorded reverse steps versus 602 full-tape steps for those calls, while all 602 forward steps remain. That is a within-plan work comparison, not an independently measured baseline speedup. Deterministic-consumer execution is established by controlled and installed-wheel tests, not by a READY record in this external panel.

## Every observed partial-output difference

| Cohort | Task | Repeat | Coordinate gains / losses | Complete-variable gains / losses |
|---|---|---:|---:|---:|
| all_marginal | 1jer | 1 | 1 / 0 | 0 / 0 |
| all_marginal | 1jer | 2 | 1 / 0 | 0 / 0 |
| all_marginal | BN_13 | 1 | 0 / 2 | 0 / 1 |
| all_marginal | BN_13 | 2 | 2 / 0 | 1 / 0 |
| all_marginal | BN_15 | 1 | 0 / 4 | 0 / 2 |
| all_marginal | ObjectDetection_24 | 1 | 0 / 1186 | 0 / 26 |
| all_marginal | ObjectDetection_24 | 2 | 0 / 1185 | 0 / 26 |
| all_marginal | ObjectDetection_39 | 1 | 9 / 0 | 4 / 0 |
| all_marginal | ObjectDetection_39 | 2 | 1 / 0 | 0 / 0 |
| all_marginal | ObjectDetection_43 | 1 | 11 / 0 | 11 / 0 |
| all_marginal | ObjectDetection_43 | 2 | 0 / 5 | 0 / 5 |
| query | 1jer--all8 | 1 | 0 / 146 | 0 / 11 |
| query | 1jer--single8_deterministic | 1 | 30 / 0 | 0 / 0 |
| query | 1jer--single8_loose | 1 | 31 / 0 | 0 / 0 |
| query | CSP_12--single2 | 2 | 4 / 0 | 1 / 0 |
| query | Pedigree_13--single2 | 2 | 0 / 2 | 0 / 1 |
| query | fs-07--all8 | 2 | 28 / 0 | 14 / 0 |

## Repairs, interruption and accounting

The original source `ddd23a9a68fb474c9998cd725ec278136da4eac6` remains historical. Its first full qualification and 24-cell mechanism passed, but an environment restart interrupted the external run after 282 terminal cells; one further START has no terminal receipt. No old cell was reused. The original remains INCOMPLETE, with an explicit 600-second conservative reservation that is not a measured receipt.

Before the fresh matrix, a diagnostic transaction defect was repaired: exact recovery had registered unfinished plan metadata before a compiler DEADLINE. Rows were already safely withheld; the malformed diagnostic is now registered only after READY/FALLBACK exists. Three deterministic outer-solve probes give two failures/one pass before and three passes after, preserving partial READY counters. The repaired source received a fresh full qualifier, mechanism run and all 726 external cells. Two earlier pre-freeze mechanism-launch failures and their fixes are retained. No frozen inference result was relabelled.

Fresh scored cells use 2,732.804852 seconds plus 10.540204 seconds setup. Original terminal cells and setup use 1,353.679299 seconds. Including the separate 600-second interruption reservation, the cumulative benchmark uses 4,697.024355 of 6,000 seconds. The exact unique-receipt accounting is 1,071 terminal outer receipts and 4,580.613826 measured seconds; adding the separate 600-second reserve uses 5,180.613826 of the 9,000-second overall ceiling. Both qualification charges, both mechanisms and the installed-wheel check are included in `CUMULATIVE_ACCOUNTING.json`. Development, analysis and packaging logs are separate; no measured receipt is invented.

The fresh matrix ran in 12 resource-admitted segments at completed task-group boundaries. Frozen job order, rates, inputs, repetitions, seeds and contracts never changed. The outer driver only reserved each segment under the cumulative ceiling. Original source, repaired source, all raw records, first failures and amendments remain authenticated.

## Review and next decision

The frozen release label is `REVIEW_REQUIRED`, with `OBSERVED_LOSSES`. My integration recommendation is **HOLD**. Import the complete bundle into an isolated checkout, replay the evidence, and qualify the exact delivery on Mac using the included Claude prompt. Do not merge, push main, or waive the observed regression on the strength of fixed-work identity. The architectural mechanism is supported; better end-to-end inference is not yet demonstrated.

Packaging disclosure: the first accounting pass refused a deliberately malformed API-receipt fixture created by the qualification tests. The packet helper now reads the nine declared outer charge ledgers; all owned-process logs and injected fixtures remain in the evidence and are covered by their outer qualifier receipt. A new control distinguishes those fixtures from malformed outer receipts. The failed packaging attempt and corrected control are recorded; no source, frozen analyzer or scored cell changed.
