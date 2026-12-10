# FM44 | Conditional responses with two ways to integrate

## Scope and claim

Take a finite strictly positive MARKOV network of rational factors of arity at most two, with a consistent hard observation. Ask for all states of any nonempty subset of unobserved variables. Every assignment remaining after slicing has positive weight. We preserve repeated factors, transposes, unary shifts and the effect of evidence. Positive constants cancel in ratios. Multiplying lower and upper powers of two for the original entries and allowing for the number of free assignments gives an intentionally broad bound on the original clamped mass. Neither computational path estimates a ratio from two uncontrolled estimates.

Write $I_{ia}$ for the indicator that variable $i$ takes state $a$. If $C$ contains $i$, then

$$\mu_{ia} = E_\pi I_{ia} = E_\pi Y_{ia},\qquad Y_{ia}(x)=P_\pi(X_i=a\mid X_{-C}=x_{-C}).$$

**This is the common computation.** A separator can make the outer law cheap enough to sum. Otherwise we can sample its marginal at random visits to a region, with a separately verified mixing argument. The requested output is always in original variable coordinates. The algorithms share the input and the conditional-expectation identity. The implementation has separate numerical kernels. The selector in solve.py is a limited structural rule. It has no calibrated cross-route cost model.

## A. A variational mixing certificate

### Proposition 1. Block completion and a diameter bound

Group the free variables into disjoint regions $C$. Let $v_C(s)$ concatenate the original one-hot vectors of a joint regional state $s$. After double centering each log pair table across regions, write the exact law as

$$\pi(x)\propto \exp\{\sum_C a_C(x_C)+v(x)^T A v(x)/2\}.$$

Here $A$ is symmetric with zero within-region blocks. Row and column terms, every within-region interaction and the evidence contributions are part of $a_C$. For any symmetric block-diagonal $D$, replacing $A$ by $A+D$ and subtracting $v_C^TD_Cv_C/2$ from $a_C$ leaves every weight unchanged. For singleton regions only the diagonal of each self block even enters that subtraction. The physical sampler always uses the original rational factors, so no numerical compensation is needed.

Suppose block-diagonal matrices $D,E$ satisfy

$$P=A+D\succeq0,\quad R=-A+E\succeq0,\quad S=D+E,$$
$$\max_{C,s,t}(v_C(s)-v_C(t))^TS_C(v_C(s)-v_C(t))\le 4(1-m),\quad m>0.$$

Then the uniform random-scan heat bath on the $b$ regions is positive semidefinite, reversible and has spectral gap at least $m/b$.

**Proof.** Factor $P=BB^T$ and introduce an auxiliary standard Gaussian $z$ with interaction $v^T Bz$ and the adjusted local energies. Integrating $z$ returns the original weights by its moment generating function. Conditional on $z$ the regions are independent. Their concatenated conditional covariance $C_z$ is block diagonal. For any unit vector $w$, the scalar variance of $w^TS_C^{1/2}v_C$ is bounded by a quarter of its squared range. This gives $S^{1/2}C_z S^{1/2}\preceq(1-m)I$. As $0\preceq P\preceq S$, also $\|B^TC_z B\|\le1-m$, by comparing $C_z^{1/2}PC_z^{1/2}$ and $C_z^{1/2}SC_z^{1/2}$. No invertibility of $P$ or $S$ is needed.

The negative log density of $z$ has Hessian $I-B^TC_z B\succeq mI$. For any function $f$ of the discrete state, $g(z)=E[f|z]$ satisfies $\nabla g=B^T\operatorname{Cov}(v,f|z)$. Directional Cauchy–Schwarz gives $\|\nabla g\|^2\le (1-m)\operatorname{Var}(f|z)$. The Brascamp–Lieb variance inequality and total variance imply

$$\operatorname{Var}_\pi(f)\le m^{-1}E\operatorname{Var}(f|z)
\le m^{-1}\sum_C E\operatorname{Var}(f|z,X_{-C})
\le m^{-1}\sum_C E\operatorname{Var}(f|X_{-C}).$$

The middle inequality is tensorization for the conditional product. The last inequality removes conditioning in expectation. Dividing the sum by $b$ gives the scan Dirichlet form. Each regional update is an orthogonal conditional-expectation projection, giving the other two properties. ∎

Taking $D=-\lambda_{\min}(A)I$, $E=\lambda_{\max}(A)I$ for singleton regions recovers the old sufficient width test. The larger feasible set is convex in $D,E$ and the supported margin for fixed regions. The code searches a restricted subfamily. In particular failure of its fit is inconclusive about mixing.

