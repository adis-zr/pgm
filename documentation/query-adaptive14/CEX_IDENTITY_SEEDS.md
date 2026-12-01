# CEX checked identity seeds: prospective I slice

This scope is declared before editing the kernel. The reference is frozen H,
commit `5ec7559dca795783af41a8435f7f396ec2b34b6f`. Its qualification and public
outcomes remain separate evidence. This change is confined to the initial
identity multiplication in the existing CEX forward and reverse product loops.
It does not introduce a source recognizer, sparse representation, backend flag,
new planning rate, changed admission price or new numerical method.

## Existing work and proposed replacement

For each nonempty bucket, forward contraction starts each row with `w = 1.0`
and calls `mul(w, f, w)` on the first nonzero operand. Reverse recovery starts
the prefix and suffix scans with `1.0` and calls the same primitive on their
first operands. These first products have a statically known identity operand.
The existing zero check already terminates a forward row at its first zero;
this proposal does not add zero pruning.

Replace only those first calls with a checked seed: zero becomes an explicit
positive zero; a nonzero value is copied and checked to be normal and finite.
Continue each product loop with its original next operand. Do not modify the
root product loops, child exclusion products, numerator products, additions,
rescaling or any other call to `mul`.

The existing empty-bucket branch remains intact. Therefore every peeled
forward or reverse scan has at least one input, including the one-input case.
Dense forward must increment its row counters and advance the dense cursor
even when the first input is zero. Sparse forward must retain its row counter
and deadline poll before continuing past a zero row.

## Arithmetic and proof boundary

Before any bucket executes, the kernel has validated every stored source
value, source metadata and source rescaling. A source entry is either zero or
a finite normal nonnegative binary64 value. The checked multiplication,
addition and exact rescaling primitives establish the same property for every
stored message entry. These arrays are immutable while consumed.

For any admitted nonzero operand `f`, nearest binary64 multiplication
`1.0 * f` is exactly `f`, and cannot underflow or overflow. The checked seed
retains the normal/finite guard and does not perform this multiplication.
For zero, the existing `mul` returns positive zero, including when a direct
ABI caller supplies negative zero. A seed must do the same; blindly copying a
zero bit pattern is not the contract. Python source conversion already emits
positive zero, but direct native controls must cover both signs.

Every later operand, multiplication order, addition order, array index and
stored result remains unchanged. In particular, the new code does not reorder
factors to find zeros earlier, inspect arbitrary operands for unit values or
delete an occurrence whose mantissa happens to be one. A unit mantissa can
carry a nonzero binary exponent and a nonzero reciprocal-envelope label; a
message occurrence can also require a child adjoint.

Retain all existing label formulas, including their original `k` and initial
multiplication allowance. The removed operation was exact, so leaving this
conservative allowance is valid and preserves the old labels and final
enclosures. Keep the exponent sums and checked metadata arithmetic unchanged.
Later nonzero multiplication underflow/overflow and addition overflow still
take the original typed `RANGE` path. The seed's range guard has the same
operand contract as the replaced call.

All source parsing/validation, global forward contraction, root mass,
query-demand handling, reverse contexts, output conversion and exact Python
enclosure remain. No local property substitutes for positive global mass.
Entry/phase/poll FP-environment checks and absolute deadline checks remain at
their original positions. The same charged buffers and allocation boundary
remain; this slice allocates no additional storage.

## Counters, ABI and costs

The plan formats, exported function signatures, counter-array length and
counter-array order do not change. The schedule identifier changes to name the
new implementation; source and build hashes also distinguish it.

`multiplications` counts explicit executions of the kernel's nonzero-operand
`mul` arithmetic, including a failed arithmetic attempt. It already excludes
exact-zero propagation. A checked seed is a copy and must not increment this
counter. This is a source-level arithmetic count, not an assertion about the
number of hardware multiply instructions emitted by a particular compiler.
All existing non-multiplication work counters and all requested-numerator
counters retain their meanings. No new saved-work counter is introduced.

For a fixed completed execution, the exact decrement is:

* One per visited forward row whose first operand is nonzero.
* For each visited reverse row with nonzero context, one if the first input
  is nonzero and one if the last input is nonzero. A one-input row can save
  both independently executed endpoint products.

Rows skipped by a zero context have no reverse seed work. A zero first forward
operand already prevented a floating multiplication and yields no decrement.
The same formulas apply to the executed prefix before a later numerical
refusal; wall-clock deadlines can naturally stop at a different prefix.

Saved external-wave-F CSP single-query records have 2,572 positive lowered
source entries, 271 dense sources and no sparse sources. The completed held
execution visits 2,156,136 forward rows and reports 23,721,603 multiplications.
Thus the declared forward transformation removes 2,156,136 multiplication
calls on that fixed completed positive execution. It is not a measured timing
improvement or a claim that a public deadline regression is repaired. The
interrupted candidate's shorter prefix and all H outcomes remain preserved.
Planning forecasts stay conservative and undiscounted before measurement.

## Required independent controls

Compare an independently frozen H kernel with the candidate at fixed work,
including raw numerator/normalizer bit patterns, exponents, labels, final
intervals, typed outcomes, allocation ownership and non-multiplication
counters. Derive the multiplication decrement from the fixture's executed
rows and operand support, independently of the implementation.

Cover one-input and multiple-input buckets, the empty uniform branch, dense
and sparse paths, reordered axes, mixed cardinalities, duplicate occurrences,
first/middle/last zero inputs, signed zero through the direct ABI, nonzero
context and zero-context reverse rows, and all/subset/empty query masks.
Include source rejection, later product underflow/overflow, exponent/label
overflow, small-memory refusal, cursor fallback, FP-mode refusal and expired
entry/controlled poll cutoffs. Preserve meaningful independent rational truth
checks rather than only comparing two related kernels.

Any timed comparison must follow fixed-work qualification, preserve its first
outcomes and verify actual public routing/source identity. Inspect generated
instructions if claiming hardware multiplication elimination. No tests,
builds, numerical probes or timed comparisons are part of this declaration.
