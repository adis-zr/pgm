# PGM principled adaptation — implementation and qualification report

Frozen implementation: `2d342c14d8647468c0e8dc066b05e517afc94bff`. Published review baseline: `a18e514dbfdf5ea2efcc7ddbd4d240fd8301d79c`.

The dedicated dense throughput panel was deferred. Small dense/cyclic correctness controls remain in the qualification suite. No remote branch, tag or main was changed by this run.

## Decision

Functional qualification **PASS**. External completions: **208/242 candidate versus 199/242 baseline**. Paired gains: **10**; paired losses: **1**. Public output/contract faults: **0**.

The review checkpoint is reproducible and import-verified. **The full Principled Adaptation milestone remains open.** Whole-process resource ownership and several concrete forms of adaptation are demonstrated. Complete-path cost selection still has a concrete counterexample: choosing the largest mini-bucket construction that fits can nearly double time without reducing the measured stream time. The short-budget completion loss and unresolved historical causes also keep regression closure open. This report does not recommend treating all four obligations as satisfied or merging on a performance-preservation claim.

## What changed

The controller now consumes a shared whole-attempt allocation, including paid startup, input binding, planning, numerical work, checking, publication and cleanup. Workers still verify the original query and immutable execution instruction. Unknown runtimes remain explicit unknowns inside a finite envelope, rather than silently becoming zero-cost predictions.

Shared planners now own additional structural discovery, mini-bucket construction admission, recovery inventory and fallback admission, dense response layout, conditional-bound dependency layers, Markov checkpoints and completed-batch admission. Dense-only PAC recovery uses the existing native response mechanism with a bound layout; retired response columns retain every global weight lookup. The quotient recovery path consumes the same resource rules. The public conditional continuation uses exact native rationals and its complete remaining work window.

Support reduction uses the existing hard compute cutoff when it is the first usable structural construction. Its short optional cutoff applies when an incumbent is admitted. A measured batch is priced as a whole batch plus a whole check; one batch observation cannot justify a cheaper shortened batch by ignoring fixed overhead.

| Agreed obligation | Evidence in this round | Remaining limit |
| --- | --- | --- |
| Architectural consolidation | Query-bound instructions, additional shared physical/resource planners, consumer-binding and no-replanning controls; full regression suite passes | Existing mathematical construction planners and frozen reference interfaces remain; see the exact ownership inventory in `documentation/principled-adaptation20/CONTRACTS.md` |
| Complete costs and property-driven choices | Every public attempt has a shared process envelope; recovery alternatives are admitted before optional construction; checkpoint work includes paid setup, burn-in, checking and return | Construction selection still lacks the construction-versus-sampling payback comparison. Several cross-method runtimes remain unknown; structural priorities/rates and exploration rules remain |
| Demonstrated adaptivity | Topology/cardinality, recovery demand, tolerance, confidence and resource controls pass; planning is included in mechanism timings | Controlled/exposed inputs only; no universal runtime or unseen-model scaling claim |
| Regression closure | Initial implementation failures repaired; original negative records retained; controlled support-cut reproduction and identical-prefix work probes supplied | Successful reruns do not identify all historical latency/throughput causes. Those entries remain open |

## Qualification

| Gate | Result |
| --- | --- |
| Full pytest | 3919 passed, 1 warning, 47 subtests passed in 109.70s (0:01:49) |
| Historical controls | 90/90 PORTABLE; zero blocked, failed or timed out |
| Numerical parity with published baseline | IDENTICAL |
| DGP10 controls and independent oracle | PASS |
| Specialist / legacy adapter conformance | 62 passed |
| Clean wheel outside the repository | PASS; all four workers, public API/CLI, native build locations and specialist checks exercised |
| libDAI build qualification | PASS; pinned libDAI 0.3.2 and binary identity checked before scoring |
| Incremental bundle | Independent bare import, tip/ancestry and connectivity verified |