### What the optimizer and the checker actually do

- The adaptive construction greedily matches disjoint edges of maximum absolute centered log entry at least 0.60 when the joint table has at most 16 states. Unmatched variables stay single. This is a heuristic with a measurable failure boundary. Strong edges moved inside a region disappear from $A$. Larger regions pay for a larger feature diameter and conditional table.
- geometry.propose removes the all-ones directions with orthonormal contrasts. Region features are scaled by $1/\sqrt{|C|}$ so their diameter is at most $\sqrt{2}$. The interaction matrix is scaled inversely. The proposal takes at most 26 projected gradient steps on a log-sum-exp smoothing of spectral width. The gradient is the difference between two Gibbs-weighted spectral projectors restricted to free blocks. The best observed ordinary width, including the zero eigenvalues, determines the proposal. A scalar ablation ties each block to a multiple of identity. Extreme initial widths can skip fitting. No trained weights or passed benchmark IDs enter the optimizer.
- Let $L,U$ be the two proposed Gram factors mapped back to the original feature coordinates. The optimizer, eigensolver, orthogonality and reported objective can all be wrong without changing the certificate. For $G=LL^T$, find $\rho_+$ bounding the maximum absolute row sum of the off-block discrepancy between $G$ and $A$. Then $D=\operatorname{blockdiag}(G)+\rho_+I$ works because $A+D-G$ is positive semidefinite by symmetric diagonal dominance. Apply the same construction to $UU^T$ and $-A$. Enumerate the actual state differences in each small region to prove the diameter condition.
- geometry.centered obtains nearest natural log ticks at spacing $2^{-40}$ via 100-bit MPFR from positive rationals. In the admitted range $|\log x|\le 600$ up to grid slack, rounding the argument and correctly rounding the log cost much less than a tick. Two ticks cover input, log and tick rounding. Center by integer means with a single floor, giving at most $4\cdot2+1=9$ ticks. Adding $9d$ per row pays for the whole $d$-dimensional input error. Independent replay.py uses 160-bit directed brackets and a four-corner definition.
- Quantize $L,U$ to $2^{-20}$. Signed integer Gram products have at most 1,024 terms bounded by $2^{42}$ each. Residual row sums have an overflow guard. A diameter difference has at most four nonzeros of magnitude one. Its quadratic form on the two diagonal Gram blocks fits signed 64-bit, and the residual correction uses Python integers. The check uses exact ticks and a rational $m$.

### A worked triangle and a strict separation

Three binary variables have unary $(2,1)$ at site 0. Each edge pays $r$ for equality and 1 otherwise, with $r_{01}=r_{02}=2$, $r_{12}=3/2$. In contrast direction $b=(1,-1)/\sqrt 2$, each edge contributes $(\log r)bb^T$. Set $x=\log2,\ y=\log(3/2)$. Ordinary width is $\sqrt{8x^2+y^2}\approx2.002006$ and misses the test. Add $ybb^T$ only at site 0. Its energy correction is constant. Contrast eigenvalues are $-y,y\pm\sqrt2 x$, so a further uniform shift yields width $2\sqrt2 x\approx1.960516$. That gives a strictly positive margin on exactly the same law. This is an explicit feasible witness, independent of how well the descent solves it.

For neighbors 00, 01, 10, 11 the response for state 0 of site 0 is respectively $8/9,2/3,2/3,1/3$. Summing the eight weights gives $Z=69/2$ and state-zero probabilities $2/3,13/23,13/23$. One cannot average the four responses uniformly. The surrounding states have their own model weights.

## B. A direct confidence calculation on visits

### Proposition 2. Spectral harmonic bound

Write $P_0$ for the uniform scan, $Q$ for conditional expectation over a particular region, $p=1/b$ and $g=m/b$. In stationarity the states outside that region, observed at successive selections of the region, have transition operator

$$K=pQ(I-P_0+pQ)^{-1}Q.$$

After a selected update, between zero and infinitely many nonselected moves occur before the next selection. Summing their geometric series gives the inverse, which exists since $\|P_0-pQ\|\le1-p$. On centered functions $I-P_0\succeq gI$. Inverse order and compression give $K\preceq p/(g+p)I$ there. The operator is reversible and positive semidefinite and its gap is at least $\eta=m/(1+m)$. This is the DGP10 local-clock argument. The first outside state at a visit has the stationary marginal because every individual update preserves stationarity and the scan choices are independent.

