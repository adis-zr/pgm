# DENSE-QUERY-3 · Four boundary responses

## Claim and scope

Consider the finite, strictly positive pairwise law and four-label singleton request specified in [DESIGN.md](DESIGN.md). Assume exact parsing and rational arithmetic, correct directed MPFR enclosures, the pinned signed comparison and innovation concentration results under their hypotheses, strict guarded binary64 execution, independent uniform OS bits and faithful execution and transport. Under these assumptions, for **each** prospective decomposed request, the probability of releasing any label outside its claimed enclosure or with point error greater than 1/200 is at most $D=10^{-6}$. This statement makes no promise of publication. The public arm G follows its own existing prospective contract and must pass its actual path checks. [FIELDS.md](FIELDS.md) covers the field checks and [SCORING.md](SCORING.md) covers cross-request comparisons.

## Recovering the original probability

The research route checks empty evidence, four states, one unary per vertex, strictly positive complete tables, simple connected edges, a unique bridge and complete cliques of at least three sites on either side. It orients the bridge away from the component containing the queried non-endpoint Q. A reversal in UAI order changes the indexing as well as the scope. Sorting the four whole columns of the oriented table as numerical rational vectors retains a bijection $b(j)$ to the observed labels of B. Exact nonzero determinant implies distinct columns. There is no normalization before the sort. Site remapping is bijective within each component and preserves all four public label identities. A second graph algorithm independently checks the orientation, components and every retained table.

Write $U(l),V(s)$ for the products after removing K, and $f_j(i)=K(i,b(j))$. Define
$$
 Z_j=\sum_l U(l)f_j(A(l)),\quad W_j=\sum_{s:B(s)=b(j)}V(s),\qquad
 p_j(x)=\frac{\sum_{l:Q(l)=x}U(l) f_j(A(l))}{Z_j}.
$$
Every term is positive and each summation domain is nonempty. Grouping the joint sum by B gives $Z=\sum_j W_jZ_j>0$. The numerator for label $x$ has the same terms times $p_j(x)$. In particular $p_j$ is the full conditional response given that B label. With $a_i$ the A marginal of left law zero, $t_j=W_j/\sum_m W_m$, define
$$
 r_j(a)=\sum_i a_i f_j(i)/f_0(i)=Z_j/Z_0,\quad
 h_j(a,t)=\frac{t_j r_j(a)}{\sum_m t_m r_m(a)},\quad
 P(Q=x)=\sum_j h_j(a,t)p_j(x).
$$
The expectation cancels the first absorbed column exactly, so $r_0=1$. All ratios are bounded below by the minimum of the 16 positive cell ratios. This bounds the denominator away from zero on the **closed** simplex, even at a vertex. Both $h$ and the original answer sum to one. The identity uses four left laws in sorted order, with Q and A requested together in the first. Each column multiplies exactly one A unary and every other internal factor stays unchanged. When solved, R has the original B unary and no bridge. No joint Q,A table, partition-function estimator or independence of the two statistics is needed. The unequal-column-scale example in the exact controls checks why $t$ cannot replace $h$.

## Feasible boundary information

For any box of probabilities with endpoints $l_i,u_i$ and unit sum, first reject invalid endpoints or $\sum l_i>1$ or $\sum u_i<1$. Filling from the lower endpoints proves sufficiency. Fixing coordinate $i$ and applying the same test to the rest gives its exact projected interval
$$
 [\max(l_i,1-\sum_{k\ne i}u_k),\ \min(u_i,1-\sum_{k\ne i}l_k)].
$$
Apply this to each subanswer, retaining one common feasible vector $a$ and one common $t$. Projection of the Q marginals makes each one-coordinate endpoint attainable locally. Forgetting their remaining dependence on $a$ and one another only enlarges the feasible set.

At level 0 allow the full simplex for $t$. For fixed positive ratios the map $t\mapsto h$ covers that simplex by taking $t_j$ proportional to $h_j/r_j$. Thus each label spans exactly the least lower and greatest upper response in the relaxation. At level 1 condition on every R site other than B. B has four weights between $L_j$ and $U_j$ formed by multiplying the unary by the minimum and maximum respectively on each incident right edge at that B label. The conditional probability increases in its own weight and decreases in all others. Consequently
$$
 \frac{L_j}{L_j+\sum_{k\ne j}U_k}\ \le t_j\le\
 \frac{U_j}{U_j+\sum_{k\ne j}L_k}.
