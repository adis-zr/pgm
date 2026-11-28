# Read-only solver diagnosis for performance round 3

Baseline inspected: `a862f8e25ce214f5dbbe66b457e15a349c9004c1`, checkout `/workspace/scratch/226d1e4428b0/pgm-performance-round3`. Evidence: archived `performance_run_2/CELLS.json`, raw result files and `REPORT.md`. No solver timing, native build, inference, or production edit was performed for this diagnosis. Existing timing evidence is phase-level, not a CPU profile; the proposed hot-loop attribution remains a hypothesis.

## Recommendation

First probe a compiled incremental index cursor for **dense native contraction and its reverse pass**, preserving the existing elimination order, every floating-point operation and its order, error labels, rescaling, and publication checks. The kernel currently decodes every bag row with integer division/modulus for every axis, then recomputes each input's projected table index by a scope-length dot product. It repeats this in forward and reverse. A mixed-radix cursor reduces this indexing work without changing the inference algorithm or certificate. It benefits both the direct structural route and the accepted block route's native cross-check.

This is the strongest bounded engineering hypothesis justified by the current automatic arm's evidence. It is not a new inference-power claim, and no speedup factor is established yet. Do not remove the accepted independent cross-check as a performance patch: that changes an established acceptance condition, and would not target the automatic arm's remaining grid/segmentation bottleneck anyway.

## What the archived measurements establish

Representative first-repeat PGM_AUTOMATIC structural executions:

| Task | Supervised wall (s) | Native total (s) | Native kernel (s) | Lowering (s) | Forward rows = reverse rows | Dense / sparse buckets |
|---|---:|---:|---:|---:|---:|---:|
| Segmentation_11 | 1.339 | 1.021 | 0.977 | 0.0317 | 4,888,974 | 227 / 0 |
| Segmentation_12 | 1.336 | 1.033 | 0.989 | 0.0313 | 4,924,702 | 228 / 0 |
| Segmentation_13 | 3.114 | 2.795 | 2.751 | 0.0308 | 12,931,614 | 233 / 0 |
| Segmentation_16 | 1.479 | 1.155 | 1.112 | 0.0308 | 5,810,526 | 230 / 0 |
| Grids_11 | 6.063 | 5.801 | 5.782 | 0.0120 | 27,600,958 | 100 / 0 |
| Grids_14 | 5.866 | 5.657 | 5.638 | 0.0112 | 27,600,958 | 100 / 0 |

These are actual executed component counters, not the public API's earlier scope forecast. Kernel time is 95–99.7% of the native operation on these tasks. The grids execute 424,054,181 checked multiplications and 82,802,842 additions each. Indexing is substantial additional work; phase timings do not separate it from those required arithmetic checks. Native planning takes only about 0.02–0.06 s on this group. The actual weighted-fill native plan differs substantially from the API's min-product admission forecast; do not confuse the latter's larger volume with executed work.

The accepted block route has a different bottleneck: it performs exact-integer partial VE, converts retained tables/trace to certified binary64, runs a forward/reverse separator calculation and interior recovery, then independently runs the native separator calculation again. Examples:

| Task | Accepted worker (s) | Cross-check (s) | Cross-check kernel (s) | Same-round JT wall (s) |
|---|---:|---:|---:|---:|
| BARLEY | 8.645 | 5.640 | 1.493 | 1.084 |
| DIABETES | 14.498 | 5.347 | 0.261 | 0.610 |
| Grids_11 | 14.592 | 11.942 | 8.391 | 1.892 |
| Grids_14 | 18.244 | 13.859 | 8.439 | 1.596 |
| Segmentation_11 | 7.847 | 5.103 | 2.995 | 0.179 |
| Segmentation_12 | 16.300 | 11.431 | 7.792 | 0.116 |
| Segmentation_16 | 12.327 | 9.246 | 4.733 | 0.221 |

Across the 12 exact-route completions with cross-check records in repeat 1, the cross-check occupies roughly 36–82% of worker time (DIABETES is the 36% case). BARLEY/DIABETES also expose a separate host lowering/conversion cost, because exact contracted block entries carry large integers: the cross-check's measured non-kernel remainder is 4.15/5.09 s. The model construction preceding the cross-check's own internal timer is additional, so that timer does not account for all cross-check overhead.

Automatic already selects the direct structural route for the segmentation tasks. DIABETES still completes through block; BARLEY spends 4.78 s in a refused structural attempt before block completes. These are future schedule/representation investigations, not reasons to tune this cursor by benchmark identity.

## Concrete implementation sketch

Relevant source sites:

