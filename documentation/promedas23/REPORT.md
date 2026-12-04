# Round 23: query adaptation within Promedas

The first implementation of the single-family milestone is complete and functionally qualified. Query-directed signed evidence recovery now removes provably unnecessary work on real diagnostic models. The full milestone remains **OPEN**, and the merge recommendation remains **HOLD**: automatic selection still misses cheaper sufficient routes, individual latency regressions remain, and this panel does not demonstrate the transition to PAC approximation.

Tested implementation: `47dd20e234842ae78e175d465250c7c0e15b8706`.
Parent review: `8804cb45449608cf2cd8bd69cb60fb214cdab205`.
Actual main: `8effacbba4db06de5fc7314fec25067b2b32d274`.
Main was run with the same previously qualified CPU-receipt-only patch; its identity and exact patch hash are in both campaign freezes. No main or remote branch was changed by this round.

## What changed

The existing signed evidence method recognized independent binary roots and noisy-OR chains with positive terminal evidence, but rejected additional observed roots and calculated all root and accumulator numerators regardless of the question.

The shared planner now compiles an immutable, source-bound schedule specifying requested root numerators, necessary chain prefixes, requested accumulator numerators, and shared terminal corrections. The executor validates that schedule and follows it. Source identity, original coordinates, chain prefixes and root mappings are checked; a self-consistent hash alone does not establish correctness. Model names and benchmark identities never enter production decisions.

Observed independent roots, in either state, are conditioned by masking their prior weights without renormalizing. This retains the original evidence probability, including the probability of the root observation. Exact requests now publish the already exact numerator/normalizer ratios instead of rounded dyadic intervals. Other requests use checked outward intervals, refined when epsilon requires it.

All global normalization terms remain mandatory. Smaller questions remove recovery work; they do not license dropping evidence or disconnected zero-mass obligations. The existing PAC allocations and numerical methods are unchanged.

The relevant production changes are `planning/evidence.py`, `algorithms/block/signed_evidence.py`, and the signed-route integration in `algorithms/block/integrated.py`. The outer switchboard policy is unchanged. In particular, the signed plan is still constructed only when the block worker is reached. This is the architectural boundary left to move next.

## Qualification

The final clean-source qualification passed **4,063 tests plus 47 subtests**, all **90 historical controls**, the independent DGP10 oracle, parity against main, 62 specialist/conformance checks, wheel construction and clean wheel relocation. The specialist checks are a separate rerun, not additional unique tests in the 4,063 count.

The 48 new controls include independent exhaustive enumeration of the original factors, roots observed to zero or one, hard zeros, repeated causes, overlapping findings, partial and empty queries, impossible evidence, corrupt plans and bindings, resource/deadline refusal, and the public exact contract. These controls compare original normalizers and requested numerators without relying on the signed representation as their oracle.

An initial focused command lacked the native compiler environment and produced 12 build-related failures. That setup error is retained in `INITIAL_TEST_SETUP.json`; the restored environment passed the focused suite and both full qualifications. The final qualification corresponds to the exact tested commit above.

## Experiment and exposure

The official UAI 2022 tuning MAR archive supplied 28 `Promedus_*` models with unchanged evidence sidecars. Eight previously exposed models formed development; the remaining 20 formed a reserved transfer panel. All 28 had already been inventoried and were structurally audited before implementation. Transfer therefore means **no solver outcome found in the recovered reports**, not a claim of globally unseen inputs.

Every model received one requested coordinate, eight requested variables with both states, and the full original nonobserved inventory. Targets were selected by a fixed input-identity hash before measurement. Four development models also received exact, tighter deterministic and looser automatic requests. The default epsilon was 0.005 and delta was 10^-6. Each cell had an 8-second outer limit, a 7.5-second CLI allowance, and 3 GiB of memory.

Main, review and candidate ran twice with alternating order, reversed on repetition two. Forced block and structural routes, plus libDAI JT and BP, ran once. Numerical jobs were serial with one numerical thread. Wall time includes startup, inspection, planning, construction, checking, output and cleanup. Native compilation was completed and identified before measurement. No answer cache was used.

The candidate remained unchanged between development and transfer. All **936** cells and first outcomes are retained. Post-run auditing rehashed **5,760** recorded artifacts, verified all **172** executed signed schedules against their planned counts, and found no inconsistent overlapping answer intervals across arms or query scopes.

## Completion and preservation

