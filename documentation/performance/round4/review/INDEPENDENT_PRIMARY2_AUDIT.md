# Independent audit of round 4 primary2

Checked 732 cells / 732 terminal receipts; 3241.310982 primary2 seconds and 6569.713557 shared primary seconds.

Independent gate recomputation ELIGIBLE. The one-repeat CSP_12 partial loss is real; all own-policy both-repeat completion and confirmed partial-coordinate gates pass. Eligibility is not default integration, universal dominance, or an unseen-benchmark claim.

Raw artifact/contract/geometry/source/checkpoint/CLI-summary faults: 0/0/0/0/0.
Exact-rational simplex checks cover 211112 variable boxes, including 176 partial boxes; 468415 published coordinate instances. Deterministic conflicts: 0. JT serialized-point exclusions after 5e-10: 0 / 179420 same-repeat coordinate comparisons.

- primary: rehashed all 24 archived references (15 distinct archived files), 417 frozen source-file references, and 122 model/evidence bindings.
- primary2: rehashed all 24 archived references (15 distinct archived files), 423 frozen source-file references, and 122 model/evidence bindings.

Both input panels bind the same 61 model/evidence pairs. Primary2’s embedded prior freeze and receipt hashes match the original primary files; both scoring debits are included.

| Arm | Both-repeat completions |
|---|---:|
| BASE_ACCEPTED | 45 |
| PGM_ACCEPTED | 45 |
| BASE_AUTOMATIC | 54 |
| PGM_AUTOMATIC | 54 |
| LIBDAI_JT | 34 |
| LIBDAI_BP | 61 |

| Release gate | Independent verdict |
|---|---|
| strict_validity | PASS |
| full_matrix | PASS |
| accepted_preservation | PASS |
| automatic_union_preservation | PASS |
| partial_coordinate_preservation | PASS |
| bn13_anytime_return | PASS |
| accepted_preservation_cost | PASS |
| automatic_vs_automatic_cost | PASS |

PGM_ACCEPTED: completion losses []; confirmed cost flags []; 0 material gains []; partial lost/gained instances 148/1749.

PGM_AUTOMATIC: completion losses []; confirmed cost flags []; 12 material gains ['ANDES', 'Alchemy_11', 'BARLEY', 'BN_31', 'CSP_13', 'DIABETES', 'INSURANCE', 'MILDEW', 'Pedigree_13', 'mastermind_03_08_04-0003', 'mastermind_03_08_05-0003', 'mastermind_05_08_03-0002']; partial lost/gained instances 0/62.

Automatic versus accepted (separate diagnostic, not own-policy release gate) has flags [{'task': 'CSP_13', 'ratios': [1.307806207251345, 1.2964353455344175], 'differences_s': [2.289715982999951, 2.199540364999848]}].

CSP_12 accepted repeat 2 loses 148 EXACT coordinates (baseline 148, candidate 0); repeat 1 publishes zero in both. The exact lost-coordinate intersection is empty, so the prespecified confirmed-partial-loss gate passes. The raw constant-block recovery boundary lacks phase detail needed to separate implementation overhead from host variation; no blanket no-regressions claim is justified.

The original-model exact JT scope excludes any positive source-DAG normalization delta, even with a DETERMINISTIC public guarantee. It is separate from the frozen normalization-inclusive declared scope.
- PGM_AUTOMATIC: strict original-model exact-algorithm cohort 33/34; per-repeat candidate/JT medians {'1': 2.4058164921195724, '2': 2.3281023340798095}; faster in both 12; excluded [{'task': 'CSP_13', 'classes': ['PAC', 'PAC']}].
- PGM_ACCEPTED: strict original-model exact-algorithm cohort 26/27; per-repeat candidate/JT medians {'1': 13.747014531683636, '2': 11.465642090990897}; faster in both 4; excluded [{'task': 'CSP_13', 'classes': ['PAC', 'PAC']}].
- BASE_AUTOMATIC: strict original-model exact-algorithm cohort 31/34; per-repeat candidate/JT medians {'1': 2.729550472826029, '2': 2.5416088298480513}; faster in both 11; excluded [{'task': 'ALARM', 'classes': ['DETERMINISTIC_APPROXIMATION', 'DETERMINISTIC_APPROXIMATION']}, {'task': 'CSP_13', 'classes': ['PAC', 'PAC']}, {'task': 'INSURANCE', 'classes': ['DETERMINISTIC_APPROXIMATION', 'DETERMINISTIC_APPROXIMATION']}].
- BASE_ACCEPTED: strict original-model exact-algorithm cohort 26/27; per-repeat candidate/JT medians {'1': 11.304566414417074, '2': 11.282506940086726}; faster in both 3; excluded [{'task': 'CSP_13', 'classes': ['PAC', 'PAC']}].

Automatic-only versus JT coverage: 20 tasks, first-repeat guarantee-family counts {'PAC': 9, 'EXACT_ALGORITHM_ENCLOSURE': 9, 'DETERMINISTIC_APPROXIMATION': 1, 'STRICT_EXACT': 1} (individual repeated classes and JT refusals are in JSON). Resource refusals/timeouts are not latency-ratio denominators.
BN_13 returns all 232 coordinates in all four candidate cells, but the same-host baseline also completes: the result supports delivery preservation, not a newly solved benchmark.
JT points establish a numerical agreement diagnostic, not independently certified truth. Exact-algorithm rounding enclosures are not strict exact arithmetic. The first primary FAIL/HOLD and its raw artifacts remain unchanged; no inference, build, or scoring rerun was performed.
