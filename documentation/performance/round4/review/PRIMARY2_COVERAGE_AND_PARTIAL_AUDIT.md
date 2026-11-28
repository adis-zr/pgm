# Primary2 narrow coverage and partial-coordinate audit

PGM_AUTOMATIC completes twenty tasks in both repeats for which JT completes neither repeat. Actual row sources yield:

| Algorithm / guarantee class | Tasks |
|---|---|
| STRICT_EXACT (1) | blockmap_10_01-0009 |
| EXACT_ALGORITHM_ENCLOSURE (9) | BN_31, DBN_16, Promedus_18, linkage_13, mastermind_03_08_05-0003, mastermind_05_08_03-0002, or_chain_186.fg, or_chain_188.fg, or_chain_209.fg |
| DETERMINISTIC_MODEL_APPROXIMATION (1) | MUNIN1 |
| PAC (9) | BN_12, BN_13, BN_15, CSP_11, ObjectDetection_24, ObjectDetection_30, ObjectDetection_39, ObjectDetection_43, fs-07 |

JT aborts on nineteen tasks with its own `Out of memory` admission exception in `clustergraph.h:252`, `VarElim`; these are not measured RSS kills. `blockmap_10_01-0009` alone has two outer timeout kills (20.001979 / 20.005194 seconds). These are coverage comparisons, not latency ratios.

MUNIN1 uses source-DAG normalization with delta 5.046599999708433e-7 in each repeat; it is a valid deterministic approximation to the original model. Its exact fraction and certificate location are retained in the JSON.

## CSP_12 accepted-policy coordinate loss

| Repeat | BASE_ACCEPTED published | PGM_ACCEPTED published | Lost | Baseline / candidate wall |
|---|---:|---:|---:|---|
| 1 | 0 | 0 | 0 | 9.817875 / 9.870629 s |
| 2 | 148 | 0 | 148 | 9.707201 / 9.827810 s |

All 148 lost rows in repeat 2 are EXACT. Baseline returns PARTIAL_EXACT; candidate returns DEADLINE. Both return zero in repeat 1. Therefore the frozen intersection of exact lost coordinate keys across both repeats is empty, and the confirmed partial-loss gate correctly passes. The one-repeat loss must remain disclosed.

All four cells report 67 eliminated variables, 23,991,670 elimination work, twelve constant blocks and zero live blocks. This is the inherited half-budget constant-block recovery path, not PAC sampling or final checkpoint suppression. Candidate retained checkpoint count is zero. Individual recovery timings are absent, so the evidence does not distinguish implementation overhead from host variation.

Full cohort cells, source labels, exact DAG deltas, raw hashes and the 148 coordinate keys are in `PRIMARY2_COVERAGE_AND_PARTIAL_AUDIT.json`. No inference, tests, builds, source edits or raw-output edits were performed.
