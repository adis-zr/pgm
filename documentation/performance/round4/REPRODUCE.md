# Reproduce the round-4 evidence

The scored runs were measured on Linux. Recorded-data replay on a Mac is not a Mac benchmark. The code bundle is **incremental**, not self-contained: it requires an existing repository containing `a862f8e25ce214f5dbbe66b457e15a349c9004c1`. The evidence archive does not replace that prerequisite or private inherited-control records.

## Identities and contents

| Role | Commit |
|---|---|
| Bundle prerequisite | `a862f8e25ce214f5dbbe66b457e15a349c9004c1` |
| Same-host baseline | `23a1136bb9cdeca205e7444e58a4aedbb66f6a65` |
| First primary, automatic v4 | `259b8ac46177fcd49839f644727da4c04a2417fb` |
| Second primary, automatic v5 | `72ce63ca7b579b7cbe6b5e69d11ce9f36296cc52` |
| Final documentation delivery | `FINAL_DELIVERY_COMMIT`, resolved from external `IDENTITY.json` |

`FINAL_DELIVERY_COMMIT` is a placeholder, not a Git ref. Read its full value, the bundle ref, archive filenames, SHA256 values and manifest location from the delivered `IDENTITY.json`. That identity file is external so the commit need not contain its own hash.

Preserve the evidence directories `primary`, `primary2`, `primary-amended-analysis-1`, `development`, `development2`, `boundary`, accounting, qualification summaries and helper audits. The first primary's original FAIL/HOLD and reports are unchanged. Its amendment is a separately labelled analysis-only view. The shorter-deadline BN_13 diagnostic is not primary scoring.

Keep `primary2/prior_primary/FREEZE.json` and `RECEIPTS.jsonl`: these exact copied files debit the shared primary ceiling. The first debit is 3,328.402574393005 seconds; primary2's remaining allowance is 11,311.597425606995 seconds, within the original 14,640-second total.

Both primary packets require their own `artifacts/`. Each freeze maps 24 executed locations to 15 distinct packet files. Some binaries coincide; build records differ. Preserve both sets, all raw launches/results/logs/cell records, receipts and reports.

## Restore in a new directory

Use Python 3.12 or newer. Set absolute paths and identity values:

```sh
PGM_EXISTING=/absolute/path/to/existing/pgm
ROUND4_BUNDLE=/absolute/path/to/delivered.bundle
ROUND4_EVIDENCE_ZIP=/absolute/path/to/delivered-evidence.zip
ROUND4_RESTORE=/absolute/path/to/new-round4-restore
ROUND4_PY=/absolute/path/to/python3.12
FINAL_DELIVERY_COMMIT=REPLACE_FROM_IDENTITY_JSON
ROUND4_BUNDLE_REF=REPLACE_FROM_IDENTITY_JSON
```

Verify bundle/archive SHA256 values against `IDENTITY.json` before extraction, and verify the extracted full-file manifest. Stop on a mismatch. Then restore without modifying the existing working tree:

```sh
git -C "$PGM_EXISTING" cat-file -e a862f8e25ce214f5dbbe66b457e15a349c9004c1^{commit}
git -C "$PGM_EXISTING" bundle verify "$ROUND4_BUNDLE"
git -C "$PGM_EXISTING" bundle list-heads "$ROUND4_BUNDLE"
mkdir "$ROUND4_RESTORE"
git clone --no-hardlinks "$PGM_EXISTING" "$ROUND4_RESTORE/repository"
git -C "$ROUND4_RESTORE/repository" fetch "$ROUND4_BUNDLE" "$ROUND4_BUNDLE_REF"
```

Require `git rev-parse FETCH_HEAD` in the restored repository to equal the delivery commit from `IDENTITY.json`. Then:

