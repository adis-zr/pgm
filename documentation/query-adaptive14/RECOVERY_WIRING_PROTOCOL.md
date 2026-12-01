# Public recovery wiring: prospective bounded comparison

This experiment compares two explicitly supplied, clean committed sources.
`MAIN_AUTOMATIC` means the qualified legacy recovery wiring in this experiment;
`PGM_AUTOMATIC` means the adaptive recovery wiring. Both use policy
`structural-portfolio-9` and the same package version. They must be identical in
all `src/pgm/` files and `pyproject.toml` except the declared integrated recovery,
recovery plan/work, and block adapter files. The integrated engine and block
adapter must actually differ. Exact changed paths and both hashes are frozen;
all source bytes are independently authenticated from Git during replay. Both
commits descend from frozen round13 f734. The legacy source may be a reviewed
reverse-wiring patch on the final production base; it need not be an ancestor
of the adaptive commit. Runtime, spectral, closure and retirement changes must
remain identical between the two arms.
These role names do not identify the historical main/round13 baseline here.

## Frozen source and query inventory

Generate two MARKOV sources, with chain lengths 16 and 128. Each has 28 binary
core variables forming a complete graph. Every original core pair has symmetric
table `[10000,10001,10001,10000]`. The additional `(0,1,2)` factor has table
`[10000,10001,10003,10007,10011,10013,10017,10019]`. Chain variables begin at 28;
the first has unary `[2,3]`, successive oriented edges and the final oriented
edge from the last chain variable to core 0 have table `[1,2,3,5]`. Evidence is
empty. No source is selected or changed based on a measured outcome.

Each source has three explicit full-state requests: all chain variables, the
last chain variable only, and core variable 0 only. Across two source arms and
three repeats, this gives 36 cells. All cells use the supported public
`python -m pgm` entry, repeated `--query VARIABLE:STATE` arguments, seed 1701,
`mode=auto`, epsilon 1/25, delta 1/100, memory 3072 MiB, a 20-second outer bound and
19.5-second CLI budget. No backend selector or contraction/mini-bucket cap is
injected. Contracts are sorted by frozen input hashes. Adjacent arm order
alternates by task index and repeat; the seed stays matched across arms.

An independent standard-library oracle reparses the serialized UAI/evidence
and verifies every factor/domain identity before using exchangeability. It
conditions the first three core bits, enumerates the 26 possible counts among
the other 25 bits with exact binomial multiplicities, and uses exact integer
chain forward/backward products. It returns full original-coordinate rational
marginals and the positive global normalizer. All published intervals are
checked against this oracle. Exact factor semantics, not source text order,
justify the reduction; changed, missing or extra factors and evidence refuse.

## Required first reachability preflight

Before the full matrix, freeze a separate `--stage preflight` run: chain 16 and
chain 128, all-interior demand only, both source arms, one matched repeat. These
four first-attempt cells keep every public query/resource contract above. The
preflight ceiling is 160 supervised seconds including setup and oracle work;
its native build/probe and preparation steps have 60-second outer caps. Smokes
retain 20 seconds. Its ledger and first outcomes are separate from the full
stage, with every failure retained. No pilot timing result authorizes adoption.

`--stage full` requires `--preflight-run` and refuses until all four preflight
cells have valid raw evidence, complete accounting and the actual intended
PAC/recovery execution. The exact baseline and candidate commits/source
manifests must match. Full preparation copies the pilot's complete raw evidence
(excluding only its regenerable native-cache directory and runner lock), then
independently replays it in the charged preparation step. Full analysis replays
that portable proof without changing it. Prior preflight wall is disclosed in
its own phase and is not charged a second time as full-stage inference.

A missed path leaves the full 36 matrix unexecuted, not passed. Any changed
source/query/budget inventory requires a new prospective declaration and
preserves the first preflight. The public preflight runs only after the admitted
owner controls pass.

## Resource and evidence contract

