# Round 7 preservation investigation

**Decision: retain the integration HOLD. The arithmetic comparisons agree; the ObjectDetection_24 execution-cost concern remains unresolved. No production inference change is justified by this round.**

The published review branch was fetched and investigated directly. This delivery adds a deterministic lifecycle-test repair, reproducible diagnostic harnesses and the complete evidence. It changes no file under `src/` or the package configuration relative to `00e3c24`. Main remains outside this work.

## What was actually run

The timed protocol was committed at `2e2ec71` before measurements. It ran 106 serial public-API cells: two separate baseline checkouts and caches (A/B), the candidate (C), six balanced execution-order blocks on four external models, the short Grid sentinel, and four DBN_16 query contracts. The original budgets, inputs, risk allocation, policy and planner rates were retained. All inputs are exposed.

A separate 16-job nonpublishing experiment compared construction and certificate state at fixed work. An additional eight-job core-import crossover was declared and committed at `912d803` after the timed slowdown was observed, before its measurements. It was a causal diagnostic, not a new production arm. All original freezes and results remain unchanged.

| Result | Evidence |
|---|---|
| Timed execution validity | 106/106 cells; existing binding, output, deadline, ownership and resource checks pass |
| Cross-arm interval consistency | No disjoint intervals in 26,451 overlapping coordinate comparisons; a descriptive check, not an independent truth oracle |
| Fixed-work arithmetic | All 16 jobs captured; all eight baseline/candidate comparisons identical |
| Core-import crossover | Eight valid captures; within each seed all four constructions and arithmetic states identical |
| Production repair | None; no causal numerical defect identified and no demonstrated performance fix |
| Historical release | Original round-7 HOLD unchanged; no promotion or main merge |

The complete timed reports reconstruct byte-for-byte. Final packet verification and restored-source replays are recorded separately in the packet. These are current Linux measurements and evidence reconstructions, not Mac timings or a new libDAI campaign.

## What the timed experiment found

Counts below are published coordinate counts in blocks 1–6. They do not replace the exact lost/gained coordinate and complete-variable sets in `timed/PAIRS.csv` and `ANALYSIS.json`.

| Model | Baseline A | Identical baseline B | Candidate C |
|---|---|---|---|
| 1jer | 267, 240, 298, 298, 282, 171 | 298, 214, 240, 282, 267, 298 | 213, 214, 282, 282, 300, 282 |
| 1qt9 | 15, 15, 15, 31, 15, 15 | 15, 15, 15, 31, 15, 15 | 31, 15, 15, 15, 15, 15 |
| BN_13 | 162, 160, 154, 162, 152, 160 | 164, 164, 162, 160, 164, 154 | 154, 160, 160, 154, 164, 166 |
| ObjectDetection_24 | 1185, 1214, 1217, 1233, 1212, 1211 | 1225, 1244, 1192, 1230, 0, 1233 | 1120, 1192, 1151, 1211, 1230, 1184 |

The zero in the unchanged B arm is retained: its block worker reached its attempt deadline and was not accepted; the API returned zero rows under its contract. This was not a bad marginal or a late success.

For the 24 primary paired groups, B lost coordinates relative to A in nine groups; C lost coordinates relative to A in twelve, and relative to B in twelve. The corresponding lost coordinate-instance totals are 1,363, 346 and 405. The large B/A total includes the zero-output deadline event. These are repeated coordinate instances, not unique models; losses are never netted against gains. They show that exact per-run coverage preservation can fail its same-source control. They do not establish candidate equivalence or waive the original gate.

The primary rate is completed draws divided by the full block-attempt wall time. Ratios use C divided by the geometric mean of A and B, only within triples with matching recorded construction metadata. Those records do not contain complete proposal-table fingerprints.

| Model | Comparable groups | Median rate ratio | Range |
|---|---:|---:|---:|
| 1qt9 | 4/6 | 0.973 | 0.756–1.153 |
| BN_13 | 6/6 | 0.988 | 0.852–1.182 |
| ObjectDetection_24 | 5/6 | **0.812** | **0.716–0.886** |

The candidate's ObjectDetection_24 rate is lower in every comparable group. Its secondary completed-stream-loop rate ratio has median 0.846; this timer includes sampling, response recovery and accumulator updates, but excludes construction and certificate inversion. Thus startup alone does not explain this result. One group is unavailable because B's worker returned no block result. It remains in the coverage analysis.

The Grid sentinel completes in none of its 18 cells. DBN_16's candidate completes four of eight guard cells, versus zero of eight for A. All four candidate completions occur in the second seed block; the first block fails. The original two-seed query gains therefore are **not reproduced robustly on this host**. Native caches and compiler selections were prebuilt and bound; no new native-cache files appeared during these cells. No planner rate was retuned after observing this.

