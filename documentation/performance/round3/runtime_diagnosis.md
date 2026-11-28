# Round 3 runtime diagnosis (read-only)

Candidate examined: `pgm-performance-round3` at `a862f8e` (clean on entry). Evidence comes from the already-completed `performance_run_2/runs/*/result.json` files. No new timing run or implementation was made for this audit. All 61 benchmark inputs are exposed regression inputs; table composition below is descriptive, not an unseen selection rule.

## Finding

The highest-value request-path optimization that is small enough to qualify independently is faster exact construction of factor values. The remaining common-contract cost is real, but most time on completed tasks is inside the adapter/algorithm. Runtime-only optimization cannot plausibly turn the current external comparison into broad dominance.

The 80 accepted complete cells consumed 496.58 seconds in adapters, versus 6.08 seconds in source parsing, 1.57 seconds in worker normalization, and 1.45 seconds in the controller's final publication phase. The 104 automatic complete cells consumed 445.79 seconds in adapters, versus 6.21, 1.84, and 1.72 seconds respectively. Adapters include algorithm import/startup. These phase totals are diagnostic, not a disjoint decomposition of supervised end-to-end time. Incomplete attempts killed before a worker result is read have no worker timing record; zero or missing timing must not be called zero work.

| Complete cells | Accepted (80) | Automatic (104) |
|---|---:|---:|
| Median API wall | 4.192 s | 2.259 s |
| Median source parse | 10.69 ms | 8.57 ms |
| Median worker normalization | 9.57 ms | 9.26 ms |
| Median controller final publication | 9.22 ms | 9.03 ms |
| Median attempt wall minus worker wall | 99.86 ms | 93.47 ms |
| Median CLI wall minus API wall | 15.90 ms | 17.56 ms |

The attempt-minus-worker gap includes interpreter startup/imports, supervisor startup, polling, serialized output handling, cleanup and receipt handling. It is not evidence that any particular one of these accounts for the full gap. The CLI-minus-API gap also includes argument-processing time before the API call.

## Source parsing

`src/pgm/model/uai.py:30-48` materializes the source bytes, decoded split-token list, and one new `Fraction(string)` per factor entry. The same exact parser is used by every worker. Its SHA-256 bindings are computed from the original model and evidence bytes, and `load_bound` at lines 73-95 independently verifies the controller binding after the worker parse. Do not remove this second source-identity boundary or reuse a model across requests without a separate ownership/snapshot design.

| Input | Entries | ASCII unsigned integer tokens | Parse r1 | Inspection r1 | API r1 |
|---|---:|---:|---:|---:|---:|
| MILDEW | 547,158 | 510,060 (93.22%) | 0.942 s | 0.629 s | 4.047 s |
| DIABETES | 461,069 | 360,333 (78.15%) | 1.014 s | 0.610 s | 15.356 s |
| BARLEY | 130,180 | 0 | 0.325 s | 0.301 s | 9.070 s |
| blockmap_10_01-0009 | 40,070 | 0 | 0.117 s | 0.140 s | 1.021 s |
| mastermind_03_08_05-0003 | 26,186 | 0 | 0.067 s | 0.121 s | 2.792 s |
| HAILFINDER | 3,741 | 587 (15.69%) | 0.0076 s | 0.0087 s | 0.305 s |

A bounded candidate is an ASCII unsigned-integer token fast path: `Fraction(int(token))` when the token is ASCII digits; `Fraction(token)` unchanged otherwise. It avoids the string rational parser on integer values, does not reuse a previous request or filesystem cache, does not introduce token-table memory, and can preserve independent `Fraction` objects per entry. It must first be profiled because the branch adds work to decimal-heavy sources. A slightly narrower literal-0/1 path has less predicate cost but more limited applicability; do not select between recipes using benchmark completion outcomes.

A request-local bounded token intern table is another possibility, since many factor tables repeat values. It has more memory-accounting and aliasing questions, and I do not recommend it for the first patch. Persistent parsed-model caching is specifically excluded as the performance claim for this round.

## Geometry and output

