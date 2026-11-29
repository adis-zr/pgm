# Independent theory review: conditional envelopes and one-neighbor box propagation

Reviewed against the published automatic baseline 9564bfd. This is a proof and
adversarial implementation review, not a new benchmark or an implementation
qualification. The existing block certificate already uses centered signed
residuals X(f−m), and its interior responses are already Rao–Blackwellized. The
proposed gain is a deterministic conditional envelope independent of the global
importance cap, followed by valid use of a neighbor's marginal enclosure.

## 1. Domain reduction and existence of the target law

Condition every factor on the input evidence. A residual unary factor with a
zero at state a certifies that state has zero global mass. Intersect these unary
supports for each variable; retain original-state maps. An empty domain, or a
zero residual scalar factor, proves zero evidence. These are exact statements,
not numerical truncation. A tiny positive rational must never be deleted.

The bounded first implementation may require every entry of every retained
non-scalar factor on the reduced Cartesian domains to be strictly positive.
Together with nonempty domains and positive scalar factors, this proves every
allowed assignment has positive weight and therefore Z>0. Checking only the
query's component does not establish this witness. Any remaining hard zero is
an optional-route refusal unless a separate valid positivity proof is supplied.
The law is undefined when evidence has zero mass, so even observed/fixed rows
must not be published before the global witness is established.

A first implementation restricted to unary/pairwise residual factors should
refuse higher arity explicitly. The theorem below is more general, but that does
not qualify unimplemented indexing or construction logic.

## 2. Factorwise conditional odds envelope

Let p(x)=W(x)/Z on the reduced domains, with W=product_f phi_f and Z>0.
Fix a variable i, query state a, and competitor state c != a. Factors not incident
to i cancel from the conditional odds. For an incident factor f, let

    l_f(a,c) = min_z phi_f(c,z)/phi_f(a,z)
    u_f(a,c) = max_z phi_f(c,z)/phi_f(a,z),

where z ranges over that factor's other retained coordinates, with evidence
already fixed. Positivity makes every ratio finite and well-defined. At every
full context y=x_{-i},

    product_f l_f(a,c) <= p(c|y)/p(a|y) <= product_f u_f(a,c).

Consequently

    L_i(a) = 1/(1 + sum_{c != a} product_f u_f(a,c))
    U_i(a) = 1/(1 + sum_{c != a} product_f l_f(a,c))

bound p(a|y) pointwise. Taking expectation under the true context distribution
proves L_i(a) <= p_i(a) <= U_i(a). Shared contexts across factors introduce no
independence assumption: the products are pointwise upper/lower inequalities.
Ignoring their compatibility only loosens the bounds.

Exact arithmetic is sufficient. If any arithmetic is rounded, ratios, products,
sums and final reciprocals must be widened in the correct directions. A float
log/exp diagnostic is not a certificate. The reciprocal reverses inequalities.
An empty incident-factor set gives the exact uniform marginal; a one-state
domain gives the exact value one.

## 3. Conditioning the envelope on one neighbor

For j != i and a retained state b of j, restrict j=b in the local contexts above.
Factors incident to i but not j retain their original context extrema. This
constructs L_{i,a;j}(b), U_{i,a;j}(b) satisfying, for every compatible context,

    L_{i,a;j}(b) <= p(X_i=a | X_{-i}) <= U_{i,a;j}(b)
    whenever X_j=b.

The tower property, not an independence approximation, gives

    p_i(a) = sum_b p_j(b) E[p(X_i=a | X_{-i}) | X_j=b].

If the current certified marginal box for j is l_j <= p_j <= u_j, then

    p_i(a) >= min_{v in B_j} sum_b v_b L_{i,a;j}(b)
    p_i(a) <= max_{v in B_j} sum_b v_b U_{i,a;j}(b),

where B_j = {v: l_j <= v <= u_j, sum_b v_b=1}. The true p_j lies in B_j.
No claim that every vector in B_j is realizable by the model is needed; enlarging
the feasible set is conservative.

In particular, never replace the joint neighbor law by a product of marginal
boxes. Choosing one neighbor at a time and intersecting the resulting valid
bounds is sound on arbitrary cycles.

## 4. Exact greedy box-simplex optimization

For min c·v over B_j, initialize v=l_j and remaining mass R=1−sum l_j. Sort
coefficients c ascending, breaking ties deterministically; assign each state up
to capacity u_j−l_j until R=0. The maximum uses descending coefficients. An
exchange argument proves optimality: if a larger coefficient receives mass
while a smaller one has capacity, moving mass lowers the objective. Exact
rational sorting, capacity and objective arithmetic suffice.

