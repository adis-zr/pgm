# FM38 · Reading the cost evidence

The [prospective proof](THEORY.md) derives the structural bounds, admission formulas, native event counts and bit costs. This note ties them to the completed jobs and defines the plotting columns. There is no common time conversion for an integer transform, a bag row, a floating-point addition and an MPFR endpoint.

## A complete clock

The owner charges one contiguous interval from prelaunch binding through the terminal record. The following examples use κ = 2. Rounding can affect the last decimal. The [phase ledger](analysis/PHASES.csv) retains seconds for all 28 public calls.

| Disjoint phase in ms | 8×8 CUT ALL | 8×16 CUT ALL | 8×16 CUT FOCUSED |
| --- | ---: | ---: | ---: |
| Bind files and prepare launch | 4.938 | 5.766 | 4.964 |
| Start child, import and verify | 19.104 | 18.170 | 20.747 |
| Public call through return | 219.572 | 195.176 | 170.631 |
| Copy returned record | 1.215 | 1.721 | 0.933 |
| Serialize and write | 0.912 | 1.247 | 0.710 |
| Finish provenance, exit and reap | 19.568 | 11.076 | 16.374 |
| Recheck, validate and reconcile | 12.980 | 19.189 | 13.191 |
| Hash and record terminal | 2.270 | 2.152 | 1.900 |
| Total through terminal | 280.559 | 254.497 | 229.449 |

The eight disjoint fields are `to_launch_s`, `startup_and_bind_s`, `api_call_s`, `copy_s`, `json_output_s`, `exit_and_reap_s`, `check_s` and `hash_and_receipt_s`. Their sum agrees with `owned_s` within 10^-7 seconds on every row. Each job's configuration and reservation are journaled before that interval. The terminal JSON records the earlier elapsed value used to compute the debit. The CLOSE record measures through the write of that terminal and its journal entry. The final CLOSE bookkeeping is outside its own timestamp. The debit is the ceiling of the earlier elapsed time plus one second per job, covering every measured terminal. The absolute outer cap was checked separately.

Inside the call, `api_record_s` is the library clock. Inspection reads the full source and checks graph properties, alternatives and order. Request planning builds the query descriptor and executable instructions. Attempt time includes dispatch, process supervision, file transport, worker reparse, normalization, adapter execution, publication and cleanup. Worker and adapter clocks can overlap other fields. Stream split time includes reduction. Component times are sums across components. The native total contains build lookup, lowering, kernel and enclosure. The public publication check and the external exact comparison have distinct owners. The extra diagnostic clocks must never be added to the eight disjoint phases.

For example, the κ = 2 FOCUSED 8×16 CUT worker spent about 3.46 ms parsing, 0.17 ms reading the query file and 13.23 ms in its adapter. The adapter's recorded native total was 10.39 ms, including 7.22 ms lowering, 1.06 ms in the kernel and 0.32 ms enclosing results. The caller spent 170.63 ms in the API and 229.45 ms under the full owner. Reporting only kernel time would omit most of this request.

## Work before and after the query mask

Every source factor remains bound. On 8×16 CUT, the two 5,937-byte UAI inputs are identical, and both kernels inspected 1,184 entries. The compact query payloads used 1,715 bytes for ALL and 53 bytes for FOCUSED. Both workers checked the full nonobserved inventory. The planning descriptor charges were 213,524 and 161,556 bytes respectively. Executable metadata was 98,192 and 102,648 bytes. Smaller output need not shrink all metadata.

| 8×16 CUT per strength | ALL adds | ALL multiplies | FOCUSED adds | FOCUSED multiplies |
| --- | ---: | ---: | ---: | ---: |
| Global bags and root products | 17,596 | 41,360 | 17,596 | 41,360 |
| Recovery and requested root contexts | 45,208 | 155,510 | 5,446 | 32,993 |
| Measured totals | 62,804 | 196,870 | 23,042 | 74,353 |

The contraction certificate gives the order and mask. The frozen `schedule.py` reconstructs every separator, consumer, child count, requested numerator and required context from the original graph. It assigns forward products and both scalar-root scans to global work. Demand-specific root exclusions enter recovery. Every reconstructed add and multiply total, forward, reverse, context-only and numerator count agrees with the emitted counters. Left and right breakdowns are sums over those executed bags. Their definition uses original column IDs. They are unavailable on a nonsplit graph.

For each stream component of sides m,n, let L = 2^m. Global additions are L(n+1), counting each two-state sum and the mass update. Recovery additions are L/2 per requested conditioned bit and L per requested independent bit. Global multiplications include invariant-aware tree operations and the weight prefixes. Recovery multiplies count the suffix and numerator products. The full path has a four-counter interface. Its split follows the full executed loop. Projected paths also expose dedicated recovery counters. The collation uses component sizes, requested vertices and observed omitted tree multiplies and reconciles adds and multiplies separately. The unrequested right component of κ = 2, 8×8 CUT FOCUSED contributed 4,096 configurations and 189,339 global operations, with zero recovery.

