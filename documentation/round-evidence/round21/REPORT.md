# PGM round 21 — measured table-size adaptation

Source: `5eae49a057b9b362c3aff9100d47359fa6d52b98`. Review baseline: `2d342c14d8647468c0e8dc066b05e517afc94bff`. This is an incremental review checkpoint; no remote ref was changed.

Functional qualification **PASS**: **3,971 tests plus 47 subtests**, all **90 historical controls**, numerical parity, DGP10 and its independent oracle, 62 specialist checks, and clean-wheel relocation. The public paired benchmark completes **214/242** candidate runs versus **210/242** baseline runs: **4 gains and 0 losses**. Public contract faults: **0**.

**Performance preservation remains open.** A failed upgrade on 1aie leaves only 27 early answers and suppresses the existing conditional fallback. The final baseline returned 544 answers in both repetitions. Completion totals do not capture this regression. This bundle is a research review checkpoint, not a main-merge recommendation or completion of principled adaptation.

## What changed

The automatic block worker now starts with a small admitted table, checks a pilot, and asks the shared planner whether continuing or constructing the next table is affordable. The planner uses measured weighted variance, normalizer weight, sampling/checking cost, and compiled work counts. Construction that cannot repay its cost relative to the current forecast is vetoed. A potentially useful upgrade is recorded as a priced experiment because its future variance is unknown.

Every revision binds the original query, physical elimination program, table cap, confidence slot, parent instruction and observations. The executor consumes this instruction inside the same worker. It does not independently select an order, group partition or replacement cap. Shared preprocessing runs once. Phase totals retain earlier builds and discarded pilots.

The finite confidence split is frozen before the first draw. Each table gets fresh samples and a fresh time-uniform certificate; old samples never enter a new certificate. Checked earlier rows retain their original allocation. Forecasts never enter an interval or its confidence claim. Independent oracle, instruction-tampering, fresh-stream and risk-budget controls exercise these boundaries.

The old fractional construction cutoff no longer refuses the admitted first table without a beneficiary. Hard validity, memory and deadline refusals remain. D98 now reaches a real promotion and detects injected forbidden postcommit work. UAI validation now uses explicit errors and is tested under ordinary and optimized Python. Startup receipts now separate elapsed and process CPU measurements.

Scope remains table size inside the automatic block method. Cross-method ordering, risk shares and later-method requests are unchanged. Dense throughput is deferred. The existing numerical methods and legacy qualification interface remain available.

## Regressions found and repaired within this round

The initial 726-cell campaign found six completion losses: BN_13, CSP_13 and fs-07--small8 in both repetitions. BN_13 and CSP_13 repeatedly reconstructed the same query responses at each table cap. The repair retains one source/query-bound deterministic response plan with explicit ownership and live-memory charges. Each new proposal still gets freshly computed numerical widening and a fresh certificate. Real conditional-artifact tests check single preparation and cleanup on both normal return and an interrupted later build.

The fs-07 loss exposed a second defect: the chooser kept buying larger tables even after the weights were almost constant and the residual variance nearly unimprovable. For a fixed response f and normalized target p, Cauchy–Schwarz proves that every importance proposal q has residual second moment at least (E_p |f−E_p f|)^2. A balanced indicator under q=p attains 1/4, leaving no proposal-only improvement. The planner uses a weighted pilot estimate of this floor to price an optimistic fresh-stage alternative. The current and future estimates share the observed certificate work factor; an earlier repair replay exposed and fixed an inconsistent comparison of the two formulas.

The population inequality is proved. Its estimated moments, certificate scaling and future hardware cost are forecasts. Their veto is neither a statistical guarantee nor a certified runtime lower bound. Unknown observations do not veto; an unsplit next table is exempt because exact recovery could eliminate sampling. There are no model-name rules or tuned coupling thresholds.

| Targeted repair replay | Repetition | Baseline seconds / coordinates | Repaired seconds / coordinates |
| --- | ---: | ---: | ---: |
| fs-07--all8 | 1 | 4.470 / 210 | 3.922 / 210 |
| fs-07--single2 | 1 | 1.184 / 2 | 1.111 / 2 |
| BN_13 | 1 | 14.699 / 232 | 15.904 / 232 |
| CSP_13 | 1 | 9.276 / 258 | 10.542 / 258 |
| fs-07--small8 | 1 | 5.749 / 10 | 1.979 / 10 |
| fs-07--all8 | 2 | 7.266 / 84 | 3.787 / 210 |
| fs-07--single2 | 2 | 1.200 / 2 | 1.202 / 2 |
| BN_13 | 2 | 13.403 / 232 | 16.644 / 232 |
| CSP_13 | 2 | 8.750 / 258 | 10.103 / 258 |
| fs-07--small8 | 2 | 5.825 / 10 | 1.972 / 10 |