Feasibility requires 0<=l_j<=u_j<=1, sum l_j<=1<=sum u_j. Invalid boxes are a
certificate defect, not an invitation to clip/renormalize. A resource refusal
may abandon this candidate update, preserving the last fully checked box.

## 5. Cyclic iteration and stopping

Initialize with the valid local bounds (or [0,1] where no useful bound is known).
Each update intersects an old box with bounds obtained from currently certified
neighbor boxes. By induction every box still contains the same true marginal.
This remains sound with sequential/asynchronous updates, arbitrary graph cycles,
repeated updates and early stopping. There is no mixing assumption and no PAC
risk to spend. Convergence to the true marginal is not asserted.

Optional simplex tightening is also valid:

    l_i(a) <- max(l_i(a), 1−sum_{c!=a} u_i(c))
    u_i(a) <- min(u_i(a), 1−sum_{c!=a} l_i(c)).

Use a coherent snapshot for a combined update, or rely on the same valid-box
induction for each sequential coordinate update. Never publish an unfinished
invalid pair of endpoints. A requested subset may use auxiliary boxes of other
variables for tightening, but those are construction work, not free answers or
additional requested outputs.

## 6. Publication and inherited contract

Map reduced states back to the original inventory. Removed unary-zero states
have exact zero probability; singleton domains have exact one; evidence states
are exact indicators, all contingent on the global positive-mass witness.
For an interval [L,H], midpoint (L+H)/2 is epsilon-safe exactly when H−L<=2epsilon.
If the established publisher uses a different point, check its radius against
both endpoints. Use EXACT only for a proven point enclosure, otherwise
DETERMINISTIC. The currently inherited public contract requires the interval box
(with missing states at [0,1]) to meet the simplex; coordinatewise points need
not form a normalized vector. Do not add an unproved normalization promise.

Deterministic local and propagated intervals are simultaneously valid for every
coordinate. They may be intersected with other deterministic enclosures without
risk splitting. Reusing PAC boxes would require accounting for their joint
failure event; the proposed first pass should not do that implicitly.

All construction, admission, source reading, final diagnostics and publication
remain inside the request/attempt deadline and ownership/accounting boundaries.
No valid bounds after a late authoritative timestamp may be published merely
because the local proof was sound earlier.

## 7. Adversarial controls worth retaining

- Two-variable asymmetric and nonbinary models with factors in reversed scope
  order; independently enumerate truth and every conditional context.
- A three-cycle with strongly correlated neighbors: one-neighbor LP must contain
  truth; a fake product-of-neighbor-marginals implementation should fail.
- Evidence turns a pairwise factor into a unary zero; verify original-state map.
- Tiny positive rationals far below binary64 range must remain positive.
- Conflicting unary supports or a disconnected zero scalar suppress all rows.
- A disconnected hard-zero component must prevent the route's positivity claim.
- Factorless and one-state variables, observed queries, empty query inventory.
- Greedy LP on exact corners, ties, zero capacities, degenerate simplex and
  infeasible boxes; compare small cases against vertex enumeration.
- Every cyclic iterate contains independently enumerated marginals and never
  widens previous bounds; deadline/refusal retains only complete valid updates.
- Reciprocal direction and interval endpoints checked with exact fractions.
- Bit/memory admission before large rational products, matrices, sort scratch or
  factor slices; polls within nested cardinality loops.
- Whole-variable completion reported separately from many certified rare states.

## 8. Evidence and limits motivating the proposal

A read-only floating diagnostic over exposed protein models found narrow local
bounds for many rare states after unary-zero deletion: 1jer 954/1421 coordinates
and 14/96 complete variables; 1aie 540/765 and 3/26; 1npl 1048/1526 and 12/94;
1qt9 769/1230 and 15/83. These are NOT certified production results. The local
bounds had no useful effect on Grids_15/17. For 1jer's prior query variable22,
the diagnostic narrows30/36 coordinates, not the entire query. Production
exact arithmetic, constructor cost and integration must be measured separately.

This is not a general solution of dense inference. It provides cheap, exact
outer bounds whose usefulness depends on the local conditional odds and the
quality of marginal boxes. Strong frustration can leave all bounds broad.
The experiment must keep partial accuracy, complete variables, complete requests,
construction cost and total end-to-end cost distinct.
