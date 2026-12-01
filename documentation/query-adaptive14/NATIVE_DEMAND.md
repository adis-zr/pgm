# Native requested numerators and reverse contexts

The native format-3 query mask now has two meanings represented separately:
immutable requested numerator outputs, and their mutable reverse-context
ancestor closure on the actual bucket consumers. A context-only ancestor still
propagates the adjoints needed by a requested variable but does not calculate
its own discarded singleton numerator.

The change is limited to the unused numerator product and accumulation. All
forward factors/messages, global root products, exclusion products, demanded
child contexts, their exponents/rounding labels/rescaling, traversal and
publication checks remain. Existing integer numerator-label bookkeeping is
retained, including `max_label`; it is not used to publish an omitted output.
The requested output's arithmetic and global denominator are unchanged.
Unrequested zero-filled output slots are storage placeholders, not proofs of
zero probability; the existing selected-variable enclosure guard returns
`None` for them. Full-query normalization still chooses the legacy format-2
path. Empty/evidence-only queries still execute global forward normalization.

Both masks use the kernel's checked allocator. The host charges the expanded
counter output array through its existing length-based accounting. Counters
are appended to the existing ABI, preserving prior counter positions:

| Counter | Meaning |
| --- | --- |
| `numerator_buckets` | Visited reverse buckets that require their singleton output, including isolated uniform output copies. |
| `context_only_buckets` | Visited reverse ancestors used only for child contexts. |
| `numerator_rows`, `context_only_rows` | Actual existing bag-row visits, partitioned by demand; their sum equals `reverse_rows`. Isolated uniform copies have no bag-row visits. |
| `numerator_multiplications` | Actual floating numerator multiplications, using the aggregate primitive's convention that exact-zero propagation is not floating multiplication. |
| `numerator_additions` | Actual numerator accumulation additions. |
| `omitted_numerator_multiplications` | Nonzero-operand numerator products the former context-only path would have attempted. No omitted-add count is invented: a rejected product need not reach accumulation. |

Counters record work reached even on interrupted/refused kernel executions;
the existing kernel status distinguishes a complete answer. An all-zero model
that refuses in forward contraction has no reverse/numerator work. These
counts are neither elapsed-time estimates nor certificate guarantees.

The instrumentation retains aggregate integer counts only: no per-operation
objects, logs or arrays. It does add a demand-row counter increment and, on
requested nonzero arithmetic, numerator operation-counter increments. The
all-query path also pays that instrumentation cost despite having no omitted
numerators. Its latency effect must be measured rather than assumed negligible.

The existing native admission formula and calibrated rows/second constant are
unchanged. A context-only ancestor still visits its bag rows, so omitting its
numerator cannot legitimately be priced as fewer row visits. No new method
dispatch, confidence allocation, tolerance or model-family threshold is added.

The nonvacuous control is a positive mixed-cardinality five-variable chain
queried at its first variable. All five reverse buckets are required, with
bag volumes `[6,6,4,6,3]`: old ancestor pruning alone omits nothing. The new
demand performs six numerator products/accumulations instead of 25, a static
prediction of 19 fewer multiplications and 19 fewer additions, with identical
forward/reverse rows, contexts, requested doubles/exponents/labels, global Z
and final intervals. An independent 72-state rational oracle checks truth.
The new controls also cover full, empty, single and multiple demands, sparse
and zero-valued sources, repeated factor occurrences, permuted axes, evidence,
disconnected positive/zero mass, factorless roots and checked resource refusal.
Existing alias/fixed-decoder and query-reverse controls remain unchanged.

No speed improvement or completion preservation is assumed. This is a bounded
operation-driven change; it cannot reduce all-query numerator work. Numerical
qualification is pending the coordinated serial test window. The dense block
preparation-plan bridge remains a separate proposed change.
