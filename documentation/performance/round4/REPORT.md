# Switchboard repair and external benchmark, 28 November 2026

The corrected implementation passes all eight frozen repair gates. This is a measured routing and publication repair, not a claim of broad speed dominance or a new dense-cyclic inference method. Accepted remains the default; `policy="automatic"` selects `structural-portfolio-5`. No remote push was made.

## Result

The common contract is 20 s outer wall and 3 GiB, with PGM given 19.5 s internally, epsilon 1/200 and total PAC failure budget 1e-6. PGM completion means the requested certified tolerance is met; JT computes exact marginals using floating-point arithmetic. BP is an uncertified comparator.

| Measure | Corrected freeze | Interpretation |
|---|---:|---|
| Completed matrix | 732/732 cells | 61 exposed tasks × 6 arms × 2 reversed-order repeats |
| Validity and release |PASS / ELIGIBLE |All 8 declared repair gates pass |
| Accepted completions |45/61 |Same 45 as same-host baseline |
| Automatic completions |54/61 |Same 54 as same-host baseline; historical 52/52 retained |
| libDAI JT completions |34/61 |Same 20-second outer, 3 GiB contract |
| libDAI BP point outputs | 61/61 |57 converge in both repeats; neither output nor convergence certifies epsilon |
| Automatic own-policy material gains |12 tasks |At least 20% and 0.1 s saved in each repeat |
| Confirmed own-policy overhead flags |0 |Neither accepted nor automatic exceeds 1.25× and +0.1 s in both repeats |
| Automatic partial coordinates |62 gained,0 lost instances |Separate from full completions |
| Original-model exact mutual JT cohort |33 tasks |Median PGM/JT 2.406× and 2.328×; 12 faster in both repeats |
| Published coordinate instances |468,415 |Zero geometry or deterministic-conflict faults |
| JT numerical comparisons |179,420 |Zero exclusions after declared 5e-10 serialization allowance |

The automatic-only versus JT coverage consists of ten exact-algorithm completions, nine PAC completions and one normalized-source-DAG approximation. Exact algorithms can therefore also provide advantages over JT. The evidence does not support restricting every library win to approximation or PAC. Nor does it establish superiority to every libDAI algorithm or configuration.

## What changed

The controller now binds every published coordinate to its actual producing attempt, separately from the last method attempted. The block adapter separates computation from return time while retaining the original construction allowance and the unchanged confidence calculation. Split mini-bucket requests that prohibit PAC refuse before PAC preparation. Hard publication and cleanup boundaries remain authoritative.

Automatic routing executes the native contraction it actually priced. Source/reduced order forecasting uses an incrementally maintained min-product heap with the same deterministic order as the former full scan. After admission, a bounded weighted-min-fill alternative competes under the same physical native work/memory measure. Failed optional construction retains the completed incumbent.

The optional support scout reuses the accepted batched support closure and checked original-state decoder; it does not drop weighted factor occurrences. If no native plan is admitted, previously eligible early structural attempts retain a bounded source-only DAG alternative under the same deadline. Positive source-normalization error is explicitly reported as deterministic approximation. There are no task-name/hash rules, per-instance rates or benchmark-trained coefficients.

## The first freeze was not a success

The first full matrix at `259b8ac` lost MUNIN1 and had nine confirmed own-policy cost regressions. The native-only path had removed a usable source-DAG alternative. Its min-product order also did 3–28× more dense work on the segmentation cases than the retained weighted-min-fill order. A one-alias-per-full-pass reducer duplicated slow support work. Those mechanisms were repaired generally and the entire matrix was rerun at `72ce63c`; no first-freeze scored cell was replaced.

The original analyzer additionally reported 34 false validity faults from missing optional checkpoint fields on legitimate early-return paths. Its original FAIL/HOLD files are preserved. A separately labelled analysis amendment removes those false faults, checks partial simplex geometry, and adds an original-model-exact cohort distinct from the original normalization-inclusive definition. The amended first freeze remains HOLD for its real coverage and cost failures.

## Representative end-to-end gains

Numbers below use outer supervised wall, not an internal kernel timer. Both repeats must show the gain.

