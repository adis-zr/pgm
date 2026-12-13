# Field certificates and replay

The entry point for the independent audit is [fieldcheck.py](../../research/dense_query_3/fieldcheck.py). Its dependencies are pinned [DS1 public audit](../../research/dense_scaling_1/publicaudit.py), [field audit](../../research/dense_scaling_1/fieldaudit.py), [mesh verification](../../research/dense_scaling_1/rowgap.py) and FM44/45 arithmetic. It loads neither the producer nor the inference package. We rely on the accepted [integration theorem and numerical allowances](../certified_fields/INTEGRATION.md) and [signed comparison](../../research/fm45/BOCHNER.md). No new mixing claim is needed.

## Binding, precision and the gap

The audit independently parses the original factors supplied to each field computation, including transformed unaries on the four separate left laws. It transposes into ascending variable order and checks full support and the folded 2048-bit guard. The largest divided by the smallest folded entry must be at most 16. The parser recomputes the fingerprint from ordered source scopes, source and evidence hashes, explicit requested coordinates, contract, resource limit, mode and request seed. Query order enters the fingerprint. The native coefficient array uses sorted target IDs. The verifier rebuilds the instruction including its exact byte charge. For G it also checks the actual dispatch, allocation, attempt source and worker publication envelopes on credited answers. An unproved large-model fallback receives no credit.

For $n$ sites set $T=2^{40}$ and $B=2n+\sum_f\lceil\log_2(\max f/f(0))\rceil$. Since the partition sum is at most $4^n\prod_f\max f$, the all-zero initial state has mass at least $2^{-B}$. Compute each summand by integer bit length. All unaries enter this bound, including the absorbed column or the right tilt.

The log proof uses the pinned solver's 100-bit nearest conversion and the verifier's independent 160-bit directed MPFR brackets. Reconstruct the uniquely rounded raw log ticks, then double-center an anchored contrast with integer floor. Nine ticks per centered entry cover raw conversion and centering, hence 36 ticks per mixed contrast. The padded contrast in units of $1/2048$ must be strictly below one. All $\binom n2$ pairs enter the debit, including missing pairs with zero interaction. Only present pairs require logarithms. At width at most one-half the mesh compares the fourth-power envelope over every neighboring vertex pair (165 vertices, 1,137 pairs including the diagonal) in both directions. Transposition takes the adjoint, permitting the smaller valid debit at both endpoints. Keep the lesser of this debit and the sharp FM45 bound. The independent check reconstructs these costs and all signed off-block residuals. For the integer Gram factor $L$ and centered interactions $A$, pad row $i$ by $\sum_{j\text{ outside block}}|(LL^\top+A)_{ij}|+9(4n)$. The correction to the Gram matrix is symmetric diagonally dominant and positive semidefinite. Within each site take the largest squared row distance plus the two row pads, then add four times the site's debit. The accepted signed comparison gives a random-scan gap at least $g=m/n$, where $m=1-\max(\text{site scores})/(4T)$ must be positive. Fitted eigenvalues alone provide no certificate. A refusal carrying costs and a margin but no Gram is checked through costs and summary arithmetic only.

## Independent coefficient provenance

For target $v$, write $b_a$ for the log unary plus the sum of neighbor-row means of the unnormalized log pair tables at label $a$. Let $p$ denote the softmax of $b$. Write $d_{jab}$ for the log pair factor at target label $a$ and neighbor label $b$ minus its row mean. The proposed coefficient in units of $2^{-22}$ is the nearest integer to

$$
2^{22}p_a \left(d_{jab}-\sum_c p_c d_{jcb}\right).
$$

Missing pairs and self contribute zero. Per-factor scaling cancels exactly from this expression. Recompute it with 192-bit MPFR from exact unscaled rationals, independently of the producer's binary64 normalization. For any entry within $1/4096$ of a half-integer in these tick units, record the location and both rounding outcomes. In that case separately reconstruct the normalized binary64 arithmetic with the host's array axis order. Require agreement with the high-precision integers away from such entries and with the reconstructed host choices throughout, allowing only adjacent ticks at a near-tie. The threshold is a diagnostic convention. It never weakens the exact digest or transported tensor comparison and does not enter the confidence bound. Check actual signed int32 entries, per-row sums of absolute maxima at most 24 and support width at most 32 in real units. The probabilistic argument works for any such fixed dyadics computed before sampling. An untransported tensor on a refusal is checked against its retained digest and width, subject to hash collision resistance.

## Simultaneous confidence

For each label, let $V$ be its full conditional probability minus a fixed linear combination of indicators less their own full conditional means. Each innovation has conditional mean zero, so at stationarity $EV$ equals the original target marginal of this submodel. Let $w$ be the sum of the coefficient ranges over neighbors, and put $c=w+1/4$. Both $V+c$ and $1-V+c$ are at least $1/4$. In particular positivity holds even when the corrected response leaves the unit interval.

The random-scan heat bath is a positive semidefinite average of conditional expectation projections. Its $8n$-step kernel $P$ has gap at least $\eta=8m/(1+8m)$ since $(1-g)^{8n}\le(1+8ng)^{-1}$. The zero-start law after $\lceil(347B/1000+a)/g\rceil$ updates has TV distance at most $2^{B/2}e^{-g\,\text{burn}}/2\le e^{-a}/2$ by $L^2$ contraction. Applying a common future Markov kernel charges this distance just once over the whole path.

