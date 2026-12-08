# FM39 · Complete-cost selection between streaming and contraction

8 December 2026 · Executor report for Field Marshal review · Branch `research/fm39-complete-cost-choice`

**The candidate saved 32.16–45.18 ms in median fully owned time on each of the four 8×8 CUT targets. Keep the accepted engine in place.** Each target passed the complete-cost test, including application startup, answer checking and cleanup. An unresolved repository test gap blocks release. No change was pushed or merged.

| Gate | Executor verdict | Decisive evidence |
| --- | --- | --- |
| VALIDITY | PASS | 5,536 grid publications checked against exact integers. All 32,792 control points and radii validated. All 97 jobs closed. |
| PRESERVATION | PASS | Both installations completed the same 24 primary requests. All four controls matched. Both largest CUT recovery savings survived. |
| PLAN_SELECTION | PASS | 28 of 28 priced calls executed the lower quote, with the request, decision, order, mask and work reconciled. Refusal tests retained the other route and downstream methods. |
| COMPLETE_COST_VALUE | PASS | The candidate won 20/20 API and 20/20 owned pairs. Each target met both median and owned-win gates. No off-target guard flags. |
| REGRESSION_CHECKS | GAP | Two unchanged startup assertions fail on the accepted base and the candidate. Ten documented optional exclusions remain. |
| RELEASE_RECOMMENDATION | RETAIN EXISTING | Keep main at the accepted base. The incremental bundle contains an unaccepted production candidate. |

## 1. What the experiment establishes

Both installations ran the ordinary installed `pgm.infer` entry point under automatic policy. Each call used a fresh process with a fresh worker. The primary comparison paired all 24 original FM38 questions on the same host. The four 8×8 CUT questions received four more pairs each. Repetition 1 is the primary pair. Four additional candidate-only calls checked Promedas. The 84-call evaluation had zero refusals, missing calls, partial publications, invalid rows, timeouts or repeated attempts within a call.

| 8×8 CUT | Median Δ API (ms) | Median Δ owned (ms) | API wins | Owned wins | Valid pairs |
| --- | --- | --- | --- | --- | --- |
| K2 ALL | 42.495 | 33.139 | 5/5 | 5/5 | 5/5 |
| K2 FOCUSED | 28.398 | 32.162 | 5/5 | 5/5 | 5/5 |
| K8 ALL | 47.640 | 45.175 | 5/5 | 5/5 | 5/5 |
| K8 FOCUSED | 38.859 | 34.707 | 5/5 | 5/5 | 5/5 |

Each of the five observations for a target had to complete and validate on both sides. Each median had to exceed zero and at least four owned pairs had to favor the candidate. All gates use unrounded baseline minus candidate differences within each pair. The four targets were already exposed. Their observed improvement supports the specific method change on this host. It supplies no population speedup, independent transfer estimate or superiority claim against an external solver.

**First consequential limitation.** The inherited startup timing test fails on both success and typed refusal. It predates the worker's `query_transport_s` field. The test gap was recorded before Freeze B. The saved baseline attribution and new coverage isolate the discrepancy, but the original exact-set assertions remain red. Section 8 gives the complete accounting.

## 2. Why the choice changed

Conditioning the 8×8 grid separates two components and makes streaming affordable. The original policy let that fact decide which method ran first. The candidate asks how long each admitted schedule should take to produce the requested answers. A stream configuration can update many products. A contraction row can require several multiplications and updates. The ranking compares seconds after pricing each schedule in its own units.

| 8×8 CUT | Stream global | Stream recovery | Stream total | Contraction global | Contraction recovery | Contraction total | Forward / reverse rows |
| --- | --- | --- | --- | --- | --- | --- | --- |
| κ 2 ALL | 4,350,786 | 4,939,776 | 9,290,562 | 4,008 | 11,358 | 15,366 | 1,020 / 1,020 |
| κ 2 FOCUSED | 4,350,786 | 1,441,792 | 5,792,578 | 4,008 | 5,111 | 9,119 | 1,020 / 582 |
| κ 8 ALL | 4,360,006 | 4,939,776 | 9,299,782 | 4,008 | 11,358 | 15,366 | 1,020 / 1,020 |
| κ 8 FOCUSED | 4,360,006 | 1,441,792 | 5,801,798 | 4,008 | 5,111 | 9,119 | 1,020 / 582 |

