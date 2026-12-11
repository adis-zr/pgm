# Recovering a variable after eliminating it

**Can we answer $P(X_0=0)$ without sampling $X_0$?** Yes. In this triangle the exact answer is $2/3$. Treating the two remaining variables as independent gives $0.6780$, an error more than twice a $0.005$ tolerance.

Take three binary variables with no evidence. Every edge gives equal states weight 2 and unequal states weight 1. The unary weights are $(2,1)$ at $X_0$ and $(1,1)$ elsewhere. Request all singleton marginals. To see the intermediate calculation, stop [the reducer](reduce45.py) after one elimination with `limit=1` and use singleton update regions. The automatic controller can take a shorter route on this tiny graph.

## 1. Eliminate the queried variable

Fix the boundary $(X_1,X_2)=(b,c)$. Multiply the unary at $X_0$ by its two incident factors to get weights $W_0,W_1$ for the two possible states. The reduced graph needs their sum $S$. The query needs the conditional probability $D=W_0/S$, called its **decoder**. The edge between $X_1$ and $X_2$ still contributes its weight to the reduced graph.

| Boundary | $W_0$ | $W_1$ | $S$ | Decoder $D$ | Reduced weight $S$ × edge weight |
|---|---:|---:|---:|---:|---:|
| 00 | 8 | 1 | 9 | 8/9 | 18 |
| 01 | 4 | 2 | 6 | 2/3 | 6 |
| 10 | 4 | 2 | 6 | 2/3 | 6 |
| 11 | 2 | 4 | 6 | 1/3 | 12 |

The four weights sum to $Z=42$, so the boundary law is $(3,1,1,2)/7$. In `reduce45._step`, dividing the weights by 18 keeps the largest entry at one. The trace stores that scale, so $Z=18\times(7/3)$. The entry `decoders[0][1][b,c,0]` holds $D(b,c)$ as an exact fraction.

## 2. Average the decoder during an update

[The observer compiler](stream45.py) attaches this decoder to $X_1$. Both boundary axes have equal variation, so the first wins the tie. When the heat bath updates $X_1$, it already knows both state probabilities given the current $X_2$. [The native loop](kernel45.cpp) uses them to average the decoder over both possible draws.

| Current $X_2$ | Conditional probabilities of $X_1=0,1$ | Observation $Y(X_2)$ |
|---|---|---|
| 0 | $(3/4,1/4)$ | $(3/4)(8/9)+(1/4)(2/3)=5/6$ |
| 1 | $(1/3,2/3)$ | $(1/3)(2/3)+(2/3)(1/3)=4/9$ |

At stationarity $X_2$ has probabilities $(4/7,3/7)$. Thus

$$
P(X_0=0)=E[Y(X_2)]=\frac47\frac56+\frac37\frac49=\frac23.
$$

We can check that expectation exactly here. On a larger graph the sampler estimates it at visits to the selected region, and the confidence calculation must account for dependence between visits.

## 3. What breaks if we discard the correlation?

Both remaining variables have the same exact marginal $(4/7,3/7)$. Multiplying those marginals assigns probability $24/49$ to disagreements, although their true probability is $2/7$. Averaging the same decoder against this product gives

$$
\frac{16}{49}\frac89+\frac{24}{49}\frac23+\frac9{49}\frac13
=\frac{299}{441}.
$$

The error is $5/441\approx 0.01134$. More samples from that product law would preserve the bias. This is why `reduce45._recover` carries a joint pair message when later eliminations remove both boundary variables. [The regression test](test_reduce45.py) checks the same failure on an asymmetric four-variable model.
