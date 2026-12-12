# What a remote message can change

## Reduction from the original law

The domain here is connected, finite and strictly positive with empty evidence. Every variable has four labels. Each side is a complete graph with at least three vertices, one unary per site and one table per edge. The only cross factor is the discovered cut edge. These restrictions make unsupported multiplicities, constants outside the stated scopes, zero factors, secondary paths and accidental graph disconnections explicit refusals. All retained factors include their original scale. No inference rule reads role labels or the generator. The implementation uses a low-link traversal rooted at the target. The independent verifier counts edges crossing subtrees of a breadth-first spanning tree. Every bridge lies in that tree and yields a one-edge cut. Both tests check clique interiors. Reversing a stored scope reverses the indexing used to form columns. Equality of entire rational vectors defines classes. No projective rescaling is allowed.

Let $U(l),V(s)$ be the products of the left and right factors excluding the bridge. Write $A(l), B(s)$ for their endpoint labels. With oriented columns $f_j$ and right classes $C_j$, let

$$
 Z_j=\sum_l U(l) f_j(A(l)),\quad
 W_j=\sum_{s:B(s)\in C_j}V(s),\quad
 p_j(x)=Z_j^{-1}\sum_{l:Q(l)=x} U(l) f_j(A(l)).
$$

Every sum in a denominator is positive. Grouping the joint sum by class gives $Z_0W_0+Z_1W_1$ and the corresponding numerator has each summand multiplied by $p_j(x)$. The ratio $r=Z_1/Z_0$ equals the expectation of $f_1/f_0$ under the first left A marginal. Therefore $t=W_1/(W_0+W_1)$ gives

$$
 h=\frac{tr}{1-t+tr},\qquad P(Q=x)=(1-h)p_0(x)+hp_1(x).
$$

This identity needs one joint **request** for two singleton marginals on the first left law, one singleton request on the second and optionally one right singleton. It needs no estimate of a product of independent marginals. Right class multiplicities and the B unary are retained exactly. The two possible columns are sorted lexicographically by numerical entry. The implementation absorbs one column into the single A unary in source order and keeps all other factors on its side, with a bijection to local indices. Each resulting law is positive on its whole domain. The [design and exact controls](DESIGN.md) give an example where the substitution $h=t$ exceeds tolerance.

## Conservative arithmetic and stopping

For any marginal box $[l_i,u_i]$ intersected with $\sum_i x_i=1$, nonemptiness requires ordered endpoints and $\sum l_i\le 1\le\sum u_i$. It suffices by filling from the lowers. The exact coordinate range after projection is
$[\max(l_i,1-\sum_{j\ne i}u_j),\min(u_i,1-\sum_{j\ne i}l_j)]$.
For a linear functional start at the lowers and fill the residual in order of increasing coefficients for the minimum, decreasing for the maximum. Exchange of mass from a more expensive allocation proves optimality. Ties use label order. The verifier enumerates all vertices by fixing three coordinates to endpoints. This handles singleton sets and ties as well.

For level 0 take the full unit interval for $t$. At level 1, conditional on all other right labels, B has unnormalized weights equal to the unary times one factor per incident right edge. Minima and maxima over each neighboring label give pointwise lower and upper products. Sum by class to obtain $L_j,U_j$. The class probability increases in its own positive mass and decreases in the other mass, giving $[L_1/(L_1+U_0),U_1/(U_1+L_0)]$ for each configuration. Averaging preserves this bound without any factorization of the neighbor law. At level 2 intersect with the B class sum and the complement of the other class sum from the right certificate.

The partial derivatives of $h$ have numerators $r$ and $t(1-t)$ over the squared positive denominator. Hence both are nonnegative. Equal-direction corners give its range. Each label is increasing in both local probabilities and affine in $h$, so checking both weight endpoints suffices. The uncertainty in weight alone moves label $i$ at most
$(h_{\max}-h_{\min})\max(|l_{1i}-u_{0i}|,|u_{1i}-l_{0i}|)$.
Ignoring dependencies enlarges these sets. The final intersection with the simplex remains conservative. A contradiction is an alarm. Failing the radius test gives no lower bound on intrinsic work.

