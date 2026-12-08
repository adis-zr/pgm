# Applying the FM37 bounds to the frozen cohort

The numerical test is independent of the published answers. For each profile and size, take the joint event that all drivers and no ordinary causes are active. The lower bound on its prior mass is `h^d (1−μ)`, where `h=1/16` and `d` is the number of drivers. Multiply by the support floor below to get the witness `z`. The columns headed U are factorial-moment upper bounds on the omitted prior mass, including the driver mixture. All entries are exact.

| Profile | d | μ | Support floor | U₂ | U₃ | Sufficient after rounding |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| A | 1 | 1/64 | 121/128 | 69/8388608 | 271/6442450944 | Rare and three, each width < 0.00015 |
| B | 1 | 1/4 | 121/128 | 9/2048 | 31/98304 | Three, width < 0.0072 |
| C | 2 | 1/64 | 121/128 | 10187/134217728 | 19019/34359738368 | Three, width < 0.00016 |
| D | 1 | 1/4 | (121/128)^R | 9/2048 | 31/98304 | Neither test suffices |

## What the checker verifies

`research/promedas37/inventory.py` uses Python integers and fractions. The `uniform` calculation covers **340 profile and size combinations**, all integer sizes 32 through 128 for A/B/D and all even sizes in that range for C. This part needs no seeds. It substitutes the source-independent extrema into the proof in THEORY.md. For each order it adds `2^120 × 2^(1−p) + 2^(−39)` to `U/(z+U)` at the prescribed precision. Output decimal bounds use the ceiling at twelve decimal places. The assertions use exact fractions throughout.

Even replacing the support factor by 1 for B/C, or by its largest possible value `(31/32)^R` for D, leaves the indicated unsuccessful prior-only tests above 0.01. This concerns a particular sufficient condition. The computed cap can be smaller, especially for the tilted rare route.

For these full and split shapes, `E=R²` or `R²/2`. Each chain of length ℓ has ℓ−1 gates and one terminal. The resulting `R` unary, `E−R` ternary and `R` binary factors give `n=R+E`, `S=11E−2R`. All roots are unobserved. The competing family screen in `planning/competition.py:eligible` holds by construction, with binary variables, distinct children covering every ID, ternary gates and evidence 1 on each binary terminal. Public selection additionally requires the precedence, time and memory checks in COST.md.

For a fixed size, the largest quote for each retained method occurs at ALL. The smallest allowed numerical budget occurs at eight coordinates. The checker compares **the sum** of both ALL quotes with that smallest budget. To exclude signed findings, it compares a lower bound obtained by setting all recovery terms to zero except eight coordinates with the largest possible budget. It computes the full exponential price as an integer for this comparison, while also checking when the production bit-length screen omits that price. Projected memory increases with q at fixed size. The logged first veto sizes apply at the 2 GiB ceiling, with separate thresholds for ALL and FOCUSED. Lower concurrent headroom can cause earlier refusal.

## Source binding and historical scope

The second part independently derives the input properties for the 16 models in FM36 `INVENTORY.json` from the fixed domain, seed and compact-JSON digest specification in `documentation/promedas36/PROTOCOL.md` and `research/promedas36/generate.py`. In C, inverse permutation rank minus the assigned offset modulo R must be less than R/2. This reconstructs the cyclic supports without assuming equal chain lengths. The checker verifies root degrees, one driver per chain, distinct root occurrences, positive priors, ordinary mean, odds sum, scalar widths including gate products and complements, and chain bounds. It reconstructs the evidence and both ordered coordinate arrays from the chain lengths and variable numbering, then checks their 16 and 32 digests.

The pinned inventory records model digests and historical paths, without raw UAI files. Model identity here relies on the accepted FM36 and FM36-R source verification. The checker cross-checks the inventory bindings between models and tasks. It neither rewrites nor rehashes UAI bytes. It compares the two support bounds, retained witness, both tail and exact-width expressions, dimensions, precision, budget, all 96 method quotes and their maximum-workspace decisions against `PREDICTIONS.json`. Historical forecasts and campaign labels are left intact.

`price_at_cap` is the total numerical reservation if the portfolio gets 2 GiB. `if_finished2` and `if_finished3` are symbolic counts for reaching the final operation of that action, even when it would be skipped or vetoed. For the tilted calculation, a root of degree b belongs to b singletons and `choose(M,2)−choose(M−b,2)` finding pairs. Summing these values counts the union visits in COST.md. The historical comparison uses the A96/A128 endpoint pairs in FM36-R `analysis/QUERY_SAVINGS.json` and the four mixed-path rows B64/C64 ALL and B96/C96 FOCUSED in FM36 `REPORT.md`. No count is assigned to an interrupted action.

| Request | Rare quote | Three quote | Three projected bytes | Historical observation |
| --- | ---: | ---: | ---: | --- |
| A128 FOCUSED | 97,002,896 | 3,476,132,756 | 2,797,389,376 | Rare validated in 36,511,962 endpoints |
| A128 ALL | 109,879,376 | 4,269,394,772 | 2,970,362,176 | Rare validated in 61,872,270 endpoints |
| B96 FOCUSED | 41,000,016 | 1,098,509,012 | 1,314,342,976 | Validated in 192,839,574 endpoints including rare |
| C96 FOCUSED | 20,604,720 | 550,732,436 | 1,040,372,992 | Validated in 132,843,296 endpoints including rare |
| C96 ALL | 23,341,136 | 675,631,252 | 1,088,696,576 | Deadline, complete count unknown |
| C128 FOCUSED | 48,685,322 | 1,741,517,320 | 2,321,598,016 | Three vetoed by workspace |

In split-driver C96 FOCUSED the first action spent 10,736,878 endpoints. The second spent 122,106,418, within the combined quote of 571,337,156. Both methods still process every finding. A128 saves 25,360,308 actual endpoints by requesting four variables instead of all unobserved variables. Its rare quote falls by only 12,876,480 because the quote already allows worst-case root and touched-state recovery in the global terms. Comparing the two campaign times cannot isolate query effects from the intervening transport repair.

The historical join uses FM36-R `analysis/COMBINED.json`. Of 32 requests, 18 completed and 16 independently validated. Of 76,880 published coordinates, 74,824 validated. The remaining **2,056 B32 coordinates are OPEN** across both scopes. None of these observations changes a premise of the width or admission tests.