$$
These inequalities hold pointwise before averaging, so they need no assumption on the neighbors' joint distribution. At level 2 align B labels, intersect the checked right box with the incident bounds, and impose the simplex. F buys this solve after the four successful left calls even if an earlier test would have succeeded. F's earlier gates are reconstructed offline. A advances only on an insufficient gate. An empty intersection is an alarm. Exhausting the levels with a wide answer is a refusal.

## Why vertex pairs suffice

For one label fix its four lower endpoints $d_j$ to minimize and upper endpoints to maximize, since the normalized weights are nonnegative. The objective is
$$
 \Phi(a,t)=\frac{\sum_j t_j r_j(a)d_j}{\sum_j t_j r_j(a)}.
$$
For fixed $t$, express $a$ as a convex combination of feasible vertices. The objective is the combination of their objectives with weights proportional to their original coefficients times their positive denominators. One vertex is at least as good as the optimum in the chosen direction. Hold that vertex fixed and repeat for $t$. Compactness gives attainment. The same argument applies to each $h_j$ and to the linear $r_j$. The two optimizations retain a single shared $a$ for all columns at a given witness. Different label extrema need not use the same witness. No quotient of separately optimized numerator and denominator is used.

A box cut by one sum constraint has at most one non-endpoint coordinate at any vertex. Otherwise a small exchange in both directions is feasible. Filling the upper endpoints first, then the free coordinate and then leaving the rest at their lowers realizes each vertex in one of the 24 orders. The verifier instead fixes three entries to endpoints and solves for the remaining one in at most 32 trials before deduplication. Positive cross multiplication gives exact comparisons. [COST.md](COST.md) accounts for operand growth. For fixed local responses the movement due only to unresolved weighting is bounded by
$$
 \min\left(1,\frac12\sum_j(h_j^+-h_j^-)\right)
 \left(\max_j p_j^+(x)-\min_j p_j^-(x)\right).
$$
Indeed the positive and negative parts of a difference of two probability vectors have the same total mass, bounded by the first factor. Local variation is separately included in the publication box.

Conversely, even perfect local information cannot make the level-0 worst-case radius smaller than half the largest certified interval separation between any two responses on any label. The simplex includes both pure responses and the triangle inequality forces that radius. This is a lower bound only. For example the four unit vectors give a midpoint of 1/2 on every coordinate whose sum is two. The optimal normalized continuous radius there is 3/4. This uncertainty-set result does not bound the cost of exploiting more information about R.

## Normalized dyadic publication

Project the four resulting endpoints onto the simplex, round lower bounds down and upper bounds up in units of $1/G$, $G=2^{40}$, then project again. Both projections preserve all feasible truths and the rounding is outward. In integer ticks $[L_i,H_i]$, a normalized point in the box with worst endpoint distance at most integer $e$ must belong to
$$
 [\max(L_i,H_i-e),\min(H_i,L_i+e)].
$$
Nonempty intervals whose endpoint sums bracket $G$ are necessary and sufficient, by integer filling. Feasibility is monotone in $e$. Bisection followed by filling earlier labels first yields the lexicographically greatest point at the least feasible distance. A separate derivation uses widths $d_i$ sorted decreasingly and $c=\min(G-\sum L_i,\sum H_i-G)$. Each width must be at most $2e$ and $\sum(d_i-e)_+\le c$. The latter sum is the largest prefix sum after subtracting $e$ per term, including the empty prefix. Hence
$$
 e_*=\max\left(\lceil d_1/2\rceil,\ \max_{j=1}^4
 \left\lceil\frac{\sum_{i=1}^j d_i-c}{j}\right\rceil\right).
$$
Check feasibility, failure one tick below any positive optimum, the tie rule, every original coordinate and the exact sum. Require $200e_*\le G$. The chosen point then has absolute error at most $1/200$ on the simultaneous coverage event. Width alone would ignore normalization.

## Risk, stopping and evidence

Reserve $D/4$ for L0, $D/6$ each for L1, L2, L3 and R and $D/12$ unused. The sum is $D$. The automatic response share is one quarter of a request and the field gets half that share, so field risks are $D/32$ and four times $D/48$ respectively. No reserve or skipped-call risk is recycled. With $E=271828/100000<\exp(1)$, take the least positive integers $b,\ell$ with
$$
 (2E^b)^{-1}\le d/16,\qquad (16\cdot 2\cdot4k)/E^\ell\le15d/16.