Global, recovery and total columns count measured additions plus multiplications. The final column counts physical bag rows. The source-mapped reconstruction agrees on every repetition. Each target reads all 576 source entries and cancels 15 scalar factors after conditioning. Both component masses contribute. In FOCUSED, all 318 right-hand forward rows remain and the right-hand reverse count is zero. FM38's projected 1,020 forward rows now have an executed schedule and an actual time. The original 8×8 κ 2 NONE ALL count of 140,241 also reproduced on both sides.

On 8×16 CUT at each strength, both installations read 1,184 entries. They retained 17,596 forward rows, including 7,902 on the right, and 58,956 global operations. ALL used 17,596 reverse rows and 200,718 recovery operations. FOCUSED used 5,382 reverse rows, zero on the right, and 38,439 recovery operations. It saved 162,279 recovery operations while preserving all global work. Both strengths remained outside the new comparison.

The accepted installation used stream on 12 primary questions and contraction on 12. The candidate switched the 12 stream questions and kept the remaining 12 paths. The 16 additional candidate calls repeated the same target switch. All 28 comparisons favored contraction. A separate high-width planning test selected stream on an actual positive bipartite forecast. The panel supplies no timed example of the candidate choosing stream.

## 3. The decision and its safeguards

The change is limited to four files in `src/pgm`. Automatic dispatch checks deterministic mode, legacy stream precedence, positive binary pairwise source, cyclic bipartite conditioned structure and absence of the signed competitor. The comparison checks both existing admissions, remaining compute time, memory, a complete physical order and matching free-variable demand. Missing or incomparable estimates, unsafe sizes, exhausted time or failed readmission retain the incumbent. Equal prices retain stream. No name, digest, grid dimension, seed or measured benchmark outcome selects a route.

For route m, the API quote is the measured paid controller time plus one fitted wrapper term plus remaining cost. Remaining cost is shared planning/startup/supervision/cleanup, worker parse, checking/transport/output, route-specific host preparation and enclosure, and the two kernel terms for global work and query recovery. Paid controller time includes source inspection, conditioning analysis, recognition and construction to the decision point. The wrapper term covers entry and return outside the controller. The candidate compares remaining costs once. It does not add paid time again or use the external research checker to choose a method.

| Price | Basis | Fitted seconds per feature, in order |
| --- | --- | --- |
| API wrapper | 1 | 0.062650225 |
| Remaining plan, startup, supervision, cleanup | 1 | 0.160956007 |
| Worker source parse | 1, E | 0, 4.51073888 × 10⁻⁶ |
| Transport, checking and publication | 1, Q | 0.000942942, 4.53942969 × 10⁻⁵ |
| Stream host | 1, E, U | 0.027622172, 4.26641157 × 10⁻⁶, 0.000171581 |
| Contraction host | 1, E, U | 0.018929963, 0, 0.000132401 |
| Stream kernel | Legacy retained arithmetic before invariant skips | 1.56986122 × 10⁻⁹ |
| Contraction kernel | Forward plus selected reverse bag rows | 1.69066443 × 10⁻⁷ |

E counts raw factor entries, Q requested coordinates and U distinct requested free variables. Host work includes reduction, preparation, lowering, allocation, conversion and numerical enclosure outside each kernel. Kernel prices use the same method-specific rate separately on global and recovery volume. Legacy streaming includes potentially omitted invariant tree updates. The receipts reconcile the difference with actual arithmetic. The global/recovery split of fitted kernel time is modeled. Only the combined kernel time is observed. Rates support scheduling only. All original numerical and budget checks still apply.

The optional comparison reuses inspected structure. It polls a monotonic deadline of min(5 ms, 1% of the current remainder) and checks again before committing. Its prospective workspace is 256 KiB + 2,048 bytes per vertex + 16,384 per component + 512 per coordinate, capped at 2 MiB with separate descriptor, retained-plan and encoding checks. This is a cooperative time bound and a memory estimate. Measured construction ranged from 1.657 to 2.576 ms, with median 1.875 ms and a maximum workspace estimate of 483,328 bytes. The timer includes the lazy import. Failed comparison paths also record elapsed time and a reason. No timed comparison failed.