For any such chain let $Y\in[0,1]$ be the conditional response and $\mu=E Y$. Fix a positive shift $c$. Define $H=(Y+c)/(\mu+c)$, $\rho=1-\eta$ and $F=H/(\eta+\rho H)$. Then $E H=1$ and

$$E_\pi\prod_{j=1}^M F(X_j)\le1.$$

**Proof.** The spectral bound gives $K\preceq\rho I+\eta\Pi$, where $\Pi$ is projection on constants. With $D_F$ denoting multiplication by $\sqrt F$, the upper operator for $D_FKD_F$ is $\rho F+\eta\sqrt F\otimes\sqrt F$. This is at most $I$ by weighted Cauchy–Schwarz, since $\eta E[F/(1-\rho F)]=E H=1$. Positivity gives norm at most one. Thus the path product has expectation $\langle\sqrt F,(D_FKD_F)^{M-1}\sqrt F\rangle\le E F\le1$ by concavity. ∎

Use $\log F\ge 1-1/F=\eta[1-(\mu+c)/(Y+c)]$. Markov's inequality now gives a direct one-sided lower confidence bound at a fixed checkpoint, with error at most $\exp(-\ell)$,

$$\mu \ \ge\ \max\left(0,\frac{M-\ell/\eta}{\sum_{j=1}^M 1/(Y_j+c)}-c\right).$$

Apply the same formula to $1-Y$ for the upper end. A fixed six-shift set is $1/16,1/4,1,4,16,64$. A union bound covers all shifts, directions, original coordinates and local checkpoints. This avoids estimating a population second moment. The price is a support-dependent penalty and the looseness of the log inequality. The bound is conservative for a nonconstant observable at a fixed shift even as $M$ grows. The shift grid has a finite upper end, so the implemented guarantee need not reach arbitrarily small epsilon.

**Counterexample.** For a fair binary stationary chain $K=\rho I+(1-\rho)\Pi$ and $H=1+b(2Y-1)$ with $Y$ the state, the naive two-factor expectation is $1+\rho b^2>1$. Even the corrected product need not be a supermartingale. With $\rho=b=1/2$, $E[F_2|Y_1=1]=.75(1.2)+.25(2/3)>1$. Reoptimizing a shift freely on a path or stopping at an uncharged time would need another argument.

### Risk and execution

An exact lower bound on every normalized regional factor divided by its maximum, and the product state count, give $\pi(x_0)\ge 2^{-B}$ at the all-zero start. The usual $L^2$ contraction from that state bounds total variation by $2^{B/2}e^{-gt}/2$. The implementation burns at least $(.347B+\log(2/\delta))/g$ steps, with integer upper rounding of the logarithm. This spends at most $\delta/2$ once on the entire future trajectory. The checkpoint plan begins at 4,096 local visits and grows by a factor of 1.5 rounded down, ending before $2^{26}+1$. For $K_0$ original coordinates, $J$ checkpoints and $s$ shifts, $\ell$ upper bounds $\log(4K_0Js/\delta)$. Each completed local snapshot, including the last chosen by runtime, is in this finite family. No independence across sites is used.

The native code precomputes oriented rational-product tables on regional states, normalizes each by its exact maximum and rounds once to binary64. A site has at most 511 neighbors, at most 16 states and a proved all-state product lower bound $2^{-800}$. Every positive intermediate is normal, and products, sums and normalized probabilities cost under $2^{-41}$ absolute probability error by the standard product bound with fewer than 2,048 rounding factors of size $2^{-53}$. The code rejects a threshold within $2^{-37}$ times the total of a tested cumulative boundary. This pays for the 53-bit cell, multiplication, cumulative error and the comparison. Ambiguity withholds the entire result. Null visits count. Regional response masks sum exactly those joint states mapping to the requested original state.

Subtracting the same pad before inversion and adding two fixed-point ticks to each reciprocal gives an upper sum in units $2^{-32}$. The smallest denominator is above $1/16-2^{-36}$. Division roundoff and denominator rounding contribute far less than a tick. Each sum is below $2^{63}$. For positive numerator, using this upper sum only weakens a lower bound. A nonpositive numerator yields zero after clamping. Python integer floor division and complement on a $2^{-40}$ grid enclose both ends. A simultaneous simplex intersection is followed by an integer feasibility search for the smallest common endpoint radius and a normalized point. Empty intersections, late or wide answers cannot count as completion.

