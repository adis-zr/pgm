# Reproducing round 22

The tested implementation is `1dc6d7747a477d827804a3a73d3f560957b6a8b9`.
The delivered bundle adds closeout documentation after that revision; its identity
file lists that difference. The bundle requires the published review checkpoint
`5eae49a057b9b362c3aff9100d47359fa6d52b98`. Actual main is
`8effacbba4db06de5fc7314fec25067b2b32d274`.

## Inputs and environment

Use the unchanged data and historical fixtures from
`PGM_principled_adaptation20_EVIDENCE.zip`, SHA-256
`517e9898a823c66d62328ff65b0a9b74b183eabbf8a1c6f16b47c8927b570981`.
Round-20 and round-21 report/archive identities are also in the source tree under
`documentation/round-evidence`. This archive contains the new raw results,
receipts, analysis scripts, first failures, interrupted runs, qualification logs,
and the qualified wheel. It does not duplicate installed environments or models.

The recorded host used Linux x86-64, Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0,
gmpy2 2.3.2, pytest 9.2.0, psutil 7.2.2 and clang 21.1.5. Check the pinned
environment and build records rather than substituting a native binary from
another source. All numerical thread counts are one. H4 checks were enabled.
`results/environment.json` records the complete environment, including paths to
the H4 packet, CBI fixtures and historical records. Paths are from the execution
host and must be remapped if the reproduction root changes.

The libDAI executable is the independently qualified 0.3.2 build, whose identity
is bound by `benchmark-final1/FREEZE.json` and
`inherited/libdai_qualification.json`. The final comparison ran new JT and BP
cells; it did not reuse earlier libDAI timings.

## Baseline and receipt instrumentation

Check out actual main separately. Apply only
`results/MAIN_CPU_RECEIPTS.patch` (SHA-256
`9f7296fb5679be49a6d5f485ef6173ac17ba26cc0f242bd7a081069615ab47ef`).
It adds CPU reads/receipt fields in four files; it changes no policy, numerical
decision, allowance or operation order. Its recorded tree is
`3264de18a34fa6f3f766c5799caab949ee326332`; its separate observational commit is
`acb31bae927c7c3d1ed75f4784f843e63eacefab`. Pristine/instrumented baseline parity
and patch inspection records are included. That commit is not in the source
bundle. Keep separate native caches for main, round 21 and the candidate.

## Commands and boundaries

`results/run_owned22.py` records clean source SHA, diff hash, command, limits,
stdout, stderr and an owned process-tree cleanup receipt. Use fresh job/output
names; existing evidence must not be overwritten. Numerical jobs were serial.
The umbrella commands are in each job's `START.json` and `RESULT.json`.

1. **Full qualification:** reproduce the exact command in
   `results/qualification2/START.json`. The nested commands and outputs are in
   `results/qualification-run2/qualification/COMMANDS.log` and
   `QUALIFICATION.json`. This includes ordinary pytest, all 90 historical
   controls, DGP10 checks/oracles, numerical parity, specialist conformance,
   clean wheel construction and relocation. The 62 specialist tests are already
   part of the full pytest total, not 62 additional unique tests.
2. **Acceptance controls:** the source files
   `tests/test_round22_continuation.py`, `tests/test_round22_checkpoints.py`,
   `tests/test_round22_conditional_prefix.py`, and the revised round-21 foundation,
   recovery and completion-race tests are included in full qualification. The
   phase test uses a known exact unary answer and actual supervised kills; it
   is a transport test at all named phase boundaries, not a claim that one
   naturally occurring inference model stalls in every phase.
3. **Forced tables and coupling:** `python -m benchmarks.external.table_choice21
   --out NEW_DIRECTORY` reproduces the 94-arm mechanism panel. It includes
   planning and result encoding, but excludes imports, input generation and
   independent truth computation. Its frozen seven cases and order are in
   `mechanism2/FREEZE.json`. `results/external_forced22.py` supplies the separate
   34-run fs-07 experiment. Forced matched-risk and full-risk comparisons remain
   separate; neither establishes a hindsight regret theorem.
4. **Fixed-work causal tests:** use the commands in
   `results/sampling_profiles_after/START.json` and
   `results/sampling_profiles_csp/START.json`. Preserve the same table, full block
   risk, seed, 131,072 draws and first-state hash for matched forced arms. Both
   orders are retained. Source revisions differ between these causal
   interventions and the final delivered implementation; each record identifies
   its actual revision. Final full tests and public benchmarks use `1dc6d77`.
5. **Published review negatives:** `round21-probe2/FREEZE.json` binds the 11 tasks,
   two repetitions and `5eae49a` baseline. It is a focused control panel, not a
   replacement for the all-121-task comparison with actual main.
6. **Final external campaign:** use the exact freeze/run commands in
   `results/final_freeze1/START.json` and `results/final_run1/START.json`, or the
   corresponding final section of `results/run_final22.py`, with a fresh output
   directory. `benchmarks.external.closeout22` freezes the 121 exposed tasks,
   per-task contracts, input hashes, 726 jobs, alternating PGM arm order and
   reversed order in repetition two. It runs main and candidate twice and JT/BP
   once per task. The outer per-cell memory limit is 3 GiB. Numerical native
   caches are prepared before timed cells. Dedicated dense throughput is deferred;
   the small dense mathematical correctness controls remain enabled.

Do not run the umbrella script against already existing output directories. It
deliberately refuses such reuse. Inspect and remap the recorded paths first.
Neither a runner exit code nor an aggregate completion count is the acceptance
decision.

## Independent post-processing

Run the following scripts on the completed new campaign directory:

```sh
python results/analyze22.py NEW_CAMPAIGN
python results/audit_stages22.py NEW_CAMPAIGN
python results/compare_libdai22.py NEW_CAMPAIGN
python results/negative_phases22.py NEW_CAMPAIGN
```

The coverage analysis checks exact original-coordinate sets, including partial
requests, contract/oracle faults and process cleanup. A missing scheduled cell
is INCOMPLETE. The stage audit independently checks instruction fingerprints,
frozen risk, parent links, simultaneous memory charges, continuation and
exploration accounting. The libDAI analysis uses exact rational distances from
serialized binary64 points to deterministic/exact PGM intervals; it does not
use PAC estimates as truth. Those enclosures are qualified PGM outputs, not an
independent exact oracle for every external model.

The frozen slow-pair threshold is both >1.25 times baseline and >0.1 s extra.
Every such pair has a named entry in `ROUND22_CAUSAL_CLOSEOUT.json`, including
unresolved residuals and cross-method exceptions. Naming an exception cannot
excuse a lost completion or coordinate. The one-quarter exploration account is
cooperative: its elapsed bound includes the final operation's guard overshoot,
which is recorded. It is not an unconditional wall-time or regret theorem.

All first failures remain in the archive. In particular, qualification-run1
failed before repairs; assembly_prefix_before demonstrates the final-assembly
prefix defect; round21-probe1 was interrupted at 43/44 cells by an environment
restart. None is relabeled as a passing full campaign. The full qualification and
final actual-main campaign were performed after the restart.

## Artifact verification

Verify the source bundle SHA-256 and prerequisite before importing only its
named ref. The packaging check also imported it into an independent baseline-only
object store, checked ancestry/tree identity and ran strict Git integrity checks.
`BUNDLE_IDENTITY.json` records the result. The evidence ZIP has a SHA-256 manifest
for every member; its external identity file records the whole-archive hash.
The verified wheel was built from the tested implementation before documentation
was added. Updating the review branch does not merge main or publish a release.
