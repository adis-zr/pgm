# Recovery feasibility and paid setup — flow19

Date: December 2, 2026 (America/Los_Angeles). Baseline review checkpoint: `278fe4b01c813a8da02442fb3bee8bfeb45f949c`. Scored candidate: `040adc5db7b720f744bf6fd6a92e3f6bb19bece1`; automatic policy `structural-portfolio-11`.

The two identified resource-accounting defects are repaired through common planning rules. Both original CSP tasks complete in both final target repetitions: **4/4 candidate versus 3/4 baseline**. Functional qualification passes after correcting two stale policy-version expectations and rerunning their checks. This is a review-branch checkpoint, not a merge-to-main recommendation or completion of the broader principled-adaptation milestone.

The complete external comparison has **196/242 candidate versus 194/242 baseline completions**, with **2 paired gains and 0 paired losses**. All 484 cells were recorded; output/contract fault count is 0.

**A stronger stress test remains failed:** under an injected recovery-construction stall, one candidate run certified 257/258 answers before its unchanged deadline; the other certified 258/258. Both avoided the unaffordable fallback. The memory-admission defect is closed, but this experiment does not establish full completion under that added stall. Dense throughput is explicitly deferred. The earlier dense completion loss and a failed development D23 timing observation remain recorded, with causes unresolved.

## What changed and why

### CSP_13: establish the continuation before relying on it

Previously, dense recovery was treated as optional because a shared recovery path existed in the implementation. Its memory feasibility was checked only after the dense construction cutoff. The fallback could therefore be selected after spending time even though a single shared draw could never fit. This was a missing resource obligation in the plan.

The planner now compiles and prices each shared recovery tape before numerical recovery. It includes the certificate row, fixed workspace, per-draw workspace and retained metadata. If shared recovery is unavailable, a fitting dense output becomes mandatory; all mandatory dense outputs and plan metadata are reserved before optional construction. Mandatory construction uses the original hard compute deadline. An optional dense construction cutoff is allowed only with an admitted shared continuation. If neither representation fits, refusal occurs before optional numerical work. The planner also selects the final batch and microbatch sizes from the representations actually selected.

The shared executor consumes the admitted tape, arithmetic choice and workspace layout, with a fingerprint and source/target/order binding. It does not compile a replacement tape. Existing numerical products, sum order, certificate formulas and risk allocations are preserved. These checks apply to the public integrated block recovery path; this round does not claim that every historical specialist or quotient implementation has been migrated to this orchestration.

For the CSP_13 block that reproduces the failure:

| Resource | Bytes |
|---|---:|
| One shared draw | 568,249,872 |
| Fixed shared workspace | 594,944 |
| Certificate row | 14,832 |
| Minimum combined shared batch | **568,859,648** |
| Available batch allowance | **402,653,184** |
| Required dense output for that block | **819,200** |

Thus the shared continuation is inadmissible and the small dense output is mandatory. The decision uses graph/plan work and resource properties, with no CSP-specific branch. Named-array and metadata accounting is conservative accounting for this executor, not a proof about Python's allocator. Owned-process memory supervision remains authoritative. Memory feasibility does not imply completion within arbitrary remaining time.

### CSP_12: pay setup before starting the numerical allowance

Previously, the structural forecast described numerical work, while its short wall slice also paid interpreter startup, process supervision, input parsing and plan binding. Cheap mathematics could lose most of its allocation before it began. This was a mismatch between the cost being forecast and the interval being allocated.

The planner now selects a paid setup stage followed by the existing numerical allowance. Let `H` be the frozen request-derived hard compute cutoff, `B` the already selected compute allowance, and `r` actual readiness after parsing and plan binding. The numerical cutoff is `min(H, r+B)`; available numerical time is `max(0, min(B, H-r))`. Actual setup has already consumed request time. Worker return, supervisor closure, parent validation, publication and cleanup still obey their original outer deadlines. The parent checks the worker's stage record against the selected plan.