**Assumptions.** The probability theorem is for ideal independent random bits. The implementation uses reproducible std::mt19937_64 with fixed experimental seeds as a surrogate. No information-theoretic randomness guarantee is claimed for those streams. The failure event is an erroneous publication in a request, without conditioning on completion. IEEE round-to-nearest binary64, no reassociation or fast math, correct rational conversions, standard MPFR and the stated resource owner are assumed. Offline algebraic replay checks the supplied observed statistics. It cannot authenticate a random path or replace a production arithmetic and resource review.


## C. Deterministic integration of the same responses

Take a binary vertex cover $C=L\cup H$ with no edges between its two parts. The remaining sites $R$ have no mutual edge. Internal cover edges are allowed inside either part. In split.partition we try two-coloring, then two-coloring after the removal of one vertex, then reinsert that vertex into the cover and verify all edge obligations. This is a sufficient search and can miss valid covers. The remaining conditional law factorizes. For assignments $u,v$ to the two halves, precompute tables

$$a(u),b(v), f_{jy}(u), g_{jy}(v),\quad j\in R,\ y\in\{0,1\}.$$

Cover-only factors go into $a,b$. Each right unary goes into $f$ exactly once. Each cross factor goes into the feature for its incident half and right state. The inputs are independently rescaled by positive constants, which cancel in every probability. Then

$$s_j=f_{j0}g_{j0}+f_{j1}g_{j1},\qquad W(u,v)=a(u)b(v)\prod_{j\in R}s_j.$$

**Proposition 3.** The partition sum in scaled units is $\sum_{u,v} W(u,v)$. The state-one numerator of a right variable is $\sum W f_{j1}g_{j1}/s_j$. On either half, first sum $W$ over the other half, then sum matching rows for each requested bit. Divide all requested numerators by the same global sum. This follows by distributing the independent leaf sums and, for a requested leaf, fixing its state in exactly one of them. Unconditioned variables and removed positive constants never create a second normalization. At least one assignment has mass. No support conclusions are drawn from a rounded point.

**Worked example.** Three binary sites $u,v,y$ with uniform unary weights. Let the left edge favor equality by 3 and the right edge by 2. For $u=v=0$ the leaf products for $y=0,1$ are $(6,1)$. For $(u,v)=(0,1),(1,0),(1,1)$ they are $(3,2),(2,3),(1,6)$. Thus the mass table is $[[7,5],[5,7]]$. The state-one leaf numerator is $1+2+3+6=12$, and $Z=24$. Each half has row masses $(12,12)$. This small symmetry illustrates the calculation. The actual implementation makes no symmetry assumption.

**Work.** Write $h=2^{|L|}, w=2^{|H|}, r=|R|, q=|R\cap Q|$ for query set $Q$. Construction uses $O((h+w)|F_{\rm input}|)$ as a loose bound. The native pass uses $hw r$ leaf sums, $hw q$ leaf responses and row/column reduction. Final recovery is $O((h+w)|Q|)$. The code stores $(h+w)(1+2r)$ feature cells plus $hq$ accumulated response cells, side masks and small tiles. No $h\times w$ mass table is materialized. This keeps exponential time in the cover and reduces storage relative to a full table. Compared with the accepted Gray stream, it spends memory to remove repeated tree updates and expose independent inner loops. Accepted streaming can use much less memory. The $2^{30}$-row example still processes every row. No lower-bound or complexity-class claim follows.

### Finite precision for the split path