The decision digest binds the ordered physical identity, query mask, selected route and both quotes. The query-bound execution packet carries that identity, the chosen quote and configuration. The worker checks its problem and instruction. For a priced identity contraction, `support` is the structural instruction, with scout and source-DAG fallback disabled. The executed certificate reports `native_exact` and the identity order. All 28 matched. The second instruction preserves stream, then block and quotient remain available. Both structural instructions have zero prospective risk and share the unchanged deadline. Tests inject refusals in either direction and through both to block. Existing worker admission and the public return reserve still apply.

## 4. Paired timing observations

All values are milliseconds. B means baseline and C means candidate in the timing columns. Δ is B minus C. The launch order alternated over primary requests. Repetitions rotated the targets and inverted the previous order for each. Each pass had two baseline-first and two candidate-first pairs. No observation was removed.

| Request | Rep | First | API B | API C | Δ API | Owned B | Owned C | Δ owned |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G8x8-K2-CUT-FOCUSED | 1 | B | 264.827 | 251.117 | 13.710 | 341.611 | 309.450 | 32.162 |
| G8x8-K2-CUT-ALL | 1 | C | 287.328 | 251.592 | 35.735 | 344.080 | 312.276 | 31.804 |
| G8x8-K8-CUT-ALL | 1 | B | 288.856 | 269.623 | 19.233 | 351.085 | 326.188 | 24.897 |
| G8x8-K8-CUT-FOCUSED | 1 | C | 266.962 | 250.055 | 16.908 | 321.983 | 303.821 | 18.162 |
| G8x8-K2-CUT-ALL | 2 | B | 293.624 | 235.969 | 57.655 | 352.199 | 294.609 | 57.590 |
| G8x8-K8-CUT-ALL | 2 | C | 302.938 | 257.107 | 45.830 | 361.509 | 316.334 | 45.175 |
| G8x8-K8-CUT-FOCUSED | 2 | B | 285.766 | 279.202 | 6.564 | 339.284 | 338.730 | 0.554 |
| G8x8-K2-CUT-FOCUSED | 2 | C | 265.777 | 237.222 | 28.555 | 318.521 | 292.257 | 26.265 |
| G8x8-K8-CUT-ALL | 3 | B | 318.085 | 263.917 | 54.168 | 378.512 | 319.247 | 59.265 |
| G8x8-K8-CUT-FOCUSED | 3 | C | 288.495 | 243.993 | 44.502 | 346.662 | 304.887 | 41.776 |
| G8x8-K2-CUT-FOCUSED | 3 | B | 342.022 | 227.595 | 114.427 | 397.886 | 283.953 | 113.933 |
| G8x8-K2-CUT-ALL | 3 | C | 278.512 | 278.203 | 0.309 | 336.439 | 334.468 | 1.971 |
| G8x8-K8-CUT-FOCUSED | 4 | B | 290.608 | 239.037 | 51.571 | 344.969 | 292.183 | 52.786 |
| G8x8-K2-CUT-FOCUSED | 4 | C | 266.372 | 247.495 | 18.877 | 321.399 | 304.786 | 16.614 |
| G8x8-K2-CUT-ALL | 4 | B | 312.245 | 236.507 | 75.738 | 377.511 | 293.524 | 83.987 |
| G8x8-K8-CUT-ALL | 4 | C | 300.025 | 246.493 | 53.531 | 355.552 | 306.682 | 48.870 |
| G8x8-K2-CUT-FOCUSED | 5 | B | 266.113 | 237.716 | 28.398 | 321.801 | 289.145 | 32.655 |
| G8x8-K2-CUT-ALL | 5 | C | 277.739 | 235.244 | 42.495 | 336.290 | 303.151 | 33.139 |
| G8x8-K8-CUT-ALL | 5 | B | 285.377 | 237.737 | 47.640 | 340.730 | 299.058 | 41.672 |
| G8x8-K8-CUT-FOCUSED | 5 | C | 264.360 | 225.502 | 38.859 | 313.397 | 278.690 | 34.707 |

### Order and variability

