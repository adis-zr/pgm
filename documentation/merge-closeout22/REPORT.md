# Round 22 — continuation, checked prefixes, and actual-main qualification

**Functional qualification: PASS. Actual-main completion and coordinate preservation:
PASS. Performance closeout: PASS WITH NAMED EXCEPTIONS.**

The implementation is a qualified review candidate under the acceptance rule
written before implementation. Main is unchanged. This is not a claim that
latency is universally preserved, that the planner chooses the cheapest method,
or that principled adaptation is complete.

Tested implementation: `1dc6d7747a477d827804a3a73d3f560957b6a8b9`. Published review prerequisite:
`5eae49a057b9b362c3aff9100d47359fa6d52b98`. Actual main:
`8effacbba4db06de5fc7314fec25067b2b32d274`. The delivered bundle adds only this
closeout documentation after the tested implementation; its separate identity
file gives the final tip and verifies that difference.

## Four gates and two riders

| Gate | Result | Evidence and limits |
|---|---|---|
| Failed upgrades preserve continuation | PASS | Real second-build numeric, deadline and memory injections retain at least the unchallenged incumbent's coordinates; the same certificate object and confidence slot resume. Both live tables are charged before construction. |
| Deterministic continuation after partial answers | PASS, separate repair | Fallback adds missing coordinates with zero confidence spend and preserves the first checked row. Both final 1aie runs restore exactly the historical 544-coordinate set. The focused controls return 622/623 of 623 coordinates and also retain those 544. |
| Killed-worker checked prefixes | PASS | 22 phase-entry stall controls: 3 before publication correctly have no checkpoint; all 19 after a checked prefix recover the exact known row after an actual supervised kill. Ten tampering controls and an interrupted next-slot write are refused or preserve the prior committed slot. |
| Performance accounting | PASS WITH EXCEPTIONS | One frozen quarter-window exploration account, native moment-update repair, fixed-work causal measurements, and every final slow pair classified below. Historical startup and DBN timing causes remain explicitly unresolved. |
| Actual-main qualification | PASS | 242 paired requests on one host, alternating/reversed order, zero completion losses, zero lost coordinate sets, zero contract/oracle/cleanup faults. |
| Optimized Python | PASS | Package startup explicitly refuses `-O` and `-OO`; inference cannot silently run after assertion removal. Ordinary Python remains required. |
| Evidence in source | DONE | Round-20 and round-21 reports and archive identities are committed under `documentation/round-evidence`; current compact evidence is committed beside this report. |

The killed-phase controls test the real transport and cleanup boundary with an
independently known exact unary answer. They do not claim that natural models
exercise all numerical phases. Separate controls inject failures into the real
block table builder. The short ObjectDetection_56 query produces no checked
prefix in the focused current run, so there is nothing to recover there; the
implementation cannot recover an answer that has not yet been checked.

## What changed

An upgrade is now a transaction owned by the shared table planner. The executor
suspends the incumbent generator with its table, sampler, certificate and state
until a challenger supplies a usable checked pilot or exact completion. Typed
local numeric, deadline or allocation failure aborts the challenger and resumes
the same incumbent. A failed challenger retains its already allocated confidence
slot; no slot is refunded, retried or borrowed. Its samples never enter the old
certificate. Cost forecasts remain outside the numerical certificate.

The deterministic conditional route can run after partial publication, including
inside the worker after a typed local refusal. It spends no additional PAC risk.
Original-coordinate rows are checked, globally witnessed, and merged with
first-publication precedence. A follow-up regression exposed a second defect:
ordinary final assembly could drop rows that incremental propagation had already
checkpointed. Final assembly now consumes that same accumulated mapping; it
cannot replace its first intervals or labels with later ones.

Workers journal a phase before entering it. A checkpoint contains normalized,
globally witnessed original-coordinate rows, not an optimistic progress estimate.
Two payload slots and a digest-bound acknowledgement preserve the prior committed
prefix if the next write is interrupted. The acknowledgement is timed after its
payload becomes ready. Parent recovery checks source, query, contract, nonce,
process incarnations, deadline, digest and row geometry. Cleanup and final return
must still fit the original request. An explicit certificate defect is never
hidden by recovering an older prefix.

