# Oscillation bound for the signed pair residual

**Result.** For any two finite regions, any fixed configuration of all other regions and strictly positive conditional pair law, the quadratic residual has operator norm at most \(0.076d^2\) for \(d\le 0.5\), \(0.080d^2\) for \(d\le 0.75\), and \(d^2/12\) for \(d\le 0.9\). Here \(d\) bounds the absolute log cross-ratios of the conditional pair table, in natural units. The bounds hold for arbitrary marginal weights and arbitrary finite alphabet sizes, including nine-state regions. The proof below uses scalar calculus and an exact rational interval calculation. The constants are sufficient upper bounds.

## Pair law and norm

Write \(P_{xy}=p_x q_y R_{xy}\), where \(p,q\) are the actual marginals of the pair. Expectations without a conditioning law in the argument below are under the product \(p\otimes q\). Write \(\Pi_p,\Pi_q\) for weighted centering. A kernel \(A\) maps \(g\) to \(\sum_y q_y A_{xy}g_y\). Set

\[
 T=R-1,\qquad M=\Pi_p(\log R)\Pi_q,\qquad
 A=R-1-\log R,\qquad B=T-M=\Pi_p A\Pi_q .
\]

The norm in question is the largest singular value of \(B:L^2_0(q)\to L^2_0(p)\). Equivalently, in ordinary Euclidean coordinates, take the matrix of the double-centered kernel multiplied by \(\sqrt{p_x q_y}\) entrywise. Assume

\[
 \max_{x,x',y,y'}|\log R_{xy}+\log R_{x'y'}-\log R_{xy'}-\log R_{x'y}|\le d .
\]

Row and column fields, including those introduced by conditioning, cancel from this expression. For a fixed \(x\), the ratio \(R_{xy}/R_{xy'}\) lies between the minimum and maximum such ratios over the rows. Their weighted average with weights \(p_x R_{xy'}\) equals 1 and their log range is at most \(d\). Thus every row of \(\log R\) has oscillation at most \(d\), as does every column. The case \(d=0\) gives independence.

For \(f\) on a finite set, \(\mathrm{osc}(f)=\max f-\min f\). Suppose both \(B\) and its adjoint have oscillation norm at most \(b\). If the leading singular value \(\lambda>0\), a unit singular pair \(f,g\) satisfies \(Bg=\lambda f\) and \(B^*f=\lambda g\). Both oscillations are positive. Multiplication of the two oscillation inequalities gives \(\lambda\le b\). To prove one oscillation inequality, it suffices to bound \(\mathrm{osc}(B1_E)\) for all sets \(E\). Indeed, subtract the minimum of \(g\), divide by its oscillation and integrate the indicators of its upper level sets. The transposed argument interchanges \(p,q\).

## A row tested against a set

Replacing a set with its complement only flips the centered indicator. Take \(0<t=q(E)\le 1/2\), \(F=E^c\), \(s=1-2t\), \(v=t(1-t)=(1-s^2)/4\). Fix \(x\), suppress its index, and shift the row log by its minimum to obtain \(0\le L\le d\). For \(D\in\{E,F\}\) put

\[
 u_D=\log\mathbb E_q[e^L\mid D],\qquad
 K_D=u_D-\mathbb E_q[L\mid D],\qquad h=u_E-u_F .
\]

Both \(u_D\) lie in \([0,d]\). Let \(\sigma(a)=1/(1+e^{-a})\) and \(a=\log(t/(1-t))\). Normalizing the row gives \(P(Y\in E\mid X=x)=\sigma(a+h)\) exactly. Consequently the uncentered row value of \(A\Pi_q 1_E\) is

\[
 H_x=\sigma(a+h)-t-vh+v(K_E-K_F).
\]

Centering across rows preserves the range. We bound \(H_x\) and \(-H_x\) separately, then add their upper bounds. The essential constraint is that a large \(|h|\) pushes both within-set log means toward boundary values, where the corresponding \(K_D\) must be small.

## Two scalar estimates

**Log mean.** We have \(0\le K_D\le d^2/8\). Jensen gives the lower bound. For the upper bound, the second derivative of \(\log\mathbb E[e^{zL}\mid D]\) is a variance under the tilted law, at most \(d^2/4\). Integrate twice over \(0\le z\le1\). In addition,

\[
 K_D\le \Big(\tfrac12+\tfrac d{12}\Big)u_D(d-u_D).
\]

To see this, the secant bound \(e^L\le1+L(e^d-1)/d\) gives \(K_D\le u-d(e^u-1)/(e^d-1)\) at \(u=u_D\). Divide the right hand side by \(u(d-u)\) for \(0<u<d\). The quotient

\[
 \frac d{e^d-1}\sum_{k\ge2}\frac{\sum_{j=0}^{k-2}u^j d^{k-2-j}}{k!}
\]

increases in \(u\). At \(u=d\) its limiting value is \(1/(1-e^{-d})-1/d\le1/2+d/12\). After multiplication by \(d(e^d-1)\) the last inequality is equivalent to \(e^d(1-d/2+d^2/12)-(1+d/2+d^2/12)\ge0\). The coefficients vanish through degree 4, then equal \((k-3)(k-4)/(12k!)\). The endpoint cases follow directly.

**Logistic remainder.** For a band limit \(D_0\ge d\), define

\[
 b=\min\{D_0/48,\ D_0 v|1-6v|/6+D_0^2/168\},\qquad
 C_\pm=\pm vs/2+b .
\]

