# Reading the FM41 tables

Use [analysis](analysis/) for the Observatory extracts. Every table has CSV and JSON versions unless listed as JSON only. A blank cell, absent key or null represents a missing or inapplicable observation. Nested arrays and objects are JSON in the CSV files. Preserve partition masses, exact fractions and input hashes as strings.

## Pick the right denominator

| Table | Unit of observation |
|---|---|
| PRIMARY | The 24 ordinary fresh requests. Their 1,104 coordinates are the only fresh coverage denominator. |
| ANCHORS | Eight ordinary controls. Includes the two old focused sentinels. |
| OBSERVATIONS | Every scheduled public or diagnostic slot, including unavailable arms. |
| COMPANIONS | Every diagnostic slot, including sentinel and confirmation companions. |
| REPEATS | All confirmation slots. Its forced rows also occur in COMPANIONS. |
| REFERENCES | One separately owned job per fresh model, shared by both queries and all repetitions. |
| GRAPHS | One model, degree vector in original label order. Cross-edge density and simple graph density differ. |
| COVERAGE | Overlapping groups of PRIMARY. The series, size and scope intersection has one row per logical request. |
| FRONTIER | Each of six series/scope ladders, with observed successes beyond any earlier failure kept explicitly. |
| PAIRS | One bipartite comparison per request and repetition, with old sentinels marked as anchors. |
| CONFIRMATION | The three deterministically selected requests, including repetition 1. |
| VALIDATION | Overlapping populations of checked points, whole containment and completion counts. |
| PRESERVATION | One ordinary anchor compared with its accepted ordinary result. The earlier six also retain the FM39 comparison. |
| DISPATCH | Each planned instruction, including unattempted ones. An unavailable diagnostic stops during candidate selection. Its first candidate appears in OBSERVATIONS and its full proposal in the raw diagnostic. |
| ATTEMPTS | One actual attempt, with route, fingerprint, admission, measurement, work and worker receipt checks. |
| OWNERSHIP | One launched job including setup and independent references. |
| AUDIT, CHECKS, CLOCKS, NOT_RUN | JSON records of accounting, audit exceptions by call, disjoint clock partitions and unrun slots. |

The join key for a single slot is `id`. Use `case` for a model, `request_id` for a model and scope, and `repetition` for paired comparisons. `primary_index` is logical order. `slot` is launch order across the campaign. `position` is within a triplet or ordinary singleton. The `stage` field partitions OBSERVATIONS into anchor, anchor_companion, primary, primary_companion, confirmation_ordinary and confirmation_companion. Views overlap. Never add their counts together.

## What counts

- `complete` is the public completion bit. `engine_complete` requires an on-time complete return and a completed owner check. This is the selection criterion. `validated_complete` also requires independent verification and closure in time. Validation of individual points includes any valid published prefix, even when the full request fails.
- `published` counts returned coordinates and `validated_coordinates` counts verified points. `reference_contained` counts output intervals containing the entire reference. Exact integer references have identical lower and upper endpoints. Historical Promedas enclosures can pass the endpoint error bound and overlap test without proving whole-interval containment. A count of zero with no publication makes no accuracy statement. Per-coordinate evidence is in each run's coordinates.json.
- `api_outcome` is the return status or UNAVAILABLE. The owner's `status` reports whether the observation itself completed. A typed engine refusal can be a successfully observed job. `frontier_reason` separates unavailable schedules and admission exclusions from the outcomes of attempted work. Consult `attempt_routes`, `attempt_outcomes`, `attempt_reasons`, ATTEMPTS and the report before drawing a causal conclusion. No data here establish an optimal order or a continuous threshold.
- `intended` is automatic, stream or native_exact. The underlying instruction name support means the diagnostic requested identity contraction. `route` is the first attempted mechanism. Follow ATTEMPTS for the complete sequence. A valid intended diagnostic needs one successful attempt and counters demonstrating that specific kernel completed. Fallback-only answers cannot contribute a time or a rescue.
- `selector_entered` records an attempted two-route comparison. `selector_eligible` means it issued the admitted pair of prices. A legacy route may run without that comparison. Only ordinary rows measure the automatic decision. The diagnostic precheck fields retain preliminary remaining-price values even when admission fails.
- The fastest valid intended companion is chosen separately for each clock. `regret_api_s` and `regret_owned_s` subtract that companion from the automatic observation. `increase` fields divide the gap by the companion time. A flag requires both a strictly greater than 25% increase and a gap above 0.050 s. Confirmation needs all three flags on the same clock. Missing comparisons stay unknown. A rescue requires a direct validated companion and an engine noncompletion on the matched ordinary call.

## Costs and clocks

The `planned_` fields refer to the inspected order or stream schedule. Width is the maximum separator size in that order. A binary bag of width d has 2^(d+1) states. `native_over_work` and `stream_over_work` are sufficient vetoes even before paying setup or reserves. Estimates below the full-window ceiling do not guarantee admission. `native_over_memory` tests a forecast. `peak_tree_rss_bytes` and `peak_including_owner_bytes` are samples, with the latter including the external observer.

`forward_rows` and `reverse_rows` count bucket visits. `configurations` counts stream conditioning assignments. `global_ops` and `recovery_ops` count kernel additions and multiplications and sum to `ops`. Prefix counters are explicitly separate. The mechanism note derives the formulas. Mapped input counts, Promedas endpoint operations, reference work and scheduling units use different scopes.

All elapsed fields ending in `_s` use seconds. CLOCKS.json identifies the additive partitions. The authoritative `owned_s` runs from before binding through the durable terminal entry at CLOSE. The raw terminal's earlier elapsed value enters the conservative debit. The public `api_s` is inside the owned total. When the diagnostic guard raises UNAVAILABLE this clock measures the time to reject the slot. It cannot count as a successful route. Worker, CPU, attempt and optional planning times overlap their enclosing clocks. When the API returns no internal timings, no phase split is imputed. The combined startup, supervision and cleanup residual includes unreported worker time if a worker is interrupted.
