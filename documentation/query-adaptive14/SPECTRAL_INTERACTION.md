# Experimental exact-integer spectral interaction construction

`algorithms/response/spectral_interaction_exact.py` is separately callable and
is not selected by the response runner. `spectral_witness.py` remains unchanged.
There is no default change, new spectral theorem, acceptance threshold, rate,
cache policy or logarithm approximation in this experiment.

The existing logarithm returns exact interval endpoints on the grid `2^-80`.
For one `ki` by `kj` factor, represent its centered lower endpoint over the
common denominator `ki*kj*2^80` with integer numerator

```
ki*kj*log_lower[a,b]
- ki*sum_b(log_upper[a,b])
- kj*sum_a(log_upper[a,b])
+ sum_ab(log_lower[a,b]).
```

Here each `log_*` is its integer grid numerator. The upper endpoint swaps
lower/upper choices. Repeated factors on the same canonical pair share this
denominator, including reversed factor axes; accumulate their signed integers
exactly and perform the existing outward binary64 conversion once per final
entry. Advisory unary-field midpoint values and float addition order remain
unchanged. This removes per-entry Fraction centering/normalization while
preserving exact rational endpoints. It does not remove factor multiplicities,
assume normalized priors, or turn a scalar-zero model into positive mass.

Source scans and construction use the existing typed arity/hard-zero refusal
boundary. The module additionally refuses a custom log cache that violates the
declared dyadic grid. It retains the full exact log kernel and existing cache.
Integer accumulator storage is prospectively charged using a conservative
bit-length bound for input log magnitude, cardinality products and repeated
accumulation; matrix, metadata and block workspace have distinct transaction
tokens. Interrupted construction rolls back owned temporaries. A final clock
poll precedes return. Supplied transactions retain the completed matrix token;
standalone calls follow the reference builder's convention of returning arrays
after releasing their temporary ledger, so subsequent use needs caller
admission.

`tests/test_query_adaptive14_spectral_interaction.py` compares matrix and
advisory-field bytes with the current builder, checks a separate direct
Fraction centering oracle, and exercises odd cardinalities, repeated/reversed
pairs, near cancellation, extreme rational magnitudes, evidence and repeated
variable restriction, support/arity refusals, memory/clock failure, transaction
transfer and external-cache ownership. A nonvacuous construction control counts
this module's actual Fraction conversions to distinguish the integer lowering
from a diagnostic-only change. A test-only substitution into the existing
`certify` function also checks identical admitted bounds/gap and Cholesky proof
fields, with both returned owners released; production dispatch is untouched.

No numerical execution has been performed during implementation. Static
parsing and whitespace checks do not establish arithmetic parity or performance.
The next authorized serial qualification must run these controls and a bounded
phase comparison. Current evidence does not isolate how much of dense witness
setup time is spent on centering versus the unchanged exact logarithms.
Counters report completed construction and actual conversion counts, not a
calibrated elapsed-time saving. A later default switch requires a prospective
decision based on that evidence; the fixed-point log evaluator remains deferred.