```sh
git -C "$ROUND4_RESTORE/repository" merge-base --is-ancestor a862f8e25ce214f5dbbe66b457e15a349c9004c1 "$FINAL_DELIVERY_COMMIT"
git -C "$ROUND4_RESTORE/repository" merge-base --is-ancestor 72ce63ca7b579b7cbe6b5e69d11ce9f36296cc52 "$FINAL_DELIVERY_COMMIT"
git -C "$ROUND4_RESTORE/repository" worktree add --detach "$ROUND4_RESTORE/code-primary1" 259b8ac46177fcd49839f644727da4c04a2417fb
git -C "$ROUND4_RESTORE/repository" worktree add --detach "$ROUND4_RESTORE/code-primary2" 72ce63ca7b579b7cbe6b5e69d11ce9f36296cc52
mkdir "$ROUND4_RESTORE/evidence"
"$ROUND4_PY" -m zipfile -e "$ROUND4_EVIDENCE_ZIP" "$ROUND4_RESTORE/evidence"
ROUND4_EVIDENCE="$ROUND4_RESTORE/evidence"
```

If the zip has a containing folder, set `ROUND4_EVIDENCE` to the extracted directory directly containing `primary` and `primary2`. Keep all 61 model/evidence pairs and the tracked round-2 `ANALYSIS.json`/`FREEZE.json` at their repository-relative paths. Replay reads and hash-checks them.

Check the executed native/comparator mappings without loading the binaries:

```sh
"$ROUND4_PY" - "$ROUND4_EVIDENCE" <<'PY'
import hashlib, json, sys
from pathlib import Path
base = Path(sys.argv[1]).resolve()
for name in ('primary', 'primary2'):
    packet = base / name
    freeze = json.loads((packet / 'FREEZE.json').read_text())
    for item in freeze['archived_artifacts'].values():
        path = (packet / item['path']).resolve()
        assert path.is_relative_to(packet.resolve()), path
        with path.open('rb') as stream:
            assert hashlib.file_digest(stream, 'sha256').hexdigest() == item['sha256'], path
print('Executed artifact hashes match both freezes')
PY
```

## Replay the original frozen reports

Use each run's exact frozen source. Each wrapper checks its nine-file harness closure, denies reads from the creator source roots, and byte-compares `ANALYSIS.json`, `PAIRS.csv` and `REPORT.md`. Outputs must be new directories outside both code and archived runs.

```sh
mkdir "$ROUND4_RESTORE/replay"
if "$ROUND4_PY" "$ROUND4_RESTORE/code-primary1/benchmarks/external/replay_performance4.py" \
  --code-checkout "$ROUND4_RESTORE/code-primary1" \
  --run-dir "$ROUND4_EVIDENCE/primary" \
  --expected-dir "$ROUND4_EVIDENCE/primary" \
  --output-dir "$ROUND4_RESTORE/replay/primary1-original"; then
  ROUND4_FIRST_RC=0
else
  ROUND4_FIRST_RC=$?
fi
test "$ROUND4_FIRST_RC" -eq 1

"$ROUND4_PY" "$ROUND4_RESTORE/code-primary2/benchmarks/external/replay_performance4.py" \
  --code-checkout "$ROUND4_RESTORE/code-primary2" \
  --run-dir "$ROUND4_EVIDENCE/primary2" \
  --expected-dir "$ROUND4_EVIDENCE/primary2" \
  --output-dir "$ROUND4_RESTORE/replay/primary2-original"
```

Expected results: first replay **exit 1 with `replay_ok: true`**, faithfully reproducing its FAIL/HOLD; second replay **exit 0 with `replay_ok: true`**, reproducing primary2's PASS/ELIGIBLE. Exit 2 means replay/provenance mismatch. Inspect both new `REPLAY_RECEIPT.json` files and require all byte-comparison fields and `protected_evidence_unchanged` to be true.

That unchanged-evidence field covers the freeze, receipts and three expected reports. The analyzer also checks per-cell artifact hashes and primary2's prior-primary copies, but neither is a complete archive verifier. Verify the full delivered manifest before and after replay. Retain `original_model_exact` separately from the frozen normalization-inclusive cohort.

## Replay the amended first-primary view

Verify `primary-amended-analysis-1/AMENDMENT.json`, its original-output hashes and analyzer commit. This view uses the second analyzer on unchanged first-run data; the original frozen wrapper correctly rejects that changed analyzer hash.

