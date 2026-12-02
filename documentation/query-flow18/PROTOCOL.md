# Shared computation plans and regression closure

Baseline: `2d581725619b91a8ddde3e7096c98c51feba96e5`.

The completion criteria are architectural consolidation, demonstrated query
adaptivity including planning cost, and closure of the recorded regressions.
This is an implementation and validation round. No remote publication or main
update is part of the task.

## Implementation contract

Move shared elimination and recovery structure into admitted executable plans.
Migrated numerical executors consume recorded source occurrences, order, groups,
message dependencies, requested recovery and release points. They must not
select or reconstruct those decisions. Remove the corresponding duplicated
decision paths. Retain global mass, normalization, original-coordinate recovery,
numerical admissibility and prospective confidence obligations. Adaptive methods
may return to the planner for a subsequent stage after checked new information.
Unknown costs remain unknown; mathematical work counts are not wall-time bounds.
No benchmark-name dispatch, special-case query answers, relaxed error contracts,
post hoc allowance tuning or weaker numerical checks may establish the result.

## Regression contract

Retain the prior qualification and all first observations. Replay unchanged
historical controls, including D11, D15, D16, D18, D23, D33, D41, D52, D54 and D61;
repair their actual causes. Restore actual signed-route coverage for D12.
If a test itself has an obsolete assumption, document the precise contract
conflict, preserve its original observation and add a branch-executing test of
the intended obligation; historical failure or timing variability alone is not
a reason to waive a failure. Account for the five prior paired completion losses
and the BARLEY slowdown with traces and controlled mechanism checks.

## Validation and reporting

1. Independent rational oracles, mutant/stale-plan rejection, source-occurrence
   and layout controls, ownership and refusal cleanup. Execution controls forbid
   planning/recognition calls after a supplied plan is admitted.
2. Fixed-model nested-query experiments: expose removable recovery work, retain
   global obligations, compare actual planned/executed counts, and time the whole
   construction/execution/check/publication path. Include zero-mass disconnected
   components, sparse/zero factors, mixed domains and cyclic graphs.
3. Full current tests, historical controls, independent dense correctness and
   oracle checks, source parity, clean wheel installation and relocation.
4. Fresh paired replay of the previous dense and external inventories against
   the baseline, including dense libDAI JT/BP. Retain input contracts, seeds,
   request budgets and the distinct meanings of point and certified completion.
   Report per-run and repeated-task gains, losses, partial publication and timing
   outliers. Prior exposed models are not an unseen generalization test.

Numerical campaigns run serially under owned subprocess supervisors. Freeze
source and job order before each scored run; preserve failed development runs.
Exclude native setup equally for both arms. During scored timings, postpone
archive preparation and substantive analysis until the run ends. The final
bundle is incremental from the baseline and names the exact tested source.