| Target | First | Pairs | Median Δ API (ms) | Median Δ owned (ms) | Owned wins |
| --- | --- | --- | --- | --- | --- |
| G8x8-K2-CUT-ALL | base | 2 | 66.696 | 70.789 | 2 |
| G8x8-K2-CUT-ALL | candidate | 3 | 35.735 | 31.804 | 3 |
| G8x8-K2-CUT-FOCUSED | base | 3 | 28.398 | 32.655 | 3 |
| G8x8-K2-CUT-FOCUSED | candidate | 2 | 23.716 | 21.439 | 2 |
| G8x8-K8-CUT-ALL | base | 3 | 47.640 | 41.672 | 3 |
| G8x8-K8-CUT-ALL | candidate | 2 | 49.681 | 47.023 | 2 |
| G8x8-K8-CUT-FOCUSED | base | 2 | 29.068 | 26.670 | 2 |
| G8x8-K8-CUT-FOCUSED | candidate | 3 | 38.859 | 34.707 | 3 |
| pooled | base | 10 | 49.605 | 47.229 | 10 |
| pooled | candidate | 10 | 37.297 | 32.471 | 10 |

Both orders yielded 10/10 owned wins. The larger pooled baseline-first median is descriptive. Each order has only two or three pairs per target. For κ 8 FOCUSED repetition 2, the kernel and adapter host saved 34.13 ms together, while wrapper and startup residuals cost 25.65 ms and launch and checking reduced the remaining margin. The owned win was just 0.554 ms. For κ 2 ALL repetition 3 the API win was 0.309 ms to rounding, with a 39.36 ms adverse startup residual. For κ 2 FOCUSED repetition 3 that residual instead favored the candidate by 75.64 ms. All three observations count.

### All 20 remaining primary pairs

Route uses S for streaming and C for identity contraction. Growth is candidate owned time relative to baseline. Every row completed and validated. The other four primary pairs are repetition 1 above. The unrounded 24-row file is `analysis/PRIMARY.csv`.

| Request | First | API B | API C | Δ API | Owned B | Owned C | Δ owned | Growth | Route |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G4x8-K2-NONE-FOCUSED | B | 366.497 | 274.864 | 91.633 | 433.692 | 352.447 | 81.245 | -18.73% | S → C |
| G4x8-K2-NONE-ALL | C | 276.400 | 237.221 | 39.179 | 331.647 | 294.701 | 36.946 | -11.14% | S → C |
| G4x8-K8-NONE-ALL | B | 278.844 | 256.766 | 22.078 | 337.208 | 312.463 | 24.745 | -7.34% | S → C |
| G4x8-K8-NONE-FOCUSED | C | 256.663 | 237.534 | 19.129 | 309.184 | 291.036 | 18.148 | -5.87% | S → C |
| G4x8-K8-CUT-FOCUSED | B | 244.441 | 238.021 | 6.419 | 299.975 | 294.073 | 5.902 | -1.97% | S → C |
| G4x8-K8-CUT-ALL | C | 250.450 | 253.437 | -2.987 | 310.345 | 308.393 | 1.952 | -0.63% | S → C |
| G4x8-K2-CUT-ALL | B | 261.573 | 232.599 | 28.974 | 317.863 | 290.584 | 27.279 | -8.58% | S → C |
| G4x8-K2-CUT-FOCUSED | C | 242.764 | 222.222 | 20.542 | 294.658 | 276.635 | 18.022 | -6.12% | S → C |
| G8x8-K8-NONE-FOCUSED | B | 236.785 | 234.573 | 2.212 | 292.341 | 289.573 | 2.767 | -0.95% | C → C |
| G8x8-K8-NONE-ALL | C | 241.773 | 247.910 | -6.137 | 304.484 | 310.242 | -5.759 | 1.89% | C → C |
| G8x8-K2-NONE-ALL | B | 250.489 | 257.715 | -7.226 | 310.092 | 317.232 | -7.139 | 2.30% | C → C |
| G8x8-K2-NONE-FOCUSED | C | 249.072 | 246.326 | 2.746 | 313.425 | 297.467 | 15.958 | -5.09% | C → C |
| G8x16-K2-NONE-FOCUSED | B | 301.804 | 253.307 | 48.498 | 365.630 | 313.593 | 52.037 | -14.23% | C → C |
| G8x16-K2-NONE-ALL | C | 293.346 | 289.618 | 3.728 | 361.395 | 372.337 | -10.942 | 3.03% | C → C |
| G8x16-K8-NONE-ALL | B | 268.734 | 275.105 | -6.371 | 341.144 | 379.341 | -38.197 | 11.20% | C → C |
| G8x16-K8-NONE-FOCUSED | C | 252.180 | 276.844 | -24.663 | 312.458 | 347.539 | -35.082 | 11.23% | C → C |
| G8x16-K8-CUT-FOCUSED | B | 253.506 | 253.204 | 0.302 | 315.591 | 314.682 | 0.909 | -0.29% | C → C |
| G8x16-K8-CUT-ALL | C | 268.943 | 292.750 | -23.807 | 351.387 | 369.888 | -18.500 | 5.26% | C → C |
| G8x16-K2-CUT-ALL | B | 265.518 | 288.530 | -23.012 | 337.031 | 355.096 | -18.065 | 5.36% | C → C |
| G8x16-K2-CUT-FOCUSED | C | 259.049 | 257.884 | 1.165 | 315.010 | 315.834 | -0.824 | 0.26% | C → C |