The exploration account is frozen after the first usable pilot at **one quarter
of the remaining compute window**. Future planning, challenger construction,
preparation, pilots/checks and discarded incumbent sampling are charged once.
It does not reset on another rung. The first table/pilot establishes the usable
incumbent and is outside this later-exploration account. The deadline is
cooperative: the relevant bound is the account plus the final guarded operation's
overshoot, conditional on that operation's polling bound. The final campaign's
largest recorded overshoot is 0.000000 s. An earlier,
interrupted diagnostic campaign retains a **0.339362 s** BN_15 overshoot; that
challenger failed and the incumbent resumed to complete all 202 coordinates.
There is no unconditional wall-time bound or hindsight-regret theorem here.

The per-sample repair keeps the existing native fused moment update after
coordinate retirement, then commits only live histories. Previously retirement
selected full-width NumPy temporaries, causing substantial allocation/page-fault
work. No native formula, cap, sampler law, model-specific rule or confidence
guarantee was weakened. Bitwise history and numerical parity checks pass.

## Regression qualification

The final ordinary-Python suite passes **4,015 tests plus 47 subtests**. All
**90 historical controls (D1–D90)** pass, with none blocked. D98 is tested in the
separate DGP10 checks; it is not counted inside those 90. DGP10 checks pass 12/12;
the independent small-model oracle passes nine models, seven nonvacuously.
The 62 specialist conformance tests pass and are already included in the full
pytest total. Numerical parity is IDENTICAL. Clean wheel build and relocation
pass. Qualified wheel SHA-256:
`d9dfe97cca6216b1e4749a3800643b9eed44e7e71b71d36546e4ea1724a109b7`.

The first full qualification had two failures: an obsolete expectation that
partial publication prevents fallback, and an initial MemoryError swallowed by
an overly broad challenger-recovery handler. Both were repaired and the complete
qualification was repeated on the final source. The final-assembly prefix test
also has a retained before-fix failure (one returned row despite four checked
rows), followed by passing repaired controls. First failures remain in evidence.

## Actual main, paired on the same host

The frozen external panel contains 121 previously exposed tasks, two matched
PGM repetitions, and fresh libDAI JT/BP runs on the first repetition: **726 cells**.
PGM arm order alternates and reverses on repetition two. Contracts, budgets,
input hashes and seeds are bound by the freeze. All numerical jobs are serial,
with one numerical thread and a 3 GiB outer per-cell memory limit. The dedicated
dense throughput panel is deferred; small dense correctness tests remain.

Main carries only an independently recorded CPU-receipt patch, with unchanged
policy, arithmetic and allowances. Pristine/instrumented main parity is identical.
That observational commit is separate and excluded from the source bundle.

| Measure | Actual main | Round 22 |
|---|---:|---:|
| Complete requests | 194/242 | 212/242 |
| Published coordinates, summed across requests | 152,169 | 156,697 |
| Total measured wall seconds | 996.71 | 878.12 |

There are **18 completion gains, zero completion losses, and zero
coordinate-set losses**, including partial requests. Contract, oracle, cleanup
and stage-audit faults are zero. The independent stage audit checks
54 candidate attempts, 241 table
stages, 225 sampled stages and 4 incumbent
resumptions. Across the 194 pairs complete in both
arms, the median candidate/main wall ratio is
0.979; summed wall time is
578.32 →
470.75 s. These aggregate observations
do not erase individual slower pairs.

This comparison measures all changes since actual main, not only round 22.
Both final 1aie runs return 544 coordinates versus actual main's 114; their
coordinate sets also exactly match the historical 544-coordinate baseline at
the same seeds and source binding. That historical set check is not a paired
historical timing comparison.
The separate 11-task, two-repetition comparison against the published review
checkpoint is **18/22 complete in both arms**, with no coordinate losses and
6,640 → 7,831 published coordinates. Its only slow pairs by the frozen threshold
are the two 1aie runs, which spend more time returning 622/623 coordinates
instead of stopping at 27. It is a focused control panel, not a full 121-task
preservation claim against round 21.

## Every negative timing observation remains visible