$$
The first pays the entire trajectory burn discrepancy once, the second both tails for every label, target and look. Exact comparison gives $(20,23)$ for both $(d,k)=(D/32,2),(D/48,1)$, and $(18,21)$ for G's singleton field at $D/8$. The pinned public policy also prospectively prices its other opportunities.

Assign potential streams before the request. An erroneous return at any reached look, including under adaptive stopping or a resource cutoff, is contained in the union of prospective error events for all five possible calls. The total field bound is $11D/96$, below $D$. No independence among label errors, target estimates, stopping or publication is used. A simultaneous claim about any fixed set of $m$ requests uses the conservative $mD$ bound, including $24D$ across this panel, $8D$ per two-arm contrast and $4D$ across F histories. Timings and counter comparisons are descriptive observations without a population inference.

[The generator](../../research/dense_query_3/instrument.py) verifies exact reversal of three relocated imports and a single copy of every reached sum before inversion. No decision reads that list. It is transported and charged in A and F. H, C and P retain their own progressive sums. G has the original terminal sums and scalar history only. [Independent replay](../../research/dense_query_3/replay.py) authenticates internal consistency and source binding. It cannot attest unseen OS bits, exact large-model truth, absence of sub-sample RSS spikes or the probability of error conditional on success. A refused trajectory may have no final witness and never creates a release.

## Interleaving the five paths

The field derivation in [FIELDS.md](FIELDS.md) applies conditional on each fixed admissible input. Conceptually give each of the five laws an infinite tape of independent uniform words and a fixed initial state. Equivalently reveal independent fresh OS buffers on demand, preserving any unused buffer in its handle. This equivalence assumes the randomness model also holds under adaptive scheduling. Conditionals, site set, coefficients, support, margin, burn, stride and reporting grid are fixed functions of the bound problem and build. No observations enter their construction. An induction on native batches couples every revealed prefix to the corresponding tape. A pause consumes no steps, changes no coefficients and performs no second burn. The numerical guards either preserve this coupling or refuse. A killed or poisoned handle cannot issue a fresh certificate. Progress records are internal statistics even when local tolerance happens to hold.

Let E be simultaneous inclusion of the true responses, A and B in all available boxes at all 16 looks on all potential paths, with the two tails and four labels charged even on unused sites of the schedule. The component union bound in the preceding section gives failure probability at most 11D/96 for E. On E, every legal combination, even a retrospectively chosen combination of looks, contains the requisite marginals. The exact composition argument is pointwise on E. Conditioning E on reaching a look or surviving publication is unnecessary and could be invalid. This argument permits correlated coordinates and correlated choices of stopping counts. It gives neither independence of the observations nor an empirical coverage estimate. With G's original D ledger a tighter whole-panel union is (4 + 20·11/96)D, with 8·11D/96 for A/F or P/C and 4·11D/96 for F alone. All these events concern the prospective requests including refusals. The panel union of 24D is also valid.

## Forecast and exact finite comparison

For a feasible projected box the missing mass above the lowers is between zero and the sum of widths. The specified center therefore belongs to the simplex by summation and lies in every coordinate interval. Zero total width implies a singleton. Taking halfway endpoints is the image of the entire feasible polytope under a homothety about this center, so it remains feasible. This forecast can exclude truth. It participates only in ordering. Products for a doubling exclude burn because its handle is already live. The driver compares exact nonnegative reductions divided by these positive prices and uses the earliest tied legal action of C. The four tail actions are mandatory in order if reached. Each real decision discards earlier boxes instead of intersecting across time.

Represent a grid state by the subset of doubled left laws and the number of remote increments. Every path visits one additional increment at a time. In any common order the two first stopping states must be comparable. Conversely, for any two comparable sufficient states, realize the smaller one first, add the difference to the larger and then finish unused actions, respecting the remote chain. Earlier success only reduces paid work, even when some later states fail. The required initial sequence precedes this grid and the tail follows its maximum, hence both are comparable with every state. All costs increase strictly per increment because each rate is positive. This proves the order characterization on complete observed grids. Enumeration of the 840 multiset orders and an independent state calculation test the minima, retaining exact ties. Missing observations create no extrapolated state. In particular, a target that must stop during initialization cannot be made to continue to improve a witness. Equal minima are evidence about only that pair of F trajectories, price and legal grid.