Eight of 20 owned observations were slower. No increase exceeded both 25% and 50 ms. The largest absolute increase was 38.197 ms on 8×16 κ 8 NONE ALL, where the unchanged contraction used 610,161 operations on each side. Of the added time, 6.371 ms was inside the API and 19.22 ms was in checking. The largest relative increase was 11.23% on 8×16 κ 8 NONE FOCUSED. One of eight changed off-target routes lost API time, 4×8 κ 8 CUT ALL by 2.987 ms. No repeated timing claim extends to these questions.

## 5. Where the time went

Means over the 20 target pairs make the phase differences additive. The first table partitions public time. The second contains that entire public call exactly once. Each clock has a separate residual. The two tables must never be summed together.

| Phase | Base ms | Candidate ms | Δ ms |
| --- | --- | --- | --- |
| API wrapper and return | 56.455 | 57.532 | -1.077 |
| Inspection and graph recognition | 7.230 | 7.211 | +0.019 |
| Query problem | 0.559 | 0.524 | +0.035 |
| Planning, including comparison | 1.978 | 3.652 | -1.674 |
| Worker startup, supervision and cleanup residual | 150.525 | 146.790 | +3.735 |
| Worker source parse | 2.148 | 2.157 | -0.009 |
| Adapter excluding kernel | 36.565 | 24.138 | +12.427 |
| Kernel | 26.329 | 0.439 | +25.890 |
| Worker transport, problem, checkpoint and normalization | 2.507 | 2.512 | -0.005 |
| Controller publication | 1.367 | 1.220 | +0.147 |
| Other controller residual | 1.639 | 1.391 | +0.248 |
| Public API | 287.302 | 247.566 | +39.735 |

| Phase | Base ms | Candidate ms | Δ ms |
| --- | --- | --- | --- |
| Binding | 4.873 | 4.782 | +0.091 |
| Launch through API entry | 20.099 | 20.465 | -0.366 |
| Public API | 287.302 | 247.566 | +39.735 |
| Copy result | 1.066 | 1.000 | +0.066 |
| Write result | 0.934 | 0.821 | +0.113 |
| Exit, reap and cleanup | 16.076 | 15.400 | +0.676 |
| Check, reconcile and record | 12.399 | 12.833 | -0.434 |
| Hash and terminal journal | 2.323 | 2.306 | +0.018 |
| Fully owned | 345.071 | 305.172 | +39.899 |

The kernel saved 25.890 ms and the rest of the adapter saved 12.427 ms on average. Planning cost an extra 1.674 ms. Directly timed optional construction averaged 2.070 ms on the targets and sits inside planning. The full public gain averaged 39.735 ms, and the owned gain averaged 39.899 ms. Much of the request remains outside the arithmetic. At 0.439 ms on average, the chosen kernel accounts for less than 0.2% of candidate API time. A further reduction in that kernel alone has little room to move the total on these cases.

The API starts immediately before the installed public call and ends immediately after return. The wrapper is API minus controller wall. The supervision residual subtracts worker phase times from the enclosing attempt. It includes worker launch, startup, IPC and cleanup. Adapter host is adapter minus measured kernel time. Controller other is controller wall less the reported controller phases. The stream timer sums component execution times. Contraction uses the native kernel timer. Promedas supplies no comparable split, so its entire adapter remains in `adapter_unsplit_s` in the data.

Ownership starts just before binding after the durable reservation. It ends after terminal record and journal fsync. The subsequent CLOSE event records that time and cannot include its own write. Use `CLOSE.through_terminal_s` for every comparison. The earlier `terminal.json` field `owned_s` supports the conservative charge and excludes that final write. Output copy, serialization, process reaping, exact checks, reconciliation and terminal persistence are included. Both sides followed the same probe and checker. No timing came from historical clocks.

