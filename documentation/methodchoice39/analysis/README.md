# FM39 Observatory data

The tables are UTF-8 CSV with a header. JSON summaries preserve raw precision. One observation is one fresh installed public call unless explicitly labelled calibration. Empty fields mean inapplicable or unmeasured. Zero means measured or defined zero. Equipment, process order and the four target requests are fixed. Never infer general performance from the single off-target observations.

## Keys and denominators

| File | Unit and use |
| --- | --- |
| OBSERVATORY.csv | 80 grid calls. Join by id. Pair on request_id and rep across side. The target flag marks the 40 calls on the four exposed requests. rep 1 covers 48 primary calls. |
| PRIMARY.csv | All 24 primary pairs, including the four target first repetitions. The eight slower off-target observations remain included. |
| TARGET_PAIRS.csv | 20 matched pairs across five repetitions. The first four overlap PRIMARY. No extra trial replaces them. |
| TARGET_SUMMARY.csv, ORDER.csv | Within-pair differences by request and first side. Pooled order is descriptive only. The gate uses each target, never the pooled result. |
| CONTROLS.csv | Four candidate-only Promedas jobs, with reference containment, precision, paths, endpoint work and historical parity. Whole counts containment of the full historical interval. |
| CALIBRATION.csv | Eight forced diagnostic calls. Keep this arm separate. The raw design, rates and residuals are in FIT.json. |
| FORECASTS.csv | Two prices per priced call. Join candidate_id to the candidate and observed_id to the selected observation or paired baseline proxy. Errors are forecast minus observed. |
| FORECAST_ERRORS.csv | Mean, median, mean absolute and maximum absolute forecast errors by panel and observation source. |
| API_PHASES.csv, OWNED_PHASES.csv | Separate disjoint partitions of the two clocks, for 92 public or diagnostic calls. API is one term of owned. The Promedas adapter remains unsplit. |
| PAIRED_PHASES.csv, MEAN_PHASES.csv | Milliseconds saved by each component of the two clocks, flattened to a single nonoverlapping partition. The first gives all 40 pairs, the second gives target means. |
| COMPONENTS.csv | One stream component or contraction side per row. For native, forward and reverse mean physical rows. For streaming, global and recovery mean measured arithmetic. |
| BINDINGS.csv, DISPATCH.csv | Source, evidence, question, truth, output, ordered inventory, problem, plan and executed instruction identity, then every proposed dispatch slot including unattempted alternatives. |
| OWNERSHIP.csv | One row per owned job. Use through_terminal_s as the measured owned clock. Debits and prospective reservations are separate. |
| TEST_NODES.csv, TESTS.json | Full and supplemental node outcomes, baseline probe, documented exclusions and remaining gaps. Additional subtests are reported separately in the raw log. |
| SUMMARY.json | Six verdicts, coverage, construction, bounds and observed maxima. |

## Units and interpretation

A positive delta is baseline minus candidate. A positive growth percentage means the candidate took longer. Time has an _s or _ms suffix. Bytes are unscaled. CPU is waited-child CPU and separately measured owner CPU. RSS is sampled and may double count shared pages or miss peaks. The optional comparison timer is inside planning. Do not add it again. For each row, compare the sum of API components with api_s and the sum of ownership components including api_s with owned_s.

The physical route native_exact is identity contraction, reached via the structural instruction support. The public guarantee is deterministic. ops equals measured additions plus multiplications and also global_ops plus recovery_ops. A physical forward or reverse bag row, stream configuration, legacy arithmetic upper estimate and endpoint operation are different units. A quoted kernel time split is a model allocation. The combined kernel time is measured.

On an 8×8 CUT grid, FOCUSED requests both states at four upper-left sites and ALL requests both states at all 56 unobserved sites. On other shapes the same rules apply. The middle column uses alternating observed states. The worker checks the full free-coordinate inventory before emitting only the requested states.

The source of truth for every coordinate is the evidence member runs/<id>/coordinates.json, with exact rational strings. The corresponding result.json stores its point and endpoints. Round only for display.
