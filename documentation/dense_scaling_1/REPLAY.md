# DENSE-SCALING-1 independent review

The commands below describe the executor delivery. For the reviewed bundle, substitute its filename and verify its separately supplied SHA-256 and target. It uses the same base and advertised ref. Finish with the [additional independent check and correction](REVIEW.md#reproduction-and-evidence). The original table comparison deliberately reproduces the historical reconstruction counts.

## Verify without inference

Take the bundle, manifest and evidence archive from the delivery. Check the byte counts and SHA-256 values in the external manifest first. Work in an empty directory with the bundle and archive. Use a clone containing the prerequisite and its ancestors. These commands create only a disposable local review clone. Neither installation of pgm nor a compiler is required to audit.

```bash
set -euo pipefail
PREREQ=e9824cb98207698694afc7f18f6d258f325c35d7
BUNDLE="$PWD/PGM_DENSE_SCALING_1.bundle"
sha256sum "$BUNDLE" PGM_DENSE_SCALING_1_EVIDENCE.tar.xz
git clone --no-checkout --single-branch --branch main https://github.com/adis-zr/pgm.git review
git -C review cat-file -e "$PREREQ^{commit}"
git -C review bundle verify "$BUNDLE"
git -C review bundle list-heads "$BUNDLE"
git -C review fetch --no-tags "$BUNDLE" refs/heads/research/dense-scaling-1
git -C review checkout --detach FETCH_HEAD
git -C review rev-parse HEAD HEAD^{tree} HEAD:src HEAD:tests
git -C review diff --exit-code "$PREREQ" HEAD -- src tests
tar -xJf PGM_DENSE_SCALING_1_EVIDENCE.tar.xz
(cd raw && sha256sum --quiet -c SHA256SUMS)
python3.12 -m venv verify
verify/bin/python -m pip install numpy==2.3.5 scipy==1.17.0 psutil==7.2.2 gmpy2==2.3.2
R=review/research/dense_scaling_1
verify/bin/python -I -B "$R/replay.py" raw --hash-only
verify/bin/python -I -B "$R/replay.py" raw >review-log.jsonl
tail -1 review-log.jsonl
verify/bin/python -I -B "$R/analyze.py" raw raw/tables --check
git -C review status --porcelain
```

The supervised audit uses Linux wait4 semantics and psutil. Match Linux x86-64 and CPython 3.12.16 for byte regeneration. No hash-only check can substitute for proof replay. Replay does not run installation scripts or load native files in the archive. It checks the archive's wheel contents against Git, verifies build and file identities, regenerates inputs and audits every answer, including refusals, in new temporary directories. It compares all retained audit fields except the deliberately altered cases, whose eight original rejections are verified from the gate. It checks the two fixed test receipts without rerunning the tests. The original 20 and 180 second cutoffs remain distinct. Replaying verification on another machine cannot establish the original hardware, random path or physical time.

The next command is optional. It re-renders the seven-page report from checked tables and the accompanying reviewed text with ReportLab 4.4.9, IBM Plex Sans Regular/Bold and DejaVu Serif/Sans Mono. Font locations in report.py describe this host.

```bash
python "$R/report.py" raw/tables review.pdf
```

## What is in the evidence

* The setup directory contains the assignment, dependency and compiler identities, logs, both pure Python wheels, preparation records and the initial main reference. The cache contains the exact compiled libraries. identity.json compares source, wheels, installations and loader aliases. It includes the six exposed and four earlier confirmation regenerations. No historical study requests ran.
* preflight.json binds the clean freeze commit before the eight controls. validated.json binds their receipts. freeze.json binds those records and the complete order before the OS draw. draw.json and salt-lock fix the draw, and manifest.json binds the inventory before acquisition. sealed.json contains every primary hash. reconstruction_plan.json and analytical.json bind any analytical work after closure. The after reference and final worktree identities are outside the frozen setup directory. A supplemental fallback cost paragraph was staged outside the tree before the draw and included in the report commit. Its pre-draw diff is retained in logs. Frozen harness files never changed.
* Each slot has start.json, the call logs and resource receipt, isolation evidence, any answer, an acquisition hash list, and separate audit evidence where applicable. Primary scores use the cold monitor and inner result together. The test slots use actual pytest logs. The stored tapes are exclusively tiny private diagnostics.
* In tables, calls.csv is the full schedule. K counts coordinates. The columns last_phase and last_attempt_phase distinguish the latest known worker phase from a missing last-worker observation. The current-only column margin_evidence records the source of each margin. Fallback refers to a legacy attempt inside the specialized response. The later block, quotient and structural attempts appear separately. pairs.csv and coverage.csv give the denominators. growth.csv uses comparable field successes. series.csv records prefixes. strength_test.csv uses −1 when strength 80 costs more, +1 for 75, zero for an exact tie and blank for no ordering. A one-sided bound is marked by a missing upper endpoint in calls.csv. These bounds are conditional on the same trajectory eventually succeeding. No time-to-success is imputed. The two proxy columns concern a completed construction. They confer no verified answer.
* models.csv gives rational brackets and display approximations. looks.csv enumerates all 16 potential checkpoints for a recorded positive margin. A blank radius means no retained inversion there. radius.csv separates continuous, harmonic, endpoint and normalized maxima. The maximizer may change between steps. attempts.csv indexes every attempted route. typed_work.csv flattens retained counters and source-derived counts, with separate mesh, fit, native, block and audit units. The field row-build, fit and check clocks sit inside the response. The slot 00/01 supplement specifies the mask and moment additions. ledger.json carries ordered typed phases, their disjoint time expansion, estimates, uncertain prefix work and independent audit costs. controls.json and reconstructions.json are separate. Null denotes unknown or inapplicable, never an automatic zero.
* [Common cost](COMMON_COST.md), [field cost](FIELD_COST.md), [spot reconciliation](SPOT_CHECK.md) and [decision](REPORT.md) explain assumptions and identify which terms cannot be recovered. Summary and table generation is deterministic. The report is descriptive. No test of a proposed change is included.

## Exact acquisition record, for provenance only

This single-use schedule is closed. These are the original launch commands and environment recipe for a clean host, **not** instructions for replaying the study. Repeating them would generate a new draw and a different OS path. The absolute command of every child process survives in the start and monitoring records. The directory names are relative to the common parent of the three checkouts. Before the research freeze commit, the local research checkout was created from main and two detached worktrees were added. Source was added only under research/dense_scaling_1 and documentation/dense_scaling_1.

```bash
git clone -b main --single-branch https://github.com/adis-zr/pgm.git pgm
git -C pgm switch -c research/dense-scaling-1 e9824cb98207698694afc7f18f6d258f325c35d7
git -C pgm worktree add --detach ../current e9824cb98207698694afc7f18f6d258f325c35d7
git -C pgm worktree add --detach ../previous 65fb22985d6adbca9393b437beb84330742b20db
mkdir -p raw/setup deps toolchain
git ls-remote https://github.com/adis-zr/pgm.git refs/heads/main >raw/setup/before
# Original assignment at raw/setup/assignment.txt. Build interpreter had
# setuptools 84.2.1 and wheel 0.48.0. Reuse the exact dependencies below.
pip download --only-binary=:all: -d deps numpy==2.3.5 scipy==1.17.0 psutil==7.2.2 gmpy2==2.3.2 pytest==9.2.0 mpmath==1.4.1 threadpoolctl==3.8.0 iniconfig==2.3.1 packaging==26.4 pluggy==1.7.0 pygments==2.21.0
(
cd toolchain
for name in clang-19 libclang-cpp19 libclang-common-19-dev; do
  curl -fsSLO "https://deb.debian.org/debian/pool/main/l/llvm-toolchain-19/${name}_19.1.7-3+b1_amd64.deb"
done
curl -fsSLO https://deb.debian.org/debian/pool/main/m/mpfr4/libmpfr-dev_4.2.2-1_amd64.deb
for name in *.deb; do dpkg-deb -x "$name" .; done
ln -s /usr/lib/x86_64-linux-gnu/libmpfr.so.6.2.2 usr/lib/x86_64-linux-gnu/libmpfr.so.6.2.2
)
for arm in current previous; do
  mkdir -p raw/setup/$arm build-$arm
  git -C "$arm" archive HEAD src pyproject.toml | tar -x -C "build-$arm"
  pip wheel --no-build-isolation --no-deps -w "raw/setup/$arm" "./build-$arm"
  python -m venv "env-$arm"
done
python -m venv env-audit
R=pgm/research/dense_scaling_1
bash "$R/build.sh"
source "$R/env.sh"
env-audit/bin/python -I -B "$R/identify.py"
# Freeze commit bee28dc8e226cccbd1d9ac6dfff0429e48539960, clean worktree
# One-off commands shown in their enforced order
for action in validate freeze draw run reconstruct; do
  env-audit/bin/python -I -B "$R/campaign.py" "$action" || break
done
```

The platform recorder initially failed to read virtual CPU topology with lscpu. The successful setup used /proc/cpuinfo. This preceded validation. Compiler versions and shared-library file hashes, wheel timings, install logs, loader aliases, setup and regeneration clocks are under setup and identity.json. The raw environment lacks full host scheduling or physical NUMA information. The original calls used logical CPU 8. Each arm had an isolated venv with matching numeric packages, the same prepared content-addressed cache, the same environment and no editable install. The audit interpreter had no pgm installation. No method was run on a test model to warm the inference process.
