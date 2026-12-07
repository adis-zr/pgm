# FM36-R explicit-query transport repair

The transport repair is ready for Field Marshal review. The 171 targeted tests and both installed public-API boundary checks passed. All four matched controls retained identical answers, guarantees, query descriptors and numerical work. The frozen qualification ran all ten requested primary cases and all twelve comparisons, with all 26 owned jobs closed. Production was changed only for query transport; nothing was pushed or merged.

Of the ten primary cases, 2/10 completed and 2/10 passed independent point-accuracy validation, publishing 51,200 coordinates. Later numerical/workspace/time limits remain actual results. The original B32 reference gap and finite-precision proof gap remain OPEN.

All 14 candidate calls (four controls plus ten primary requests) recorded a matching worker query fingerprint. Every launched candidate attempt had the expected owned-file byte and coordinate counts. No candidate E2BIG failure occurred.

## Identity and scope

- Branch: `repair/fm36-r-explicit-query-transport`.
- FM35 production base: `4d2425d9392c93a936160cfe3da90c8ee5cc2543`.
- Original FM36 delivery: `608aa8bb5fc274fcc45a8d815f918476ca647566`.
- Prospective repair and qualification commit: `bdbf8b83958647e0aca374af59add28f7fe58190`.
- Frozen production tree: `ac9bd5e526760ff6dee27adab9d32270c7134aec`.
- Freeze SHA256: `662664e57d4008540335c3755730124d46cde7dabba7d1d63cdac2901600f2ca`.
- The final delivery commit and bundle identity are in `PGM_FM36R_IDENTITY.json` and the external manifest. The final commit adds reporting only; its production tree equals this freeze.

The entire original FM36 archive is retained byte for byte. All 653 original archive members were rehashed against the original manifest. No original outcome is replaced. The combined coverage table below is explicitly a view joining accepted original rows with the ten new repair rows; it is not a claim that all 32 requests were rerun.

## Production change

Explicit coordinate arrays now cross the public-controller/worker boundary through an owned compact-JSON file in the existing request temporary directory. Legacy inline `--queries` remains supported. Omitted, empty, ordered subset and explicit ALL requests retain their meanings, with original coordinate domains, duplicate rejection and source/query/plan binding enforced in the worker.

Serialization polls the existing deadline; launch admission is checked again afterwards. File admission refuses symlinks, nonregular files, oversized payloads, changes during reading, invalid JSON, invalid coordinates and binding mismatches. Reads are bounded by the admitted file size plus one byte. Partial writes remove their own file; complete files use existing accounted request cleanup. The RSS-headroom estimate reserves 4096 bytes plus 128 times serialized size; this is an admission estimate, not an allocator proof. Existing sampled process-tree memory enforcement remains the physical guard.

Changed production files are `src/pgm/runtime/attempts.py`, new `src/pgm/runtime/query_transport.py`, and `src/pgm/backends/worker.py`. Algorithms, planning, policies and contracts retain their FM35 tree/blob identities. No numerical method, selection rule, arithmetic precision, certificate threshold or request allowance changed.

## Targeted and installed checks

The targeted suite passed **171 tests** in 4.89 seconds. Coverage includes old argument-boundary sizes, inline/file equivalence, implicit/explicit/empty/order semantics, malformed and deeply nested payloads, duplicate/domain errors, source/query binding, incompatible transports, read/write deadlines, mutation while reading, FIFO/symlink refusal, memory admission, no-launch refusal and real-public-API cleanup. Existing query, execution-plan, runtime ownership/deadline and public-contract tests are included. This is the targeted suite, not a claim to have rerun the entire repository suite.

The installed candidate contains 182 Python files verified against source; the separately installed pinned predecessor contains 172 verified files. Research and benchmark imports are unavailable from the public probes. Independent unary factors published all 14,000 exact coordinates for a 123,781-byte query array and all 16,000 for a 141,781-byte array, crossing the original 131,072-byte per-argument boundary. All unary answers were exactly 1/4 or 3/4, with terminal ownership closure. These setup checks cost 2.969 and 3.458 owned seconds and are separate from primary results.

## Preservation controls

| Control | Original seconds | Repair seconds | Answers and numerical ledger |
| --- | --- | --- | --- |
| A032-FOCUSED | 1.300 | 1.265 | IDENTICAL |
| C032-FOCUSED | 1.695 | 1.755 | IDENTICAL |
| A064-ALL | 5.926 | 5.996 | IDENTICAL |
| C064-ALL | 33.038 | 33.725 | IDENTICAL |

These are single frozen runs; elapsed-time differences are observations, not a statistical overhead claim. All four complete answer arrays, guarantees, source binding, query descriptors, method sequences, precision and exact arithmetic/visit ledgers matched the original records.

## Ten primary results

