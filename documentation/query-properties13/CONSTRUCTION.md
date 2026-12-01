# Bounded optional construction and exact recovery ownership

The recovery bucket compiler is optional symbolic work. Its local allowance is
`min(0.15, max(0, remaining_outer_seconds) / 10)`, the existing publication-reserve
policy. These constants were reused without fitting to graph families or timings.
The small pure formula is kept in the algorithm layer to avoid importing runtime
machinery; a deterministic test checks equality with the runtime policy.

The allowance begins before the compiler import. Every compiler guard checks the
unchanged outer deadline first. Local allowance exhaustion returns a distinct
`CONSTRUCTION_ALLOWANCE` record and executes the established recovery arithmetic.
Outer expiry, including a compiler `DEADLINE` refusal, remains terminal. The guard
is cooperative: it does not promise to interrupt a Python import or individual
operation at an exact wall-clock instant. No numerical operator, normalizer,
positive-mass requirement, enclosure, or final publication check changes.

Exact block recovery uses one bucket tape per call and returns numerical factors,
not that tape. Subsequent calls now subtract only compact records that are actually
retained, instead of summing reservations for tapes that have been freed. The
existing record limit remains 16; exact records also must fit the remaining metadata
headroom. Their charge traverses owned Python objects with `sys.getsizeof`, counting
aliases once within each record and conservatively again across records, plus a
fixed list-slot/container allowance. This estimates retained diagnostic objects;
it is not an RSS measurement. PAC keeps its tapes on `SharedBlock` objects, so its
cumulative tape reservation is unchanged.

Exact diagnostic fields distinguish these quantities:

| Field | Meaning |
| --- | --- |
| `exact_recovery_program_bytes_reserved` | Peak temporary reservation of a single tape; previously incorrectly cumulative |
| `exact_recovery_program_bytes_constructed` | Sum of tape reservations across completed construction attempts |
| `exact_recovery_retained_record_bytes` | Estimate for compact records actually retained |
| `exact_recovery_metadata_peak_bytes` | Peak temporary tape reservation plus already retained records, or final retained records |

The existing integer block constructor uses a local `cdead` inside the outer
deadline. Only exceptions raised directly by `BR.contract` with phase `contract`,
or by constant-block `BR.recover_query_table` with phase `recover`, can produce
`LOCAL_CONSTRUCTION_LIMIT`. The catch verifies `cdead <= now < outer_deadline` and
an empty committed answer set. Its evidence record contains the local phase,
source phase, construction cutoff relative to solve entry, and positive remaining
outer time. It has no mass witness and publishes no rows, including pending exact
factorless or constant-block rows. Other recovery contexts, unknown exceptions,
early exceptions, and actual outer expiry remain terminal `DEADLINE` outcomes.
The query adapter separately verifies the evidence and its current compute clock
before permitting another route.

`tests/test_query_properties13_construction.py` controls the clocks and conservative
tape reservations to exercise local fallback, hard expiry, both precise legacy
construction boundaries, excluded/unknown phases, bounded record retention, and
sequential tape release. Real exact/PAC arithmetic is compared across optional
compiler fallback; exact results are also checked against original-factor rational
enumeration. Existing shared-computation tests continue to cover incomplete exact
work, global mass, zeros, and demanded reverse execution. None of these changes
promotes sampled support, numerical rank estimates, or prior assumptions to exact
model properties.