1. Merge repeated exact rational factors first. Divide each table by one strictly positive rational, a rounded approximation to the geometric mean. Any positive scale works. The code keeps original-scale exponent bounds in the input binding. The returned scaled mass is diagnostic.
2. For a cross edge expand its base-two log in signs as $c+a x_i+b y_j+J_{ij}x_i y_j$. The four coefficients are signed quarter sums of the table entries in log units. For any prefix of processed leaves and any complete cover state set the unprocessed leaf signs to zero in the interaction term. Its magnitude is at most $\sqrt{|C|r\,\|JJ^T\|_\infty}$ by Cauchy–Schwarz. This includes any leaf ordering. Pay the sum of absolute values for the other coefficients and the maximum absolute log for each non-cross factor. split.normalize_and_bound uses MPFR at 110 bits and $2^{-30}$ log ticks. Each rescaled entry has log magnitude below 128 in the admitted range. Two ticks per entry suffice. In units of four times the tick denominator the total rounding charge is 8 per cross edge since each assignment selects one entry. Form the Gram bound on the rounded interaction using Python integers and round the square root upward.
3. If this exponent bound is $b_0$, each partial mass before summation lies between $2^{-b_0}$ and $2^{b_0}$. Marginalizing leaves and summing cover states adds at most $r+|C|$ positive bits. Require $b_0+r+|C|<960$. Half leaf products are separately bounded by 400 bits in magnitude using incident absolute logs. Full state-one response ratios are at least $2^{-801}$. A term $W Y_j$ cancels the same leaf sum in exact arithmetic, so its ideal value has the restricted-mass bound. This avoids a spurious underflow bound from multiplying unrelated extremes.
4. For binary64 round-to-nearest let $u=2^{-53}$. A positive sum inherits the extrema of its input relative errors and one more rounding. Products and divisions add path counts when bounds are expressed as $(1-u)^{\pm d}$. Up to 4,096 table entries on a complete term path contribute a conversion and a multiplication each. Count another two such paths for a leaf ratio and one more full path for the denominator. At most 256 leaf sums occur per path. Each accumulator has at most two nested dimensions of length $2^{15}$, plus fixed 16-lane tile reductions. For the right response it reduces groups of up to 128 consecutively with 16 lanes, accumulates at most 256 such groups, then sums at most $2^{15}$ rows. For the cover it sums at most $2^{15}$ rows or columns on each of the two axes. Thus even $2^{18}$ rounding factors bound a final quotient, including both sums. This gives less than $2^{-34}$ absolute error for a probability. This reasoning uses the positive additions and multiplications in the specified strict build, including standard NumPy reductions. The range margins above absorb all intermediate perturbations. Convert the two final floats to exact rationals before dividing so even a very small positive probability need never be divided in binary64. Round and clip on the $2^{-40}$ grid, form state zero by exact subtraction, and widen by $2^{-30}+2\cdot 2^{-40}$. This publishes a deterministic numerical enclosure.
5. A useful stress case has a center and seven leaves, with each edge equal to $2^{86}$ or $2^{-86}$ depending only on the center. One true state has probability $1/(1+2^{1204})$. A naive final float quotient rounds it to zero. The implementation can still return a zero grid point, accompanied by a positive upper endpoint. All states remain structurally possible.

There is no standalone machine-checked proof of the C++ compiler or host arithmetic. test_fm44.py includes exact enumerations, the shifted triangle, a mixed-region trajectory replay, ambiguous decisions and the extreme star. Full admissibility, ledger transfer, platform certification and regression qualification remain open.

## Provenance and relationship to prior work

- Within the project, see src/pgm/algorithms/quotient/{coarse_envelope,lifted_decoder,global_optimize,joint_proposal}.py for the exact/approximate quotient and capped proposal lineage, block/{blockres,integrated}.py for the exact/PAC split, and response/{spectral_witness,heatbath_native.c,response_certificate,spectral_heatbath_run} for DGP10. The present fitting target is a proof of mixing of the unchanged target. No importance cap or feasible proposal is needed. Historical DGP10 reviews correct the scale of the moment diagnostic. Direct accepted response is the appropriate comparator here. This construction retains the local clock, replaces the moment and mean inference, and has a separate kernel. It never infers that the old correction alone would close a cell.
- Conditional enumeration and grouped products are established machinery. The accepted structural/stream_kernel.cpp uses Gray traversal, maintained product trees and prefix/suffix recovery. The FM41 reference uses GMP and integer bins. The FM44 deterministic contribution is the particular tiled split, query recovery and pre-execution signed range proof. The independent small truth implementation also factors a cover into two halves. The large GMP comparison is more algorithmically independent.
- [Bauerschmidt and Bodineau, 2019](https://arxiv.org/abs/1712.03676) use Gaussian decomposition and convexity for high-temperature spin systems. [Eldan, Koehler and Zeitouni](https://arxiv.org/abs/2007.08200) give a spectral-width-type Glauber result for Ising models. [Wohrer, eq. 19](https://arxiv.org/abs/1803.02598) discusses optimizing free Ising diagonal entries for a latent representation, minimizing trace subject to positivity. Our search targets width on contrasts and checks two separate completions against regional feature diameters.
- [León and Perron](https://www.stat.berkeley.edu/~aldous/260-FMIE/Papers/leon.pdf) and [Fan, Jiang and Sun, Lemma 22](https://jmlr.org/papers/volume22/19-479/19-479.pdf) supply the comparison and rank-one spectral machinery. The transform above solves that spectral equation at root one. [Waudby-Smith and Ramdas](https://arxiv.org/abs/2010.09686) motivate betting on bounded means. Here the dependence correction and the fixed-checkpoint union are essential.
- The mathematical claims above have self-contained derivations apart from the standard variance, tensorization and norm inequalities. The findings are a research synthesis and a measured improvement over this repository. No priority claim is made for the individual ideas.