A slow pair exceeds **both 1.25× baseline wall time and +0.1 s**. The final
campaign contains **51** such pairs. `ROUND22_CAUSAL_CLOSEOUT.json`
contains one named entry per pair, original raw paths/hashes, phase/CPU receipts,
route choices, measured allowances and remaining uncertainty. There are zero
unclassified pairs. A named exception is disclosure under the frozen rule,
not evidence that a regression has disappeared.

| Group | Pairs | Disposition |
|---|---:|---|
| Additional checked answers | 6 | More work within the original request window; answer-set gains are explicit. |
| Optional order refinement and residual boundary costs | 38 | Search allowance ≤0.5 s cooperatively; unexplained residuals remain named exceptions. |
| Native route preemption: CSP_11 / Promedus_12 / Promedus_37 | 6 | Cross-method exceptions: an affordable route is not necessarily the fastest sufficient route. |
| or_chain_186 planning/scout/boundary costs | 1 | Measured phase deltas; no tight total overhead bound claimed. |
| Additional startup exceptions | 0 | CPU-entry cost recorded without inventing its root cause. |

For CSP_11, the candidate's native attempt refuses on numerical range before
block completion. For Promedus_12/37, the refined order admits identity-native
completion ahead of main's cheaper signed-evidence route. Those route costs are
real regressions. Changing their cross-method ranking remains deferred under the
agreed scope; their exceptions never excuse answer loss.

The original twelve slow pairs are also individually dispositioned. BN_15's
successful ladder has real exploration and certification cost; the new account
bounds admitted exploration without claiming the final table is optimal.
ObjectDetection_30/39/43 have a causally isolated repair: matched fixed-work runs
reduce post-retirement certificate CPU to a median **20.7%** of the old path and
whole streaming CPU to **49.3%**, with the same first-state hash, table and risk.
The old path had 194,645–232,666 minor page faults in 120 retired updates; the
new matched path has zero. This is a component result, not a universal speedup.

CSP_13 has the same isolated component: post-retirement CPU is **51.5%** and
whole fixed-stream CPU **87.3%** of the old implementation. Historical additional
draws, exploration and structural work remain separate, so a named historical
exception retains the incomplete attribution. ASIA/WATER/HAILFINDER's old startup
jumps remain unresolved; current alternating controls do not retrospectively
prove their cause.

The DBN finding is split. The historical **64.13 ms** reduction in available
compute comprises **45.49 ms inspection + 7.32 ms query compilation + 6.72 ms
planning + 4.60 ms other charged work**. Historical controller CPU was not
recorded, so the reason those phases took longer remains a named timing
exception. Current crossover DBN inspection is 44.30–46.08 ms and all eight
crossover runs complete; this does not explain the old event. Removing the hard
method-admission cliff is separate, deferred cross-method work.

## Forced arms and hidden difficulty

The 94-run mechanism panel has 14/14 chooser completions and zero oracle or
contract faults. Eight forced low-table runs do not meet the timed completion
criterion. The same 14-node complete graph and question, with only coupling
strength changed, selects table cap 1,024 in the weak case and
1,024 → 4,096 → 16,384 in the strong case. This demonstrates response to measured
difficulty; it is an exposed control, not an unseen-model scaling result.

Decision counts are 14 cost-decided,
20 vetoed, 13 priced
experiments, and 14 default-order entries.
The cost-decided entries here are certificate-stop decisions, not proofs of
cheapest-arm selection. Against the best timed sufficient forced arm, chooser
ratios span 1.073–
4.210 with matched
risk, and 1.005–
4.415 with full
forced-arm risk. These measurements include planning and encoding but exclude
process startup, which the public campaign measures separately.

The separate 34-run fs-07 loose panel completes every arm. Chooser times are
0.331/0.223 s, versus best matched-risk arm ratios 1.990/1.476 and best full-risk
arm ratios 1.760/1.500. The chooser is not optimal in hindsight. The account,
refusal/continuation rules and fixed confidence split are qualified mechanisms;
the general smoothsort or regret claim remains open.

## Comparison with libDAI