Final qualification was run on the exact delivered implementation commit, not inferred from an inherited pass. The earlier failed qualification and development logs are included. It caught an unsound proportional final-batch cost forecast, two recovery deadline wiring mistakes, obsolete zero-budget shared-recovery fixtures, stale cutoff expectations and a floating timestamp equality assertion. D3/D11 now expire optional dense construction with a genuinely admitted shared fallback; their same-draw, pending-batch and hard-cut assertions remain active. A missing D33 historical pathname was restored from the verified input archive.

## Measured adaptation

| Controlled change | Actual work / measured result |
| --- | --- |
| 16-branch recovery, all question | 48 forward, 48 reverse steps; 14.020 ms median including query/planning, arithmetic and serialized publication |
| 16-branch recovery, single question | 48 forward, 1 reverse steps; 6.346 ms median including query/planning, arithmetic and serialized publication |
| Same four-variable cycle, epsilon=1/10, delta=1/1000 | 4,217 recorded draws; all 8 coordinates; 8.34 ms versus 2103.08 ms for the former checkpoint schedule |
| Same four-variable cycle, epsilon=1/20, delta=1/1000 | 16,868 recorded draws; all 8 coordinates; 9.20 ms versus 2094.11 ms for the former checkpoint schedule |
| Same four-variable cycle, epsilon=1/10, delta=1/1000000 | 6,694 recorded draws; all 8 coordinates; 8.19 ms versus 2094.37 ms for the former checkpoint schedule |
| Cardinality 2, six variables | path: largest product 4 entries, priced work 60; cycle: largest product 8 entries, priced work 112; independently enumerated normalizer contained |
| Cardinality 3, six variables | path: largest product 9 entries, priced work 132; cycle: largest product 27 entries, priced work 357; independently enumerated normalizer contained |
| Named-plan memory allowance 59,528 bytes | Cap 9 selected; finite competitor inventory independently checked against the same named-byte contract |
| Named-plan memory allowance 60,280 bytes | Cap 729 selected; finite competitor inventory independently checked against the same named-byte contract |
| Named-plan memory allowance 69,552 bytes | Cap 729 selected; finite competitor inventory independently checked against the same named-byte contract |

Mechanism timings start with in-memory inputs and exclude interpreter startup, imports, model generation and oracle work. The external CLI campaign charges startup, parsing, supervision and output as well. No warmup or unfavorable timing exclusions were made. The Markov minimum is only the least sufficient first raw checkpoint under the checked gap and fixed prospective risk; it is not a theorem of optimality over all inference methods. Global normalization and positive-mass controls remain active.

The mechanism receipts bind commit `25bb7caef63c00c8a267709f61c74883153f88f9`. The delivered child commit changes documentation, policy-description metadata, a comment and benchmark scope metadata; it does not change the measured mechanism code. Final full qualification and the external campaign both bind the exact delivered tip.

## Public external benchmark

121 exposed tasks: 61 full-marginal and 60 query tasks. PGM has two paired repetitions with fixed seeds and alternating arm order; each libDAI method has one repetition on the identical 121 inputs/query contracts. Existing per-task wall/memory limits are retained. All raw launch, cleanup, binding and publication receipts are included.

| Cohort / arm | Runs | Complete | Converged complete | Wall sum (s) |
| --- | ---: | ---: | ---: | ---: |
| all_marginal/BASELINE | 122 | 108 | 108 | 621.86 |
| all_marginal/CANDIDATE | 122 | 108 | 108 | 647.47 |
| all_marginal/LIBDAI_BP | 61 | 61 | 57 | 55.53 |
| all_marginal/LIBDAI_JT | 61 | 31 | 31 | 153.44 |
| query/BASELINE | 120 | 91 | 91 | 282.66 |
| query/CANDIDATE | 120 | 100 | 100 | 277.73 |
| query/LIBDAI_BP | 60 | 60 | 54 | 25.64 |
| query/LIBDAI_JT | 60 | 27 | 27 | 107.47 |

