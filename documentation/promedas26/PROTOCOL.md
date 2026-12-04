# Round 26: explain and justify overhead

User acceptance: a theoretically optimal method choice is not required. The
milestone is preserved answers and guarantees, general mechanisms, and explained,
justified overhead. Start at published review 19bfc39a58645c55d3de4c736d4cb3fbfc7414f5;
main remains 8effacbba4db06de5fc7314fec25067b2b32d274.

The three round-25 forced-route gaps (14/all, 19/all, 11/all) consumed identical
signed schedules. Their known alternative search costs are 63–85 ms; their
remaining gaps are 93–128 ms. An unexplained phase is not yet a root cause.

## Before new observations

1. Observe the actual CLI and its child processes from interpreter startup,
   buffering diagnostic events in memory until exit. Record phase wall and CPU,
   user/system time, faults/context switches, GC and live allocated blocks.
   Sample Python stacks every 5 ms of elapsed time, with a fixed bounded buffer.
   This diagnostic may perturb timing; it cannot supply a certificate or erase
   the original measurements. Ordinary scoring keeps it disabled.
2. Check that controlled CPU work, waiting and collection are distinguished.
   Quantify observer cost with four alternating on/off forced pairs on 14/all
   and 32/single (16 calls); this is a diagnostic, not scored performance.
   Then run eight alternating automatic/forced-block pairs on six fixed cases:
   the three current gaps, 18/single and 26/single historical findings, and
   32/single as a small control (96 calls). Retain the original seed/contracts.
3. Run four paired repetitions of the identical forced command on each of the
   three current gap cases (24 calls). This is a control for unequal repeated
   cost, not an excuse to label every variation as noise.
4. Replay the exact round-25 worker instruction packet twice for each of the
   three gap cases under cProfile (6 worker calls). Count calls and compare
   exact output/work identity; profiled elapsed time is not scored performance.
   A diagnostic-only 30-second allowance permits profiling overhead; production
   qualification retains the original 8-second outer allowance.

The first diagnostic is bounded to these counts. New interventions require a
written question and sample count before running. No repeat-until-green loop.
No per-model branches, saved answers, calibrated case cutoffs or weakened checks.

## Implementation and acceptance

Make only general repairs justified by source and a discriminating control.
The shared question -> complete plan -> consuming executor flow, global mass,
first accepted partial results, confidence ownership and cleanup stay binding.
Separate optional-search cost from necessary shared work, avoidable repeated
work and runtime effects. The existing 1/4 avoidable-forecast search budget stays
fixed unless an independently stated general principle requires a change; its
forecast-relative bound must not be presented as hindsight optimality.

Acceptance retains the frozen >1.25x AND >0.1 s slow-pair flag. No completion or
answer-set loss against main or published review is acceptable. Every flagged
pair needs either a repair, or a concrete mechanism and a stated numerical work
or expenditure bound, with observed timing limits labelled empirical. A future
unseen route need not be proved cheapest. Merely observing that a spike vanished
does not close it. Do not disguise unresolved cost as a guaranteed host bound.

After any production change, qualify full regression, all 90 historical controls,
parity and installed wheel; then freeze and run the unchanged 936-cell panel
against main, round-25 review, both forced routes and qualified libDAI. Alternate
arm order, include all startup/publication/cleanup, and keep heavy unrelated work
outside timing. Keep every first failure and previous negative result. Deliver
report, evidence, incremental bundle and review-update prompt; do not merge/push
main. Dense methods, learning and an optimal-choice theorem remain outside scope.

## Source-directed publication repair (before comparison)

The source reparses full-source bounds when checking the simplex, scores width
when an accepted coordinate has no incumbent, and parses the published point
twice in its radius summary. Remove these duplicates inside each boundary,
retaining independent worker/controller checks and full-source-before-projection
validation. No cross-call cache or backend-supplied summary is trusted.

Compare old/new functions on the identical saved result rows from 14/all,
19/all, 11/all, and 32/single: six alternating pairs of 20 repetitions for
normalization and controller acceptance/merge/radius. Require identical outputs.
Count numeric string parses separately; the worker normalization bound changes
from five to three per published input row, controller first insertion from two
to zero, radius from four to three. The count tests must also fail on bad hidden
rows, infeasible boxes, missing mass, overlapping conflicts, and stale mutation.
No timing threshold makes a test pass. Full API timing remains the frozen panel.

The first buffered observed call captured source-to-bytecode compilation in
seven controller and two worker stack samples. That explains an actual cold
import component, not all of its excess system CPU or older warm-run spikes.
Keep those distinctions explicit in closeout.

The first publication-only harness incorrectly treated the one-coordinate result
as a complete variable inventory; the unchanged review normalizer correctly
refused its impossible simplex. This is a harness input error, not a solver
regression. Retain that failed invocation. Fix the harness to reconstruct the
original inventory (unrequested states remain unknown), project after validation,
and journal each measurement as it finishes. Repeat the same fixed four-case
comparison once; there is no change to the production code or timing rule.
