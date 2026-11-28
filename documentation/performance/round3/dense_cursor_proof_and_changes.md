# Dense incremental addressing: proof and changes

Source scope: only `src/pgm/algorithms/structural/cex_kernel.cpp`; controls in `tests/test_dense_cursor_kernel.py`. Parent kernel: a862f8e25ce214f5dbbe66b457e15a349c9004c1, source SHA256 612239cd982332d60f35ab7ed677d63ce0aca4fcf2aeb3152105dcde960bc104. The source edit changes only dense input addressing and its optional metadata. Plan format 2, exported production ABI, counter layout, arithmetic checks, labels, source conversion, sparse support join, elimination/source order and publication are unchanged. Schedule ID changes truthfully to v1.5-dense-incremental-addressing.

## Index invariant

Let d[a] be the bag's mixed-radix digits, in the existing order with eliminated variable last. Let s[a,j] be the input j table stride of variable a, or zero when absent. Its previous lookup index is i[j] = sum_a d[a] s[a,j], including arbitrary original source axis order. The cursor starts at all-zero digits and indices.

When advancing to the next row, let a be the first digit from the right that does not wrap. All t>a wrap from card[t]-1 to zero and digit a increases by one. Therefore

Delta[a,j] = s[a,j] - sum_{t>a} (card[t]-1) s[t,j].

Adding Delta[a,j] to the current index gives exactly the old rel_index result for the next digits. The constructor computes these deltas by a checked suffix sum. The next index lies in [0, input.vol), so the update cannot overflow a signed 64-bit integer when the checked volume is at most 2^62. Advance is called only when another row exists, preventing the final carry from walking before digit zero. Cardinality-one axes wrap with zero reset cost and are included in the same argument.

The dense loops retain their original lexicographic order. Every row advances the cursor, even if the forward product short-circuits at an exact zero, or the reverse context is zero. Neither input factor order nor the floating operations that consume those inputs change. Every numerator mantissa, exponent and label, the normalizer triple, arithmetic counter, and final enclosure should consequently be bit-identical to the pinned parent on the same successful plan. Deadline decisions may occur earlier in the added constructor work, which is polled; timestamps and resource counters are not claimed identical.

## Optional memory policy

One charged vector contains k indices plus axes*k deltas: exactly 8*k*(axes+1) requested bytes. Its size is overflow checked. All old mandatory dense traversal allocations occur first. If the vector does not fit current ledger headroom, no allocation is attempted and the original addressing path executes. std::bad_alloc during this optional allocation also selects the old path; the charged allocator changes its live-byte ledger only after successful operator new.

No heap allocation occurs during dense traversal. The vector is destroyed/released before rescaling, next-bucket propagation, or later mandatory allocations. Thus a cap which admits the old traversal cannot be made to refuse a later mandatory allocation by retained optional cursor data: the cursor either fits only within already available headroom or is not used. Optional size/arithmetic overflow similarly declines the optimization. Sparse traversal never creates cursor metadata.

The old per-row/per-separator polling remains. The added constructor polls once per axis/input pair, so its O(axes*inputs*scope-width) setup has a bounded poll gap (scope width is at most 60; bag width at most 62). Cursor advancement performs at most 62 digit steps and k integer updates, replacing the old at-most-62 digit divisions plus k scope dot products. No existing numerical/domain/environment check is removed.

## Differential controls and executed result

The pytest fixture builds the pinned parent source, production candidate, and a candidate with test-only cursor counters/allocation-failure injection. A caller can supply PGM_CURSOR_BASELINE_LIBRARY to reuse an already qualified parent binary. All builds use the unchanged strict-FP flags. No production ABI counter is added.

- Raw native N bytes, numerator exponents/labels, Z bytes/metadata, and all arithmetic/support counters compared exactly.
- Heterogeneous cards, cardinality one, permuted factor axes, exact zeros and zero reverse contexts.
- Disconnected scalar roots, factorless variables, evidence slicing, and canceled scalar factors.
- Sparse source path and independent exact enumeration of tiny original-model probabilities.
- Instrumented witness that the optimized path actually executes.
- Tight cap equal to the pinned parent's measured native peak: explicit cursor fallback, successful identical outputs, and zero retained bytes.
- Forced optional bad_alloc: old-path outputs and original peak retained, ledger empty.
- Expired request, expiry inside cursor setup (direct test wrapper with >4096 setup units), low native cap, volume overflow and zero-evidence typed outcomes.

Executed serially after parent authorization: 8/8 controls passed under the pinned strict-FP toolchain. The first supervised launch skipped 8/8 because CXX was absent from PATH; it was retained and is not qualification. After sourcing layout_migration_toolchain/env.sh and using a fresh external native cache, the second launch built parent/candidate/instrumented libraries and passed all controls. Both receipts, exact commands, source and binary hashes are retained in dense_cursor_controls_01/, dense_cursor_controls_02/, and dense_cursor_controls_summary.json. Supervised charge across both launches: 5.810991 s. These are correctness controls, not a latency benchmark.
