# pgm — certified discrete inference

A Python inference library with native execution kernels and one automatic entrypoint for original-variable singleton marginals. State the question, resource budget and required guarantees; the switchboard chooses among structural execution, block contraction, checked quotients, and spectrally admitted conditional-response sampling. There is no public scheduling-policy selector. The established block engine remains an internal method, while historical policies remain available through private benchmark interfaces for reproduction.

The objective is broad end-to-end advantages over libDAI as problems scale, with a fixed general policy. That is an empirical objective, not an achieved universal performance claim. The external benchmark reports wins, losses and refusals separately.

**Joint-field checkpoint (0.3.10), approved for main with open items.** The automatic response backend can now use checked row-geometry mixing and conditional innovations on positive four-state pairwise inputs. The [current acceptance record](documentation/certified_fields/checkpoint/ACCEPTANCE.md) contains the closeout reports, complete evidence index, exact source identities, roadmap and unresolved `1aie` guarantee-preservation finding. Raw archives are stored separately with hashes and retrieval links. Historical failed scores remain recorded. Useful dense scaling and native Mac compatibility remain open. Run `python -m pgm.build` with Clang first. This route uses fresh OS bits even with a fixed request seed. The [method and qualification note](documentation/certified_fields/INTEGRATION.md) describes resource admission, confidence, portability and replay. Earlier checkpoints below are historical.

**Research checkpoint (FM34-Q).** The qualified Promedas research delivery is accepted for publication on `main`: FM33 completes all 80 frozen questions with all 76 earlier completions preserved, FM34 passes the exposed mechanism controls, and FM34 plus its targeted supplement provide 4,464 distinct required test passes and 47 subtests, with zero failures and ten documented optional exclusions. See the [qualification closeout](documentation/promedas34/QUALIFICATION_CLOSEOUT.md) for exact source identities, evidence and limits. The public `pgm.infer` runtime remains the accepted Round27 source; integrating these research methods, establishing a growing successful-completion regime and demonstrating fresh larger-model reach remain open.

**Accepted public-runtime baseline (`baseline-promedas-r27`).** The scoped Promedas easy-case preservation milestone is **CLOSED** and the round-27 implementation is the accepted engineering baseline on `main`; see the [closeout decision](documentation/promedas27/CLOSEOUT_DECISION.md) and the [round-27 report](documentation/promedas27/REPORT.md). The recorded Linux qualification at the baseline commit passed 4,135 tests plus 47 subtests and all 90 historical controls with identical parity and a clean installed-wheel relocation. The frozen 936-call Promedas comparison retains 192/192 candidate completions and 61,388 certified coordinates with no completion or answer-set losses against the previous main or review, at an aggregate wall time about 0.16% above review. Four forced-route timing findings, the Promedus_25 all-marginal slowdown against main and review, and the causally unexplained round-26 Promedus_36 inspection event are retained as open observations, not fixed defects. This is a subsequent acceptance decision under the stated criterion, not a pass under the original per-pair timing rule, and not a new benchmark result. The broader objective, smoothsort-style adaptation within Promedas, remains open; the accepted FM34-Q research checkpoint above advances its frozen-panel coverage and qualification. The checkpoint paragraphs below are historical: their “current report”, “open” and “main on hold” conclusions describe earlier decisions and are superseded by the closeout decision.

**Frozen work baselines (rounds 28–29).** The [Round28 work ledger and curves](documentation/promedas28/REPORT.md) now have a [counted libDAI external baseline](documentation/promedas29/REPORT.md) on the same 279 original queries and 88 controlled questions. All 734 external solver/query pairs have complete work ledgers and identical counted/plain answers, iteration counts and refusals. Python VM instructions and C++ LLVM IR instructions remain distinct units; plots show absolute counts separately, precision-labelled arithmetic, and normalized growth within each engine. The supported inference runtime is unchanged. Next is improving these frozen curves through general, bounded computation choices; broader smoothsort adaptation remains open.

**Historical Promedas checkpoint (round 23).** The [round-23 report](documentation/promedas23/REPORT.md) demonstrated shared query-directed signed recovery on 28 real diagnostic models. Candidate completions were 192/192 versus 174/192 for main and the parent review, with no answer-set losses; full qualification passed 4,063 tests plus 47 subtests and all 90 historical controls. The smaller-question work theorem and forced-route measurements are recorded. Seven slow pairs against review, incomplete automatic cost choice, and the untested exact-to-PAC transition kept the milestone open and main on hold at that checkpoint; the [round-22 merge findings](documentation/merge-closeout22/REPORT.md) were part of that hold. The later checkpoints are recorded in the [round-24](documentation/promedas24/REPORT.md), [round-25](documentation/promedas25/REPORT.md), [round-26](documentation/promedas26/REPORT.md) and [round-27](documentation/promedas27/REPORT.md) reports; the hold ended with the closeout decision above.

