# Optional vectorized retirement update

The initial round14 BN12 diagnosis has three paired coordinate losses and lower
completed draw counts. Masked matrix ufunc overhead is a hypothesis for testing,
not an established explanation of those end-to-end timings. This optional path
is prospective; it is not selected by the public/default configuration.

`Certificate(..., retirement_kernel='vectorized')` will retain the original
unmasked NumPy arithmetic on full `(B, original K)` matrices during partial
retirement, then commit the resulting K-sized increments only to live histories.
The existing masked path remains the default. Both use unchanged full-width
reductions, global weights/moments, betting schedule, original risk/K, sampler,
batch size and immutable first publication. Whole-block response retirement
remains; an entirely stopped family keeps the global-only fast path.

The vectorized option deliberately performs arithmetic on retired scratch
columns. It may avoid mask-dispatch overhead at the cost of those extra scalar
operations. This is a NumPy execution tradeoff, not a graph-family rule or a
measured speedup. No coefficient/rate, tolerance, query denominator or publication
contract changes. Retired histories stay frozen; their diagnostics stay
explicitly unavailable at a later prefix.

Audit distinguishes logical coordinate-history commits from matrix arithmetic.
The seven named matrix elementwise operations are X*f, centered response,
response square, cross product, absolute cross product, X*Xf and Xf square.
Counts record evaluated/skipped entries for these operations in completed
batches. They exclude reduction visits, array allocation/zeroing, K-sized
vector work and hardware-level instruction costs. Partial vectorized retirement
reports all seven operations over B*K and zero skipped matrix entries, even
though some logical histories are not committed. Both kernels retain the six
full-width reduction counters. An all-stopped batch skips all matrix work.

Fixed-prefix controls compare both kernels with the independent original update,
including changing B, zero weights, baseline/targeted schedules, no/partial/all
retirement, frozen histories, live binary64 bits and global state. Real mixed
dense/shared streams retain partially live block payloads, skip wholly retired
responses, preserve continuing cache behavior and RNG state, and abandon a later
incomplete batch. Strict JSON and honest counter semantics remain required.
Numerical execution and any default selection require separate root-supervised
qualification and a prospectively declared comparison.