All numerical work is serial in separately supervised owned process trees.
The full-stage 800-supervised-second phase ceiling includes native builds/probes, smoke,
source preparation/oracle and every first scored attempt. Before each job,
actual closed charges plus its full outer allowance and two cleanup seconds
must fit. Build/probe and preparation steps each have a 180-second outer cap;
smokes use the same public 20-second resource contract. The separate preflight
uses its declared 160-second phase and 60-second setup-step limits. The worst-case sum of
all possible setup and cell allowances exceeds 800: completion is conditional
on actual charges, never permission to overrun. Exhaustion yields an incomplete
matrix unless an explicitly prospective phase revision authorizes more work.
No retry, replacement or continuation is allowed in the same directory.
Optional prior ledgers must be closed serial evidence from this same phase.
Other qualification, analysis and delivery charges remain separately admitted.

Freeze retains complete source/harness manifests, protocol and oracle source,
explicit commits, interpreter/compiler hashes, actual native/cache build
manifests and copied native artifacts, generated model/evidence bytes, full
rational truth, six query contracts, the 36-job order, setup launches/receipts
and all first outcome artifacts. Replay uses relative archived inputs/native
artifacts and Git blobs, never old source checkout paths. Original absolute
paths reconstruct recorded command/environment/supervisor bindings only.

The analyzer rechecks both source inventories, source delta, every setup and
cell receipt, serial order, prospective admissions, ownership cleanup, raw
public output, query identity, policy/risk/positive-mass requirements, numeric
interval geometry and exact oracle containment. It retains missing/censored
cells, per-repeat complete-coordinate/variable coverage, every paired loss and
gain, conditional mutual-success wall ratios, memory and recorded phases.
Matched seeds alone do not prove matched completed draw prefixes.

## Actual execution gate and static reachability limits

A successful output from another route is not evidence for recovery wiring.
Require an actual block `route=pac` record with positive completed draws and
the declared requested interior-column count. The adaptive all-interior case
must show a completed normalized table, actual shared calls/forward/reverse/
numerator counts, both boundary rows written, the expected table size and
zero symbolic rebuilds. The singleton must show the incumbent aligned table
and actual legacy query work. The separator-only request must show no interior
recovery work. Adaptive records must bind the original query fingerprint and
show that the optional planning window was not restarted. Proposed choices,
missing worker payloads, early refusal and a different route are retained as
reachability misses. They cannot support a speedup claim.

The static topology excludes a cheap whole-core contraction and retains a
cheap chain block, but does not establish 20-second runtime reachability. The
mini-bucket planner tries 2^24 first and lowers its cap only for memory. Its
construction uses the compute deadline, while optional recovery remains
clamped to the original half-budget construction deadline. A large, admitted
mini-bucket construction may therefore consume the recovery window. Any
separately authorized preflight must have its own prospective inventory and
retain every first outcome; changing a graph, cap or budget after a miss needs
a new declared experiment, not a replacement cell in this 36-cell comparison.

## Interpretation

The `recovery-common-core-1` score is the unweighted sum of multiplication,
reduction-add, division and ldexp counts. It is a disclosed partial logical
work heuristic. Unpriced scans, transcendental/scalar envelope arithmetic,
Python/indexing/planning and memory costs remain real and charged. It is not a
runtime estimate or dominance theorem. Adoption requires nonvacuous owner
controls and public execution evidence with all observed coverage/cost losses
reported. The separate 1210 external and 288 dense comparisons remain required.

## Commands

Use the committed helper and qualified interpreter. First run `setup --stage
preflight --run-dir DIR --baseline-root ROOT --baseline-commit FULL40
--candidate-root ROOT --candidate-commit FULL40`, followed by `freeze`, `run`,
and `analyze` with that same `--run-dir`. Every numerical command requires the
parent's prospective serial admission. If and only if the reported preflight
reachability gate passes, use a fresh directory with `setup --stage full
--preflight-run PREFLIGHT_DIR` and the same source arguments, then freeze/run/
analyze. Missing or failed first results cannot be silently replaced.
