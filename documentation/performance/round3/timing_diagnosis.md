# Archived performance diagnosis for round 3

Read-only analysis of 732 archived cells, 61 exposed tasks, six arms, two repeats. No new timing or inference runs.

No new solver, profiling or timing experiment was run. The published baseline is `a862f8e25ce214f5dbbe66b457e15a349c9004c1`; archived candidate identity is `f14d407f50024ee29c5e8ae6bad52705bc01ec4e`. All 61 inputs are exposed regression data.

## Main finding

The JT gap has three distinct sources: fixed request/worker overhead on very cheap problems, real computation on larger exact problems, and a small set of expensive failed attempts before a successful route. Parsing or planning alone does not explain the broad gap.

Automatic completes 52/61; accepted completes 40/61; JT completes 31/61 in both repeats. On 31 mutual automatic/JT completions, the median task wall ratio is 8.389×. Ratios above one mean PGM is slower.

## Latency regimes

| JT task median | Tasks | Automatic median s | JT median s | Median task ratio | Framework residual median s | Kernel share median |
|---|---:|---:|---:|---:|---:|---:|
| <0.05 s | 9 | 0.2984 | 0.01378 | 13.78 | 0.151 | 0 |
| 0.05–0.5 s | 8 | 1.409 | 0.1677 | 9.988 | 0.1618 | 0.699 |
| 0.5–5 s | 9 | 2.959 | 1.745 | 1.4 | 0.1724 | 0.07284 |
| >=5 s | 5 | 1.868 | 7.613 | 0.2042 | 0.171 | 0 |

Framework residual combines the outer and nested worker wall differences after subtracting recorded top-level inspection/planning/publication. It includes process launch, imports, supervision, IPC, serialization and cleanup; the archive cannot isolate each. It is not a causal startup-only profile.

## Representative mechanisms

| Input | Automatic s | JT s | Inspection s | Native kernel s | Exact DAG arithmetic s | Prior attempts with no publication s |
|---|---:|---:|---:|---:|---:|---:|
| ASIA | 0.1544 | 0.0131 | 0.0004 | 0.0000 | 0.0002 | 0.0000 |
| ALARM | 0.1779 | 0.0129 | 0.0026 | 0.0000 | 0.0061 | 0.0000 |
| ANDES | 1.5746 | 0.0338 | 0.0188 | 0.0000 | 1.2112 | 0.0000 |
| INSURANCE | 0.3716 | 0.0129 | 0.0040 | 0.0000 | 0.1996 | 0.0000 |
| Grids_11 | 6.0133 | 1.9528 | 0.0086 | 5.7536 | 0.0000 | 0.0000 |
| Grids_14 | 5.8957 | 1.7451 | 0.0078 | 5.6682 | 0.0000 | 0.0000 |
| Segmentation_11 | 1.3271 | 0.1582 | 0.0266 | 0.9769 | 0.0000 | 0.0000 |
| Segmentation_12 | 1.3430 | 0.1159 | 0.0263 | 0.9923 | 0.0000 | 0.0000 |
| Segmentation_13 | 3.1396 | 0.1532 | 0.0291 | 2.7746 | 0.0000 | 0.0000 |
| Segmentation_16 | 1.4743 | 0.2611 | 0.0268 | 1.1116 | 0.0000 | 0.0000 |
| CSP_12 | 0.6792 | 0.1981 | 0.0091 | 0.4496 | 0.0000 | 0.0000 |
| ObjectDetection_56 | 6.4695 | 5.8635 | 0.0800 | 5.5686 | 0.0000 | 0.0000 |
| BARLEY | 14.0397 | 1.2920 | 0.2979 | 0.0000 | 0.0000 | 4.7785 |
| MILDEW | 8.7818 | 0.2250 | 0.5897 | 0.0000 | 0.0000 | 4.7056 |
| Pedigree_13 | 15.0612 | 0.1622 | 0.0346 | 0.0134 | 0.0000 | 14.6496 |