| Panel | Main | Parent review | Candidate |
|---|---:|---:|---:|
| Development, including contract contrasts | 54/72 | 54/72 | **72/72** |
| Reserved transfer | 120/120 | 120/120 | **120/120** |
| Total | 174/192 | 174/192 | **192/192** |

There were **18 paired completion gains, zero completion losses, zero original-coordinate answer-set losses and zero output/contract validation faults** against either previous version. Published coordinates increased from 59,722 to 61,388 across repeated requests. These are repeated query completions, not 192 distinct models or independent observations.

The gains comprise eight exact-contract completions and ten non-exact Promedus_14 requests across the two repetitions. Observed-root recognition and exact publication both matter for the exact Promedus_14 request. All 120 transfer completions were already available on the older versions; the transfer gain is reduced work and cost, not additional coverage.

Performance preservation has not passed. The frozen slowdown rule was both >1.25x and >0.1 seconds. There were **40 slow pairs against main and seven against the parent review**. Aggregate completion gains do not waive those findings.

## What has been proved and measured

For m positive terminal findings, the exact normalizer retains all 2^m evidence subsets. For r requested roots, g requested accumulators across c chains, and total necessary prefix length L, additional recovery performs exactly:

- r * 2^m root visits;
- L * 2^(m-1) prefix visits;
- g * 2^(m-1) accumulator additions;
- c * 2^(m-1) terminal correction additions, followed by g subtractions.

Nested questions make these counts nondecreasing. A root-only question removes every accumulator prefix and correction. The proof follows from the original evidence expansion and the identity that terminal failure implies failure of every preceding accumulator. Root conditioning preserves the same identity with unnormalized weights. The repository theory note provides the details.

This is an arithmetic-work statement. Integer bit sizes, source inspection and publication still cost time. For fixed m and bounded arithmetic bit sizes and source arity, there is a linear easy regime; there is no universal runtime or regret theorem.

On Promedus_14, the singleton root question reduced recovery visits from **105,728 to 256**, retaining all 256 global evidence subsets. On Promedus_19, automatic singleton execution took **0.510/0.598 seconds**, versus **1.001/0.837 seconds** for all answers in the two repetitions. The original source and global obligations were unchanged.

| Measured query comparison | Faster pairs | Median small/all wall-time ratio |
|---|---:|---:|
| Automatic, singleton versus all | 54/56 | 0.715 |
| Automatic, eight variables versus all | 54/56 | 0.735 |
| Forced block, singleton versus all | 28/28 | 0.679 |
| Forced block, eight variables versus all | 28/28 | 0.742 |

Forced block isolates the migrated method: every model removed recovery work and every smaller request was faster with all overhead included. Automatic execution sometimes used other routes, so its entire timing difference cannot be attributed to the new signed plan. Two automatic query comparisons crossed the slowdown rule: singleton Promedus_37 in repetition two and eight-variable Promedus_38 in repetition one. Those exceptions remain in the ledger.

## Choice of computation remains incomplete

Forced block completed 96/96 requests; forced structural completed 76/96. Comparing automatic execution with the fastest successful forced route for each matching request gives a median cost ratio of **1.08** and a maximum of **3.27**. Twenty-two comparisons crossed the slowdown rule. These are observed costs over two backend choices, not an oracle over every possible algorithm or a regret bound.

Promedus_37's singleton automatic request chose structural execution: 1.237 seconds versus 0.480 seconds for forced block. Its exact request took 2.258 seconds automatically versus 0.691 seconds for forced block. Promedus_12 first launched a structural worker that returned `REPRESENTATION`, then ran block; forced block avoided that failed launch. The receipts also show additional graph-inspection cost relative to main.

The shared recovery plan is therefore useful but arrives too late to inform these outer choices. A benchmark-name preference for block would conceal this omission. The next change should make the common planner see and price complete signed and structural plans before committing to either.

## Seven new slow observations against review

| Task | Repetition | Extra wall time | Candidate/review |
|---|---:|---:|---:|
| Promedus_28, singleton | 1 | 0.134 s | 1.306 |
| Promedus_38, eight variables | 1 | 0.319 s | 1.417 |
| Promedus_31, all | 1 | 0.156 s | 1.383 |
| Promedus_28, all | 1 | 0.148 s | 1.300 |
| Promedus_27, all | 1 | 0.170 s | 1.355 |
| Promedus_31, singleton | 1 | 0.142 s | 1.496 |
| Promedus_31, eight variables | 2 | 0.107 s | 1.379 |

