# Read-only review of the frozen round-4 analyzer

Reviewed source: `candidate-259b8ac`, while the serial primary experiment was running. No active cell results were read, no inference/tests/analysis were executed, and no source files were edited. These are source-path findings, not claims about exercised benchmark cells.

## 1. Optional checkpoint metadata can falsely fail validity

`analyze_performance4.py:493–511` requires the three `retained_checkpoint_*` fields whenever a block attempt has an `anytime_return` dictionary. The engine creates the timing dictionary at entry (`integrated.py:968–973`), but several valid returns bypass `finish_`, which alone adds the retained-coordinate commitment. Examples are signed evidence expansion (`1051–1053`), layered contraction (`1097–1099`), ancestral response (`1149–1151`), and early zero-evidence/refusal returns.

The frozen plan requires checking the retained-coordinate commitment **where supplied**; a timing dictionary is not itself a commitment. Therefore a non-PAC direct-finalizer attempt can receive a false `malformed retained coordinate list` fault.

Minimal analysis-only correction after preserving the frozen analyzer output:

- Define the three commitment keys explicitly.
- If none is present, record commitment `NOT_SUPPLIED`; do not reject a non-PAC/direct-finalizer or nonpublishing attempt merely for its absence.
- If any is present, require all three and run the current strict list/count/hash checks. An incomplete supplied commitment is still a fault.
- Retain the existing requirement that a candidate block PAC producer supplying selected coordinates has the expected retained commitment. Missing commitment in this route remains a fault.
- Keep source authentication and delivered-coordinate subset checks unchanged.

This correction changes the interpretation of optional diagnostics, not rows, receipts, identities, completion criteria, timings, or release thresholds.

## 2. Candidate missing-source classification: defensive checker gap

`_source_attempt` can infer a sole publishing attempt. `publication_provenance` correctly records that inference as a fault for candidates, but still computes an exact algorithm class; `jt_algorithm_comparison` can then include that candidate in its exact cohort and print `SUPPORTED` alongside failed provenance qualification.

The plan permits sole-publisher inference only for baseline results. Minimal analysis-only correction: when a candidate producer is absent, invalid, or inferred, classify that row as `UNKNOWN` and exclude its task from the qualified exact cohort. Retain the validity fault. A separate qualified/unqualified marker for each timing verdict would further prevent a local timing criterion from being mistaken for campaign qualification.

This is **not** a legitimate direct-finalizer omission. Public `switchboard.py:113–123` attaches an explicit source to every accepted row, independently of the engine's return path; evidence rows receive their own source at `108–112`. No normal successful candidate path inspected here can lose those row sources. Treat this as a defensive checker correction unless final raw-cell inspection finds an actual violation.

## 3. CLI suppression can leave stale source summaries: engine boundary finding

The API suppression branch clears `backend` and `publication_sources` (`switchboard.py:167–169`). The outer CLI's separately staged late payload (`src/pgm/__main__.py:44–45`) clears rows and published count but copies the old backend and publication summary. If the API returns rows and CLI staging crosses its deadline, the resulting zero-row DEADLINE payload can retain nonempty publication provenance.

This is a real source-path inconsistency, though it publishes no wrong marginal and may be unexercised in this campaign. The frozen analyzer's summary mismatch is correct for this case. **Do not waive it with the checkpoint analysis amendment.** After scoring, determine whether it occurred. A later engine fix would clear `backend` and `publication_sources` in the CLI late payload while retaining `last_attempted_backend`; it would need its own identity and boundary validation. No code change or test was made during this review.

## 4. Inherited partial-simplex validation gap

The reused `run_suite.check_pgm` checks a variable's simplex only when all states are published. It therefore does not independently reject a partial box whose published lower bounds already sum above one. The public engine's assembler does check partial boxes, so this is an audit gap, not evidence of an engine error.

Minimal stronger independent validation: for every unobserved variable, require `sum(published lo) <= 1 <= sum(published hi) + missing_state_count`, using exact rationals. Keep the original validator's findings and separately report whether this additional check finds any raw-cell defect. This can strengthen an amended analyzer without changing the inference contract.

## Gates and report semantics checked

- Own-policy completion preservation, automatic preservation against the two-baseline union, and confirmed overhead predicates match the frozen plan.
- Partial regression detection intersects actual lost coordinate keys across both mutually incomplete repeats; it does not confuse equal counts with equal coordinates.
- JT latency ratios use only both-repeat full mutual completions. The same-order criterion is a candidate/JT median of at most ten in each repeat, not a speedup claim.
- Historical restoration, JT timing, and descriptive speed wins are excluded from repair eligibility as declared.
- A reporting omission remains: `partial_coordinate_changes` emits counts of gains/width/label changes rather than the promised individual coordinate keys and transitions; own-policy losses have keys in the separate preservation output. A diagnostic-only addition can emit these details without altering gates.
- The original freeze, raw cells and receipts must remain unchanged. Save the frozen analyzer's ANALYSIS/PAIRS/REPORT and hashes first. Any corrected analysis should use a separately labelled source identity, amendment note, output directory and replay expectation; do not replace the original strict verdict.

Pending final review: inspect exercised checkpoint paths, explicit producer validity, CLI late-summary consistency and all partial boxes; independently recompute final completion/partial-loss/timing claims after the parent confirms scoring is finished.
