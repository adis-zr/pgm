# Round 21 preflight: startup order and table-size decision

Implementation source remains `2d342c14d8647468c0e8dc066b05e517afc94bff`. No implementation, test or benchmark source was changed, and no new inference runs were performed. This is a read-only reanalysis of the frozen round-20 receipts. All 484 PGM raw result hashes were checked against CELLS.jsonl.

## Startup order check

| Case | Repetition | Order | Baseline paid setup | Candidate paid setup | Difference |
| --- | ---: | --- | ---: | ---: | ---: |
| fs-07--single2 | 1 | baseline, candidate | 134.6 ms | 135.4 ms | +0.8 ms |
| fs-07--single2 | 2 | candidate, baseline | 117.7 ms | 246.6 ms | +129.0 ms |
| HAILFINDER | 1 | baseline, candidate | 113.2 ms | 152.6 ms | +39.4 ms |
| HAILFINDER | 2 | candidate, baseline | 113.6 ms | 251.5 ms | +137.9 ms |

Both flagged candidate jumps occurred first in repetition 2. This supports checking order, but does not establish it as the cause. Across 218 same-task, same-repetition structural pairs, the differences are:

| Repetition | Candidate position | Pairs | Median candidate minus baseline setup | Candidate slower by >100 ms | Baseline slower by >100 ms |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | 1 | 55 | +0.56 ms | 0 | 2 |
| 1 | 2 | 54 | -4.29 ms | 1 | 2 |
| 2 | 1 | 54 | +2.51 ms | 2 | 2 |
| 2 | 2 | 55 | -0.70 ms | 2 | 1 |

A third candidate jump, fs-07 loose single-query repetition 2, occurs in second position: 125.2 to 254.1 ms (+128.9 ms). In that repetition DBN_15 and Pedigree_13 small-query instead have baseline setup roughly 132 and 125 ms slower; baseline is second in both. A universal first-arm or candidate-only startup penalty is not supported by this comparison. A model-specific cache/order interaction remains possible.

The two flagged jumps also occur in different process stages. For fs-07, selection-to-supervisor-child rises from 32.5 to 57.9 ms and child-to-worker-start from 59.7 to 161.5 ms. Parsing/binding to compute readiness changes from 25.4 to 27.2 ms. For HAILFINDER, selection-to-supervisor-child rises from 35.7 to 145.6 ms; child-to-worker-start rises from 67.3 to 95.0 ms; parsing/binding stays near 10.7–10.9 ms. These are elapsed-time locations, not proof of a host, import, scheduler or cache cause.

Repetition 1 includes libDAI after every PGM pair; repetition 2 does not. Per-model order reversal therefore also changes repetition, seed and predecessor history. The existing two repetitions cannot isolate a causal order effect. The loss remains in the ledger. A short future crossover should preserve seeds, record wall and CPU process stages, and randomize or balance order and predecessor conditions.

## Foundation debts confirmed

- `research/campaigns/hp/check_dgp10.py`, D98: the delivered qualification receipt has `ok: true` while reporting missing `dgp9_probes_support` and missing `_ready_stream`. Exceptions and an unexercised promotion path preserve the initial `ok=True`. A replacement must force a real commit and fail both when that branch is absent and when forbidden postcommit work is injected.
- `src/pgm/model/uai.py`: external input validation uses Python assertions for model kind, cardinalities, scopes, table length, nonnegative values and evidence. Those checks are disabled under optimization. Replace them with explicit typed validation, including malformed counts, and verify normal and optimized Python behavior.

The prior DGP10 suite reported a pass; D98 does not supply the claimed branch coverage. That qualification claim must be narrowed until repaired.

## Agreed implementation boundary

Only the mini-bucket table-size decision inside the block worker is in scope for cost-based selection. Keep cross-method order, risk shares and later-method query allocation unchanged. Revisions go through the shared planner inside the existing worker; record the parent plan, observations, remaining resources, selected cap, risk slot and new fingerprint.

Start with the cheapest admitted construction unless a fully priced exact route is preferable. Forecast the current route using measured weighted-response moments, normalizer behavior, draw cost and checking cost. Raw empirical variance alone is insufficient: the variance of the weighted ratio numerator and its normalization matter. An uninformative or zero-weight pilot is unknown difficulty, not evidence of zero future work.