The forced-arm test then exposed a separate 19.95–25.50× high-accuracy loss: a proposal-only veto hid a later exact table. The final planner inspects later caps and can jump to an affordable unsplit program when separator recovery is fully inventoried and no additional crosscheck needs pricing. Interior recovery and crosscheck costs remain unknown to this local comparison. The final forced-arm results below include this correction. Deterministic-only contracts also filter split tables before any construction; they never launch an inadmissible sampling route.

This targeted replay was diagnostic and selected from observed failures and nearby gains. It is not held-out evidence. The full fresh inventory below is the final regression comparison; all initial and intermediate failures remain in the evidence.

## Coupling, forced arms and cost of exploration

The frozen compact experiment has 94 runs. Every chooser run finishes; 8 forced runs fail to finish. There are 0 oracle or contract faults. An independent exhaustive integer oracle checks the model marginals.

The hidden-difficulty twins have the same 14-variable graph, query, epsilon, confidence and budget. Their first physical-program fingerprint and work counts are identical. Weak coupling stays at 1,024 entries in both repetitions; strong coupling traverses 1,024 → 4,096 → 16,384 and finishes through unsplit elimination with checked deterministic numerical enclosures. Thus topology and stated demand alone cannot explain the different decisions. The method is exact elimination; the serialized guarantees are DETERMINISTIC, not zero-width EXACT answers.

All compact cases have a two-second budget. The ordinary contract is epsilon 0.05 and delta 0.001; loose uses epsilon 0.1, accurate uses 0.01, and confident uses delta 10^-9. Single asks for one variable on the strong model. Restricted holds that strong full query fixed and reduces the maximum table to 4,096 entries. These are exposed mechanism controls, not unseen models.

The compact controls disable the other reduction/recognition routes and the extra crosscheck to isolate table selection. The external forced fs-07 controls and the public CLI replay retain their ordinary defaults. The exact-lookahead result therefore establishes its explicitly priced local case, not every public exact-recovery path.

| Case | Repetition | Chosen table sequence | Cost / best sufficient forced arm, matched risk |
| --- | ---: | --- | ---: |
| weak | 1 | 1024 | 2.385× |
| weak | 2 | 1024 | 1.103× |
| strong | 1 | 1024 → 4096 → 16384 | 2.422× |
| strong | 2 | 1024 → 4096 → 16384 | 1.943× |
| loose | 1 | 1024 | 1.063× |
| loose | 2 | 1024 | 1.063× |
| accurate | 1 | 1024 → 16384 | 1.527× |
| accurate | 2 | 1024 → 16384 | 1.398× |
| confident | 1 | 1024 | 1.543× |
| confident | 2 | 1024 | 1.464× |
| single | 1 | 1024 → 4096 → 16384 | 2.025× |
| single | 2 | 1024 → 4096 → 16384 | 1.796× |
| restricted | 1 | 1024 → 4096 | 1.153× |
| restricted | 2 | 1024 → 4096 | 1.185× |

Forced arms with the full block risk are also recorded separately. Comparing against a stage-matched arm isolates much of the selection overhead; comparing against a full-risk forced arm also charges the chooser for splitting confidence across its search. Cap choices and every repetition are reported above; measured timing can change decisions. All observations, including the initial cold call and failed forced arms, remain in the evidence.

| Decision kind | Compact chooser count | Meaning |
| --- | ---: | --- |
| default_order | 14 | Initial small admitted table; no observed cost comparison yet |
| vetoed | 20 | Memory or cost veto relative to observed forecasts |
| priced_experiment | 12 | Upgrade with unknown future variance |
| cost_decided | 14 | Stop because a sufficient certificate or exact enclosure exists |

The cost-decided count is a sufficiency-stop count; it is not evidence of a proven positive-cost winner among unbuilt alternatives.

