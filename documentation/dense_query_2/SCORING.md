# How to read DENSE-QUERY-2

The offline [scorer](../../research/dense_query_2/score.py) uses the sealed schedule and receipts. Check the evidence with the separate replay before interpreting these scores. Use Python 3.12 with Matplotlib 3.10.8 for the plot.

    python3 -I -B research/dense_query_2/score.py /path/to/evidence /tmp/dq2-tables

## Outcomes and paid work

The two disorder keys are the replication units. The primary blocks are 5 and 7, both 128 sites with positive tilt. We predict X will usually accept at level 0 and Y at 2. A full positive result requires validity, the primary query contrast and strict product savings on each primary key. Preserve the previous panel's scores separately. Disorder, rank and right precision all changed across studies.

A completion requires verified publication of all four original coordinates on the assigned bytes, successful independent replay, isolation and compliance with the cold and internal budgets. A and F must also pass their own policy checks. Use G's actual route and grade. Each noncompletion earns zero answers and retains its spent work. Identify separately the slots with a paid right call lacking a verified certificate, a verified right certificate but a wide original gate, and any other publication or budget failure. Panel preservation against each specified control requires no lost answers or weakened grades. Unlaunched rows stay visible. A matched ratio requires success on both sides and comparable units. Aggregate ratios divide sums over matching rows. CPU, wall, audit, storage, peak memory, words, linear algebra and binary64 core products are separate quantities.

A clean contrast requires two verified A answers with first sufficient X level 0 or 1 and Y level 2, corroborated on the two F streams by their own first sufficient levels in those same two classes. F may retain an independently checked early prefix if the tail fails. Both F answers must be complete for the primary pass. F levels 0 and 1 are reconstructed offline. A never earns a skip on a refusal. Report the stages separately even if the two streams agree on whether to buy R. Missing orders are censored. Reversal means Y could stop earlier and discordance means the two stream orders differ.

The economic criterion compares A against F on the two successful original questions summed separately at each primary key. Both inequalities must be strict. F minus A splits exactly into F minus A left products, F right products avoided on successful A omissions and F minus A right products on continuing questions. Each field path pays $4nU+(36n^2+16kn)M$ including its burn. Disputed or missing prices cannot earn a product win. A product win by itself cannot establish net benefit. Compare the full ledger including failures. Compare G separately because the representation, precision and solver routing can all differ.

## Hindsight diagnostics

For each verified left prefix, the depth-0 cap requires gate 0 to pass. The through-1 cap also accepts a level-1 rescue. A missing level 1 after level 0 passed contributes only the recorded level-0 result. For gates observed at both levels compare radius and projected boxes. When an R certificate is available also compare the final gate with and without the incident bound, holding the same left and R data fixed.

Reprice F using its first sufficient level under the original tolerances. Separately, use the complete reciprocal sums of each statistically replayed R look with positive numerator to test the original gate on that trajectory. The simultaneous bounds already cover all scheduled looks. A qualifying original gate here supplies no new 1/16 subanswer or publication. Charge all four actual left paths, plus the actual right burn and right observations through the indicated count whenever a solve is priced. Report the earliest qualifying observed R count per trajectory and the first sufficient prefix allowing a stop before R. Intersect the four sets of qualifying observed R counts in blocks 5 and 7. Price the smallest element on every trajectory, even for X. An empty intersection gives no common price. No later counts, counterfactual clock times or alternate official scores are inferred. This is a hindsight diagnostic, independent of prospective success criteria.

## Sensitivity proof

**Robustness to the level-0 set.** Every unit vector for the cut mass is admissible. Its normalized mixture equals that column's response. The infinity-norm distance from any point to the furthest response is at least half the largest pairwise label separation by the triangle inequality. Thus a certified lower bound is
$\frac12\max_x [\max_j p_{j,x}^{\rm lo}-\min_j p_{j,x}^{\rm hi}]_+$.
The coordinates of a four-response midpoint need not sum to one. A large gate radius alone need not imply a large ideal radius.

**Shift in the actual paired laws.** Check equal maps, targets, left hashes, ordered bridge and every token except the B unary. Read the multipliers in ordered column coordinates. Two labels form C with multiplier 7 and two form H with multiplier 1/7. Consequently both cut and full C odds increase by 49. Conditional cut probabilities within a group agree across signs because its two unnormalized weights scale together. Use only the positive F left boxes once and both aligned F solved right boxes, with their valid level-1 intersection. Missing certificates give unavailable comparisons.