An upgrade veto needs no estimate of the new proposal's benefit, but it still relies on the current-route remaining-time forecast and a build-cost estimate. Relative to those estimates, an upgrade cannot help if its construction alone exceeds continuing. A guaranteed veto needs a lower bound on incremental build/setup cost exceeding an upper bound on remaining current-route work. Keep that distinction in the decision record.

“No refusal without a beneficiary” applies to discretionary budget cuts and optional planning, not hard deadlines, invalid inputs, numerical invalidity or physical memory impossibility. Preserve a fitting cheap route before speculative construction planning or calibration can spend its window. An admitted attempt does not promise completion.

Count decisions as cost-decided, vetoed, priced experiment or default order. Forced-arm experiments must report both the chooser cost and the best sufficient forced route. Separate time spent on unsuccessful/censored routes from successful completion ratios. Run same-graph, same-question, same-budget coupling changes, plus misleading-pilot controls.

## Confidence contract

Freeze nonnegative per-stage risks before the first draw, with their sum no greater than the block method's preallocated request risk. A monotone finite table ladder gives a finite set of slots. Bind each slot to its route/proposal and original coordinates; never refund risk merely because a stage failed or looked unpromising.

A new table starts a fresh certificate using fresh randomness conditional on all earlier observations. Switching pilots and old-stage samples are not inserted into its certificate. Previously valid old-stage publications may remain under their original allocation. Resuming a retained old stage must preserve its original certificate and risk rather than create another uncharged test. The forecast itself never serves as a confidence bound.

If stage i's simultaneous certificate has conditional failure probability at most delta_i for every eligible history, then P(any invalid publication) <= sum_i delta_i <= delta_block, by conditional expectation and a union bound. A time-uniform certificate or prospective checkpoint allocation is still needed within each stage. Merely discarding reused samples without allocating stage risk is not sufficient.

Forced-arm cost comparisons should expose the risk convention: matching each stage's allocated delta isolates selection overhead; giving a single forced arm the full block risk also measures the price of searching. Report those separately.

## What can be proved about the proposed overhead

Let B_i be the actual full construction cost at successive tried table sizes. If B_(i+1) >= r B_i for every step, r>1, then sum_(i<m) B_i < B_m/(r-1). Thus r=3.6 gives less than 38.5% discarded construction overhead, and r=4 gives less than 33.4%. The two fs-07 observations do not establish this assumption for every table or model. Table-size ratios alone do not imply runtime-cost ratios.

This is not a 40% regret bound against the best table. For example B_0=1, B_1=4 and sampling work S_0=S_1=5 cause the proposed perfect-forecast rule to upgrade because 5>4. Total work is 10 before additional pilot overhead; the best forced route costs 6. The discarded build is only 25% of the last build, yet total excess over the best route is 66.7%.

A conditional benchmark theorem is available under stronger assumptions. Suppose construction ratios satisfy the condition above, the true sampling costs S_i for the same guarantee are nonincreasing with table size, forecasts of remaining sampling are exact, upgrades finish, and the chooser advances exactly when the next build is cheaper than remaining sampling. Let P count all pilot/decision work separately. Then T_choose <= P + (1 + r/(r-1)) min_i(B_i + S_i). This is an idealized cost theorem, not a result about the current engine or its empirical variance forecasts.

Proof: write c=r/(r-1) and let m be the final table; total construction is at most c B_m. Compare any forced table j. If j<m, the upgrade to m implies B_m<R_(m-1)<=S_(m-1)<=S_j, and final remaining sampling R_m<=S_m<=S_j. If j=m, c B_m+R_m<=c(B_m+S_m). If j>m, stopping implies R_m<=B_(m+1)<=B_j, and B_m<=B_j. Each case gives the asserted factor c+1 after adding P. Resource-forced stopping and noisy forecasts are outside these assumptions.

For r=3.6–4 this conditional factor is approximately 2.385–2.333 plus P, not 1.4. With unrestricted forecast error or nonmonotone sampling cost, the geometric construction sum alone yields no uniform hindsight guarantee. The round should test these assumptions and either prove a suitably qualified bound or retain the regret claim as open.

## Evidence

The companion JSON includes all 484 first-attempt records, the 218 comparable structural pairs summarized by order, all large paired setup differences, source identity and hashes of the frozen schedule and ledger. The original raw results remain in the previously delivered evidence archive.
