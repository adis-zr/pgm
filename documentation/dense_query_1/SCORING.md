# DENSE-QUERY-1 frozen scoring rules

[score.py](../../research/dense_query_1/score.py) is an offline reduction of the sealed schedule, input files, supervisor records, answer prefixes, independent audit results and cost ledgers. It has no solver, generator or trajectory dependency. Run the independent replay before trusting the scores. The command below uses Python 3.12 and Matplotlib 3.10.8 for the illustration. Give it the directory containing `schedule.json`, `inputs/` and `slots/`, and a separate output directory.

```bash
python3 -I -B research/dense_query_1/score.py /path/to/evidence /tmp/dq1-tables
```

## Outcomes

The inventory contains two disorder keys, eight models, sixteen singleton marginals and 48 slots. Model blocks 5 and 7 are the 128-site positive-tilt primary comparisons. The other six are paired challenges. We predict less sensitivity for X than for Y. Tilts, labels, overlapping models, repeated local factors and independent OS paths do not increase the number of independent keys.

A completion requires the whole original four-label publication, byte-identical inputs, isolated process, successful independent replay and both supervisory limits. A/F additionally require the checked gates and stopping policy. G retains the actual producer. An unverified publication earns zero. A killed slot, alarm, refusal or missing answer stays in the ledger. An unlaunched slot cannot create a gain or loss. A refusal has incurred cost but unknown cost to success.

The first sufficient level is the earliest verified gate with normalized dyadic radius at most 1/200. Level 0 accepts any remote mass. Level 1 uses the deterministic incident bound. Level 2 buys the remote marginal. On A a comparison requires both original completions. On F a checked sufficient prefix survives as a diagnostic if the mandatory tail fails. Only a successful full tail can count as an F completion. Censored means that an order is missing. Discordance means that the two observed orders differ. We also record differences of specific levels even when the orders agree. Any observed reversal counts as contrary evidence.

The primary mechanism requires both keys to show X at 0 or 1 and Y at 2 on **each** stream. The stricter version additionally requires all F completions. We also report any clean directional contrast and the narrower 0 versus 1 contrast. The core work test requires A and F to complete both targets at **each** primary key with strictly fewer summed field products for A separately at each key. No missing or disputed field count supplies this comparison. This test alone cannot establish a net cost saving. Compare coverage, grade, total cold time, process CPU, monitor CPU, independent audit and the remaining operation classes. Monitor CPU is listed separately. Ratios of sums use only matched verified successes with comparable units. They carry no extrapolation beyond this schedule.

The offline depth caps use only checked, recorded stages. The level-0 policy stops after the local computation. The through-1 policy may accept a recorded level-0 success, otherwise it requires a level-1 success. Strictly stage-1-only coverage is tabulated separately. A missing stage is unknown. A successful level-0 A decision does not fabricate a stage-1 measurement. These counts do not simulate new trajectories, elapsed times or counterfactual publications.

## Opposite-tilt test

For each size, key and target, require equal canonical left hashes, identical maps and identical oriented cuts including column classes. The verified F positive-tilt left enclosures give the **same** ratio interval and local response bounds in both worlds. Use the last independently checked F remote interval in each world, tagging whether both bought the remote marginal. Never subtract two independent noisy local answers.

For a label, the absolute shift is the product of the absolute local response difference and the absolute change in the mixing weight. For a signed interval $[l,u]$ the magnitude lies in $[\max(0,l,-u),\max(|l|,|u|)]$. For fixed $r>0$, $h$ increases in $t$. The minimum across the two remote intervals occurs at the closest endpoints, or is zero for overlap. The maximum occurs at one of the two opposite endpoint pairs. For masses $x,y$ the absolute change is

$$
D(r) = \frac{|x-y|r}{a+br+cr^2},\qquad
a=(1-x)(1-y),\quad b=x(1-y)+y(1-x),\quad c=xy.
$$

Its derivative has the sign of $a-cr^2$ when $x\ne y$. A minimum in the shared ratio interval occurs at an endpoint. For the maximum use the appropriate endpoint, or $|x-y|/(b+2\sqrt{ac})$ if the critical point is interior. Round the radical down to an 80-bit fractional grid by integer square root and cap the upper bound at one. Remaining arithmetic is exact rational arithmetic. Nonnegative interval products enclose each label. Taking the maximum of the four lowers and the maximum of the four uppers encloses the infinity norm, without assuming independence.

A **strict** lower bound above $2\varepsilon=1/100$ rules out one fixed estimate serving both tilts by the triangle inequality. Other tests are inconclusive for this claim. Cases with an upper bound at or below the threshold get a separate flag. A failed gate alone proves no lower bound. Another algorithm may exploit the changed unary cheaply. The prospective union-bound risk ceiling is $2\times10^{-6}$ per fixed target comparison, $4\times10^{-6}$ per fixed two-target comparison and $16\times10^{-6}$ across all eight tilt tests. These ceilings allocate the full request budgets before seeing outcomes. No independence or conditional-on-success guarantee is used. The exact uniform control is a separate deterministic test in validation.

## Reading the tables

| File | Interpretation |
| --- | --- |
| `ledger.csv` | One row per slot. First and last gates, method, checked status, spent products, timing, supervision, diagnostics and identities. A blank means unavailable or inapplicable. |
| `subcalls.csv` | Field records, completed burn, observation price, margin and typed counters. Full work by phase and any non-field fallback are in each slot's `cost.json`. |
| `gates.csv` | Four rows per independently replayed gate. Public and generator labels, exact intervals, signed spread, impact, rounded point, normalized radius and slack. Decimal columns are for display. |
| `pairs.csv` | Eight model blocks with stream orders, matched two-target sums, A/control ratios and directional tests. A negative F-minus-A left term is additional left work paid by A. |
| `matches.csv` | Per-target gains, losses, grade changes and comparisons against each control. A ratio under one means lower measured A cost for that individual unit. |
| `shadow.csv` | Offline depth caps on the A and F streams separately. |
| `sensitivity.csv` and `sensitivity_labels.csv` | Opposite-tilt test and label-level enclosures. |
| `summary.json` | Aggregates, directional and primary work criteria, separate coverage and costs for spent, successful and failed slots. A blank total does not erase a known prefix. |
| `work.png` | Core field products spent. Independent size scales. A cross marks no credited publication. Other work is listed separately. |

The cost columns `prefix_s`, `coarse_s` and `early_gates_s` isolate observed logging and screening. The arithmetic residual `cold_less_screen_and_logs_s` subtracts these phases only. It is an offline sensitivity calculation. A changed F policy could change downstream timings or require rechecking its final proof without the coarse intersection. Serialization, publication and cleanup stay inside the measured cold charge. No residual substitutes for the original score.