Six completed through structural execution and did not execute the changed signed recovery path. Promedus_38's extra entry-process CPU was 0.272 seconds, accounting for most of its 0.319-second excess; its signed computation and output phases were faster. Promedus_31-all similarly had 0.114 seconds of extra entry CPU. This localizes cost but does not explain the startup cause. Structural execution, normalization and controller-return variation remain unclosed on the other observations. Repetition does not erase a first failure. No named exception here is a performance pass.

## Comparison with libDAI

The comparator binary passed fresh qualification on 11 controls. Both libDAI algorithms computed full marginals and then projected the requested coordinates; their full cost was charged. Their numeric output is not a PGM certificate.

| Same 84 requests, first repetition | Completed | Empirically within epsilon on every requested coordinate |
|---|---:|---:|
| PGM automatic | **84/84** | **84/84, certified** |
| libDAI junction tree | 72/84 | 72/72 completed outputs |
| libDAI belief propagation | 84/84 | 22/84 |

JT's 12 failures reported memory refusal/allocation failure, on Promedus_14, 17, 18 and 19 across their three query scopes. On the 72 shared completions, PGM/JT wall time had median **7.96x**: JT is substantially faster on many easy cases, despite producing all marginals. There is no latency-dominance claim for PGM.

All BP tasks converged by its own criterion, but **62/84** had at least one requested coordinate more than 0.005 away from PGM's certified interval. Its worst absolute-error lower bound was **0.38235**. JT's largest error upper bound against the certified intervals was below 2.9e-10. These comparisons use interval-derived lower/upper error bounds, not a presumed exact floating-point reference.

## Milestone status and the next bounded step

The round establishes a real-family query-work theorem, an executable shared schedule, exact-contract repairs, external work removal, transfer without tuning, and measured route-choice gaps. The candidate produced 184 deterministic and eight exact completions; none used PAC. Looser epsilon did not trigger a cheaper approximate computation. Thus contract enforcement is demonstrated, while cost adaptation to accuracy, confidence and hidden distributional difficulty remains open.

The next implementation should lift signed representation recognition and query planning to the common planning boundary, price its full path against structural alternatives including recognition, startup, recovery and publication, and execute the selected plan without reselecting inside the worker. Keep the independent admission and publication checks. Test the forced-route gaps on the current family and explain the startup findings before any performance closeout.

For the harder same-family stage, source discovery recovered three additional official archives: 33 PE cases, 86 MPE cases and 61 MMAP cases, with overlap and 101 distinct raw model hashes. The latter two reach 2,133 variables and 27 observed coordinates. Only archive metadata was inspected; no recognizer or solver outcomes were generated. These are prospective inputs, not successes in this report. Their task/evidence conventions, semantic deduplication and suitability for marginal queries must be audited before freezing a harder panel. The original complete clinical model and reversible patient-evidence mapping have not been recovered.

The remaining acceptance obligations are: property-priced automatic choice; closed end-to-end performance findings; a same-graph coupling/difficulty test; and an actual exact-to-certified-approximation transition with a prospective confidence budget. Dense generic graphs, learning and a general regret theorem remain outside this round. Existing cross-family merge findings are unchanged.

## Evidence and source identity

The evidence archive contains both freezes, all 936 cell receipts and raw outputs, summaries and analysis, final and earlier qualification records, source/input hashes, the original MAR archive and selected inputs, libDAI qualification, and the prospective archive metadata. The repository contains the protocol, theory, report, compact result ledgers and archive hash. The delivery manifest identifies the bundle tip separately from the tested implementation; post-test source changes are documentation and analysis only.

Primary sources:

- Official measured archive: https://www.ics.uci.edu/~dechter/uaicompetition/2022/TuningBenchmarks/MAR.zip
- Promedas model description: https://staff.fnwi.uva.nl/j.m.mooij/articles/aime2007.pdf
- Historical benchmark evaluation: https://ics.uci.edu/~dechter/softwares/benchmarks/UAI08/uai08-evaluation-2008-09-15.pdf
- Additional archives, pinned source repository: https://github.com/dechterlab/uai-competitions/tree/f13ae36507f4d4a91ae7b20d44ac11765b208450
- libDAI: https://staff.fnwi.uva.nl/j.m.mooij/libDAI/
