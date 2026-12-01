# Return-boundary implementation and regression experiment

Main comparator: 8effacbba4db06de5fc7314fec25067b2b32d274.
Held shared-plan comparator: d1d6520aff5a3a7e59e799f3e0c7734f784df814.
This declaration precedes production changes and numerical measurements.

Question: can explicit nested return allowances preserve already certified
answers under the unchanged outer contract, without sacrificing the useful
query-aware computation of the held implementation?

Diagnosis: ObjectDetection_24 retained 1186 certified block coordinates in each
held repeat but delivered none after an optional tail and final publication
crossed a hard boundary. This is distinct from the internal construction/cutoff
losses on 1jer and Pedigree_13 and small sample-count changes elsewhere. A repair
of the former is not evidence of repairing the latter.

Construction, fixed before outcomes: reuse publication_reserve (0.15 seconds,
capped at one tenth of the relevant allowance) at CLI/API and attempt/worker
ownership boundaries. An attempt's terminal acceptance occurs after cleanup,
output reading and accounting, against its unchanged outward return deadline.
If checked coordinates and a positive-mass witness already exist, an optional
attempt is admitted only when its worker window after its own return reserve
exceeds the original API publication reserve. Record admission and refusal.
The CLI uses an internal shallow outer result snapshot because it only replaces
top-level fields; public to_dict remains isolated by deep copy. No deadline
check, process ownership check, confidence allocation, arithmetic method, policy
rate, candidate ordering or input-specific dispatch is weakened or tuned.

These reserves are scheduling heuristics, not bounds on OS latency. The final
hard timestamp remains authoritative. Nested deadlines guarantee only the
logical containment of admitted work windows; they do not promise completion.

Qualification: deterministic old/new fake-clock probes, ample-window positive
controls, actual late-write/cleanup refusals, ownership controls, unchanged
inference-source hashes and fixed-work arithmetic identity, full serial tests,
parity, DGP10 and inherited controls, native specialists, wheel relocation.
All first failures are retained; any rerun is labelled. No numerical workloads
run concurrently. Private unavailable fixtures are reported as blocked/skipped.

Experiment: existing exposed 61 all-marginal models and 60 query contracts.
MAIN_AUTOMATIC, HELD_AUTOMATIC and PGM_AUTOMATIC each run twice; LIBDAI_JT and
LIBDAI_BP once per contract. Total 968 cells (488 all-marginal, 480 query).
Three-arm order is hash-selected before measurement and reversed in repeat two.
Inputs, epsilon, delta, seeds, outer deadlines, memory and comparator options
are unchanged. Candidate-versus-main and candidate-versus-held are reported
separately. Record accepted-attempt coordinates versus delivered coordinates,
optional-tail admission and deadline/cleanup suppression. All partial-coordinate
and complete-variable losses are retained. Two repeats are descriptive, not a
statistical noninferiority or universal preservation proof. No speed claim from
a passing correctness test or lower allocations. Full external libDAI comparisons
include failed/timed-out comparators as censored nonanswers.

Targeted development smokes may cover ObjectDetection_24, 1jer, CSP_12 single2,
Pedigree_13 single2 and a cheap completion, solely for execution diagnostics.
Do not use measured timings to tune reserves, thresholds or rates. Freeze the
source/harness/input identities before the full campaign. Test miniature replay
before the campaign; preserve interrupted prefixes without silent substitution.

Declared supervised ceilings: 9000 seconds benchmark setup/cells; 2000 seconds
qualification; 700 seconds development and before/after probes; 300 seconds
restore/packaging verification. Total 12000 seconds. Toolchain preparation and
source/analysis work are recorded separately, not masqueraded as inference.
Stop before ceilings with incomplete evidence intact. Any reassignment must be
recorded before its affected phase.

Release decision: hard validity is mandatory. Targeted mechanism claims require
branch-executing before/after evidence. The broad result reports every loss and
gain; no new per-instance or statistical preservation waiver is implicit. Deliver
a clean review commit and full self-contained evidence/bundle with replay and
Mac qualification instructions. Do not publish main in this pass.