Zero component times on block-backed cases mean no structural component timing is available, not that the solver does no work.
10 mutual tasks spend at least half their wall in recorded native kernels: Alchemy_11, CSP_12, Grids_11, Grids_14, ObjectDetection_34, ObjectDetection_56, Segmentation_11, Segmentation_12, Segmentation_13, Segmentation_16. Their summed task-median wall is 35.124s, of which 30.254s is native kernel time. Eliminating imports or reusing a plan cannot remove that term.

BARLEY and MILDEW lose roughly 4.7–4.8s to a structural attempt before the block route succeeds. Pedigree_13 spends roughly 14.6s in block/quotient attempts with zero publications before a structural solve around 0.28s; its native kernel is only around 0.013s. These motivate a later generic reduction/cost policy experiment, not a name-specific exception.

## Family and source-size slices

| Family | Mutual tasks | Median automatic/JT | Automatic median s | Kernel share median |
|---|---:|---:|---:|---:|
| CSP | 1 | 3.428 | 0.6792 | 0.662 |
| DBN | 1 | 0.199 | 1.5150 | 0.000 |
| Grids | 2 | 3.229 | 5.9545 | 0.959 |
| ObjectDetection | 2 | 1.026 | 6.1467 | 0.883 |
| Pedigree | 3 | 0.905 | 0.4587 | 0.073 |
| Promedus | 3 | 0.228 | 0.3788 | 0.000 |
| Segmentation | 4 | 9.988 | 1.4087 | 0.746 |
| bnlearn | 11 | 13.780 | 0.3337 | 0.000 |
| other_external | 4 | 0.802 | 1.6829 | 0.013 |

| Source entries | Mutual tasks | Median automatic/JT | Automatic median s | Inspection median s |
|---|---:|---:|---:|---:|
| <=1000 entries | 5 | 11.51 | 0.1779 | 0.002593 |
| 1001–10000 entries | 19 | 8.389 | 0.691 | 0.02678 |
| 10001–100000 entries | 4 | 1.026 | 3.846 | 0.05157 |
| >100000 entries | 3 | 28.47 | 14.04 | 0.5897 |

These are descriptive slices, not scaling laws. Source size poorly describes induced contraction work: a small input can generate tens of millions of forward/reverse rows. The JSON retains row counts, operation counts, source size, per-repeat phases and outcomes so the relationship is inspectable.

## Recommended single experiment

**Implement a dense mixed-radix odometer with incremental factor projections in the certified native kernel.** Current `cex_kernel.cpp` decodes every dense row with division/remainder across all bag axes, recomputes each input factor projection, and repeats this in reverse recovery. Admit O(axes × inputs) increment/reset metadata; preserve the exact row order and all arithmetic operations, zero provenance, labels, rescaling, sparse behavior, poll cadence and publication semantics. Do not create a volume-sized projection cache.

This change is general and targets the dominant measured term on Grid, Segmentation and several other families. It leaves policy, rates and all case selection unchanged. Source inspection does not measure how many cycles indexing consumes; arithmetic or memory traffic may dominate, so a meaningful speedup is a hypothesis to test rather than a promised result.

Validate the addressing mechanism independently on small dense layouts and retain the existing native correctness/resource controls; compare both passing and failing exposed benchmarks under one frozen configuration. Completion preservation, actual native-time reduction and whole-request time must be reported separately. Cheap-case startup, Fraction-heavy DAG computation and failed-prefix routing remain explicit limitations of this particular change.

## Other source findings

- The public inspector performs lexical scanning and a scope-only min-product forecast, but forwards binding/configuration rather than its order. Structural execution then performs reduction, component discovery and weighted-min-fill/geometry planning. A checked plan handoff is a plausible later improvement, but those orders are not currently equivalent.
- Each attempt has a separate supervisor/worker lifecycle. Each worker parses the exact source once; there is no duplicate exact parse inside a single adapter call. Multiple attempts repeat parsing and launch work.
- The cheap-case floor should be attacked as a lifecycle problem without removing ownership, cancellation, deadline or memory enforcement. It cannot explain the kernel-heavy cases above.

All timings come from the archived packet; phase timers can be nested and must not be summed indiscriminately. End-to-end supervised wall is authoritative. No artifacts in the archived run or engine worktree were modified.
