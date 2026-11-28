# Independent review: performance round 3

**Release recommendation: HOLD.** The optimization is technically qualified and produces material gains, but the frozen historical 52-completion gate fails on BN_13. Its failure is shared by the unchanged baseline; that observation does not waive the declared gate.

The reviewed engine is `23a1136bb9cdeca205e7444e58a4aedbb66f6a65`, compared with `a862f8e25ce214f5dbbe66b457e15a349c9004c1`. Of 141 tracked production files, only `cex_kernel.cpp` changes. The incremental dense-address recurrence preserves the table lookup, traversal and arithmetic order. Charged optional metadata falls back to the original addressing when unavailable and is released before later mandatory allocations. No source correctness blocker was found. Eight differential controls and the full labelled qualification retry passed; the first harness-environment qualification failure remains retained. The actual revision suite count is 31/31.

The independent audit checked the complete 732-cell matrix, 732 unique terminal receipts, 3,791 per-cell artifact hashes, active and archived native identities, all frozen input/source bindings, published inventories, publication timestamps, risk allocations and accepted cleanup records. It recomputed completion sets, same-policy cost flags, material gains and partial-coordinate losses. It found no discrepancy with the frozen release decision. The frozen analyzer separately records zero geometry/JT-exclusion/deterministic-conflict faults over 445,556 published coordinate instances; this review does not claim a second exhaustive rational geometry computation.

| Gate or result | Independent conclusion |
|---|---|
| Full run | 732/732; 4,243.762 supervised seconds |
| Current accepted preservation | PASS; 39 baseline versus 43 candidate |
| Current automatic union preservation | PASS; 51 baseline versus 52 candidate |
| Historical automatic 52 | FAIL; BN_13 missing from both-repeat completion |
| Same-policy overhead | No confirmed flags |
| Partial-coordinate delivery | No per-repeat losses against either own-policy baseline |
| Material end-to-end gain | 11 automatic and 5 accepted task-policy pairs |
| Dense-kernel mechanism | SUPPORTED; all ten tasks comparable in both repeats |
| Median kernel candidate/baseline | 0.3762 and 0.3478 by repeat |

The kernel-mechanism ratios were independently reconstructed from selected component records, matching route sequences, semantic-plan hashes and arithmetic counts, without counting discovery duplicates. The secondary accepted-policy mechanism panel is INCONCLUSIVE because the required kernel telemetry/completion comparability is absent; its end-to-end gains remain separately observed.

BN_13 fails repeat 1 and completes repeat 2 in all four PGM arms. Failed workers return no draw/certificate checkpoint, so the exact cause is unidentified. Automatic repeat-1 work allowances are effectively identical. Prior round-2 automatic completed both repeats; current linkage_13 is a new completion but cannot replace BN_13 in a preservation gate. See `BN13_DIAGNOSIS.md` and its JSON for the raw comparison. No inference was rerun for this diagnosis.

The result does not establish broad libDAI latency dominance. Automatic completes 52 tasks versus JT's 31 both-repeat completions, but on the 31 mutual tasks automatic/JT median wall is 5.274; automatic is faster in both repeats on 8 and slower on 22. All 61 inputs are exposed. JT numerical outputs and BP point estimates have different guarantees, failed comparator cells are censored, and heterogeneous size groups cannot establish asymptotic scaling. The 52 nonzero JT aborts without output and six timed-out JT cells remain failures, never completions or finite speedup denominators.

Keep the candidate and full evidence as a reviewable result. Do not mark the campaign ELIGIBLE, merge under a passing-release label, or rewrite the historical gate after seeing this outcome.