The public campaign independently audits 54 block attempts, 249 stages and 235 sampled stages. Instruction fingerprints, query/parent bindings, monotone risk slots, fresh certificate starts and total draws have **0 ledger faults**. Its decision counts are `{'default_order': 50, 'priced_experiment': 199, 'vetoed': 137, 'cost_decided': 33}`. This ledger audit complements the mathematical regression tests; it is not a replacement for certificate validation.

The exposed fs-07 loose-query counterfactual forces all eight caps from 1,024 through 16,777,216 entries, with both risk conventions. The selected caps and best sufficient forced arms are retained in external-forced4/SUMMARY.json. Their costs are:

| Repetition | Chooser, seconds | Best forced, seconds | Chooser / best |
| ---: | ---: | ---: | ---: |
| 1 | 0.2950 | 0.1599 | 1.845× |
| 2 | 0.2175 | 0.1475 | 1.475× |

| Forced cap | Matched risk r1 / r2, seconds | Full risk r1 / r2, seconds |
| ---: | ---: | ---: |
| 1,024 | 0.3887 / 0.3751 | 0.3858 / 0.3757 |
| 4,096 | 0.1784 / 0.1924 | 0.1988 / 0.1623 |
| 16,384 | 0.1599 / 0.1475 | 0.1773 / 0.1400 |
| 65,536 | 0.3032 / 0.1709 | 0.1819 / 0.1800 |
| 262,144 | 0.3208 / 0.2919 | 0.3231 / 0.2899 |
| 1,048,576 | 0.4667 / 0.4145 | 0.4005 / 0.3854 |
| 4,194,304 | 1.2664 / 1.1736 | 1.1219 / 1.1311 |
| 16,777,216 | 3.5064 / 3.4100 | 3.4966 / 3.3500 |

These clocks include parsing where declared, query/planning work, construction, sampling, checking and result serialization. The small-model clocks exclude input generation, independent oracle work and interpreter startup. The external forced-arm clocks exclude interpreter startup and preceding methods. Lazy work inside solve is charged. Arm order is reversed in repetition two; first-call costs are not discarded. The public CLI benchmark below includes process startup and supervision. These measurements are not an unconditional hindsight-regret bound.

## Startup and the original fs-07 symptoms

Before code changes, all 484 prior PGM result hashes were checked and setup time was reanalyzed against arm order. The two flagged jumps were in repetition two, but comparable large jumps also appeared in second position and in baseline runs. The prior receipts do not establish a universal first-arm or candidate-only cause.

The final same-seed crossover uses four repetitions in AB/BA/BA/AB order, with no libDAI interleaving. Results:

| Task | Arm | Completed / 4 | Total-time range, seconds | Setup range, milliseconds |
| --- | --- | ---: | ---: | ---: |
| HAILFINDER | BASELINE | 4 | 0.275–0.317 | 93.5–100.4 |
| HAILFINDER | CANDIDATE | 4 | 0.273–0.322 | 93.2–105.0 |
| fs-07--single2 | BASELINE | 3 | 1.187–1.258 | 112.1–133.4 |
| fs-07--single2 | CANDIDATE | 4 | 1.104–1.138 | 111.7–124.8 |
| fs-07--single8_loose | BASELINE | 4 | 4.497–4.780 | 109.6–121.9 |
| fs-07--single8_loose | CANDIDATE | 4 | 0.834–0.892 | 115.9–127.7 |

The table retains all crossover outcomes. Earlier same-seed crossovers on the initial candidate recorded short-budget baseline refusals followed by a next-method timeout; the candidate instead executed an admitted small construction. The historical startup jump did not recur in those crossovers and its cause remains open. New CPU receipts improve future diagnosis; non-reproduction does not explain the old event.

## Public external benchmark and libDAI

The frozen inventory has 121 previously exposed tasks: 61 full-marginal and 60 query tasks. The final clean source runs 484 fresh PGM cells with paired seeds and reversed order. The comparison reuses the 242 unchanged, independently qualified libDAI 0.3.2 JT/BP cells from the initial campaign. They were not rerun or interleaved with the final PGM pairs. A hash-verified derived view combines them without altering either source ledger; its PROVENANCE.json identifies each origin. The first candidate’s full 726-cell campaign remains intact. No unseen-model or general scaling claim is made.

