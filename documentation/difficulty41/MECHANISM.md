# Why a small query can still hit a large limit

This is a source derivation for the unchanged FM40 engine. The observations and their scope belong in [REPORT.md](REPORT.md). [work.py](../../research/difficulty41/work.py) reads raw factors and returned plans without importing the engine. It keeps one record per attempt. No independent reference is used to reconstruct the plan.

## Which choice is available?

Every ladder graph has a spanning alternating cycle. Both binary states have positive weight everywhere. A support check cannot remove a state or replace a pair by a bijection. The extra within-left edge makes a triangle, so the odd control fails two-coloring. This removes the bipartite comparison even if the same elimination order remains inexpensive. It need not prevent an ordinary answer. All original factors remain in the positive-mass obligation.

[Inspection](../../src/pgm/planning/features.py) builds a min-product order and can try weighted min-fill for at most the lesser of 0.5 seconds, the incumbent's scheduling units divided by 20 million, and the remaining search window. It keeps a candidate that fits the search memory allowance and improves the lexicographic pair of units and estimated bytes. A timed-out search can therefore retain a different order. Compare both forecasts and the order actually used. Neither order establishes optimal treewidth.

[Legacy dispatch](../../src/pgm/policies/experimental.py) tests full stream work first on these cyclic graphs, then affordable contraction. [Automatic dispatch](../../src/pgm/policies/automatic.py) also considers query-projected streaming against its structural compute share. The pairwise comparison requires a stream-first incumbent on eligible deterministic requests. Absent that incumbent, a legacy contraction may still run. If both initial routes are unaffordable, inspect the downstream block, quotient and structural instructions and their actual outcomes. A veto on one representation alone cannot explain the final coverage.

The [two-route selector](../../src/pgm/planning/pairwise.py) has at most 5 ms, 1% of remaining time and a 2 MiB workspace limit. It checks order, masks, both schedules, memory and the first route's remaining price after construction. A failed comparison retains the legacy list. A diagnostic ranking can therefore be unavailable even when preliminary quotes exist. The old list can also independently supply the requested first instruction. Only an actual, validated first-route completion supports a companion time.

The [fixed rates](../../src/pgm/planning/pairwise_rates.py) charge common startup, planning and cleanup, worker parse and output, plus method-specific preparation and enclosure. The kernel parts use about 169.07 ns per contraction row and 1.570 ns per legacy stream add or multiply. Global and recovery units within a kernel get the same rate. Paid controller time and an API shell estimate enter the total API prediction. A fitted quote, a scheduling admission and an observed duration answer different questions.

## Contraction grows with induced width

Assign each source to its first free variable in the proposed order. Eliminating a bucket sends its message to the earliest remaining variable in the separator. With binary separator size d, its bag has B = 2^(d + 1) rows. The largest d is the order's width. Let F sum B over all buckets, R sum B over the closure of demanded variables along these consumer links, M be the largest B, T the number of source entries, and n the number of variables. For these empty-evidence models T = 2n + 4E with E edges. The planner's two tests use

- Scheduling units equal to ceil((F + R) / 2). Full recovery has R = F.
- Estimated bytes equal to 10(F/2 + T + 3M) + 2^26 + 2400n. The memory estimate retains the full forward representation for both scopes.

The estimate follows from one binary output per two bag rows and maximum output volume M/2. Width 26 or above alone suffices to exceed 3 GiB since 30 × 2^27 already exceeds that budget. A smaller width can also fail through F. These are properties of an estimate for a particular order. An actual memory stop requires separate allocation or process evidence.

[Launch](../../src/pgm/runtime/attempts.py) and the [worker](../../src/pgm/algorithms/structural/native_exact.py) recheck the native instruction against remaining compute and memory. Each [structural envelope](../../src/pgm/runtime/envelope.py) leaves time for worker and controller returns, separately from the public publication reserve. Each reserve has a 150 ms ceiling and is capped at 10% of its local window. Thus 20 million units/s times 20 s is only a necessary upper bound. `native_over_work` and `stream_over_work` flag breaches even of this generous 400-million-unit ceiling. A false flag does not show that launch succeeded.

