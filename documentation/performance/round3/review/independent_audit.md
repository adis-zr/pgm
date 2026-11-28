# Independent round3 artifact audit

732/732 cells, 732 terminal receipts, 4243.762s. Issues:0; analyzer discrepancies:0. Independent release:HOLD.

| Arm | Both-repeat completions | One-repeat only |
|---|---:|---:|
| BASE_ACCEPTED | 39 | 1 |
| PGM_ACCEPTED | 43 | 1 |
| BASE_AUTOMATIC | 51 | 1 |
| PGM_AUTOMATIC | 52 | 1 |
| LIBDAI_JT | 31 | 2 |
| LIBDAI_BP | 61 | 0 |

| Same-policy comparison | Material gains | Confirmed overheads | Completion losses |
|---|---|---|---|
| accepted_preservation | Grids_11, Grids_14, Segmentation_12, Segmentation_16, mastermind_05_08_03-0002 | none | none |
| automatic_vs_automatic | Alchemy_11, CSP_12, Grids_11, Grids_14, ObjectDetection_34, ObjectDetection_56, Segmentation_11, Segmentation_12, Segmentation_13, Segmentation_16, mastermind_05_08_03-0002 | none | none |

Confirmed partial-coordinate losses use the intersection of exact original variable:state keys across both repeats, restricted to mutually incomplete cells in both repeats. Equal counts on different keys do not qualify.
- accepted_preservation: 0 tasks with confirmed losses; 0 per-repeat lost instances retained.
- automatic_vs_automatic: 0 tasks with confirmed losses; 0 per-repeat lost instances retained.

| Kernel comparison | Verdict | Repeat1 median ratio | Repeat2 median ratio | Unmatched cells |
|---|---|---:|---:|---:|
| automatic_vs_automatic | SUPPORTED | 0.37623455711260123 | 0.347801354961531 | 0 |
| accepted_preservation | INCONCLUSIVE | None | None | 20 |

Kernel times are summed once per selected component. Route sequence, semantic plan and forward/reverse/multiplication/addition counts must match. Every unmatched cohort cell remains visible; matched-subset speedups do not silently satisfy the all-ten mechanism gate.

| JT comparison | Mutual tasks | Median PGM/JT wall | PGM faster both | PGM slower both |
|---|---:|---:|---:|---:|
| accepted_vs_jt | 26 | 11.227207497753898 | 3 | 23 |
| automatic_vs_jt | 31 | 5.274071565340095 | 8 | 22 |

Family and fixed variable-count summaries, exact coordinate losses, all matched timing ratios, and comparisons with the primary analyzer are in independent_audit.json. Resource failures have no latency denominator. These are two-repeat exposed-panel results, not broad dominance or an asymptotic scaling theorem.

Published coordinate instances checked:445556; maximum endpoint radius:0.0049999674; deterministic interval conflicts:0; same-repeat JT exclusions after allowance:0.

No solver, benchmark, build or test was invoked by this script; archived cell files were not modified.