| Task | Approximate speedup over prior automatic | Mechanism |
|---|---:|---|
| Pedigree_13 |58–60× |Checked support closure before native execution |
| BARLEY |5.1–5.4× |Admitted native execution instead of unsuccessful structural discovery followed by block |
| ANDES |4.5× |Execute native work under its own forecast |
| DIABETES |3.1× |Feasible elimination order retained despite oversized unused candidates |
| MILDEW |2.7× |Native route with checked order selection |
| Three mastermind tasks |2.1–2.5× |Batched closure and cheaper structural execution |

MUNIN1 is restored to all 992 coordinates in about 1.25 s. Segmentation_16 returns to about 0.52 s outer wall. BN_13 completes all 232 coordinates under both policies and repeats; the same-host baseline also completes, so no new standard-budget BN_13 completion is claimed. A separately declared 9.5-second boundary diagnostic returned 152–154 valid partial coordinates where the old code returned zero, across both policies and seeds.

## Limits that remain

- CSP_12 accepted repeat 2 loses 148 exact partial coordinates: baseline 148, candidate 0. Repeat 1 returns 0 in both. This passes the prespecified confirmed-loss gate but prevents a blanket claim of no regressions. Recorded recovery timing cannot distinguish implementation overhead from host variation. Automatic completes all 192 coordinates in both repeats.
- Automatic is still about 1.30× (+2.2–2.3s) slower than accepted on CSP_13, despite improving versus old automatic. Zero own-policy cost flags is not zero cost flags against every other policy.
- Typical exact cost is within an order of magnitude of JT, but several tails exceed 10× and one first-repeat ratio is about 50×. Small-request startup/inspection cost and remaining kernel work are not solved. The median is still slower than JT.
- All 61 inputs are exposed regression data. There is no unseen generalization or scaling theorem. There is no new dense-cyclic completion result.
- JT agreement is numerical corroboration, not an independent proof of all large marginals. Process-tree RSS enforcement and construction forecasts are conservative sampled policies, not allocator-hard guarantees. Historical peak RSS can conservatively reduce later headroom.
- The accepted stream's coordinate commitment authenticates final decoded inventory; it is not a durable checkpoint after worker death.

## Qualification and disclosures

Final committed source `72ce63c`: 512 tests passed, 47 subtests; six specialist instances were blocked by absent private fixtures, and one comparator test initially skipped because its binary override was omitted. That comparator control then passed separately with the qualified binary. Same-host parity is IDENTICAL across 16 cases; DGP10 controls 12/12, oracle PASS, installed-wheel relocation PASS, HP 80/80, unified 57/57 and revision 32/32. Of inherited D1–D90, 39 are portable and pass; 51 require private records and remain blocked.

All failures are retained: the initial native setup lacked local MPFR development headers; the first full qualification exposed missing build/oracle dependencies and an inherited ownership test counting unrelated nested jobs; the first capability-control run had two swapped test expectations. Each was corrected and requalified before scoring the affected freeze. The original and amended first analyses exit nonzero because their release is HOLD. No scored engine or cell changed after its freeze.

Both matrices together charge 6,569.713556730025 seconds against the original 14,640-second shared primary ceiling. Including development, qualification, audits and restore/replay, the round charges 7,412.618750 s over 1,543 unique receipts under the original 18,000-second total ceiling. CHARGES.json and the final sidecar reconcile each root ledger without double-counting nested work. Packaging/inspection are listed separately.

The bundle is incremental from main prerequisite `a862f8e`. Full raw cells, launches, logs, receipts, native artifacts and qualification evidence ship in the separate hash-bound evidence archive. The first and corrected frozen analyses can be replayed from relocated code without original source-root reads. This is Linux evidence; a Mac qualification or performance run is a separate action.

The shipped evidence archive was extracted into a new directory. Its complete 12,847-file manifest and both native artifact sets verified before and after all three analyses. The first frozen FAIL/HOLD, its amended PASS/HOLD view, and the final PASS/ELIGIBLE view each reproduced byte-for-byte with creator source-root reads prohibited. The incremental scored bundle restored with only the named base prerequisite supplied.