`src/pgm/validation/publication.py:39-109` parses each row's three exact rationals, serializes them, then reparses its lower and upper bounds for the simplex check. The worker can retain only local per-variable sums of the already-validated Fractions as it normalizes rows. Wider-than-request rows contribute [0,1] exactly as before. This removes two parses and a temporary row-group list per coordinate without removing any check. The original inventory order, normalized strings, witness rules, labels and exception behavior should remain unchanged.

The controller intentionally validates the worker result independently; preserve that. Within the controller, `accepted_row` parses three values (`publication.py:144-157`), `merge_row` reparses bounds even when no incumbent exists (160-167), `assemble` reparses bounds for a final simplex check (170-196), and `switchboard.py` reparses four values per row for maximum radius. Local parsed geometry could be retained across these calls, but doing that without mutable-cache or compatibility hazards is more intrusive than the worker-local sum optimization. A smaller immediate improvement is to return early from `merge_row` when there is no prior row, since no overlap or ranking comparison exists in that case. This preserves all checks already performed by `accepted_row` and the final assembly boundary.

The largest recorded final-publication phase was about 0.109 seconds on 9,144-coordinate blockmap; worker normalization there was about 0.115 seconds. Worker normalization and the controller final-publication phase together were about 22% of that cell's API wall. This is a credible large-inventory target, not a general explanation of the slower algorithm-heavy cells.

`src/pgm/__main__.py:36-47` deep-copies the local `InferenceResult` through `to_dict`, then prepares and JSON-encodes both normal and suppressed results. The public `to_dict` contract is a deep copy (`contracts.py:82-84`), so it should remain. An internal CLI shallow copy is potentially safe because that CLI instance has no other owner and mutates only top-level fields, but this needs an explicit test proving nested rows/diagnostics are never changed. Do not eliminate the staged late-suppression payload or move encoding after the publication timestamp to save work.

## Process startup and cleanup

`src/pgm/backends/worker.py:29` resolves all four light adapter modules before argument parsing. The heavy algorithm imports are already lazy. There may be a few milliseconds available by resolving only the selected adapter, but this requires a fresh-process import profile to justify changing the currently mockable `BACKENDS` table.

The supervisor and controller perform ownership cleanup and terminal acceptance checks, and the controller uses separate worker and supervisor processes because inherited algorithms mutate module policy ceilings. I found no justified read-only evidence for removing a process layer, weakening liveness checks, increasing polling intervals, skipping terminal cleanup, or replacing durable receipts. These are excluded from the first patch.

## Coordinated measurement plan

Run only when the parent grants the exclusive timing slot:

1. Use an exact standalone baseline parser implementation and the single candidate integer fast path in alternating fresh processes. Report medians and paired deltas for MILDEW, DIABETES, BARLEY, one large-inventory source, and one small source. Include read, decode, object construction and SHA binding in each parse measurement. Both processes read the same existing files; warm filesystem cache is shared, not a candidate advantage.
2. Before timing, compare full models, bindings, original inventories and factor `Fraction` types on every one of the 61 external inputs. Refusal/grammar cases include scalar factors, evidence, signed zero, tiny decimals, scientific notation, rational values, leading zeros, plus signs, negative nonzero values, duplicate scope variables, wrong shapes, truncated/trailing input, zero denominators, missing/changed evidence, and bound source mismatch. Retain the old `load_bound` memory gate.
3. If the parser candidate has useful paired gains and no material decimal-heavy penalty, implement only that path plus focused tests. Keep accepted policy/configuration and native mathematical kernels unchanged.
4. Profile worker normalization from already-recorded raw coordinate rows, separately from process launch, using both a fully published inventory and a partial one. Compare normalized output dictionaries and rejection kinds before looking at timings. If pursued, apply local sums and no-prior merge short-circuit as separate ablations.
5. Only after committed qualification should the full supervised external matrix judge end-to-end gains and preservation. No microbenchmark result is an inference-speed claim; no input name, family label or prior timing enters routing.

Round decision: defer the parser, normalization and startup candidates. The parent selected one substantive mechanism for this round: dense-kernel incremental addressing. Runtime audit made no code changes and ran no profiling. The candidates above remain explicit future levers, requiring their own isolated profile and qualification. The existing phase totals support prioritizing algorithm-internal work for broad dominance; bounded runtime/output savings should remain supporting gains rather than a substitute claim.