## Memory and integer work

The nominal native estimate for both 8×16 CUT scopes was 67,557,514 bytes. Measured logical native allocation peaks were 226,152 bytes for ALL and 225,492 for FOCUSED at κ = 2. Both returned to zero. These quantities differ in scope from process-tree RSS, which includes interpreter and worker memory. The owner summed descendant RSS, also checked that value plus owner RSS, and sampled at approximately 8 ms plus scan time while children ran. The checking phase had a 25 ms watchdog. Summing processes can double-count shared pages, and sampling can miss transients. These are sampled observations under the 3 GiB contract.

The exact reference uses separate integer operations. It capped column state count at 256 and the prospective operand bound at 953 bits. The largest observed partition occupied 699 bits. The reference ledger counts only the row transforms in its multiply and add fields. It separately records partition and transform bit lengths, memory and full elapsed time, which includes other products, state aggregation, rational reductions and output. The public binary64 label maxima were 33,979 for contraction and 132,734 for stream. These are rounding indices. They are neither bit lengths nor operation costs. MPFR precision and endpoint counts appear only for the separate controls.

## Ledger map

| File | Unit and interpretation |
| --- | --- |
| [OBSERVATORY.csv](analysis/OBSERVATORY.csv) | One row per grid call. Join on id, pair by case, or compare evidence at fixed shape, κ and scope. Blank fields are inapplicable or unavailable. Counts are integers, times seconds, memory bytes. |
| [QUERY_PAIRS.csv](analysis/QUERY_PAIRS.csv) | One row per fixed source and evidence. Global ops apply to each scope. Saved recovery is ALL minus FOCUSED. |
| [EVIDENCE_PAIRS.csv](analysis/EVIDENCE_PAIRS.csv) | One row per fixed source and scope. Change is CUT minus NONE. Compare raw bag rows and configurations only within route. |
| [BINDING.csv](analysis/BINDING.csv) | Input digests, independently encoded problem, parent plan, attempt fingerprint, worker problem, compact transport bytes, inventory and original result hash. |
| [PLANS.json](analysis/PLANS.json) | Actual dispatch reason, planned volumes, certificates reconstructed as schedules, component counters, phase clocks and reconciliation flags. Raw public records remain in the archive. |
| [CHECKS.json](analysis/CHECKS.json) | Exact maximum error, radius and width as rational strings, plus outcome, inventory and historical comparisons. |
| [PRESERVATION.csv](analysis/PRESERVATION.csv) | Four historical controls with prior-result and reference hashes, precision, accepted path, exact-answer identity, endpoint work and clocks. |
| [REFERENCES.csv](analysis/REFERENCES.csv) | Exact partition integers and bit lengths. Use an arbitrary-precision parser for exact_Z. Full integer numerators and rational marginals are in each reference result. |
| [OWNERSHIP.csv](analysis/OWNERSHIP.csv) | One row per owned job in serial order, full prospective caps, protected balance, elapsed through terminal, cumulative conservative debit, sampled RSS and group closure. |
| [TINY.json](analysis/TINY.json) | Eight cases in one distinct diagnostic job. Both independent mass and numerator calculations are retained. |

In the Observatory data, `projected_*` columns are forecasts. An unavailable stream price is blank. Even if a forecast matches a returned order, a row volume is distinct from a native arithmetic count. `predicted_route` is the prelaunch hypothesis. `route` identifies the single accepted execution. `adds`, `mults`, `native_ops` and executed row or configuration counts come from kernel counters. Global, recovery and component partitions are source-mapped reconciliations. `width` is induced graph width. `max_width` is the probability interval width. `max_reference_bits` is that case's Z bit length. Rational decisions precede decimal conversion for plotting.

## Budget

| Arm | Jobs | Inner / outer s | Sum of outer caps s | Measured s | Debited s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tiny cross-check | 1 | 20 / 22 | 22 | 0.086332 | 2 |
| Exact references | 12 | 120 / 122 | 1,464 | 0.679993 | 24 |
| Grid requests | 24 | 20 / 22 | 528 | 6.080671 | 48 |
| Preservation | 4 | 120 / 122 | 488 | 113.749766 | 120 |
| Total | 41 | | 2,502 | 120.596763 | 194 |

Setup took 7.847162 s in the recorded bootstrap, including historical verification, package build, installation, dependency checks and native-cache verification. From the recorded start through package readiness, all setup and dependency sourcing, including concurrent source review, occupied at most 196 s. The dependency-only acquisition time was not separately instrumented. Native compilation took zero new seconds. Fields named build_wall_s inside historical build records describe their original builds. Archive acquisition, checkout, dependency sourcing, code reading, instrumentation, freeze, pauses and analysis count toward elapsed effort in [EFFORT.json](EFFORT.json). The only numerical payloads were the 41 journaled jobs.
