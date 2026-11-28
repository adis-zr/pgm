# One engine, different questions: query and contract adaptivity

**Result: the frozen round passes its same-host frozen integration gates and demonstrates useful query-aware computation.** The full external suite preserves the repaired baseline. On ten exposed models under six query/contract profiles, automatic completes 43 of 60 contracts instead of 41, with seven material timing gains and no confirmed cost flags against its own baseline. This is evidence for the smoothsort objective at the request level. It is not broad speed dominance over libDAI or a solution to dense inference.

The measured implementation is `168abcdcb2d531b587969660dff190d6bf967088`, compared with `67bca390807efc115a9ad89aa649526503685ef4`. The delivery bundle is cumulative from published prerequisite `a862f8e25ce214f5dbbe66b457e15a349c9004c1`, so it also includes the prior switchboard repair. Its final delivery commit is in `DELIVERY_IDENTITY.json`; subsequent source/test/harness/packaging changes are forbidden. The public default remains `accepted`; `automatic` is opt-in, version `structural-portfolio-6`.

## What the algorithm now does

A request specifies the model, evidence, requested original marginal coordinates, epsilon, delta, time, and memory. The engine never silently weakens these terms. The new computation is selective at whole-variable granularity: asking for one state still computes the selected variable's full state row internally.

1. **Structural elimination:** retain all forward messages and global normalization, then compute reverse contexts only along ancestors of requested variables. The semantic plan hash binds the mask. Unrequested rows are absent internally, never treated as zero probability.
2. **Block residual sampling:** retain the model, proposal, denominator, and positive-mass witness. Prepare only required recovery columns and allocate the existing simultaneous confidence sequence prospectively over those responses. Exact aliases share the same random event; they are not counted as independent samples.
3. **Query-response heat-bath:** attach selected observers while retaining the full model's chain, gap, dimension, burn-in, and declared checkpoints. This path is qualified by controls, but this external panel supplies no response completion and therefore no demonstrated external observer-performance gain.
4. **Planning:** expose full forward volume and selected reverse volume. The query scheduling proxy is `ceil((F + R_Q)/2)` in the existing full-marginal units; full memory admission remains unchanged. This is a planning heuristic, not a runtime or probability bound. Rates and thresholds were not fitted to these outcomes.

For structural recovery, each bucket's outgoing message is consumed by a later bucket. The requested bucket's reverse context needs its ancestors, while every required sibling contribution is already in the unchanged forward pass. Taking the union of these ancestor paths therefore preserves the requested numerators and global denominator. In sampling, the smaller response family and its risk allocation are fixed before observations. The existing publication, normalization, epsilon-safe-point, cleanup, and deadline checks remain in force.

Some legacy forest/stream/source-DAG, quotient, and block signed-evidence/layered/ancestral paths still perform full all-marginal work. This round does not claim universal query pruning, arbitrary joint queries, worst-case tractability, or continuous/monotone behavior across independent timed runs.

## Frozen measurements

The all-marginal panel is 61 external models × six arms × two repeats: **732 cells**, at 20 seconds end to end, with a 19.5-second public allowance, 3 GiB process cap, epsilon 0.005 and delta 1e-6. Baseline and candidate accepted/automatic policies run alongside qualified libDAI JT and BP.

The query panel is ten representatives chosen by metadata/hash rules before measurement × six contracts × six arms × two repeats: **720 cells**. Profiles vary one/five/all unobserved variables, two/eight seconds, epsilon 0.005/0.05, and PAC permission versus delta zero. Selected variables request all original states. Memory stays fixed. The four forced candidate backends use the same controller and prospective risk shares, with full configured allowance; structural forcing reprices admission and may retain its general source-DAG fallback. They are opportunity diagnostics, not an oracle dispatcher.

All 61 models are exposed. The 60 query contracts are related measurements on ten models, not 60 independent unseen models. Native artifacts were built and qualified before timing; request timing includes inspection, process startup, inference, validation, output, and cleanup, but does not measure a fresh toolchain installation. No inference-answer cache or model-name lookup was added.

