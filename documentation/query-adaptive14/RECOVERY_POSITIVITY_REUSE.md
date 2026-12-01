# Reuse positivity established by input validation

Recovery preparation previously traversed the same unique block, source and
eligible snapshot tables twice: `_input_hash` validated their shape, finite
nonnegative mantissas, normalization/range metadata and raw bytes; preparation
then scanned their mantissas again to establish strict positivity for operation
pricing. The second pass added no source information.

The private `_ft_hash` and `_input_hash` functions now accept
`with_positivity=False`. Their default result is the identical digest string.
With capture enabled, the result is `(digest, strictly_positive)`. `_ft_hash`
records zeros, including negative zero, in its existing scalar validation
loop. It continues every check and hashes all bytes even after finding a zero.
It returns evidence only after the complete table hash succeeds. `_input_hash`
keeps the same invocation-local identity memo and the same JSON records of
digest strings. It combines positivity only from completed unique table
validations and returns the conjunction only after the complete demanded
inventory and final digest succeed. No Boolean is included in the hash layout.

Both nonempty preparation modes request this property and remove their second
`inputs`/`seen`/mantissa scan. Existing shape validation already proves the
table volume formerly checked again in that pass. Empty recovery demand still
performs no table hashing and leaves positivity unavailable. Zeros preserve
the existing incomparable positive-path pricing behavior. Malformed values,
scope/shape or range metadata, unsupported layouts, and deadline failures
still refuse before a complete property escapes. A zero in an earlier table
does not short-circuit validation of later tables or snapshot occurrences.

This is an exact property of every supplied, hash-bound factor/message table.
It is not empirical support, an observed-sample rank, a population assumption,
or a replacement for global positive-mass and numerical proof obligations.
The existing comparison Boolean retains that meaning; no new retained
diagnostic or per-table cache is introduced. The two scalar Booleans and the
temporary return pair fit the already admitted preparation metadata. The
input memo still stores only the pre-existing digest strings.

Materialization verification uses the unchanged digest-only default and
validates and hashes every unique bound table afresh. No evidence survives
across input-hash calls, no cross-call cache is added, and no source-mutation
check is bypassed. The first validation scan, its polling granularity, hash
bytes, source identities, numerical arithmetic and materialization guards are
unchanged.

This removes a demonstrable duplicate traversal. Saved BN12 repeat-1 evidence
does not isolate validation, constructor and streaming costs, and this change
does not establish the cause or recovery of its coverage loss. No elapsed-time
or memory-dominance claim follows from eliminating the second scan.