**Historical resource-planning checkpoint (flow19).** The [flow19 report](documentation/resource-plan19/REPORT.md) repairs recovery-continuation memory admission and pays actual structural setup before its numerical allowance. The two original CSP targets complete 4/4 versus 3/4 on the baseline; the 484-cell external replay records 196/242 versus 194/242 completions, with two paired gains and no completion losses. Functional qualification passes after a policy-metadata recheck. The forced-stall 257/258 result, four partial-coordinate declines and individual latency regressions remain explicit; dense throughput is deferred. This was a review checkpoint, not an overall performance pass or a merge-to-main decision.

**Original Mac consolidation experiment.** On the 61 exposed external tasks, the accepted policy and its pinned reference both complete 45 tasks; the experimental policy and its pinned reference both complete 54. The repaired-runtime supplement retains those sets. All 29 historical accepted successes and all 47 historical experimental successes are preserved. The experimental arm includes all 25 libDAI junction-tree completions and 29 additional tasks; on the 25 shared completions its median wall-time ratio to JT is 1.34, with individual speedups up to 28.17x. Broad latency dominance remains future work. See [the consolidation acceptance record](documentation/consolidation/ACCEPTANCE.md) for the independent review, incident disposition, known overhead and exact evidence identities.

**Published query-aware baseline.** The later [round-9 experiment](documentation/performance/query_performance9/REPORT.md) passed its frozen aggregate noninferiority criteria over 2,748 cells and supported a strict-subset query completion benefit of eight percentage points. Full-suite completions remained 52/61; partial-coordinate losses and gains both occurred. It established no time-utility benefit or broad libDAI speed dominance. The [round-7 HOLD](documentation/query-adaptive-round7/REPORT.md) and other historical decisions remain unchanged in their original records.

**Shared query framework.** Every public attempt now receives one source-and-contract-bound query problem, independently reconstructed by its worker. Every candidate carries separate structural facts, checks and cost forecasts. The [architecture note](documentation/query-framework10/ARCHITECTURE.md) explains the mandatory boundaries and each method's actual query-dependent work. This refactor retains the existing algorithms and scheduling policy; it makes no new performance claim.

**Query/property repair candidate (0.3.7).** The [repair report](documentation/query-properties13/REPORT.md) records return and construction fixes, bounded memory ownership, omitted redundant certificate inversions, and first-plan forecast scheduling. Qualification passes, but the complete external comparison still has coverage losses and the recommendation is **HOLD for performance preservation**. Both repair campaigns, the separate dense test bed, and libDAI accuracy/cost comparisons are retained. Exact support and rank refer to the supplied model; no sampled population property or new prior semantics is assumed.

## Python API

```python
from pgm import infer

result = infer("model.uai", budget=20, memory_mib=3072,
               epsilon="1/200", delta="1/1000000")
if result.complete:
    print(result.guarantee, result.probability(variable=0, state=1))
else:
    print(result.outcome, result.to_dict()["published"])
```

Evidence is read from the adjacent `model.uai.evid` file; a missing file means no evidence. By default the request covers every state of every original nonobserved variable. `queries=[(variable, state), ...]` restricts the inventory.

`mode="auto"` permits all three guarantee classes. `mode="deterministic"` forbids PAC publication; `mode="exact"` publishes only exact represented values. `delta=0` also selects deterministic mode.

All public requests use the automatic switchboard (`joint-field-1`). `mode` controls the required guarantee, not the choice of algorithm; the library must refuse or return a partial result rather than weaken it. `infer`, `InferenceRequest` and the CLI do not accept a policy argument. Results retain `policy`, `policy_version`, `policy_record` and `risk_allocations` as audit information, alongside the actual producing backend and attempt records.

Existing callers should remove `policy=...` or `--policy ...`; these removed arguments are rejected rather than silently ignored. Baseline reproduction uses the private policy interfaces or the original pinned checkout, not the public API.

The same API is available from the command line:

```bash
python -m pgm --input model.uai --output result.json \
  --budget 20 --memory-mib 3072 --epsilon 1/200 --delta 1/1000000
python -m pgm --capabilities
```

Results contain the original coordinate inventory, exact rational endpoint/point strings, guarantees, input hashes, attempt outcomes, resource measurements and the selection reasons. `EXACT` means a point; `DETERMINISTIC` a checked enclosure with an epsilon-safe point; `PAC` an enclosure that spends the request's delta allowance.

Automatic selection uses model structure, the requested variables, resource forecasts and the guarantee contract. Query-aware paths avoid unnecessary reverse contexts, recovery columns and response observers while retaining the required global normalization and certificates. After an eligible zero-publication block numerical-range refusal or typed local construction cutoff, a bounded conditional-envelope fallback can certify local marginal bounds without a global normalizer; it uses exact rational odds bounds, one-neighbor box propagation and an independent positive-mass witness. See [the conditional-bound recipe](documentation/conditional-bounds/THEORY.md) and [the repaired construction boundaries](documentation/query-properties13/CONSTRUCTION.md). Selection remains a bounded heuristic: a chosen method is not guaranteed to be the fastest, and a refusal does not prove that the problem is intrinsically hard. See [the query-adaptivity implementation](documentation/performance/round5/THEORY_AND_IMPLEMENTATION.md).

