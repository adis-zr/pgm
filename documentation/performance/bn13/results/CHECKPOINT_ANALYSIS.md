# BN_13 offline checkpoint analysis

Observed diagnostic states only; no new inference, no new publication, no production timing claim and no historical gate change

| Observed cell | Returned | Saved draws | First saved pointwise-all bracket | Last natural already-retained rows |
|---|---:|---:|---|---:|
| observed_baseline_automatic_s1_r1_20s | 0 | 1048576 | not observed | 162 |
| observed_candidate_automatic_s1_r1_20s | 0 | 1130496 | not observed | 164 |
| observed_candidate_automatic_s2_r1_20s | 0 | 1130496 | not observed | 166 |
| observed_baseline_automatic_s2_r1_20s | 0 | 1064960 | not observed | 162 |
| observed_candidate_automatic_s1_r1_30s | 232 | 1196032 | not observed | 232 |
| observed_baseline_automatic_s1_r1_30s | 232 | 1212416 | (1196032, 1212416] | 232 |
| observed_baseline_automatic_s2_r1_30s | 232 | 1228800 | (1196032, 1212416] | 232 |
| observed_candidate_automatic_s2_r1_30s | 232 | 1228800 | (1196032, 1212416] | 232 |

Same-draw comparisons:

- observed_baseline_automatic_s1_r1_20s versus observed_candidate_automatic_s1_r1_20s: 64 shared checkpoints; state bitwise identity True; mismatches [].
- observed_baseline_automatic_s1_r1_20s versus observed_candidate_automatic_s1_r1_30s: 64 shared checkpoints; state bitwise identity True; mismatches [].
- observed_baseline_automatic_s1_r1_20s versus observed_baseline_automatic_s1_r1_30s: 64 shared checkpoints; state bitwise identity True; mismatches [].
- observed_candidate_automatic_s1_r1_20s versus observed_candidate_automatic_s1_r1_30s: 69 shared checkpoints; state bitwise identity True; mismatches [].
- observed_candidate_automatic_s1_r1_20s versus observed_baseline_automatic_s1_r1_30s: 69 shared checkpoints; state bitwise identity True; mismatches [].
- observed_candidate_automatic_s1_r1_30s versus observed_baseline_automatic_s1_r1_30s: 73 shared checkpoints; state bitwise identity True; mismatches [].
- observed_candidate_automatic_s2_r1_20s versus observed_baseline_automatic_s2_r1_20s: 65 shared checkpoints; state bitwise identity True; mismatches [].
- observed_candidate_automatic_s2_r1_20s versus observed_baseline_automatic_s2_r1_30s: 69 shared checkpoints; state bitwise identity True; mismatches [].
- observed_candidate_automatic_s2_r1_20s versus observed_candidate_automatic_s2_r1_30s: 69 shared checkpoints; state bitwise identity True; mismatches [].
- observed_baseline_automatic_s2_r1_20s versus observed_baseline_automatic_s2_r1_30s: 65 shared checkpoints; state bitwise identity True; mismatches [].
- observed_baseline_automatic_s2_r1_20s versus observed_candidate_automatic_s2_r1_30s: 65 shared checkpoints; state bitwise identity True; mismatches [].
- observed_baseline_automatic_s2_r1_30s versus observed_candidate_automatic_s2_r1_30s: 75 shared checkpoints; state bitwise identity True; mismatches [].

Cautions:

- Observer I/O and earlier import consume the same attempt allowance; timings are instrumented diagnostics.
- A snapshot passing valid_publication does not mean the production worker published it; require returned rows and contract checks for completion.
- Offline cumulative eligibility uses a different check schedule and is a counterfactual diagnostic only.
- Saved crossings have 16384-draw resolution and do not prove interval monotonicity or a unique first threshold.
- Natural width eligibility is the observer's floating comparison; exact predicates were replayed only for complete saved accumulators.

Integrity issues: 0. Offline inversions: 564. Inputs unchanged: True.
