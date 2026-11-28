# BN_13: a fragile completion boundary and loss of certified partial results

**The dense-indexing patch did not change the observed BN_13 inference stream. The investigation demonstrates a general result-return problem, alongside insufficient throughput on the current host. It does not clear the original historical-preservation gate.**

The investigation ran 28 new requests under separate declarations. The original 732 cells and their HOLD verdict remain untouched. No production source was modified and nothing was pushed.

## What the measurements establish

| Diagnostic | Requests | Result |
|---|---:|---|
| Original 20-second contract, no observer | 16 | Baseline and candidate, both policies, both seeds, two repeats: all return DEADLINE with zero coordinates |
| Original contract, certificate observer | 4 | All return zero; the last natural checks already retain 162–166 internal coordinates |
| Longer diagnostic contract, same observer | 4 | All complete 232/232 in 21.14–23.47 seconds |
| Original contract, observer plus fixed 0.25-second engine reserve | 4 | All return valid PARTIAL answers: 166, 166, 166 and 160 coordinates |

The original contract is 20 seconds outside the CLI, 19.5 seconds inside, 3 GiB, epsilon 1/200 and request-level delta 1/1,000,000. Automatic continues to allocate half the delta to block PAC. The longer diagnostic uses 30/29.5 seconds and makes no 20-second completion claim. Every cell ran serially in a fresh process; no inference cell was rerun.

### The optimization is not the cause identified here

BN_13 uses the block PAC route: 40 blocks, 44 separator variables, 72 eliminated variables, 16 mini-bucket splits, dense responses and 1,024-draw batches. Its sampler is Python/NumPy. The changed dense structural C++ kernel is not its observed sampling path.

The block engine, block adapter and attempt controller are byte-identical across historical f14d407, published a862f8e and scored candidate 23a1136. Python's executable hash and recorded dependency versions match the archived experiment. The historical layout migration changed worker registry wiring, not the block mathematics.

More decisively, all 12 pairwise comparisons among the eight observed runs have bitwise-identical certificate states at every shared draw checkpoint. The offline checker reconstructed 564 saved states, invoked the unchanged certificate inversion, and found zero mismatches or integrity faults. The reserve probes also match their corresponding observed streams at equal draw counts and retain identical construction metadata after timing fields are removed.

This establishes equivalence in the measured contexts. It is not a proof about every workload.

### Completion is near the available time

The longer runs complete at 1,211,392–1,236,992 draws. At saved checkpoints, both seeds cross the all-coordinate eligibility boundary between 1,196,032 and 1,212,416 draws in runs that reach both checkpoints. This is a 16,384-draw bracket, not a proof of a unique monotone threshold; one run completes between checkpoints.

Observed current stream rates are 60,538–68,124 draws/second. Archived successful rates were 72,875–75,674 in round 2 and 73,182–75,089 in round 3. Current preparation phases total approximately 1.83–2.20 seconds. These measurements explain why the current 20-second requests can be short of the roughly 1.2-million-draw completion boundary.

Instrumentation consumes time and moves the integrated import earlier within the same absolute worker allowance. Recorded observer work is approximately 0.094–0.123 seconds per observed request, excluding the per-batch wrapper branch. Instrumented timing is not a new benchmark denominator. Worker CPU/wall ratios are 0.9968–0.9988; large off-CPU waiting is not demonstrated. We did not identify a specific hardware, frequency, memory-system or scheduling cause for the throughput difference.

Natural certificate checks occur every 0.5 wall seconds. Identical streams can therefore finish at different draw counts: the first check recognizing completion falls at a different batch. Successful draw-count differences alone are not evidence of changed probability laws or arithmetic.

### There is a real anytime-result failure mechanism

The block engine samples until the same deadline at which its caller terminates the worker. The engine's final certificate evaluation, result construction, normalization, output commit and controller acceptance occur afterward. A worker that has not completed early can therefore lose all externally visible progress when terminated.