| Panel | Baseline accepted | Candidate accepted | Baseline automatic | Candidate automatic | libDAI JT | libDAI BP points |
|---|---:|---:|---:|---:|---:|---:|
| Full suite, complete in both repeats | 45/61 | 45/61 | 54/61 | 54/61 | 34/61 | 61/61 |
| Query contracts, complete in both repeats | — | — | 41/60 | 43/60 | not run | not run |

Both panels have validity PASS, completeness PASS, and frozen release ELIGIBLE. Full-suite accepted/automatic completion preservation, automatic union preservation, confirmed partial preservation, own-baseline cost gates, and BN_13 anytime return pass. Query completion, requested-coordinate preservation, and own-baseline overhead gates pass.

Median candidate/baseline time ratios are **1.0039 accepted** and **1.0090 automatic** on the full suite, and **0.8964 automatic** on 41 mutually completed query contracts. Zero cost flags means no slowdown exceeding the frozen material threshold in both repeats; it does not mean every request was faster. Seven query contracts meet the frozen material timing-gain criterion. The full-suite material timing-gain criterion fails, as expected for a query-focused change with the full-request path retained.

## The two new completions and actual work

| Request | Baseline, repeats 1 / 2 | Candidate, repeats 1 / 2 | Guarantee |
|---|---|---|---|
| Grids_11, one variable, 2-second total contract | 0/2 coordinates in both | 2/2 at 1.056 / 0.958 s | deterministic enclosure from exact elimination |
| fs-07, five variables, 8-second total contract | 4/10 coordinates in both | 10/10 at 6.956 / 6.942 s | PAC |
| fs-07, one variable, 8-second total contract | 2/2 at 7.251 / 7.269 s | 2/2 at 3.122 / 2.998 s | PAC |

The last row is a speed gain on an already-completed query, not a new completion. Failed request time is consumed cost, never a denominator for an answer-speedup claim.

The records demonstrate computation changes beyond row filtering:

- On Grids_11, the one-variable structural path retains **39,640,638 forward rows**, while reverse rows fall **39,640,638 → 9,314,846**. The smaller estimate admits the two-second request, which completes in both repeats.
- On CSP_12, the one-variable path retains **2,156,136 forward rows**, while reverse rows fall **2,156,136 → 10**. Five requested variables still need 1,311,482 reverse rows: query location and dependency matter, not only the number of returned states.
- On fs-07's five-variable request, elimination work remains **1,501,500**. Query work falls **3,439,616 → 214,464**, retained recovery bytes **6,422,752 → 262,144**, and statistical response count **198 → 10**. More draws fit in the allowance; this gain is not a claim of universally fewer samples.
- On fs-07's one-variable request, the response count falls **198 → 2**, recovery-table work becomes zero, and draws fall **395,264 → 49,152** and **393,216 → 47,104**. The same question is answered about 2.37× faster by the ratio of paired medians.

The contract is respected when the method cannot deliver: fs-07 completes the one-variable eight-second PAC request, but not its deterministic-only counterpart or its two-second counterpart. Its all-variable eight-second request publishes 112/210 coordinates, not a complete answer. A looser contract permits cheaper computation; it does not force a different method when the existing one is adequate.

The decision atlas retains both repeats, actual producing routes, planning reasons, measured counters, and nonpublishing diagnostic radii. Its discrete tiles do not interpolate an unmeasured performance surface.

## Remaining failures and honest regression limits

There are **zero confirmed selection misses** under the frozen criterion: no automatic failure in both repeats paired with a forced method succeeding in both. Seventeen contracts lack a both-repeat candidate completion. This is not proof that routing is optimal or the problems require new theory. Forced structural succeeds on `mastermind_05_08_03-0002--single2` in one repeat while automatic fails both; that instability is retained.

