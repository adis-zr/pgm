# Reproduce the recorded analysis

The incremental Git bundle requires base a862f8e. Import it into a separate review checkout; do not use the original creator's source directory. The raw archive is tracked at `documentation/performance/round3/archive/PRIMARY_RUN.zip`.

Extract that archive to a new directory outside the code checkout. With Python 3.12 and the project dependencies installed, run:

```sh
PYTHONPATH="$REVIEW/src" "$PY" "$REVIEW/benchmarks/external/replay_performance3.py" \
  --code-checkout "$REVIEW" --run-dir "$RAW" --output-dir "$REPLAY_OUTPUT"
```

`REPLAY_OUTPUT` must be new/empty and outside the code and raw archive directories. The helper refuses access to the creator's original source roots, rebinds all122 input files and three historical references by hash, rechecks frozen harness identities, and compares ANALYSIS.json, PAIRS.csv and REPORT.md byte for byte. Original records are never overwritten.

For this campaign the correct result is `replay_ok: true`, validity PASS, completeness PASS, release HOLD and exit **1**. Exit2 means replay/provenance failure. Exit0 would require release eligibility, which this frozen campaign does not have.

Re-execution is a different experiment: use the scored commit23a1136 and basea862f8e, fresh setup caches and a new run directory. The committed `PERFORMANCE_ROUND3_PLAN.json` specifies the whole61-task/six-arm/two-repeat matrix. Never reuse the scored run directory, substitute a newer engine or overwrite its receipts. See `run_performance.py --help` for setup/freeze/run/analyze. No full re-execution is needed merely to verify this packet.

The plotting script can be run against the frozen ANALYSIS.json to regenerate the summary figure. Its invocation and hashes are in summary_figure_receipt.json. The independent artifact audit has its own command-line interface in review/audit_round3.py; it does not import the repository's analyzer.

Accounting/CHARGES.json is authoritative for recorded execution charges. Qualification archives retain point-in-time ledger snapshots; these are not extra executions and may precede final packaging receipts. The accounting sidecars retain the later terminal records. Unmetered supplemental read-only review is disclosed explicitly.