Mean waited child-tree CPU on targets was 317.54 ms for baseline and 275.83 ms for the candidate. Owner CPU through accounting was 31.30 and 29.43 ms, respectively. Target process-tree RSS peaked at 51,138,560 and 50,958,336 bytes, respectively. These are separate resource observations. They do not add to elapsed phases.

## 6. Forecast audit and calibration

Forecast error is quote minus observed API time in milliseconds. MAE means mean absolute error. The candidate executed only the selected quote. The rejected stream comparison uses the paired baseline's actual stream cost. Its quoted common work includes candidate construction, so the paired value is a proxy. Adapter-only errors help isolate the route from that difference.

| Panel | Observation | n | Quoted API | Actual API | Signed error | API MAE | Max abs. | Adapter MAE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all | candidate | 28 | 261.087 | 246.571 | 14.516 | 18.221 | 33.540 | 2.185 |
| all | paired baseline proxy | 28 | 294.854 | 282.988 | 11.866 | 21.808 | 77.361 | 2.486 |
| targets | candidate | 20 | 263.002 | 247.566 | 15.436 | 18.815 | 33.540 | 2.501 |
| targets | paired baseline proxy | 20 | 301.102 | 287.302 | 13.800 | 19.984 | 48.935 | 2.657 |
| other | candidate | 8 | 256.300 | 244.083 | 12.217 | 16.738 | 32.577 | 1.394 |
| other | paired baseline proxy | 8 | 279.233 | 272.204 | 7.030 | 26.370 | 77.361 | 2.058 |

The model predicted savings of 41.827 ms for ALL and 34.372 ms for FOCUSED. Observed median API savings ranged from 28.398 to 47.640 ms. The model predicted the same difference at both strengths within a scope. It prices legacy tree counts before the kernel can omit invariant updates. The measured stream totals differ by strength. Aggregate absolute errors are large compared with the smaller pair differences. The fit supports this finite scheduling decision only.

### Separate diagnostic arm

Freeze A bound the four cases, both routes, response variables and one unweighted nonnegative least-squares procedure. The seed-3901 generator replaces the digest prefix and follows the FM38 conventions. The accepted installed controller supplied both admitted descriptions. The diagnostic hook chose one before plan validation. Its import is inside the diagnostic API clock. The owner generated a raw integer transfer and checked each output after worker exit. All 256 diagnostic publications passed. No calibration call enters the 84-call result.

| ID | Grid | κ | Evidence | Query | Answers | Actual ops | API ms | Owned ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CAL0-stream | 3×6 | 2 | NONE | FOCUSED | 8 | 30,305 | 312.233 | 375.885 |
| CAL0-support | 3×6 | 2 | NONE | FOCUSED | 8 | 1,993 | 235.306 | 286.954 |
| CAL1-support | 4×6 | 8 | CUT | ALL | 40 | 2,610 | 289.488 | 344.217 |
| CAL1-stream | 4×6 | 8 | CUT | ALL | 40 | 4,471 | 228.988 | 283.467 |
| CAL2-stream | 6×6 | 2 | CUT | FOCUSED | 8 | 31,451 | 232.710 | 284.633 |
| CAL2-support | 6×6 | 2 | CUT | FOCUSED | 8 | 3,063 | 250.429 | 306.388 |
| CAL3-support | 6×6 | 8 | NONE | ALL | 72 | 21,201 | 229.581 | 286.466 |
| CAL3-stream | 6×6 | 8 | NONE | ALL | 72 | 39,063,614 | 433.691 | 489.852 |

A single fit job checked the design ranks, nonnegativity and finite phase prices. `FIT.json` contains all feature vectors, observations, coefficients, residuals and receipt hashes. Diagnostic SHA-256 is `16aa15bd82714d91e58bda0f14cb5470808b85cc4008772eb3060bbb62630525`. Fit SHA-256 is `e1d7c2c9dd975e3e59a4a76927885697e751bc7aa7b25dbccdca0af6002bc087`. No FM38 time trained these coefficients. The host regressions have only four samples per method and extrapolate past the calibration sizes. A shared rate for both kernel directions and a fixed startup term are further limits. No feature search, manual adjustment or refitting followed.

## 7. Truth and preservation

