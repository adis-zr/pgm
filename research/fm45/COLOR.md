# A one-sided certificate from tagged colors

## Source and scope

This is an application of [Guo, Spielman & Zhang, *Subgaussian Vector Balancing by an Ising Model*, arXiv:2610.18639v2, §8](https://arxiv.org/pdf/2610.18639v2#page=18) (GSZ). Theorem 16 supplies the gap bound. Corollary 19's proof already tags colors by site and chooses a Gram completion. FM45 uses this device on heterogeneous tables with edge-dependent gauge changes and checks a finite arithmetic witness. The binary spectral criterion is GSZ Theorem 3.

Assume a retained pairwise law on a finite product with positive rational unary and pair factors, after slicing evidence and multiplying any parallel factors in a common axis order. Let $b$ be the number of retained sites. The chain chooses a uniformly random singleton and resamples using the original conditional distribution. The construction bounds its spectral gap. It does not approximate any probabilities or replace the model used for sampling.

## Exact application

For each $i<j$ replace $\psi_{ij}(a,c)$ with $w_{ij}(a,c)=r_{ij}(a)\psi_{ij}(a,c)s_{ij}(c)$ for arbitrary strictly positive row and column scales. Divide the unary for each site by all its incident scale factors. These operations preserve each configuration weight. An optional positive edge constant cancels in the law and can also be folded into a scale. Missing pairs have $w=1$.

Let the color set be the disjoint union of the local alphabets, with color $u=(i,a)$. Define a symmetric block matrix $K$ with zero within-site blocks and cross blocks $K_{ij}=w_{ij}-\mathbf{1}\mathbf{1}^T$, with transposed reverse blocks. Suppose a block diagonal $D$ satisfies

$$\Gamma=D-K\succeq0,\qquad d=\max_u D_{uu}<1.$$

Then the random scan has gap at least $(1-d)/b$.

**Proof.** For $b=1$ a fresh unconditional draw has gap one. Otherwise use the complete graph on $b$ sites, with the same color interaction $A=\mathbf{1}\mathbf{1}^T-\Gamma$ on every pair. Site $i$ gives color $(i,a)$ its adjusted unary weight and gives all other tags zero weight. These fields are allowed in GSZ equations (21)–(22). The positive support is in bijection with the original product, and every cross-site entry of $A$ is the required $w$. Both the law and each update agree under this bijection.

Since $|\Gamma_{uv}|\le\sqrt{\Gamma_{uu}\Gamma_{vv}}\le d$, $A$ is entrywise positive. Restricting to $\mathbf{1}^\perp$ makes its quadratic form nonpositive, so it has at most one positive eigenvalue. In GSZ equations (23)–(24) choose $\rho=\mathbf{1}$ and $RR^T=\Gamma$. This gives $c_A=1-d$. The proof of Lemma 17 uses the representation by inner products, and the proof of Theorem 16 needs the bound on their squared lengths. Neither step requires $\rho$ to be a leading eigenvector. The proof of Corollary 19 explicitly makes this same choice of $\rho$ after its equation (33). Theorem 16 now gives the result.

## A fast proposal

For binary interactions let $J=\frac14\log(\psi_{00}\psi_{11}/(\psi_{01}\psi_{10}))$. Exact row/column balancing to means one would give $w_{ac}=1+(-1)^{a+c}\tanh J$. To see this, the row and column conditions force the two diagonal entries to coincide and each off-diagonal to be their complement to two. The odds ratio determines their values. The code uses a closed-form column ratio and normalizes rows. For other cardinalities it alternates row and column scaling for at most 24 rounds. All proposed scales are saved as binary64 values interpreted as exact dyadic rationals. The checker does not assume that balancing converged.

For $q_i$ colors at site $i$, choose an orthonormal contrast matrix $Q_i$ perpendicular to the constant vector and set $B_i=\sqrt{q_i/(q_i-1)}Q_i$. Set $B=\operatorname{blockdiag}(B_i)$, let $B^+$ be its pseudoinverse and define $C=B^+K(B^+)^T$. For exactly balanced tables $BCB^T=K$. With $d=\lambda_{\max}(C)$, $B(dI-C)B^T$ would be a positive semidefinite completion with diagonal $d$ because each row of $B$ has norm one. The binary $C$ is the matrix of signed $\tanh J_{ij}$. A large negative eigenvalue is harmless here. For a homogeneous cardinality $q$, $d=(1-1/q)\lambda_{\max}(K)$ in exact balance. This sufficient construction can miss better block completions.

**Example.** On a complete graph with equality weight $0<p<1$ and unequal weight one, balancing multiplies each pair table by $q/(q-1+p)$. The contrast blocks are $-tI$ where $t=(q-1)(1-p)/(q-1+p)$. The most negative eigenvalue of $C$ is $-(b-1)t$, and the largest is $t$. The ideal margin is $1-t=qp/(q-1+p)$ independent of $b$. Relabeling the states at any sites preserves the conclusion. For $q=2$ and $p=1/32$ this gives $2/33$. At $b=64$ the checked development margin was about $0.0606034$, including quantization loss.

## Exact residual and replay

The numerical eigensolve proposes a factor of $B(dI-C)B^T$. Quantize its entries to multiples of $2^{-25}$ and store their integer numerators in `color_L`. Store the positive scaling dyadics in `color_s` in increasing edge order, rows then columns. A proposal with $d\ge1$ can be declined before checking. This says nothing about the actual gap. Only the following arithmetic controls admission.

Write $G=LL^T$ for the **integer** Gram and $T=2^{50}$. For each tagged color $u$ compute

$$e_u=\sum_{v\text{ at another site}}\left\lceil\left|G_{uv}+T K_{uv}\right|\right\rceil.$$

Use the original rational entries and exact dyadic scales to evaluate each term. Include absent edges, whose fee is $|G_{uv}|$. Define $D=(\operatorname{blockdiag}(G)+\operatorname{diag}(e))/T$. Then $D-K-G/T$ is symmetric diagonally dominant with nonnegative diagonal, hence positive semidefinite. This proves the condition with exact margin

$$m=1-\max_u(G_{uu}+e_u)/T.$$

Each dot product has at most 1,024 integer products of magnitude at most $2^{50}$, so its magnitude is at most $2^{60}$. Before summing fees in fixed precision the constructor requires $G_{uu}<T$ and $0<w_{ij}<2$. Cauchy–Schwarz gives $|G_{uv}|<T$, so every fee is at most $2T$ and each cost fits signed 64 bits. Products involving the model and scales use Python integers. Replay reconstructs each scaled entry independently using Fraction, checks the Gram range and accumulates fees in Python integers. The measured margin is required to be positive. The upstream parser and reduction replay own model identity, the retained scope and positivity checks. Witness replay certifies this algebra given those inputs. It does not attest to execution of a random trajectory.

Run the focused tests from the repository root with `OPENBLAS_NUM_THREADS=1 python -m pytest -q research/fm45/test_color45.py`. They include complete antiferromagnets, binary label flips, exact field rescaling, nonconsecutive site IDs, mixed cardinalities, missing edges, refusals, altered witnesses and direct numerical diagonalization of tiny heat-bath chains.