## What fixed work establishes—and does not establish

For ObjectDetection_24, snapshots at 262,144 and 327,680 draws match in both seeds. For BN_13, snapshots at 786,432 and 1,048,576 draws match in both seeds. Actual proposal preparation and order, blocks and responses, checked cap/widening data, query-column order, batch size, sample/RNG chains, response chains, all captured certificate accumulators, weight moments and resulting enclosures are identical.

The conditional producer on 1jer matches at 20,000 and 50,000 admitted rational operations, after 22 and 34 initial variables respectively, with a positive witness. These are nonvacuous operation prefixes, not replays of the historical 76/77-variable stopping point. The completed exact support closure on 1qt9 also matches in both repeats.

These diagnostics have separate, longer construction allowances. Their full object identity proves equality within the diagnostic pairs; the archived 20-second public cells lack full object digests, so they cannot be declared exact replays of those timed constructions. Array-value fingerprints also do not establish identical physical memory addresses, layout or runtime state.

The engine inspects certificates at wall-time intervals and retains a coordinate's first qualifying interval. Equal arithmetic at a common draw count need not yield equal published sets under elapsed-time limits: different prefixes may be inspected, confidence intervals need not shrink monotonically, and construction or finalization may finish on different sides of a deadline. This distinction explains why fixed-work equality is evidence about computation, not proof of equal coverage or speed.

## The additional causal check

The transitive audit found that the block worker imports the changed structural `core.py` through `blockres.py`. Its only relevant use is an unchanged reader alias, bypassed when the worker supplies the validated model. The changed structural execution functions are not called in these PAC computations. Nonetheless, changed module definitions could affect process allocation state.

The crossover ran both core versions under both package versions, in opposite orders for two seeds, at 262,144 draws. All four arms within each seed have identical construction and arithmetic. The primary measured cost is CPU time inside the original sampler and certificate-update functions; instrumentation hashing and histogram updates are outside those timers.

| New-core / old-core CPU cost | Seed 1 | Seed 2 |
|---|---:|---:|
| Within baseline package, AC/AA | 1.168 | 0.959 |
| Within candidate package, CC/CA | 1.192 | 0.963 |

The direction reverses. The proposed repeatable core-import effect is not reproduced. Buffer alignment varies, and GC activity is recorded, but neither is established as the cause. No GC events occur inside the two profiled function bodies in these eight runs. This diagnostic does not justify an import refactor as a performance repair, nor does it prove the timed slowdown is harmless host noise.

## Code and qualification

The actual repair replaces the inherited 0.3-second receipt assumption with explicit lifecycle controls:

- An already-expired attempt launches nothing.
- Expiry before supervisor initialization has no worker and no receipt requirement.
- A real supervisor and worker handshake precedes injected expiry; cleanup must finish, the worker must be dead, a terminal receipt must exist, and the staged result must not be accepted.

Production runtime code is unchanged. These controls passed. The full pre-crossover suite passed 813 tests and 47 subtests, with eight environment-dependent skips. The added crossover controls passed five tests, including all four fresh-process import combinations and parity with uninstrumented fixed-work arithmetic.

One initial diagnostic control failed because its fixture conditioned away the triangle cycle and therefore never entered PAC. The fixture was corrected to observe a separate fourth variable; the failed receipt and labelled retry remain. There were no failed benchmark launches. The originally reported Mac qualification failure is not relabelled or independently reconstructed by this Linux test repair.

## Decision and next work

There is no demonstrated new probability or certificate error to patch. There is an unresolved, repeatable timed cost concern on ObjectDetection_24, and the query timing gains are not stable in both current-host repetitions. **Keep main at its published baseline and keep the round-7 integration HOLD.**

The conditional 244-cell full-suite phase was not released: no justified production inference/performance repair emerged. No fresh full libDAI campaign was run, and this packet makes no new dominance claim.

The next implementation experiment should target the existing PAC loop's allocation and memory traffic at matched work, with separate function CPU/wall measurements, before changing mathematics or fitted rates. A distinct possible experiment is work-index certificate checkpoints: they make common-prefix publication decisions reproducible, but checkpoint cost and deadline-sensitive construction remain. Neither proposal is implemented or claimed to solve this HOLD here.

A future release protocol should test its repeatability with a same-source control before using single-run partial-coordinate inclusion as a decisive regression criterion. That is a prospective protocol decision, not a retrospective waiver of the original results.

The packet contains the exact source identities, frozen protocols, budget amendments, all raw results/launches/logs/receipts, independent boundary checks, analysis replay, source snapshot, Git bundle and Claude handoff. `FINAL_LEDGER.json` gives reconciled enclosing charges; nested supervisor charges are reported separately and never added twice. The 6,000-second total ceiling was retained.