| Request | Result | Published | Independent accuracy | Owned seconds | Limiting mechanism |
| --- | --- | --- | --- | --- | --- |
| A096-ALL | COMPLETE | 18,432/18,432 | VALIDATED | 18.265 | NONE |
| B096-ALL | DEADLINE | 0/18,432 | NO_PUBLICATION | 120.140 | EXECUTION_DEADLINE |
| D096-ALL | DEADLINE | 0/18,432 | NO_PUBLICATION | 120.191 | EXECUTION_DEADLINE |
| A128-ALL | COMPLETE | 32,768/32,768 | VALIDATED | 42.731 | NONE |
| B128-ALL | DEADLINE | 0/32,768 | NO_PUBLICATION | 120.386 | THREE_WORKSPACE_AFTER_RARE_WIDTH |
| B128-FOCUSED | BACKEND_EXIT | 0/8 | NO_PUBLICATION | 119.981 | THREE_WORKSPACE_AFTER_RARE_WIDTH |
| C128-FOCUSED | BACKEND_REFUSED | 0/8 | NO_PUBLICATION | 50.957 | THREE_WORKSPACE_AFTER_RARE_WIDTH |
| C128-ALL | BACKEND_REFUSED | 0/16,384 | NO_PUBLICATION | 58.525 | THREE_WORKSPACE_AFTER_RARE_WIDTH |
| D128-ALL | DEADLINE | 0/32,768 | NO_PUBLICATION | 120.343 | THREE_WORKSPACE_AFTER_RARE_WIDTH |
| D128-FOCUSED | DEADLINE | 0/8 | NO_PUBLICATION | 119.997 | THREE_WORKSPACE_AFTER_RARE_WIDTH |

Every published coordinate was checked against the full unchanged independent reference interval with epsilon 1/200. Candidate interval geometry, coordinate set, guarantee, positive mass and source binding were checked separately. `REFERENCE_UNRESOLVED` never becomes a validated answer by overlap alone. Complete source/reference interval containment is recorded separately in `CHECKS.json`; point validation is not a replacement for the open numerical proof.

| Request | Planned precision bits | Three-cause workspace bytes | Admission | Known endpoint subtotal |
| --- | --- | --- | --- | --- |
| A096-ALL | 290 | 1411621696 | ADMITTED | 26251886 |
| B096-ALL | 290 | 1411621696 | ADMITTED | UNKNOWN |
| D096-ALL | 290 | 1411621696 | ADMITTED | UNKNOWN |
| A128-ALL | 292 | 2970362176 | MEMORY | 61872270 |
| B128-ALL | 292 | 2970362176 | MEMORY | 61872270 |
| B128-FOCUSED | 292 | 2797389376 | MEMORY | 36511962 |
| C128-FOCUSED | 290 | 2321598016 | MEMORY | 25246014 |
| C128-ALL | 290 | 2408063296 | MEMORY | 40007192 |
| D128-ALL | 292 | 2970362176 | MEMORY | 61872270 |
| D128-FOCUSED | 292 | 2797389376 | MEMORY | 36511962 |

Known endpoint subtotals are Promedas directed MPFR endpoints from actual returned ledgers. Other backends retain their own units; killed or missing work remains unknown and is never treated as zero. Forecast/quote bounds are never substituted for measured work. Raw attempt outcomes, projected workspace, operation forecasts, actual counts and timing/resource breakdowns are retained in `analysis/ROWS.json`, `ATTEMPTS.json` and each raw result.

## Twelve comparisons

Candidate rows below reuse the four frozen ALL requests; the other twelve rows are the requested comparison calls. The predecessor remains the unmodified pinned e6b865b build. libDAI uses the original qualified plain binary and unchanged JTREE/BP configurations. Its floating-point output is empirical accuracy evidence and carries no outward certificate.

