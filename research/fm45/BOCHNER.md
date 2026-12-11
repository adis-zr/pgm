# FM45 | A one-sided gap certificate for categorical heat bath

The key operation is to keep the sign of every weak interaction until the interactions have been summed over the graph. A two-site identity makes this possible. Its leading term is a quadratic form in the conditional covariances of the *same* test function at every site. The remaining error can be bounded uniformly over all exterior configurations and charged at second order in each weak edge.

This note proves a sufficient condition in exact arithmetic. It applies to the original conditional law. It supplies a gap bound for the sampler, leaving confidence inversion, random-bit assumptions, finite-precision acceptance and resource accounting to the execution layer.

## 1. The claim and the quantities to compute

Fix consistent evidence and a finite, strictly positive pairwise law on the remaining variables. Take a fixed partition into $b$ disjoint regions. A region can be a single variable. Index regions by $i$, let $X_i$ denote the joint regional state, let $k_i$ be its number of states and let $v_i(x)$ be its feature vector. For example, $v_i$ can concatenate one-hot encodings of the original variables in the region. Suppose

$$
\log\pi(X)=\text{constant}+\sum_i a_i(X_i)
   +\sum_{i<j} v_i(X_i)^\top A_{ij} v_j(X_j).
$$

All terms internal to one region are in $a_i$. Combine all cross factors on the same pair before taking contrasts, respecting their original axes. Row or column offsets can be absorbed in the local energies. Write $A_{ji}=A_{ij}^\top$ and $A_{ii}=0$.

For each pair let $d$ be any nonnegative upper bound on the natural-log cross-ratio diameter

$$
\max_{x,x',y,y'} |(v_i(x)-v_i(x'))^\top A_{ij}(v_j(y)-v_j(y'))|.
$$

The bound is unchanged by exterior fields, even very strong ones. An upper bound rounded outward can be used throughout. Choose which edges to retain for the signed quadratic form. Let $A_*$ agree with $A$ on retained edges and be zero on every other block. **Omitting an edge here only changes the proof.** Every factor is still present in the conditional update.

For a retained edge with $0\le d<1$ define

$$
\alpha=d/4,\qquad t=\alpha^2,\qquad
K^2=\frac{(d/2)^2}{1-(d/2)^2}\frac{1+\alpha}{1-\alpha},
\qquad E=\frac{1+d/2}{1-d/2}\ge e^d.
$$

The exponential bound follows by differentiating $\log E-d$. For $k=\min(k_i,k_j)$ take

$$
C_2=\sqrt{1/12},\qquad
C_k=\sqrt{27(k-1)/256}\quad(k\ge3).
$$

Rounding $C_k$ **up** to a multiple of $10^{-4}$ is safe, including when the code adds one tick to an exact grid value. A constant one-state site can be eliminated into local terms. The sharp mode of gap45.py takes the first applicable oscillation coefficient from the following subset of the bounds in [OSC.md](OSC.md).

| Upper endpoint for $d$ | $o(d)$ |
|---:|---:|
| 0.25 | 0.073 |
| 0.35 | 0.074 |
| 0.50 | 0.076 |
| 0.75 | 0.080 |
| 1.00 | 0.086 |

Choose the first row whose upper endpoint is at least $d$. Define the edge charge

$$
c_{ij}=\min\{d^2/8, C_k(E-1)^2/8,o(d)d^2\}
      +\alpha^3+\frac{tK^2}{1-t E}. \tag{1}
$$

The plain variant retains only $d^2/8$ in the minimum. Here $tE<3/16$ for $d<1$. For any omitted edge, including one with $d\ge1$, any verified upper bound on $\tanh(d/4)$ suffices. A simple choice is $\min(d/4,1)$. The code uses one for $d\ge8$. For $1\le d<8$ it takes $(B-1)/(B+1)$ with $B=[(1+d/32)/(1-d/32)]^8\ge e^{d/2}$ by the same logarithm bound as above. A missing edge can cost zero, though a positive rounding allowance may give it a small charge. Set $c_i=\sum_{j\ne i}c_{ij}$.

**Theorem.** Suppose a symmetric block-diagonal $D$ satisfies $D-A_*\succeq0$. Set

