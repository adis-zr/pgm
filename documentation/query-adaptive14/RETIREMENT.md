# Checked-prefix PAC work retirement

The publication contract already retains the first accepted interval for each
original coordinate. Later work for that coordinate cannot change its retained
answer. This change uses that execution fact after the unchanged exact acceptance
check. It makes no new assertion about factor support, rank, sample absence or
population/prior semantics. Original query inventory, K, alpha=delta/K,
epsilon and numerical widening remain fixed.

`Certificate` optionally admits a live mask and per-coordinate stop prefix from
remaining planned headroom **after** the original response-cache allowance.
The charge is `2048 + 64*K` bytes for owned mask/prefix objects and associated
vector scratch; this is not a process-RSS guarantee. Failed admission retains
full updates and responses. Existing recovery, cache, batch and chunk budgets
are unchanged. A complete checked prefix can retire a coordinate once; there
is no reactivation or risk reallocation.

For a partly live family, large elementwise operations use a mask. Every axis-0
reduction still receives a C-contiguous float64 `(batch, original K)` operand
with the original shape and strides. Retired scratch entries are zero; live
entries execute the same arithmetic. Columns are never packed into a narrower
matrix. Identical `X.sum()` and `Xf.sum(axis=0)` results are reused within one
update. The original all-live path remains, and an all-retired update needs only
global `t`, `SB` and `SXX`. Whole-width reductions, allocation/zeroing and O(K)
bet-vector work can remain; this is not proportional-to-live-K total execution.
The full-width layout is a numerical compatibility condition, not a claim that
every NumPy/platform implementation is universally bit-identical. Differential
controls compare actual binary64 bits against the original update.

During response construction, a dense or shared block is skipped only when its
entire original output span is retired. Partly live shared blocks still execute
their existing forward/reverse recovery and retain complete cache rows with
unchanged column identities. Fully retired cache entries remain allocated under
the original bound; there is no eviction, payload projection or cache-budget
transfer. **Every block** still contributes to the preceding logz/gv/importance
weight calculation. Sampler calls, batch sizes, RNG consumption, cap checks,
positive-mass witness and `ZCertificate` are unchanged. A response failure still
abandons the batch before any coordinate/global certificate update.

Stopped coordinate moment arrays retain their values at the recorded complete
prefix. They cannot be interpreted using a later global prefix. Their default
`sets()`, `variance()` and `lam()` slots therefore become internal NaN sentinels;
unretired/default certificate behavior is unchanged. Historical accepted
intervals remain only in the immutable publication map. Public all-coordinate
moment summaries become `None` with a reason; a separately labeled live-only
summary reports its denominator. No sentinel is serialized as a probability or
diagnostic. Radius diagnostics retain the earlier distinction between historical
publication and a current-prefix inversion.

Audit counters are bounded in number. Coordinate update and full-width reduction
entries count completed batches. Whole-block response skips count attempted
response work, including skips in a later abandoned batch, and explicitly label
that scope. They describe operations removed or retained; they are not elapsed
time discounts or a proof of timed nonregression.

`test_query_adaptive14_retirement.py` provides the intended differential controls:
an independent original-update oracle across schedules and matrix sizes;
zero/partial/all retirement; metadata admission and layout guards; real mixed
dense/shared streams with frozen and live coordinates, cache hits/misses, an
incomplete later batch, exact rational truth, RNG/global-state identity and
strict JSON serialization. A partially retired shared block is required to keep
its complete response/cache contract. The round13 inversion-only controls
explicitly disable new moment retirement so their original full-response and
full-accumulator assertions remain intact. Test results are recorded separately
by the supervised qualification campaign; this note asserts no unrun result.