No fixed startup constant was fitted. There is no new request clock, relaxed accuracy/confidence, warm-worker reuse, model-name rule or changed numerical rate. The worker fills in a readiness timestamp in a preselected formula; it does not choose a new method or structure. This is actual-cost staging, not a complete predictive wall-cost model. Slow setup can consume the entire remaining request and leave no downstream attempt; the benchmark measures that tradeoff.

## Original target tasks and controlled reproductions

These public measurements include process startup, supervision and publication. Targets use their unchanged outer limits: CSP_13 20 seconds, CSP_12--single2 2 seconds. The declared two repetitions, seeds and order were frozen before scoring. PGM completions require every requested coordinate with the requested guarantee; no output/contract faults were found.

| Task | Baseline complete | Candidate complete | Baseline wall seconds (r1, r2) | Candidate wall seconds (r1, r2) |
|---|---:|---:|---|---|
| CSP_13 | 2/2 | 2/2 | 14.7341, 13.4581 | 13.2818, 13.0950 |
| CSP_12--single2 | 1/2 | 2/2 | 0.3899, 1.3180 | 0.4308, 0.7893 |

The controlled startup test injects 150 ms before the first structural supervisor launch, without warming controller imports. It uses the same 1.5-second CLI allowance used inside the public target's 2-second outer harness. Both baseline and candidate complete both no-delay controls. With the delay, baseline completes 0/2; candidate completes 2/2, taking approximately 0.462 and 0.482 seconds end to end. The same numerical work and hard request limits apply. This directly exercises the setup-accounting mechanism.

The controlled recovery test delays construction past the existing soft cutoff only for the first block with an infeasible shared continuation. It uses a 16-second integrated-component budget, with input parsing outside that timer; it is not a public 20-second CLI comparison. Both baseline runs refuse for memory and return 0/258. Both candidate runs build all three dense recovery blocks, retain all 258 required coordinates and execute no shared fallback. Candidate repetition 1 publishes 257/258 (`DEADLINE_PARTIAL`); repetition 2 publishes 258/258 (`COMPLETE`). The first run exhausted its remaining sampling time with one coordinate still too wide. The original stronger full-completion gate remains **FAIL**, separately from the passing resource-mechanism check. `CONTROL_GATE_REVIEW.json` records the decision to retain the failure and continue the other declared experiments on unchanged source; no successful retry replaces it.

## Broad external comparison

The same 121 exposed tasks comprise 61 full-marginal and 60 query tasks. Two paired repetitions, alternating arm order, produce 484 PGM cells. Baseline and candidate use separate native caches, frozen input/source/native identities, the same seeds and resource limits, and serial owned-process execution. This is preservation evidence on exposed regression inputs, not a new unseen-model generalization claim. The dense synthetic panel was not rerun or used to tune this pass.

| Cohort | Runs per arm | Baseline complete | Candidate complete |
|---|---:|---:|---:|
| all_marginal | 122 | 103 | 104 |
| query | 120 | 91 | 92 |
| Total | 242 | 194 | 196 |

Completion gains: `DBN_16--all8` r1 (0 to 88 answers); `CSP_11` r2 (180 to 202 answers).

Completion losses: none.

There are 4 paired decreases in returned coordinate counts (including any full-completion losses):

| Task | Repetition | Baseline answers | Candidate answers |
|---|---:|---:|---:|
| 1jer | 1 | 431 | 402 |
| 1aie | 1 | 164 | 150 |
| ObjectDetection_24 | 2 | 1258 | 1249 |
| 1aie | 2 | 181 | 164 |

These observations are retained as performance limitations; this round does not establish their underlying throughput causes.

Among 194 common-complete pairs, the median candidate/baseline wall ratio is **1.0054**. The following 8 pairs exceed both a 1.25 ratio and an additional 0.1 second; this is a reporting threshold, not an acceptance waiver.