Among 198 commonly completed pairs, the median candidate/baseline wall ratio is 0.993. There are 3 slower pairs above both 1.25× and +0.1 s, 1 partial-count declines and 1 pairs losing at least one previously returned coordinate. Coordinate-set losses are reported even when net counts rise.

### Paired completion losses

| Task / repetition | Coordinates baseline → candidate | Wall baseline → candidate (s) |
| --- | ---: | ---: |
| fs-07--single2 / 2 | 2 → 0 | 1.195 → 1.333 |

### Partial-count declines

| Task / repetition | Coordinates baseline → candidate | Wall baseline → candidate (s) |
| --- | ---: | ---: |
| fs-07--single2 / 2 | 2 → 0 | 1.195 → 1.333 |

### Slower completed pairs

| Task / repetition | Coordinates baseline → candidate | Wall baseline → candidate (s) |
| --- | ---: | ---: |
| fs-07--single8_loose / 1 | 2 → 2 | 2.569 → 4.872 |
| fs-07--single8_loose / 2 | 2 → 2 | 2.451 → 5.031 |
| HAILFINDER / 2 | 223 → 223 | 0.358 → 0.501 |

### Interpretation of the paired changes

All five distinct gains repeat: blockmap single query at 2 s, three 1jer single-query contracts, and fs-07 small query at 8 s. Full-marginal completions tie at 108/122; query completions increase from 91/120 to 100/120. Published coordinates across all PGM runs increase from 153,260 to 156,443. The one partial-count and coordinate-set decline is the same fs-07 completion loss, not an additional lost case.

For **fs-07 single query at 2 s, repetition 2**, structural paid setup increases from 0.118 to 0.247 s; its numerical structural work remains about 0.064–0.068 s. The remaining block allowance falls from 0.870 to 0.711 s. The candidate then refuses every cap against its construction cutoff, produces no block answers, and exhausts the remaining quotient launch window. This locates the failure chain; it does not identify why process startup increased. No successful repeat is substituted for this lost cell.

For **fs-07 loose single query**, both repetitions select cap 2^24 for the candidate and 2^22 for the baseline. In repetition 1, construction rises from 0.796 to 2.883 s and sampler preparation from 0.231 to 0.576 s; stream time stays near 0.50 s and draws increase from 101,376 to 126,976. The larger plan does not repay its construction cost. This repeats the known defect in complete-path cost selection.

For **HAILFINDER repetition 2**, both arms use reduced native execution with numerical structural time near 0.052 s. Paid setup rises from 0.114 to 0.252 s, accounting for almost all of the 0.143 s total slowdown. The extra time occurs before compute readiness, mainly between plan selection and the supervisor child starting. Its underlying cause remains unresolved. Full phase records and these timestamp decompositions are in NEGATIVE_PHASES.json and SETUP_NEGATIVES.json.

## libDAI comparison

PGM completions satisfy the requested exact/deterministic/PAC contract as applicable. libDAI junction tree is a floating-point exact-inference algorithm without the same outward numerical certificate; BP returns point estimates and convergence is a separate metric. A returned BP vector is not a certified epsilon completion. The table above intentionally reports returned coverage and convergence separately.

The additional comparison uses only timely deterministic/exact PGM enclosures, never PGM PAC intervals or midpoints as exact truth. For each libDAI point x and enclosure [L,U], its error is bracketed by distance(x,[L,U]) and max(|x-L|,|x-U|). These comparisons are conditional on the qualified deterministic enclosure, rather than an independent external-model oracle.

| Method | Compared coordinates | Proven within epsilon | Proven outside epsilon | Ambiguous |
| --- | ---: | ---: | ---: | ---: |
| LIBDAI_JT | 25807 | 25807 | 0 | 0 |
| LIBDAI_BP | 73285 | 56120 | 17084 | 81 |

