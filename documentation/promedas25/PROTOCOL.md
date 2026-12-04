# Round 25: preserve easy-case efficiency through shared causes

User authorization: complete the remaining Promedas efficiency milestone;
avoid model-specific fixes. Parent review 00389dd1b4f622384e17d3028e7cbba1644f2452.
Actual main remains 8effacbba4db06de5fc7314fec25067b2b32d274.
The workspace was recreated; the old archive's complete SHA-256 and every member
are checked before reuse. New timings belong to this new execution session.

## Questions and interventions, before outcomes

1. Separate process startup, source/plan validation, numerical work, checkpoint,
   serialization/write, interpreter exit, exit observation, owned-group closure
   and receipt durability. Measure wall and CPU together; retain scheduler/resource
   observations when supported. Diagnostics cannot certify or extend deadlines.
2. Keep original instructions fixed for causal worker comparisons. Ordinary
   automatic and forced end-to-end runs remain separate from profiled replays.
   Match source/evidence/query, numerical options, exact work counts and output.
3. Inspect general sources of avoidable work: eager loading of unused subsystems,
   repeated validation/serialization, and supervision lifecycle costs. Introduce
   a production change only with a subsystem explanation and a discriminating
   test. No model identifiers, saved answers or per-case timing knobs in policy.
4. Compare natural observations with controlled startup/compute/write/exit and
   observation delays. These test attribution; they cannot retroactively prove
   the precise cause of an uninstrumented historical outlier.

Initial attribution is bounded: import-only comparisons; six alternating matched
pairs for the prior flagged comparisons; fixed-instruction worker replays and
small controlled lifecycle cases. If a hypothesis needs a new intervention,
record its question, scope and sample count before reading that result. Do not
rerun until green. Heavy analysis and builds stay outside timed numerical runs.

## Implementation constraints

Keep the shared query -> complete plan -> consuming executor flow. Preserve
independent source/contract/publication checks, global mass, risk ownership,
first checked partial results, cancellation and owned-tree cleanup. Count the
cost of inspection, alternative construction, checking, publication and cleanup.
A timing signal may inform costs but never an inference certificate. A platform
capability must have a portable, explicit fallback; unavailable metrics are not
zeros. Never hide overhead by moving the measurement boundary or warming only
one arm. Do not replace cold end-to-end measurements with a resident service.

## Final acceptance and deliverables

Freeze the implementation before the final serial 28-model/96-task comparison.
Pair actual main, parent review and candidate with alternating/reversed order;
include both forced routes and freshly qualified libDAI. Keep the existing
8-second outer allowance, 3 GiB, one numerical thread, contracts and input hashes.
Report completions, coordinate sets, guarantee labels, all phase costs, chooser
cost against the best completing forced route, and all threshold slow pairs
(>1.25 times AND >0.1 seconds). No completion or answer-set loss is acceptable.

Every remaining loss needs a subsystem explanation and measured limits. Evidence
of identical executed work is useful, but disappearing latency alone is not a
cause. Distinguish provable work limits, measured timing ranges, host hypotheses
and unidentifiable old events. Keep the milestone open if the evidence cannot
support closure; no retrospective timing-only waiver. Full regression, historical
controls, parity and installed-wheel checks must pass with explicit source binding.
Record first failures. Deliver a small incremental bundle, report, raw evidence
and review-branch update instructions. Do not push or merge main. Dense graphs,
new inference methods, learning and unseen-family scaling remain later work.
