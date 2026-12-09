# FM40 | Observatory data guide

Use the files in analysis/. The PDF and the three figures in figures/ use those same records. No dashboard changed.

## Start with the question

| Question | File and grain |
|---|---|
| What did automatic inference answer? | PRIMARY.csv has 38 requests. Select arm = primary for 32 fresh observations or anchor for the six controls. |
| Which calls are additional? | DIAGNOSTICS.csv has 32 forced observations and four ordinary repeat observations. |
| What actually ran? | OBSERVATIONS.csv and OBSERVATIONS.json have the same 74 calls. ATTEMPTS.csv records 74 consumed instructions. DISPATCH.csv includes unexecuted and skipped alternatives. |
| Where did timing disagree? | PAIRS.csv and PAIRS.json hold 16 triplets. Restrict to repetition 1 for the 12 primary comparisons. SENTINELS.csv holds medians by density and arm, with paired differences on the automatic row. |
| Are comparisons valid? | CHECKS.json lists failing call IDs for each check. Empty lists mean no failing applicable check. Read the per-call booleans to distinguish applicability. |
| Which structural regimes were tested? | GRAPHS.csv has 16 raw graph summaries. COVERAGE.csv gives overlapping strata. FRONTIER.csv has 12 ordered size ladders. |
| Where is the independent truth? | REFERENCES.csv lists 16 exact jobs. Preserve Z as text or parse arbitrary-precision integers. Full numerators and proofs of binding live under runs/REF-* in the archive. PRESERVATION.csv compares the six prior results. |
| Did costs and closure reconcile? | OWNERSHIP.csv has 97 slots. AUDIT.json records totals, exceptions and unrun IDs. CLOCKS.json identifies disjoint partitions. |

## Keys and missing values

Use id for the unique observation and request_id for a common problem. Join comparisons on request_id and repetition. Each companion ID is explicit in PAIRS. The column intended denotes the requested arm. A force value of support in raw receipts means identity contraction. The consumed route is native_exact for that implementation and stream for the other. Neither spelling implies a point guarantee of EXACT. Every returned guarantee here is DETERMINISTIC.

A B or O prefix identifies a bipartite or odd-cycle graph. The number after it gives m, half the variable count. P1 and P3 are quarters of possible cross edges. The overall simple-graph density is a separate column. The graph has n = 2m original labels. k gives κ. FOCUSED means the two states of four original variables. Query order and SHA-256 appear in the inventory. Graph degree vectors are in original label order.

Null or blank denotes an inapplicable or unavailable field. Never convert an unavailable forecast or an unexecuted method to zero time or zero work. All 90 fixed slots ran. There were no unavailable, refused, partial, unvalidated fresh or timed-out slots. On historical controls validated_complete uses the accepted worst-case interval point and radius test. For the stricter question inspect independent_containment and whole_containment_unknown_coordinates. The original status stays intact.

## Interpretation

- completed calls use complete. validated_complete adds the reference, API, owned and closure checks. direct_success also requires one attempt and the intended method for a forced arm. Forecast-only competitors never satisfy that test.
- Route eligibility for this screen uses selector_eligible, selector_reason, instructions, stream_native_admissible, comparison and the actual dispatch. The odd controls' absent stream quotes are expected. choice is the planner's selected key, which is deliberately forced in diagnostic rows. ordinary_price_winner records the lower quote. Only an ordinary row establishes actual selection.
- Width is the induced width of a consumed contraction. planned_width describes the candidate order even when the method did not run. FRONTIER widths are candidate widths. peak_bag counts binary states. forward_rows, reverse_rows, numerator_rows and context_only_rows count bucket rows. configurations counts streaming assignments. adds and mults describe native kernel operations, grouped into global_ops and recovery_ops. Promedas endpoints are separate. max_width is interval width and max_label is a rounding index.
- Seconds use the suffix _s. Use owned_s in these tables or CLOSE.through_terminal_s in the journal. The earlier raw terminal owned_s excludes its own persistence. Summing the eight owned fields in CLOCKS gives owned_s. The API fields partition only api_s. Retain construction as a subclock of plan_s. Worker and CPU observations are separate. Controller and supervision residuals include uninstrumented work. Do not add total forecasts to measured time.
- In PAIRS, A is the ordinary call. regret is A minus the minimum successful companion for each clock, so it may be negative. increase is that ratio minus one. flag requires increase > 0.25 and regret > 0.050 s. selected_method_gap compares the forced counterpart of A's chosen route to the better forced time. stream_minus_contraction is a direct companion comparison. Errors use the automatic API forecast minus the matching companion API time. OBSERVATIONS instead compares each call's own selected quote to that call's API time. Medians of differences generally differ from differences of medians.
- The coordinates.json for each observed call records ten ordered fields, with an explicit columns array. The rational radius is max(point − lo, hi − point). The error bound is the larger distance to either independent endpoint. Exact references repeat the same rational value twice. Preserve exact strings when auditing.