| First repetition | PGM | libDAI JT | libDAI BP |
|---|---:|---:|---:|
| Returned complete requests | 106/121 | 59/121 | 121/121 |

PGM completion means the requested certified contract was satisfied. JT/BP
completion counts timely returned points under the comparator contract; BP
convergence does not supply PGM’s error/confidence certificate.

| Comparator | Deterministic coordinates compared | Proved within requested ε | Proved outside ε | Ambiguous | Median PGM/comparator time on common returned completions |
|---|---:|---:|---:|---:|---:|
| JT | 25,823 | 25,823 | 0 | 0 | 1.858 |
| BP | 73,316 | 56,140 | 17,092 | 84 | 21.716 |

The comparison uses exact rational distance from each serialized libDAI binary64
point to a timely deterministic/exact PGM interval. PAC rows are excluded.
An error lower bound above the requested epsilon proves disagreement with that
qualified enclosure; a small midpoint distance is never used as proof.
This is conditional on PGM enclosure validity, not an independent exact oracle
for every external model. Timing comparisons have different output guarantees.

## Review and next work

Under the written rule, this round is eligible for merge review with the named
performance exceptions. It is not an unqualified preservation release. Main has
not been changed; the supplied Claude instructions update only the existing
review branch with an ordinary non-force push.

The next architectural optimization is comparing complete affordable routes,
including their construction, startup, recovery, fallback and publication costs.
The new native-route exceptions and the DBN admission cliff are concrete inputs
to that later work. A general regret theorem, dense inference research, learning
and broad unseen-model scaling remain open and are not asserted by this round.

The source bundle is incremental from the published review tip. It was imported
into a separate baseline-only object store and checked for exact tip, ancestry,
tree identity and strict Git integrity. `BUNDLE_IDENTITY.json` records its SHA-256.
The evidence archive includes all raw final cells, qualification and regression
logs, diagnostic campaigns, independent analyses and first failures. Its manifest
verifies every member. The interrupted 43/44-cell diagnostic remains INCOMPLETE;
the complete final campaigns were run after the environment restarted. See
`REPRODUCTION.md` for exact commands, prerequisites and measurement boundaries.

## Final slow-pair ledger