| Model ALL | Arm | Outcome | Accuracy | Published | Owned seconds | Max point-error bound |
| --- | --- | --- | --- | --- | --- | --- |
| A064 | candidate | COMPLETE | VALIDATED | 8,192/8,192 | 5.996 | 8.1554069e-05 |
| A064 | base | BACKEND_REFUSED | NO_PUBLICATION | 0/8,192 | 58.458 | — |
| A064 | JTREE | EXECUTION_DEADLINE | NO_PUBLICATION | 0/8,192 | 119.990 | — |
| A064 | BP | COMPLETE | VALIDATED | 8,192/8,192 | 2.919 | 1.6633593e-05 |
| C064 | candidate | COMPLETE | VALIDATED | 4,096/4,096 | 33.725 | 8.6185339e-05 |
| C064 | base | BACKEND_REFUSED | NO_PUBLICATION | 0/4,096 | 22.273 | — |
| C064 | JTREE | MEMORY_REFUSED | NO_PUBLICATION | 0/4,096 | 54.729 | — |
| C064 | BP | COMPLETE | VALIDATED | 4,096/4,096 | 0.715 | 1.5213347e-05 |
| A128 | candidate | COMPLETE | VALIDATED | 32,768/32,768 | 42.731 | 7.9993126e-05 |
| A128 | base | QUERY_TRANSPORT_E2BIG | NO_PUBLICATION | 0/32,768 | 1.699 | — |
| A128 | JTREE | EXECUTION_DEADLINE | NO_PUBLICATION | 0/32,768 | 120.024 | — |
| A128 | BP | COMPLETE | VALIDATED | 32,768/32,768 | 47.678 | 1.4240571e-05 |
| C128 | candidate | THREE_WORKSPACE_AFTER_RARE_WIDTH | NO_PUBLICATION | 0/16,384 | 58.525 | — |
| C128 | base | QUERY_TRANSPORT_E2BIG | NO_PUBLICATION | 0/16,384 | 1.030 | — |
| C128 | JTREE | EXECUTION_DEADLINE | NO_PUBLICATION | 0/16,384 | 120.030 | — |
| C128 | BP | COMPLETE | VALIDATED | 16,384/16,384 | 6.077 | 1.4226127e-05 |

Refusals and censored runs are retained. A fast refusal is not a matched-success speedup. The predecessor was not modified to remove its own transport limitation. The full configurations, query files, stdout/stderr, raw answers and process-tree receipts are preserved.

![Comparison outcomes and owned time](analysis/COMPARISON_TIMES.png)

## Accounting and original evidence

All 26 jobs reserved 122 seconds before launch under the 5,400-second cumulative owned cap. Actual charged owned time was **1489.880118086 seconds**. Each public request retained its 120-second internal budget, 3,072 MiB public memory, 2,048 MiB portfolio workspace, epsilon 1/200, delta 0, deterministic mode and seed 1701. The outer cap remained 122 seconds, 3 GiB sampled every 20 ms. Setup, prospective saving and post-run analysis are separately recorded; no new reference inference was performed.

One early next-controller invocation while B96 was active was blocked by the existing-folder guard before creating another inference launch. The active request was not replayed. This administrative event is retained in `ADMIN_GUARD.json`. All 26 actual launches have terminal closure receipts; no abandoned or automatically rerun primary request is hidden.

The original FM36 record remains 16 complete / 14 independently validated requests, with its original interruption and transport failures intact. The labelled combined view is 18/32 complete and 16/32 independently validated, with 76,880 published points. Per-profile coverage is below; B32 remains unresolved.

| Profile | Combined complete | Combined validated |
| --- | --- | --- |
| A | 8/8 | 8/8 |
| B | 5/8 | 3/8 |
| C | 5/8 | 5/8 |
| D | 0/8 | 0/8 |

Combined A coverage is 8/8 independently validated. The original validated split-driver C96 focused result is retained. Together they satisfy the original empirical core target; this is bounded coverage, not milestone acceptance or a growing completion theorem. `QUERY_SAVINGS.json` gives the A96/A128 focused-versus-ALL numerical counts; their times come from different campaigns and transport versions and are not presented as a matched timing intervention.

## Explicitly open and review decision

1. **B32 independent reference gap: OPEN.** The original two completed B32 requests and their 2,056 coordinates remain REFERENCE_UNRESOLVED. This repair did not rerun or improve their references.
2. **Numerical-proof gap: OPEN.** The recurrent cancellation exponent induction and loop-level majorant obligation remain unclosed. Empirical point validation does not prove the advertised finite-precision theorem.
3. **Remaining numerical completion limits: retained.** Transport closure does not remove the three-cause workspace veto at 128, certificate-width limitations or runtime exhaustion.

The requested review is acceptance of this bounded transport repair and its frozen evidence. G2/G3 and production integration require Field Marshal decisions with the preceding gaps explicit. No push, merge or successor task was performed.

## Review files and reproduction

`PGM_FM36R_MANIFEST.json` gives the final archive and every member identity. The complete archive includes the final incremental git bundle, code patch, frozen inputs/tasks/predictions/environment, candidate/predecessor wheels, qualified comparator, unchanged references, all raw outcomes and ownership journals, targeted test logs/XML, installation checks, analysis scripts and tables, and the untouched original FM36 archive.

Apply `pgm-fm36r.bundle` in a repository containing the required FM35 base, check out the delivery branch/HEAD, and verify its source tree against the identity record. The archive's original nested evidence has root `FM36`; extract it under `fm36r/original` for standalone analysis, or keep the original workspace `fm36` alongside `fm36r`. Run `python research/promedas36r/analyze.py /path/to/fm36r` and `python research/promedas36r/report.py /path/to/fm36r` for derived reporting. Frozen paths are historical provenance; do not edit the original freeze to make a new inference campaign portable. Any rerun requires a separately recorded relocated environment and new receipts.