- `src/pgm/algorithms/structural/cex_kernel.cpp:147`: `rel_index`, projected-index dot product.
- `cex_kernel.cpp:149`: `digits`, per-axis division/modulus.
- `cex_kernel.cpp:203–211`: dense forward enumeration.
- `cex_kernel.cpp:280–296`: reverse enumeration and projected lookups.
- `src/pgm/algorithms/block/integrated.py:913`: native separator cross-check.
- `integrated.py:1143–1262`: integer contraction, certified floating contraction/recovery, then cross-check.
- `src/pgm/algorithms/block/blockres.py:67,98`: partial integer VE and retained-variable replay.

For a bag with digits `d_a`, input relation j has index

`i_j(d) = sum_a d_a * s[j,a]`,

where `s[j,a]` is its source stride for the matching variable, or zero when absent. Precompute checked increments and reset decrements from the **actual relation axis order**, rather than assuming sorted source axes. Maintain the bag digits and each input index while visiting the same mixed-radix lexicographic row sequence as today. A non-carry increment changes `i_j` by `s[j,a]`; a wrapped digit changes it by `-(card[a]-1)*s[j,a]`. Thus, by induction, every lookup is identical to `rel_index` on the current `digits` output.

For the first implementation, use a separator cursor plus per-input eliminated-variable stride: for each separator row compute/maintain `base_j`, then address `base_j + x * stride_j` for x = 0..card[v]-1. This immediately removes per-row divisions and scope dot products while making the existing separator-major/x-minor evaluation order explicit. The reverse pass may use the same nested row order; read the context using the unchanged separator row index, and use x directly for the numerator coordinate. A sparse bucket should retain the existing support-join/index path initially.

An even smaller first probe may replace only `digits` by an odometer while retaining `rel_index`, to quantify the division component separately. Then test projected-index increments as an independent ablation. Both are generic by physical bucket representation; no model names, input hashes, benchmark families, or learned outcome thresholds belong in admission.

Cursor storage must remain O(total input scope size + bag width + number of inputs), charged through the native allocator. Never cache an O(bag volume × number of inputs) index matrix. Construction loops need deadline polls. Preserve the current sparse fallback and all checked arithmetic primitives.

## Correctness and resource requirements

1. Identical original bag order, input order, source axis order, evidence slice, and source dense/sparse representation. Include nonbinary heterogeneous cards and deliberately permuted factor scopes in differential controls.
2. Identical values passed to each existing `mul` and `add`, in the same order. No division-based reverse product, reassociation, FMA, fast-math, zero-check omission, or relaxed normality condition. The existing error proof and exact enclosure can then be reused.
3. Compare the unnormalized native outputs: all numerator mantissas/exponents/labels, normalizer triple, final intervals/points and arithmetic counters bit-for-bit. Wall time, poll timing, physical source hash, and resource allocation counts may differ; label arithmetic and semantic plan identity must not.
4. All source/memory/volume checks remain. Check strides/reset products before use; handle cardinality-one axes, scalar roots, disconnected components, factors with exact zeros, all-zero evidence, reversed source axes, and multiple messages. Cursor invariants must hold even when a row exits early at a zero factor or zero reverse context.
5. Do not postpone deadline polling by a larger unbounded block. Keep equal or tighter work-poll cadence, including cursor preparation and long carry chains. Ensure typed MEMORY/DEADLINE/RANGE refusals and no late output are unchanged in meaning.
6. Charge cursor storage before allocation and test a cap admitting the former path but refusing the additional cursor storage; either refuse explicitly or use the original path after releasing the cursor charge. Do not silently weaken the memory contract.
7. Update the kernel schedule identity/source manifest, preserve strict FP flags, and retain the old native kernel as the differential reference. Existing source-derived cache identities must force a new binary.

## Minimal probe and decision

The next authorized timing probe should consist of:

- Tiny exact differential fixtures first, emphasizing arbitrary axis order, three unequal cardinalities, zeros, disconnected roots, and memory/deadline controls.
- A synthetic dense all-positive chain of bags with fixed elimination order; vary width while holding the mathematical law/operation order fixed. Collect old/new native outputs and counters plus CPU profile or instruction-level evidence if available. Include small bags to measure cursor setup cost.
- Two representative archived exact tasks whose kernel actually dominates (one grid, one segmentation), one host-heavy case (DIABETES), and one cheap completion. Run identical original tasks/contracts/order with only the kernel implementation changed; no retuning. Keep both repeats and retained raw native diagnostics.

Proceed to the full passing/failing regression only if the fixed-work probe gives a meaningful end-to-end improvement, bitwise native equality holds, and setup does not regress the cheap case. If it fails, stop this idea rather than modifying the certificate. A likely next hypothesis would be a better **bounded, generic** elimination-order portfolio priced by checked physical work; it can reduce bag-row counts, while a cursor cannot. That is a distinct experiment with possible memory and scheduling effects.

Do not promise parity with JT: the existing checked multiplication/addition/rescaling operations and all-singleton reverse propagation remain real costs. The current evidence justifies removing redundant integer indexing before changing those proof-bearing operations.