For $Z=V+c$ or its complementary shifted score, let $H=Z/EZ$ and $F=H/(\eta+(1-\eta)H)$. Use $P\preceq(1-\eta)I+\eta\Pi$, where $\Pi$ is stationary averaging. Multiplication by $\sqrt F$ on both sides gives norm at most one. Indeed $1-(1-\eta)F=\eta F/H$ and $(E\sqrt F\,u)^2 \le EH\ E(Fu^2/H)$ by Cauchy–Schwarz. Jensen gives $EF\le 1$. The stationary expectation of a product of $M$ consecutive $F$'s is therefore at most one. Since $\log F\ge 1-1/F$, with one-sided failure probability at most $e^{-\ell}$,

$$
EZ \ge \frac{M-\ell/\eta}{\sum_{s=1}^M 1/Z_s}
$$

when the numerator is positive. Nonpositive numerator gives no improvement and radius sentinel $T$.

The [native sampler](../../src/pgm/algorithms/fields/native.cpp) assumes strict binary64, round-to-nearest, no contraction or reassociation, faithful execution, and independent uniform OS bits. The upper 11 bits select a site by rejection. At $n=96$ exactly 32 of 2,048 codes are rejected. The lower 53 bits represent a disjoint uniform cell. The $2^{-37}$ transition guard covers cumulative roundoff and the whole cell. Each conditional uses at most 258 conversions and product roundings, with normalized factor range $[1/16,1]$ and absolute conditional error below $2^{-42}$ as in the pinned analysis. Absolute-sum and support guards cover signed accumulation with the $2^{-28}$ safety subtraction. A guarded denominator must lie strictly between 0.20 and 80. Floor after multiplying its reciprocal by $2^{30}$ and add two ticks, giving an upper bound. The maximum sum at $2^{18}$ observations fits in 64 bits. Any guard or entropy failure aborts. Couple successful observations to the ideal trajectory without conditioning on survival.

For a request share $s$, the automatic policy reserves $s/4$ to response, of which the field has $d=s/8$. With $E_0=2.71828<\sum_{i=0}^9 1/i!<e$ the independent audit checks both minima and their predecessors by exact rational inequalities

$$
\frac{1}{2E_0^a}\le d/16,\qquad \frac{128k}{E_0^\ell}\le 15d/16.
$$

Here $128k=16\cdot 2\cdot 4k$ covers all looks, both directions and all labels on $k$ requested sites. For $D=10^{-6}$ the resulting charges are

| Potential solve | $s$ | $d$ | $k$ | $(a,\ell)$ | Upper bound on summed failure, rounded up |
|---|---|---|---:|---|---:|
| L0 | $D/4$ | $D/32$ | 2 | (20,23) | $2.731\cdot10^{-8}$ |
| L1, L2, L3, R each | $D/6$ | $D/48$ | 1 | (20,23) | $1.417\cdot10^{-8}$ |
| G field | $D$ | $D/8$ | 1 | (18,21) | $1.047\cdot10^{-7}$ |

For all five research policies, $D/4+4D/6+D/12=D$ with the last share unused. The prospective field total is at most $11D/96$. Preassign potential streams and take their union, whether reached or skipped. No independence of coordinate errors, conditioning on completion, risk recycling or use of the other arm is required. G keeps all public allocations. For claims over multiple requests use separate union bounds, at most $24D$ for the full scheduled panel, $8D$ per two-arm contrast across keys, and $4D$ across the four F requests. The same all-look events cover hindsight recompositions of recorded prefixes.

## Inversion and limits of audit

Check each available cumulative tick and each difference against its length, shape, integer domain and the harmonic inequality for complementary scores. In particular the sum of their two harmonic means cannot exceed $1+2c$. For positive numerators floor the two inverted lower endpoints outward on $T$, clip at zero and complement the second. Project onto the simplex. The audit computes the least radius by testing all nonempty subsets of the four widths. At radius $r$ the extra total demand over projected lowers is $\sum_i(d_i-r)_+$ for widths $d_i$, also the loss of capacity below the uppers. This must fit both mass slacks and $2r\ge\max_i d_i$. Equivalently every subset's sum of widths minus the smaller slack is at most its cardinality times $r$. The verifier removes excess from the last coordinates first, checks feasibility, tie order and failure one tick below the optimum, and compares every logged radius, the terminal sums and all transported coordinates. For A and F an earlier sufficient local look precludes any later one. For H, C and P only the original gate can stop the schedule. Every reached local look is checked even when its nominal descriptor tolerance fails. Each R prefix with a valid positive numerator may supply simultaneous boxes to offline diagnostics even when it missed $1/16$.

G retains only scalar earlier scores. Its unrecorded sums are unavailable and receive no inversion credit. Partial receipts cannot create an unobserved terminal event. Replaying ticks authenticates algebraic consistency under the stated assumptions. It cannot recover the OS draws, prove the actual unseen trajectory or provide a guarantee conditional on successful publication.