The observed 20-second workers had already retained 162–166 coordinates at their last natural checks, with a positive-mass witness. Nevertheless, their public results contained zero. This is stronger evidence than merely observing a timeout.

The once-frozen counterfactual subtracts 0.25 seconds from the engine budget while preserving the public request, worker deadline, controller deadline, risk allocation and all publication checks. It returns 160–166 valid partial coordinates in all four cells. All output, interval-geometry, resource, cleanup and deadline checks pass. These are 658 valid partial coordinate instances across four requests, not new full completions.

The intervention also advances the half-budget construction cutoff by 0.125 seconds. That confound was declared in advance; unchanged construction metadata and same-draw state hashes were required and passed. Automatic then attempts quotient in its remaining allowance and reaches DEADLINE, while retaining the block rows. A top-level `quotient` backend label must not be mistaken for a quotient inference gain.

The 0.25-second reserve is a causal probe chosen once. It was not tuned, is not a proven universal reserve, and is not a qualified production fix.

## What remains unknown

The four original failed workers did not retain comparable checkpoints. We cannot reconstruct their exact draw counts, internal partial coverage or throughput. This round establishes a present throughput limit and a reproducible general return-boundary failure; it does not identify every transient cause of the original historical misses.

The original HOLD remains the result of the frozen experiment. Matching or surpassing a historical completion count on other tasks cannot replace preserving BN_13. No new 20-second completion was obtained here.

## Engineering consequence

Do not tune BN_13's seed, tolerance, risk allocation or routing. The next repair should make the anytime-return contract explicit: stop backend computation before its result-return deadline, retain a checked partial answer, and leave enough charged time for normalization, output, cleanup and terminal acceptance. The parent hard deadline remains authoritative. A late or incompletely validated checkpoint must never be rescued as a valid answer.

The production reserve needs a defensible general admission rule or bounded publication work, not this diagnostic's unexplained constant. Test cutoffs during sampling, certificate inversion, row assembly, serialization and cleanup, including already-certified partial rows, empty/fixed inventories and positive-mass-witness requirements. Then rerun preservation and the complete external libDAI suite on committed code. Recovering partial delivery and improving sampling throughput are separate outcomes; full BN_13 completion still needs sufficient compute throughput.

## Identities, qualification and limits

- Published baseline: a862f8e25ce214f5dbbe66b457e15a349c9004c1.
- Scored optimization: 23a1136bb9cdeca205e7444e58a4aedbb66f6a65.
- Unobserved diagnostic declaration: cdb1938; observed harness repair: 78c4a8c; reserve declaration: ecebe68. All preceded their affected inference cells.
- The observer calls every original update and natural inversion exactly once. Synthetic tests verify bitwise state/interval parity and no extra inversions. Final diagnostic qualification passes five tests.
- A startup-hook qualification initially activated the observer in the supervisor as well as its worker. Python suppressed the resulting child hook error despite exit 0. The error log is retained; the hook was corrected, independently qualified against the actual worker PID, and frozen before the first observed inference. No inference cell was superseded.
- The delivery copy of the reserve analyzer resolves input paths against a relocated checkout and rechecks their original hashes. The originally executed analyzer and its results remain in the raw packet. This is a path-only portability change, not a changed result criterion.
- All model inputs remain exposed. This is a single-model diagnosis, not a new broad benchmark, unseen evaluation or performance claim.
- Every inference run and executed diagnostic test/analysis has a supervisor receipt. Read-only inspection, lightweight independent review, editing, ordinary Git operations and packaging are not total-labor accounting; see CHARGES.json for measured scope.

The complete runs, checkpoints, receipts, freezes, failed hook evidence, analyzers and source comparisons accompany this report. Production defaults and remote main are unchanged.

Final accounting: **583.009 supervised seconds of the declared 1,200-second ceiling**, including all 28 inference requests and the relocated analysis replay. The replay denied reads from the original workspace, reproduced both substantive analyses, matched checkpoint curves byte-for-byte and left all 1,106 evidence files unchanged.