| Arm | Completed / scored runs | Guarantee interpretation |
| --- | ---: | --- |
| BASELINE | 210/242 | PGM requested guarantees |
| CANDIDATE | 214/242 | PGM requested guarantees |
| LIBDAI_JT | 59/121 | Exact junction-tree comparator, where feasible |
| LIBDAI_BP | 121/121 | Point estimates; convergence does not certify accuracy |

Among 210 commonly completed PGM pairs, median candidate/baseline wall ratio is 1.005. There are 12 slower pairs exceeding both 1.25× and +0.1 seconds, 3 coordinate-count declines and 3 coordinate-set losses. These observations are retained regardless of net aggregate gains.

Total published coordinates over all PGM runs: baseline **156,517**, candidate **155,786**. This counts requested coordinates across the frozen tasks and repetitions, not distinct model marginals.

The four completion gains are DBN_16--all8 in both repetitions, DBN_16--single2 in repetition one, and fs-07--all8 in repetition two. Each completes through the revised block table route. The DBN full-query choices stop at 1,048,576 entries, and the two other gains stop at 16,384. Their baseline block attempts exhaust their available windows; exact attempt records are in results/GAIN_ATTRIBUTION.json.

### Completion losses

None in this paired campaign.

### Slower completed pairs

| Task / repetition | Coordinates baseline → candidate | Wall baseline → candidate, seconds |
| --- | ---: | ---: |
| BN_15 / 1 | 202 → 202 | 8.978 → 11.827 |
| ObjectDetection_39 / 1 | 960 → 960 | 8.606 → 11.348 |
| ObjectDetection_30 / 1 | 660 → 660 | 7.513 → 10.336 |
| ASIA / 1 | 16 → 16 | 0.226 → 0.337 |
| ObjectDetection_43 / 1 | 960 → 960 | 7.949 → 11.102 |
| WATER--single8 / 2 | 4 → 4 | 0.298 → 0.400 |
| BN_15 / 2 | 202 → 202 | 10.271 → 13.704 |
| HAILFINDER / 2 | 223 → 223 | 0.302 → 0.422 |
| CSP_13 / 2 | 258 → 258 | 8.559 → 10.784 |
| ObjectDetection_39 / 2 | 960 → 960 | 8.301 → 11.350 |
| ObjectDetection_30 / 2 | 660 → 660 | 7.363 → 9.861 |
| ObjectDetection_43 / 2 | 960 → 960 | 7.989 → 10.596 |

### Coordinate-count declines

| Task / repetition | Coordinates baseline → candidate | Wall baseline → candidate, seconds |
| --- | ---: | ---: |
| ObjectDetection_56--single2 / 1 | 1 → 0 | 1.209 → 1.298 |
| 1aie / 1 | 544 → 27 | 19.031 → 4.213 |
| 1aie / 2 | 544 → 27 | 18.660 → 4.159 |

Every negative pair has its worker/process phases in `benchmark-final3/NEGATIVE_PHASES.json`. The report must be read alongside the closeout causal notes; aggregate gains do not waive individual losses. The inherited 12-entry causal ledger is carried forward separately and is not declared resolved by this benchmark.

The 1aie cause is explicit: after five small tables, constructing the 1,048,576-entry table raises NUMERIC_RANGE_REFUSED. The old stage has been abandoned, and the existing fallback accepts only zero primary publications. Earlier valid answers therefore block a useful continuation, despite roughly 16.8 seconds remaining when the upgrade was selected. Protecting the incumbent or safely continuing the conditional beneficiary after partial publication remains unfinished. Previously published answers stay valid; their count falls sharply.

Other negative observations have distinct limits. BN_15 spends measurable time on seven extra constructions, sampler preparations and fresh pilots; its final certificate also uses a smaller confidence slot and a changed draw prefix. ObjectDetection_39 has substantially more stream time than its small draw-count increase explains, despite matching response plans and worker CPU tracking elapsed time; the per-draw cause is still open. ObjectDetection_56--single2 loses one partial coordinate when its worker reaches the hard return boundary without a committed phase record. See results/FINAL_CAUSAL_NOTES.json; neither observation is waived as timing variability.

The libDAI accuracy comparison uses only timely deterministic/exact PGM enclosures, never PAC intervals or midpoints as ground truth. It brackets each libDAI point’s error using exact rational distances to the enclosure. Conclusions are conditional on the qualified PGM enclosure and cover only those compared coordinates.

