# Reproducing round 25

The incremental bundle requires review parent
00389dd1b4f622384e17d3028e7cbba1644f2452. The qualified production commit is
c7b57583a914bf38cafd722cf64c9fa90796460e; the final documentation commit has
the same src tree e98373eb8841ef82cd44a48c014b9dd8857b4ebf. Main is
8effacbba4db06de5fc7314fec25067b2b32d274 and must remain untouched.

The evidence zip contains MANIFEST.json with a SHA-256 and byte count per member.
EVIDENCE.json in this directory records the archive hash. Keep the frozen records
unchanged; every rerun needs a fresh output directory.

## Environment and historical controls

This run used Python 3.12.16, numpy 2.3.5, scipy 1.17.0, psutil 7.2.2,
gmpy2 2.3.2, pytest 9.2.0, pytest-subtests 0.15.0, and build 1.6.1.
Native setup used clang 21.1.5 with GMP/MPFR development headers/libraries.
The original complete environment and compiler paths are in results/environment.json.
Paths must be adapted to a new host. The libDAI source hashes/build flags are
in libdai/LIBDAI_BUILD.json; the included Linux executable is independently
qualified in libdai/qualification/LIBDAI_QUALIFICATION.json. Rebuild and
requalify on another platform before comparing times.

After extracting the evidence, run its results/relocate_evidence25.py with
`--evidence /absolute/extracted/evidence --out /absolute/fresh/inputs`.
This copies the historical records, rewrites only the two known manifest path
fields, and verifies hashes of provided inputs. It also writes a fresh
INVENTORY.json pointing at the unchanged 28 family input files. The original
round-20 path map and first failures remain in the evidence. Unused historical
campaign inputs that were never provided remain absent; none of the 90 final
controls is blocked by them.

Use detached worktrees for actual main and the two historical crossover roots:
b26959890dcf75c1fa72f822d31482655d4dad39 and
00e3c24e82e0f2aded73a0cdc6550bf9435c6067. The latter two are exact historical
fixture versions, not substitutes for the main/review comparison.

Set PGM_PYTHON and PGM_BUILD_PYTHON to the qualified Python, PYTHONPATH to
the candidate's src and root, PGM_BASELINE_ROOT to actual main,
PGM_RECORDS_ROOT to the relocated records, PGM_CROSSOVER_ROOT_A/C to those
historical worktrees, H4A_PACKET to reproduction/h4_arithmetic_contract,
CBI_COUNTEREXAMPLES to reproduction/cbi_counterexamples.json, and a separate
PGM_NATIVE_CACHE for each source. Set OMP_NUM_THREADS, OPENBLAS_NUM_THREADS,
MKL_NUM_THREADS, NUMEXPR_NUM_THREADS and VECLIB_MAXIMUM_THREADS to 1.

Run `sh tests/qualification/qualify.sh "$PGM_PYTHON" "$PGM_BUILD_PYTHON" /fresh/qualification`.
It builds native targets before the numerical controls, runs the full suite,
parity against main, DGP10, all historical controls, specialists and a clean
relocated-wheel check. Require overall PASS and 90 PORTABLE historical controls;
an overall label alone is not permission to ignore BLOCKED controls.

## Paired end-to-end comparison

Use a separate main worktree with only results/main-cpu-receipts.patch applied
and committed. Its patch SHA-256 must be
9f7296fb5679be49a6d5f485ef6173ac17ba26cc0f242bd7a081069615ab47ef. This is the
previously qualified observational patch accepted by the harness. Review must
be exactly 00389dd1b4f622384e17d3028e7cbba1644f2452. Prebuild all three native
caches with `python -m pgm.runtime.build --h4`; do not compile during timing.

From the candidate root, use `python -m benchmarks.external.promedas25 freeze`
with --out a new directory, --panel all, --inventory the relocated inventory,
--main/--review/--candidate their checkout paths, --main-cache/--review-cache/
--candidate-cache their separate caches, --libdai the newly qualified binary,
--libdai-qualification its receipt, and --prior the included paired2/FREEZE.json
(only the unchanged output-validation protocol is inherited from it).
Then run `python -m benchmarks.external.promedas25 run --out /new/campaign`
under the existing strict supervisor. The maximum sum of request allowances
is 7,488 seconds; the observed round-25 campaign took about ten minutes.
Keep other heavy work off the host. PGM_RUNTIME_TRACE_DIR must be unset.

The harness freezes source/native/input/binary hashes, alternates the three
automatic arms, runs both forced routes and JT/BP, and refuses an already
started output directory. The old and new scored campaigns here are paired1
and paired2 respectively; they have different candidate source commits.
`python -m benchmarks.external.analyze_promedas23 /new/campaign` reads receipts
without rerunning inference. results/audit25.py and latency_findings25.py
document the additional hash, consumed-instruction and boundary audits.

## Local work and attribution experiments

The runnable diagnostic modules are benchmarks.external.runtime_work25
(imports, checkpoint, fixed instructions), lifecycle_controls25 (known injected
delays), and ownership_history25 (six paired trials at each of three old-history
sizes). Their command-line arguments and complete freezes are in each evidence
directory. results/profile_startup_threshold.py is the bounded import probe;
it is not an actual-CLI startup diagnosis. All first failed commands and harness
attempts remain in results and fixed-pair.

For the original fixed instructions, use the prior PGM_PROMEDAS24_EVIDENCE.zip,
SHA-256 00dd385829eee820ddc5cabad0075280803d2b503ee84ae2a9aca7f60b924d97,
and its paired2 directory. That archive was verified in full before this round.
The historical reproduction input source is PGM_principled_adaptation20_EVIDENCE.zip,
SHA-256 517e9898a823c66d62328ff65b0a9b74b183eabbf8a1c6f16b47c8927b570981;
the needed reproduction records are included in this round's evidence too.

REPORT.md distinguishes completed work, current measurements and unresolved
claims. The prior negative observations are not replaced by successful reruns.
