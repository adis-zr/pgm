# Conditional envelopes before global normalization

This round adds a bounded deterministic fallback to the public automatic engine.
It addresses a specific exposed failure: an importance-weight representation can
refuse numerical range even though useful marginal information is locally cheap.
The fallback does not approximate a tiny positive factor by zero, compute a global
normalizer, or spend a PAC failure allowance.

This is a checked specialization of bound propagation, not a claim to have invented
that method. Leisink and Kappen, “Bound Propagation,” JAIR 19 (2003), 139–154,
formulate marginal bounds using neighboring marginal constraints and linear
programming: https://www.cs.cmu.edu/afs/cs/project/jair/pub/volume19/leisink03a-html/leisink03a.html .
Our tested construction uses pairwise odds envelopes and a one-neighbor
box-simplex program, with exact arithmetic and a strict request budget.

## 1. Domain and positive-mass witness

Condition the exact input factors on evidence. Combine unary factors and remove
only states with exactly zero unary weight. Require nonempty retained domains,
positive scalar factors, and strictly positive pair factors on the retained
Cartesian domains. These conditions prove Z>0 globally, including disconnected
components, without forming Z. Higher residual arity and remaining pairwise hard
zeros make this optional route ineligible. A tiny positive rational stays positive.

Let d_i(a) be the combined unary weight and psi_ij(a,s) the combined pair factor.
Duplicate factors are multiplied; scope permutations are respected. For retained
states a,b, define rho_ij(a,b;s)=psi_ij(b,s)/psi_ij(a,s). Then

    p(X_i=a | X_-i=x_-i)
      = 1 / sum_b [d_i(b)/d_i(a) * product_j rho_ij(a,b;x_j)].

The sum includes b=a, whose term is one. Bounding each ratio by its minimum and
maximum over retained states yields a pointwise lower and upper conditional
bound. Taking expectation yields a valid marginal enclosure. Minima of products
are not asserted equal to products of minima: that relaxation is deliberately
conservative. Dependencies between neighbors do not invalidate the inequality.

## 2. One-neighbor refinement

Fix one neighbor j=s, retain its exact ratio, and bound all other neighbor ratios.
This gives l_s <= p(X_i=a | X_-i) <= h_s whenever X_j=s. By the tower property,

    sum_s p_j(s) l_s <= p_i(a) <= sum_s p_j(s) h_s.

For an already valid marginal box L_j <= p_j <= H_j, intersected with sum p_j=1,
minimize the left expression and maximize the right. Solve each linear program
exactly: begin at L_j and allocate the remaining mass, respecting capacities
H_j-L_j, in ascending coefficient order for the minimum and descending order for
the maximum. An exchange argument proves optimality. Infeasible boxes are defects,
not objects to normalize or clip into feasibility.

Intersect these bounds with the previous box. Every committed update contains the
same true marginal. Induction proves soundness on arbitrary cycles and under early
stopping. There is no independence assumption, mixing assumption, or convergence
claim. The first production policy permits one pass and can stop when every
requested variable's box is narrow enough. Auxiliary neighbors are construction
work, not additional requested answers.

## 3. Publication and cost

A bound [L,H] is useful at tolerance epsilon when its published, outward-rounded
width is at most 2 epsilon; its midpoint then has error at most epsilon. A point
box can be EXACT; a nonzero-width bound is DETERMINISTIC, never PAC. The inherited
publisher checks interval geometry, simplex feasibility, original coordinate
inventory, positive mass, provenance and the authoritative deadline. Coordinate
points are not promised to sum to one.

Construction work scales with local state cardinalities and incident edges. The
initial ratio work for variable i is O(k_i^2 sum_j k_j); each one-neighbor
refinement has similar ratio work plus exact box-simplex sorting. Rational bit
length matters; no unit-cost arithmetic claim is made. The implementation admits
prospective workspace and rational growth, and polls inside the construction.

The policy invokes this route only after a block NUMERIC_RANGE_REFUSED result with
zero published coordinates, in automatic non-exact requests. It spends at most
min(2 seconds, one quarter of the remaining compute window), at most 64 MiB of
additional estimated workspace subject to process headroom, and at most one pass.
No benchmark identity or fitted instance-specific threshold selects the route.
Successful existing block results, exact-only requests and private accepted
reference behavior bypass it. The publication reserve remains outside its window.

## 4. Experiment and interpretation

The fixed external 61-model suite compares the published automatic baseline and
candidate against libDAI JT and BP in two repeats. The previous 60 query/contract
requests compare baseline, candidate, and a hull-only ablation (zero propagation
passes), again in two repeats. All models are exposed; this is a regression and
mechanism experiment, not unseen generalization evidence.

The target is both 8-second 1jer singleton query contracts, including deterministic
mode, in both repeats. Report full requests, complete variable distributions and
individual coordinates separately. Certifying many rare states alone is not a
full marginal success. Preserve baseline completions and report every partial
loss and end-to-end overhead. LP propagation must beat its own hull ablation before
attributing a gain to propagation.

This method is not expected to solve the strongly frustrated dense frontier. It
improves computation for questions whose local conditional envelopes are useful;
a broad box can remain broad indefinitely. The deferred DBN_16 stream-versus-dense
routing issue and the unresolved importance-cap failures require separate changes.
