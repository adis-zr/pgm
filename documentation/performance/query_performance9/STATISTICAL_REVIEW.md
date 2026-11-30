# Independent statistical review

PASS: the eight noninferiority intervals and two benefit lower bounds recompute exactly from the frozen PAIRS.csv, using the frozen statistics module. Their complete interval dictionaries and the final classifier agree with ANALYSIS.json. No inference or full analyzer rerun was performed; no frozen file was changed.

The review also checked every pair against the two corresponding CONTRACTS.csv rows, including seed equality and all four metric subtractions. Counts are 488 all-marginal, 480 query, 80 former-holdout and 64 A/A pairs. Benefit membership was checked by strict coordinate-set inclusion against each model's full all8 request: 50 contracts, 400 pairs.

| Primary hypothesis | Mean difference | Lower bound | Frozen margin |
|---|---:|---:|---:|
| all_marginal.complete_variable_coverage | -0.000186 | -0.017140 | -0.02 |
| all_marginal.completion | 0.000000 | -0.014186 | -0.02 |
| all_marginal.coordinate_coverage | 0.000105 | -0.015928 | -0.02 |
| all_marginal.time_utility | -0.000158 | -0.022329 | -0.05 |
| query.complete_variable_coverage | 0.067140 | 0.009156 | -0.02 |
| query.completion | 0.066667 | 0.009147 | -0.02 |
| query.coordinate_coverage | 0.067144 | 0.009199 | -0.02 |
| query.time_utility | 0.024259 | -0.019484 | -0.05 |

All eight lower bounds meet their noninferiority margins. The strict-subset completion comparison has 34 gain pairs, 2 loss pairs and 364 ties: an observed gain of 8 percentage points, with a one-sided lower bound of 2.05465 percentage points. It satisfies the declared benefit rule. The time-utility benefit does not pass: the observed gain is 2.85677 percentage points, below its 5-point material threshold, and its lower bound is negative.

Aggregate PASS does not erase local losses. There are 17 primary pairs with a negative completion or coverage difference and 3 primary contracts with a negative mean completion or coverage difference over their eight repeats. Their exact identities and differences are retained in STATISTICAL_REVIEW.json.

The 0.05 family allocation is unchanged: eight two-sided noninferiority hypotheses at 0.00375 each (four tails per hypothesis), plus two one-sided benefit hypotheses at 0.01 each (two tails per hypothesis). Material benefit means a material observed effect plus a positive lower confidence bound; the protocol does not generally require the confidence bound itself to exceed the material threshold.

These are finite fixed exposed-panel comparisons under the stated independent paired-runtime replication assumption. The seed and AB/BA design does not prove independence or stationarity of host noise. Eight repeats are not enough to establish noninferiority separately for every contract. A/A results are diagnostic and have not changed the margins or sample count. Former holdout inputs are now exposed; there is no unseen-model or cross-platform claim.

The new statistical PASS does not rewrite the earlier frozen HOLDs, fix Mac qualification, authorize integration, or establish broad libDAI speed dominance. It supports the narrower claim that this candidate meets the prospective aggregate noninferiority and query-benefit criteria on this execution panel.

Documentation clarification: each arm's time utility is 1 minus capped normalized time. Its candidate-minus-baseline difference equals baseline capped time minus candidate capped time. The latter is a paired difference in [-1,1], not an individual arm metric in [0,1]. This clarification changes no calculation or frozen file.

Review execution wall: 4.972974 seconds. The JSON sidecar binds the inputs and records all recomputed numbers and local losses.
