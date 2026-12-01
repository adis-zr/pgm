# Recovery preparation without unused container work

Status at proposal freeze: **statically reviewed; execution pending**. Baseline
`95fae1a759cdc1429b827fdc23d74bdd822a893b` remains the source of its earlier
results. This proposal changes four expressions in `block/integrated.py`:

| Expression | Change and condition |
| --- | --- |
| Inner FT snapshot construction | `tuple(map(conv, snap))` replaces the private list; the outer list, every conversion call and FT occurrence order remain. |
| Optional dense output order | Stable descending `step_of` ranks replace the count of greater ranks. |
| Incumbent dense replay order | The same rank replacement preserves the original output/replay order and stable ties. |
| Dense Q allocation admission | After optional preparation and retained-byte checks, skip allocation when the unchanged `cdead` has already expired. |

All snapshot consumers read/index/iterate; replay builds its own mutable list.
Unchanged plan preparation still freezes its outer inventory and defensively
copies external list snapshots. It reuses exact builtin inner tuples, omitting
repeated reference-container copies. FT objects and numerical arrays remain
borrowed and mutable: complete input hashes, value/range/positivity validation
and materialization entry/precommit rechecks remain mandatory. Metadata charges
and owner cleanup do not change. Tuple identity is no support or rank proof.

For any two present integer ranks, a higher rank has a smaller greater-rank
count; equal ranks have equal counts. Stable ascending counts and stable
descending ranks therefore give the same order. Production ranks come from
`enumerate(trace)`. Each key pass changes from `2*k*k` rank reads, `k*k`
comparisons and `k` temporary lists to `k` reads; sorting itself remains.

The initial tuple construction uses a temporary map iterator. Compile-only
inspection on Python 3.12 finds no added solve closure cells; removing the sort
lambdas removes the `interior` and `step_of` cells. No general initial-allocation
or time advantage is inferred from this representation change.

A fitting, open dense path pays one extra monotonic-clock read before allocation.
If already expired, that read replaces the old first-target expiry check and
omits an unusable allocation/zeroing/order pass. The original shared fallback
retains all demanded interiors and its hard deadline. Expiry between the new
read and allocation still reaches the unchanged per-target guard. The proposal
may avoid a MemoryError from an already-expired allocation; live-window
allocation failure and retained-byte refusals remain. It never reopens a window,
extends a deadline, or derives positive global mass from omitted work.

Full source conversion and global forward/root work precede the new boundary.
Query/source binding, scalar mass, certificate arithmetic, risk inventory and
atomic publication remain. Internal container identity, allocation failures and
real-time prefixes may change; no RSS, elapsed-time, coverage-preservation or
historical-regression-repair result is claimed.

The focused controls authenticate the full frozen source and bind its actual
recovery dependency. They inspect repeated real-plan snapshot identity and FT
mutation refusal; count both actual sort keys; compare fixed-prefix RNG states,
responses, output columns, certificates and global mass; intercept Q allocation
before/at/after cutoff; account for the extra clock; and retain ordinary resource,
binding, unrequested source/range, zero-mass and hard-expiry refusals. Independent
rational enumeration remains the small-model truth check. Their execution and
the unchanged external/dense comparisons must be recorded separately.

The final arithmetic declaration repins only the existing integrated caller.
Its 39 source paths, 31 pins, jobs, comparator/oracle code and numerical gates
remain unchanged. Earlier first outcomes stay bound to their original source.
