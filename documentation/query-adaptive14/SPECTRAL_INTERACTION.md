# Experimental exact-integer spectral interaction construction

The initial `39449b8` experiment kept
`algorithms/response/spectral_interaction_exact.py` separately callable and
left response dispatch and `spectral_witness.py` unchanged. Its completed
48-cell comparison found all 24 matrix/full-witness pairs identical; integer
end-to-end wall was lower in 21 pairs and higher in three. That frozen
experiment is separate from the subsequent wiring described below. There is
no new spectral theorem, acceptance threshold, work rate, cache policy or
logarithm approximation.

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
fields, with both returned owners released. That default-call injection seam
remains available to historical controls.

Static parsing and whitespace checks alone do not establish arithmetic parity
or performance. The closed comparison does not isolate how much of dense
witness setup time is spent on centering versus unchanged exact logarithms.
Counters report completed construction and actual conversion counts, not a
calibrated elapsed-time saving. The fixed-point log evaluator remains deferred.

## Explicit automatic wiring after the comparison

The prospective wiring adds `legacy`, `integer` and `adaptive` constructor
tokens to `certify`. Direct `certify`, callable runner and standalone CLI
defaults remain legacy; the automatic response adapter explicitly selects
adaptive. Private reference policy uses legacy. A lazy import resolves the
integer constructor without replacing module globals. Legacy construction and
the exact log/cache, proposal, and interval-proof bodies remain unchanged.

Adaptive preflight reuses the integer constructor's existing positivity and
bit-length scan. It compares available named-ledger headroom with a conservative
peak covering metadata, matrix, scratch, a per-occurrence upper bound on new
cache chunks, and subsequent retained/eigenvalue/proof reservations. If metadata
alone cannot fit, it selects legacy without the new value scan. If the complete
bound does not fit, it drops/releases the admitted metadata before calling
legacy once; no integer logarithm or matrix has been computed. There is no
fallback after integer work, deadline refusal or failed proof.

The cache bound avoids another distinct-value set. It can preselect legacy even
when integer would fit repeated values. A named-container bound is not an RSS
guarantee, and the new scan can still cost time. No uniform coverage or speed
improvement is claimed. Method/selection/charge diagnostics travel with the
actual witness; a completed method is reported only after a constructor returns.
Frozen campaign manifests bind the constructor, shared proof, runner and adapter
sources separately from their method strings and the original comparison.

For integer/adaptive selection, the witness owner explicitly reserves another
4096 bytes for its bounded construction/admission record; the adaptive follow-on bound includes that same
charge. `witness_record` copies these bounded maps into caller-owned diagnostic
output, and `release_retained` drops the witness's construction alias with its
arrays. These diagnostics are not an inference certificate. Standalone builder
calls retain their existing convention: returned arrays/metadata need caller
admission once the temporary builder ledger has been released. Explicit/default
legacy construction preserves its original record and retained charge; its
caller-requested selector already identifies that reference path. This keeps
the fixed-work reference's retained-memory observation unchanged. Adaptive
preselection of legacy still carries and charges its new admission record.

`test_query_adaptive14_spectral_wiring.py` adds explicit-token proof equality,
default legacy compatibility, actual worker/adapter dispatch and memory-tight
preselection controls, including cache and later proof headroom. No tests or
numerical runs were launched by the wiring author; root-supervised qualification
must validate this distinct source wave before final combined campaigns.
