# Query performance round 9: deadline distributions

The question is whether the held query-aware implementation improves useful query answers at equal total cost without a material aggregate loss on the fixed external benchmark panel. This round changes the measurement design, not the inference algorithms. It excludes round 8's allocation workspace. The old round 7 and round 8 integration HOLDs remain historical facts.

## Source and scope

MAIN_AUTOMATIC is published `b26959890dcf75c1fa72f822d31482655d4dad39`. PGM_AUTOMATIC is held `00e3c24e82e0f2aded73a0cdc6550bf9435c6067`. Both execute the public automatic API from immutable detached checkouts. The harness branch descends from diagnostic `8d236b49e2ee3c957fd5fdbc4bbdac612b3340b5`, whose production is identical to the candidate. No changes to production, dispatch, rates, memory accounting, risk allocation, stopping policy or numerical code are permitted. Native sources, builds, input bindings, interpreter, environment and executed harness are frozen before any A/A or primary performance cell.

## Matrix and execution

Reuse all 61 external all-marginal inputs, the exact 60 query contracts, and ten formerly held-out contracts from the committed round-7/8 inventories. Every input is now exposed. The ten former holdouts are descriptive performance checks, with mandatory validity checks, not a fresh generalization claim.

Run eight paired repetitions of both PGM arms on every contract, with an independently derived seed per contract/repetition, shared within each pair. Use an immutable SHA256 recipe over bound inputs, contract and repetition. Each task has four AB and four BA pairs, and task order is frozen and randomized by hash. Run fresh subprocesses serially. No concurrent builds, profiling, tests or analysis during timed inference. All startup, input, output and cleanup time counts. Keep censored and refused cells; do not retry or replace them.

Before the primary matrix, run eight A/A pairs on each of eight all-marginal inputs selected solely by a frozen hash of input bindings. Both labels execute the same main commit. A/A measures observed host/seed variation; it never alters thresholds, sample size, cell inclusion or production. It cannot prove independence or excuse a validity failure.

Run libDAI JT and BP on repetitions 1 and 5 only, with identical outer contracts and inputs. JT and BP compute full marginals before cropping to queries, and all that cost counts. BP point predictions are not certified answers. JT is an exact algorithm implemented numerically, not a substitute for independently checked interval geometry. Do not invent comparator pairs for the six repetitions without libDAI cells.

`JOBS.json` is the exact inventory: 2,096 paired PGM cells, 524 comparator cells, 128 A/A cells, total 2,748. Job identity includes cohort and phase. The all-marginal contract is 20 s outer, 19.5 s API, 3 GiB, epsilon 1/200 and delta 1e-6; query contracts retain their committed 2 s/8 s, tolerance, risk, mode and coordinate choices.

## Hard validity

Source and input identities, exact requested inventory, sound result types, epsilon-safe geometry, risk budgets, cleanup/ownership, deadline publication and resource-accounting consistency are hard requirements. Preserve the established cross-arm deterministic-consistency checks. Missing, duplicate, foreign or identity-invalid cells cannot be silently excluded. A hard-validity failure is FAIL, independent of performance.

An unexpected PGM process crash is a library-validity failure; a launch failure is an experiment failure for any arm. A correctly launched libDAI algorithm that exits nonzero is an observed comparator failure, retained as a nonanswer with its exit status and stderr, never a fast completion. This distinction is necessary because the unchanged libDAI driver lets algorithm exceptions terminate the process. Clean resource kills are censored nonanswers. No output from an unsuccessful external process is accepted or used as a numerical reference.

Fixed-work arithmetic equivalence is inherited evidence from the diagnosis/round8 packets, not a newly measured performance claim. The current experiment does not modify the production arithmetic. The Mac monolithic-pytest memory issue is expressly outside this experiment; a statistical PASS does not waive Mac qualification or authorize main promotion.

## Outcomes and decision rules

For each PGM cell report completion, fraction of requested coordinates validly certified, fraction of complete original-variable distributions delivered, and normalized time utility. Utility is `1 - wall/outer_deadline` only for a complete answer and zero otherwise. Thus an early refusal is not treated as a fast answer. Also report all raw times, sample/work counters, per-task distributions and partial results. Success-only speed ratios are descriptive because they select on completion.

The estimand is the equal-weight average over this fixed panel and its eight repetitions, under independently drawn seeds and the present host conditions. It is not population generalization. Pair independence is an explicit inference assumption, not established by A/A. The method permits non-identically distributed bounded observations and does not treat 60 query profiles as 60 independent newly sampled models.

For candidate-minus-main paired difference D in [-1,1], split G=max(D,0), L=max(-D,0). Use bounded Chernoff/KL intervals for the expectations of G and L, then subtract their bounds. The all-zero case must have a positive uncertainty floor. Do not use a zero-width bootstrap interval for identical observed differences. The independent statistical family error budget 0.05 is unrelated to the engine's PAC error probability.

Eight two-sided noninferiority intervals cover four outcomes in each of the 61-task and 60-contract cohorts. The material-loss margins are -0.02 for completion and both coverage outcomes, and -0.05 for normalized time utility. Each interval uses alpha 0.00375, split four ways over the gain/loss endpoints. Noninferiority passes only when every lower endpoint is at least its margin. A confidently unacceptable loss occurs when any upper endpoint is below its margin; otherwise failure to establish noninferiority is INCONCLUSIVE, not demonstrated harm.

Two one-sided query-benefit alternatives use only requests that are actually strict subsets of the original non-evidence coordinate inventory. Completion benefit requires a point gain at least 0.02 and lower confidence endpoint above zero; time benefit requires a point gain at least 0.05 and lower endpoint above zero. Each alternative has alpha 0.01, split between gain-lower and loss-upper endpoints. These establish positive benefit with a material point estimate, not a confidence lower bound exceeding the material threshold. The actual strict-subset inventory and its count are asserted at freeze.

Hard validity, all eight noninferiority tests and either query-benefit alternative give statistical PASS. A confidently unacceptable loss gives DEGRADED. Other complete valid experiments give INCONCLUSIVE. A missing/budget-stopped matrix gives INCOMPLETE. None of these statuses overwrites old HOLDs. Performance claims remain limited to this fixed exposed panel and host.

Report the 10 former-heldout contracts and every individual regression separately, with uncertainty. Aggregate noninferiority does not mean every instance is preserved. These conservative finite-sample gates may be inconclusive even after eight repetitions; that is an acceptable scientific result. Do not relax the frozen margins after seeing results.

## Freeze and delivery

Commit this protocol, budget, machine-readable plan, tested runner, analyzer and statistical module before scoring. Freeze the exact ordered jobs and all executed artifacts. Retain setup failures and amendments; inference/harness changes after scoring require a separately labelled future experiment, not silent reruns. Deliver raw results, launch records, terminal receipts, native bytes/provenance, source bundle, manifests, analysis, report and a replay/restore command. Keep the historical scored archives intact. No remote publication is part of this round.
