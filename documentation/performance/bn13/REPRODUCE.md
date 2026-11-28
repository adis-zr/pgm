# Reproduce the diagnosis without rerunning inference

Import the review bundle into a separate branch after verifying its declared base and SHA-256. Do not merge or push main. This delivery contains diagnostic tooling and evidence; the production optimization remains under its original review HOLD.

Verify `archive/BN13_RAW.zip` against `archive/IDENTITY.json`, then extract it outside the checkout. Use a genuinely relocated checkout and evidence directory; the replay helper denies reads from the original diagnostic workspace.

```bash
PYTHONPATH="$CHECKOUT/src" "$PYTHON" "$CHECKOUT/benchmarks/diagnostics/bn13/replay_diagnosis.py" \
  --code "$CHECKOUT" --root "$EXTRACTED_EVIDENCE" --output "$NEW_EMPTY_REPLAY_DIRECTORY"
```

Use the recorded Python/dependency versions for exact floating-state replay. This is analysis of stored accumulators, not new inference or a Mac benchmark. Expected: `replay_ok=true`, unchanged raw evidence, byte-identical checkpoint curves, all substantive analysis fields identical, and historical release HOLD. Filesystem paths and the reserve analyzer's path-portability script hash are the explicitly permitted metadata differences. Input hashes must still match.

The raw packet preserves the originally executed reserve analyzer and every original analysis output. The delivery copy only resolves model/evidence paths relative to the supplied checkout and rechecks their frozen hashes. No statistical, numerical, validity or release criterion changed.

Re-execution is a new diagnostic. The Git history retains each harness version: cdb1938 for unobserved cells, 78c4a8c for observed cells, and ecebe68 for the reserve counterfactual. Source arms are a862f8e and 23a1136. Recreate the separately recorded source roots, native provenance and environment before a new declaration/freeze; never overwrite the supplied runs or reinterpret instrumented time as a scored performance comparison. The 0.25-second probe is not a production policy recommendation.

`CHARGES.json` is the final execution accounting. The immutable raw archive's qualification ledger is a snapshot before the relocated analysis test; the final sidecar retains that later receipt without counting archived ledger copies again. Read-only review, ordinary file/Git work and packaging are outside measured execution time.