Both primary installations answered 1,808/1,808 coordinates, separately. The 32 additional calls supplied 1,920 more. All 5,536 grid publications had positive mass, exact integer truth inside the interval, a valid point and radius within 1/200, and the requested deterministic guarantee. Maximum absolute point error was 1.6981 × 10⁻¹² or less. Maximum radius was 1.4663 × 10⁻¹¹ or less. The controller labels, order, complete inventories and visible outputs were checked with original coordinates. Cross-method grid endpoint equality was unnecessary. No reference entered an inference process.

Each FM38 model, evidence file and explicit question is byte-bound to its original inventory and archive. The 12 exact source references were reused after verifying their archived result hashes, model bindings, positive Z and each numerator sum. All grid checks used exact Fractions. Workers validated the free-coordinate inventory before publication projection. For each attempt the independent schedule replay reconstructed source labels, order, forward and selected reverse work, contexts and numerators, or stream component labels, mass, tree skips and recovery. Measured native counters reconciled in all 80 ordinary grid calls and all eight calibration calls. The per-attempt `work.json` retains every component or bag.

### Four Promedas controls

| Control | Path | Bits | Endpoint ops | Validated | Whole | API s | Owned s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A032-FOCUSED | rare | 284 | 612,474 | 8 | 2 | 1.177 | 1.247 |
| A128-ALL | rare | 292 | 61,872,270 | 32,768 | 16,804 | 40.196 | 42.443 |
| B064-FOCUSED | rare/three | 288 | 40,445,942 | 8 | 2 | 16.757 | 16.873 |
| C096-FOCUSED | rare/three | 288 | 132,843,296 | 8 | 4 | 54.345 | 54.475 |

The original generators recreated the four input triples and matched all hashes. These calls used unchanged portfolios outside the selector. Published arrays, guarantees, query descriptors, paths, precision, visits, arithmetic and endpoint work matched the FM38 and older accepted records. A032 also matched its repair record. The two-method paths preserved prior work before the three-cause continuation.

All 32,792 control points passed the worst-case distance to both ends of the independent historical enclosure, with maximum 0.003154683. The largest candidate radius was 0.002009743. Of those enclosures, 16,812 lie entirely inside the new reported intervals. The remaining 15,980 overlap but are not wholly contained. A point bound against a historical interval does not establish that the new interval contains every point of that interval. No exact-control-truth claim follows.

Grid requests had seed 3801 and 20/22 second API/owner limits. Controls had seed 1701 and 120/122 second limits. All used deterministic mode, epsilon 1/200, delta 0 and 3,072 MiB. The slowest grid API and owned calls took 0.36650 and 0.43370 seconds or less. Controls peaked at 54.3450 and 54.4750 seconds.

## 8. Regression checks and the release hold

The repository README calls for pytest over `tests/`. The full collection included existing planning, structural stream, native recovery, deadline, transport, publication and specialist tests. There was no separate historical performance campaign or migration release run.

| Owned job | Result | Interpretation |
| --- | --- | --- |
| TEST-focused | 26 passed | Initial new checks on estimation, fallback, instructions and public worker outcomes |
| TEST-repository | 4,633 passed, 47 passed subtests, 21 skipped, 3 failed | The full failure record is preserved |
| TEST-base-attribution | 1 passed, 2 failed | Same three nodes on the clean accepted checkout |
| TEST-supplement | 106 passed | Restored eleven required skips, verified changed dispatch and retained stream certificate audit, added two timing checks, rechecked transport |
| Union by class and node name | 4,647 passed, 2 failures, 10 optional skips | The 47 subtests are additional. This is a union of records across the documented revisions. |

The two open nodes are `tests/test_runtime_startup.py::test_worker_timings_survive_success_and_typed_refusal[False]` and `[True]`. At line 78 their equality check omits `query_transport_s`. The accepted worker already emits that timing after commit `bdbf8b83958647e0aca374af59add28f7fe58190`. The same failures occurred on pinned base. The commission only authorized editing an existing expectation for changed dispatch. The two existing assertions therefore remain untouched. Two additional tests include the current field and check the subsequent timing, K, result and publication assertions on both branches. They do not clear the original failures.

