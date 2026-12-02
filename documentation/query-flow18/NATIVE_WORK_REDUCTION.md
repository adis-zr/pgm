# Native execution work reduction

These changes preserve the selected order, factor occurrences, arithmetic
sequence, source bindings, error labels, deadline owners and risk allocation.
They address two observed causes of narrow stage margins: repeated checks in
positive dense products and source lowering that constructs unused assignments.
No model identity or historical result participates in either rule.

## Binary64 range classification

Positive finite normal IEEE binary64 numbers have unsigned representations in
`[2^52, 2047*2^52)`. The unsigned comparison
`bits - 2^52 < 2046*2^52` recognizes exactly that interval. A value below its
lower endpoint wraps on subtraction and fails; every negative representation
also fails. Zeros, subnormals, infinities and NaNs are excluded. The existing
exact-zero operand case is handled before this predicate. Compile-time
assertions require IEEE binary64. Multiplication and rounding are unchanged.

## Strictly positive dense inputs

The native parser checks each actual source value and marks a dense table
positive only if no entry is zero. This is a property of validated values,
not a transported assertion. The forward pass establishes the same property
on each realized dense message while already scanning its entries. Exact
rescaling preserves positivity; a failed rescaling aborts before use.

If every input table of a dense bucket is positive, every factor lookup is
positive. The first factor passes the existing checked seed. Inductively,
each previously accepted product is normal and positive. The next product
therefore needs no zero-operand branch, but it still must pass the full normal
finite result check. In particular, a positive product rounded to zero is a
RANGE refusal. The multiplication order, number of multiplications and
additions, summation order, labels, polls and output values are identical to
the general path. A table containing a zero uses the general path. Sparse
tables are excluded from this specialization.

No additional array is allocated. The relation's property bit is charged as
part of the existing relation object on every platform. On the qualified
Linux build it occupies existing padding; raw comparisons preserve every
reported allocation and peak-byte counter as well as arithmetic counters.

## Lowering without evidence slicing

When a factor's scope contains no observed variable, evidence restriction
retains every input value in its original order. Enumerating assignments has
no consumer. The new loop validates every value and retains those same
references directly. Factors with observed axes keep their existing slicing
loop. Negative values are still rejected even when their assignment is
incompatible with evidence. Exact built-in Fraction sign and zero checks use
the numerator; subclasses retain their original operator behavior.

The semantic hash, physical plan, converted values, source labels and named
container charges are unchanged. No inference result is memoized.

## Checks

`test_cex_binary64_classification18.py` covers both signs, every exponent and
boundary mantissas, plus fixed random bit patterns, against independent
floating classification. `test_cex_positive_execution18.py` compares the raw
native ABI against the authenticated c7fdb1b source, including zero entries,
negative zero, positive messages from mixed support, empty and partial queries,
and positive-product underflow. `test_cex_lowering_identity18.py` compares all
words, values, hashes and live/peak charges against the authenticated c7fdb1b
lowerer under varied evidence and mixed exact input representations. Existing
raw-cursor, identity-seed, query-demand and conversion controls remain required.

Performance measurements are recorded separately. Bitwise equivalence on the
controls supports the implementation map; it does not constitute a universal
formal verification or a guarantee of runtime improvement on every model.