$$
\Delta_i=\max_{x,x'}(v_i(x)-v_i(x'))^\top D_i(v_i(x)-v_i(x')),
\qquad
m=1-\max_i(c_i+\Delta_i/4).
$$

If $m>0$, the uniform random-scan regional heat bath has spectral gap at least $m/b$. The kernel is reversible and positive semidefinite. Any smaller verified positive $m$ also works. The conclusion imposes only an upper matrix inequality on $A_*$. In particular the scalar choice $D=\lambda_{\max}(A_*)I$ is allowed. For singleton one-hot features it gives $m=1-\lambda_{\max}(A_*)/2-\max_i c_i$. A fitted block matrix can improve this bound. Failure to obtain $m>0$ does not prove slow mixing.

## 2. Reduce the gap to an inequality for one pair

Use real $L^2(\pi)$. Let $Q_i$ be conditional expectation averaging site $i$ given the rest. Put $D_i^{\rm res}=I-Q_i$, $L=\sum_i D_i^{\rm res}$ and $P=I-L/b$. Each $Q_i$ is an orthogonal projection. Thus $P$ is self-adjoint and positive semidefinite. Positivity of the model makes constants the entire kernel of $L$. For a test function $f$ put

$$
e_i=\|D_i^{\rm res} f\|^2,\qquad
h_i=Q_i[(v_i-Q_i v_i) f].
$$

The score $h_i$ is a function of the exterior of site $i$. We will prove

$$
\langle D_i^{\rm res}f,D_j^{\rm res}f\rangle
\ge -\mathbb E[h_i^\top (A_*)_{ij}h_j] -\tfrac12 c_{ij}(e_i+e_j). \tag{2}
$$

Condition on the exterior of the pair. Write $X=X_i,Y=X_j$, joint mass $w$, marginals $p,q$ and density ratio $R(x,y)=w(x,y)/(p(x)q(y))$. All expectations and energies until Section 6 refer to this conditional problem. Any field outside the pair changes only the two local terms. Thus all mixed log differences are bounded by $d$ in every such problem.

On the mean-zero spaces define $T:L^2_0(q)\to L^2_0(p)$ by $Tv=\mathbb E[v(Y)\mid X]$. Its adjoint is the reverse conditional expectation. Put $\rho=\|T\|$. Let $M$ be the integral operator with kernel $\log R$ double-centered under $p,q$. This is also the double centering of $v_i(x)^\top A_{ij} v_j(y)$.

Two useful norm bounds are $\rho\le\tanh(d/4)\le d/4$ and $\|M\|\le d/4$.

- For the first, the likelihood ratio of any two conditional rows has maximum divided by minimum at most $e^d$. A positive random variable of mean one with values in $[a,b']$ has mean positive excess over one at most $(1-a)(b'-1)/(b'-a)$ by the chord bound. With $b'/a\le e^d$ this is at most $(e^{d/2}-1)/(e^{d/2}+1)$, by maximizing at $a=e^{-d/2}$ and $b'=e^{d/2}$. Equal endpoints give zero. Hence both conditional operators contract oscillation by at most $\tanh(d/4)$. Applying that bound twice to a nonconstant top eigenfunction of $TT^*$ gives the result.
- For the second, test against two centered unit functions. Each signed measure formed by multiplying a marginal by its test function has positive and negative mass equal and at most $1/2$ by Cauchy–Schwarz. Normalizing these parts expresses the bilinear form as their positive masses multiplied by an average mixed difference. This costs at most $d/4$.

Strict positivity gives $\rho<1$. Project $f$ orthogonally onto additive functions under $w$ to write

$$
f=\text{constant}+u(X)+v(Y)+r(X,Y),\quad
\mathbb E_p u=\mathbb E_q v=0,\quad
\mathbb E[r\mid X]=\mathbb E[r\mid Y]=0.
$$

Put $U=I-TT^*$, $V=I-T^*T$, $a=\|\sqrt U u\|_p$, $b'=\|\sqrt V v\|_q$ and $z=\|r\|_w$. The two residuals are $u-T^*u+r$ and $v-Tv+r$. Direct expansion, using $UT=TV$, gives conditional energies $a^2+z^2$, $(b')^2+z^2$ and

$$
\langle D_i^{\rm res}f,D_j^{\rm res}f\rangle_w
=z^2-\langle u,UTv\rangle_p
=z^2-\langle\sqrt U u,T\sqrt V v\rangle_p. \tag{3}
$$

Here $\sqrt U T=T\sqrt V$ follows from the singular value decomposition. For omitted edges, bounding the last product by $\rho a b'$ proves (2) immediately. The remaining steps treat retained edges.

## 3. The logarithmic approximation with a uniform second-order error

Let $g=R-1-\log R\ge0$. As a kernel between the two weighted spaces, $T-M$ is the double centering of $g$. Write $l=d^2/8$.

**First bound.** In a given row, $\log R$ has oscillation at most $d$. Indeed the ratios $1/R(x,y)$ are mixtures over $x'$ of $w(y\mid x')/w(y\mid x)$, each varying by at most a factor $e^d$ across columns. The analogous statement holds for columns. Since $\mathbb E_q R(x,Y)=1$, the row mean of $g$ equals $-\mathbb E_q\log R$. It is at most $l$ by the bounded log moment inequality. To see this directly, the second derivative of $\log \mathbb E_q e^{s\log R}$ is a tilted variance bounded by $d^2/4$. Integrating twice to $s=1$ proves the claim. Column means obey the same bound. Applying Cauchy–Schwarz with weight $p(x)q(y)g(x,y)$ to a bilinear form proves $\|T-M\|\le l$.

**Cardinality refinement.** Fix a row $x$ with mass $p_x$. Its log oscillation $\ell$ is at most $\log(1+(1-p_x)(e^d-1))$. In fact $1/R(x,y)=p_x+(1-p_x)s(y)$ where $s$ is the mixture of the other conditional rows divided by $w(y\mid x)$. Its minimum is at most one since its mean under $w(\cdot\mid x)$ is one, and its maximum is at most $e^d$ times its minimum. The ratio of $p_x+(1-p_x)e^d u$ to $p_x+(1-p_x)u$ is increasing in $u$. Substituting $u=1$ gives the bound.

Let $H=\log R(x,\cdot)$, $R_s=e^{sH}/\mathbb E_q e^{sH}$ and let $\mathbb E_s$ denote expectation under $q R_s$. The row-centered $g$ equals $R_1-R_0-R'_0$. Also

$$
R_s''=R_s[(H-\mathbb E_sH)^2-\operatorname{Var}_s H].
$$

For a centered variable $W$ of range $\ell$ and an independent copy $W'$, expanding $\mathbb E(W-W')^4\le\ell^2\mathbb E(W-W')^2$ gives $\operatorname{Var}(W^2)\le\ell^2\mathbb E W^2-4(\mathbb E W^2)^2\le\ell^4/16$. Consequently $\|R_s''\|_q\le e^{s\ell/2}\ell^2/4$ since $R_s\le e^{s\ell}$. Taylor's formula with integral remainder yields

$$
\operatorname{sd}_q g(x,Y)\le e^{\ell/2}-1-\ell/2
\le (1-p_x)^2(e^d-1)^2/8.
$$

For the last inequality, the derivative of $\sqrt{1+u}-1-\log(1+u)/2$ is at most $u/4$ for $u\ge0$. Bound the squared operator norm by the squared Hilbert–Schmidt norm after row centering. Further centering cannot increase it. The required coefficient is bounded by

$$
\sum_x p_x(1-p_x)^4\le (k_i-1)\max_{p\in[0,1]}p(1-p)^3=27(k_i-1)/256.
$$

For binary rows this sum is $v_0(1-3v_0)\le1/12$, $v_0=p_1(1-p_1)$. Transpose if the column alphabet is smaller. Combining the two bounds gives

$$
\|T-M\|\le l_*:=\min\{d^2,C_k(E-1)^2\}/8. \tag{4}
$$

**Oscillation refinement.** The quantity $B$ of [OSC.md](OSC.md) is precisely the double-centered $g$ in this section. That proof bounds its norm by $o(d)d^2$ using the action on indicators in both directions. Its rational interval calculation certifies the table above over entire ranges of $d$. Thus in sharp mode replace $l_*$ in (4) by $\min\{l_*,o(d)d^2\}$. In plain mode $l_*=d^2/8$ is sufficient.

## 4. Replacing the pair interaction by a product of mean scores

Use the full categorical states temporarily, even if the features retained in the implementation have fewer coordinates. Define

$$
s_i(y)(x)=R(x,y)(u(x)-(T^*u)(y)+r(x,y)).
$$

For each $y$ this function of $x$ is centered under $p$. Its $q$ average is $Uu$. Define $s_j(x)(y)$ by exchanging the sites, with average $Vv$. Then $h_i(y)=\sum_x p(x)v_i(x)s_i(y)(x)$ and likewise for $h_j$. Thus the feature product equals $\langle s_i(y),M s_j(x)\rangle_p$. The product of mean scores is $\langle Uu,MVv\rangle_p$.

Replacing $\langle u,UTv\rangle_p$ in (3) by this product costs at most $(l_*+\alpha^3)a b'$ because

$$
\|T-\sqrt U M\sqrt V\|
\le \|T-\sqrt U T\sqrt V\|+\|T-M\|
\le \rho^3+l_*.
$$

Indeed $\sqrt U T\sqrt V=TV$ and $\|T(I-V)\|=\rho^3$.

## 5. Recovering the product at the same configuration

The two scores are dependent. The difference between their mean product and the product of their means is bounded in absolute value by

$$
\rho\|M\|\,\|s_i-Uu\|_{q\otimes p}\,\|s_j-Vv\|_{p\otimes q}. \tag{5}
$$

To verify this, expand both centered vector-valued functions in an orthonormal basis of the first score space after applying $M$ to the second function. Bound each scalar covariance by $\rho$ times the two standard deviations by the definition of $T$. Sum with Cauchy–Schwarz. The outer averaging in the product itself is under $w$.

A mean-one likelihood ratio with extrema $a_0,b_0$ and $b_0/a_0\le e^d$ has variance at most $(1-a_0)(b_0-1)\le\sinh^2(d/2)$. The first inequality follows by averaging $(R-a_0)(b_0-R)\ge0$ and the second by maximizing the quadratic after setting $b_0=e^d a_0$. Apply this to every row and column. Write $s=\sinh(d/2)$.

For the additive part of $s_i$, subtracting the fixed vector $u$ leaves the orthogonal centering under $p$ of $(R-1)(u-T^*u)$. Its $L^2(q\otimes p)$ norm is at most $s(\|u\|_p+\|T^*u\|_q)$ by first applying the row bound to $u$ and the column bound to $T^*u$. Subtracting the actual mean only decreases this norm. Since $a^2\ge(1-\rho^2)\|u\|_p^2$ and $\tanh(d/2)\le d/2$, the additive contribution is bounded by $K a$. For the residual,

$$
\|Rr\|_{p\otimes q}^2=\mathbb E_w[Rr^2]\le e^d z^2\le E z^2
$$

because every row has mean one and ratio at most $e^d$. Thus (5) is bounded by $t(K a+\sqrt E z)(K b'+\sqrt E z)$. The positive $z^2$ in (3) absorbs the residual. More precisely, for $u_0\ge0$, completing the square gives

$$
t(Ku_0+\sqrt E z)^2-z^2\le\frac{tK^2}{1-tE}u_0^2.
$$

Apply this with $a$ and $b'$ and use twice the product bounded by the sum of squares. Adding the Section 4 error gives (2) with (1), since $2a b'\le a^2+(b')^2$ and the energies include nonnegative residual squares. Averaging over the fixed exterior proves the unconditional inequality.

## 6. Sum the signed terms and certify the matrix

Summing (2) over distinct pairs, counting both orientations, gives

$$
\langle f,L^2 f\rangle\ge\sum_i(1-c_i)e_i-\mathbb E[h^\top A_*h].
$$

The matrix inequality gives $h^\top A_*h\le\sum_i h_i^\top D_i h_i$ pointwise. Each diagonal block $D_i$ is positive semidefinite because it is a principal block of $D-A_*$. For any unit direction $w_0$, the conditional variance of $w_0^\top D_i^{1/2}v_i$ is at most $\Delta_i/4$ by its range. Conditional Cauchy–Schwarz, followed by taking the supremum over directions and averaging, proves $\mathbb E[h_i^\top D_i h_i]\le(\Delta_i/4)e_i$. Therefore $L^2\succeq mL$. Every positive eigenvalue of $L$ is at least $m$, proving the gap claim.

A convenient independently checkable witness uses any Gram matrix $G=BB^\top$ approximating $-A_*$ off the diagonal blocks. For each block add a diagonal correction $\operatorname{diag}(r_i)$ to $G_{ii}$, where each entry of $r_i$ bounds the corresponding absolute off-block row sum of $G+A_*$ in that block. With $D_i=G_{ii}+\operatorname{diag}(r_i)$, the symmetric difference $D-A_*-G$ is positive semidefinite by diagonal dominance. This calculation must include errors against the **true** log interactions. A common upper bound for all rows is also valid. Enumerate actual state differences in each region to bound $\Delta_i$. For concatenated one-hot vectors each difference has entries in $\{-1,0,1\}$, so its squared entries equal their absolute values. This explains the dot product with the absolute difference in the code. The check is independent of the fit quality.

In the fixed-point construction each centered log entry has at most nine ticks of absolute error on the $2^{-40}$ grid, under the log construction assumptions in [FM44](../fm44/THEORY.md). For regions of $s_i$ and $s_j$ original variables, a mixed difference uses at most $4s_i s_j$ entries with multiplicity. Adding $36s_i s_j$ ticks before rounding the bound $d$ up to the next $1/2048$ grid point covers their errors. A row with $N$ feature coordinates receives $9N$ additional ticks for the Gram check. Rounding each edge cost up before summing and computing the final margin in rational arithmetic preserves the lower bound.

## 7. An analytic separation from the FM44 singleton witness

Take $n>4$ binary sites with arbitrary positive unary weights. Every pair gives weight $r=1-4/n$ to equal values and $1$ to unequal values. Write $x=-\log r$, $u=(1,-1)^\top/\sqrt 2$. In one-hot features, $A_{ij}=-x uu^\top$ off the diagonal. The mixed log diameter is $2x$. The contrast subspace sees eigenvalue $-(n-1)x$ in the common direction and $x$ on its orthogonal complement. All unused directions have eigenvalue zero.

The two FM44 inequalities on singleton sites require block-diagonal matrices $D^+,D^-$ with $A+D^+\succeq0$ and $-A+D^-\succeq0$. Testing the first inequality on the common contrast shows that the average of $u^\top D^+_i u$ is at least $(n-1)x$. Taking the trace of the second on the orthogonal contrast subspace shows that the average of $u^\top D^-_i u$ is at least $x$, since the projector there has diagonal $(n-1)/n$ in the basis of site contrasts. A state difference equals $\pm\sqrt2\,u$. The maximum squared diameter in $D^++D^-$ is therefore at least $2nx>8$. The singleton test requires a value below four. This rules out every fit of that particular two-sided witness. A different regional partition is a separate question.

For the one-sided test, $D=xI$ suffices, and for all sufficiently large $n$ every edge is retained. With $c(d)$ denoting (1), this gives

$$
m=1-x/2-(n-1)c(2x)\longrightarrow 1.
$$

For a fully rational bound at $n=64$, use $x=\log(16/15)<1/15$, $D=I/15$, $d=2/15$, and the cardinality term alone with $C_2$ rounded up to $0.2887$. The resulting edge charge is $1880125649/2414051640000$, so $m\ge35160878351/38318280000>0.9176$. This is an exact-arithmetic witness. The implementation separately charges upward grid rounding and Gram approximation. The example isolates a representational gain over FM44. For this binary law a stronger known result is available below.

## Context and limits

The argument uses the classical squared-generator method of [Boudou, Caputo, Dai Pra and Posta](https://www.sciencedirect.com/science/article/pii/S0022123605002909). [Leake and Li](https://arxiv.org/abs/2611.05228) give local-to-global projection bounds with a nonnegative local comparison matrix. [Wang, Section 3, especially Lemma 3.4](https://arxiv.org/pdf/2608.22159) already uses two-site conditional score cross terms for the Ising model. In that setting Wang retains an explicit second-order term and controls a cubic remainder. The construction above works with arbitrary finite regional alphabets and heterogeneous pair tables. It retains one signed feature interaction and pays an explicit quadratic error. It makes no priority claim.

[Guo, Spielman and Zhang, Theorem 3](https://arxiv.org/pdf/2610.18639) give the Ising gap bound $(1-\lambda_{\max}(\tanh J))/n$ when the numerator is positive, with zero diagonal and entrywise hyperbolic tangent in the $\pm1$ spin convention. For the example, $J_{ij}=-x/2$ and their margin is $1-\tanh(x/2)$, stronger than the bound proved here. Their Theorem 16 treats a common nonnegative color interaction matrix on the complete graph with at most one positive eigenvalue under the stated field and positivity assumptions. Their Corollary 19 uses site-labeled colors and free within-site entries to extend the approach to other graphs. This provides a related route through completion of interaction **weights**. The calculation above instead certifies a signed quadratic form built from log interactions.

For a weak retained edge the first term of (1) is quadratic, the second cubic and the last fourth order. Large individual interactions or a large sum of squared contrasts can still defeat the test. The model, its evidence, the scan and the original query are unchanged by the certificate.