| Task | Repetition | Baseline seconds | Candidate seconds | Ratio |
|---|---:|---:|---:|---:|
| fs-07 | 1 | 8.0637 | 13.2785 | 1.647 |
| Pedigree_12 | 2 | 0.7452 | 1.2246 | 1.643 |
| WATER--small8 | 2 | 0.4179 | 0.6612 | 1.582 |
| blockmap_10_01-0009--single8_deterministic | 2 | 2.0945 | 3.1569 | 1.507 |
| ANDES | 2 | 0.8720 | 1.2854 | 1.474 |
| BN_12 | 2 | 14.0705 | 18.8474 | 1.339 |
| ObjectDetection_30 | 2 | 11.4308 | 15.0792 | 1.319 |
| Pedigree_13--small8 | 1 | 0.6278 | 0.7885 | 1.256 |

For `fs-07` r1, the larger elapsed interval is visible in MB construction before the new recovery-planning boundary (5.538 seconds candidate versus 1.402 baseline). For `1jer` r1 and both `1aie` repetitions, the reduced coordinate counts arise on the conditional-bound path, which ran approximately two seconds in each arm and did not enter the new recovery path. For `blockmap_10_01-0009--single8_deterministic` r2, baseline completed structurally; candidate refused the structural forecast and completed through block execution. For `ObjectDetection_24` r2, both arms remained PAC-partial: baseline drew 451,584 samples in 13.790 streaming seconds; candidate drew 357,376 in 13.718 seconds. This throughput difference remains unexplained. These are path/phase observations, not established explanations of wall-time variation. `PHASE_DIAGNOSTICS.json` retains the relevant attempt and phase records, including any additional final outliers.

Latency ratios are reported only for paired full completions. The report also retains every partial-coordinate decline separately from full-completion losses, so aggregate counts cannot conceal a reduction in returned answers. No latency-dominance claim follows from completion counts. A phase trace can locate elapsed cost without establishing why that cost changed.

## libDAI comparison on the two targets

The previously qualified libDAI binary is frozen by hash and is run once per target/method in this pass. Full repeated broad libDAI and dense comparisons remain in the prior round's records; they are not relabeled as new flow19 measurements.

| Task | Method | Returned all coordinates | Wall seconds | Guarantee comparison |
|---|---|---|---:|---|
| CSP_13 | CANDIDATE | 2/2 runs | 13.2818, 13.0950 | Requested PGM certificate |
| CSP_13 | LIBDAI_JT | 0/1 runs | 20.0236 | Floating-point exact elimination |
| CSP_13 | LIBDAI_BP | 1/1 runs | 0.1535 | Point estimates; converged |
| CSP_12--single2 | CANDIDATE | 2/2 runs | 0.4308, 0.7893 | Requested PGM certificate |
| CSP_12--single2 | LIBDAI_JT | 1/1 runs | 0.2530 | Floating-point exact elimination |
| CSP_12--single2 | LIBDAI_BP | 1/1 runs | 0.0466 | Point estimates; converged |

BP returns floating point estimates and reported convergence; it does not supply PGM's epsilon/delta certificate. JT is algorithmically exact elimination using floating point, without the same outward-certified publication contract. These target inputs have no independent oracle values in this campaign. The times therefore compare the stated tasks and methods but do not establish equivalent certified accuracy or PGM speed dominance.

## Regression qualification and failure disposition

The second full qualification tested production code at `45da6f1d7b5a5421e61534718995830335fa11c8`:

| Gate | Result |
|---|---|
| Main pytest suite | 3,905 passed; 47 subtests passed |
| Historical controls | 90/90 passed, no blocked controls |
| Specialist conformance | 62 passed |
| Numerical parity against 278fe4b | IDENTICAL |
| DGP10 controls | 12/12 passed |
| Independent DGP10 oracle | PASS; 9 models, 7 nonvacuous |
| Wheel build | PASS |
| Original relocated-wheel check | FAIL: two expectations still required policy version 10 |
| Corrected validator and relocated-wheel recheck | PASS, using the same built wheel |

The raw second qualification remains `FAIL` for its stale metadata assertions. The composed qualification closure is `PASS`: two test/helper files were corrected in commits `6d0bf26` and `040adc5`, their affected checks were rerun, and the production tree remained identical (`65d3500c865f0050c35e9b22ab975dbac34e8437`). This is not represented as a single all-passing invocation.

