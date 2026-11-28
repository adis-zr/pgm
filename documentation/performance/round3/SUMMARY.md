# Dense addressing: measured improvement, historical preservation hold

The implementation improves certified contraction cost and current-run coverage. The frozen release verdict is **HOLD**, solely because historical BN_13 coverage was not reproduced in both repeats. Broad speed dominance over libDAI is **not achieved**.

## What changed

Frozen candidate `23a1136bb9cdeca205e7444e58a4aedbb66f6a65` starts from published `a862f8e25ce214f5dbbe66b457e15a349c9004c1`. Only `src/pgm/algorithms/structural/cex_kernel.cpp` changed among 141 production files. Dense rows now use a mixed-radix cursor and incremental projected indices, replacing repeated division/modulo and factor-index reconstruction. Arithmetic order, source scaling, labels, ABI, sparse traversal, policies, rates and risk budgets are unchanged. Optional metadata is charged, admitted after mandatory workspaces and released before later allocation; the old path remains available when it does not fit. There is no per-instance dispatch or tuning and no result cache.

The default remains `accepted`; `automatic` remains opt-in. The implementation is ready for review, not cleared for automatic production publication by this experiment.

## Experiment

The entire existing external suite: 61 exposed tasks, six arms, two fresh-process repeats, 732/732 terminal cells. Each arm had 20 seconds and 3 GiB sampled process-tree RSS; PGM's inner allowance was 19.5 seconds, epsilon 1/200 and delta 1/1,000,000. Runs were serial; paired order reversed in the second repeat. Compilers, native artifacts, inputs and source identities were frozen before scoring and checked before/after every cell. Setup was separate and charged. No scored launch was rerun and no source amendment was made.

All tasks are exposed regression inputs. These measurements establish neither unseen generalization nor an asymptotic scaling theorem. Performance evidence is Linux x86-64, not a Mac benchmark.

## Results

| Arm | Complete in both repeats | One repeat only |
|---|---:|---:|
| BASE_ACCEPTED | 39/61 | 1 |
| PGM_ACCEPTED | 43/61 | 1 |
| BASE_AUTOMATIC | 51/61 | 1 |
| PGM_AUTOMATIC | 52/61 | 1 |
| LIBDAI_JT | 31/61 | 2 |
| LIBDAI_BP | 61/61 | 0 |

PGM completions satisfy their recorded deterministic or PAC guarantee. JT is an exact inference algorithm implemented in floating point; its outputs here are point values, checked against published PGM intervals where available. BP's 61 point outputs are not certified PGM-equivalent completions; 57 tasks converged in both repeats.

- Validity and completeness **PASS**: 445,556 published coordinate instances, zero geometry faults, zero deterministic conflicts, zero JT exclusions over 175,948 compared coordinate instances. All source identities and terminal cleanup checks pass.
- Current accepted preservation **PASS**: 39 baseline completions retained; four gains: DBN_11, DBN_14, Segmentation_13 and linkage_13.
- Current automatic preservation **PASS**: the 51-task union of the current baseline policies is retained; linkage_13 adds one completion.
- Partial coverage **PASS**: zero lost original-coordinate instances against either own-policy baseline, including one-repeat diagnostics. Accepted gains 5,576 coordinate instances; automatic gains 4,316 (these include completion gains).
- Cost **PASS**: zero confirmed own-policy slowdowns under the frozen >1.25x and >0.1-second criterion in both repeats.
- Material gains **PASS**: five accepted-policy tasks and eleven automatic-policy tasks save at least 20% and 0.1 seconds in both repeats. The whole mutual-completion median ratios remain 0.982 and 0.993 respectively: the improvement is concentrated in relevant workloads, not uniform across the suite.
- Kernel mechanism **SUPPORTED**: all ten predeclared automatic-policy anchors have matching routes, semantic plans and arithmetic counts in both repeats. Median native-kernel time ratios are 0.376 and 0.348, approximately 2.66x and 2.88x faster. This is kernel timing, not a whole-library speedup. The accepted-policy mechanism diagnostic is inconclusive because the required timing records or mutual completion are absent; no kernel speed claim is made from that diagnostic.

Automatic end-to-end confirmed gains (candidate/baseline; lower is better):

| Task | Repeat 1 ratio | Repeat 2 ratio | Seconds saved, r1 / r2 |
|---|---:|---:|---:|
| Alchemy_11 | 0.788 | 0.776 | 0.636 / 0.673 |
| CSP_12 | 0.714 | 0.629 | 0.195 / 0.277 |
| Grids_11 | 0.357 | 0.351 | 3.818 / 3.845 |
| Grids_14 | 0.355 | 0.357 | 3.886 / 3.831 |
| ObjectDetection_34 | 0.632 | 0.656 | 2.177 / 2.017 |
| ObjectDetection_56 | 0.703 | 0.689 | 1.906 / 2.000 |
| Segmentation_11 | 0.545 | 0.538 | 0.612 / 0.608 |
| Segmentation_12 | 0.579 | 0.514 | 0.571 / 0.647 |
| Segmentation_13 | 0.390 | 0.412 | 1.940 / 1.809 |
| Segmentation_16 | 0.521 | 0.484 | 0.732 / 0.784 |
| mastermind_05_08_03-0002 | 0.643 | 0.612 | 1.701 / 1.854 |