The third original failure expected stream on the positive K₂,₃ case. The updated dispatch expectation verifies public identity recovery and injects a first typed refusal on the same question to execute the original stream certificate assertions unweakened. Tests for absent rates, order, mask, units, workspace, deadlines and readmission retain the incumbent. Malformed repeated plans, disordered identities and mismatched tokens are rejected. Strict exact, auto/PAC, forest, zero, nonbinary and higher-arity controls stay outside selection. Neither source arithmetic nor kernel code changed.

Amendment 1 added the base probe. Amendment 2 supplied verified FM35 CBI and H4 assets, the original A and C crossover checkouts and a bounded H4 build, and reserved the supplement. The two amended test owners and original failures are preserved. The ten remaining optional compiler or libDAI nodes match the exact FM35 exclusions. `analysis/TEST_NODES.csv` gives the union and each original outcome. The mandatory check gap alone keeps release on hold.

## 9. Ownership, provenance and stopping point

The serial subreaper reserved the full outer cap before each job and protected 84 slots and 2,248 seconds first. A locked journal records RESERVE, SPAWNED, TERMINAL and CLOSE. Across 97 jobs, the sum of prospective outer caps was 3,534 seconds. Measured time through the terminal journals totaled 305.882 seconds. Debits rounded the pre-journal measurement up and added one second per job, covering every measured closure and totaling 466/4,800 seconds. The eight calibration calls, one fit, four test jobs and 84 evaluation calls stayed within the 100-job limit. See `EFFORT.json` for the four-hour bound including preparation, development, pauses and analysis.

All 97 leaders were reaped. No live registered group, child, forced kill or unresolved ownership remained. The ledger has 95 completed jobs and the two recorded nonzero test exits. The independent receipt pass verified 1,006 job file hashes, all terminal digests, order, cap/debit continuity and all external inventory bindings. Waited child CPU totaled 284.724 seconds and owner CPU 21.309 seconds through job accounting. Process trees peaked at 319,516,672 sampled bytes, or 342,994,944 including the owner. The 6 ms sleep plus scan cost and the 25 ms checking watchdog can miss transient peaks. Summed RSS may double count shared pages. The final close write is outside its own timer.

The published main ref matched `9f300c188aa3d9557f53491803df107b65785a67` at startup. Both independent installed wheels used the same dependency records, Python 3.12.16, Linux x86-64 and one thread per numerical runtime. Interpreter symlink spelling was preserved. Each installation reused a separate byte-verified FM38 cache. Original compiler strings are historical cache keys. The test environment built the four strict kernels anew with Clang 19. All source digests, ordinary binary hashes and strict arithmetic flags matched. Setup failures from trimmed upstream distribution files and intentionally unpackaged repository files remain in setup logs. Wheel/source verification covers 193 base and 195 candidate package files. Environment receipts distinguish copied dependency file hashes from system distribution RECORD hashes.

| Boundary | Commit |
| --- | --- |
| Verified base | `9f300c188aa3d9557f53491803df107b65785a67` |
| Freeze A | `03228702b5a7c482add7f7d6cbee7f5e8066d979` |
| Single production change | `ace7985ee48d9de1029a63057cb689af184870c9` |
| Final candidate and tests | `cd831e3cbda30750c43e9da3cb15eaf0a10d27c6` |
| Freeze B, all evaluation slots | `8adf99e2de16fd742cf90ad771ce8ab339d08c6b` |

The delivery adds reporting only. `PGM_FM39_IDENTITY.json` binds its commit and trees, every boundary, changed paths, package identities and restore checks. `PGM_FM39_MANIFEST.json` binds the incremental bundle, archives, standalone files and every evidence member. `REPRODUCE.md` describes the offline audit. All 708 FM38 archive members were verified against the issued manifest. The execution record is on the [FM39 task Page](https://chatgpt.com/space/page_f284fd2fe8e08191a870b211a43ba053).

**Exact stop.** The planned C096-FOCUSED call closed at slot 97. All 84 scheduled observations were retained. There are zero NOT_RUN rows. No evaluation-driven code changes, replacement measurements or follow-on investigation occurred. The bundle is local, contains a production candidate and awaits the Field Marshal's review.

**Roadmap recommendation.** Broaden the research screen after review. The result demonstrates one useful cost-sensitive change on a contrasting family, with public costs and global work observed. It leaves bidirectional selection on fresh families and harder dense cyclic graphs open. The two historical B32 reference gaps remain separate. Learned construction and unification at scale are later stages. No successor has been started.