The first qualification is also retained. Twelve pytest failures exposed an overstrict new range-marker check: valid unnormalized factors can carry signed integer range markers. The repair preserves that representation and the existing arithmetic check; regression tests cover it. Four further failures were old deadline assumptions; their assertions were updated to verify the new staged bounds rather than removed. Relocation policy expectations were corrected as described above.

The first historical D23 run returned 48/64 within its 8-second dense control. The second full qualification and separate before/after traces returned 64/64. Both traces exercised no shared recovery plan, so they do not establish that the signed-range repair caused the difference. The initial miss remains an unresolved dense performance observation; later passes do not erase it or supply a root cause.

New targeted regressions check an independently calculated live-array bound, a one-byte memory boundary, reservation of mandatory outputs, mutation rejection, executor consumption without recompilation, rational-oracle agreement, signed ranges and batch sizing. Setup tests verify paid elapsed setup, unchanged hard caps, malformed/altered records, impossible timestamps, and the real controller/worker route with a controlled clock delay. Existing normalization and zero-mass obligations remain tested.

## Query adaptivity retained

The 90-run probe includes question compilation, planning, execution and serialized publication on in-memory inputs. Interpreter imports, model generation and independent oracle calculation are excluded from this probe and separately charged in public CLI benchmarks. Two global-zero controls pass. No result faults occur.

| Interior variables | All-question median | Quarter-question median | Single-question median | Reverse buckets, all to single |
|---|---:|---:|---:|---:|
| 12 | 5.450 ms | 3.106 ms | 2.448 ms | 12 to 1 |
| 48 | 16.970 ms | 9.347 ms | 7.573 ms | 48 to 1 |

All required forward/global-mass work is retained. These measurements preserve the existing query-adaptivity mechanism with planning included; they are not a new general smoothsort theorem or unseen-model scaling result.

## What remains open

The prior dense panel at the previous baseline/candidate pair (`2d581…` versus `278fe4b`) recorded 64/96 versus 63/96 complete cells. The lost cell was `generic_n32_c4_clique_half_all`, repetition 1: 128 answers became zero, with a radius approximately 0.005414 against epsilon 0.005. It was not remeasured at flow19. Its throughput cause remains unresolved, and deferral is not a waiver. The initial D23 observation is also retained for that discussion.

The forced recovery stall's 257/258 result remains a separate failed full-completion stress gate. It does not reproduce the memory-admission defect, but it prevents a claim that every declared performance check passed. Any external partial declines or latency regressions above also remain explicit observations. This packet closes the two identified planning defects and advances the review branch; it does not certify overall performance preservation or authorize main.

Broader principled adaptation still needs evidence that the property-driven planner chooses sufficient computations economically across relevant cases, including complete end-to-end cost. The dense investigation, further consolidation of any remaining historical execution paths, unseen-model scaling and the wider smoothsort claim remain later decisions.

## Source identity and evidence

The scored source is `040adc5`. The delivery commit adds only this report, its compact machine-readable result ledger and README status/version updates; code and tests are unchanged from the scored source. `DELIVERY_MANIFEST.json` outside the repository binds the final bundle tip and file hashes without a self-reference cycle. The incremental bundle requires `278fe4b`, advertises only `refs/heads/research/resource-plan19`, and was imported and verified in a fresh bare repository containing only baseline history. No remote ref was changed by this session.

The separate evidence archive contains frozen inventories, per-cell raw outputs and process receipts, both qualification runs, corrected relocation receipts, causal controls including failures, the complete paired ledger, adaptivity records, harness/orchestration scripts, source identities and deferred dense receipts. Dependency caches and redundant source/install copies are excluded; package versions, native/build identities and input hashes are retained. See its `EVIDENCE_INDEX.json` and `REPRODUCE.md` for the exact inventory and prerequisites. Evidence paths in this report are relative to the archive's flow19 directory unless a prior-flow18 prefix is stated.