The DBN_16 eight-second failures coexist with full-suite completion at twenty seconds. On 1jer, block attempts report numerical-range refusal while other candidates refuse. Those observations identify budget/range limitations in the implemented methods; they do not prove an inherent dense-graph barrier. FORCE_RESPONSE completes zero contracts, so its new observer interface must not be presented as an external benchmark win.

No automatic partial-coordinate losses occur in either panel. **Accepted loses five partial coordinates on MUNIN1 in repeat 1** (`126:2`, `26:0`, `6:2`, `80:2`, `87:3`); repeat 2 does not reproduce the loss. The frozen two-repeat gate passes. This report therefore says no confirmed regression, not no coordinate ever regressed.

The full suite retains one automatic-versus-accepted cost flag, CSP_13. It is not a regression against automatic's own baseline. Automatic remains slower than JT on many cheap exact cases: 19 full-suite pair cost flags, and median ratio **2.0095** across 34 mutual completions. On the 33-task exact-algorithm cohort, per-repeat medians are **2.32× / 2.45× JT**, with maxima **19.1× / 35.4×**. Typical same-order behavior is supported; broad dominance is not.

BP produces point output on all 122 cells, but eight are unconverged. Convergence itself is not an accuracy certificate. The supplement reports BP/JT point differences and distances outside PGM enclosures; these diagnostics do not promote BP to a certified method. There is no query-latency comparison against the all-marginal libDAI driver.

## Qualification and evidence

The clean frozen checkout passed the full qualification: **602 tests, 7 skips, 47 subtests**, same-host parity IDENTICAL, DGP10 12/12 and native oracle PASS, native build, and enforcing installed-wheel relocation. Inherited controls are 39 portable and 51 BLOCKED on absent private inputs; no substitute fixtures were used. Specialist private blocks remain explicit in the qualification packet.

Full-suite geometry covers 470,089 published coordinate instances with zero JT disagreement in 179,272 comparisons. The query panel contains 126,486 published coordinate instances. Independent cross-cohort checks find zero deterministic conflicts across 490,632 interval-pair coordinate instances and zero disagreement in 20,504 matched deterministic query/JT coordinates. 105,982 delivered query-coordinate instances have no completed matched JT reference; there are no matched PAC/JT query comparisons. Agreement is corroboration, not a new correctness proof.

Both source closures match committed Git blobs: 234 candidate files and 221 baseline files. Existing comparator MAR/side artifacts are additionally hash-bound. All raw cells, launch commands, receipts, executed native artifacts, source identities, frozen analysis outputs, reporting clarifications, and failed attempts are retained.

The user interruption left 346 completed cells and one abandoned in-flight attempt. Its original evidence is preserved; only the unfinished cell was rerun. The missing outer terminal receipt remains missing, with an explicitly external **1,754-second conservative charge bound**. A separate missing-log-directory launch failure started no inference and is charged one second. Neither is represented by a fabricated supervisor receipt. Updated accounting controls pass 23/23. A browser UI check failed because the installed launcher lacks its binary; atlas JavaScript/rendering logic passed with a DOM stub, but actual browser layout is unverified. All these receipts remain in the packet.

See final `CHARGES.json` and the external delivery closure for reconciled charges and restore evidence. The prospective ceiling is 24,000 seconds; cell charges are informational and are not added again to enclosing root charges. Frozen analyzer wording limitations are documented in `REPORTING_CLARIFICATIONS.md`; its scored outputs are unchanged.

## Decision and next step

This round supports integrating query-aware computation after the receiving Mac's qualification and review. It does not authorize a push or change the default policy. Claude's instructions verify the cumulative bundle, replay both archived analyses outside the creator paths, build locally, run parity/controls/wheel checks, and return a reviewable result.

The next scientific step should use this contract map to choose a demonstrated limitation: investigate numerical-range refusal and residual short-budget construction/dispatch costs separately from tighter dense-graph certificates. Preserve this baseline and repeat the external suite for substantive changes. Do not turn the current seventeen unresolved contracts into a blanket claim that more tuning—or exclusively new theory—is required.