The [contraction kernel](../../src/pgm/algorithms/structural/cex_kernel.cpp) has k positive inputs in a bucket. Each forward row takes one addition and k − 1 multiplies. Two root scans contribute two multiplies per root. A demanded root needs one exclusion multiply. Each reverse row with h demanded message children and a numerator flag q takes h + q additions and 2(k − 1) + 2h + q multiplies. For the historical CUT grid the observed unit roots are counted separately. These formulas explain why two orders or scopes with similar row counts can cost different amounts.

The checker compares full executed counters only on a completed identity schedule with its certificate, instruction, order, source and binary identities. A refused identity execution can return counters through [the executor](../../src/pgm/algorithms/structural/cex_executor.py). Separate prefix fields retain those counters, check them against the full schedule's upper limits and check logical clearance. Planned work never fills a missing physical counter.

## Streaming grows with the conditioned side

For the balanced graphs let L = 2^m, u = ceil(log₂ m) and v = ceil(log₂(m + 1)). The [stream cost model](../../src/pgm/planning/stream_cost.py) charges tree initialization and every Gray transition, then all independent-state sums, prefixes and normalization. Its global add-plus-multiply count is

    G = (2^u − 1) + 2m(2^v − 1) + (L − 1)(u + 2mv) + L(2m + 1).

A conditioned target costs L/2 additions. An independent target costs L additions and 2L multiplies. The full path also uses mL suffix multiplies. FOCUSED selects two variables on each side including the first independent position, and uses (m − 1)L suffix multiplies. Recovery is therefore H = (9m/2)L for ALL and H = (m + 6)L for FOCUSED. The global term is unchanged. The legacy scheduling units are 2mL for ALL, scaled for FOCUSED by (G + H) / (G + (9m/2)L) and rounded up. The inspected `stream_work` field uses yet another convention and is unsuitable for this admission comparison.

At m = 24 the full charge is 805,306,368 units. Here G = 294L + 1,274. Even an empty recovery mask would retain more than 294/402 of the full charge, already above 400 million units. Neither density can pass this initial stream work test, even with no setup cost. This arithmetic alone says nothing about how long an unadmitted stream would physically take. An initial veto also does not rule out a later general structural attempt.

The [stream kernel](../../src/pgm/algorithms/structural/stream_kernel.cpp) can omit updates for identical leaves. Axis i in the sorted conditioned side flips 2^(m − 1 − i) times, since its transition index has exactly i trailing zero bits. Every missing cross edge omits two tree updates per flip and each equal unary omits one. Present XOR factors vary in both independent states. Each omitted unary update saves u multiplies and each omitted pair update saves v. The checker reconstructs those savings from the raw integer tables and degrees on these bipartite cases. It checks the update counts, global mass, variable mapping, configuration count, requested recovery, adds and multiplies against [the native wrapper](../../src/pgm/algorithms/structural/stream_float.py). Recognition, allocation, indexing, polling and transport still consume time. The floating-point wrapper can encounter a range limit and fall back internally to exact arithmetic. An internal fallback is a separate outcome for route comparisons.

## Reading a failure

Trace the first unavailable or rejected instruction, then the consumed attempts through final publication. Preserve a computation deadline separately from any earlier memory or work forecast. A large forecast does not measure resident memory, and sampled process-tree RSS can double-count shared pages or miss a transient peak. The allocator peak measures a narrower quantity. A width or arithmetic-range refusal needs its own returned reason. Positive integer factors establish mathematical positivity without guaranteeing that a floating representation will remain in range. A missing external reference affects validation only.

The historical Promedas portfolio uses MPFR endpoint operations and precision, with its own plan fingerprint. Those units, the independent integer solver's work, floating-point adds and multiplies, bucket rows, configurations and elapsed seconds remain separate throughout.
