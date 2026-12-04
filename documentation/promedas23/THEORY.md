# Query-directed signed evidence expansion

## Domain and preserved semantics

The recognizer checks the original factor tables entry by entry: independent
binary roots, normalized noisy-OR accumulator chains, and positively observed
terminal findings. Each accumulator belongs to exactly one terminal chain;
roots may repeat in a chain and may participate in multiple chains. This is an
algebraic representation property, independent of the dataset name or UAI
header. Unobserved terminals, negative terminal findings and evidence on an
internal accumulator remain outside this route's recognized domain.

Observed independent roots, of either state, are now permitted. Replace each
root prior weight `p_i(a)` by `w_i(a) = p_i(a) 1[a=e_i]` when observed, and by
`p_i(a)` otherwise. These are deliberately unnormalized weights. Multiplying
the original joint law by the observation indicators gives precisely this
factorization. Consequently the signed sum still computes the ORIGINAL
evidence probability, including the probability of observing those roots.
An impossible root observation makes the global evidence mass zero. No
normalization or answer is permitted in that case, even for an empty query.

## Exact evidence identity

For terminal j, let its failure probability conditional on roots be
`q_j(d) = leak_j product_i theta_ji**d_i`. Repeated occurrences of a root
multiply into its inhibition coefficient. Expanding the product of all
positive-finding likelihoods yields

`Z = sum_S (-1)**|S| (product_{j in S} leak_j)
     product_i [w_i(0) + w_i(1) product_{j in S} theta_ji]`.

All 2**m terms are retained, irrespective of the query. The existing common
denominator makes every summand integral; integer arithmetic and divisibility
checks preserve exactness through signed cancellation. Root numerators replace
one affine factor by its state-one contribution.

For accumulator g in chain j, the event that terminal j is zero implies that
g is zero. Thus

`P(g=0,E) = P(g=0,E_without_j) - P(terminal_j=0,E_without_j)`.

The first term depends only on the chain prefix through g and the other
findings. The second is shared by every requested accumulator in that chain.
The same identity holds under the unnormalized root weights above. Therefore
discarding unrequested root numerators, unrequested accumulator additions, and
chain suffixes after the last requested accumulator leaves Z and every
requested numerator unchanged. It does not discard original factors from the
probability model. Global positive mass remains mandatory.

## Shared schedule and work statement

`planning.evidence.compile_evidence_query` constructs a frozen source-bound
schedule. It selects root indices, one shared necessary prefix per requested
chain, the target accumulator additions, and the shared terminal corrections.
The executor validates its source/fingerprint and consumes these instructions.
Observed source weights and the original input binding are included in that
identity. The executor has no query-inventory selection heuristic.

Let m be the number of positive findings, r the requested unobserved roots,
g the requested accumulators, c their distinct chains, and L the sum of the
lengths of the necessary prefixes (including each chain's initial root).
Beyond the unchanged global evidence work, the schedule has exactly:

- r * 2**m root recovery visits;
- L * 2**(m-1) prefix visits;
- g * 2**(m-1) accumulator additions;
- c * 2**(m-1) terminal correction additions and g final subtractions.

For a root-only question L=g=c=0: all accumulator recovery is removed. For
nested requested sets, each of these recovery counts is nondecreasing. These
are arithmetic counts, not constant-time bit-operation or wall-time claims.
Integer sizes and cancellation remain material. The global sum and its current
retained subset arrays do not shrink with the output query.

Recognition, source fingerprinting and schedule construction read the original
model. For fixed m, bounded source arity and bounded arithmetic bit sizes, the
global work is linear in source size and the additional recovery work is linear
in the demanded prefix/answer size. This proves an easy regime and an exact
work-removal mechanism. It is not a universal optimality or regret theorem;
end-to-end benefit must include planning and process/publication costs.

## Publication and confidence

The existing original-coordinate publication boundary remains authoritative.
For an exact request the already exact masses are published as exact rational
ratios. Other requests retain outward dyadic enclosures; the grid is refined
when necessary to satisfy epsilon. No forecast enters a certificate. The route
uses no PAC risk; the existing prospective method confidence shares are
unchanged. Successful exact reduction does not permit a later weaker guarantee.

## Verification obligations

Independent exhaustive enumeration operates on the original factor tables,
without using the signed representation. Controls include both observed-root
states, hard zeros, repeated causes, overlapping findings, early/late prefixes,
mixed/root-only/empty questions, impossible evidence, modified plans/sources,
memory refusal, deadline refusal, and the public exact contract. Large external
results additionally retain parent-review and libDAI comparisons; libDAI BP
convergence is not a certificate and numerical JT output is not an exact rational
oracle. Benchmark results and unresolved policy costs are reported separately.
