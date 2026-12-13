# What one fixed order could achieve

[The scorer](../../research/dense_query_3/score.py) checks the launch and slot seals before reconstructing these comparisons. The [challenge](../../research/dense_query_3/oracle.py) consumes only the F records, after their independent audit. The two questions on a key use their own realized F trajectories. Within one question H, C and P receive the same trajectory for each law. No trajectory created for H, C or P enters this calculation.

## Three different comparisons

* Repricing the **actual F left endpoints** tests whether A could have saved the cost of R on those same responses. It also tests every available right look, and a common observed right count, with those actual left endpoints. The four-way fixed price is defined only when the four observed passing sets intersect.
* Replaying **H, C and P** starts all four local laws at 8,192. At each request for a count the lookup returns only that count's independently inverted box. The selection function receives current boxes, costs, the model priority, normalizer coefficients and the current state. Neither F's next observation nor even its availability enters that function. A requested but unavailable observation ends the comparison. The separate balanced endpoint pays for 16,384 on every left law and 1,024 on R, even when an earlier stop could have succeeded.
* Searching **all legal action orders** asks if assigning different orders to X and Y could save any further products on these records. Each target stops on its own first pass. We require both to succeed. An observed feasible minimum on a partial grid has no claim to global optimality. The scores here refer only to core products, with no hypothetical credit for elapsed time.

A state has six entries, first the gate number, then observations for L0, L1, L2, L3 and R. The first two states have the same counts and hence the same field price. Every opened path pays $4nU+(36n^2+16kn)M$, with $U$ from the actual burn. A missing field or an unavailable look has no price to success. Neither determinism of burn nor equality of two observed counts implies any coupling of the random trajectories. The trigger always uses the [exact gate and radius](PROOF.md), without intersection across time. A pre-terminal look in this calculation cannot establish a fresh local epsilon answer.

## Why the finite search is exact on complete records

The legal orders place three successive remote increments among seven positions, with four left increments permuted arbitrarily. This gives $\binom{7}{3}4!=840$ schedules. The two initial checks, opening R and the final four increments have fixed positions. Inspect each walk in order without skipping failures. Stop a target at its first success. A missing prefix before success makes the path unassessed for that target. Minimizing over 840 prices separately gives the two individual costs, whose sum is the separate optimum. Minimizing the row sums gives the common cost. All ties survive. The Cartesian product of the two individual sets of optimal schedules encodes all separate ties.

A second solver works on states and active targets without enumerating permutations. At state $s$, charge the entire price $W_i(s)$ for every active target $i$ whose gate succeeds. Remove those targets. If none remain, stop. Otherwise add the minimum successor value with the remaining targets, treating absence of any complete observed continuation as infeasible. Since a target pays only upon its first hit and all successors have strictly greater depth, backward induction proves this recursion. It uses no assumption of monotone passes. At most 70 states and three nonempty active sets occur per key. At most five legal successors leave any state. A toy grid exhausts all 256 pairs of pass patterns and compares this recursion with brute force, including patterns that become insufficient after a pass.

A third check minimizes the sum over pairs of comparable sufficient states. Any common walk visits only comparable states. Conversely, visit the earlier of two comparable states, then the later one, then append unused increments. The remote chain and forced tail respect that construction. First successes may occur earlier, reducing or preserving costs. Thus on complete records the two minima coincide. We perform this check only when the complete grid is observed and all 840 orders are assessed up to first stops or exhaustion.

For diagnosis on complete records, let $V(s)$ be the minimum absolute cost to succeed from unresolved state $s$ for one target. The loss of forcing successor $s'$ is $V(s')-V(s)$ whenever both are finite. The chosen losses telescope exactly to that policy's excess over the separate target optimum. This distinguishes a large error in predicting the next radius from an action that actually increases final work. The comparisons are calculated only after the causal walks, and never affect them.

## Reading the files

| Output | Interpretation |
| --- | --- |
| ledger.csv, policies.csv | All scheduled slots, actual grades, paid prices and paths. A one-letter mode denotes a live cold policy here. |
| gates.csv, trajectories.csv | Gate sequences, work, points, exact radii, forecast scores and realized changes. F levels 0 and 1 are marked offline. |
| pairs.csv | Both questions per key and arm, replication stages, F minus A decomposition and first differing choices at shared unresolved states. |
| matches.csv, comparisons.csv | Matched targets, lost coverage, grades and contributions by burn and observations. The contrast PC means P divided by C. Savings equal C minus P. Aggregate ratios divide sums over the same rows. |
| shadow.csv, F_right.csv, F_fixed.csv | Prior replication diagnostics with actual left endpoints, incident tightening and R prefix prices. |
| F_states.csv | Every tested allocation or explicit gap, with exact gate, normalized point, extremizer indices and charged products. |
| F_replay.csv, F_choices.csv | Same-record H, C and P paths, forecasts and realized changes, plus the balanced endpoint. |
| F_orders.csv | All 840 orders per key, both stops, total price and three separate tie flags. X and Y entries give price, outcome and terminal state. A witness in summary.json is the zero-based order index within the key. |
| F_alternatives.csv | Forecast and actual one-step gains for legal alternatives, separately from any lost products computed by the continuation recursion. |
| summary.json | Counts, spent prices including failures, operational verdicts, common and separate search results, availability and policy gaps. |

The grid sweep evaluates at most 70 real gates per target, reusing states already computed for current-box replay. P examines at most five candidates on each of at most seven free steps. Gate work fields record vertex counts, exact cross-comparison lengths and pair totals. The verifier uses 32 endpoint trials per simplex enumeration. The candidate count 24 in a gate's work record describes the corresponding online permutation enumeration. The search checks at most $840\cdot2\cdot14$ state visits per key, plus the independent recursions and at most $70^2$ comparable pairs. Each continuation diagnostic uses at most 70 one-target states. These are offline analysis costs. No timing is transferred from an actual arm to a different hypothetical path.