| Task / repetition | Main s | Candidate s | Coordinates main → candidate | Named disposition |
|---|---:|---:|---:|---|
| Pedigree_13 / 1 | 0.408 | 0.518 | 696 → 696 | E_ORDER |
| mastermind_05_08_03-0002--small8 / 1 | 1.165 | 1.522 | 10 → 10 | E_ORDER |
| mastermind_05_08_03-0002 / 1 | 1.281 | 1.856 | 3178 → 3178 | E_ORDER |
| blockmap_10_01-0009--small8 / 1 | 0.946 | 1.372 | 10 → 10 | E_ORDER |
| CSP_11 / 1 | 8.533 | 11.394 | 202 → 202 | E_NATIVE |
| blockmap_10_01-0009--single8_deterministic / 1 | 0.884 | 1.366 | 2 → 2 | E_ORDER |
| mastermind_03_08_05-0003 / 1 | 1.306 | 1.812 | 7294 → 7294 | E_ORDER |
| Pedigree_13--single8_deterministic / 1 | 0.331 | 0.453 | 2 → 2 | E_ORDER |
| mastermind_05_08_03-0002--all8 / 1 | 1.244 | 1.819 | 3178 → 3178 | E_ORDER |
| blockmap_10_01-0009--single8_loose / 1 | 0.917 | 1.249 | 2 → 2 | E_ORDER |
| Pedigree_11 / 1 | 0.389 | 0.583 | 696 → 696 | E_ORDER |
| 1jer / 1 | 9.509 | 16.611 | 298 → 809 | P_PROGRESS |
| 1npl / 1 | 10.327 | 19.291 | 297 → 932 | P_PROGRESS |
| mastermind_03_08_04-0003 / 1 | 0.949 | 1.405 | 4504 → 4504 | E_ORDER |
| blockmap_10_01-0009 / 1 | 1.569 | 2.055 | 9144 → 9144 | E_ORDER |
| Promedus_37 / 1 | 0.748 | 2.193 | 2070 → 2070 | E_NATIVE |
| mastermind_05_08_03-0002--single8_deterministic / 1 | 1.043 | 1.428 | 2 → 2 | E_ORDER |
| Promedus_12 / 1 | 0.399 | 2.149 | 1062 → 1062 | E_NATIVE |
| mastermind_05_08_03-0002--single8_loose / 1 | 1.067 | 1.460 | 2 → 2 | E_ORDER |
| blockmap_10_01-0009--single8 / 1 | 0.966 | 1.297 | 2 → 2 | E_ORDER |
| 1aie / 1 | 6.217 | 19.287 | 114 → 544 | P_PROGRESS |
| BN_31 / 1 | 0.801 | 1.083 | 2072 → 2072 | E_ORDER |
| Pedigree_13--single2 / 1 | 0.286 | 0.444 | 2 → 2 | E_ORDER |
| mastermind_05_08_03-0002--small8 / 2 | 1.115 | 1.552 | 10 → 10 | E_ORDER |
| Pedigree_13--single8 / 2 | 0.296 | 0.444 | 2 → 2 | E_ORDER |
| mastermind_05_08_03-0002 / 2 | 1.274 | 1.892 | 3178 → 3178 | E_ORDER |
| or_chain_186.fg / 2 | 1.343 | 1.881 | 2138 → 2138 | E_CHAIN |
| blockmap_10_01-0009--small8 / 2 | 0.919 | 1.291 | 10 → 10 | E_ORDER |
| CSP_11 / 2 | 8.655 | 11.153 | 202 → 202 | E_NATIVE |
| blockmap_10_01-0009--single8_deterministic / 2 | 0.897 | 1.259 | 2 → 2 | E_ORDER |
| mastermind_03_08_05-0003 / 2 | 1.247 | 1.763 | 7294 → 7294 | E_ORDER |
| mastermind_05_08_03-0002--single8 / 2 | 1.077 | 1.437 | 2 → 2 | E_ORDER |
| mastermind_05_08_03-0002--all8 / 2 | 1.431 | 2.065 | 3178 → 3178 | E_ORDER |
| Pedigree_12 / 2 | 0.405 | 0.567 | 696 → 696 | E_ORDER |
| Pedigree_13--single8_loose / 2 | 0.321 | 0.450 | 2 → 2 | E_ORDER |
| blockmap_10_01-0009--single8_loose / 2 | 0.982 | 1.303 | 2 → 2 | E_ORDER |
| Pedigree_11 / 2 | 0.381 | 0.575 | 696 → 696 | E_ORDER |
| 1jer / 2 | 9.527 | 15.782 | 298 → 809 | P_PROGRESS |
| 1npl / 2 | 10.048 | 19.155 | 313 → 853 | P_PROGRESS |
| mastermind_03_08_04-0003 / 2 | 0.924 | 1.433 | 4504 → 4504 | E_ORDER |
| blockmap_10_01-0009 / 2 | 1.491 | 1.989 | 9144 → 9144 | E_ORDER |
| Promedus_37 / 2 | 0.751 | 1.946 | 2070 → 2070 | E_NATIVE |
| blockmap_10_01-0009--all8 / 2 | 1.422 | 2.027 | 9144 → 9144 | E_ORDER |
| mastermind_05_08_03-0002--single8_deterministic / 2 | 1.089 | 1.461 | 2 → 2 | E_ORDER |
| Promedus_12 / 2 | 0.488 | 2.123 | 1062 → 1062 | E_NATIVE |
| mastermind_05_08_03-0002--single8_loose / 2 | 1.168 | 1.731 | 2 → 2 | E_ORDER |
| Pedigree_13--all8 / 2 | 0.421 | 0.668 | 696 → 696 | E_ORDER |
| blockmap_10_01-0009--single8 / 2 | 0.962 | 1.406 | 2 → 2 | E_ORDER |
| 1aie / 2 | 6.252 | 19.339 | 114 → 544 | P_PROGRESS |
| BN_31 / 2 | 0.676 | 1.125 | 2072 → 2072 | E_ORDER |
| Pedigree_13--single2 / 2 | 0.298 | 0.441 | 2 → 2 | E_ORDER |