Results additionally record the complete proposed dispatch order and whether each candidate was attempted. `phase_timings` separates inspection, policy planning, supervised attempts and publication preparation; attempts carry worker parse, adapter and normalization timings. These timers are nested diagnostics, not additive replacements for the end-to-end wall time. Admission, output and cleanup remain charged to the same request deadline.

## Installation and native builds

Use Python 3.12 or newer:

```bash
python3.12 -m venv .venv
.venv/bin/pip install -e .
```

The numerical dependencies are NumPy, gmpy2, SciPy and psutil. Linux and macOS require native builds appropriate to the host; the historical tracked binaries are not portable between architectures. The certified C++ and heat-bath kernels require Clang's original strict floating-point flags. Set `CC` and `CXX` to compatible Clang executables and run `python -m pgm.build` before timed use. Native binaries and generated build records go to `PGM_NATIVE_CACHE` or the per-user cache, never into source directories. Build identities and source hashes are recorded by the builders. The optional H4 fixed-cohort producer/checker additionally requires GMP/MPFR development libraries; build it with `python -m pgm.build --h4`. Build/setup time is reported separately in benchmarks; construction and recognition inside an inference call are charged.

## Packaged specialist methods

Every supported method is centrally accessible without importing research modules:

```python
from pgm import method

cbi = method("cbi")
model = cbi.load_model("block-model.json")
result = cbi.solve(model)
checked = cbi.verify(model, result)
print(cbi.metadata["representation"])
```

`method("cqr")` exposes finite expectation/ratio queries, including joint, parity,
conditional and normalizer tasks. `method("sf")` exposes supplied sparse two-block
laws. `method("h4")` exposes the fixed H4 arithmetic cohort. These APIs preserve
those representations and their own checkers; they do not reinterpret arbitrary
UAI input or silently assign singleton guarantee labels. All ship in the wheel.
The UAI switchboard and method handles share one registry.

## Repository structure

| Location | Role |
|---|---|
| `src/pgm/api.py`, `contracts.py`, `__main__.py` | Supported API, request/result types, CLI |
| `src/pgm/policies/` | Automatic scheduling and retained historical reference policies; not public request options |
| `src/pgm/switchboard.py`, `planning/`, `runtime/`, `validation/` | Controller, bounded inspection, supervised attempts, common publication |
| `src/pgm/model/uai.py` | The one input boundary (exact reader, binding, original inventory) |
| `src/pgm/backends/` | Explicit process-isolated adapters (structural, block, quotient, response) and the worker |
| `src/pgm/algorithms/` | All canonical implementations: structural, block, quotient, response, CQR, CBI, SF and H4, including native sources |
| `src/pgm/specialists/`, `registry.py` | Installed specialist APIs and the shared lazy method registry (`pgm.method`) |
| `research/campaigns/` | Experiment generators, runners, analyzers, controls and packagers; never library dependencies |
| `research/archive/` | Byte-preserved historical implementations, old native binaries and retired layout tools; reproduced at their pinned commits |
| `research/comparators/` | Retained historical comparator integrations |
| `tests/` | Portable exact-oracle, resource, publication, API, boundary and parity tests |
| `benchmarks/external/` | External suite, exposure history, libDAI harness, and historical policy-arm replay |
| `documentation/` | Architecture, reviews, consolidation step 1 (manifest, path map, capability matrix, blocked controls, qualification) |

All supported implementations live under `src/pgm`; the old `code/` tree and its import bridges have been removed. `research/` contains the actual experiments and historical material, not merely an inventory. Specialist methods retain their declared representations and native result/checker contracts. The four general UAI backends remain the automatically schedulable set. See [the current layout](documentation/architecture/LAYOUT.md) and [the complete migration map](documentation/migration/complete-layout/MIGRATION.json).

## Testing and performance evidence

```bash
python -m pytest tests/
```

Synthetic inputs are correctness and adversarial tests only. They never enter the external performance numerator. The performance benchmark uses the entire recovered external suite against libDAI JT and BP. All 61 current tasks are exposed regression inputs; the original manifests preserve earlier cohort roles. Any new unseen-evaluation claim requires a separately selected and frozen external cohort. Run the commands in [the benchmark instructions](benchmarks/external/README.md) after committing source and preparing the comparator/native builds.

The latest DGP10 review retains its conditional-response accuracy mechanism, corrects its diagnostic units and comparator interpretation, and repairs resource/publication boundaries. See `documentation/reviews/`. DGP10's synthetic performance results are not evidence of superiority over libDAI. Historical campaign receipts remain in the separately preserved research records; none is silently reclassified as a result of this public switchboard.
