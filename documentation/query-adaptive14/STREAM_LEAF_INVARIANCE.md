# Static binary-axis representation invariance in the native stream

This prospective repair keeps the frozen legacy four-counter `stream_run` and
seven-counter `stream_run_query` symbols unchanged. Additive
`stream_run_invariant` and `stream_run_query_invariant` symbols take the same
arguments, followed by an unsigned 64-bit `schedule_byte_cap`. They return
12 and 15 counters respectively: the original actual-operation counters,
followed by `leaf_schedule_comparisons`, `leaf_schedule_invariant`,
`leaf_schedule_varying`, `omitted_tree_updates`, `omitted_tree_mults`,
`dense_axis_flips`, `sparse_axis_flips`, and `leaf_schedule_complete`.

Python `solve(..., invariant_updates=True)` uses the new symbols; the option
must be a builtin Boolean. Explicit `False` retains the old native reference.
Source recognition, exact gauge conversion and conversion-error checks still
read every original entry. This is not an exact-factor independence test,
support reduction, rank assertion, sample assumption, or skipped assignment.
Distinct exact entries can round to identical binary64 values and still each
satisfy their independently checked source exponent-one enclosure.

Before any optional schedule allocation, checked unsigned arithmetic admits
`4096 + 16*(m+1) + 8*m*n` bytes for offsets, unary flags, ordered pair-tree IDs,
vector bookkeeping and added counters. This is added to the original native
allocation bound under its unchanged 512-MiB limit. If the original allocation
fits but this addition does not, Python records `LOCAL_MEMORY` and calls the
old entrypoint. The new raw ABI independently checks dimensions, index/count
arithmetic, the passed cap and the same total limit before reading source
arrays or allocating its schedule. Status8 denotes schedule admission refusal;
Python’s preflight normally handles this by taking the old route first.

For each conditioned variable, construction compares the two unary leaves and
each pair-tree leaf at fixed independent state. Comparison copies only the
double bit patterns into unsigned64 values with `memcpy`; it never compares
struct padding or treats positive and negative zero as identical. Both source
labels are exactly one. Only varying pair-tree IDs are retained, in their
original `(j,b)` order. An axis whose pair entries all vary uses the original
dense loop, even when its unary entry alone is invariant. Other axes use the
ordered sparse list. There is no dynamic ancestor comparison or value cache.

All product trees initialize in full. Every assignment still executes the
same independent-state sums, ordered prefix products, global normalizer add,
and retained requested-numerator arithmetic. A statically invariant leaf is
already the current leaf after either state; all changes to its peers update
their shared ancestors normally. Deterministic recomputation of an unchanged
path would reproduce the same payload bits and current-tree error exponent.
The existing per-node enclosure therefore remains valid for the current exact
source values, including when two different exact entries rounded alike.
No accumulated-history error or new rounding operation is introduced.

Initial tree operations are unchanged. Skipped unary and pair sets save their
respective fixed tree heights; a one-leaf unary tree has height zero. Existing
`adds`, `mults` and `tree_updates` count actual operations/calls. Omission
counters are credited after each entered transition has been handled, even
when its periodic guard marks that transition refused. They describe actual
handled-prefix omissions, not certified configurations or a whole-run forecast.
Recognition counters retain their actually visited prefix, and schedule
completion is explicit. Counter limits are checked before allocation.

Recognition polls its source-index visits. Dense axes retain the original
per-j polls. Sparse axes poll each entered transition and every512 active pair
IDs, including an empty schedule, so omission cannot remove deadline or
floating-environment checks. The existing top-of-stream and final guards,
normal-range checks, exponent caps and global positive-mass requirement remain.
No result from an incomplete or refused stream is certified. Equality is never
inferred from a zero sibling or a rounded internal node.

The optional Python component-detail inventory retains only its first 16 records,
with a conservative 4096-byte allowance per record and a fixed 64-KiB total.
Later detail objects are not constructed. Total, processed, retained and dropped
component counts, status totals and aggregate native counters remain explicit;
a capped prefix never represents the full component inventory. This diagnostic
limit changes no inference, refusal, numerical operation or native allocation
admission. Native per-call buffer bounds do not claim a whole-Python-RSS bound.

All setup, recognition and execution remain within the existing end-to-end
clock. Missing-edge identity slots and numerically invariant binary axes may
remove repeated tree work generally; no graph name, fixture identity or tuned
cost rate enters the implementation. Correctness and work-count controls must
precede a fresh qualified candidate and separately admitted comparisons. This
note itself makes no measured speed or recovered-coverage claim.