BP has at least one demonstrated error beyond the requested epsilon on 53 compared task cells; 48 of those reported convergence. These are overlapping full/query tasks, not 53 distinct models. The comparison covers only coordinates for which PGM produced deterministic enclosures, so it is not an accuracy estimate for all external outputs.

| Same-input first-repetition timing | Common returned completions | Median PGM / comparator wall ratio |
| --- | ---: | ---: |
| LIBDAI_JT | 58 | 1.816 |
| LIBDAI_BP | 105 | 25.003 |

These timing ratios compare returned outputs with different guarantees and do not assert equivalent certified accuracy.

## Earlier negative observations: no silent waivers

The original four partial declines and eight slow pairs are preserved in `results/CAUSAL_LEDGER.json` with their phase records and links to the new controls. They are not replaced by a fresh benchmark aggregate.

- **blockmap:** injecting 0.15 s into construction with a 0.1 s optional cut reproduces baseline refusal. The candidate completes using the existing allocated hard window. This isolates the cutoff/admitted-incumbent error.
- **1aie and 1jer:** the old deterministic continuation stopped at two seconds regardless of the finite required dependency work. That cap is removed in favor of the remaining complete work envelope. Exact native/reference arithmetic probes retain the same operation counts and boxes. The old throughput difference within two seconds is not recoverable from those records alone.
- **CSP_13 forced recovery:** both current arms complete 258/258 on both seeds under the injected construction cutoff. Candidate completion is about 11.8 s in these component controls. The earlier 257/258 observation remains recorded; a successful rerun alone does not establish its original timing cause.
- **fs-07:** the old records identify an actual plan change: cap 2^22 with 16 splits became cap 2^24 with 13 splits when a different paid rate observation crossed the construction-fit threshold. Construction rose from 1.402 to 5.538 s, while draws barely changed (467,968 to 464,896). The same mechanism recurs on the current single-query replay. The inherited largest-fitting-cap rule does not compare complete construction-plus-sampling cost. Its ownership is consolidated, but that selection defect remains open.
- **Fixed-work controls on fs-07, BN_12, ObjectDetection_24 and ObjectDetection_30:** two alternating comparisons per arm complete the same 102,400-draw prefix. State and response hashes match; the native weight path can differ at rounding level, so weight hashes are not claimed identical. CPU, phase, fault and context-switch observations are retained. This isolates comparable work in the present environment, not the unrecorded host state of the earlier run.
- **Other historical slow pairs:** remain causally unresolved where no decisive old CPU/counter evidence exists. They are not classified as harmless timing noise.
- **Dedicated dense panel:** earlier 64/96 → 63/96 and the 128 → 0 coordinate loss with radius 0.00541366 against 0.005 remain deferred and unresolved. No new dense throughput claim is made.

## Reproduction and delivery

Bundle: `PGM_principled_adaptation20_2d342c1.bundle` (44,647 bytes, 5 commits). SHA-256: `438c508754319ba5e4f83a943ca7edcb167cdef5bf3585c157a56f23ad06f2dd`. Ref: `refs/heads/research/principled-adaptation20`. The baseline object is required; the bundle deliberately excludes the existing repository history and datasets.

The evidence archive contains the frozen schedules, input material needed by the campaigns/controls, raw failures and final qualification logs, all benchmark cells, independent mechanism outputs, toolchain identities, reproduction notes and analysis scripts. The source bundle carries the implementation, regression tests, protocol and mathematical/ownership note. The Claude prompt updates only the review branch with a non-force fast-forward; it does not merge main.

Both PGM arms used Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, gmpy2 2.3.2 and clang 21.1.5 with one numerical-library thread. libDAI 0.3.2 was built and independently qualified from pinned source. This is a fresh paired comparison on this environment; earlier timings from a different compiler/host are historical observations, not a same-host speed baseline.
