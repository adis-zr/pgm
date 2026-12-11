# Which failures are intrinsic to this certificate?

This is a post-evaluation diagnostic using the twelve failed requests in the separately locked matched stress panel. The engine and scored calls are unchanged. **Nine cannot pass the singleton signed bound for any fitted block matrix** at the fixed FM45 edge charges and retained edges. On the three other cases a stronger offline proposal exhibits a positive margin. We can bracket the optimum on each of those cases to within 0.00021. These statements concern this particular sufficient inequality. They do not bound the actual gap from above or rule out other proofs, different partitions or different costs per edge.

## Upper certificates by a trace inequality

Use singleton one-hot features, the exact signed log matrix $A_*$ and the fixed charges $c_i$ defined by the input and the FM45 sharp grid calculation. For each site $i$, let $d_{ab}=e_a-e_b$. We seek the largest possible $m$ under
$$D-A_*\succeq0,\qquad d_{ab}^\top D_i d_{ab}\le4(1-m-c_i)\quad\text{for all }i,a,b,$$
with $D$ block diagonal. This set allows arbitrary real blocks. It includes the independently verified integer proposals used in the experiment.

Take any nonzero positive semidefinite $X$ whose diagonal blocks have zero row sums and nonpositive off-diagonal entries. Then $X_{ii}=\sum_{a<b} w_{iab}d_{ab}d_{ab}^\top$ with $w_{iab}=-(X_{ii})_{ab}\ge0$ and $2\sum_{a<b}w_{iab}=\operatorname{tr} X_{ii}$. Positivity and the diameter constraints imply
$$
\langle A_*,X\rangle\le\langle D,X\rangle
\le 2\sum_i (1-m-c_i)\operatorname{tr}X_{ii}.
$$
Rearrange to get
$$
m\le 1-\frac{\langle A_*,X\rangle+2\sum_i c_i\operatorname{tr}X_{ii}}{2\operatorname{tr}X}.
$$
No strong duality or optimizer convergence is required. The same signed quadratic form that helps certification thus exposes a barrier to fitting.

[dual45.py](dual45.py) proposes a 12-column factor using a floating point penalty search. The checker requires a bounded integer matrix $Y$ with each site's four rows summing to zero. Start at $YY^\top$. Whenever an off-diagonal entry of a diagonal block is positive, add that positive entry times $d_{ab}d_{ab}^\top$ within that block. This zeros the entry, preserves row sums and adds a positive semidefinite matrix. No cross block changes. Dot products involve 12 terms bounded by $2^{48}$ each. Even after three corrections the diagonal fits in signed 64 bits. Subsequent trace and numerator calculations use Python integers.

For each rounded off-block log entry $a$ and integer witness entry $x$, $(ax-9|x|)2^{-40}$ lower-bounds its true contribution. Reverse blocks are counted twice. Omitted blocks also tolerate this deduction. The charges use the exact same input-dependent upper grid as the candidate. All final upper bounds are exact rationals. Saved decimals below are rounded for display.

| Draw | Scale | Frozen signed margin | Offline feasible margin | Upper bound on every fit |
|---|---:|---:|---:|---:|
| C1 | .75 | .021709 | .026694 | .026788 |
| C2 | .75 | .006423 | .012392 | .012530 |
| C3 | .75 | −.002119 | .004285 | .004491 |
| E1 | .75 | −.012970 | — | −.00655 |
| E2 | .75 | −.02088 | — | −.01397 |
| E3 | .75 | −.07304 | — | −.01578 |
| C1 | .80 | −.09000 | — | −.06050 |
| C2 | .80 | −.11239 | — | −.07570 |
| C3 | .80 | −.12200 | — | −.08445 |
| E1 | .80 | −.13733 | — | −.10081 |
| E2 | .80 | −.14130 | — | −.10828 |
| E3 | .80 | −.17104 | — | −.10981 |

## Lower certificates and a diagnostic on available samples

[primal45.py](primal45.py) works in orthonormal site contrasts $Q$. In the singleton scaling of [WORK.md](WORK.md) take $H=A_*/2+\operatorname{diag}(c_i I_i)$. Subtract a symmetric block diagonal displacement $U$ having nonnegative off-diagonals and zero diagonal on each original site. Then $d_{ab}^\top U_i d_{ab}\le0$. Restricting this displacement to contrast coordinates preserves that property. L-BFGS-B searches for a small leading eigenvalue of $Q^\top(H-U)Q$ using a sequence of smooth approximations. The search is untrusted. The factor built from the full resulting eigensystem is rounded and checked by the ordinary FM45 Gram bound and independent replay. The three entries in lower.json are accompanied by their integer Gram factors. Unused constant directions incur at most the checked residual fee.

For the two positive-margin frozen failures we also fix the **recorded** last sufficient statistics and substitute the exact dual upper bound for $m$ in the confidence inversion. This is optimistic. Increasing $m$ decreases the penalty and monotonically shrinks each coordinate interval, including its simplex intersection. Even the resulting maximum half-widths, 0.008868 and 0.012203, exceed 0.005. A different margin would also change burn and could change the observations or the number of checkpoints reached. The diagnostic rules out a fit-only rescue of those fixed observations. It makes no new valid publication.

## Reproduction

From the checkout with the evidence directories as siblings, use the environment in README.md. The first two commands need only retained witnesses. The last two reproduce the numerical search in a new directory. Different BLAS implementations may yield different accepted witnesses.

~~~bash
python research/fm45/dual45.py ../ladder45 ../dual45 verify
python research/fm45/primal45.py ../ladder45 ../dual45 verify
python research/fm45/dual45.py ../ladder45 ../alternate-witnesses fit
python research/fm45/primal45.py ../ladder45 ../alternate-witnesses fit
~~~

This operation is offline and outside request budgets. No held-out outcomes were used to revise the engine. The highest-value opening now is to lower the second-order price or change the region representation and recheck total work. Spending additional time on the same block objective alone cannot rescue nine of twelve failures.