Then \(\pm[\sigma(a+h)-t-vh]\le C_\pm h^2\). The two estimates in the minimum follow by expanding through degrees 2 and 3 respectively, since \(\sigma''(a)=vs\), \(\sigma'''(a)=v(1-6v)\), \(|h|\le D_0\), \(\sup|\sigma'''|\le1/8\) and \(\sup|\sigma''''|\le1/7\). For the last two derivative bounds, maximize \(|v(1-6v)|\) on \([0,1/4]\) and \(s(1-s^2)|3s^2-2|/4\) on \([0,1]\). In the latter case, when \(s^2\ge2/3\) the value is at most \(1/(6\sqrt3)\). On the remaining interval the interior maximum satisfies \(2-15s^2+15s^4=0\) with \(0.15\le s^2\le0.16\), giving at most \(0.4\cdot0.85\cdot1.55/4<1/7\).

## Combining the estimates

For the positive sign keep \(K_E\) and drop \(-K_F\). For the negative sign keep \(K_F\) and drop \(-K_E\). Call the retained set \(D\). If the corresponding \(C\le0\), the upper bound for \(\pm H_x/d^2\) is \(v/8\). Otherwise set

\[
 z=\max\{u_D/d,1-u_D/d\}\in[1/2,1],\qquad A_0=v(1/2+D_0/12).
\]

Since the other log mean also lies in \([0,d]\), \(|h|\le dz\). Thus the upper bound is the maximum of \(A_0z(1-z)+Cz^2\) on this interval. Altogether a valid bound for each sign is

\[
 U(C)=\begin{cases}
 v/8 & C\le0,\\
 A_0^2/[4(A_0-C)] & 0<C<A_0/2,\\
 C & C\ge A_0/2,\ C>0 .
 \end{cases}
\]

Hence the operator norm divided by \(d^2\) is at most \(\sup_{s\in[0,1]}[U(C_+)+U(C_-)]\). Each branch increases weakly with \(v\) and \(C\) regarded as separate inputs. For positive \(C\) this follows from the maximization formula. At \(C=0\) the right limit is \(A_0/4\ge v/8\), so upper endpoints remain valid even across the jump. One can also take the minimum with \(1/8\) for any \(d\). Indeed, \(A\) is nonnegative and both row and column means are at most \(d^2/8\) by the log-mean bound. Weighted Cauchy–Schwarz gives that operator norm for \(A\) and orthogonal projections are contractions.

## Certified bands

Choose the first row with \(d\le D_0\) and use its coefficient times \(d^2\). A rigorously upward-rounded input bound can replace \(d\) at both steps.

| \(D_0\) | Coefficient | \(D_0\) | Coefficient |
|---:|---:|---:|---:|
| 0.15 | 0.0715 | 0.75 | 0.080 |
| 0.25 | 0.073 | 0.80 | 0.081 |
| 0.35 | 0.074 | 0.85 | 0.082 |
| 0.40 | 0.0744 | 0.90 | 1/12 |
| 0.50 | 0.076 | 1.00 | 0.086 |
| 0.55 | 0.0765 | 1.15 | 0.090 |
| 0.60 | 0.0773 | 1.48 | 0.100 |
| 0.625 | 0.078 | 2.00 | 0.120 |
| 0.70 | 0.079 | Above 2 | 1/8 |

Read the left column of bands first, then the right. The following standalone Python certificate covers entire intervals of \(s\) using 1,024 rational cells. It upper bounds \(v\) by its value at the left endpoint and lower bounds it at the right. The negative term \(-vs/2\) uses both lower endpoints. Absolute values of \(1-6v\) use the larger endpoint magnitude. Every decimal literal is parsed as an exact rational. No floating-point sampling is involved.

~~~python
from fractions import Fraction as Q

bands = """
.15 .0715   .25 .073   .35 .074    .40 .0744    .50 .076
.55 .0765   .60 .0773  .625 .078   .70 .079     .75 .080
.80 .081    .85 .082   .90 1/12    1 .086       1.15 .090
1.48 .100   2 .120
""".split()

def cell(D, i, n=1024):
    x, y = Q(i, n), Q(i+1, n)
    low, high = (1-y*y)/4, (1-x*x)/4
    b = min(D/48, D*high*max(abs(1-6*low), abs(1-6*high))/6 + D*D/168)
    a = high*(Q(1, 2)+D/12)
    def U(c):
        if c <= 0:
            return high/8
        if c >= a/2:
            return c
        return a*a/(4*(a-c))
    return U(b+high*y/2) + U(b-low*x/2)

for D, bound in zip(bands[::2], bands[1::2], strict=True):
    upper = max(cell(Q(D), i) for i in range(1024))
    if upper > Q(bound):
        raise ArithmeticError((D, upper, bound))
print("PASS", len(bands)//2, "bands")
~~~

## A limit on uniform improvement

A binary example gives an asymptotic lower bound. Take both margins Bernoulli with success probability \(p\) and \(w=p(1-p)\). Add \(\theta>0\) to both diagonal cells of the independent table and subtract it from both off-diagonal cells. The log odds ratio is

\[
 d=\log\!\frac{(p^2+\theta)((1-p)^2+\theta)}{(w-\theta)^2}.
\]

On the one-dimensional centered spaces the two operators have coefficients \(\theta/w\) and \(wd\). Expanding gives \(\theta=w^2[d+(1-4w)d^2/2+O(d^3)]\). Thus at \(w=1/8\), \(\|T-M\|/d^2\to1/32\) as \(d\downarrow0\). The gap between this lower example and the sufficient bands remains open.

