# FM36 evidence and reproduction

The original campaign is closed as an incomplete/qualified delivery. Do not
resume it or overwrite its first outcomes. The commands below first verify and
reanalyze evidence without performing inference. A numerical repetition is a
new experiment, not a missing FM36 first outcome.

## Restore code and verify identity

Use an existing checkout containing the required published FM35 base. The
incremental bundle requires that exact prerequisite and deliberately does not
duplicate the full historical repository.

```bash
git bundle verify /absolute/path/pgm-fm36-fresh-scaling.bundle
git fetch /absolute/path/pgm-fm36-fresh-scaling.bundle research/promedas-fresh-scaling-fm36
git switch -c review/fm36 FETCH_HEAD
git rev-parse HEAD:src HEAD:tests
git diff --stat 4d2425d9392c93a936160cfe3da90c8ee5cc2543..HEAD
```

Expected trees are src `0e9b14b20a73a39d7339fd42b29b19c2b32ed899` and
tests `173d51e8078dbbbc952845f51bf916037dec2b6c`. The delivery adds only
research/promedas36 and documentation/promedas36. The complete prospective
commit is `fdaab11a0e02d6e60610f08635fa82d4004c2395`; its original theory,
predictions and tools remain available by that commit.

## Verify and analyze the saved evidence

The single external manifest hashes the archive bytes and every member. It is
external to avoid a circular archive/manifest digest. Archive member paths are
relative to its `FM36/` root. Only regular files are included.

```bash
python -m research.promedas36.verify_evidence /absolute/path/PGM_FM36_MANIFEST.json /absolute/path/PGM_FM36_COMPLETE_EVIDENCE.tar.xz
tar -xJf /absolute/path/PGM_FM36_COMPLETE_EVIDENCE.tar.xz -C /empty/evidence/directory
python -m research.promedas36.analyze /empty/evidence/directory/FM36
python -m research.promedas36.plot_results /empty/evidence/directory/FM36
```

Analysis uses only Python's standard library. Plotting additionally uses
matplotlib. These commands read original answers/references, do no inference,
and write derived analysis files. They preserve unknown work, missing ownership
closure, unrun rows and unresolved reference accuracy. Original absolute source
paths in archived records are provenance; analysis does not open those paths.
The transport-only reproducer is also available:

```bash
python -m research.promedas36.reproduce_transport /empty/evidence/directory/FM36
```

It launches `python -c pass` with the frozen A96 ALL JSON as an argument. It
does not invoke pgm or alter the original request. A host with a different
per-argument limit may not reproduce E2BIG; original host observations remain
in analysis/QUERY_TRANSPORT_DIAGNOSTIC.json and runs/A096-ALL.

## Regenerate original inputs without inference

```bash
python -m research.promedas36.generate /new/empty/fm36-inputs
python -m research.promedas36.predict /new/empty/fm36-inputs
```

Compare every `.uai`, `.evid`, query and semantic JSON file to FREEZE.json.
The generated input/query bytes are path independent. Task records and the
inventory contain absolute paths, so their whole-file hashes change when
relocated; compare bindings/query hashes and semantic values, not those path
strings. PREDICTIONS.json is unchanged by relocation. Its numerical proof label
is a frozen prospective overclaim, qualified in REVIEW_NOTES.md.

## Numerical environment and original commands

Original host: Linux 6.18.64 x86_64, AMD EPYC 9V74, Python 3.12.16. Dependencies:
gmpy2 2.3.2 / MPFR 4.2.2, NumPy 2.3.5, SciPy 1.17.0, psutil 7.2.2. Native compiler
clang 19; BLAS/OMP/NumExpr threads fixed at 1. ENVIRONMENT.json records exact
paths. The two wheels, native cache, build identity and libDAI binary/build
record are archived. A complete copy of the compiler/dependency installation
is not included; install those versions or use the accepted FM35 environment.

Install the candidate and predecessor wheels in separate clean Python 3.12
virtual environments. Their source hashes were checked against 181 and 172
Python files respectively. The primary probe runs outside the repository and
asserts research/benchmarks imports are unavailable. Do not place the checkout
on that probe's PYTHONPATH. The campaign controller/reference process may
import the research package; it never supplies reference values to inference.

The original commands, from the parent of the pgm checkout, were:

```bash
PYTHONPATH=pgm /workspace/scratch/e47465f39f08/venv/bin/python -m research.promedas36.campaign run fm36
PYTHONPATH=pgm /workspace/scratch/e47465f39f08/venv/bin/python -m research.promedas36.campaign references fm36
```

FREEZE.json contains the exact 44 ordinary jobs, 16 reference jobs via inventory,
Python/binary paths, algorithms, file hashes and environment. Each actual launch
also has its full command, reservation and supervisor command in LAUNCH.json.
The controller intentionally refuses a second campaign when its ledger exists.
Relocating/repeating numerical execution requires new path records, a new
prospective freeze and separate result directories; never edit the original
freeze to make a replay appear original. No such repetition is part of FM36.

## Evidence map

- FREEZE.json, PROSPECTIVE_SAVE.json, original prospective bundle: before-test seal.
- inputs/, controls/, tasks/, INVENTORY.json, PREDICTIONS.json: original cohort.
- runs/, LAUNCH_RECEIPTS.jsonl, campaign.log, INTERRUPTION.json: first outcomes,
  nested ownership journals and the unresolved interrupted row.
- references/, REFERENCE_RECEIPTS.jsonl, REFERENCES_FINISHED.json: independent
  all-coordinate enclosures and completed reference ownership.
- setup/, preflight/: installed-wheel identity, focused tests, exact small
  controls, qualified comparator, smoke and host/numerical environment records.
- analysis/: every row, every coordinate check, numerical ledgers, comparison
  table, matched query savings and four plot pages.
- documentation/ and research/: frozen specifications plus retrospective
  report/qualifications and reporting/reproduction code.
- pgm-fm36-fresh-scaling.bundle and REPOSITORY_RECEIPT.json: clean local delivery.

The original full Round29/35 archives and virtual-environment directories are
not duplicated. The exact reused wheels/cache/comparator and their identity
records are included. Historical full qualification is accepted, not rerun.