| Comparator | Coordinates compared | Within epsilon proved | Outside epsilon proved | Ambiguous |
| --- | ---: | ---: | ---: | ---: |
| LIBDAI_JT | 25,823 | 25,823 | 0 | 0 |
| LIBDAI_BP | 72,799 | 55,648 | 17,077 | 74 |

BP convergence and common-completion latency comparisons are recorded in `LIBDAI_INTERVAL_COMPARISON.json`. They are not comparisons at equal accuracy guarantees.

## Refusal routing and the remaining method-selection boundary

An intermediate paired replay found 1jer--single8_deterministic losing all 36 requested states. The planner correctly found no admitted unsplit table, but its EXACT_ROUTE_UNAVAILABLE outcome was missing from the shared fallback boundary. The final patch retains the existing rational conditional-bound beneficiary under the same policy, mode, time, memory and global-mass checks. Its regression executes the real planner and conditional solver, with a separate exact marginal from spin symmetry. The failed replay remains in the interrupted benchmark-final2; the final source received a full qualification and completed paired replay.

That earlier replay also exposed DBN_16--small8 crossing an unchanged method-selection threshold. The same stream forecast is 6.814325 seconds; available compute is 6.845 seconds for the baseline and 6.781 for the candidate. The resulting route changes from a stream that completes to a native contraction that exhausts its window before reverse recovery. The 64 ms trigger changes the algorithm, not just its speed. The underlying inspection-time difference remains unexplained. This is retained as an open cross-method cost-selection finding, even if a later repetition does not reproduce it. No threshold or method order was tuned in this round; see results/DBN16_BOUNDARY_FINDING.json.

## Qualification, failures and interruption

The final qualification binds the delivered commit. During development, 13 regression failures exposed fake-clock diagnostics and instrumentation tied to the old monolithic function. The CPU clock was separated from deadline mocks; allocation/fault hooks were moved to the actual execution stage while retaining fixed-draw, allocation and exception assertions. A stale version-12 wheel expectation was updated to version 13. Cost-forecast underflow/overflow now becomes unknown difficulty. Failed receipts remain included.

The environment restarted during qualification of the initial candidate. Completed logs were retained and the interrupted historical suite was rerun before its external campaign. A second restart interrupted the intermediate candidate benchmark after 365 of 484 cells. That partial campaign is retained with an interruption record and is not presented as complete. The final source then received a separate full qualification and a fresh PGM campaign; neither interrupted umbrella is represented as a clean completion.

## What this establishes, and what remains open

This establishes a general measured table-size decision inside the block method, a nonvacuous hidden-difficulty example, protected confidence accounting across revisions, and the original fs-07 cost correction. It does not establish globally cheapest sufficient computation.

The discarded-build inequality requires actual geometric construction growth: if successive costs grow by at least r>1, earlier builds sum to less than the final build divided by r−1. It does not follow from table capacities alone. Small measured builds have substantial fixed overhead and do not uniformly satisfy the proposed 3.6–4× growth. The preflight also gives a conditional idealized comparison theorem and a counterexample to interpreting 40% discarded-build overhead as 40% total regret. Neither theorem is claimed for noisy forecasts in this implementation.

Still open: cost choice across methods; fully priced exact-versus-pilot selection; robust behavior when forecasts are wrong or upgrades are interrupted; broader unseen-model scaling; the original startup cause; and every unresolved performance observation. The dedicated dense panel remains deferred, retaining its historical 63/96 versus 64/96 result. Learning-based construction and general dense-graph breakthroughs were not attempted.

The new 1aie evidence makes protected continuation after a failed table upgrade the immediate repair before claiming this local chooser preserves useful work. Keep the incumbent certificate and its original risk allocation if it is resumed; charge simultaneous ownership before building its replacement. Cross-method cost choice remains the subsequent broader step.

## Delivery

The incremental bundle is **59,959 bytes**, contains **16 commits**, and was imported into an independent baseline-only object store. Tip/tree identity and baseline ancestry were verified. SHA-256: `24b8da2696c9716378e9f0373cddf062aa9872214cadd996ba04993e7d812734`.

The companion evidence archive contains this round’s raw results and reproduction scripts. It reuses the unchanged datasets from the previously delivered round-20 evidence instead of duplicating them. `CLAUDE_UPDATE_REVIEW_BRANCH.md` supplies a guarded non-force fast-forward instruction for the review branch. See `REPRODUCTION.md` for environment and source prerequisites.