```sh
if "$ROUND4_PY" "$ROUND4_RESTORE/code-primary2/benchmarks/external/analyze_performance4.py" \
  "$ROUND4_EVIDENCE/primary" \
  --output-dir "$ROUND4_RESTORE/replay/primary1-amended"; then
  ROUND4_AMENDED_RC=0
else
  ROUND4_AMENDED_RC=$?
fi
test "$ROUND4_AMENDED_RC" -eq 1
cmp "$ROUND4_EVIDENCE/primary-amended-analysis-1/ANALYSIS.json" "$ROUND4_RESTORE/replay/primary1-amended/ANALYSIS.json"
cmp "$ROUND4_EVIDENCE/primary-amended-analysis-1/PAIRS.csv" "$ROUND4_RESTORE/replay/primary1-amended/PAIRS.csv"
cmp "$ROUND4_EVIDENCE/primary-amended-analysis-1/REPORT.md" "$ROUND4_RESTORE/replay/primary1-amended/REPORT.md"
```

The amendment still holds for performance/preservation, so exit 1 is expected. Byte equality establishes faithful reproduction. This direct analyzer command has no creator-root denial hook: execute with the original workspace unavailable, or consult the separate relocation verification in the packet. Never overwrite either archived view.

## Private Mac qualification

Recorded-data replay requires no inference or native rebuild. Mac deployment qualification does. Use host-built kernels, new output/cache directories and supervised receipts. Missing private fixtures remain BLOCKED, not passed. Linux timing evidence does not certify private Mac performance.

Use the private Python 3.12 environment or recreate dependencies from the frozen dependency record. Set compatible Clang `CC`/`CXX`; H4 additionally requires GMP/MPFR development libraries. The comparator build script uses a Linux makefile, so do not blindly use it as a Mac recipe. Supply a host-built libDAI 0.3.2 driver from the tracked `libdai_mar.cpp`, then qualify that exact executable.

```sh
export CC=/absolute/path/to/clang
export CXX=/absolute/path/to/clang++
export PGM_NATIVE_CACHE=/absolute/path/to/new-mac-native-cache
export PGM_LIBDAI=/absolute/path/to/mac/libdai_mar
export PGM_RECORDS_ROOT=/absolute/path/to/private/pgm-records
export H4A_PACKET=/absolute/path/to/private/h4-arithmetic-contract-2026-10-27
export CBI_COUNTEREXAMPLES=/absolute/path/to/private/counterexamples.json
export PGM_BASELINE_ROOT=/absolute/path/to/clean-same-host-baseline-23a1136
"$ROUND4_PY" benchmarks/external/comparators/libdai/qualify.py /absolute/path/to/new-libdai-qualification
export PGM_LIBDAI_QUALIFICATION=/absolute/path/to/new-libdai-qualification/LIBDAI_QUALIFICATION.json
sh tests/qualification/qualify.sh "$ROUND4_PY" /absolute/path/to/build-python /absolute/path/to/new-mac-qualification
```

Run from the reviewed delivery checkout. Qualification builds native/H4 kernels, runs inherited/specialist controls and wheel relocation, and generates same-host parity from `PGM_BASELINE_ROOT` when `PARITY_REFERENCE` is unset. If using `PARITY_REFERENCE`, bind an explicit suitable same-host reference; do not inherit an unrelated ambient value. Record any expected changed-contract parity differences instead of rewriting references to make checks pass. `PGM_RECORDS_ROOT` is not a universal specialist override: set `H4A_PACKET` and `CBI_COUNTEREXAMPLES` explicitly when available.

Supervise and charge all qualification, including failures. A new Mac performance matrix needs its own authorized prospective budget, fresh host qualification, committed freeze and fresh same-host baselines. Do not append to the completed Linux freezes or reuse their closed accounting scopes.

Accepted remains the default; automatic v5 is opt-in through `--policy automatic`. This delivery does not promote automatic or push a remote repository.