For each right polytope enumerate vertices by fixing three coordinates to endpoints. For each group, divide the first label's mass by group mass at all vertices with strictly positive group mass. This encloses its conditional probability. Indeed any feasible cut vector is a convex combination of vertices. The conditional probability is the average of the defined vertex quotients weighted by convex weight times group mass. At zero group mass both numerator and denominator are zero and that vertex contributes nothing. True mass is positive but may be arbitrarily small. Intersect the two conditional intervals across signs and use the complement for the other label.

Let $q$ be that within-group conditional vector, $r_j=\sum_i a_i f_j(i)/f_0(i)$ and write
$$
R_g=\sum_{j\in g} q_j r_j,\qquad
P_g(x)=\frac{\sum_{j\in g}q_j r_j p_j(x)}{R_g}.
$$
Each denominator is positive. Enumerate common $a$ vertices and both conditional endpoints per group, using lower or upper response endpoints as appropriate. The functions are separately affine or linear-fractional. Holding the other arguments fixed, a positive-denominator affine quotient at any convex combination is a denominator-weighted average of vertex values. Successive replacement by vertices proves extremality. Bound $R_C/R_H$ directly with the same $a$ in numerator and denominator. Computing separate enclosures of the two responses and then subtracting may lose dependence. Allowing conditional probabilities and total mass to vary separately may also enlarge the set. Both relaxations are conservative.

Define $H(v,s)=vs/(1-v+vs)$, increasing in $v$ and nondecreasing in positive $s$. Intersect the minus cut C mass interval with $H(\text{plus interval},1/49)$ to obtain $T$. The minus full C mass is $z=H(T,R_C/R_H)$, enclosed using aligned lower and upper endpoints. The plus full mass is $H(z,49)$. Within-group full responses are unchanged. Thus the absolute shift is
$$
|P_C(x)-P_H(x)|\,[H(z,49)-z].
$$
The bracket derivative is $49/(1+48z)^2-1$. Its minimum on an interval occurs at an endpoint and its maximum at $1/8$ when contained, otherwise at an endpoint. Multiply the two nonnegative enclosures. Taking maxima of label lowers and of label uppers encloses the infinity norm. Declare Y larger only when its norm lower exceeds X's upper.

A strict lower bound above $2\varepsilon=0.010$ rules out a common estimate across the two worlds by the triangle inequality. Upper bounds at or below $0.010$, inconclusive intervals and missing data are distinct. The visible changed unary might still allow another algorithm to avoid the solve. The prospective union bounds are $2D$ per tilt comparison, $4D$ per X/Y comparison and $16D$ across all eight tilt comparisons. A claim spanning every original sampled question and arm can use $48D$. Earlier checks share the full scheduled risk bound. None of these bounds conditions on publication, independence of errors or an observed outcome.

## Tables

| File | Contents |
| --- | --- |
| ledger.csv | All 48 slots, assignments, deadlines, process and audit measurements, certification, right disposition, radii and ideal radius lower bounds |
| subcalls.csv, phases.csv | Field stages, burn, observations, operation counts and producer phases. Each slot's cost.json includes the detailed derivations and non-field work |
| looks.csv | Reached counts, cumulative products, available statistical witnesses, reconstructed original gates and explicit gaps in data |
| gates.csv | Labelwise audited gates, ordered bridge labels, response, ratio and weight intervals, points, radius, slack and unresolved-weight impact |
| pairs.csv, matches.csv | Eight model pairs and 32 target/control comparisons with gains, losses, grades, order, cost decomposition and matched ratios |
| shadow.csv, fixed.csv | Depth caps, tightening due to the cheap bound, first sufficient prices and common observed right prefixes |
| sensitivity.csv, sensitivity_labels.csv | Eight opposite-tilt bounds and the 32 label intervals in public and generator coordinates |
| summary.json | Totals, primary decisions, matched sets, target splits, fixed-prefix comparison and sensitivity counts |
| work.png | Spent field work by arm, size and target including refused and censored calls |

Blank cells indicate unavailable or inapplicable values. Exact decision arithmetic uses rationals. Display decimals, clock differences and descriptive ratios never decide a mathematical gate. Monitor CPU is separate from child CPU. Combined wall adds cold and audit. Slot bytes include all files in that request directory. Receipt bytes count the answer file alone. The cold residual subtracting screening and prefix logging is descriptive only.
