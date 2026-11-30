# Round 9 outcome review

This review reads the completed frozen analysis, paired records, CSVs and selected raw cells. It does not rerun inference, change the frozen analysis, amend a gate, or authorize integration. No production implementation was added in this round: the experiment compares published main b269598 with the held query-aware implementation 00e3c24. The round-8 workspace optimization is absent.

## Scientific decision

The frozen experiment passes: 2,748/2,748 cells, hard validity PASS, all eight noninferiority tests pass, and the proper-subset query completion benefit passes. No source or analyzer change is required to explain this result.

- Proper-subset query completions: main 274/400 (68.5%), candidate 306/400 (76.5%): +8 percentage points. The frozen one-sided lower confidence bound is +2.0547 percentage points. The rule requires a positive lower bound and a material point estimate; it is not a claim that the lower bound must exceed the point-effect threshold.
- All query contracts: 330/480 (68.75%) to 362/480 (75.4167%): +6.6667 percentage points. The simultaneous two-sided interval for this difference is [0.9147, 12.2801] percentage points.
- All-marginal completion: 416/488 in each arm, with the same 52/61 tasks completing in all eight repeats. The completion-difference interval is [-1.4186, +1.4186] percentage points, inside the frozen -2-point noninferiority margin.
- Former holdouts: 56/80 in each arm, the same 7/10 complete in all eight repeats. These are exposed descriptive results, not fresh generalization evidence.
- Proper-subset time utility improves by 0.028568 of the deadline, but its lower bound is -0.015431 and its point gain is below the frozen 0.05 threshold. A speed-benefit claim is not supported by that gate.

The result supports a finite-suite query completion advantage with bounded aggregate regression. It does not establish broad speed dominance, a generalization theorem, or literal preservation of every partial answer on every timed request.

## Where the benefit comes from

All 32 net extra query completions come from four contracts on one exposed model, DBN_16:

| Contract | Main | Candidate |
|---|---:|---:|
| single8 | 0/8 | 8/8 |
| single8_deterministic | 0/8 | 8/8 |
| single8_loose | 0/8 | 8/8 |
| small8 | 0/8 | 8/8 |

The candidate uses the query-projected binary bipartite stream with global normalization retained. All 32 answers are DETERMINISTIC, not PAC. Across these cells the candidate's supervised outer wall time is 5.005–5.640 seconds (median 5.185 seconds) under the 8-second outer contract. Main returns no answer under the same contracts. Its roughly 7.45-second observed refusal time is not a completed-answer latency and must not be used as a speedup denominator.

The other completion differences cancel: Grids_11/single2 improves from 2/8 to 3/8, while blockmap_10_01-0009/single2 falls from 8/8 to 7/8. The latter candidate fails in repeat 5 with a typed DEADLINE and zero rows; the matched main cell completes. Both have valid identity, geometry and contract records. The failed candidate runs structural, block and quotient attempts; this is not an invalid-certificate event.

Across the full 60-contract query panel, main completes 41–42 contracts in each repetition and candidate completes 44–46. The number of contracts completing all eight repetitions rises from 41 to 44; calling this four new models or four universally preserved query gains would be inaccurate.

## Partial-output changes remain real observations

All-marginal paired differences are listed below. Counts are repeated coordinate/distribution instances, not unique coordinates or new model completions.

| Task | Coordinates gained | Coordinates lost | Complete distributions gained | Complete distributions lost |
|---|---:|---:|---:|---:|
| 1aie | 36 | 108 | 1 | 3 |
| 1jer | 63 | 2 | 0 | 0 |
| 1npl | 48 | 16 | 0 | 0 |
| BN_13 | 24 | 4 | 12 | 2 |
| ObjectDetection_24 | 7 | 13 | 7 | 13 |
| Total | 178 | 143 | 20 | 18 |

The macro-average coordinate-coverage difference is +0.0105 percentage points, while complete-variable coverage is -0.0186 percentage points. These weighted fractions need not have the same sign as unnormalized total counts. Their simultaneous intervals still meet the declared -2-point margins. ObjectDetection_24 retains a small local partial-output loss; the experiment does not prove that its earlier execution slowdown was repaired.

Query losses total 58 coordinate and 13 complete-distribution instances. Besides the two completion mismatches above, partial losses occur on 1jer/all8 (40 coordinates, 4 distributions) and fs-07/all8 (14 coordinates, 7 distributions). Positive changes elsewhere do not erase these recorded losses.

The identical-main A/A comparison also yields partial-output changes: 13 coordinates and 1 distribution gained, 43 coordinates and 9 distributions lost, with no completion difference. Its mean coordinate-coverage difference is -0.1219 percentage points and complete-variable difference -0.1078 points. The individual 95% intervals are wide (approximately +/-7 percentage points). This demonstrates execution variability in unchanged code; it does not prove that every main/candidate loss is noise, establish stationarity, or waive a gate.

## libDAI comparison

| Cohort | Candidate certified full answers | libDAI JT full numerical answers | libDAI BP point-output answers |
|---|---:|---:|---:|
| All marginal | 416/488; 52/61 every repeat | 62/122; 31/61 both repeats | 122/122; 61/61 both repeats |
| Query | 362/480; 44/60 every repeat | 58/120; 29/60 both repeats | 120/120; 60/60 both repeats |
| Former holdout | 56/80; 7/10 every repeat | 2/20; 1/10 both repeats | 20/20; 10/10 both repeats |

Different arms have different numbers of scheduled repetitions. BP output is uncertified; it is not a certified completion competitor. BP converged on 114/122 all-marginal cells, 108/120 query cells and 18/20 former-holdout cells. Even convergence is not an error certificate.

On mutual completed cells at comparator repetitions 1 and 5, compute candidate wall/JT wall for each repetition, take the median within each contract, then the median across contracts. The resulting descriptive ratio is 2.476 on 31 all-marginal tasks and 1.381 on 29 query contracts. This is a median of paired ratios, not a ratio of task medians. Values above one mean the candidate is slower. Only 10/31 all-marginal and 8/29 query contract medians favor the candidate. Broad speed dominance over libDAI is not demonstrated.

The 112 libDAI internal nonzero exits and 28 timeouts are retained as censored nonanswers; they are not excluded or awarded latency gains. Full-MAR work is charged before query cropping.

## Validity and release limits

The frozen analysis checks 1,403,903 published coordinate instances, 826,420 JT-coordinate comparisons with zero disagreements beyond the inherited tolerance, zero deterministic conflicts, and zero PAC conflicts. These are audited instances, not independent statistical observations of certificate correctness.

Scored charge is 10,037.327894 seconds. Frozen pre-score charge adds 21.128453 seconds; later analysis, packaging and restore costs belong in the final sidecar.

The confidence bounds concern repeated paired execution on this fixed exposed panel, conditional on the declared independent-observation and stable-execution assumptions. Balanced order and A/A do not prove those assumptions. A random timeout probability and a PAC certificate failure probability are distinct quantities.

The practical conclusion is to keep the successful query-aware mechanism and proceed to the separate production qualification decision. The original round-7/8 HOLD records, unresolved Mac qualification issue, and local timed losses must remain visible. Statistical PASS is not an automatic merge instruction.
