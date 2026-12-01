# Exact source-conversion work reduction

This change removes repeated exact arithmetic in CEX source lowering. It does
not change the chosen elimination order, factor occurrences, evidence slicing,
query demand, global forward contraction, binary64 kernel, enclosure proof,
forecast rate, attempt allocation, or deadline guards.

## Evidence and scope

The saved wave-C CSP_12 single2 repeats both accepted the new runtime completion
reconciliation, but the native computation itself reached C before finishing
forward contraction. Neither failure was a lost completed certificate. The
retained counters were 1,878,654 and 1,014,398 forward rows of a 2,156,136-row
forecast; neither began reverse work. Source lowering took 0.026982224 and
0.050965137 seconds in those two finite windows. These times do not isolate any
one operation's cost and are not a predicted saving.

The source has 2,572 exact entries represented by four decimal tokens; all 271
source scale shifts were zero. This revealed redundant work, but the repair has
no instance filter and no cache. It applies to every exact rational source.
The worker's independently bound query descriptor is retained. Its construction
took about one millisecond in these records, and the parent min-product order
was already transported to the worker rather than recomputed there.

## Arithmetic equivalence

For a positive rational `q = n/d`, let
`e = n.bit_length() - d.bit_length()`. The bit-length intervals imply
`2**(e-1) < q < 2**(e+1)`. Thus the floor of its base-two logarithm is either
`e-1` or `e`. To choose between them, the implementation compares `n < d << e`
when `e >= 0`, and `n << -e < d` otherwise. Equality retains `e`. This replaces
three rational exponent constructions with one exact integer comparison.
The positive-input assertion remains explicit. The shifted temporary has no
more bits than the larger original integer; there is no retained cache.

For source conversion, scaling by `2**0` now reuses the exact input rational.
Nonzero shifts use the existing rational scaling expression. The rounded
binary64 value is converted back to a Fraction once and reused for both the
exactness test and the original reciprocal-envelope comparisons. Zero handling,
finite/normal-range admission, overflow-to-RANGE handling, and label meanings
are unchanged. Rounded source entries still receive label one even when a
different entry has the same value. No occurrence or validation is omitted.

## Ownership and qualification

The change adds no persistent allocation, dictionary, cross-call state, or
cache admission policy. Existing named-container HostBudget charges and source
statistics remain unchanged; integer and Fraction arithmetic temporaries remain
within the existing explicitly documented host-accounting limits and sampled
process-memory supervision. Source semantic and physical hashes are computed
by the unchanged lowering code.

Independent controls in `tests/test_query_adaptive14_cex_conversion.py` compare
against the original arithmetic, including power boundaries, extreme rationals,
zero/range refusals, and dense/sparse/evidence-conditioned lowering. They check
plan words, binary64 value bits, source hashes, labels, per-occurrence counters,
and HostBudget records. Operation-count controls distinguish eliminated
Fraction constructions and powers from elapsed-time claims. Production changes
are confined to `floor_log2` and `convert` in `cex_executor.py`.

The author has not run these controls, builds, or numerical probes. Qualification
is performed separately by the supervising process against a frozen source.
