# Conditional-envelope round 6 — frozen experiment

Question: can checked local conditional bounds recover requested marginal distributions that the published automatic policy refuses for numeric range, without weakening guarantees or losing existing answers? The proposed computation uses exact rational conditional odds bounds and one-neighbor expectation bounds over a marginal box intersected with the simplex. No partition-function estimate, floating confidence claim, model-identity routing or fitted benchmark rate is introduced.

The production change is restricted to a bounded fallback after the block engine returns `NUMERIC_RANGE_REFUSED` with zero published coordinates. The public API remains automatic. `mode=exact` cannot acquire approximate rows, and `delta=0` cannot acquire PAC rows. The historical accepted policy remains unchanged. This experiment tests the automatic policy published at `9564bfd7f5e998226be9fb3c35f1aff38feb9399` against the new policy, `structural-portfolio-7`.

## Inputs, arms and contracts

The full external suite reuses all 61 round-5 models with their exact evidence: baseline automatic, candidate automatic, qualified libDAI junction tree and qualified libDAI belief propagation, two repetitions (488 cells). Every cell has 20 seconds and 3 GiB; PGM receives 19.5 seconds so the outer receipt includes process cleanup. Comparator settings are identical to round 5. Native builds occur before scoring, on the same host, and their executed artifacts and qualification record are archived.

The query cohort reuses exactly the 60 round-5 contracts on 10 models: baseline automatic, candidate automatic, and HULL (360 cells). HULL changes only the block choice's `conditional_bounds.max_passes` from one to zero. It retains the local conditional hull, the same fallback trigger, admission, allowance, public controller and prospective risk allocation. Its time savings are part of the ablation. It is not another public policy.

`CONDITIONAL_ROUND6_INPUT_BINDINGS.json` binds the old freezes by SHA-256 and every model/evidence/contract/query-coordinate hash. The runner regenerates the prior inventory from its unchanged rule and verifies the full ordered binding list. Every model **and every query contract is already exposed**. There is no held-out or generalization claim in this round.

## Decisions fixed before measurements

Integration eligibility requires complete matrices, strict validity, preservation of baseline both-repeat full completions, no repeated loss of any original requested coordinate, no repeated loss of any fully certified original variable, and no confirmed own-policy overhead. An overhead flag requires candidate/base time greater than 1.25 and additive excess greater than 0.1 seconds in each matched repeat, among mutual full completions. Single-repeat gains/losses and flags stay visible; they are not silently averaged into confirmed outcomes.

The mechanism target is `1jer--single8` and `1jer--single8_deterministic`: all requested coordinates must complete in both repetitions, with a conditional producer and deterministic guarantee. This is an explicitly exposed diagnostic target, never an unseen claim. Propagation attribution additionally requires a repeated complete-variable or full-contract gain over HULL on a target; merely running a refinement or changing the route name is insufficient. Coordinate-only and width-only gains are descriptive and retained separately.

Every original-variable distribution counts as complete only when **all its original states** are delivered. Rare-state bounds cannot become a variable or task completion by changing the denominator. Both partial-coordinate and complete-variable gains/losses are reported. Conditional bounds are classified as deterministic approximation, not an exact marginal algorithm or an unknown route. A positive support witness does not constitute a value or bound for the partition function.

The analyzer validates exact rational geometry, complete requested inventory, input bindings, prospective risk, deadlines, terminal cleanup, row-producer commitments, frozen code/native artifacts, unique terminal receipts, and every reported conditional ledger identity. It preserves original refusal and all fallback construction metadata. Any deterministic interval conflict is a validity fault. libDAI JT agreement is diagnostic with the existing serialization allowance; BP points are never treated as certified answers.

## Execution and budget

The total declared compute ceiling is **7,200 seconds**, allocated prospectively:

| Phase | Ceiling (seconds) |
|---|---:|
| Development, qualification and native setup | 1,200 |
| Full external matrix | 4,000 |
| Query matrix | 1,600 |
| Analysis, packaging and restoration | 400 |

Source, tests, harness and this protocol must be committed before scored cells. Both source roots must be clean detached checkouts. The runner freezes source closures, interpreter/compiler/native identities, inputs, policy records, exact matrix, rates and budget before running. It rechecks them before and after every serial cell. Arms reverse order by task and repetition. No scored run may mutate source or plan; code changes require a new freeze and retained superseded evidence. Budget reassignments must precede affected execution. A ceiling stop yields an incomplete matrix, never a passing result.

Use `run_conditional6.py setup`, then `freeze --cohort all_marginal` / `freeze --cohort query`, then `run`, then `analyze`. The second cohort may use `--setup-from` to reuse the exact verified native setup. `replay_conditional6.py` independently reanalyzes relocated committed source and raw archives with creator paths denied. Same-host report replay is byte-identical; any cross-platform diagnostic rounding exception needs a separately bounded adjudication and leaves the original mismatch intact.

Every attempted measured run, including setup, failed or superseded runs, is retained and charged in the campaign declaration/ledger. The per-cohort runner enforces its prospective ceiling; the campaign owner also reconciles development, qualification, setup, analysis and restoration against the aggregate ceiling. Missing private legacy fixtures remain explicitly blocked rather than replaced. No public claim of broad speed dominance or solved dense generic inference follows from a positive local-bounds result.
