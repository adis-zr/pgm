# Query-aware performance experiment: PASS

The repeated, prospectively frozen experiment supports the held query-aware implementation over published main on this exposed benchmark panel. All 2,748 cells ran once, hard validity passes, all eight aggregate noninferiority tests pass, and the strict-subset query completion benefit passes. No inference implementation, switchboard rule, rate, tolerance or production memory contract changed in this round. The round-8 allocation optimization is excluded.

| Measurement | Published main | Query-aware candidate |
|---|---:|---:|
| Strict-subset query completions | 274/400 (68.5%) | 306/400 (76.5%) |
| All query completions | 330/480 | 362/480 |
| All-marginal completions | 416/488 | 416/488 |
| Full-suite tasks complete in every repeat | 52/61 | 52/61 |
| Former-holdout completions, descriptive | 56/80 | 56/80 |

The strict-subset completion difference is +8 percentage points, with a frozen one-sided lower bound of +2.0547 points. The gain comes from four contracts on one exposed model, DBN_16: `single8`, `single8_deterministic`, `single8_loose` and `small8`, each 0/8 to 8/8. These 32 candidate answers are deterministic. Candidate outer wall time is 5.005–5.640 seconds under the 8-second contract. Main supplies no completed answer there, so its refusal time is not a speedup denominator.

Two individual query completion losses and partial-output losses remain in the evidence. All-marginal paired losses are 143 repeated coordinate instances and 18 complete-variable instances; gains are 178 and 20. Aggregate noninferiority is different from literal preservation on every timed request. The A/A comparison of identical main binaries also changes partial output, but does not establish that every candidate loss is noise. ObjectDetection_24's local execution concern is not claimed repaired.

There is no broad speed-dominance claim. On mutually completed cases, the candidate/libDAI-JT descriptive median of per-contract median paired wall ratios is 2.476 for 31 all-marginal tasks and 1.381 for 29 query contracts. libDAI BP returns point estimates without the engine's error certificates. Failed comparators remain censored nonanswers. The full comparison, including every partial loss, is in the raw report and independent review.

## What this result changes

The new experiment gives a defensible performance basis for reviewing the query-aware change for integration. The earlier frozen HOLD decisions are preserved; they are not rewritten. The user still decides publication. No merge, remote push, branch deletion or worktree cleanup has been performed.

This packet does not contain a new Mac production qualifier or a fix for round 8's accumulated pytest-process RSS issue. It evaluates the previously Mac-qualified round-7 source, without the round-8 workspace implementation or its production-sized tests. The analyzer's generic `mac_qualification_unresolved` field keeps platform qualification separate from the performance decision; it does not record a new Mac failure in this experiment. The accompanying Claude instructions request isolated packet replay and the 133 new harness controls, not another full benchmark or the old round-8 qualifier.

## Source identities

- Published-main comparator: `b26959890dcf75c1fa72f822d31482655d4dad39`.
- Held query-aware candidate: `00e3c24e82e0f2aded73a0cdc6550bf9435c6067`.
- Diagnostic parent, production-identical to candidate: `8d236b49e2ee3c957fd5fdbc4bbdac612b3340b5`.
- Frozen experiment source/harness: `62edbc7efd613e87ba41ebbb71d51be6b01e697f`.
- Delivery commit and bundle identity: see `IDENTITY.json` in the packet. Post-freeze delivery changes are documentation only.

## Reading and reproduction

1. `REPORT.md` is the unchanged frozen report. `SUMMARY.json` is a compact extraction of its JSON analysis with descriptive comparator aggregation.
2. `PROTOCOL.md`, `STATISTICS.md` and the plan specify the design, margins, bounds and risk allocation before scoring.
3. `independent_analysis_review.md`, `FINAL_AUDIT.md` and `STATISTICAL_REVIEW.md` examine the result and its limitations.
4. `DISCLOSURES.md` retains setup/development failures, accounting limitations and the unchanged historical holds.
5. `evidence/run/` contains every raw cell, launch, terminal receipt, immutable job inventory, source/native identities and the four frozen reports. No cell is selected away.
6. `source.bundle`, `VERIFY_PACKET.py` and `CLAUDE_CODE_PROMPT.md` provide isolated restoration and exact analysis replay. Replay uses archived measurements, does not execute archived Linux native binaries, and is not a new Mac benchmark.

All inputs are exposed. Confidence statements concern the fixed panel under the declared paired-execution independence and stable-regime assumptions. They do not establish generalization to new models or equate PAC failure probability with timeout probability. The joint statistical family error allocation is at most 0.05 under those assumptions. Completion/coverage noninferiority margins are 2 percentage points; normalized time-utility margin is 5 points.

Scored compute is 10,037.327894 seconds; frozen pre-scoring compute is 21.128453 seconds. The packet ledger records the packaging cutoff. The external delivery closure records final packaging and restoration charges without mutating the sealed archive. Both remain under the declared 24,000-second total ceiling. An additional 20 seconds is explicitly an estimate for lightweight unrecorded development, not fabricated exact receipts.