Project the final box, round endpoints out on the $G=2^{40}$ grid, then project again. In integer ticks a normalized point inside the box with radius at most $e$ exists exactly if each
$[\max(L_i,H_i-e),\min(H_i,L_i+e)]$ is nonempty and their sums bracket $G$. This tests endpoint error, including normalization. Integer filling is sufficient. The producer bisects for the least radius and fills earlier coordinates first. The verifier sorts widths $d_i=H_i-L_i$ decreasingly and uses
$$
 e_*=\max\left(\lceil d_1/2\rceil,\max_{1\le j\le4}\left\lceil(\sum_{i\le j}d_i-\min(G-\sum L_i,\sum H_i-G))/j\right\rceil\right).
$$
Indeed the total additional demand above the lowers is $\sum(d_i-e)_+$, also the reduction from the uppers. Its maximum-prefix expression gives this formula. Removing excess from the last coordinates first gives the same lexicographically greatest point. Check feasibility and failure one tick below, then $200 e_*\le G$. Only this test permits release.

## Where probability enters

We rely on the pinned [field integration proof](../certified_fields/INTEGRATION.md) and [signed comparison](../../research/fm45/BOCHNER.md). No changed gap, score, confidence inversion, site sampler, cadence or look. Every solved subproblem separately checks its positive four-state law, orientation, coefficient saturation and support, initial mass lower bound, mesh and integer Gram residual. Missing global pairs still pay the padded checks. A positive checked margin $m$ gives gap at least $g=m/n$ and $8n$-step gap at least $8m/(1+8m)$. With the zero-start bound $2^{-B}$, burn $\lceil(.347 B+a)/g\rceil$ bounds trajectory distance by $e^{-a}/2$. At each look the complementary harmonic bounds pay two tails per label per target. The strict native guards and reciprocal rounding keep the terminal intervals outward. See [costs](COST.md) for implementation links and operand counts.

Let $D=10^{-6}$ per original query. Reserve $D/4$ for each of three possible requests before any observations, and hold back the last quarter. The unchanged allocation uses $d=D/32$ per direct field. With $E=2.71828<\exp(1)$, take the least positive integers with
$1/(2E^a)\le d/16$ and $128k/E^\ell\le15d/16$. Here $128k=16\times2\times4k$ across all looks. Direct calls give $(a,\ell)=(20,23)$ for both $k=1,2$. G retains its public split and $D/8$ for a planned field, giving $(18,21)$ at one target. Check both inequalities and minimality exactly. No recycling.

One may preassign independent infinite bit streams to all three fixed subproblems. Whether a solve is begun or interrupted, an incorrect returned interval is contained in a prospective error event for that stream, including its full schedule. Without conditioning on stopping, the union over the three fields has probability at most $3D/32$, hence below the reserved request budget. On the complement all deterministic intersections contain the truth and any accepted normalized point satisfies the original four-coordinate tolerance. This includes any correlations between A and Q statistics. Public G uses the existing whole-controller risk contract. The opposite-tilt comparisons use a further explicit union bound as described in [scoring](SCORING.md).

Assumptions include faithful execution, correct integer/rational and directed MPFR operations, strict binary64 with no contraction, independent uniform OS bits and the pinned proof hypotheses. The final sufficient statistics permit inversion, support checks and consistency tests. They cannot retrospectively establish the OS stream, realized path, unrecorded earlier sums, exact large-model accuracy or a conditional guarantee among successes. A refusal can lack a transported Gram witness. Independently verified source properties on that path do not turn it into a certificate.

## Prior work and scope

Leisink and Kappen, [Bound Propagation](https://doi.org/10.1613/jair.1130), JAIR 19 (2003), 139–154, already optimize marginals over constrained boundary distributions and propagate bounds. [Efficient Localized Inference for Large Graphical Models](https://ijcai.org/proceedings/2018/692), IJCAI 2018, uses Dobrushin comparison bounds to guide query-centered expansion. This test fixes a particularly simple boundary, uses an exact two-column reduction and asks if certified local response differences can stop further computation at different depths. It cannot establish novelty, a general dense-graph result or a lower bound against other algorithms.