![Complete comparison](performance_round3_summary.png)

## The release hold

The historical automatic target contains 52 particular tasks, not merely a count of 52. The candidate retains 51 of them and gains linkage_13; BN_13 is missing from the both-repeat set. All four current PGM arms fail BN_13 in repeat 1 with zero published rows and complete it in repeat 2. The current published baseline therefore shares the historical miss.

This is not evidence of a candidate-specific regression, but it does not satisfy the frozen historical gate. The gate is retained as FAIL and release as HOLD. Failed workers leave no usable draw checkpoint, so the precise cause of the cutoff discrepancy is not established. We did not rerun until success, change the deadline, retune the sampler, or waive the gate.

## Comparison with libDAI

Automatic completes 52 tasks in both repeats versus JT's 31, retaining all 31 JT completions and adding 21. On those 31 mutual completions, automatic is faster in both repeats on eight tasks and slower in both on 22; its median wall-time ratio is 5.274. There is broader certified coverage, but not broad latency dominance.

| Variables | Mutual automatic/JT tasks | Median automatic/JT wall ratio |
|---|---:|---:|
| 1–100 | 16 | 6.127 |
| 101–1000 | 13 | 5.939 |
| 1001+ | 2 | 0.210 |

The largest bin is encouraging but contains only two mutual completions and mixes graph families; it cannot establish the requested general scaling claim. Failures are retained as failures, not assigned artificial speed ratios. Full family tables, BP convergence/error diagnostics, memory, phase costs and every pair are in the frozen results.

## Qualification and disclosures

- Strict-FP raw-ABI controls: 8/8, including bitwise N/Z, exponent/label and arithmetic-count parity; mixed cardinalities/permuted axes/zeros/sparse cases; tight-memory fallback, optional allocation failure and setup expiry.
- Clean committed qualification: 385 tests plus 47 subtests; same-host parity identical; DGP10 12/12 and oracle PASS; HP80, unified57 and revision31; strict clean-wheel relocation PASS.
- 39 inherited controls ran; 51 inherited controls and six specialist instances remain BLOCKED because their private record inputs are absent on this host. No private inputs were substituted. The historical migration qualification remains separate.
- The first native-control launch skipped all eight tests because CXX was missing. It is retained and is not qualification. Explicit-toolchain execution passed.
- The first full qualification failed one ownership test because the outer test supervisor supplied a shared GBIDI registry. All other required steps passed. A labelled retry at identical source isolated test ownership and enabled the built H4-native probe; it passed. Outer sampled process-tree monitoring remained, but unsetting inherited ownership removed full outer nested-registry propagation; the inner tests checked their own cleanup. Both receipts and all logs are retained.
- The frozen analyzer returns exit 1 to represent the legitimate release HOLD. This is not an analyzer crash. Independent audit completed on its first run with zero issues and zero discrepancies.
- The supplemental final review audit ran twice without elapsed metering; its BN_13 extraction and file generation were also unmetered read-only review. No inference was rerun for that work. The primary analyzer and the separate main artifact audit have supervised receipts. Measured execution charges and scope are in `accounting/CHARGES.json`; they are not a claim of total labor time.
- Bundle restoration passed in a fresh repository containing only the required base before import. The restored analysis reproduced all 732 cells, 122 input bindings and three reference bindings; ANALYSIS.json, PAIRS.csv and REPORT.md matched byte for byte, retaining validity PASS and release HOLD. No original source root was read during replay.
- No benchmark repair or post-outcome source/harness amendment was made. Previous round records and verdicts are unchanged.

## Interpretation and next step

Keep the dense-addressing implementation as a successful, untuned optimization under review. It has a direct mechanism, repeated end-to-end gains, more current-run completions, and no measured current-run regression. Retain the historical BN_13 hold and resolve its baseline repeatability before claiming full release eligibility. Further performance work should be chosen from end-to-end phase costs: the unchanged routes, fixed request costs and scheduling costs still dominate much of the full-suite median. This round does not justify returning to a new dense-graph theory claim or asserting broad dominance.

The packet contains the frozen report verbatim, all raw cells and receipts, executed native artifacts, the independent audit, qualification logs, the development probes and a review-only Claude handoff. No remote branch has been pushed and no existing branch or worktree has been deleted.
